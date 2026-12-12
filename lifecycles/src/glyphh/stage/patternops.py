"""The pattern ops (docs/specs/stage-standards.md, sections 6.3, 6.4 and 12), each over one declaration (`_pattern`)
and its components (`_scope`).

The Postgres declaration's connection numbers are `connections: {max_connections, pools: {component: size},
migration, operator, pooler: {kind, server_pool}}`; a component's pool may be its own `db_pool` instead, and its
instances are its deployment's `instances.max`. A knowledge graph is `truth: record | projection`, a projection with
`sources` and `rebuild: {procedure, minutes}`."""

from typing import Any

from glyphh.stage.arith import by_id, num, shown, targets
from glyphh.stage.generic import Result, bad, ok, said
from glyphh.stage.paths import Env, empty


def _most(env: Env, component: str) -> float:
    found = [num((d.get("instances") or {}).get("max")) or num((d.get("instances") or {}).get("min")) or 1
             for d in env.architecture().get("deployment") or [] if d.get("component") == component]
    return max(found, default=1)


def _pools(env: Env, held: dict[str, Any]) -> dict[str, float]:
    pools = {str(k): num(v) or 0 for k, v in (held.get("pools") or {}).items()}
    for c in by_id(env, "components").values():
        if num(c.get("db_pool")) is not None:
            pools.setdefault(str(c["id"]), num(c["db_pool"]) or 0)
    return pools


def connection_budget(a: dict[str, Any], env: Env) -> Result:
    pattern = env.pattern or {}
    held = pattern.get("connections") if isinstance(pattern.get("connections"), dict) else pattern
    pooler = held.get("pooler") if isinstance(held.get("pooler"), dict) else None
    limit = num((pooler or {}).get("server_pool")) or num(held.get("max_connections"))
    if limit is None:
        return bad("The declaration states no max_connections (nor a pooler's server pool).", ["_pattern.connections"])
    pools, components = _pools(env, held), by_id(env, "components")
    terms = [(c, _most(env, c), size) for c, size in sorted(pools.items())]
    total = sum(n * size for _, n, size in terms) + (num(held.get("migration")) or 0) + (num(held.get("operator")) or 0)
    headroom = num(a.get("headroom")) or 0.8
    shown = " + ".join(f"{n:g} × {size:g} ({c})" for c, n, size in terms) or "no pools"
    said_sum = f"{shown} + {num(held.get('migration')) or 0:g} + {num(held.get('operator')) or 0:g} = {total:g}"
    scaling = [c for c, n, _ in terms if n > 1 or (components.get(c) or {}).get("kind") == "function"]
    problems = [] if total <= headroom * limit else [f"{said_sum} > {headroom:g} × {limit:g} = {headroom * limit:g}"]
    problems += [f"{said(scaling)} scale out with no pooler declared"] if scaling and pooler is None else []
    return bad("; ".join(problems) + ".", ["_pattern.connections"]) if problems else ok(
        f"{said_sum} ≤ {headroom:g} × {limit:g}.")


def statement_timeouts(a: dict[str, Any], env: Env) -> Result:
    most, components, problems = num(a.get("max")) or 30000, by_id(env, "components"), []
    roles = [r for r in (env.pattern or {}).get("roles") or [] if r.get("kind") == "app"]
    for role in roles:
        name, timeout = role.get("owner") or role.get("component"), num(role.get("statement_timeout_ms"))
        if timeout is None or num(role.get("idle_in_transaction_timeout_ms")) is None:
            problems.append(f"{name} sets no statement or idle-in-transaction timeout")
            continue
        budget = num((components.get(str(role.get("component"))) or {}).get("latency_budget_ms"))
        if timeout > most:
            problems.append(f"{name}: statement_timeout {timeout:g} ms over {most:g} ms")
        if budget is not None and timeout > budget:
            problems.append(f"{name}: statement_timeout {timeout:g} ms over its component's budget {budget:g} ms")
    if not roles:
        problems.append("no application role is declared")
    return bad("; ".join(problems) + ".", ["_pattern.roles"]) if problems else ok(f"{len(roles)} roles within limits.")


def rebuild_rto(a: dict[str, Any], env: Env) -> Result:
    pattern = env.pattern or {}
    truth = pattern.get("truth")
    if truth == "record":
        return ok("The graph is the system of record for its relationships.")
    if truth != "projection":
        return bad("The graph is declared neither `record` nor `projection`.", ["_pattern.truth"])
    rebuild, rto = pattern.get("rebuild") or {}, targets(env.architecture(), "rto_minutes")
    minutes = num(rebuild.get("minutes"))
    problems = [] if not empty(pattern.get("sources")) else ["names no sources"]
    problems += [] if not empty(rebuild.get("procedure")) else ["names no rebuild procedure"]
    if minutes is None or rto is None or minutes > rto:
        problems.append(f"rebuilds in {shown(minutes, 'an unstated time')} minutes against an RTO of "
                        f"{shown(rto, 'none stated')}")
    return bad("A projection that " + "; ".join(problems) + ".", ["_pattern.rebuild"]) if problems else ok(
        f"A projection rebuilt in {minutes:g} minutes, within the RTO of {rto:g}.")
