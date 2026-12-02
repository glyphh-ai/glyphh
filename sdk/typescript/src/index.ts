/**
 * @glyphh-ai/glyphh — Ada, where you run it (for example your rrotor), for one API key. Every call is one request to
 * Ada's API (a job-backed call: one request, then its job's progress), with the key as the bearer. No address is built
 * in: it is `options.url`, else GLYPHH_ADA_URL; with neither, `new Ada()` throws AdaError E_CONFIG.
 *
 *     const ada = new Ada();                                 // GLYPHH_ADA_URL and GLYPHH_API_KEY from the environment
 *     const d = await ada.decide("tickets", { ticket: { ... } });
 *     if (d.ask) await sendToAPerson(d);                     // d.outcome is the best guess, for them to see
 *     else act(d.outcome);
 */

/**
 * The contract (contract/contract.json) this SDK speaks. A server that speaks a newer one (its Glyphh-Contract header,
 * or /v1/ada's `contract`) is refused with ClientTooOldError, asking for the SDK to be upgraded.
 */
export const SUPPORTED_CONTRACT = 5;
/**
 * The Ada versions this release was made and tested against. Any other name the server lists is sent as it is: the
 * server's registry decides (`ada.ada.versions()`); an unknown one is refused there, never substituted.
 */
export const SUPPORTED_ADA: readonly string[] = ["ada-1-0", "ada-1-1-beta"];
const CONTRACT_HEADER = "glyphh-contract";
const NOTICE_HEADER = "glyphh-ada-notice";
/** How long, in seconds, a call keeps retrying what is safe to send again before it throws. */
export const RETRY_DEADLINE = 30;
/** How long, in seconds, waiting for a job lasts before it throws (the job goes on; wait for it again by its id). */
export const JOB_TIMEOUT = 3600;
/** The longest pause, in seconds, between two looks at a job. */
export const POLL = 2;
/** Cases one record_many request carries; recordMany sends more in chunks of this many. */
export const RECORD_MANY_MAX = 1000;
/** An Ada model's functions that only read: safe to send again when Ada could not be reached. */
export const READS: readonly string[] = ["query", "facts", "probabilities", "decide", "beam"];
/** An import's format by its file's extension. */
export const FORMATS: Record<string, string> = {
  ".jsonl": "jsonl",
  ".ndjson": "jsonl",
  ".csv": "csv",
  ".sqlite": "ada_sqlite",
  ".db": "ada_sqlite",
  ".zip": "jsonl",
};

export type Status = "done" | "needs_input" | "needs_approval" | "failed" | "expired" | "cancelled";
export type Data = Record<string, unknown>;

/** What a run answered (`POST /v1/runs`, SDK 3.0's call shape). Ada Cloud answers every run at once, `done`. */
export interface Result<T = unknown> {
  run_id: string;
  model: string;
  version: number;
  function: string;
  status: Status;
  data: T;
  step: string | null;
  prompt: string | null;
  seconds: number;
}

export interface Receipt {
  id: string;
  sim: number;
  outcome: string | null;
  hash: string;
  author: string | null;
}

/** What an Ada model's `query` answers. Trust `top` when `sufficient` and `confidence` clears your bar. */
export interface Answer {
  sufficient: boolean;
  confidence: number;
  support: number;
  count: number;
  top: string | null;
  outcomes: Record<string, number>;
  receipts: Receipt[];
}

/**
 * A named output's outcome by its kind (Ada kernel 3.15.0): a choice's or score's value, a noul's true/false, a
 * number, a many output's list of values.
 */
export type Outcome = string | boolean | number | string[];

/** One output's decision. */
export interface Decided {
  /** The outcome of least expected cost (a many output's: a list); when `ask`, the best guess, for the person to see. */
  outcome: string | string[] | null;
  /** A noul's P(true). */
  p?: number;
  /** A number's expected value. */
  value?: number;
  /** A score's expected level (0 = the first). */
  level?: number;
  /** A union's branch: false when the output it hangs on was decided an outcome that leaves it out (not asked). */
  applies?: boolean;
  expected_cost: number | null;
  probabilities: Record<string, number>;
  /** A person should decide instead: nothing is known, asking is cheaper, or the top probability is under the spec's bar. */
  ask: boolean;
  receipts: Receipt[];
  /** The nearest fact tree, when asked for (`include: ["facts"]`). */
  facts?: unknown[];
}

/**
 * `POST /v1/decide`: one call, one typed answer, from the model's active version. `outputs` when several outputs
 * were decided at once. It reads as a 3.0 `Result` too: `status` "done" and `data` (the answer as sent).
 */
export interface Decision extends Decided {
  model: string;
  version: number;
  /** The Ada version that answered (contract 5); "" from an older server. */
  ada: string;
  outputs?: Record<string, Decided>;
  status: "done";
  data: Data;
}

/** One hop of a beam: the model asked, the role the beam's value is placed in, the roles fixed beside it. */
export interface BeamHop {
  model: string;
  /** `layer.segment.role`: where the value the beam holds goes. */
  role: string;
  /** Roles given the same value on every question of this hop. */
  fixed?: Record<string, unknown>;
  /** Which of the model's named outputs passes the mass on. */
  output?: string;
}

export interface BeamOptions {
  /** How many heaviest values are kept after every hop but the last (default 10). */
  width?: number;
  /** What a model that does not know spreads `miss` of its mass over; without it such a path ends, its mass lost. */
  values?: string[];
  /** 0..1 (default 0): the share of a hop's mass a model that does not know passes on over `values`. */
  miss?: number;
  clearance?: number;
}

/** One end's likeliest single path through the beam. */
export interface BeamPath {
  value: string;
  /** The end's share of the mass that arrived. */
  p: number;
  /** This path's own share. */
  trail_p: number;
  /** From the start to the end. */
  steps: string[];
}

/**
 * `POST /v1/beam` (SDK 3.10): a chain of models, one model's outcome the next model's question. `outcome` is the
 * heaviest end and `p` its share of the mass that arrived (null and 0 when none); `ends` every end's share;
 * `paths` each end's likeliest single path, best first; `lost` the mass that arrived nowhere; `hops` each model and
 * the version that answered; `ada` the last hop's Ada version. `data` is the answer as sent.
 */
export interface Beam {
  outcome: string | null;
  p: number;
  ends: Record<string, number>;
  paths: BeamPath[];
  lost: number;
  hops: { model: string; version: number }[];
  ada: string;
  data: Data;
}

export interface Link {
  url: string;
  expires_at: number;
}

export type JobState = "awaiting" | "queued" | "running" | "done" | "failed";

/** Work too long for a request (learn, calibrate, import, export, backtest, re-encode), as the server answers it. */
export interface Job<R = any> {
  id: string;
  model: string;
  kind: "learn" | "calibrate" | "import" | "export" | "reencode" | "backtest";
  state: JobState;
  percent: number;
  args: Data;
  result: R;
  error: { code: string; message: string; [k: string]: unknown } | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  made_by: string | null;
  /** What a running job is doing now, with its counts ("restating 41,000 of 52,000 precedents"); `cancelling` once
   * asked to stop. A cancelled job ends `failed`, its error `E_CANCELLED`. */
  stage?: string | null;
  /** A done export's one-hour download link. */
  download?: Link;
  /** An import's one-hour upload link, while it waits for its file. */
  upload?: Link;
}

/** A new version from a spec or settings change, or another made active: `job` when it re-encodes. */
export interface Change {
  version: number;
  active: boolean;
  job: Job | null;
}

/**
 * `GET /v1/usage`: what the org uses of Ada Cloud against its plan, in the calendar `month` counted (YYYY-MM, UTC),
 * which starts again on `resets_at` (YYYY-MM-DD): its live `models`, the `precedents` they hold, its `requests`, and
 * the calls a second the plan allows. A null `max` (or `requests_per_second`) is by contract: no cap.
 */
export interface Usage {
  plan: string;
  month: string;
  resets_at: string;
  models: number;
  precedents: { used: number; max: number | null };
  /**
   * Reads this month (decide, query, probabilities, facts; a decide of several outputs once per output). `overage`:
   * past the month they go on, metered (Basic, Pro, Team), `over` of them so far; else (Free) they are refused, LimitError
   * `requests`, until `resets_at`.
   */
  requests: { used: number; max: number | null; over: number; overage: boolean };
  requests_per_second: number | null;
  /** The org's Ada versions (contract 5), each with the org's models on it, and the latest stable. */
  ada?: AdaVersions;
}

export type AdaStatus = "stable" | "beta" | "deprecated" | "retired";

/**
 * What to tell the person about a model's Ada version: `upgrade` (a newer stable exists, `to`), `beta` (it runs a
 * beta), `deprecated` (its version ends on `ends`; it moves to `to` then), `moved` (it was moved off a retired one, to
 * `to`), `retired`.
 */
export interface AdaNotice {
  kind: "upgrade" | "beta" | "deprecated" | "moved" | "retired";
  message: string;
  to?: string;
  ends?: string;
}

/** A model as the server lists it (`models()`): its active version, precedents and the Ada version it runs. */
export interface ModelInfo {
  name: string;
  version?: number;
  precedents?: number;
  /** The Ada version its active version runs, e.g. ada-1-0 (contract 5). */
  ada?: string;
  [key: string]: unknown;
}

/** One model (`info()`, `createModel`'s `created`), with its Ada version, its status and what to tell the person. */
export interface Model extends ModelInfo {
  id: string;
  version: number;
  precedents: number;
  created_at: string;
  spec: Data;
  ada: string;
  ada_status: AdaStatus;
  ada_notice: AdaNotice | null;
}

/** One version of a model (`versions()`): who made it and why, which is active, and the Ada it was made with. */
export interface ModelVersion {
  version: number;
  active: boolean;
  note?: string | null;
  made_by?: string | null;
  /** The Ada version it was made and learned with (the name), and the exact kernel release. */
  ada: string;
  kernel: string;
  [key: string]: unknown;
}

/** One Ada version (`GET /v1/ada`). */
export interface AdaVersion {
  name: string;
  /** The kernel release: shown only in a release's details. */
  kernel: string;
  status: AdaStatus;
  beta: boolean;
  /** A beta still open to new models. */
  open: boolean;
  released: string;
  deprecated: string | null;
  ends: string | null;
  /** Against the version before it. */
  changes_answers: boolean;
  aliases: string[];
  summary: string;
  notes: string;
  /** How many of the org's models run it. */
  models: number;
}

/** `GET /v1/ada`: every Ada version, newest first, the latest stable (the default) and the server's contract. */
export interface AdaVersions {
  latest_stable: string;
  contract: number;
  versions: AdaVersion[];
}

/** An upgrade: a new version of the active spec on another Ada, re-encoded by `job`; active once it is done. */
export interface Upgrade extends Change {
  ada: string;
  from: string;
}

/** A model on a deprecated Ada version, or just moved off a retired one (the server's Glyphh-Ada-Notice). */
export interface AdaWarning {
  kind: string;
  message: string;
}

/**
 * Sends one request; give your own to use another HTTP client. Answer the headers for Retry-After; `raw`, the body's
 * bytes, for a download (else `body` is encoded).
 */
export type Transport = (
  method: string,
  url: string,
  headers: Record<string, string>,
  body?: string | Uint8Array,
) => Promise<{ status: number; body: string; headers?: Record<string, string>; raw?: Uint8Array }>;

export type Progress = (job: Job) => void;

export interface AdaOptions {
  /** Where Ada answers; else GLYPHH_ADA_URL. With neither, AdaError E_CONFIG: no address is built in. */
  url?: string;
  /** An API key; else GLYPHH_API_KEY. */
  key?: string;
  transport?: Transport;
  /** Seconds a call keeps retrying what is safe to send again; 0: never. Default 30. */
  retryDeadline?: number;
  /**
   * Told when a model runs a deprecated Ada version, or was just moved off a retired one: once per client and notice.
   * Default `console.warn`.
   */
  onWarning?: (warning: AdaWarning) => void;
  /** @internal The tests' clock: seconds now, and a wait of so many seconds. */
  clock?: { now(): number; sleep(seconds: number): Promise<void> };
}

export interface WaitOptions {
  /** Wait for the job to end (default); false answers it as it stands. */
  wait?: boolean;
  /** Seconds; default an hour. */
  timeout?: number;
  /** Gets the job each time it is looked at. */
  onProgress?: Progress;
}

// Refusals

/** Ada refused, or could not be reached: `code` is the server's (E_AUTH, E_LIMIT, ...), or E_UNREACHABLE / E_CONFIG. */
export class AdaError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status = 0,
    /** The rest of the refusal: reason, used, max, limit, path, job, trace_id, ... */
    readonly detail: Record<string, unknown> = {},
    /** Seconds, when the server said when to ask again (Retry-After). */
    readonly retryAfter?: number,
  ) {
    super(message);
    this.name = "AdaError";
  }

  /** Quote it to support. */
  get traceId(): string | undefined {
    return this.detail.trace_id as string | undefined;
  }
}

/** E_AUTH (401): no key, or not a live API key. */
export class AuthError extends AdaError {
  override name = "AuthError";
}
const str = (value: unknown) => (typeof value === "string" ? value : undefined);
const num = (value: unknown) => (typeof value === "number" ? value : undefined);

/**
 * E_LIMIT (403): the plan's limit is reached. `reason` names it: `requests` (the month's reads are used on a plan that
 * is not metered, Free: `plan`, the plan to `upgrade` to, null when only a contract reads more, and `resetsAt`,
 * YYYY-MM-DD, when they start again), `precedents` (a write past the plan's precedents: `detail.adding`), or `cases`
 * (413, recordMany past 1,000). `used` and `max` say where the org stands.
 */
export class LimitError extends AdaError {
  override name = "LimitError";
  get reason(): string | undefined {
    return str(this.detail.reason);
  }
  get used(): number | undefined {
    return num(this.detail.used);
  }
  get max(): number | undefined {
    return num(this.detail.max);
  }
  get plan(): string | undefined {
    return str(this.detail.plan);
  }
  /** The self-serve plan that reads more (Billing on the platform, or the connector's upgrade tool); null: talk to sales. */
  get upgrade(): string | null | undefined {
    return this.detail.upgrade === null ? null : str(this.detail.upgrade);
  }
  /** When the month's requests start again, YYYY-MM-DD (UTC). */
  get resetsAt(): string | undefined {
    return str(this.detail.resets_at);
  }
}
/**
 * E_RATE (429): more calls a second than the plan allows (Free 5, Pro 50, Team 200), the org's together. The client
 * waits `retryAfter` seconds (the Retry-After header, else the body's `retry_after`) and asks again while its deadline
 * allows; thrown after that. `max` is the plan's calls a second.
 */
export class RateError extends AdaError {
  override name = "RateError";
  get max(): number | undefined {
    return num(this.detail.max);
  }
}
/** E_INVALID: the request is not valid (`detail.problems`), or a string holds NUL. */
export class InvalidError extends AdaError {
  override name = "InvalidError";
}
/** E_TOO_LARGE (413): a body over its bound. */
export class TooLargeError extends AdaError {
  override name = "TooLargeError";
}
/** E_MODEL_MISSING (404). */
export class ModelMissingError extends AdaError {
  override name = "ModelMissingError";
}
/** E_JOB_MISSING (404). */
export class JobMissingError extends AdaError {
  override name = "JobMissingError";
}
/** E_PRECEDENT_MISSING (404). */
export class PrecedentMissingError extends AdaError {
  override name = "PrecedentMissingError";
}
/** E_VERSION_MISSING (404). */
export class VersionMissingError extends AdaError {
  override name = "VersionMissingError";
}
/** E_SPEC (422): the kernel refused the spec, or data that does not fit it; `detail.path` says where. */
export class SpecError extends AdaError {
  override name = "SpecError";
}
/** E_SPEC_LIMIT: past a cloud bound on a spec (`detail.limit`, `detail.max`). */
export class SpecLimitError extends SpecError {
  override name = "SpecLimitError";
}
/** E_SPEC_READING (422): the new spec reads a role's values differently; make a new model and import into it. */
export class SpecReadingError extends SpecError {
  override name = "SpecReadingError";
}
/** E_FEW_ROLES (422): a model over 100,000 precedents asked with under half its voting roles. */
export class FewRolesError extends AdaError {
  override name = "FewRolesError";
}
/** E_MAPPING (422): an import's CSV header the spec cannot take. */
export class MappingError extends AdaError {
  override name = "MappingError";
}
/** E_IMPORT (422): the import's file is not what its format says. */
export class ImportRefusedError extends AdaError {
  override name = "ImportRefusedError";
}
/** E_BACKTEST (422): nothing to hold out. */
export class BacktestError extends AdaError {
  override name = "BacktestError";
}
/** E_BUSY (409): an import or re-encode is open on the model (`detail.job`). */
export class BusyError extends AdaError {
  override name = "BusyError";
}
/** E_NOT_READY (409): that version is still being made. */
export class NotReadyError extends AdaError {
  override name = "NotReadyError";
}
/** E_NO_CHANGE (409): the spec or settings are the active version's already. */
export class NoChangeError extends AdaError {
  override name = "NoChangeError";
}
/** E_IDEMPOTENCY (409): this Idempotency-Key was sent before with another body. */
export class IdempotencyError extends AdaError {
  override name = "IdempotencyError";
}
/** E_CONFLICT (409). */
export class ConflictError extends AdaError {
  override name = "ConflictError";
}
/** E_VERSION_GONE (410): the version's store was dropped. */
export class VersionGoneError extends AdaError {
  override name = "VersionGoneError";
}
/** E_EXPIRED: an import whose file never came while its upload link worked. */
export class ExpiredError extends AdaError {
  override name = "ExpiredError";
}
/** E_TIMEOUT (504), or a wait for a job past its timeout (the job goes on). */
export class AdaTimeoutError extends AdaError {
  override name = "AdaTimeoutError";
}
/** E_UNAVAILABLE (503): Ada is unreachable for a moment; retried while the deadline allows. */
export class UnavailableError extends AdaError {
  override name = "UnavailableError";
}
/** A job ended `failed`: `code` and `message` are its error's; `detail.job` is the job. */
export class JobFailedError extends AdaError {
  override name = "JobFailedError";
}
/**
 * An Ada version refused (contract 5). `ada` is the name asked for, `latest` the latest stable, which the server names
 * as the fix: `ada.ada.versions()` lists them all.
 */
export class AdaVersionError extends AdaError {
  override name = "AdaVersionError";
  get ada(): string | undefined {
    return str(this.detail.ada);
  }
  get latest(): string | undefined {
    return str(this.detail.latest);
  }
}
/** E_ADA_UNKNOWN (422): no Ada version has that name. Never substituted. */
export class AdaVersionUnknownError extends AdaVersionError {
  override name = "AdaVersionUnknownError";
}
/** E_ADA_RETIRED (410): retired, so it cannot be chosen or made live again (its models were moved to `latest`). */
export class AdaVersionRetiredError extends AdaVersionError {
  override name = "AdaVersionRetiredError";
}
/** E_ADA_DEPRECATED (422): still answers for its models, but cannot be chosen for a new model or as an upgrade's target. */
export class AdaVersionDeprecatedError extends AdaVersionError {
  override name = "AdaVersionDeprecatedError";
}
/** E_ADA_BETA (422): that beta is closed to new models (its models run on). */
export class AdaBetaClosedError extends AdaVersionError {
  override name = "AdaBetaClosedError";
}
/** E_ADA_UNAVAILABLE (503): the model's Ada version is not on this deploy. Not retried: tell support, quoting `traceId`. */
export class AdaVersionUnavailableError extends AdaVersionError {
  override name = "AdaVersionUnavailableError";
}
/**
 * E_CLIENT_TOO_OLD: the server speaks a newer contract (`contract`) than this SDK (`supported`): upgrade the SDK. Thrown
 * rather than reading answers whose shape the SDK does not know.
 */
export class ClientTooOldError extends AdaError {
  override name = "ClientTooOldError";
  get contract(): number | undefined {
    return num(this.detail.contract);
  }
  get supported(): number | undefined {
    return num(this.detail.supported);
  }
}

export const TYPED: Record<string, typeof AdaError> = {
  E_AUTH: AuthError,
  E_UNAUTHORIZED: AuthError,
  E_LIMIT: LimitError,
  E_RATE: RateError,
  E_INVALID: InvalidError,
  E_TOO_LARGE: TooLargeError,
  E_MODEL_MISSING: ModelMissingError,
  E_JOB_MISSING: JobMissingError,
  E_PRECEDENT_MISSING: PrecedentMissingError,
  E_VERSION_MISSING: VersionMissingError,
  E_SPEC: SpecError,
  E_SPEC_LIMIT: SpecLimitError,
  E_SPEC_READING: SpecReadingError,
  E_FEW_ROLES: FewRolesError,
  E_MAPPING: MappingError,
  E_IMPORT: ImportRefusedError,
  E_BACKTEST: BacktestError,
  E_BUSY: BusyError,
  E_NOT_READY: NotReadyError,
  E_NO_CHANGE: NoChangeError,
  E_IDEMPOTENCY: IdempotencyError,
  E_CONFLICT: ConflictError,
  E_VERSION_GONE: VersionGoneError,
  E_EXPIRED: ExpiredError,
  E_TIMEOUT: AdaTimeoutError,
  E_UNAVAILABLE: UnavailableError,
  E_ADA_UNKNOWN: AdaVersionUnknownError,
  E_ADA_RETIRED: AdaVersionRetiredError,
  E_ADA_DEPRECATED: AdaVersionDeprecatedError,
  E_ADA_BETA: AdaBetaClosedError,
  E_ADA_UNAVAILABLE: AdaVersionUnavailableError,
  E_CLIENT_TOO_OLD: ClientTooOldError,
};

const BY_STATUS: Record<number, string> = { 401: "E_AUTH", 402: "E_LIMIT", 404: "E_NOT_FOUND", 429: "E_RATE" };
const TRANSIENT = ["E_UNREACHABLE", "E_UNAVAILABLE", "E_TIMEOUT"];
/** Refusals that asking again cannot change: a kernel this deploy lacks (503), a server newer than the SDK. */
const NEVER_AGAIN = ["E_ADA_UNAVAILABLE", "E_CLIENT_TOO_OLD"];

/** The refusal to read a newer contract than this SDK's, or undefined. */
export function tooOld(contract: unknown): ClientTooOldError | undefined {
  const n = typeof contract === "string" && contract.trim() !== "" ? Number(contract) : contract;
  if (typeof n !== "number" || !Number.isInteger(n) || n <= SUPPORTED_CONTRACT) return undefined;
  return new ClientTooOldError(
    "E_CLIENT_TOO_OLD",
    `Ada speaks contract ${n}; this @glyphh-ai/glyphh speaks contract ${SUPPORTED_CONTRACT}. Upgrade it: npm install @glyphh-ai/glyphh@latest.`,
    0,
    { contract: n, supported: SUPPORTED_CONTRACT },
  );
}

/** Retry-After as seconds: a number of them, or an HTTP date. */
export function retryAfter(value: string | undefined): number | undefined {
  if (!value) return undefined;
  const n = Number(value);
  if (value.trim() !== "" && Number.isFinite(n)) return Math.max(0, n);
  const at = Date.parse(value);
  return Number.isNaN(at) ? undefined : Math.max(0, (at - Date.now()) / 1000);
}

/**
 * Refused before anything ran (429): any call. Ada unreachable for a moment (E_UNREACHABLE, E_UNAVAILABLE,
 * E_TIMEOUT, a proxy's 502, 503, 504): a call safe to send again, a read or a write carrying an Idempotency-Key.
 */
function retryable(err: AdaError, safe: boolean): boolean {
  if (NEVER_AGAIN.includes(err.code)) return false;
  if (err.status === 429) return true;
  return safe && (TRANSIENT.includes(err.code) || [502, 503, 504].includes(err.status));
}

function asDecided(body: Data): Decided {
  const out: Decided = {
    outcome: (body.outcome as string | string[] | null | undefined) ?? null,
    expected_cost: (body.expected_cost as number | null | undefined) ?? null,
    probabilities: (body.probabilities as Record<string, number> | undefined) ?? {},
    ask: Boolean(body.ask),
    receipts: (body.receipts as Receipt[] | undefined) ?? [],
  };
  if (body.facts !== undefined) out.facts = body.facts as unknown[];
  for (const k of ["p", "value", "level"] as const) if (typeof body[k] === "number") out[k] = body[k] as number;
  if (typeof body.applies === "boolean") out.applies = body.applies;
  return out;
}

/** A `POST /v1/decide` answer as a Decision. */
export function asDecision(body: Data): Decision {
  const decision: Decision = {
    ...asDecided(body),
    model: String(body.model ?? ""),
    version: Number(body.version ?? 0),
    ada: String(body.ada ?? ""),
    status: "done",
    data: body,
  };
  const outputs = body.outputs as Record<string, Data> | undefined;
  if (outputs !== undefined) {
    decision.outputs = Object.fromEntries(Object.entries(outputs).map(([k, v]) => [k, asDecided(v)]));
    if (!("ask" in body)) decision.ask = Object.values(decision.outputs).some((d) => d.ask);
  }
  return decision;
}

/** A `POST /v1/beam` answer as a Beam. */
export function asBeam(body: Data): Beam {
  return {
    outcome: (body.outcome as string | null | undefined) ?? null,
    p: Number(body.p ?? 0),
    ends: { ...((body.ends as Record<string, number> | undefined) ?? {}) },
    paths: [...((body.paths as BeamPath[] | undefined) ?? [])],
    lost: Number(body.lost ?? 0),
    hops: [...((body.hops as { model: string; version: number }[] | undefined) ?? [])],
    ada: String(body.ada ?? ""),
    data: body,
  };
}

function refusal(status: number, text: string, headers: Record<string, string>): AdaError {
  let parsed: unknown = {};
  try {
    parsed = text ? JSON.parse(text) : {};
  } catch {
    parsed = {};
  }
  const err = ((parsed as { error?: Record<string, unknown> } | null)?.error ?? {}) as Record<string, unknown>;
  const { code, message, ...detail } = err;
  const named = (code as string | undefined) ?? BY_STATUS[status] ?? "E_RUNTIME";
  return new (TYPED[named] ?? AdaError)(
    named,
    (message as string | undefined) ?? `Ada answered ${status}`,
    status,
    detail,
    // the header, else a refusal's own (E_RATE's retry_after)
    retryAfter(headers["retry-after"]) ?? num(detail.retry_after),
  );
}

/** An answer's JSON, or its refusal thrown as the typed error; an answer of a newer contract is refused first. */
function parsed<T>(status: number, text: string, headers: Record<string, string>): T {
  const old = tooOld(headers[CONTRACT_HEADER]);
  if (old) throw old;
  if (status >= 400) throw refusal(status, text, headers);
  try {
    return (text ? JSON.parse(text) : {}) as T;
  } catch {
    return {} as T;
  }
}

const realClock = {
  now: () => performance.now() / 1000,
  sleep: (seconds: number) => new Promise<void>((resolve) => setTimeout(resolve, seconds * 1000)),
};

function env(name: string): string | undefined {
  const p = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process;
  const value = p?.env?.[name];
  return value === "" ? undefined : value;
}

const fetchTransport: Transport = async (method, url, headers, body) => {
  const res = await fetch(url, body === undefined ? { method, headers } : { method, headers, body: body as BodyInit });
  const answered: Record<string, string> = {};
  res.headers.forEach((value, name) => (answered[name] = value));
  const raw = new Uint8Array(await res.arrayBuffer());
  return { status: res.status, body: new TextDecoder().decode(raw), headers: answered, raw };
};

function newKey(): string {
  const c = (globalThis as { crypto?: { randomUUID?: () => string } }).crypto;
  return c?.randomUUID ? c.randomUUID().replace(/-/g, "") : `${Date.now().toString(16)}${Math.random().toString(16).slice(2)}`;
}

function drop<T extends Record<string, unknown>>(values: T): Partial<T> {
  return Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined)) as Partial<T>;
}

const q = encodeURIComponent;

/** Node's file system, loaded only when a path is given (the SDK has no dependencies and runs in browsers too). */
type Files = { readFile(path: string): Promise<Uint8Array>; writeFile(path: string, data: Uint8Array): Promise<void> };
const FS = "node:fs/promises";
const files = async (): Promise<Files> => (await import(FS)) as Files;

/**
 * Where Ada answers, with no address built in: `url` when given, else GLYPHH_ADA_URL. With neither, an `AdaError`
 * (E_CONFIG) that says how to set it.
 */
export function adaUrl(url?: string): string {
  const found = (url || env("GLYPHH_ADA_URL") || "").trim().replace(/\/+$/, "");
  if (!found) {
    throw new AdaError(
      "E_CONFIG",
      "Where Ada answers is not set, and no address is built in: set GLYPHH_ADA_URL, or pass { url } to new Ada() (the address of where your Ada runs, for example your rrotor).",
    );
  }
  if (!/^https?:\/\//.test(found)) throw new AdaError("E_CONFIG", `Ada's address must start with http:// or https://: "${found}".`);
  return found;
}

/**
 * Ada, where you run it, for one API key. The address is `options.url`, else GLYPHH_ADA_URL; with neither, E_CONFIG.
 * Calls safe to send again (reads, and writes, which carry an Idempotency-Key) are retried
 * while Ada is unreachable for a moment, with backoff (Retry-After honoured), for up to `retryDeadline` seconds.
 */
export class Ada {
  readonly url: string;
  readonly retryDeadline: number;
  readonly #key: string;
  readonly #send: Transport;
  readonly #clock: { now(): number; sleep(seconds: number): Promise<void> };
  readonly #onWarning: (warning: AdaWarning) => void;
  readonly #noticed = new Set<string>();
  /** Ada's versions: `ada.versions()`. */
  readonly ada: AdaReleases;

  constructor(options: AdaOptions = {}) {
    this.url = adaUrl(options.url);
    this.#key = options.key ?? env("GLYPHH_API_KEY") ?? "";
    if (!this.#key) {
      throw new AdaError("E_CONFIG", "An API key is needed: set GLYPHH_API_KEY, or pass { key } (the key is made where your Ada runs).");
    }
    this.#send = options.transport ?? fetchTransport;
    this.retryDeadline = options.retryDeadline ?? RETRY_DEADLINE;
    this.#clock = options.clock ?? realClock;
    this.#onWarning = options.onWarning ?? ((w) => console.warn(`Glyphh Ada: ${w.kind}: ${w.message}`));
    this.ada = new AdaReleases(this);
  }

  /**
   * One request, sent again while it may be and the deadline allows. `read`: safe to send again (a GET by default);
   * a write with an `idempotencyKey` is safe too.
   */
  async call<T = unknown>(method: string, path: string, body?: unknown, read = method === "GET", idempotencyKey?: string): Promise<T> {
    const raw = body === undefined ? undefined : JSON.stringify(body);
    const safe = read || idempotencyKey !== undefined;
    const deadline = this.#clock.now() + this.retryDeadline;
    for (let attempt = 0; ; attempt++) {
      try {
        return await this.#once<T>(method, path, raw, idempotencyKey);
      } catch (e) {
        if (!(e instanceof AdaError) || !retryable(e, safe)) throw e;
        // Retry-After, else 0.25 s doubling to 2 s, jittered by up to half
        const wait = e.retryAfter ?? Math.min(2, 0.25 * 2 ** attempt) * (0.5 + Math.random() / 2);
        if (this.#clock.now() + wait > deadline) throw e;
        await this.#clock.sleep(wait);
      }
    }
  }

  /** A write to the cloud: it carries an Idempotency-Key (the caller's, or a new one), so it is made once. */
  write<T = unknown>(method: string, path: string, body?: unknown, idempotencyKey?: string): Promise<T> {
    return this.call<T>(method, path, body, false, idempotencyKey ?? newKey());
  }

  /** @internal One exchange with any URL (an upload or download link carries its own credential). */
  async exchange(
    method: string,
    url: string,
    headers: Record<string, string>,
    body?: string | Uint8Array,
  ): Promise<{ status: number; body: string; headers: Record<string, string>; raw?: Uint8Array }> {
    let answer: Awaited<ReturnType<Transport>>;
    try {
      answer = await this.#send(method, url, headers, body);
    } catch (e) {
      throw new AdaError("E_UNREACHABLE", `Ada could not be reached: ${(e as Error).message}`);
    }
    const got: Record<string, string> = {};
    for (const [k, v] of Object.entries(answer.headers ?? {})) got[k.toLowerCase()] = String(v);
    const out: { status: number; body: string; headers: Record<string, string>; raw?: Uint8Array } = {
      status: answer.status,
      body: answer.body,
      headers: got,
    };
    if (answer.raw !== undefined) out.raw = answer.raw;
    return out;
  }

  async #once<T>(method: string, path: string, raw: string | undefined, idempotencyKey: string | undefined): Promise<T> {
    const headers: Record<string, string> = { authorization: `Bearer ${this.#key}`, accept: "application/json" };
    if (raw !== undefined) headers["content-type"] = "application/json";
    if (idempotencyKey !== undefined) headers["idempotency-key"] = idempotencyKey;
    const answer = await this.exchange(method, `${this.url}${path}`, headers, raw);
    const body = parsed<T>(answer.status, answer.body, answer.headers);
    this.#notice(answer.headers[NOTICE_HEADER]);
    return body;
  }

  /** The server's Glyphh-Ada-Notice (`deprecated: ...`, `moved: ...`), told once per client and notice. */
  #notice(notice: string | undefined): void {
    if (!notice || this.#noticed.has(notice)) return;
    this.#noticed.add(notice);
    const at = notice.indexOf(": ");
    const warning = at > 0 ? { kind: notice.slice(0, at), message: notice.slice(at + 2) } : { kind: "notice", message: notice };
    try {
      this.#onWarning(warning);
    } catch {
      // a caller's handler never breaks the call
    }
  }

  // models

  /** The org's models: each one's name, active version, how many precedents it holds and its `ada`. */
  async models(): Promise<ModelInfo[]> {
    return (await this.call<{ models: ModelInfo[] }>("GET", "/v1/models")).models;
  }

  model(name: string): AdaModel {
    return new AdaModel(this, name);
  }

  /**
   * A model from its JSON spec, checked by the kernel and the cloud's bounds: version 1, empty. `ada`: the Ada version it
   * runs (`ada.versions()`); left out, the latest stable. A beta only by its name; a deprecated, retired, unknown or
   * closed one is refused (`AdaVersionError`). `created` is the answer.
   */
  async createModel(name: string, spec: Data, options: { ada?: string; idempotencyKey?: string } = {}): Promise<AdaModel> {
    const made = await this.write<Model>("POST", "/v1/models", drop({ name, spec, ada: options.ada }), options.idempotencyKey);
    return new AdaModel(this, name, made);
  }

  /** Delete a model and every precedent it holds. Not undone. */
  deleteModel(name: string): Promise<{ name: string; deleted: boolean }> {
    return this.write("DELETE", `/v1/models/${q(name)}?confirm=${q(name)}`);
  }

  // asking

  /**
   * The headline, `POST /v1/decide`: one call, one typed answer. `outputs` decides several of the model's named
   * outputs at once; `include: ["facts"]` adds the nearest fact tree; `clearance` reads with less than the key's.
   */
  async decide(model: string, data: Data, options: DecideOptions = {}): Promise<Decision> {
    const body = drop({ model, data, output: options.output, outputs: options.outputs, include: options.include, clearance: options.clearance });
    return asDecision(await this.call<Data>("POST", "/v1/decide", body, true));
  }

  /**
   * A chain of models, `POST /v1/beam`: one model's outcome is the next model's question. Each hop places the value
   * the beam holds in its `role` (`fixed` roles beside it) and passes the value's mass on by the model's calibrated
   * probabilities, summing where paths meet; `width` (default 10) keeps that many heaviest values between hops;
   * `values` with `miss` lets the chain pass through a model that does not know. A read: one read per hop against
   * the plan's month.
   */
  async beam(start: string, hops: BeamHop[], options: BeamOptions = {}): Promise<Beam> {
    const body = drop({ start, hops, width: options.width, values: options.values, miss: options.miss, clearance: options.clearance });
    return asBeam(await this.call<Data>("POST", "/v1/beam", body, true));
  }

  // jobs

  /** A job's state and progress. */
  job<R = any>(id: string): Promise<Job<R>> {
    return this.call("GET", `/v1/jobs/${q(id)}`);
  }

  /**
   * Stop a job (`POST /v1/jobs/{id}/cancel`). One not started ends at once; a running one stops at its next step,
   * within seconds, `stage` `cancelling` until then. It ends `failed` with `E_CANCELLED` (`wait` throws
   * JobFailedError), its message saying what of its work stays. Asking again answers the job as it stands; a job
   * that has already ended is refused, E_JOB_ENDED (409). (`cancel(runId)` stays the 3.0 call for a run.)
   */
  cancelJob<R = any>(job: Job<R> | string): Promise<Job<R>> {
    const id = typeof job === "string" ? job : job.id;
    return this.call("POST", `/v1/jobs/${q(id)}/cancel`, undefined, true);
  }

  /** Wait for a job to end: the done job, or `JobFailedError` with the job's own error. */
  async wait<R = any>(job: Job<R> | string, options: { timeout?: number; poll?: number; onProgress?: Progress } = {}): Promise<Job<R>> {
    let current = typeof job === "string" ? await this.job<R>(job) : job;
    const timeout = options.timeout ?? JOB_TIMEOUT;
    const deadline = this.#clock.now() + timeout;
    let pause = 0.25;
    for (;;) {
      options.onProgress?.(current);
      if (current.state === "failed") {
        const { code, message, ...rest } = current.error ?? { code: "E_JOB_FAILED", message: "" };
        throw new JobFailedError(code || "E_JOB_FAILED", message || `The ${current.kind} job failed.`, 0, { ...rest, job: current });
      }
      if (current.state === "done") return current;
      if (this.#clock.now() + pause > deadline) {
        throw new AdaTimeoutError(
          "E_TIMEOUT",
          `The ${current.kind} job ${current.id} did not end within ${timeout} s; it goes on: wait for it again by its id.`,
          0,
          { job: current.id },
        );
      }
      await this.#clock.sleep(pause);
      pause = Math.min(options.poll ?? POLL, pause * 2);
      current = await this.job<R>(current.id);
    }
  }

  /** A done export's file, by its job or its download URL: the link is its own credential, for an hour. */
  async download(job: Job | string): Promise<Uint8Array> {
    const url = typeof job === "string" ? job : job.download?.url;
    if (!url) throw new AdaError("E_INVALID", "This job has no download link: export, and wait for it to be done.");
    const answer = await this.exchange("GET", url, { accept: "*/*" });
    if (answer.status >= 400) throw refusal(answer.status, answer.body, answer.headers);
    return answer.raw ?? new TextEncoder().encode(answer.body);
  }

  /** The org's plan, its models, and the precedents they hold against its cap. */
  usage(): Promise<Usage> {
    return this.call("GET", "/v1/usage");
  }
}

/** Ada's versions, as `ada.ada`. */
export class AdaReleases {
  constructor(readonly client: Ada) {}

  /**
   * `GET /v1/ada`: every Ada version (name, status, dates, whether it changes answers, notes, the org's models on it),
   * newest first, and the latest stable. A server of a newer contract than the SDK's: `ClientTooOldError`.
   */
  async versions(): Promise<AdaVersions> {
    const body = await this.client.call<AdaVersions>("GET", "/v1/ada");
    const old = tooOld(body.contract);
    if (old) throw old;
    return body;
  }

  /** The name of the latest stable Ada version: the default for a new model, an upgrade and a backtest. */
  async latestStable(): Promise<string> {
    return (await this.versions()).latest_stable;
  }
}

export interface CallOptions {
  version?: number;
  /** Who asks, 0 to 1: the model's secured roles are cut from the answer below their weight. */
  clearance?: number;
  /** A named output; left out, the default one. */
  output?: string;
}

export interface DecideOptions {
  output?: string;
  outputs?: string[];
  include?: "facts"[];
  clearance?: number;
}

export interface ChangeOptions extends WaitOptions {
  /** Why: kept with the version. */
  note?: string;
  /** The backtest job this change was chosen by: kept with the version. */
  backtest?: string;
  idempotencyKey?: string;
}

export interface Case {
  data: Data;
  outcome?: string;
  outcomes?: Record<string, Outcome>;
  ts?: number;
}

export interface Candidate {
  settings?: Data;
  spec_version?: number;
  spec?: Data;
  /** Scored on this Ada version: alone, the active spec on it. */
  ada?: string;
  name?: string;
}

/**
 * One model of the org. 3.0's calls (`call`, `record`, `query`, `facts`, `probabilities`, `learn`) answer a Result.
 * `model.ada` is the client; the Ada version a model runs is `(await model.info()).ada`, each version's in `versions()`.
 */
export class AdaModel {
  constructor(
    readonly ada: Ada,
    readonly name: string,
    /** createModel's answer. */
    readonly created?: Model,
  ) {}

  #path(rest = ""): string {
    return `/v1/models/${q(this.name)}${rest}`;
  }

  async #change(made: Change, options: WaitOptions): Promise<Change> {
    if (made.job && options.wait !== false) made.job = await this.ada.wait(made.job, options);
    return made;
  }

  async #job<R>(rest: string, body: unknown, options: WaitOptions): Promise<Job<R>> {
    const job = await this.ada.write<Job<R>>("POST", this.#path(rest), body ?? {});
    return options.wait === false ? job : this.ada.wait(job, options);
  }

  // the model

  /**
   * The model: its active version and spec, how many precedents it holds, and its Ada version (`ada`, `ada_status`,
   * `ada_notice`: a newer stable exists, it runs a beta, or its version ends).
   */
  info(): Promise<Model> {
    return this.ada.call("GET", this.#path());
  }

  delete(): Promise<{ name: string; deleted: boolean }> {
    return this.ada.deleteModel(this.name);
  }

  /** The active version's spec. */
  async spec(): Promise<Data> {
    return (await this.info()).spec;
  }

  /**
   * A new version from a whole spec: active at once when it reads the stored cases as they are; else `job` re-encodes
   * them while the old version serves (waited for unless `wait: false`). A role read another way: `SpecReadingError`.
   */
  async setSpec(spec: Data, options: ChangeOptions = {}): Promise<Change> {
    const body = drop({ spec, note: options.note, backtest: options.backtest });
    return this.#change(await this.ada.write<Change>("PUT", this.#path("/spec"), body, options.idempotencyKey), options);
  }

  /** No changes: every lever as it stands. With changes: a new version with them, as `setSpec`. */
  settings(): Promise<{ version: number; settings: Data }>;
  settings(changes: Data, options?: ChangeOptions): Promise<Change>;
  async settings(changes?: Data, options: ChangeOptions = {}): Promise<Change | { version: number; settings: Data }> {
    if (changes === undefined) return this.ada.call("GET", this.#path("/settings"));
    const body = drop({ changes, note: options.note, backtest: options.backtest });
    return this.#change(await this.ada.write<Change>("PATCH", this.#path("/settings"), body, options.idempotencyKey), options);
  }

  /** Every version: who made it and why, which is active, and the Ada version it was made with (`ada`, `kernel`). */
  async versions(): Promise<ModelVersion[]> {
    return (await this.ada.call<{ versions: ModelVersion[] }>("GET", this.#path("/versions"))).versions;
  }

  /**
   * Make another version active (a rollback, an upgrade's too: it answers on that version's Ada again): at once, or by a
   * job bringing its store up to date first. A version on a retired Ada: `AdaVersionRetiredError`.
   */
  async activate(version: number, options: WaitOptions = {}): Promise<Change> {
    return this.#change(await this.ada.write<Change>("POST", this.#path(`/versions/${Math.trunc(version)}/activate`), {}), options);
  }

  /**
   * Move the model to another Ada version: `ada` (left out, the latest stable; any supported version, an older one too, a
   * downgrade). A new version of the active spec on it, always re-encoded by a job while the old version serves, waited
   * for unless `wait: false`; once its job is done the new version is active (`active` true). Backtest first
   * (`backtest([], { ada })`) and pass its job's id as `backtest`; roll back with `activate(<the version before>)`. The
   * Ada it runs already: `NoChangeError`; a deprecated, retired, unknown or closed one: `AdaVersionError`.
   */
  async upgrade(options: ChangeOptions & { ada?: string } = {}): Promise<Upgrade> {
    const body = drop({ ada: options.ada, note: options.note, backtest: options.backtest });
    const made = await this.ada.write<Upgrade>("POST", this.#path("/upgrade"), body, options.idempotencyKey);
    const out = (await this.#change(made, options)) as Upgrade;
    if (out.job?.state === "done") out.active = true;
    return out;
  }

  // cases

  /**
   * Cases, a thousand a request, each request one transaction: {ids, added, replaced, precedents}. Each request
   * carries an Idempotency-Key (`idempotencyKey`, with the chunk's number after the first), so it is made once.
   */
  async recordMany(
    cases: Iterable<Case>,
    options: { idempotencyKey?: string } = {},
  ): Promise<{ ids: string[]; added: number; replaced: number; precedents: number }> {
    const total = { ids: [] as string[], added: 0, replaced: 0, precedents: 0 };
    let batch: Case[] = [];
    let sent = 0;
    const send = async () => {
      const key = options.idempotencyKey === undefined ? undefined : sent === 0 ? options.idempotencyKey : `${options.idempotencyKey}.${sent}`;
      const got = await this.ada.write<{ ids?: string[]; added?: number; replaced?: number; precedents?: number }>(
        "POST",
        this.#path("/record_many"),
        { cases: batch },
        key,
      );
      total.ids.push(...(got.ids ?? []));
      total.added += got.added ?? 0;
      total.replaced += got.replaced ?? 0;
      total.precedents = got.precedents ?? total.precedents;
      sent += 1;
    };
    for (const c of cases) {
      batch.push(c);
      if (batch.length === RECORD_MANY_MAX) {
        await send();
        batch = [];
      }
    }
    if (batch.length || sent === 0) await send();
    return total;
  }

  /** One output's outcome on a case already recorded (null takes it away), by the output's kind (`Outcome`). */
  grade(id: string, value: Outcome | null, options: { output?: string } = {}): Promise<Data> {
    return this.ada.write("POST", this.#path("/grade"), { id, value, ...drop({ output: options.output }) });
  }

  /** Forget one case; what was learned from it stays until the next learn. */
  forget(id: string): Promise<Data> {
    return this.ada.write("DELETE", this.#path(`/precedents/${q(id)}`));
  }

  // asking

  /** `Ada.decide` for this model. */
  decide(data: Data, options: DecideOptions = {}): Promise<Decision> {
    return this.ada.decide(this.name, data, options);
  }

  // learning and tuning, as jobs

  /** `learn` as the job it is, with its progress: the weights from the graded precedents, then calibration. */
  learnJob(options: WaitOptions = {}): Promise<Job> {
    return this.#job("/learn", {}, options);
  }

  /** Fit the temperature alone, so the probabilities mean what they say (or decide best, by the costs). */
  calibrate(options: WaitOptions = {}): Promise<Job> {
    return this.#job("/calibrate", {}, options);
  }

  /**
   * Score the active version and up to ten candidates (each may name an `ada`: scored on that Ada version) on the
   * model's own held-out precedents (`holdout` {newest: n}, 200 by default, or {fraction, seed}), each learned on the
   * rest by its own Ada. `ada` is shorthand for the candidate {ada}: the active spec on that Ada, before an upgrade. The
   * live model is never touched. The result's active run and each candidate carry their `ada`.
   */
  backtest(
    candidates: Candidate[] = [],
    options: WaitOptions & { ada?: string; holdout?: { newest?: number; fraction?: number; seed?: number }; output?: string; clearance?: number } = {},
  ): Promise<Job> {
    const body = drop({ candidates, ada: options.ada, holdout: options.holdout, output: options.output, clearance: options.clearance });
    return this.#job("/backtest", body, options);
  }

  // in and out

  /**
   * A file of cases into the model, as a job: JSON Lines, CSV (with `mapping`), `ada_sqlite`, or a model's own export
   * (a zip). A path (Node) or the bytes; the format from the extension when not given. The file goes to a one-hour
   * signed upload link, then the import runs; rows the spec refuses are named in the result.
   */
  async importFile(
    source: string | Uint8Array,
    options: WaitOptions & { format?: string; mapping?: Record<string, string | null>; partial?: boolean; learn?: boolean } = {},
  ): Promise<Job> {
    let content: Uint8Array;
    let format = options.format;
    if (typeof source === "string") {
      const dot = source.lastIndexOf(".");
      format ??= dot >= 0 ? FORMATS[source.slice(dot).toLowerCase()] : undefined;
      if (format === undefined) throw new AdaError("E_INVALID", `The format of ${source} is not known by its extension: say it.`);
      content = new Uint8Array(await (await files()).readFile(source));
    } else {
      content = source;
      if (format === undefined) throw new AdaError("E_INVALID", "Say the format of a file given as bytes: jsonl, csv or ada_sqlite.");
    }
    const body = drop({ format, mapping: options.mapping, partial: options.partial ?? false, learn: options.learn ?? true });
    const job = await this.ada.write<Job>("POST", this.#path("/imports"), body);
    if (!job.upload?.url) throw new AdaError("E_IMPORT", "The import answered no upload link.", 0, { job });
    const sent = await this.ada.exchange("PUT", job.upload.url, { "content-type": "application/octet-stream", accept: "application/json" }, content);
    const queued = parsed<Job>(sent.status, sent.body, sent.headers);
    return options.wait === false ? queued : this.ada.wait(queued, options);
  }

  /**
   * Everything of the model, as a job: `jsonl` (a zip of the precedents as stored situations, every spec version and
   * what was learned) or `ada_sqlite`. The done job's `download` is a one-hour link; `to` (Node) also writes the file.
   */
  async export(options: WaitOptions & { format?: "jsonl" | "ada_sqlite"; to?: string } = {}): Promise<Job> {
    const wait = options.to !== undefined ? { ...options, wait: true } : options;
    const job = await this.#job("/export", { format: options.format ?? "jsonl" }, wait);
    if (options.to !== undefined) {
      await (await files()).writeFile(options.to, await this.ada.download(job));
    }
    return job;
  }

  // SDK 3.0's calls, through POST /v1/runs: each answers a Result, as it did

  async call<T = unknown>(fn = "start", inputs: Data = {}, options: CallOptions = {}): Promise<Result<T>> {
    const body: Data = { model: this.name, function: fn, inputs };
    if (options.version !== undefined) body.version = options.version;
    if (options.clearance !== undefined) body.clearance = options.clearance;
    return this.ada.call<Result<T>>("POST", "/v1/runs", body, READS.includes(fn));
  }

  /** One case, with its outcome when known: `data` {id, precedents}. */
  record(data: Data, outcome?: string, more: { outcomes?: Record<string, Outcome>; ts?: number } = {}): Promise<Result<{ id: string; precedents: number }>> {
    return this.call("record", { data, ...drop({ outcome, outcomes: more.outcomes, ts: more.ts }) });
  }

  /** The nearest precedents' vote. */
  query(data: Data, options: CallOptions = {}): Promise<Result<Answer>> {
    const { output, ...rest } = options;
    return this.call("query", { data, ...drop({ output }) }, rest);
  }

  facts(data: Data, options: CallOptions & { top?: number } = {}): Promise<Result<unknown[]>> {
    const { top, output, ...rest } = options;
    return this.call("facts", { data, ...drop({ top, output }) }, rest);
  }

  probabilities(data: Data, options: CallOptions = {}): Promise<Result<Record<string, number>>> {
    const { output, ...rest } = options;
    return this.call("probabilities", { data, ...drop({ output }) }, rest);
  }

  /**
   * The model weighs its roles from its own precedents and calibrates: `data` the roles' weights. A learn that
   * outlasts the call's minute is waited for as the job it is (`learnJob` for the job itself).
   */
  async learn(options: CallOptions & { sample?: number; timeout?: number; onProgress?: Progress } = {}): Promise<Result<any>> {
    const { sample, timeout, onProgress, ...rest } = options;
    const r = await this.call<any>("learn", sample === undefined ? {} : { sample }, rest);
    const data = r.data as { job?: Job } | null;
    if (data && typeof data === "object" && Object.keys(data).length === 1 && data.job && typeof data.job === "object") {
      const job = await this.ada.wait(data.job, drop({ timeout, onProgress }));
      return { ...r, data: job.result };
    }
    return r;
  }
}

