"""A stage program's run (docs/specs/stage-standards.md, sections 5.3 and 12): resolve the effective standard, load
the artifact bundle, compute every `script` check phase by phase, send each phase's outcomes, check the judges'
citations, and finish the run; Glyphh computes the rules' results and the decision.

A failure in `structure` stops the run; so does a `high` or `critical` failure in `completeness`. The later script
phases always all run, so one run shows every deterministic failure. Judges run as their own subagents, each with
only its brief, after the program says which; the next run checks their citations."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, TextIO

from glyphh.errors import GlyphhError
from glyphh.stage import citations, expr, ops
from glyphh.stage.detect import scan
from glyphh.stage.paths import PARAM, Env

PHASES = ("structure", "completeness", "references", "arithmetic", "graph", "repository")
STOPS = {"structure": {"low", "medium", "high", "critical"}, "completeness": {"high", "critical"}}
CODE = {"architecture", "components", "build", "judge", "release"}
BUNDLE = {"_architecture": "architecture.spec.json", "_viewer": "architecture.json",
          "_requirements": "requirements.json", "_prd": "prd.json", "_plan": "plan.json",
          "_components": "components.json", "_blueprint": "blueprint.json", "_ux": "ux.json"}
TYPES = {"architecture": ["architecture.spec.json", "architecture.json", "architecture.md"],
         "requirements": ["requirements.json", "requirements.md"], "prd": ["prd.json", "prd.md"],
         "plan": ["plan.json"], "components": ["components.json"], "blueprint": ["blueprint.json"], "ux": ["ux.json"]}
TIMEOUT = 600


def parsed(name: str, text: str) -> Any:
    if not name.endswith(".json"):
        return text
    try:
        return json.loads(text)
    except ValueError:
        return None


def load(folder: Path, fetch: Any = None) -> dict[str, Any]:
    """The artifacts by file name: the draft in `.glyphh/artifacts/` first, else each type's latest revision."""
    files = {p.name: parsed(p.name, p.read_text()) for p in sorted(folder.glob("*")) if p.is_file()} if (
        folder.is_dir()) else {}
    for kind, names in TYPES.items():
        if fetch is None or any(n in files for n in names):
            continue
        try:
            files |= {n: parsed(n, t) for n, t in fetch(kind).items()}
        except GlyphhError:
            continue
    return files


def env_for(kind: str, files: dict[str, Any], artifact: dict[str, Any], repo: Path) -> Env:
    root_name = artifact.get("root") or ""
    md = root_name.rsplit(".", 1)[0] + ".md" if root_name else ""
    bundle = {k: files[n] for k, n in BUNDLE.items() if n in files and n != root_name}
    root = files.get(root_name) if root_name else {}
    return Env(kind=kind, root=root, bundle=bundle, repo=repo, artifact=artifact, prose=str(files.get(md) or ""))


def _shown(value: Any) -> str:
    return ",".join(map(str, value)) if isinstance(value, list) else str(value)


def command(run: str, params: dict[str, Any], repo: Path, timeout: int = TIMEOUT) -> tuple[str, str, list[str]]:
    """A check's `run` in the repository, its `{param}`s read first; it passes on exit 0."""
    line = PARAM.sub(lambda m: _shown(params[m.group(1)]) if m.group(1) in params else m.group(0), run)
    try:
        done = subprocess.run(line, check=False, shell=True, cwd=repo, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "fail", f"`{line}` ran past {timeout} s.", []
    tail = " ".join((done.stdout + done.stderr).strip().splitlines()[-3:])[:400]
    if done.returncode == 0:
        return "pass", f"`{line}` exited 0.", []
    return "fail", f"`{line}` exited {done.returncode}" + (f": {tail}" if tail else "."), []


def _declarations(rule: dict[str, Any], env: Env) -> list[tuple[str, dict[str, Any] | None, list[str]]]:
    """Where a rule's checks run: once over the whole bundle, or once per declaration of its pattern."""
    scope = rule.get("scope")
    if not isinstance(scope, dict) or not scope:
        return [("", None, [])]
    held = {str(p.get("as")): p for p in env.architecture().get("patterns") or [] if isinstance(p, dict)}
    return [(name, held.get(name, {"as": name, "components": ids}), list(ids)) for name, ids in sorted(scope.items())]


def check(rule: dict[str, Any], c: dict[str, Any], env: Env) -> tuple[str, str, list[str]] | None:
    """One script check's outcome over every declaration it runs for; None when it does not apply."""
    results = []
    for name, pattern, scope in _declarations(rule, env):
        here = Env(**{**env.__dict__, "params": rule.get("params") or {}, "pattern": pattern, "scope": scope})
        if not expr.holds(rule.get("applies_when"), here.names()) or not expr.holds(c.get("applies_when"),
                                                                                    here.names()):
            continue
        if isinstance(c.get("assert"), dict):
            outcome, detail, at = ops.run(c["assert"], here)
        else:
            outcome, detail, at = command(str(c.get("run", "false")), here.params, env.repo,
                                          int(c.get("timeout") or TIMEOUT))
        results.append((outcome, f"{name}: {detail}" if name else detail, at))
    if not results:
        return None
    failed = [r for r in results if r[0] == "fail"]
    shown = failed or results
    return ("fail" if failed else "pass"), " ".join(r[1] for r in shown), [a for r in shown for a in r[2]]


def _wanted(rule: dict[str, Any], only: list[str] | None) -> bool:
    return not only or any(rule["id"] == o or rule["id"].endswith(f"#{o}") for o in only)


def _inner(answer: Any, key: str) -> dict[str, Any]:
    held = answer if isinstance(answer, dict) else {}
    return held[key] if isinstance(held.get(key), dict) else held


class Reads:
    """What a stage program reads from Glyphh for a project: the effective standard, the stage standard's artifact,
    the published patterns, the artifacts' latest revisions."""

    def __init__(self, client: Any, slug: str) -> None:
        self.client, self.slug = client, slug
        self.base = f"/v1/projects/{slug}/lifecycle"

    def get(self, path: str, default: Any = None) -> Any:
        try:
            return self.client.get(path)
        except GlyphhError:
            if default is None:
                raise
            return default

    def standard(self, name: str) -> dict[str, Any]:
        return _inner(self.get(f"/v1/standards/{name}", {}), "standard")

    def resolve(self, kind: str) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
        answer = self.get(f"/v1/projects/{self.slug}/standards/{kind}")
        held = _inner(answer, "standard")
        artifact = self.standard(f"glyphh/stage/{kind}").get("artifact") or {}
        return held.get("rules") or [], str(answer.get("hash") or held.get("hash") or ""), artifact

    def patterns(self) -> list[dict[str, Any]]:
        listed = self.get("/v1/patterns", {"patterns": []})
        found = listed.get("patterns", []) if isinstance(listed, dict) else listed
        return [p if p.get("detect") is not None else self.get(f"/v1/patterns/{p.get('name') or p.get('id')}", p)
                for p in found if isinstance(p, dict)]

    def artifact_files(self, kind: str) -> dict[str, str]:
        return self.client.get(f"{self.base}/artifacts/{kind}")["files"]

    def env(self, kind: str, rules: list[dict[str, Any]], artifact: dict[str, Any], root: Path) -> tuple[
            Env, dict[str, Any]]:
        files = load(root / ".glyphh" / "artifacts", self.artifact_files)
        env = env_for(kind, files, artifact, root)
        if kind in CODE or any((c.get("assert") or {}).get("op") == "detect" for r in rules
                               for c in r.get("checks") or []):
            env.patterns = self.patterns()
        return env, files


class Run:
    """One run of a stage program against Glyphh."""

    def __init__(self, ctx: Any, kind: str, out: TextIO | None = None) -> None:
        self.ctx, self.kind, self.out = ctx, kind, out or sys.stderr
        self.reads = Reads(ctx.client, ctx.project.slug)

    def start(self, effective: str, only: list[str] | None, stage_run: str | None) -> str:
        body: dict[str, Any] = {"program": self.ctx.contract.id, "version": self.ctx.contract.doc["version"],
                                "hash": self.ctx.hash, "effective_hash": effective,
                                "commits": {self.ctx.repo_name: self.ctx.git.head()}}
        body |= {"only": only} if only else {}
        body |= {"stage_run": stage_run} if stage_run else {}
        answer = self.ctx.glyphh.start_stage_program(body)
        return str(answer.get("id") or answer.get("run"))

    def patch(self, run: str, body: dict[str, Any]) -> dict[str, Any]:
        return self.ctx.glyphh.stage_program_phase(run, body)

    def phases(self, run: str, rules: list[dict[str, Any]], env: Env) -> bool:
        """Every script phase in order; false when one stopped the run."""
        for phase in PHASES:
            sent, stop = [], False
            with self.ctx.step(phase):
                for rule in rules:
                    for c in [c for c in rule.get("checks") or [] if c.get("kind") == "script"
                              and c.get("phase") == phase]:
                        result = check(rule, c, env)
                        if result is None:
                            continue
                        outcome, detail, at = result
                        sent.append({"rule": rule["id"], "check": c["id"], "outcome": outcome, "detail": detail,
                                     "at": at})
                        stop = stop or (outcome == "fail" and rule.get("severity") in STOPS.get(phase, set()))
                body: dict[str, Any] = {"phase": phase, "checks": sent}
                if phase == "repository" and self.kind in CODE:
                    body["detected"] = env.bundle.get("_detected") or scan(env.repo, env.patterns)
                self.patch(run, body)
            if stop:
                self.out.write(f"Stopped after {phase}: fix its failures first.\n")
                return False
        return True

    def citations(self, run: str, env: Env, files: dict[str, Any]) -> dict[str, list[str]]:
        try:
            record = self.ctx.glyphh.stage_program(run)
        except GlyphhError:
            record = {}
        outputs = record.get("judges") or record.get("judge_outputs") or []
        sources = citations.Sources(env, files)
        with self.ctx.step("judges"):
            return {str(j["rule"]): citations.problems(j.get("output") or {}, sources) for j in outputs
                    if isinstance(j, dict) and "rule" in j}


def govern(ctx: Any, kind: str, only: list[str] | None = None, stage_run: str | None = None,
           out: TextIO | None = None) -> dict[str, Any]:
    """Run a stage program for a stage kind; answers `{run, decision, rules, failed}`."""
    held = Run(ctx, kind, out)
    with ctx.step("resolve"):
        rules, effective, artifact = held.reads.resolve(kind)
        rules = [r for r in rules if _wanted(r, only)]
        run = held.start(effective, only, stage_run)
    env, files = held.reads.env(kind, rules, artifact, Path(ctx.project.root))
    went = held.phases(run, rules, env)
    cited = held.citations(run, env, files) if went else {}
    with ctx.step("decide"):
        answer = held.patch(run, {"finished": True, "citations": cited})
    failed = [str(f.get("rule") if isinstance(f, dict) else f) for f in answer.get("failed") or []]
    decision = str(answer.get("decision") or "fail")
    held.out.write(f"glyphh/stage-{kind}: {decision} ({len(rules)} rules, {len(failed)} failed)\n")
    for f in answer.get("failed") or []:
        why = f" — {f.get('why')}" if isinstance(f, dict) and f.get("why") else ""
        held.out.write(f"  fail {f.get('rule') if isinstance(f, dict) else f}{why}\n")
    for judge in answer.get("judges") or []:
        held.out.write(f"Run stage_judge for {kind} {judge.get('rule') if isinstance(judge, dict) else judge}\n")
    return {"run": run, "decision": decision, "rules": len(rules), "failed": failed}


def one(qualified: str, reads: Reads, root: Path) -> tuple[str, str, list[str]]:
    """One check by its qualified id (`glyphh/stage/architecture#ctx-purpose-shape`), computed here over the
    project's effective standard, as its stage program would; nothing is sent."""
    standard, _, wanted = qualified.partition("#")
    doc = reads.standard(standard)
    given = next((c for c in doc.get("checks") or [] if c.get("id") == wanted), None)
    if given is None:
        raise GlyphhError(f"{standard} has no check {wanted!r}", reason="standard")
    for kind in [doc["stage"]] if doc.get("stage") else given.get("stages") or []:
        rules, _, artifact = reads.resolve(kind)
        found = [(r, c) for r in rules if str(r.get("id", "")).startswith(f"{standard}#")
                 for c in r.get("checks") or [] if c.get("id") == wanted]
        if not found:
            continue
        rule, held = found[0]
        if held.get("kind") != "script":
            raise GlyphhError(f"{qualified} is a {held.get('kind')} check: Glyphh computes it", reason="standard")
        env, _ = reads.env(kind, [rule], artifact, root)
        return check(rule, held, env) or ("pass", "It does not apply here.", [])
    raise GlyphhError(f"{qualified} is in none of this project's effective standards", reason="standard")
