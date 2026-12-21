# t1c-wayfinder-microframe-v1 — cheap 5-second Wayfinder micro-frame (12/6/3 FPM)

Cheap, deterministic, in-process delta watcher for the Hourly Wayfinder. Answers "did anything change
since the last frame, and is any of it anomalous?" in tens of milliseconds so it can run at **12, 6,
or 3 frames per minute** inside a hard 5-second wall budget, with **no local model render** by default.
Full render + cold replay stay on the hourly deep pass; the 15-minute fast pass keeps scan/nudger/science.

## Cadence
| `--interval` | FPM | Use |
|---:|---:|---|
| 5 s | 12 | delta heartbeat + anomaly watch |
| 10 s | 6 | lighter watch |
| 20 s | 3 | minimal watch |
`--loop --interval 5 --count N` runs N frames; `--once` runs one frame.

## What each frame does (in-process, stdlib only)
1. **Key file stats/hashes (~10 sources):** T19-STATE.json/.md, agentbus inbox tail (size+mtime+tail sha
   + last seq), BLOCKER-BOARD.md, hourly STATUS.json (+parsed fields), latest.md, ledger tail
   (cumulative_usd), STOP flag, watch.pid.
2. **Incremental dir fingerprints:** `os.scandir` name+mtime_ns+size hash for vibe-builds-20261221,
   upstairs-bundles (staged), stage-inbox, t1c-forks; cached in state. Only **changed dirs** are
   deep-verified: `__pycache__` count and changed-file-only SHA256 tamper check against a pack's
   SHA256SUMS (files are hashed only when their mtime changed since the last deep verify).
3. **Liveness:** loopback connect probes for 8088/8089/18180/18181 (50 ms timeout) and `os.kill(pid,0)`
   for pidfile/marker processes.
4. **Memoized truth audit + follower scan:** cursor/head/stage/ledger conflict detection and follower
   count keyed on file hashes; recomputed only when inputs change.
5. **In-process checks (no subprocess):** `pgo_prereg` structural check (claim/arms/thresholds/budget.ledger/
   holdout.exclusion_ledger) and stage-inbox pending count.
6. **Optional micro-science:** `--micro-science` runs **1 D1-2b item per frame** (canonical single-question
   dict, 134-500 ms) rotating over `--science-items`; `--jev-anchor` runs **1 Jev anchor per frame**
   (~260 ms, 1 question = $0.00001, ledger row, cap `--jev-cap-usd`).
7. **Optional on delta only:** `--jev` single Jev call (2 typed questions: urgent noul + kind choice)
   for fast-pass triage; `--tiny-render` half-render = deterministic template + <=128-token local:bulk
   fill (64 tokens, bounded timeout, $0). **No full local:bulk render ever happens here.**
8. **Pure-stdlib bootstrap CIs:** if `--samples-file` exists, 500-resample bootstrap over cached sample
   arrays (deterministic seed), memoized by data hash.
9. **Wall guard:** hard `--wall-budget-sec` (default 5); if exceeded the frame is marked `truncated: true`,
   `ok: false`; per-frame `wall_ms` and `skipped` list are recorded.

## Outputs
- `<state-dir>/micro-frames.jsonl` — one JSON line per frame: `kind` (`first_run|delta|heartbeat`),
  `changed[]`, `delta.before/after`, `anomalies[]`, `audit`, `inproc`, `render` (local render skipped),
  `jev`, `micro_science`, `jev_anchor`, `stats_ci`, `skipped[]`, `wall_ms`, `rollup.fast_due_in_s/deep_due_in_s`.
- `<state-dir>/micro-state.json` — memoized snapshot + dir cache + audit cache + CI cache + jev hour spend.
- State dir defaults to `<work-root>/hourly-reports/`; use `--state-dir` for tests/isolated runs.

## Anomaly rules (cheap, deterministic)
`STATUS_ANOMALY` / `STATUS_BLOCKED`, `STAGE_FAILED_INCREASED`, `STAGE_CONFLICT_INCREASED`,
`NEW_STAGE_INBOX_ITEM` (low; invoke worker on new pack), `PID_DEAD`, `PORT_DOWN`, `STOP_FLAG`,
`LEDGER_JUMP` (> +$0.05/frame), `LEDGER_NEGATIVE` (non-monotonic), `TAMPER_SUSPECT` (changed-file
SHA256 mismatch vs pack SHA256SUMS), `PYCACHE_IN_SEALED` (pycache dirs in changed pack).

## Live smoke (measured)
- first frame on real workspace: ~300 ms (cold: shallow scans + first deep verify of all pack dirs)
- steady heartbeat frame: ~18 ms (no changed dirs, audit memoized)
- selftest: 32/32 under `python3 -B -O -W error`

## Run
```
python3 -B -O -W error wayfinder_microframe.py --self-test
python3 -B -O -W error wayfinder_microframe.py --once --no-write --interval 5
python3 -B -O -W error wayfinder_microframe.py --loop --interval 5 --micro-science --jev-anchor
python3 -B -O -W error wayfinder_microframe.py --status
```
Env/config overrides: `--state-dir`, `--interval`, `--wall-budget-sec`, `--jev`, `--jev-cap-usd`,
`--tiny-render`, `--micro-science`, `--jev-anchor`, `--science-items`, `--d1-endpoint`,
`--samples-file`, `--prereg-file`, `--endpoint`.

## What this is not
- Not a renderer: full local render + cold replay remain hourly-deep work.
- Not a scheduler: it emits frames; an external cron/loop or the 15-min fast pass consumes them.
- Token/latency hooks: local:bulk exact-prompt cache only; D1 and Jev are per-call; the micro-frame
  avoids models entirely unless explicitly enabled.
