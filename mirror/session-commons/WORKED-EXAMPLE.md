# Worked example — turn peers, auction, removal, RAG row, provenance recompute

All fixtures are synthetic (`example-*.json*`). Reference clock for examples:
`2026-12-21T09:00:00Z`. Command outputs are checked in as `example-registry.json`,
`example-decision.json`, `example-auction-result.json`, `example-removal-result.json`,
`example-recompute.json`, `example-digest.json`.

## 1. Register three turn peers (`example-peers.jsonl`)

| peer_id | lane | semantics | caps | TTL | created | state @09:00:00Z |
|---|---|---|---|---|---|---|
| `turn-a1b2c3d4` (sess-001) | local:bulk | exact_prompt_only | read-only, resume-only | 120 s | 08:59:00 | active (ttl 60 s) |
| `turn-e5f60718` (sess-002) | paid-flash | prefix_shared | read-only, resume-only, branch-allowed | 300 s | 08:58:00 | active (ttl 180 s) |
| `turn-99887766` (sess-003) | octane | exact_prompt_only | read-only | 300 s | 08:40:00 | **expired** → tombstone `expired` |

`cache_bridge.py validate-peers example-peers.jsonl --now 2026-12-21T09:00:00Z` →
`live_count=2`, `tombstone_count=1`, `by_lane {local:bulk:1, paid-flash:1}`,
`by_state {active:2, expired:1, evicted:0, withdrawn:0}`, `rejected_count=0`.

## 2. RPC decisions (`example-rpcs.jsonl`)

- `rpc-0001` `query` turn-a1b2c3d4 → **HIT_QUERY**, `model_call=false`, `cost_usd=0.0`,
  `cached_tokens_served=997`, `ttl_remaining_s=60` (first message = ≤500-word session summary).
- `rpc-0002` `continue` same prompt (`new_input_sha == prompt_sha`, matching prefix, 8 KB) →
  **HIT_EXACT**, `cached_tokens_served=997`, `cost_usd=0.0`.
- `rpc-0003` `continue` new suffix on exact_prompt_only turn-a1b2c3d4 →
  **PREFIX_MISMATCH `exact_prompt_only_varying_suffix`** (matches measured octane/local: varied
  suffix = 0 cached).
- `rpc-0004` `continue` new suffix on prefix_shared turn-e5f60718 (matching prefix, 8 KB) →
  **HIT_PREFIX**, `cached_tokens_est=5000`.
- `rpc-0005` `branch` at known branch point on turn-e5f60718 → **BRANCH_ALLOWED**.
- `rpc-0006` `branch` on resume-only turn-a1b2c3d4 → **DENIED `capability_scope`**.

## 3. Summary + attestation → listing offer → auction

`example-summary.json`: 38-word summary, `provenance_sha == sha256(summary)`, `rag_chunks`
=`["chunk-…"]`, `source_turns=["turn-a1b2c3d4"]`; validated (`validate_summary == []`).
`example-attestation.json`: `form_complete=true`, `public_ok=true`, all six categories present,
`private_items=[pi-1]`, `exclusions=[pi-1]` → `privacy_gate` eligible.

`build_offer` for turn-a1b2c3d4: `freshness=0.9772` (age 60 s, half-life 1800 s),
`cache_valid=1.0`, `ttl_remaining_s=60`, `eligible=true`, `rag_ok=true`,
`privacy_status=public_ok`, `summary_sha=<sha>`.

`example-auction-request.json` query `"scenemark caching pgo"` → `example-auction-result.json`:
turn-a1b2c3d4 relevance 1.0 → score ≈ 0.9772 rank 1; turn-e5f60718 relevance 0.333 → score
≈ 0.318 rank 2; expired/ineligible offers excluded. Ties break by `peer_id`.

## 4. Privacy removal (`example-removal.json`)

`privacy-removal/1 {session_id: sess-001, requester: owner, remove_all: true}` →
`example-removal-result.json`: `accepted=true`, 1 tombstone (`withdrawn`, capabilities cleared),
`dropped_rag_chunks=["chunk-aaaaaaaa"]`. Subsequent RPC to that ID → **MISS_TOMBSTONE
`tombstone_withdrawn`**.

## 5. Telemetry digest (`example-rpc-rows.jsonl` → `example-digest.json`)

6 rows: HIT_QUERY, HIT_EXACT, PREFIX_MISMATCH, HIT_PREFIX, BRANCH_ALLOWED, DENIED →
`total=6, hits=4, misses=1, denied=1, hit_rate=0.6667, cached_tokens_total=10997,
cost_usd_total=0.0002, wall_ms_total=93.0`.

## 6. Provenance graph recompute (`example-nodes.jsonl`, `example-change.json`)

Nodes: `node-src-0001` (turn, E1 verified) ← `node-clm-0002` (claim, E1 verified) ←
`node-rag-0003` (rag_chunk, E1 verified); `node-iso-0004` independent.

Change `retracted` at `node-src-0001` → `example-recompute.json`: affected closure
`[node-clm-0002, node-rag-0003, node-src-0001]`, topological order
`[node-src-0001, node-clm-0002, node-rag-0003]`, recomputed 3
(`node-src-0001` verified→tombstoned; dependents verified→provisional), `unchanged_count=1`
(independent node untouched), `cycle_detected=false`. Cycles (self-test `node-cyc-0005` ↔
`node-cyc-0006`) return `ok=false, cycle_detected=true` with no partial write.
