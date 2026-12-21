# Cheat card — Hourly Wayfinder

Status: measured (local loopback, $0) | Cost: $0 local unless paid fallback explicitly enabled
Basis: `hourly-wayfinder/` (PROCLAMATION, RUNBOOK, QUICKSTART), `wayfinder-template/`, `time-ladder/`.

## What it is
A repeatable hourly loop that fingerprints sensors, applies deterministic rules, consults calibrated
judges, takes at most one bounded action, writes a 17-field receipt, and reports a pointer + one
recommendation. Cadence: 15-minute fast passes (`7,22,37,52 * * * *`, flags `--launch --fast`) plus an
hourly deep pass (`7 * * * *`). Render policy `auto` = one $0 render per hour or on delta.

## Loop rooms
`tick_gather -> fleet_scan -> pgo_dials -> safe_tuneups -> science_slice -> dump_list_disposition ->
render_hour -> report -> next_hour_plan`, with gates for DOT-05, budget cap, STOP flag, no external push.

## Beats in the fast/deep pass
- `pgo_playbook_check`, `letter_status`, `stage_inbox_once` (pipeline beats D01–D12: stage/verify/board/state)
- `social_beats_v2` (outbound-aware social health; writes `SOCIAL-DYNAMICS-<hour>.md/.json`)
- `oracle` (self-F5 next-best-change + next big step for 8 targets; writes `ORACLE.md/.json`)
- `five_blockers` (literal blockers question; up to 5 items; D1 scoring; t1c answers recorded)
- `nudger` (deterministic next-action verdict), `dev_tools` (bounded one-line tools), `render`

## Measured numbers (2026-12-21, local loopback, $0)
- Micro delta heartbeat (17 signals): median 7.3 ms -> fits 5 s / 12 FPM tier.
- Fast scan: median ~1.24 s (`--fast`) vs ~2.26 s standard (n=6/5).
- Hour-08 fast pass with render: 18.96 s total, of which render **17.30 s (91.2%)**; 1252 tok @ 72.4 tok/s,
  cached 0 (dynamic suffix). Non-render: nudger 0.47 s, bus poll 0.22 s, ledger parse 0.20 s.
- Trimmed-state render 1536/3072 tok: **14–16 s**; full-context prior render 64.1 s (2628 tok @ 83 tok/s).
- E6 tuned combo (Jev 4-question classify + short-state <=480 chars, 128/512-token slot-fill with
  strict-JSON gate): **2.29 s vs 5.72 s** old combo (n=5 paired, sign p=0.0625; needs n>=10 for CI).
- local:bulk is exact-prompt cache only: warm exact repeat 2.19 s (98–99.5% cached), cold 4.60 s;
  changing the suffix gives 0 cached. TTL at 4.6 KB pinned prefix still 99.5% cached at 60 s.

## 17-field receipt (per action)
`scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s,
finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, model, state, wall_ms,
prompt_tokens, completion_tokens`.

## Gates / guardrails
DOT-05=0 on public/staged/Bus output; hourly paid cap $0.05 (shared ceiling $15, one ledger, every paid
call logged with cumulative_usd); STOP flag respected; single writer; sealed packs immutable (new vN);
no external push without operator; paid fallback reserve locked before spend (flock on ledger).

## Quick start
```
python3 -B -O -W error t1c_hourly_wizard.py checks --fast --no-write
python3 -B -O -W error t1c_hourly_wizard.py checks --fast --blockers
python3 -B -O -W error t1c_hourly_wizard.py --self-test
```
Outputs: `hourly-reports/hour-<utc>.md/.json`, `STATUS.json`, `snapshots/`, `deltas.jsonl`,
`ORACLE.md/.json`, `SOCIAL-DYNAMICS-<hour>.md/.json`.
