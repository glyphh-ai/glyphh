# @glyphh-ai/glyphh

Ada for TypeScript and JavaScript: your models in Ada Cloud, `https://ada.glyphh.ai`, called with an API key.
Node 18 or later (or any runtime with `fetch`), no dependencies.

```bash
npm install @glyphh-ai/glyphh
```

```ts
import { Ada, LimitError } from "@glyphh-ai/glyphh";

const ada = new Ada();          // GLYPHH_API_KEY from the environment; or new Ada({ key: "glyphh_ak_..." })

const d = await ada.decide("tickets", { ticket: { what: { plan: "pro", text: "charged twice" } } });
if (d.ask) await sendToAPerson(d);   // a person should decide: d.outcome is the best guess, for them to see
else act(d.outcome);                 // d.probabilities, d.expected_cost, d.receipts: the precedents it stands on

const tickets = ada.model("tickets");
await tickets.record({ ticket: {...} }, "refund");              // a confirmed outcome: the next case learns from it
```

The key is made on the platform's API Keys page (https://platform.glyphh.ai), or by Claude through the Glyphh
connector; it acts in your org, with the clearance it was made with. `GLYPHH_ADA_URL` moves the address (a local
server under test); 3.0's `GLYPHH_RUNTIME_URL` and `GLYPHH_RUNTIME_KEY` are still read.

## From nothing to a decision

```ts
const tickets = await ada.createModel("tickets", spec);       // the spec as JSON: layers, segments, roles, output
const job = await tickets.importFile("history.csv", {          // a path (Node), or the bytes with { format }
  mapping: { Plan: "ticket.what.plan", Result: "outcome" },
  onProgress: (j) => console.log(j.state, j.percent),
});
console.log(job.result.added, job.result.refused, job.result.refusals.slice(0, 3));

const bt = await tickets.backtest([{ settings: { word_evidence: 0 }, name: "no word evidence" }], { holdout: { newest: 200 } });
await tickets.settings({ word_evidence: 0 }, { note: "cost 8% less on the last 200", backtest: bt.id });   // a new version
await tickets.activate(1);                                     // and back
await tickets.export({ to: "tickets.zip" });                   // everything, as a zip: never locked in
```

## Typed outputs and unions

On `ada-1-2-beta`, a named output's `kind` says what its answer is: `score`, `noul`, `number`, `many` or `choice`
(the default), and `when` makes an output a branch of a union. Record each in its own terms (`Outcome`); read what
its kind adds:

```ts
await tickets.recordMany([{ data, outcomes: { kind: "billing", refund: 120, urgent: true, tags: ["web"] } }]);
const d = await ada.decide("tickets", data, { outputs: ["kind", "severity", "refund", "urgent", "tags"] });
d.outputs?.urgent.p;          // a noul's P(true)
d.outputs?.refund.value;      // a number's expected value
d.outputs?.severity.applies;  // false: a bug's severity does not arise for a billing case
d.outputs?.tags.outcome;      // a many output's list
```

## Ada versions

Every model version runs one Ada version, named `ada-<major>-<minor>` (`-beta` for a beta): `ada-1-0` is the
latest stable today, `ada-1-1-beta` a beta. A model's answers are always computed by its own Ada version; moving
to another is your choice, made with a backtest in front of you.

```ts
const { latest_stable, versions } = await ada.ada.versions();  // newest first: name, status, dates, notes, your models on it
const tickets = await ada.createModel("tickets", spec);        // the latest stable; { ada: "ada-1-1-beta" } to opt in to a beta
const info = await tickets.info();                             // info.ada, info.ada_status, info.ada_notice; each of versions() has .ada too

const bt = await tickets.backtest([], { ada: "ada-1-1-beta" }); // the active spec, learned and scored on that Ada
console.log(bt.result.active.cost, "->", bt.result.candidates[0].cost);
const moved = await tickets.upgrade({ ada: "ada-1-1-beta", note: "2 fewer wrong on the last 200", backtest: bt.id });
await tickets.activate(info.version);                          // and back, on the Ada it ran before
```

`upgrade()` with no `ada` moves to the latest stable; an older version is a downgrade, allowed while it is kept.
A beta is never the default. A deprecated version still answers until its end date, then the model is moved to the
latest stable for you (never left unable to answer); while it runs one, or just after it was moved, the client calls
`new Ada({ onWarning })` (default `console.warn`, once per client and notice). A name refused is never substituted:
`AdaVersionUnknownError`, `AdaVersionRetiredError`, `AdaVersionDeprecatedError` (for a new model or as an upgrade's
target), `AdaBetaClosedError`, `AdaVersionUnavailableError`, each with `ada` and `latest` (the latest stable, the fix).

The SDK speaks contract `SUPPORTED_CONTRACT` (5) and was made against `SUPPORTED_ADA` (`ada-1-0`, `ada-1-1-beta`);
newer names the server lists work as they are. A server that speaks a newer contract is refused, never read
half-understood: `ClientTooOldError` (`contract`, `supported`), saying to `npm install @glyphh-ai/glyphh@latest`.

| | |
|---|---|
| `Ada` | `decide(model, data, { output, outputs, include: ["facts"], clearance })` (`POST /v1/decide`); `beam(start, hops, { width, values, miss, clearance })` (`POST /v1/beam`: a chain of models, one's outcome the next's question, one read per hop); `models()`, `model(name)`, `createModel(name, spec, { ada })`, `deleteModel(name)`; `ada.versions()`, `ada.latestStable()`; `job(id)` (its `stage`: what it is doing now), `wait(job, { timeout, onProgress })`, `cancelJob(job)` (ends `failed`, `E_CANCELLED`), `download(job)`; `usage()` |
| `AdaModel` | `info()` (`ada`, `ada_status`, `ada_notice`), `spec()`, `setSpec(spec, { note, backtest })`, `settings()` and `settings(changes, { note, backtest })`, `versions()` (each with `ada`, `kernel`), `activate(version)`, `upgrade({ ada, note, backtest, wait })`, `delete()`; `recordMany(cases)` (a thousand a request, in chunks), `grade(id, value, { output })`, `forget(id)`; `decide(data, ...)`; `learn()`, `learnJob()`, `calibrate()`, `backtest(candidates, { ada, holdout, output })`; `importFile(path or bytes, { format, mapping, partial, learn })`, `export({ format, to })` |
| `Decision` | `outcome`, `probabilities`, `expected_cost`, `ask`, `receipts`, `facts`, `outputs`, `model`, `version`, `ada`; reads as 3.0's `Result` too (`status`, `data`) |
| `Beam` | `outcome` (the heaviest end), `p` (its share of the mass that arrived), `ends`, `paths` (each end's likeliest path: `value`, `p`, `trail_p`, `steps`), `lost`, `hops` (each `model`, `version`), `ada`, `data`; a hop is a `BeamHop` `{model, role, fixed?, output?}` |
| `AdaVersions` | `latest_stable`, `contract`, `versions` (each `name`, `kernel`, `status`, `beta`, `open`, `released`, `deprecated`, `ends`, `changes_answers`, `aliases`, `summary`, `notes`, `models`) |
| `Job` | `id`, `model`, `kind`, `state` (`awaiting`, `queued`, `running`, `done`, `failed`), `percent`, `result`, `error`, `download`, `upload` |
| `Usage` | `plan`, `month` (YYYY-MM, UTC), `resets_at` (YYYY-MM-DD), `models`, `precedents` (`used`, `max`), `requests` (`used`, `max`, `over`, `overage`: past the month metered on Basic, Pro and Team, refused on Free), `requests_per_second`; `null` is by contract, no cap |
| `AdaError` | `code`, `message`, `status`, `detail`, `retryAfter`, `traceId`; typed by code: `AuthError`, `LimitError` (`reason`, `used`, `max`, `plan`, `upgrade`, `resetsAt`), `RateError` (`retryAfter` from Retry-After, `max`; waited out while the retry deadline allows), `InvalidError`, `ModelMissingError`, `JobMissingError`, `SpecError`, `SpecLimitError`, `SpecReadingError`, `FewRolesError`, `MappingError`, `BusyError`, `NotReadyError`, `NoChangeError`, `IdempotencyError`, `VersionGoneError`, `AdaTimeoutError`, `UnavailableError`, `JobFailedError` (a job that ended `failed`), `AdaVersionError` and its kinds (above), `ClientTooOldError` |

Every call that runs long is a job, waited for with its progress unless `{ wait: false }`. Every write carries an
`Idempotency-Key`, so the client sends again what is safe to: a read, or a write, while Ada is unreachable for a
moment (`E_UNAVAILABLE`, `E_TIMEOUT`, a 502 to 504), and anything refused with 429, with backoff and `Retry-After`,
for up to `new Ada({ retryDeadline })` seconds (default 30; 0: never).

SDK 3.0's calls still work: `record`, `query`, `facts`, `probabilities`, `learn` and `call(fn, inputs)` go through
`POST /v1/runs` and answer a `Result` (`run_id`, `status`, `data`, ...). The cloud answers every run at once, so a
decision never waits for input: it says `ask`.

The API and its answers' shapes are in [`contract/contract.json`](https://github.com/glyphh-ai/glyphh/tree/main/contract).

## Your local runtime: programs and CLIs

`Runtime` is a client for rrotor, the runtime you install on your own machine (a Docker image, bound to
`127.0.0.1:7777`; the glyphh plugin's `rrotor` skill installs it from Claude). It is not Ada Cloud: it hosts your
**programs** (a `glyphh.json` manifest and `program.py`, sandboxed, with a local secrets vault, cron schedules, a
SQLite database and approvals) and your **CLIs** (a kind of program, `"kind": "cli"`, run one command at a time in
the same sandbox). rrotor is complete without a licence; one from Glyphh adds only signing in through Glyphh,
Glyphh-managed connections and the catalogue review on Glyphh, and rrotor reads it from its own environment and files
(`RROTOR_LICENCE`, `/data/licence.key`), not from this client. rrotor 1.1.0's connections (glyphh.json's
`connections`, called with `ctx.connection(name)`), hooks (`on: [{hook: true}]`) and the triggers' dead letter are
here too: `connections`, `testConnection`, `hook`, `dead` and `replay`.

```ts
import { Runtime } from "@glyphh-ai/glyphh";

const rt = new Runtime();                          // RROTOR_URL or http://127.0.0.1:7777; RROTOR_TOKEN or ~/.glyphh/rrotor/token
await rt.deploy({ path: "./daily_sales" });         // the folder's HEAD commit (Node), or { repo, commit, token? }
let run = await rt.call("daily_sales", "start", { day: "2026-10-30" });
if (run.status === "needs_approval") run = await rt.approve(run.run_id);   // only on the person's yes
await rt.setSecret("github", "GH_TOKEN", token);   // kept encrypted on the runtime; never read back
const out = await rt.runCli("github", ["pr", "list"]);   // out.data.exit_code, stdout, stderr
```

| | |
|---|---|
| `Runtime` | `programs()`, `program(name)`, `deploy({ path, commit? } \| { repo, commit, token? } \| { bundle, commit })`; `call(program, fn, inputs, { version, clearance })`, `resume(runId, answer)`, `approve(runId, approved?)`, `cancel(runId)`, `run(runId)`, `log(runId)`, `approvals()`; `secrets(program)`, `setSecret`, `deleteSecret`; `schedules()`, `pauseSchedule`, `resumeSchedule`; `clis()`, `runCli(cli, args, { stdin, files })`; `connections(program?)`, `testConnection(program, connection)`; `hook(program, fn, eventId, data?)`, `dead(program?)`, `replay(event)`; `logs({ follow, program, run, level, origin, stream, since, limit, poll })`; `licence()`, `health()`; `setLicence(key)` (deprecated: a rrotor before 0.11.0's); `Rrotor` is `Runtime` |
| `Run`, `CliOutput`, `RunInfo`, `Program`, `ProgramVersion`, `Approval`, `Secret`, `Schedule`, `Cli`, `Connection`, `ConnectionTest`, `HookQueued`, `DeadEvent`, `Licence` (`LegacyLicence`: before 0.11.0) | The API's answers, typed |
| `RrotorError` | An `AdaError` too; typed by code: `RrotorAuthError`, `RrotorForbiddenError`, `LocalOnlyError`, `ProgramMissingError`, `FunctionMissingError`, `RunMissingError`, `ScheduleMissingError`, `ManifestError`, `DeployError`, `InputsError`, `RunStateError`, `NotProgramError`, `NotCliError`, `CliDeniedError`, `NotHeadError`, `LicenceError`, `NotInPlanError`; `E_UNREACHABLE` when rrotor is not running |

Reads are sent again while rrotor is unreachable for a moment; a write never is. A self-hosted rrotor is
`new Runtime({ url: "https://rrotor.example.com", token: "<a runtime key>" })`. Its shapes are in
[`contract/runtime.json`](https://github.com/glyphh-ai/glyphh/tree/main/contract), apart from Ada's contract.

## Wiring programs and models into your application

A rrotor is any of: your local one, a self-hosted one, or a Glyphh-hosted one at `https://<slug>.glyphh.app`. Give
`Runtime` its address and a token: its runtime key, or a Glyphh sign-in token (the rrotor checks it with Glyphh).

A web app calling a program, and waiting for a run that asks a person first:

```ts
import { Runtime } from "@glyphh-ai/glyphh";

const rt = new Runtime({ url: "https://acme.glyphh.app", token: process.env.RROTOR_TOKEN });

app.post("/refunds/:order", async (req, res) => {           // your web app's route
  const run = await rt.call("refunds", "start", { order: req.params.order });
  if (run.status === "needs_input" || run.status === "needs_approval") {
    return res.json({ run: run.run_id, ask: run.prompt }); // answered later with rt.resume(run.run_id, answer)
  }
  res.json({ status: run.status, data: run.data });
});

const done = await rt.wait(runId);                          // done, failed, expired or cancelled: the last Result
const { status } = await rt.run(runId);                     // a run's status
const lines = await rt.log(runId);                          // and its log
```

Ada models are one client whichever hosts them: `rt.ada` for the models a rrotor hosts, `new Ada()` for the ones
Glyphh hosts (`https://ada.glyphh.ai`, an API key). The calls are the same:

```ts
import { Ada, Runtime } from "@glyphh-ai/glyphh";

const onRrotor = new Runtime({ url: "https://acme.glyphh.app", token }).ada;
const onGlyphh = new Ada({ key: "glyphh_ak_..." });

for (const ada of [onRrotor, onGlyphh]) {
  const d = await ada.decide("tickets", { ticket: { what: { plan: "pro", text: "charged twice" } } });
  console.log(d.outcome, d.ask);
}
```

| | |
|---|---|
| `Runtime` | `programs()`, `call(program, fn, inputs)` (a `Run`: done, needs_input, needs_approval or failed, with `data`), `resume(runId, answer)`, `run(runId)`, `log(runId)`, `wait(run, { timeout, poll })` (the run's last `Run` once it ends, default timeout 1200 s; `RrotorError` `E_TIMEOUT` past it, the run going on); `ada`: the `Ada` client for the models it hosts |
| `Ada` | `models()`, `decide(model, data)`; `model(name)`'s `query(data)`, `record(data, outcome)`, `grade(id, value)` |

## A rrotor's logs

The admin of a rrotor (its local token, or an admin's key) reads its tail: the daemon's lines, its runs' log lines and
its audit events, each with its cursor `seq`. `logs()` reads them once; `{ follow: true }` goes on with the lines
after the last until you `break`. Narrow by `program`, `run`, `level` (at least), `origin` (who started the work) and
`stream` (`daemon`, `run`, `audit`). `Rrotor` is `Runtime` by the product's name.

```ts
import { Rrotor } from "@glyphh-ai/glyphh";

for await (const line of new Rrotor({ url: "https://acme.glyphh.app", token: key }).logs({ follow: true, level: "warning" })) {
  console.log(line.seq, line.stream, line.message ?? line.event);
}
```

A rrotor that keeps no tail (`RROTOR_LOG_RING=0`) refuses with `E_LOGS_OFF`, at once. From a shell, the Python
package's `glyphh rrotor logs -f` prints the same lines, one JSON line each.

## License

MIT (`LICENSE`).
