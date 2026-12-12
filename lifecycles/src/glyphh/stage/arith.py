"""The arithmetic ops over the architecture spec (docs/specs/stage-standards.md, sections 6.2 and 12): latency
budgets along a request's path, composite availability, timeouts within the caller's budget, recovery against the
RPO and RTO, single points of failure, cost sums and risk scores. The field names are the architecture stage
standard's schema's (`glyphh/stage/architecture`, `artifact.schema`)."""

from typing import Any

from glyphh.stage.generic import Result, bad, chosen, ok, said
from glyphh.stage.paths import Env, empty, items

TOLERANCE = 0.01


def num(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def shown(value: float | None, otherwise: str) -> str:
    return otherwise if value is None else f"{value:g}"


def by_id(env: Env, field: str) -> dict[str, dict[str, Any]]:
    spec = env.architecture()
    return {str(i.get("id")): i for i in spec.get(field) or [] if isinstance(i, dict)}


def targets(spec: dict[str, Any], key: str) -> float | None:
    """The tightest RPO or RTO, in minutes, the quality attributes state."""
    found = [num(q.get(key)) for q in spec.get("quality") or [] if isinstance(q, dict)]
    found = [f for f in found if f is not None]
    return min(found) if found else None


def _ms(q: dict[str, Any]) -> float | None:
    target = num(q.get("target"))
    if target is None:
        return None
    return target * 1000 if str(q.get("unit", "ms")).lower() in ("s", "sec", "seconds") else target


def _hops(ids: list[str], env: Env) -> tuple[list[str], list[dict[str, Any]]]:
    """The components and the sync interfaces on a path of component and interface ids."""
    components, interfaces = by_id(env, "components"), by_id(env, "interfaces")
    on = [i for i in ids if i in components]
    named = [interfaces[i] for i in ids if i in interfaces]
    on += [str(x) for f in named for x in (f.get("from"), f.get("to")) if x in components and x not in on]
    between = [f for f in interfaces.values() for a, b in zip(on, on[1:], strict=False)
               if f.get("from") == a and f.get("to") == b and f not in named]
    return on, [f for f in named + between if f.get("style") == "sync"]


def _worst(f: dict[str, Any]) -> float:
    return (num(f.get("timeout_ms")) or 0) * ((num(f.get("retries")) or 0) + 1)


def latency_budget(a: dict[str, Any], env: Env) -> Result:
    problems, shown = [], []
    components = by_id(env, "components")
    for at, q in chosen(a.get("attributes", "quality[]"), a.get("where", "attribute == 'latency'"), env):
        path, target = [str(p) for p in q.get("path") or []], _ms(q)
        if not path or target is None:
            problems.append(f"{q.get('id', at)} names no path or no target")
            continue
        on, sync = _hops(path, env)
        unbudgeted = [c for c in on if num(components[c].get("latency_budget_ms")) is None]
        total = sum(num(components[c].get("latency_budget_ms")) or 0 for c in on) + sum(map(_worst, sync))
        shown.append(f"{q.get('id')}: {total:g} ms of {target:g}")
        if unbudgeted:
            problems.append(f"{q.get('id')}: no latency budget on {said(unbudgeted)}")
        elif total > target:
            problems.append(f"{q.get('id')}: the path adds up to {total:g} ms, over the target {target:g} ms")
    return bad("; ".join(problems) + ".", [a.get("attributes", "quality[]")]) if problems else ok("; ".join(shown))


def _instances(env: Env, component: str) -> int:
    found = [num((d.get("instances") or {}).get("min")) or 0 for d in env.architecture().get("deployment") or []
             if isinstance(d, dict) and d.get("component") == component]
    return int(max(found, default=0))


def _availability(item: dict[str, Any]) -> float | None:
    held = item.get("availability") or {}
    value = num(held.get("value")) if isinstance(held, dict) else None
    return None if value is None or empty(held.get("source") or held.get("assumption")) else value / 100


def availability_composite(a: dict[str, Any], env: Env) -> Result:
    problems, shown = [], []
    parts = by_id(env, "components") | {str(e.get("id")): e for e in (env.architecture().get("context") or {}).get(
        "external") or [] if isinstance(e, dict)}
    for at, q in chosen(a.get("attributes", "quality[]"), a.get("where", "attribute == 'availability'"), env):
        path = [str(p) for p in q.get("path") or [] if str(p) in parts] or list(by_id(env, "components"))
        product, unknown = 1.0, []
        for part in path:
            value = _availability(parts[part])
            if value is None:
                unknown.append(part)
                continue
            product *= 1 - (1 - value) ** 2 if _instances(env, part) >= 2 else value
        target = num(q.get("target")) or 0
        shown.append(f"{q.get('id', at)}: {product * 100:.3f}% of {target:g}%")
        if unknown:
            problems.append(f"{q.get('id', at)}: no availability with its source for {said(unknown)}")
        elif product * 100 + 1e-9 < target:
            problems.append(f"{q.get('id', at)}: the parts in series give {product * 100:.3f}%, under {target:g}%")
    return bad("; ".join(problems) + ".") if problems else ok("; ".join(shown) or "No availability target.")


def timeouts_fit(a: dict[str, Any], env: Env) -> Result:
    components, problems = by_id(env, "components"), []
    for at, f in chosen(a.get("interfaces", "interfaces[]"), a.get("where", "style == 'sync'"), env):
        name = f.get("id", at)
        backoff = str(f.get("backoff") or "").lower()
        if num(f.get("timeout_ms")) is None or num(f.get("retries")) is None:
            problems.append(f"{name} has no timeout or retry count")
            continue
        if num(f["retries"]) and not ("jitter" in backoff and ("cap" in backoff or "max" in backoff)):
            problems.append(f"{name} retries without backoff with jitter and a cap")
        budget = num((components.get(str(f.get("from"))) or {}).get("latency_budget_ms"))
        if budget is not None and _worst(f) > budget:
            problems.append(f"{name}: {f['timeout_ms']:g} ms × {int(f['retries']) + 1} = {_worst(f):g} ms, over the "
                            f"caller's budget {budget:g} ms")
    return bad("; ".join(problems) + ".") if problems else ok("Every synchronous call fits its caller's budget.")


def _pattern_recovery(a: dict[str, Any], env: Env, rto: float | None) -> list[str]:
    held = env.pattern or {}
    held = held.get("recovery") if isinstance(held.get("recovery"), dict) else held
    problems = []
    pitr, need = num(held.get("pitr_days")), num(a.get("pitr_days")) or 0
    if pitr is None or pitr < need:
        problems.append(f"point-in-time recovery keeps {shown(pitr, 'no')} days, under {need:g}")
    drill = held.get("drill") or {}
    restore = num(drill.get("restore_minutes")) if isinstance(drill, dict) else None
    if restore is None or (rto is not None and restore > rto):
        problems.append(f"the restore drill takes {shown(restore, 'an unstated time')} against an RTO of "
                        f"{shown(rto, 'none stated')} minutes")
    return problems


def recovery_rpo_rto(a: dict[str, Any], env: Env) -> Result:
    spec = env.architecture()
    rpo, rto = targets(spec, "rpo_minutes"), targets(spec, "rto_minutes")
    if "pitr_days" in a:
        problems = _pattern_recovery(a, env, rto)
        return bad("; ".join(problems) + ".") if problems else ok("Recovery meets the RPO and RTO.")
    if rpo is None or rto is None:
        return bad("No quality attribute states rpo_minutes and rto_minutes.", ["quality"])
    problems = []
    for at, store in chosen(a.get("stores", "components[]"), a.get("where", "kind == 'store'"), env):
        backup = store.get("backup") or {}
        interval, restore = num(backup.get("interval_minutes")), num(backup.get("restore_minutes"))
        if interval is None or interval > rpo:
            problems.append(f"{store.get('id', at)}: backups every {interval} minutes against an RPO of {rpo:g}")
        if restore is None or restore > rto or empty(backup.get("restore_source")):
            problems.append(f"{store.get('id', at)}: a restore of {restore} minutes (source "
                            f"{backup.get('restore_source') or 'unstated'}) against an RTO of {rto:g}")
    return bad("; ".join(problems) + ".") if problems else ok(f"Every store within RPO {rpo:g} and RTO {rto:g}.")


def spof(a: dict[str, Any], env: Env) -> Result:
    spec = env.architecture()
    wanted = [num(q.get("target")) or 0 for q in spec.get("quality") or [] if q.get("attribute") == "availability"]
    floor = num(a.get("from_target")) or 99.5
    if not wanted or max(wanted) < floor:
        return ok(f"No availability target at or above {floor:g}%.")
    risks = " ".join(f"{r.get('id')} {r.get('description', '')}" for r in spec.get("risks") or [])
    single = [c["id"] for c in by_id(env, "components").values()
              if _instances(env, c["id"]) < 2 and not (c.get("build") == "managed" and _availability(c))
              and c["id"] not in risks]
    if single:
        return bad(f"Single instances with no risk written: {said(single)}.", ["deployment"])
    return ok("Every critical component is redundant, managed or a written risk.")


def _cost_problems(lines: list[tuple[str, Any]], risks: str) -> list[str]:
    problems = []
    for at, line in lines:
        price, quantity, monthly = line.get("unit_price"), num(line.get("quantity")), line.get("monthly")
        name = line.get("id", at)
        if price == "unknown" or monthly == "unknown":
            problems += [] if name in risks else [f"{name}: price unknown with no risk naming it"]
        elif num(price) is None or quantity is None or empty(line.get("source")) or empty(line.get("read_at")):
            problems.append(f"{name}: needs a quantity, a unit price, its source and the date it was read")
        elif num(monthly) is not None and abs(quantity * num(price) - num(monthly)) > TOLERANCE:
            problems.append(f"{name}: {quantity:g} × {num(price):g} is not {num(monthly):g}")
    return problems


def _line_cost(line: dict[str, Any]) -> float:
    monthly = num(line.get("monthly"))
    return monthly if monthly is not None else (num(line.get("quantity")) or 0) * (num(line.get("unit_price")) or 0)


def cost_sum(a: dict[str, Any], env: Env) -> Result:
    lines = items(a.get("lines", "cost.lines[]"), env)
    if not lines:
        return bad("No cost lines.", [a.get("lines", "cost.lines")])
    risks = " ".join(f"{r.get('id')} {r.get('description', '')}" for r in env.architecture().get("risks") or [])
    problems = _cost_problems(lines, risks)
    totals = {k: v for at, held in items(a.get("totals", "cost.total_monthly"), env) if isinstance(held, dict)
              for k, v in held.items()} if a.get("totals") else {}
    for environment, total in totals.items():
        summed = sum(_line_cost(line) for _, line in lines if line.get("environment") == environment)
        if num(total) is not None and abs(summed - num(total)) > TOLERANCE:
            problems.append(f"{environment}: the lines add up to {summed:g}, not the total {num(total):g}")
    return bad("; ".join(problems) + ".") if problems else ok(f"{len(lines)} lines, each sourced; the totals add up.")


def risk_threshold(a: dict[str, Any], env: Env) -> Result:
    floor, open_ = num(a.get("threshold")) or 12, []
    for at, risk in items(a.get("risks", "risks[]"), env):
        score = (num(risk.get("likelihood")) or 0) * (num(risk.get("impact")) or 0)
        if score >= floor and empty(risk.get("mitigation")) and empty(risk.get("acceptance")):
            open_.append(f"{risk.get('id', at)} ({score:g})")
    if open_:
        return bad(f"Scored at least {floor:g} with no mitigation or acceptance: {said(open_)}.", ["risks"])
    return ok(f"Every risk scored at least {floor:g} is mitigated or put to a person.")
