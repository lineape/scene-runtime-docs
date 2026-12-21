# Rollup & cadence — micro-frame -> fast pass -> hourly deep

Three tiers, each cheaper per step than the last; the micro-frame never replaces the deep render.

| Tier | Period | Budget | What runs | Where |
|---|---:|---:|---|---|
| Micro-frame | 5 s (12 FPM), 10 s (6 FPM), 20 s (3 FPM) | <=5 s hard | deterministic delta watch + anomalies + dir fingerprints + liveness + memoized audit + optional 1 D1 item / 1 Jev anchor / template+<=128-token half-render on delta | this tool (`wayfinder_microframe.py --loop --interval 5`) |
| Fast pass | 15 min | ~1-5 s (no render) | full fleet scan, nudger, science slice, report, social beats, render policy auto (delta/hour) | `t1c_hourly_wizard.py --launch --fast` (cron `7,22,37,52 * * * *`) |
| Deep pass | 60 min | minutes | full scan + one local render (<=8192/3072 tokens) + cold replay sample + broader science rotation | `t1c_hourly_wizard.py --launch` (hourly) |

## Rollup fields in each frame
- `rollup.fast_period_s` 900, `rollup.deep_period_s` 3600
- `rollup.fast_due_in_s`, `rollup.deep_due_in_s` — seconds until next fast/deep pass if the state
  carries `last_fast_epoch` / `last_deep_epoch` (0 when due/unknown)
- `rollup.full_render_cold_replay` = `hourly_deep_only`

## When a micro-frame should wake a higher tier (heuristic for the consumer)
- any anomaly in `anomalies[]` (esp. `STATUS_ANOMALY/BLOCKED`, `TAMPER_SUSPECT`, `STOP_FLAG`) -> fast pass now
- `NEW_STAGE_INBOX_ITEM` -> invoke `stage_inbox.py --once` worker
- delta of `dir:*` with `pycache`/tamper -> fast pass (cleanup/verify)
- `jev` urgent noul >= 0.70 on delta -> fast pass
- otherwise frames are heartbeats; no action.

## Refactoring nuance into higher FPS (why this is cheap)
- Directory fingerprint uses `os.scandir` name+mtime_ns+size (not deep walk); deep verify only for
  changed dirs; SHA256 only for mtime-changed files against SHA256SUMS.
- Liveness uses loopback `connect_ex` (50 ms) and `os.kill(pid,0)` instead of parsing /proc trees.
- Truth audit/follower scan memoized by input hash (recomputed only on change).
- Micro-science spreads coverage across frames: 1 D1 item (~134-500 ms) or 1 Jev anchor (~260 ms,
  $0.00001/q) per frame, so 12 FPM yields ~12 items/min without a batch call.
- Pure-stdlib bootstrap CIs run over cached sample arrays (ms) rather than recomputing metrics with
  model calls.
- Full render + cold replay stay hourly: they are wall-heavy and 502-prone at large completion sizes.
