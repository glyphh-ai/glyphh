# glyphh

Ada for Python: your models in Ada Cloud, `https://ada.glyphh.ai`, called with an API key. Python 3.9 or later, no
dependencies.

```bash
pip install glyphh
```

```python
from glyphh import Ada, LimitError

ada = Ada()                     # GLYPHH_API_KEY from the environment; or Ada(key="glyphh_ak_...")

d = ada.decide("tickets", {"ticket": {"what": {"plan": "pro", "text": "charged twice"}}})
if d.ask:                       # a person should decide: d.outcome is the best guess, for them to see
    send_to_a_person(d)
else:
    act(d.outcome)              # d.probabilities, d.expected_cost, d.receipts: the precedents it stands on

tickets = ada.model("tickets")
tickets.record({"ticket": {...}}, "refund")                     # a confirmed outcome: the next case learns from it
```

The key is made on the platform's API Keys page (https://platform.glyphh.ai), or by Claude through the Glyphh
connector; it acts in your org, with the clearance it was made with. `GLYPHH_ADA_URL` moves the address (a local
server under test); 3.0's `GLYPHH_RUNTIME_URL` and `GLYPHH_RUNTIME_KEY` are still read. With no key given or set,
`Ada()` uses the key `glyphh login` keeps for this machine (below).

## The glyphh command

The package installs `glyphh` (also `python -m glyphh`): Ada Cloud from a terminal, for you, your scripts and CI,
and agents with a shell such as Claude Code.

```bash
pipx install glyphh             # or: uv tool install glyphh, pip install glyphh
glyphh login                    # paste an API key: checked against Ada, then kept in ~/.glyphh/credentials.json
glyphh whoami                   # which key, from where, and the org's plan
```

The key is the same API key the SDK takes. `glyphh login` keeps it 0600 for this machine (`--key-stdin` reads it
from a pipe); `GLYPHH_API_KEY`, when set, wins over it, which is the way for CI. `glyphh logout` forgets it here; the
key stays live until you revoke it on the API Keys page.

From nothing to a decision:

```bash
glyphh create tickets --spec @spec.json
glyphh import tickets history.csv --mapping '{"Plan": "ticket.what.plan", "Result": "outcome"}'
glyphh decide tickets '{"ticket": {"what": {"plan": "pro", "text": "charged twice"}}}'
glyphh record tickets @case.json --outcome refund        # a confirmed outcome: the next case learns from it
glyphh backtest tickets --candidates '[{"settings": {"word_evidence": 0}}]' --holdout '{"newest": 200}'
glyphh export tickets --to tickets.zip
```

| Commands | Do |
|---|---|
| `login`, `logout`, `whoami`, `usage`, `releases` | The key; the plan's use this month; every Ada version |
| `models`, `model`, `spec`, `create`, `delete` | The org's models; one; its spec (`--set` a new one); make one; delete one (`--confirm NAME`) |
| `record`, `record-many`, `grade`, `forget`, `import` | Cases in: one, a JSON Lines file, an outcome later, one out, a whole history file |
| `decide`, `query`, `probabilities`, `facts` | Ask |
| `beam` | A chain of models: one model's outcome is the next model's question (`--hops JSON`, `--width`, `--values`, `--miss`) |
| `learn`, `calibrate`, `backtest`, `settings`, `versions`, `activate`, `upgrade` | Tune, compare, roll back, move Ada versions |
| `export`, `job`, `cancel` | Everything out; any job's state and stage (`--wait`); stop a job |

Every answer is the API's own JSON on stdout, so it pipes into `jq`; a refusal is `{"error": {code, message}}` on
stderr with exit code 1 (2 for a usage mistake). A JSON argument is the JSON itself, `@file` for a file's, or `-` for
stdin's. Jobs are waited for, with progress on stderr (`-q` hides it, `--no-wait` answers the job at once).
`glyphh <command> --help` says the rest.

## From nothing to a decision

```python
tickets = ada.create_model("tickets", spec)                     # the spec as JSON: layers, segments, roles, output
job = tickets.import_file("history.csv", mapping={"Plan": "ticket.what.plan", "Result": "outcome"},
                          on_progress=lambda j: print(j.state, j.percent))
print(job.result["added"], job.result["refused"], job.result["refusals"][:3])

bt = tickets.backtest([{"settings": {"word_evidence": 0}, "name": "no word evidence"}], holdout={"newest": 200})
print(bt.result["active"]["accuracy"], bt.result["candidates"][0]["change"])
tickets.settings({"word_evidence": 0}, note="cost 8% less on the last 200", backtest=bt.id)   # a new version
tickets.activate(1)                                            # and back
tickets.export(to="tickets.zip")                               # everything, as a zip: never locked in
```

## Typed outputs and unions

On `ada-1-2-beta`, a named output's `kind` says what its answer is: `score`, `noul`, `number`, `many` or `choice`
(the default), and `when` makes an output a branch of a union. Record each in its own terms; read what its kind adds:

```python
tickets = ada.model("tickets")
tickets.record(data, outcomes={"kind": "billing", "refund": 120, "urgent": True, "tags": ["web"]})
d = ada.decide("tickets", data, outputs=["kind", "severity", "refund", "urgent", "tags"])
d.outputs["urgent"].p            # a noul's P(true)
d.outputs["refund"].value        # a number's expected value
d.outputs["severity"].applies    # False: a bug's severity does not arise for a billing case
d.outputs["tags"].outcome        # a many output's list
```

## Ada versions

Every model version runs one Ada version, named `ada-<major>-<minor>` (`-beta` for a beta): `ada-1-0` is the
latest stable today, `ada-1-1-beta` a beta. A model's answers are always computed by its own Ada version; moving
to another is your choice, made with a backtest in front of you.

```python
for v in ada.ada.versions():                                   # newest first: name, status, dates, notes, your models on it
    print(v.name, v.status, v.ends, v.changes_answers, v.models)

tickets = ada.create_model("tickets", spec)                     # the latest stable; ada="ada-1-1-beta" to opt in to a beta
info = tickets.info()
print(info.ada, info.ada_status, info.ada_notice)              # ada-1-0 stable None; each of versions() has .ada too

bt = tickets.backtest(ada="ada-1-1-beta")                       # the active spec, learned and scored on that Ada
print(bt.result["active"]["cost"], "->", bt.result["candidates"][0]["cost"])
before = info.version
moved = tickets.upgrade("ada-1-1-beta", note="2 fewer wrong on the last 200", backtest=bt.id)   # a re-encode, waited for
tickets.activate(before)                                       # and back, on the Ada it ran before
```

`upgrade()` with no `ada` moves to the latest stable; an older version is a downgrade, allowed while it is kept.
A beta is never the default. A deprecated version still answers until its end date, then the model is moved to the
latest stable for you (never left unable to answer); while it runs one, or just after it was moved, the client warns
`AdaDeprecationWarning` (once per client). A name refused is never substituted: `AdaVersionUnknownError`,
`AdaVersionRetiredError`, `AdaVersionDeprecatedError` (for a new model or as an upgrade's target),
`AdaBetaClosedError`, `AdaVersionUnavailableError`, each with `ada` and `latest` (the latest stable, the fix).

The SDK speaks contract `SUPPORTED_CONTRACT` (5) and was made against `SUPPORTED_ADA` (`ada-1-0`, `ada-1-1-beta`);
newer names the server lists work as they are. A server that speaks a newer contract is refused, never read
half-understood: `ClientTooOldError` (`contract`, `supported`), saying to `pip install -U glyphh`.

| | |
|---|---|
| `Ada` | `decide(model, data, output=, outputs=, include=["facts"], clearance=)` (`POST /v1/decide`); `beam(start, hops, width=, values=, miss=, clearance=)` (`POST /v1/beam`: a chain of models, one's outcome the next's question, one read per hop); `models()`, `model(name)`, `create_model(name, spec, ada=)`, `delete_model(name)`; `ada.versions()`, `ada.latest_stable()`; `job(id)` (its `stage`: what it is doing now), `wait(job, timeout=, on_progress=)`, `cancel_job(job)` (ends `failed`, `E_CANCELLED`; `job.cancelled`), `download(job)`; `usage()` |
| `Model` | `info()` (a `ModelInfo`: `ada`, `ada_status`, `ada_notice`), `spec()`, `set_spec(spec, note=, backtest=)`, `settings()` and `settings(changes, note=, backtest=)`, `versions()` (each with `ada`, `kernel`), `activate(version)`, `upgrade(ada=, note=, backtest=, wait=)`, `delete()`; `record_many(cases)` (a thousand a request, in chunks), `grade(id, value, output=)`, `forget(id)`; `decide(data, ...)`; `learn()`, `learn_job()`, `calibrate()`, `backtest(candidates, ada=, holdout=, output=)`; `import_file(path or bytes, format=, mapping=, partial=, learn=)`, `export(format=, to=)` |
| `Decision` | `outcome`, `probabilities`, `expected_cost`, `ask`, `receipts`, `facts`, `outputs`, `model`, `version`, `ada`; reads as 3.0's `Result` too (`done`, `status`, `data`) |
| `Beam` | `outcome` (the heaviest end), `p` (its share of the mass that arrived), `ends`, `paths` (each end's likeliest path: `value`, `p`, `trail_p`, `steps`), `lost`, `hops` (each `model`, `version`), `ada`, `data` |
| `AdaVersions` | `latest_stable`, `contract`, `versions` (each an `AdaVersion`: `name`, `kernel`, `status`, `beta`, `open`, `released`, `deprecated`, `ends`, `changes_answers`, `aliases`, `summary`, `notes`, `models`); iterates over the versions; `get(name)` |
| `Job` | `id`, `model`, `kind`, `state` (`awaiting`, `queued`, `running`, `done`, `failed`), `percent`, `result`, `error`, `download`, `upload`; `done`, `failed`, `ended` |
| `Usage` | `plan`, `month` (YYYY-MM, UTC), `resets_at` (YYYY-MM-DD), `models`, `precedents` (`used`, `max`), `requests` (`used`, `max`, `over`, `overage`: past the month metered on Basic, Pro and Team, refused on Free), `requests_per_second`; `None` is by contract, no cap |
| `AdaError` | `code`, `message`, `status`, `detail`, `retry_after`, `trace_id`; typed by code: `AuthError`, `LimitError` (`reason`, `used`, `max`, `plan`, `upgrade`, `resets_at`), `RateError` (`retry_after` from Retry-After, `max`; waited out while the retry deadline allows), `InvalidError`, `ModelMissingError`, `JobMissingError`, `SpecError`, `SpecLimitError`, `SpecReadingError`, `FewRolesError`, `MappingError`, `BusyError`, `NotReadyError`, `NoChangeError`, `IdempotencyError`, `VersionGoneError`, `AdaTimeoutError`, `UnavailableError`, `JobFailedError` (a job that ended `failed`), `AdaVersionError` and its kinds (above), `ClientTooOldError` |

Every call that runs long is a job, waited for with its progress unless `wait=False`. Every write carries an
`Idempotency-Key`, so the client sends again what is safe to: a read, or a write, while Ada is unreachable for a
moment (`E_UNAVAILABLE`, `E_TIMEOUT`, a 502 to 504), and anything refused with 429, with backoff and `Retry-After`,
for up to `Ada(retry_deadline=)` seconds (default 30; 0: never).

SDK 3.0's calls still work: `Model.record`, `query`, `facts`, `probabilities`, `learn` and `call(function, inputs)`
go through `POST /v1/runs` and answer a `Result` (`run_id`, `status`, `data`, ...). The cloud answers every run at
once, so a decision never waits for input: it says `ask`.

The API and its answers' shapes are in [`contract/contract.json`](https://github.com/glyphh-ai/glyphh/tree/main/contract).
Pin `glyphh>=3`: versions up to 2.6.7 are a different, older library.

## Your local runtime: programs and CLIs

`Runtime` is a client for rrotor, the runtime you install on your own machine (a Docker image, bound to
`127.0.0.1:7777`; the glyphh plugin's `rrotor` skill installs it from Claude). It is not Ada Cloud and shares nothing
with it but this package: it hosts your **programs** (a `glyphh.json` manifest and `program.py`, run in a sandbox,
with a local secrets vault, cron schedules, a SQLite database and approvals) and your **CLIs** (a kind of program,
`"kind": "cli"`, run one command at a time in the same sandbox). rrotor is complete without a licence; one from
Glyphh adds only signing in through Glyphh, Glyphh-managed connections and the catalogue review on Glyphh, and rrotor
reads it from its own environment and files (`RROTOR_LICENCE`, `/data/licence.key`), not from this client.

rrotor 1.1.0's connections (a program's outside tool servers, glyphh.json's `connections`, called with
`ctx.connection(name)`), hooks (a function whose `on` has `{"hook": true}`) and the triggers' dead letter are here too:

```python
for c in rt.connections("sales_sync"):            # kind mcp or app, the tools in scope, whether it is ready
    print(c.name, c.kind, c.tools, c.ready)
rt.test_connection("sales_sync", "crm")["tools"]  # one tools/list, each tool with in_scope
rt.hook("sales_sync", "start", "evt-7", {"deal": "d-1042"})   # runs once per event id
for event in rt.dead("sales_sync"):               # failed past its retries
    rt.replay(event)                              # the admin's alone
```

```python
from glyphh import Runtime

rt = Runtime()                                    # RROTOR_URL or http://127.0.0.1:7777; RROTOR_TOKEN or ~/.glyphh/rrotor/token
rt.deploy("./daily_sales")                        # the folder's HEAD commit, as a git bundle (or repo=, commit=)
run = rt.call("daily_sales", "start", {"day": "2026-10-30"})
if run.needs_approval:                            # show the person run.prompt; only on their yes:
    run = rt.approve(run.run_id)                  # or rt.approve(run.run_id, False)
print(run.status, run.data)

rt.set_secret("github", "GH_TOKEN", token)       # kept encrypted on the runtime; never read back
out = rt.run_cli("github", ["pr", "list"])        # out.exit_code, out.stdout, out.stderr
```

| | |
|---|---|
| `Runtime` | `programs()`, `program(name)`, `deploy(path, commit=)` / `deploy(repo=, commit=, token=)` / `deploy(bundle=, commit=)`; `call(program, function, inputs, version=, clearance=)`, `resume(run_id, answer)`, `approve(run_id, approved=True)`, `cancel(run_id)`, `run(run_id)`, `log(run_id)`, `approvals()`; `secrets(program)`, `set_secret`, `delete_secret`; `schedules()`, `pause_schedule`, `resume_schedule`; `clis()`, `run_cli(cli, args, stdin=, files=)`; `connections(program=)`, `test_connection(program, connection)`; `hook(program, function, event_id, data=)`, `dead(program=)`, `replay(event)`; `logs(follow=, program=, run=, level=, origin=, stream=, since=, limit=, poll=)`; `licence()`, `health()`; `set_licence(key)` (deprecated: a rrotor before 0.11.0's); `Rrotor` is `Runtime` |
| `Run` | `run_id`, `program`, `version`, `function`, `status`, `data`, `step`, `prompt`, `seconds`; `done`, `waiting`, `needs_approval`, `needs_input`, `failed`, `ended`; a CLI command's `exit_code`, `stdout`, `stderr`, `files` |
| `Program`, `ProgramVersion`, `RunInfo`, `Approval`, `Secret` (`name`, `declared`, `set`: never a value), `Schedule`, `Cli`, `Connection`, `DeadEvent`, `Licence` (`state`, `licensed`, `tier`, `expires_at`, `grace_until`, `in_grace`, `refused`) | The API's answers, typed (`body` keeps each one's JSON) |
| `RrotorError` | An `AdaError` too; typed by code: `RrotorAuthError`, `RrotorForbiddenError`, `LocalOnlyError`, `ProgramMissingError`, `FunctionMissingError`, `RunMissingError`, `ScheduleMissingError`, `ManifestError`, `DeployError`, `InputsError`, `RunStateError`, `NotProgramError`, `NotCliError`, `CliDeniedError`, `NotHeadError`, `LicenceError`, `NotInPlanError`; `E_UNREACHABLE` when rrotor is not running |

Reads are sent again while rrotor is unreachable for a moment; a write never is. A self-hosted rrotor is
`Runtime("https://rrotor.example.com", "<a runtime key>")`. Its shapes are in
[`contract/runtime.json`](https://github.com/glyphh-ai/glyphh/tree/main/contract), apart from Ada's contract.

## Wiring programs and models into your application

A rrotor is any of: your local one, a self-hosted one, or a Glyphh-hosted one at `https://<slug>.glyphh.app`. Give
`Runtime` its address and a token: its runtime key, or a Glyphh sign-in token (the rrotor checks it with Glyphh).

A web app calling a program, and waiting for a run that asks a person first:

```python
import os

from glyphh import Runtime

rt = Runtime("https://acme.glyphh.app", os.environ["RROTOR_TOKEN"])

def refund(order_id):                                  # your web app's handler
    run = rt.call("refunds", "start", {"order": order_id})
    if run.waiting:                                    # needs_input or needs_approval: show run.prompt
        return {"run": run.run_id, "ask": run.prompt}  # answered later with rt.resume(run.run_id, answer)
    return {"status": run.status, "data": run.data}

done = rt.wait(run_id)                                 # done, failed, expired or cancelled: the last Result
status = rt.run(run_id).status                         # a run's status
lines = rt.log(run_id)                                 # and its log
```

Ada models are one client whichever hosts them: `rt.ada` for the models a rrotor hosts, `Ada()` for the ones Glyphh
hosts (`https://ada.glyphh.ai`, an API key). The calls are the same:

```python
from glyphh import Ada, Runtime

on_rrotor = Runtime("https://acme.glyphh.app", token).ada
on_glyphh = Ada(key="glyphh_ak_...")

for ada in (on_rrotor, on_glyphh):
    d = ada.decide("tickets", {"ticket": {"what": {"plan": "pro", "text": "charged twice"}}})
    print(d.outcome, d.ask)
```

| | |
|---|---|
| `Runtime` | `programs()`, `call(program, function, inputs)` (a `Run`: done, needs_input, needs_approval or failed, with `data`), `resume(run_id, answer)`, `run(run_id)`, `log(run_id)`, `wait(run, timeout=1200, poll=2)` (the run's last `Run` once it ends; `RrotorError` `E_TIMEOUT` past the timeout, the run going on); `ada`: the `Ada` client for the models it hosts |
| `Ada` | `models()`, `decide(model, data)`; `model(name)`'s `query(data)`, `record(data, outcome)`, `grade(id, value)` |

## A rrotor's logs

The admin of a rrotor (its local token, or an admin's key) reads its tail: the daemon's lines, its runs' log lines and
its audit events, each with its cursor `seq`. `logs()` reads them once; `follow=True` goes on with the lines after the
last until you stop iterating. Narrow by `program`, `run`, `level` (at least), `origin` (who started the work) and
`stream` (`daemon`, `run`, `audit`). `Rrotor` is `Runtime` by the product's name.

```python
from glyphh import Rrotor

for line in Rrotor("https://acme.glyphh.app", key).logs(follow=True, program="sales_sync", level="warning"):
    print(line["seq"], line["stream"], line.get("message") or line.get("event"))
```

From a shell, one JSON line per log line (`--url`/`--token`, else `RROTOR_URL`/`RROTOR_TOKEN`, else your local rrotor):

```bash
glyphh rrotor logs -f --program sales_sync --level warning | jq .
```

A rrotor that keeps no tail (`RROTOR_LOG_RING=0`) refuses with `E_LOGS_OFF`, at once.

## License

MIT (`LICENSE`).
