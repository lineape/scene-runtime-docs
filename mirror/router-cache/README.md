# t1c-router-cache-tracking-v1 — router-level cache tracking for the Hourly Wayfinder loop

Pure-stdlib offline reader that turns inference-router per-request log JSON and `/metrics`
lines into cache accounting the loop can act on: per-request and per-class cache-hit %,
warm/cold/hot state, `prefix_sha` correlation (with expected-prefix and state-fingerprint
checks), cold-vs-warm time-saved estimates, 17-field-compatible receipts, aggregates,
alerts, and append-only `hourly-reports/router-cache.jsonl` rows.

This is the router-side complement to the loop's local render receipts: `local:bulk` caches
exact prompts only, whereas the router covers 7 Strata GPUs with its own prefix cache
(state unknown until logs are read — live window was ~2.77% chat / 3.87% bulk hits, mostly
cold). The reader makes that cache visible and auditable per class.

## Files

| file | role |
|---|---|
| `router_cache_reader.py` | reader / summarizer / aggregator / alerts / CLI / `--self-test` |
| `fixtures/sample-router-log.jsonl` | synthetic router `finished`/`started` events incl. 4 intentionally invalid rows (bad JSON, negative tokens, cached>prompt, missing promptTokens) |
| `fixtures/sample-metrics.txt` | synthetic Prometheus text lines for the router metrics |
| `fixtures/sample-telemetry-reader.json` | synthetic output of Gemini's `router-prefix-telemetry-reader-v1` for the adapter seam |
| `out/sample-summary.json` | fixture run output (`--hit-threshold 0.90 --expected-prefix-sha ff00.. --state-fingerprint f1001`) |
| `out/router-cache-sample.jsonl` | one appended hourly row from the fixture run |
| `RUNBOOK.md` | commands, live seam, alert thresholds, integration notes |
| `D22-ROUTER-CACHE-NOTES.md` | Hourly Wayfinder science beat D22 notes |
| `VERIFY-REQUEST.json` | claims for the seal verifier |

## What it reads (router telemetry, per t2hq Bus 2993)

Per-request log events: `event` (`started`/`finished`/`accepted`), `promptTokens`,
`cachedTokens`, `completionTokens`, `queuedMs`, `firstByteMs`, `firstOutputMs`,
`firstVisibleTextMs`, `totalMs`, `server`, `group`, `projection`, `side`, `status`, plus
optional `profile`, `prefix_sha`, `state_fingerprint`, `scene_sha`, `chunk_size`.

Metrics: `prompt_tokens_cached_total`, `prompt_tokens_read_total`, `prompt_read_seconds`,
`prompt_read_router_seconds`, `queue_wait_seconds`, `generation_seconds`, `turn_seconds`
(labels `server`, `profile`, `group`, `client_key`, `turn`, `state`, `projection`).

Not emitted by the router today (derive or leave null): per-turn `prefix_sha`,
`chunk_size`, explicit cold/warm/hot, `gpu_node` naming, decode/prefill tok/s.
The reader derives state from `cachedTokens/promptTokens`, `decode_tok_s` from
`generation_seconds` or wall `totalMs`, and `prefill_tok_s` from `prompt_read_seconds`.

## Definitions

- **state:** `cold` (cached 0), `warm` (0 < cached < 90% prompt), `hot` (cached >= 90% prompt).
- **cache_hit_rate:** sum(cachedTokens) / sum(promptTokens) per class and overall.
- **class key:** `server|group|proj|noproj` (extended with profile when present via `profile` field).
- **time_saved_ms_cold_estimate:** `hit_rate * prompt_read_ms(base)` where base is
  `prompt_read_seconds*1000` when that metric is present for the server, else
  `totalMs * promptTokens/totalTokens` — an estimate, explicitly named.
- **verdict:** `PROMOTE` if hit_rate >= `--hit-threshold` and no stale prefix claim, else
  `REVERT` (same 17-field receipt vocabulary as the loop).
- **alerts:** overall hit below threshold; stale prefix claim (`prefix_sha` != expected);
  state-fingerprint mismatch; same `prefix_sha` seen with multiple `state_fingerprint`;
  parse errors (first 20).

## Run

```
python3 -O -W error router_cache_reader.py --self-test
python3 -O -W error router_cache_reader.py summarize --log fixtures/sample-router-log.jsonl \
  --metrics fixtures/sample-metrics.txt --expected-prefix-sha ff00aa11bb22cc33 \
  --state-fingerprint f1001 --hit-threshold 0.90 --out out/sample-summary.json
```

`summarize` with no `--log` (or a missing path) prints
`{"ok": false, "status": "PENDING_LIVE", ...}` and exits 3 — the explicit PENDING-LIVE seam
until a router host supplies its log/metrics paths.

## What is live vs synthetic

- **Synthetic only in this pack:** fixtures and the sample run; no router network access,
  no paid calls, no write outside `--out`/`--hourly-log` paths given.
- **PENDING-LIVE:** router `finished`/`started` log JSON lines and `/metrics` text; once a
  host with router access supplies a path (or an operator runs `summarize` there), the
  output feeds the Hourly Wayfinder beat `D22-router-cache`.
- **Adapter:** `--telemetry-reader-json PATH` ingests the output of Gemini's
  `router-prefix-telemetry-reader-v1` (list/`events`/`requests`/`rows` with snake_case or
  camelCase fields) so we do not duplicate that pack; if its schema differs, only
  `ingest_telemetry_reader` needs mapping.

## Guardrails

- Never claims router cache truth from local `local:bulk` numbers; PENDING-LIVE until logs.
- `cachedTokens > promptTokens`, negative numerics, and missing `promptTokens` rows are
  rejected and reported (never silently clamped into a receipt).
- `prefix_sha` is computed on normalized text (CRLF→LF, trailing spaces/newlines stripped)
  so the same prefix hashes identically across nights.
- No secrets, keys, or private host paths in outputs or fixtures; all cost fields 0.0.
