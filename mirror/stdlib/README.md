# scene-runtime

Pure-stdlib Python package + CLI for specifying, validating, running, and PGO-tuning
SceneMark scenes with local or remote models under $0-first receipts.

Status: **v0.1.0a0 P0 scaffold** (local git mirror; upstream repo path and write access pending).

## Layers

| Layer | Package | Role |
|---|---|---|
| L0 | `scene_runtime.scene` | SceneMark parse / validate / lint / convert / check |
| L1 | `scene_runtime.engine`, `scene_runtime.mud` | AST-whitelisted gates, beat memo, epoch WAL, minimal runner, MUD compiler |
| L2 | `scene_runtime.agents` | transport seam, D1 canonical 1-question schema, 17-field receipts, cache telemetry, model probe, $0 render |
| L3 | `scene_runtime.pgo` | hysteresis ledger, diff fetcher, shadow cross-lint/autotuner, hoist registry, loop supervisor |
| L4 | `scene_runtime.ops` | seal v2, DOT-05 scan, brief lint, fork envelope, state helpers |

## Quick start (offline, $0)

```
PYTHONPATH=src python3 -O -W error -m scene_runtime --json scene check examples/local-loop-demo.scene.json
PYTHONPATH=src python3 -O -W error -m scene_runtime --json d1-question q1 "Is the scene topology valid?"
bash scripts/check.sh
```

## Rules

- Python 3 stdlib only; `python3 -O -W error`; zero comments; zero assert statements.
- Fail closed; explicit caps; honest caveats; every side-effecting call emits a schema-valid receipt.
- No secrets or private paths in the repo; strict DOT-05 scan is part of `scripts/check.sh`.
- $0 default; live non-loopback transport requires explicit allow-live plus a key from env or a 0600 file.

See `ARCHITECTURE.md`, `RELEASE.md`, `CONTRIBUTING.md`, and `docs/`.
