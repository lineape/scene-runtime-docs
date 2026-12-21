---
title: 'Scene Runtime Standard Library: Proposal for the $0 Loop Core'
type: methodology
updated: 2026-12-21
tags: [strata, caching, testing, agent-verification, repository-layout]
---

# Scene Runtime Standard Library: Proposal for the $0 Loop Core

*What a standard-library-quality core for the SceneMark PGO and cross-lint loop should contain, measured against what was already built and sealed on 2026-12-21.*

## Intended home

Target repository: `lineape/scene-runtime-v0` (not `lineape/scene-studio`). The proposal is a pure Python 3 stdlib package with no third-party dependencies, runnable under `python3 -O -W error`, with zero `#` comments, zero bare `assert`, DOT-05 clean, and a SHA-256 manifest for every released pack.

## Proposed module map

| Module | Responsibility | Verified source pack (manifest prefix) |
|---|---|---|
| `receipts` | 17-field receipt schema, validator, $0 ledger; refuses paid rows unless explicitly allowed | `t1c-strata-harness-v2` `e26e9000` |
| `transport_seam` | endpoint and key resolution, fail-closed live gate, key never printed; loopback may be keyless | `t1c-strata-harness-v2` `e26e9000`, `t1c-d1-loopback-seam-v1` `aeb46b0d` |
| `triage_d1` | deterministic checks first, then D1 2B binary yes/no, strictly one question per request, UNKNOWN band 0.30-0.70 escalates | `t1c-strata-harness-v2` `e26e9000`, `t1c-d1-loopback-seam-v1` `aeb46b0d` |
| `prefill_cache_sweep` | warm-prefix pipelined sweep across chunk sizes per GPU class; decode/prefill/cached telemetry | `t1c-strata-harness-v2` `e26e9000` |
| `scene_diff_fetcher` | unified-diff parser, AST symbol diff, scene records, optional git range | `t1c-live-adapters-v1` `ecaac468` |
| `hysteresis_ledger` | append-only SHA-256 chain with fsync, HOLD/PROMOTE/REVERT per edge, N=3 flip with streak reset, tamper detection | `t1c-live-adapters-v1` `ecaac468` |
| `cache_telemetry` | timed JSONL or raw SSE to v2 receipt fields; cold/warm/hot classification; rejects cached greater than prompt | `t1c-live-adapters-v1` `ecaac468` |
| `seal_v2` | one canonical manifest schema, in-pack RECEIPT and self-test transcript and strict DOT-05 scan written before manifest and sums; read-only verify fails on post-seal additions | `t1c-seal-contract-v2` `3a1b5221` |
| `supervisor` | loop state machine intake to triage to render to shadow to ledger to receipt proposal; caps (1 per node, 2 global), heartbeat, drift alerts, STOP flag | `t1c-strata-loop-supervisor-v1` `c5648f2a` |
| `auto_close` | stage, verify, state note, blocker board, Bus draft generation | `t1c-orchestration-autocloser-v1` `0d1e8625` |
| `model_probe` | `/v1/models`, identity, prefix-TTL bracket, tokenizer fingerprint; key via env or 0600 file | `t1c-strata-model-probe-v1` `499373b9` |
| `rpc_off_check` | read-only node evidence for ggml RPC disabled or loopback-only | `t1c-rpc-off-evidence-kit-v1` `d7430e08` |

All modules above exist as sealed packs with `--self-test` suites and were produced under the Downstairs $0 rule. The proposal is to land them as a cohesive package with one API surface rather than as separate tools.

## Verified behavior that justifies the core

- **Local $0 loop, live on loopback:** deterministic checks, D1 triage (`d1-2b`, 3/3, 0 UNKNOWN), local model render (`finish=stop`, cached 1245/1250, about 57-60 tok/s), shadow lint `SHADOW_OK`, chained receipt PASS/PROMOTE; a low `max_tokens` run returned `finish=length` and the loop correctly proposed REVERT.
- **First $0 render:** valid 9-key JSON render, model `local@1m-beast`, warm pinned prefix 1245/1250 cached, salted prefix cold 0/1291 to warm 1286/1291, cost 0.0.
- **D1 loopback probe:** gateway reports `d1-2b`; clear items 11/12; ambiguous in band 2/4; mean latency 134 ms; multi-question batch shows label drift.
- **Seal contract v2:** independent read-only verifier PASS on structure, cross-hashes, counts and self-test transcript; noted gaps are that the sums file's own sha is not self-stored and the receipt output hash has no raw output capture.

## Still external (flagged, not hidden)

- Router route from the Downstairs sandbox is blocked by egress policy; relay worker and runner kits are staged for a LAN or tailnet host.
- Live per-node ggml RPC-off evidence is 4 of 5 clean; one node remains UNKNOWN pending its owner.
- Starter packs (`shopkeeper_cross_lint_nudger_v1.zip`, `jev_meta_autotuner_v1.zip`) exist only as chat cards in a separate thread; ingest tool waits PENDING_STAGING.
- Actual target-repo clone is not available locally; the corpus used is a local draft snapshot and is labelled as such.

## CI and code review expectations

- One command runs everything: compile under `-O -W error`, per-tool `--self-test`, zero-comment and zero-bare-assert scan, strict DOT-05, manifest and sums verification, and seal verify.
- A two-axis review (Standards and Spec, independent verbatim reports, no merged verdict) runs before any PR opens; review findings are hypotheses until checked against the code.
- New packs use seal contract v2; older packs stay immutable and are re-sealed into a new version when corrections are needed.

## Cross-links

- Agent interaction protocol: `knowledge/downstairs-rd/wiki/agent-interaction-protocol.md`.
- First zero-dollar local loop receipts: `knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md`.
- Two-axis code review method: `knowledge/downstairs-rd/wiki/two-axis-code-review-and-remediation.md`.
