# t1c-nudge-cycler-v2-v2 — Nudge Cycler (scene + CLI + 3-pass rotated dynamic workflow)

Turns nudger-cycling into one named Scene plus a reusable workflow template and deterministic
CLI: take an ordered list of nudger sources (self-poker, hourly wayfinder, Oracle self-F5,
five-blockers, pipeline beats, social/registry, science queue, profiler tl;dr), pass every
nudger the same off-limits and already-done lists, do a bounded piece of work per new item,
emit a PGO prereg before any experiment work, record one receipt row per nudger, stop when a
full cycle yields no new actions, then run a weekly meta-PGO over cycler config arms.

## Files

| File | Role |
|---|---|
| `NUDGE-CYCLER.scene.md` | Named Scene `nudge-cycler-v1`: stateDiagram rooms, gates, dry-stop loop, PGO rooms; `scene_mark check` ok, lint 0 errors 0 warnings |
| `nudge_cycler.py` | Pure-stdlib deterministic CLI: config validation, plan, cycle state machine (`start`/`next-step`/`record`), `prereg` emission, `meta-pgo`, `--self-test` |
| `nudge-cycler.config.json` | Default config: 8 nudgers, 2 meta-PGO arms (`arm-order-default`, `arm-order-yield-first`), off-limits list, already-done list, dry-stop, bounded work, PGO flags |
| `workflow-template.js` | Reusable Workflow script: Prepare → Cycle (ordered nudgers × cycles, off-limits/tried propagation, per-action prereg hook, receipt rows) → Synthesis + Meta-PGO, dry-stop break |
| `VERIFY-REQUEST.json` | Seal claims (self-test counts, scene verdict, files) |

## Scene rooms (`NUDGE-CYCLER.scene.md`)

`cycle_start → gate_start → run_nudger → gate_nudger → pgo_prereg → gate_prereg → bounded_work →
gate_work → record_receipt → gate_receipt → next_selector`. From `next_selector` four labeled
edges route the loop: `more → run_nudger` (same cycle, next nudger), `another_cycle →
cycle_start` (cycle complete with new actions and cycle < `max_cycles`), `dry → dry_stop`
(full cycle new_actions <= `dry_stop.new_actions_per_full_cycle`), `max_cycles →
max_cycles_record`. Both stop rooms lead to `meta_pgo → gate_meta → summarize → done`; any
failed gate goes to `blocked`. Every gate is fail-closed and lists its red controls.

## CLI (`nudge_cycler.py`)

```
validate-config --config CFG [--json output includes config_sha256]
plan            --config CFG
start           --config CFG --state STATE.json [--force]
next-step       --config CFG --state STATE.json
record          --config CFG --state STATE.json --nudger KEY --new-actions N --executed N \
                --verified N --offlimits-hits N --wall-ms N \
                [--prereg-emitted 0|1] [--prereg-sha256 HEX64] [--verdict TEXT] [--notes TEXT]
prereg          --action TEXT --slug SLUG --out FILE [--owner t1c] [--cap-usd 0.01] \
                [--primary-metric compat_score] [--direction higher|lower] [--min-delta 0.05] \
                [--min-n 5] [--referee-sha HEX64] [--force]
meta-pgo        --arm LABEL=RECEIPTS.jsonl --arm LABEL2=RECEIPTS2.jsonl [--min-cycles 5] \
                [--drop-after-cycles 3] [--promote-top-n 2] [--alpha 0.10] [--out FILE]
--self-test
```

Wire it as `bin/nudge_cycler.py` (symlink to this pack) so workflow/agent commands can call
`<home>/provider-work/bin/nudge_cycler.py`. Exit codes: 0 ok, 2 argparse/validation, 3 cyclic
error (`{"ok": false, "error": ...}` fail-closed).

State machine: `start` writes `state.json` (arm_id, config_sha256, cycle, nudger_index, status,
dry_cycles, dry_cycle_index, cycles[]); `next-step` returns the next nudger with `off_limits`,
`already_done`, `bounded_work_sec`, `prereg_required_if_experiment`, `config_sha256` (or
`action: stopped`); `record` validates the row (nudger must equal current ordered nudger,
`executed <= new_actions`, `verified <= executed`, finite non-negative numbers, prereg sha
required when `prereg_emitted=1`), appends to `cycle-receipts.jsonl`, and advances state. When a
cycle completes: dry cycle increments `dry_cycles` (reset on a cycle with new actions); status
becomes `dry_stop` at `consecutive_dry_cycles` or `max_cycles_stop` at `max_cycles`.

## Config (`nudge-cycler.config.json`)

Schema `nudge-cycler-config/1`: `arm_id`, `bounded_work_sec` (1..600, default 240), `max_cycles`
(1..10, default 3), `dry_stop {new_actions_per_full_cycle, consecutive_dry_cycles}`,
`off_limits[]`, `already_done[]`, `nudgers[] {key,title,probe,tier,notes}`, `order[]` (a
permutation of nudger keys), `pgo {per_action_prereg: true, prereg_schema:
t1c-pgo-preregistration/1, meta_pgo {...}}`. Validation rejects bad schema, duplicate/missing
nudger keys, order mismatch, empty off-limits, out-of-range budgets, per-action prereg disabled,
meta arms whose orders are not permutations, or an `arm_id` not among meta arms. The config's
canonical JSON sha256 is pinned into state at `start`; a changed config hash fails closed.

Default 8 nudgers: `self-poker`, `hourly-wayfinder`, `oracle-f5`, `five-blockers`,
`pipeline-beats`, `social-registry`, `science-queue`, `profiler-tldr`. Each has a read-only
probe; paid spend stays $0 unless a lane/prereg explicitly allows a tiny Jev call (<= $0.001,
ledgered). Rung 3 paid PGO stays frozen.

## PGO layer

1. **Per-action prereg (before work).** Any new action that is an experiment must first emit a
   `pgo_playbook`-compatible prereg via `nudge_cycler.py prereg`: schema
   `t1c-pgo-preregistration/1`, slug id, title, claim, hypothesis, owner, preregistered_utc,
   claim_type, arms (baseline A, treatment B, control C), treatment/control arm ids,
   primary_metric + metrics (direction, min_delta), guard_metrics, frozen holdout item hashes
   and exclusion ledger, frozen referee, budget (cap_usd default 0.01, max_call_usd,
   time_limit_minutes, ledger mode strict), verdict_rules (iterate_tolerance, min_n),
   statistics (test/alpha/mde/correction) and caveats. Non-experiment items record
   `prereg_emitted=0` with an explicit not-experiment note. `gate_prereg` denies work when an
   experiment lacks a valid prereg, when thresholds are edited after any call, when the control
   arm is missing, or when the cap exceeds the allowance.
2. **Cycler-level weekly meta-PGO.** The cycler config is itself the arm under test. `meta-pgo`
   compares at least two config arms (default `arm-order-default` vs `arm-order-yield-first`;
   arms vary nudger set/order, bounded_work_sec, off-limits propagation, dry-stop threshold) over
   `cycle-receipts.jsonl` and computes per arm: `new_actions_per_cycle`,
   `executed_verified_pct`, `duplicate_offlimits_hit_rate`, `wall_per_cycle_ms`,
   `dry_cycle_index`, per-nudger yields. Verdict is `PROMOTE_<arm>` only when paired cycles >=
   `min_cycles_per_arm` and the paired two-sided sign test p <= alpha with a positive mean
   difference; a tie or non-significant difference is `ITERATE`; too few paired cycles is
   `INSUFFICIENT`. Recommendations drop zero-yield nudgers (`new_actions == 0` over >=
   `drop_zero_yield_after_cycles` cycles) and promote the top `promote_top_n` nudgers. Deterministic
   fields stay authoritative; no model judge changes a count.
3. **Receipts.** Every row in `cycle-receipts.jsonl` carries `schema`, `cycle`, `nudger`,
   `arm_id`, `config_sha256`, `new_actions` (yield), `executed`, `verified`,
   `executed_verified_pct`, `offlimits_hits`, `duplicate_offlimits_hit_rate`, `wall_ms`,
   `prereg_emitted`, `prereg_sha256`, `verdict`, `notes`, `recorded_utc`.

## Workflow template (`workflow-template.js`)

Pass the file as a scriptPath to the Workflow tool or copy it into a run. Phases: `Prepare`
(validate config + read arm_id/config_sha256/order) → `Cycle` (for cycle = 1..max_cycles, for
each nudger in order: one agent gets CONFIG probe + off-limits list + already-done list + tried
items; per-action prereg hook; returns one receipt row; loop breaks on a dry full cycle) →
`MetaPGO` (write receipts JSONL, run `nudge_cycler.py meta-pgo`, write CYCLE-SUMMARY.md). Edit
`CONFIG_PATH`, `REPO_ROOT`, `WORKDIR_HINT` placeholders for another host. Per-nudger prompts are
built from one byte-stable COMMON prefix for cache-friendliness.

## Verification / selftest evidence

- `python3 -B -O -W error nudge_cycler.py --self-test` → **44/44 PASS** (config validation,
  bad-config red controls, start/next-step/record state machine, off-limits propagation,
  out-of-order/negative/executed>new/verified>executed rejections, prereg sha requirement, cycle
  advance, max-cycles stop, dry-stop on first dry cycle, prereg validity/overwrite/slug refusal,
  meta-PGO promote/tie/insufficient/zero-yield/sign-test math/CLI/arm mismatch, bad receipt line
  rejection, canonical sha stability).
- `scene_mark.py check NUDGE-CYCLER.scene.md` → `ok: true`, 0 errors, 0 warnings, DOT-05 clean;
  `scene_mark.py lint` → 0 diagnostics.
- `nudge_cycler.py validate-config --config nudge-cycler.config.json` → ok true, 8 nudgers,
  config_sha256 `05670c99c95f…`.
- Emitted prereg passes `pgo_playbook.py check --prereg` for all intrinsic fields (only external
  holdout-history/ledger context reported out of pack).

## Guardrails

No Bus posts, no external sends, no git pushes/commits, no permission changes, no ports, no live
file/symlink/staged-pack mutation, no shell rm globs, DOT-05=0 on all outputs, no secret/key
reads or echoes, Rung 3 paid PGO frozen, paid $0 default, local model c<=1 with timeouts,
bounded work capped by `bounded_work_sec`.


## v2 addendum - reusable 3-pass rotated dynamic workflow (config -> workflow JS generator)

New in `t1c-nudge-cycler-v2` (v1 files kept byte-identical; v1 pack untouched):

- `nudge_cycler_workflow_gen.py` - pure-stdlib generator: reads a `nudge-cycler-config/1` config
  and emits a self-contained dynamic Workflow JS script. CLI: `gen --config FILE [--out FILE]`,
  `--self-test` (40/40). Validates nudgers/order/passes/rotation/offsets/bounded budget and
  fails closed with stable error codes (CONFIG_NO_NUDGERS, CONFIG_ORDER_MISMATCH,
  CONFIG_BAD_PASSES, CONFIG_BAD_STRATEGY, CONFIG_PASS_ORDERS_LEN, CONFIG_BAD_BOUNDED,
  CONFIG_BAD_NAME, CONFIG_DUP_KEY).
- Rotation strategies: `reverse_rotate` (default; pass 1 natural, pass 2 reversed, pass 3
  rotated by `offset`, then alternate), `rotate` (pass p rotated by (p-1)*offset),
  `reverse_alternate` (odd natural / even reversed), or explicit `pass_orders`.
- `nudge-cycler-3pass.config.json` - 3 passes, 8 nudgers, `rotation: {strategy:
  reverse_rotate, offset: 3}`, `stop_on_dry_pass: true`, `report_dir: t1c-forks/nudge-cycler-3pass`,
  refreshed `already_done` list, `bounded_work_sec: 240`.
- `nudge-cycler-3pass-rotated.js` - generated named workflow (`nudge-cycler-3pass-rotated`):
  Passes loop over `PASS_ORDERS` (natural -> reversed -> offset-3), per-nudger `agent()` call
  with stable COMMON prefix, off-limits/already-done/tried propagation (tried items appended
  from every pass), per-action report path `p<pass>-<slug>.md`, dry-stop when a full pass
  yields 0 new actions, then a Synthesis pass writing `3PASS-SUMMARY.md`; returns orders,
  results, config sha256. Copy saved for the session at
  `<work-root>/.claude/workflows/nudge-cycler-3pass-rotated.js` (same bytes).
- Regenerate: `python3 -B -O -W error nudge_cycler_workflow_gen.py gen --config
  nudge-cycler-3pass.config.json --out nudge-cycler-3pass-rotated.js`
- Generator selftest: 40/40 (determinism, rotation math, explicit pass orders, escaping,
  structural JS checks, balanced delimiters, dry-stop toggle, negative config controls).

Caveats: the generated JS is a workflow template, not a runtime; `agent()`/`schema`/`phase()`
are the Workflow tool primitives. Per-pass dry-stop ends the loop after the first dry pass
(pass 3 may therefore be skipped if pass 2 is dry). No live run by this pack (the parent ran an
equivalent inline workflow separately).
