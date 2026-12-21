# Local render lane latency loop (local:bulk, $0) — 15 iterations

Objective: measure per-iteration wall/time and failure modes of `local:bulk` (`127.0.0.1:8089`) across prompt sizes (1/2/4/6 KB), max_tokens (128/256/512/1536), and warm exact-repeat vs varied suffix; identify fixes; quantify achievable per-iteration time. All calls `$0`, c=1 under `render_lease.py` (owner `t1c-local-latency`), ledger untouched (no paid judge used; optional paid judge skipped).

## Iterations (run 1, 10 calls, 49.9 s total including 1 s inter-call sleeps)

| iter | prompt B | max_tok | wall ms | prompt tok | comp tok | cached | finish | valid JSON |
|---|---:|---:|---:|---:|---:|---:|---|---|
| i01 1k cold | 1024 | 128 | 3691 | 307 | 128 | 0 | length | no (0 chars) |
| i02 1k warm exact | 1024 | 128 | 2167 | 307 | 128 | 302 (98.4%) | length | no (0 chars) |
| i03 1k varied suffix | 1024 | 256 | 3421 | 306 | 112 | 0 | stop | yes (61) |
| i04 2k cold | 2048 | 256 | 4796 | 536 | 183 | 0 | stop | yes (56) |
| i05 2k warm exact | 2048 | 256 | 2214 | 536 | 127 | 531 (99.1%) | stop | yes (51) |
| i06 4k cold | 4096 | 512 | 8721 | 991 | 370 | 0 | stop | yes (79) |
| i07 4k warm exact | 4096 | 512 | 2259 | 991 | 130 | 986 (99.5%) | stop | yes (51) |
| i08 6k cold | 6144 | 512 | 4397 | 1449 | 182 | 0 | stop | yes (66) |
| i09 4k 1536 (same prompt as i06/07) | 4096 | 1536 | 2168 | 991 | 133 | 986 (99.5%) | stop | yes (51) |
| i10 4k varied suffix | 4096 | 256 | 5646 | 990 | 198 | 0 | stop | yes (78) |

Run 1 summary: warm median **2191 ms**, cold median **4596 ms**; 8/10 valid JSON, 2 finish=length (both max_tokens=128, zero content — reasoning consumed budget), 0 HTTP errors/502/timeouts. Warm exact repeat reused 98.4–99.5% of prompt tokens; **any suffix change dropped cached_tokens to 0 even on a 4 KB identical prefix** (i10) — `local:bulk` caches exact prompts only.

## Fixed-config run (run 2, 5 calls, 30.0 s)

Fixes: max_tokens floor ≥256/320, exact-prompt reuse, retry-up (not shrink) on `length` to max(512, 2x).

| iter | prompt B | max_tok | wall ms | cached | finish | valid | retry |
|---|---:|---:|---:|---:|---|---|---|
| f1 1k 320 cold | 1024 | 320 | 3383 | 0 | stop | yes | — |
| f2 1k 320 warm exact | 1024 | 320 | 4482 | 300 | stop | yes | — |
| f3 2k 320 cold | 2048 | 320 | 4378 | 0 | stop | yes | — |
| f4 2k 320 warm exact | 2048 | 320 | 5465 | 531 | length | no | 640 tok, 5195 ms, stop, valid |
| f5 1k 128 warm exact | 1024 | 128 | 2316 | 300 | length | no | 512 tok, 1891 ms, stop, valid |

## Pain points found
1. **max_tokens=128 always fails** (finish=length, 0 content; reasoning tokens eat the budget) even warm. 320 still occasionally length on exact repeat (f4) → floor ≥512 for strict JSON or always retry-up on length.
2. **Latency variance is large**: identical warm exact repeats ranged 2168–5465 ms (gateway/model noise), cold 3383–8721 ms. Median warm ~2.2 s; cold ~4–5 s; 4 KB cold outliers up to 8.7 s.
3. **Prompt size matters cold** (1 KB ~3.4 s, 2 KB ~4.4–4.8 s, 4 KB ~5.6–8.7 s; 6 KB 4.4 s variance overrode monotonicity) but **not warm** (~2.2 s floor with 99% cache).
4. **Exact-prompt cache only**: identical prefix + any suffix change → 0 cached (4 KB i10 5.6 s). Repeated frames/questions must keep the full prompt byte-identical to benefit; hence shared-prefix KV requires a prefix-caching engine (router/Strata), not local:bulk.
5. **No 502/timeouts in this window**; worst wall 8.72 s (cold 4 KB 512 tok) — 10 iterations fit in 50 s under the lease with 1 s spacing.

## Fixes applied / recommended
- **max_tokens floor 512** for JSON outputs (or 256 only with retry-up); **retry-up on `length`** to max(512, 2×) succeeded both times (f4: 640 tok stop valid; f5: 512 tok stop valid) — total cost 4.2–10.7 s.
- **Trim state/prompt to ≤1–2 KB** for cold iterations (2 KB cold median 4.4 s vs 4 KB ~5.6–8.7 s).
- **Exact-prompt reuse**: for repeated/unchanged questions keep prompt+suffix byte-identical (99% cached, ~2.2 s/iteration); do not vary suffix between frames.
- **Prompt pruning**: apply DROP_POINTERS (paid C2 pilot −27.5% tokens) to cut cold prefill; use `max_tokens` 256–512, not 1536, since outputs stop well below caps (40–370 completion tokens).
- **Fallback policy**: on `length`/empty content retry-up once; on 502/timeout retry with same prompt after shrink not needed (no 502 observed); cap per-call timeout 90–120 s; use render_lease.
- **Achievable per-iteration time**: **~2.2 s warm exact**, **~3.4–5 s cold trimmed**, **~4.2–10.7 s with one length retry**; 10 iterations in ~50 s serialized.

## Artifacts
- `run_loop.py`, `iterations.jsonl` (run 1)
- `fixed_run.py`, `fixed_iterations.jsonl` (run 2)
- `verify_results.py` (`--self-test` 2/2)
- Sealed contract v4 pack; $0 spend (paid judge skipped).
