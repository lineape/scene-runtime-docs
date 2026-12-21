# Cheat card — Router prefix telemetry (shadow) + cache facts

Status: measured shadow fixtures / PENDING_LIVE for router logs | Cost: $0 | Pack: `t1c-router-prefix-telemetry-v1` (`bd316830…`)

## What it does
`router_prefix_telemetry.py` reads router log JSONL and `/metrics` and derives a shadow telemetry row:
- `prefix_sha` (router hex or `sha256(normalize(prompt))[:16]`), `chunk` (source/size/bucket),
  `state` (`cold` / `warm` / `hot >= 0.90` / `unknown`), plus hit-rate summary.
- Output schemas: `router-prefix-telemetry-row/1`, `router-prefix-telemetry-summary/1`, with `shadow: true`.

## Validators / alerts
stale prefix vs expected; fingerprint mismatch; prefix fingerprint conflict; invalid prefix format;
chunk instability; cold-after-warm sequence; rejected rows; hit below threshold; metrics-vs-log
reconcile mismatch (tolerance max(25, 5%)). Verdict PROMOTE only if hit >= threshold and no alerts.

## Drift check
`router-prefix-telemetry-drift/1`: hit-rate abs delta > 0.10, TV distance state/chunk > 0.20, server
share > 0.15, group > 0.20, vanished prefixes > 0, reconcile shift > 50 -> OK / DRIFT / NO_BASELINE.
Missing/empty log -> `PENDING_LIVE` (no fabricated rows). CLI exits 0/2/3/64.

## Measured evidence (offline fixture)
8-row log hit_rate 0.549 -> ALERT/REVERT (5 stale, 1 fp conflict, 1 invalid, 1 cold-after-warm);
baseline 0.94 -> DRIFT (hit delta -0.39, state TV 0.50, 2 new prefixes). Self-test **114/114**.

## Cache facts across lanes (2026-12-21)
- local:bulk loopback: exact-prompt cache only — warm exact 2.19 s (~99.5% cached), cold 4.60 s;
  any suffix change on a 4 KB identical prefix -> 0 cached; TTL >= 60 s (4.6 KB pinned prefix, 60 s: 992/997).
- One-node Strata engine smoke (direct engine, 22/22 HTTP 200): exact-prompt warm 99.1/99.5/99.7% cached
  (0.34–0.38 s vs 2.2–2.8 s cold); varying suffix first call 0 cached despite identical `prefix_sha`;
  TTL 4 KB warm at +0/+10/+70 s. **Verdict: REVERT/NULL for shared-prefix KV reuse** (exact-prompt warm only).
- Live router cache hits in chat/bulk logs: ~2.8% chat / ~3.9% bulk (mostly cold) at snapshot time.
- Nuance: prompt byte-stability is the lever; do not vary the suffix if you want a cache hit.
