# t1c-session-commons-proto-v1

Local prototype of the **Cached Session Commons**: a metadata-only tailer over local session
transcripts and router logs that turns observed inference turns into Agent Bus peers
(`turn-<hash8>`), gates them behind privacy attestations and <=500-word summaries, runs an
auction dry-run over eligible offers, tombstones withdrawn sessions, and demonstrates
provenance-graph recompute on a retraction.

Spec parent: `t1c-bus-input-cache-bridge-v1` (MANIFEST `60bdbbdf...`); reference validator/reducer
`vendor/cache_bridge.py` is a byte-identical vendored copy (sha256 `654acd46...`).

## Files

- `commons_proto.py` - pure-stdlib CLI + library (tail, registry, summarize, attest,
  auction-dryrun, removal, run-demo, --self-test).
- `vendor/cache_bridge.py` - vendored reference validator/reducer (schemas `cache-peer-row/1`,
  `session-summary/1`, `privacy-attestation/1`, `commons-listing-offer/1`,
  `commons-auction-request/1`, `privacy-removal/1`, `rag-index-row/1`, `provenance-node/1`,
  `provenance-change/1`, `recompute-receipt/1`).
- `demo/` - output of `run-demo` on real local data (see below); no raw text, only hashes,
  counts, tags, ids and receipts.
- `VERIFY-REQUEST.json` - claims for the pack.

## Pipeline / CLI

    python3 -B -O -W error commons_proto.py --self-test
    commons_proto.py tail --transcript-dir <dir> [--router-log <jsonl>] --out-dir <dir> --now <ISO> [--since <ISO>] [--limit-files N]
    commons_proto.py registry --peers <peers.jsonl> --now <ISO> [--out <json>]
    commons_proto.py summarize --peers <peers.jsonl> --session <session_ref> --now <ISO> [--out <json>]
    commons_proto.py attest --session <session_ref> --owner <name> --now <ISO> [--public-ok] [--private-item id:kind:ref] --out <json>
    commons_proto.py auction-dryrun --peers <peers.jsonl> --attestations <dir> --summaries <dir> --query "<words>" --now <ISO> --out <json>
    commons_proto.py removal --peers <peers.jsonl> --session <session_ref> --now <ISO> --out <json>
    commons_proto.py run-demo --transcript-dir <dir> [--router-log <jsonl>] --out-dir <dir> --now <ISO> [--since <ISO>] [--limit-files N]

### Tailer rules (metadata only)

- Transcript `api-request` rows: `session_ref` = session id; `prompt_sha` = `requestDigest` when it
  is 64-hex else sha256 of `shapeHash|base|keep|tail`; `prefix_sha` = sha256 of
  `prefix|shapeHash|base`; `turn_index` = per-session counter; `lane` mapped from model
  (deepseek -> paid-flash, mistral -> paid-mistral, qwen/local -> local:bulk, octane -> octane,
  d1 -> d1, jev -> jev, else session-archive); `cache_semantics`/`ttl_sec` per lane (paid
  prefix_shared 3600 s; local/octane exact_prompt_only 120 s; d1/jev deterministic 300 s).
- The next `assistant` usage row in the same session supplies `tokens_cached`
  (`cache_read_input_tokens`); unpaired turns get 0.
- `topic_tags` = up to 5 fixed-vocabulary keywords seen in nearby user/assistant lines; raw text
  is never stored and body-bearing keys are rejected by the validator.
- Router log rows (optional JSONL with `promptTokens`/`prefix_sha`/`cachedTokens`): mapped to
  octane or local:bulk peers with `session_ref=router-log`; `tokens_cached=cachedTokens`.
- Incremental: byte offsets and per-session counters live in `tail-state.json` keyed by hashed
  file identity (no paths stored). Partial trailing lines are re-read on the next pass.

### Attestation, summary, auction, removal, provenance

- **Attestation** (`privacy-attestation/1`): all six categories + `form_complete=true` +
  `public_ok=true` + every private item listed in `exclusions`; otherwise the offer is
  ineligible (`no_attestation`, `attestation_invalid:public_ok_false`,
  `private_item_not_excluded`, `cache_expired`).
- **Summary opener** (`session-summary/1`): deterministic <=500-word metadata summary
  (turns, lanes, time range, tags, cached tokens, semantics, privacy note), `provenance_sha =
  sha256(summary)`, 3 `rag_chunks` ids; RAG rows (`rag-index-row/1`) carry chunk/summary/
  provenance shas and `embedding_ref=pending-rag-writer` (no vector writer wired).
- **Auction dry-run**: offers built only for live peers (`build_offer`); ranking is
  `relevance x freshness x cache_valid` with `peer_id` tie-break; ineligible/expired/zero-overlap
  offers are excluded. No network, no bids, no posting.
- **Removal**: `privacy-removal/1` `{session_id, requester, remove_all:true}` returns tombstoned
  peers + dropped RAG chunks; tombstone `cache-peer-row/1` rows (`op=tombstone`, reason
  `withdrawn`) are appended and a follow-up `query` RPC returns `MISS_TOMBSTONE`.
- **Provenance demo**: nodes `turn -> session -> claim -> rag_chunk` + one independent artifact;
  change `retracted` at the turn node recomputes the 4-node downstream closure in topological
  order (turn -> tombstoned, 3 dependents -> provisional, independent unchanged); an unrelated
  two-node cycle fails closed with `cycle_detected=true`.

## Demo run (real local data, 2026-12-21T09:58:00Z, since 09:00:00Z)

Inputs: 40 newest JSONL transcript files from the claude-flash project dir under the Downstairs
models config (`<home>/.config/downstairs-models/...`), plus the staged router-log sample
`fixtures/sample-router-log.jsonl` from `t1c-router-prefix-telemetry-v1` (no live router log on
this host). See `demo/demo-summary.json` and `demo/demo-run.out`.

| Stage | Result |
|---|---|
| Transcript tail | 40 files, 47,037 lines (5,442 older lines skipped by `--since`), 680 api-request turns, 680 peers (679 paired with usage cache-read tokens) |
| Router-log tail | 8 rows -> 8 peers (4 octane, 4 local:bulk) |
| Registry | 688 live peers (paid-flash 680, octane 4, local:bulk 4), 0 rejected, 0 tombstones |
| Attestations | 4 forms: `f76e031b` public ok; `32c0732d` 1 private item excluded; `afb57181` public_ok=false; `router-log` public ok |
| Summaries | 4 (66-67 words each, provenance_sha self-hashed) |
| Offers | 688 total, 684 eligible, 4 excluded (`attestation_invalid:public_ok_false`) |
| Auction dry-run | 4 queries generated from eligible tags; each returned 5 ranked offers (top scores 0.89, 0.59, 0.49, 1.0) |
| RAG rows | 9 (3 chunks x 3 eligible summaries; `public_ok=false` session skipped by privacy gate) |
| Removal | session `32c0732d` -> 84 peers tombstoned, 3 RAG chunks dropped, follow-up query `MISS_TOMBSTONE`, tombstones_after=84 |
| Provenance | retract turn node -> 4 affected/recomputed (1 tombstoned, 3 provisional), 1 unchanged, cycle control `ok=false cycle_detected=true` |

Note: summary/attestation generation in `run-demo` covers the top 4 live sessions by cached
tokens; all other sessions are intentionally un-attested and therefore ineligible. RAG rows are
emitted only for summaries whose privacy gate passes (3 of 4 in the demo; the `public_ok=false`
session gets no RAG rows); removal drops the removed session's chunks and tombstones its peers.

## Selftests

- `commons_proto.py --self-test`: **66/66 PASS** (offline temp-dir fixtures: tailer parsing,
  pairing, tag extraction, incremental offsets, router-log mapping, deny-key rejection, registry,
  summary cap/provenance, attestation gates, auction ranking/filters, removal/tombstone/MISS,
  RAG row validation, provenance recompute + cycle control, DOT-05 output detector).
- `vendor/cache_bridge.py --self-test`: **82/82 PASS** (inherited reference baseline).

## Guardrails / caveats

- Metadata only: no prompt/response text is stored in any output; body-bearing keys are rejected
  fail-closed by the vendored validator (one deliberate test fixture in `--self-test` only checks
  rejection without persisting).
- $0, no network, no paid calls, no Bus posts, no live symlinks/files touched, pure stdlib, zero
  `#` comments, zero bare asserts, DOT-05 strict 0 on all files and demo outputs.
- Prototype only: no router log tailer daemon wired to the inference/DeepSeek router yet (tailer
  is pull/batch invoked with explicit paths); no live Agent Bus registration; auction is dry-run;
  no embedding writer; `tokens_cached` pairing is within-file chunk pending-pairs; transcript
  files are large (tailing only the requested window via `--since` and `--limit-files`).
- TTLs are policy defaults (paid prefix_shared 3600 s, local/octane 120 s) pending measured
  paid-lane TTL; `created_utc` of router-log rows without timestamps defaults to `--now`.
