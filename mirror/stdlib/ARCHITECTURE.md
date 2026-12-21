# Architecture

Dependency direction is strictly downward: L4 ops -> L3 pgo -> L2 agents -> L1 engine/mud -> L0 scene.
Lower layers never import upper layers. Shared helpers live once in `ops/_util.py` or inside the
owning module. Data files ship under `src/scene_runtime/data/`.

## L0 scene

`parse_scene` accepts raw agent-scene/1 JSON or a fenced json block. `validate_scene` is a
fail-closed structural validator (SM001-SM011). `lint_scene` applies P0 lint rules (SM101-SM106).
`convert_scene` emits json, mermaid, or summary. `check_scene` bundles sha256 + parse + validate +
lint. P0 rule set is deliberately small; P1 aligns it with the full SceneMark specification.

## L1 engine and mud

`engine.gates.evaluate_gate` evaluates boolean expressions over an inputs dict using an AST
whitelist only (never eval/exec). `BeatMemoStore` caches canonical-JSON-keyed beat outputs.
`EpochWAL` is a hash-chained append-only WAL with checkpoints. `engine.runtime.run_scene` is the
P0 deterministic runner (privacy gate, per-node `when` gate, max_step cap, paid execution refused).
`mud.compiler.compile_scene` turns nodes into rooms and edges into exits.

## L2 agents

- `agents.transport` - keyed transport seam (fail-closed unless allow-live + endpoint + key).
- `agents.d1` - loopback seam: keyless live only for 127.0.0.1 / localhost / ::1.
- `agents.questions` - canonical System One request shape: `questions` is a non-empty object keyed
  by qid, each value `{type: "noul"|"choice", instructions, criteria?}`; exactly one question per
  request is enforced.
- `agents.receipts` - 17-field receipt schema v2, validator (refuses paid unless allowed),
  $0-guarded append-only ledger.
- `agents.cache_telemetry` - timed JSONL or SSE events to v2 receipt fields (cold/warm/hot).
- `agents.model_probe` - models / identity / prefix-TTL / tokenizer-fingerprint probe kit.
- `agents.render` - loopback-only $0 render CLI with v2 receipts.

## L3 pgo

`pgo.hysteresis.HysteresisLedger` - hash-chained N=3 hysteresis per edge. `pgo.loop_ledger` -
token ledger with tamper detection. `pgo.diff_fetch` - unified diff + AST symbol diff. `pgo.crosslint`
and `pgo.autotuner` - shadow-only starter-pack executors (never auto-apply). `pgo.hoist` - flags
edges whose last N observations agree. `pgo.supervisor` - durable state machine for the loop with
node caps, timeouts, retries, STOP file, and promote/revert proposals.

## L4 ops

`ops.seal` - seal-contract v2 (strict DOT-05 scan, self-test transcript, receipt, manifest, SUMS
written in that order; nothing after SUMS). `ops.dot05` - strict content scan. `ops.brief_lint`,
`ops.fork` - fork request envelope and lint. `ops.state` - atomic state-document notes.

## Boundaries

No absolute environment paths are baked into library code; paths are CLI arguments, environment
variables, or defaults resolved under the current directory. Starter packs, schemas, and fixtures
are data or contract JSON, not hard-coded hashes in logic.
