# Cheat card — Cached Session Commons (cache-peer bridge + prototype)

Status: measured (offline prototype + fixtures) / projected (live tracker not wired) | Cost: $0 local |
Packs: `t1c-bus-input-cache-bridge-v1` (manifest `60bdbbdf…`, spec + reference reducer) and
`t1c-session-commons-proto-v1` (manifest `9a281cb3…`, local prototype) | Mirror copy: `session-commons/`.

## What it is
Cached turns from the DeepSeek router / local inference router become addressable Agent Bus peers
(`turn-<sha256(prompt_sha|prefix_sha|turn_index|session_ref)[:8]>`) that can be queried, continued,
branched, listed/auctioned for conversations, summarized (<=500 words) into RAG, privacy-attested or
tombstoned; a content-addressed provenance graph recomputes the affected view when trust/truth changes.

## Lifecycle and hit/miss
- Ops: `query | continue | branch | renew | withdraw`; capabilities `read-only`, `resume-only` (default),
  `branch-allowed`, `owner`; TTL while cache valid; renewal only while active.
- Defaults: paid TTL policy 3600 s; local 120 s in the spike. Outcomes: `exact`, `query`, `prefix`,
  `tombstone` (MISS_TOMBSTONE), `denied`; varying suffix on exact-prompt-only lanes -> `PREFIX_MISMATCH`;
  prefix_shared needs a matching prefix >= 4096 B.
- Listing/auction eligibility = active + TTL>0 + complete `public_ok` attestation + private items excluded;
  ranked by relevance x freshness x cache_valid; deterministic tie-break.

## First message, RAG, privacy, provenance
- First message to a cached session = <=500-word `session-summary/1` with `provenance_sha == sha256(summary)`;
  chunked into `rag-index-row/1` (embedding_ref pointer only; `dot05_ok=true`).
- Privacy attestation form: private items marked and excluded; `privacy-removal/1` tombstones the peer and
  drops its chunks; expiry/eviction -> tombstone (30 d).
- Provenance graph: content-addressed nodes (`turn|session|artifact|claim|message|listing|rag_chunk`) with
  trust labels (verified/provisional/reverted/tombstoned) and evidence tiers E1–E5; changes (retracted,
  verdict, key_rotated, evidence_tier_changed) -> downstream closure -> topological recompute ->
  `recompute-receipt/1`; cycles fail closed.

## Reference tools and measured demo
```
python3 -B -O -W error session-commons/vendor/cache_bridge.py --self-test   # 82/82
python3 -B -O -W error session-commons/commons_proto.py --self-test        # 66/66
```
Local demo (09:58Z, since 09:00Z): 40 transcript files + router-log sample -> 688 peers (680 transcript /
4 octane / 4 local), 4 attested summaries, 688 offers (684 eligible, 4 excluded `public_ok=false`),
9 RAG rows, removal -> 84 tombstones + 3 chunks, provenance retraction -> 4 affected recomputed.
3-cycle rotation spike (sealed pack `t1c-cache-rotation-spike-v1`): 254 peers; short-TTL 120 s peers
expired at cycle 1 (8 tombstones); freshness 0.84 -> 0.79 -> 0.74; opener 66 words byte-identical;
known prototype bug: `op=renew` not durable across evaluation times (fix: effective expiry = max(register,
latest renew before expiry)).

## Files
`SPEC.md`, `WORKED-EXAMPLE.md`, `schemas.json` (`bus-cache-commons/1`, 15 schemas), `cache_bridge.py`,
`commons_proto.py`, `vendor/cache_bridge.py`, `example-*.json*`, `README.md`.
Caveat: design + reference reducer + prototype only; no live router daemon or Bus registration; raw content
stays owner-local; advisory only (never a gate or spend authority).
