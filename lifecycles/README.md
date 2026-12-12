# glyphh

The SDK Glyphh's lifecycle programs run on, Glyphh's default lifecycle (`glyphh/adlc@1.1.0`) and default programs,
and the JSON Schemas for `lifecycle.json`, `program.json`, `project.json`, `glyphh.lock` and a release manifest.
The design is `docs/specs/lifecycles.md` in glyphh-ai/server.

`glyphh` 7.0.0 and later is this lifecycle kit. The Ada client that was `glyphh` up to 6.2.0 is retired (its Ada
Cloud no longer runs), and the client for a rrotor you host is now `rrotor` on PyPI
([glyphh-ai/rrotor](https://github.com/glyphh-ai/rrotor)). See [CHANGELOG.md](CHANGELOG.md).

| Path | What |
|---|---|
| `src/glyphh/` | The SDK: `.glyphh/` read, defaults hash-checked, permits, bounded git, reporting, the `glyphh` command |
| `src/glyphh/defaults/` | Copied whole into a home repository's `.glyphh/glyphh/`: `lifecycles/adlc/lifecycle.json`, `programs/<id>/{program.json, program.py}` |
| `src/glyphh/published.json` | The hash of every default file, per release of the defaults: the record a project's files and lock are checked against |
| `src/glyphh/schemas/` | The JSON Schemas (draft 2020-12), for the SDK and the server alike (`glyphh.resources.schema(name)`) |

## Use

```
uvx glyphh init --project glyphh --org glyphh-ai --name server        # the home
uvx glyphh init --project glyphh --org glyphh-ai --home glyphh-ai/server --name platform
uvx glyphh sign-in
uv run .glyphh/glyphh/programs/start-step/program.py --step api-keys
uv run .glyphh/glyphh/programs/commit/program.py --message "Add the keys table" --files src/keys.py
uv run .glyphh/glyphh/programs/open-pr/program.py --summary "API keys"
```

In a repository that is not the home, run a default by its name: `uvx glyphh run commit …`. The other commands
are `glyphh upgrade`, `glyphh verify`, `glyphh check lifecycle|program <path>` and `glyphh hash <path>`.

## Stage programs

Each stage kind with a stage standard has one governing program, `glyphh/stage-<kind>` (requirements,
architecture, components, prd, ux, plan, build, judge, approval, release), and the ADLC 1.1.0 lists it on its stage.
The design is `docs/specs/stage-standards.md` in glyphh-ai/server, sections 4.3, 5 and 12.

```
uv run .glyphh/glyphh/programs/stage-architecture/program.py              # a full run: the only kind the gate takes
uv run .glyphh/glyphh/programs/stage-architecture/program.py --only qa-set  # re-run a rule after a fix
uvx glyphh check glyphh/stage/architecture#qa-shape                         # one script check, computed here
```

A run (`glyphh.stage.govern`) fetches the stage's effective standard, reads the artifacts from `.glyphh/artifacts/`
(else each type's latest revision from Glyphh), and computes every `script` check phase by phase: `structure`,
`completeness`, `references`, `arithmetic`, `graph`, `repository`. A check with an `assert` is computed in-process
by its op (`glyphh.stage.ops`: the generic ops and the named computations, from latency budgets to WCAG contrast);
one without runs its `run` in the repository and passes on exit 0. A failure in `structure` stops the run, as does
a `high` or `critical` one in `completeness`; the later phases always all run. The repository phase sends the
patterns found by every published pattern's signatures (`glyphh.stage.detect`). The run then checks each judge's
citations it has (`glyphh.stage.citations`), finishes, and prints the decision and each `Run stage_judge for <kind>
<rule>` still owed. Glyphh computes every rule's result and the decision; nothing in the kit is learned or
statistical.

## Hashes

A file: SHA-256 of its bytes with CRLF made LF. A lifecycle: SHA-256 of its canonical JSON (keys sorted, no spaces,
UTF-8). A program: SHA-256 of `program.json`'s canonical JSON, one LF, then `program.py` with CRLF made LF. Each is
written `sha256:<hex>` (`glyphh.hashing`; `glyphh hash <path>` prints one).

## Changing a default

A default is changed only with a new release of the defaults: change the files, bump each changed program's or
lifecycle's `version`, add the new release's hashes to `published.json` (`glyphh hash`, or the test that
compares them prints what it found), and keep every earlier release's entry. The tests fail while the record and
the files differ. The server (glyphh-ai/server, `src/glyphh_server/defaults/`) carries the same files byte for byte.

## Checks

```
uv run --group dev pytest
uv run --group dev ruff check src tests
```

## Releases

A tag `sdk-v<version>` on `main` publishes to PyPI (`.github/workflows/publish-sdk.yml`, Trusted Publishing); the
tag must be `pyproject.toml`'s version.
