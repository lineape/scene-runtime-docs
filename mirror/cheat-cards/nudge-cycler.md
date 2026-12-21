# Cheat card — Nudge Cycler (scene + CLI + rotated dynamic workflow)

Status: measured (offline; offline selftests + deterministic demo) | Cost: $0 local | Pack:
`t1c-nudge-cycler-v2-v2` (manifest `36f36485…`) | Mirror copy: `nudge-cycler/` (8 files).

## What it is
One named Scene plus a reusable workflow template and deterministic CLI for cycling through nudger
sources (self-poker, hourly wayfinder, Oracle self-F5, five-blockers, pipeline beats, social/registry,
science queue, profiler tl;dr): same off-limits/already-done lists, bounded work per new item, PGO
prereg before experiment work, one receipt row per nudger, dry-stop when a full cycle finds nothing new,
then a weekly meta-PGO over cycler config arms.

## Scene rooms (`NUDGE-CYCLER.scene.md`, 19 rooms)
`cycle_start → gate_start → run_nudger → gate_nudger → pgo_prereg → gate_prereg → bounded_work →
gate_work → record_receipt → gate_receipt → next_selector`. From `next_selector`: `more → run_nudger`,
`another_cycle → cycle_start`, `dry → dry_stop`, `max_cycles → max_cycles_record`; both stop rooms lead
to `meta_pgo → gate_meta → summarize → done`; failed gates → `blocked`.

## CLI (`nudge_cycler.py`, 44/44 self-test)
```
python3 -B -O -W error nudge_cycler.py validate-config --config nudge-cycler.config.json
python3 -B -O -W error nudge_cycler.py plan --config nudge-cycler.config.json
python3 -B -O -W error nudge_cycler.py start --config CFG --state STATE.json
python3 -B -O -W error nudge_cycler.py next-step --config CFG --state STATE.json
python3 -B -O -W error nudge_cycler.py record --config CFG --state STATE.json --nudger KEY     --new-actions N --executed N --verified N --offlimits-hits N --wall-ms N
python3 -B -O -W error nudge_cycler.py meta-pgo --config CFG ...
```
Default config: 8 nudgers, 2 meta-PGO arms (`arm-order-default`, `arm-order-yield-first`), off-limits,
already-done, dry-stop = 0 new actions / full cycle, bounded work 240 s, max_cycles 3.

## Dynamic workflow
`nudge_cycler_workflow_gen.py` (40/40) renders config → self-contained Workflow JS with a stable common
prefix, off-limits/tried propagation, per-action prereg hook, receipt rows and dry-stop.
`nudge-cycler-3pass-rotated.js` is the generated 3-pass workflow: pass orders natural → reversed →
offset-3. Copy to a workflows folder or invoke by scriptPath. Caveat: the generated JS is a Workflow-tool
template, not a standalone runtime; dry-stop ends after the first dry pass.

## PGO layer
Per-action `t1c-pgo-preregistration/1` prereg emitted before experiment work; weekly meta-PGO compares
cycler-config arms on new_actions_per_cycle, executed_verified_pct, duplicate_offlimits_hit_rate,
wall_per_cycle_ms, dry_cycle_index with a paired sign-test verdict; zero-yield nudgers dropped, productive
ones promoted. Receipt rows carry cycle, nudger, arm_id, config_sha256, yield, verdict.

## Files
`NUDGE-CYCLER.scene.md`, `nudge_cycler.py`, `nudge_cycler_workflow_gen.py`, `nudge-cycler.config.json`,
`nudge-cycler-3pass.config.json`, `nudge-cycler-3pass-rotated.js`, `workflow-template.js`, `README.md`.
