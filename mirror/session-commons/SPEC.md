# Agent Bus → Input Cache Bridge & Cached Session Commons — SPEC v1

Status: design + deterministic reference validator/reducer (`cache_bridge.py`, self-test 82/82).
No live service, no Bus posts, no network, no paid calls. Advisory addressing only: it never
grants authority, never bypasses a gate, never moves content across the Bus.

## 1. Idea

Every cached turn produced by a model lane (local:bulk `127.0.0.1:8089`, octane direct engine,
DeepSeek/paid router turns, D1/Jev deterministic replays, owner-local session archives) becomes
a first-class **Agent Bus peer** with a fresh deterministic ID (`turn-<hash8>`). Any agent can
address that peer with a DM/RPC envelope to `query`, `continue`, `branch`, `renew` or
`withdraw` it — instead of re-sending the same prefix or losing the thread. Eligible peers are
listed in a **Cached Session Commons**: an auction/listing of cache-valid sessions that Agent
Bus conversations (rooms, DMs, workflows) can search, rank, invite and index into RAG. A
provenance/dependency graph makes the whole graph recomputable when any source/hash/verdict
changes.

Two layers, one registry:

- **Layer A — turn peer bridge:** cache entry ↔ `turn-<hash8>` peer; DM/RPC semantics; hit/miss
  rules; TTL and lifecycle; capability scopes.
- **Layer B — Cached Session Commons:** router log/metrics tracker, auction/listing, first-message
  session summary, privacy form/attestation, removal/tombstone, RAG index integration,
  provenance graph + incremental recompute, rooms.

## 2. Identity

`turn_id = "turn-" + sha256(prompt_sha + "|" + prefix_sha + "|" + turn_index + "|" + session_ref)[:8]`

- `prompt_sha`: sha256 of the exact normalized full prompt bytes (owner-local computation; the
  prompt itself never leaves the owner root).
- `prefix_sha`: sha256 of the byte-identical reusable prefix (system prompt + pinned context)
  when the lane supports prefix reuse; equals `prompt_sha` semantics is not implied.
- `turn_index`: int ≥ 0 within the session.
- `session_ref`: opaque owner-local session key (e.g. `sess-001`); never a host path, mailbox,
  or device id.
- Registered Bus peer name is the `turn_id`. A session's first turn peer may also be aliased in
  a room by `session_ref` (metadata only).
- Collision: same prompt_sha with different response content keeps distinct turn IDs (dedupe
  key includes response content sha in owner-local store); never overwrite an immutable peer.
- Deterministic: same inputs → same ID on every node; recomputation can verify.

**Lifecycle:** `birth` (cache write emitted by tracker) → `active` (registered; TTL running) →
`idle` (optional; no access, still valid) → `expired` (TTL elapsed at read time) | `evicted`
(capacity/owner policy) | `withdrawn` (privacy removal) → `tombstone` (ID retained with reason
and timestamps, no content, capabilities cleared; retention 30 days then purged). Tombstones are
never re-activated; renewal is allowed only while `active` and age ≤ `max_lifetime_sec`
(default 7 days).

Optional fields: `parent_id` (branch lineage), `turn_index`, `label`, `artifacts` (content
addressed refs only), `tokens_cached`, `size_bytes`.

## 3. Router tracking hooks

The tracker is an **owner-local log tailer** (no daemon needed inside this pack) that turns
router request records into `cache-peer-row/1` rows:

- **local inference-router** (`local:bulk` :8089 log lines / `/metrics`
  `prompt_tokens_cached_total`, `prompt_read_seconds`, `queue_wait_seconds`, etc.):
  per request read `model|prompt_sha|cachedTokens|promptTokens|completionTokens|totalMs|
  finish_reason`; emits `op=register` when cachedTokens > 0 or prompt_sha is newly cached, with
  `lane=local:bulk`, `cache_semantics=exact_prompt_only`, default TTL 120 s.
- **DeepSeek / paid router** log fields (`cachedTokens, promptTokens, completionTokens,
  queuedMs, firstByteMs, firstOutputMs, firstVisibleTextMs, totalMs, server, group, projection,
  side, status`): same transformation with `lane=paid-flash` / `paid-mistral`, `prefix_shared`,
  default TTL 300 s. Paid lane cost is already on the ledger; peer rows add no paid call.
- **octane direct engine** (`local@1m-v100a` smoke evidence): `exact_prompt_only`, default TTL
  300 s (observed warm ≥70 s).
- **D1 / Jev**: `deterministic` semantics; peers are still addressable for replay/query;
  default TTL 600 s; continue recomputes (cost shown by the lane's own receipt).
- **owner-local session archive** (transcripts/results): `session-archive`, default TTL 86400 s,
  `max_lifetime_sec` 7 days, private by default until attestation.

Only hashes and metadata are emitted; the tracker never publishes prompt bodies, response
bodies or host paths. A row is dropped if any body-bearing key is present (`denied_key_paths`
fail-closed, recursive).

Eligibility while cache valid: a peer is eligible for listing/auction only while
`state == active` and `now < expires_utc`; `renew` extends `expires_utc` up to
`max_lifetime_sec`; expired peers remain addressable only as tombstone misses.

## 4. DM / room / RPC addressing

Envelope (Agent Bus message ≤ 1800 B):

```
[CACHE-RPC/1 rpc=<rpc-id> to=<turn-id> op=<query|continue|branch|renew|withdraw> reply_to=<seq>]
{"schema":"cache-rpc/1","rpc_id":"rpc-0001","target":"turn-a1b2c3d4","op_name":"continue",
 "from_peer":"gemini-chat","new_input_sha":"<64hex>","prefix_sha":"<64hex>","prefix_bytes":8192}
```

- **Delivery:** approved channel only, same permission-mode class for direct native delivery
  (same-mode native pilot PASS; cross-mode HOLD → falls back to poll/queue). Never changes
  permissions, never exposes sockets or credentials.
- **Rooms:** a room (Slack-like channel) may invite a turn peer; the invite is a read-only link
  (metadata + summary). Room etiquette applies: one reply per RPC, ≤1200 B room messages,
  `[ACK-NO-REPLY]` on no-action, silence by default, no per-experiment noise. DMs between two
  peers use the same envelope without a room.
- **Operations:**
  - `query` — metadata + receipt only; `model_call=false`, `cost_usd=0`; first `query` on a
    session returns the **first-message summary** (§6) before metadata.
  - `continue` — resume from the cached prefix with `new_input_sha` suffix; returns a child
    turn peer (`parent_id` set). Prefix rules below.
  - `branch` — fork at `(branch_point_sha, branch_point_index)` with a new input; requires
    `branch-allowed`; returns child peer with lineage.
  - `renew` — owner only; extends TTL within `max_lifetime_sec`.
  - `withdraw` — owner only; tombstones the peer and drops indexed chunks (§7).
- **Capability scopes:** `read-only` (query only), `resume-only` (query + continue; default),
  `branch-allowed` (query + continue + branch), `owner` (renew/withdraw). Any other operator →
  `DENIED capability_scope`. Requester identity is the Bus `from_peer`; owner-only ops require
  `from_peer == peer.owner` (or explicit `owner` capability on the request).
- **Reply:** `cache-rpc-decision/1` immediately, then the result message referencing `rpc_id` and
  `reply_to` (BLOB via `research-envelope/1` if >1800 B; contents never ride raw Bus).

## 5. Hit / miss rules

| Outcome | Condition |
|---|---|
| `HIT_QUERY` | `query` on an active eligible peer; no model call, $0 |
| `HIT_EXACT` | `continue` where `new_input_sha == peer.prompt_sha` and `prefix_sha` matches; served cached tokens, `cost_usd=0` |
| `PREFIX_MISMATCH` (`exact_prompt_only_varying_suffix`) | lane semantics is `exact_prompt_only` (local:bulk, octane) and suffix differs — matches observed 0 cached on varied suffix; caller falls back to fresh render |
| `PREFIX_MISMATCH` (`prefix_sha_changed`) | supplied `prefix_sha` ≠ peer `prefix_sha` |
| `MISS` (`prefix_too_short`) | `prefix_bytes < min_prefix_bytes` (default 4096) |
| `HIT_PREFIX` | `prefix_shared` lane with matching `prefix_sha` and sufficient `prefix_bytes`; `cached_tokens_est` returned |
| `BRANCH_ALLOWED` / `BRANCH_MISMATCH` | `branch` with known `branch_point_sha` / unknown branch point |
| `RENEWED` / `DENIED` (`max_lifetime_exceeded`) | owner renew within / beyond max lifetime |
| `WITHDRAWN` | owner withdraw accepted |
| `MISS_TOMBSTONE` (`tombstone_<expired|evicted|withdrawn>`) | target ID exists only as tombstone |
| `MISS_UNKNOWN` (`no_such_peer`) | target not registered |
| `DENIED` (`capability_scope`, `invalid_rpc`) | scope or schema violation; fail closed |

No fabrication: never claim a cache hit without matching hashes; a miss returns a reason code and
the caller decides whether to run a fresh model call (paid path still requires its own budget
guard and ledger row). Conflicting writes: multiple peers may exist for one prompt_sha; the
auction sorts by freshness, and `query` returns each peer's own receipt; no implicit
last-write-wins overwrite.

## 6. First-message protocol + RAG index

When a session/turn peer is queried for the first time (or by default `query` when a summary
exists), the first reply is a `session-summary/1`: **≤500 words**, derived from cached state
only, with `provenance_sha = sha256(summary)` and `source_turns` list. The summary is the only
public text of a session; raw turns are never sent over the Bus.

RAG indexing (owner-local index; Bus carries only metadata):
- Chunk the summary deterministically by section/paragraph. Chunk id `chunk-<sha256(summary + index)[:8]>`.
- Emit `rag-index-row/1` per chunk: `session_id, peer_id, chunk_id, chunk_sha, summary_sha,
  provenance_sha, embedding_ref (owner-local pointer only), privacy_status
  (public_summary|redacted), dot05_ok=true`. Embeddings (`bge-large-en-v1.5`, 1024-d) and
  vectors stay owner-local; query through `research-envelope/1 kind=rag-request` → relayed to the
  RAG owner.
- Only sessions with a valid privacy attestation (§7) are indexed. Any session with
  unexcluded private items is not indexed (`rag_ok=false`).

## 7. Privacy form / attestation + removal flow

Every session fills a `privacy-attestation/1` before listing:

```
{"schema":"privacy-attestation/1","session_id":"sess-001","owner":"t1c","attestation_utc":"…",
 "form_complete":true,"public_ok":true,
 "categories":{"cat_prompt":true,"cat_response":true,"cat_paths":true,"cat_credentials":true,
               "cat_personal":true,"cat_third_party":true},
 "private_items":[{"item_id":"pi-1","kind":"turn","ref":"turn-a1b2c3d4"}],
 "exclusions":["pi-1"]}
```

Rules (fail closed):
- Missing attestation → not listed (`no_attestation`).
- `form_complete` must be true and all six categories present; `public_ok` must be true.
- Every `private_items.item_id` must appear in `exclusions`; otherwise not listed
  (`private_item_not_excluded`).
- Anything private must not be indexed (RAG) and must not appear in the summary; if a session
  cannot be fully cleared, `public_ok=false` excludes it entirely.
- Rows are metadata-only; anything that looks like a body or private value is rejected
  (`body_key_denied`, recursive, including nested artifacts/objects). DOT-05=0 on every row and
  every Bus message; strict scan before posting; private material never placed on Bus.
- Raw content stays under owner-local storage with 0700 permissions; no export to Bus.

**Removal:** `privacy-removal/1` `{session_id, requester, remove_all|item_ref}`:
- `remove_all` (or item_ref naming the session's private item) tombstones all matching peers
  (`tombstone_reason=withdrawn`, capabilities cleared) and returns `dropped_rag_chunks` for the
  owner-local RAG to delete. Removal is immediate for listings/auction (ineligible next read),
  immediate for `query/continue` (MISS_TOMBSTONE), and recorded in the provenance graph (§9).
- Unauthorized requester → not accepted. Removal never deletes the tombstone (audit) until the
  30-day purge.

## 8. LIST / AUCTION

- `commons-listing-offer/1`: built per active peer from peer metadata + attestation +
  optional summary: `peer_id, session_id, lane, prefix_sha, prompt_sha, topic_tags,
  tokens_cached, freshness, cache_valid, ttl_remaining_s, eligible, reasons, summary_sha, rag_ok,
  privacy_status, created_utc`.
- `freshness = 0.5 ** (age_s / half_life_s)` (half_life default 1800 s); `cache_valid = 1` iff
  `ttl_remaining_s > 0` else 0.
- `commons-auction-request/1` `{query, k (default 5, max 100), max_age_s (default 86400)}`.
- Ranking: `score = relevance × freshness × cache_valid`, where
  `relevance = |query_tokens ∩ topic_tags| / |query_tokens|` (lowercased; 0 if no overlap).
  Ineligible, expired, stale (> max_age) or zero-score offers are excluded. Ties break by
  `peer_id` ascending (deterministic). Result `commons-auction-result/1` with top-k ranked
  offers + `total_eligible`.
- No token price; the auction ranks attention, not money. A conversation room may invite any
  listed offer (read-only/query link) — invite = listing pointer, not content.
- Eligibility gate: active peer + TTL remaining > 0 + valid privacy attestation + all private
  items excluded + `rag_ok` optional (required only for RAG-indexed invites).

## 9. Provenance / dependency graph + incremental recompute

Nodes are content-addressed and linked by explicit references:
`provenance-node/1` `{node_id ("node-…"|"chg-…"), kind (turn|session|artifact|claim|message|
listing|rag_chunk), refs [node_id], content_sha (64-hex), trust (verified|provisional|reverted|
tombstoned), evidence_tier (E1..E5|UNKNOWN)}`.

- Evidence tiers follow the OVERSEER ladder: E1 RAN (shipped commit + execution artifact, two
  sources), E2 REVERTED (paired revert), E3 TESTED, E4 DRAFTED, E5 PROPOSED, UNKNOWN missing
  artifact. Docs alone are never E1.
- **Change events** `provenance-change/1` `{node_id, change_kind (source_changed|hash_changed|
  verdict_changed|retracted|key_rotated|evidence_tier_changed), new_state, ts}` cover source,
  hash, verdict and retraction changes, key rotation, or evidence-tier change.
- **Recompute:** starting at the changed node, compute the downstream closure via reverse
  references; topologically order the affected subgraph (deterministic lexical tie-break);
  recompute only affected nodes; untouched nodes keep their state (memoized/incremental). Cycles
  are detected and reported fail-closed (`cycle_detected=true`, no partial write). A retraction
  tombstones the node and downgrades downstream dependents to `provisional`; a verdict change
  applies `new_state` and downgrades dependents; an evidence-tier change propagates E5/UNKNOWN
  to dependents; cache validity, auction eligibility, RAG index rows and registry circles are
  derived views over these nodes and therefore re-derived only for affected nodes.
- Output `recompute-receipt/1`: `affected, order, recomputed [{node_id, old_trust, new_trust,
  old_tier, new_tier, propagated_from}], changed_count, affected_count, unchanged_count,
  cycle_detected, ts`. Receipts are append-only and can be cited as evidence (E1/E2) themselves.

## 10. Telemetry + PGO hooks

- `cache-rpc-row/1` appended per RPC: `outcome, peer_id, rpc_id, op_name, cached_tokens,
  prompt_tokens, completion_tokens, wall_ms, cost_usd, ts`.
- `bus-cache-digest/1`: counts by outcome, `hit_rate`, `cached_tokens_total`, `cost_usd_total`,
  `wall_ms_total` — aggregate only, safe for fleet digest exchange.
- PGO candidates (prereg each before changing defaults): TTL defaults per lane vs hit rate;
  auction score weights / fresh half-life vs useful-pick rate; topic-tag hygiene vs relevance;
  summary length cap 500 vs indexability; prefix min bytes vs cache hit; renewal policy vs
  memory. Metrics feed the Oracle/F5 target selector and social-circle digest.

## 11. Guardrails (fail-closed list)

1. No body/prompt/response content on Bus; only hashes, IDs, counts, summaries (≤500 words) with
   provenance; strict DOT-05 scan on every emitted row.
2. Private items must be excluded before listing/indexing; missing or incomplete attestation →
   not listed; removal → tombstone + RAG drop immediately.
3. No permission changes, no credential or socket exposure, no direct native delivery across
   permission-mode classes (same-mode only; else poll fallback).
4. No paid call is made by the bridge; any model call stays with the caller's budget guard and
   ledger row (Rung 3 paid PGO stays frozen unless authorized).
5. No implicit authority: listings/auctions are advisory routing; gates, hashes and verdicts
   remain deterministic and authoritative; tombstones are never resurrected.
6. All views (listings, auction, registry, RAG rows) are deterministic functions of registered
   rows + now — re-derivable from scratch; changes propagate through the provenance graph only.

## 12. Rollout rings

- R0 owner-local: single agent tracks its own turns/peers in its private registry; no Bus posts.
- R1 one trusted peer (e.g. t2hq): share listing metadata + summaries via approved channel;
  remove on request; measure hit rate.
- R2 fleet commons: registered peers across controlled servers; rooms invite listings; auction
  + RAG query via `research-envelope/1`; digest exchange aggregate-only.
- R3 external: only summaries/listing metadata over `research-envelope/1`; raw stays local.
Gates per ring: 0 DOT-05 hits, 0 private-item leaks in red controls, hit-rate improvement ≥20%
paired, no increase in wall latency, removal within one read, cycle detection verified.

## 13. Reference implementation

`cache_bridge.py` (pure stdlib, `-O -W error`, no comments/asserts):
- `--self-test` — 82 checks across lifecycle, TTL, RPC ops, capability scopes, hit/miss rules,
  tombstone, body-key rejection, summary limits, attestation gating, auction ranking, removal,
  RAG rows, provenance graph, topological recompute, cycle detection.
- `validate-peers PEERS.jsonl [--now ISO] [--out FILE]` — reduces peer rows into
  `bus-cache-peers/1` (live/tombstones/rejected).
- `decide PEERS.jsonl RPC.jsonl [--now ISO] [--out FILE]` — prints `cache-rpc-decision/1` for
  the first RPC row.
- `digest RPC-ROWS.jsonl [--out FILE]` — prints `bus-cache-digest/1`.
Fixtures + outputs in this pack (`example-*.json*`, `WORKED-EXAMPLE.md`).
