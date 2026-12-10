# glyphh-sdk

The SDK Glyphh's lifecycle programs run on, Glyphh's default lifecycle (`glyphh/adlc@1.0.0`) and default programs,
and the JSON Schemas for `lifecycle.json`, `program.json`, `project.json`, `glyphh.lock` and a release manifest.
The design is `docs/specs/lifecycles.md` in glyphh-ai/server.

| Path | What |
|---|---|
| `src/glyphh_sdk/` | The SDK: `.glyphh/` read, defaults hash-checked, permits, bounded git, reporting, the `glyphh-sdk` command |
| `src/glyphh_sdk/defaults/` | Copied whole into a home repository's `.glyphh/glyphh/`: `lifecycles/adlc/lifecycle.json`, `programs/<id>/{program.json, program.py}` |
| `src/glyphh_sdk/published.json` | The hash of every default file, per release of the defaults: the record a project's files and lock are checked against |
| `src/glyphh_sdk/schemas/` | The JSON Schemas (draft 2020-12), for the SDK and the server alike (`glyphh_sdk.resources.schema(name)`) |

## Use

```
uvx --from glyphh-sdk glyphh-sdk init --project glyphh --org glyphh-ai --name server        # the home
uvx --from glyphh-sdk glyphh-sdk init --project glyphh --org glyphh-ai --home glyphh-ai/server --name platform
uvx --from glyphh-sdk glyphh-sdk sign-in
uv run .glyphh/glyphh/programs/start-step/program.py --step api-keys
uv run .glyphh/glyphh/programs/commit/program.py --message "Add the keys table" --files src/keys.py
uv run .glyphh/glyphh/programs/open-pr/program.py --summary "API keys"
```

In a repository that is not the home, run a default by its name: `uvx --from glyphh-sdk glyphh-sdk run commit …`.

## Hashes

A file: SHA-256 of its bytes with CRLF made LF. A lifecycle: SHA-256 of its canonical JSON (keys sorted, no spaces,
UTF-8). A program: SHA-256 of `program.json`'s canonical JSON, one LF, then `program.py` with CRLF made LF. Each is
written `sha256:<hex>` (`glyphh_sdk.hashing`; `glyphh-sdk hash <path>` prints one).

## Changing a default

A default is changed only with a new release of the defaults: change the files, bump each changed program's or
lifecycle's `version`, add the new release's hashes to `published.json` (`glyphh-sdk hash`, or the test that
compares them prints what it found), and keep every earlier release's entry. The tests fail while the record and
the files differ.

## Checks

```
uv run --group dev pytest
uv run --group dev ruff check src tests
```
