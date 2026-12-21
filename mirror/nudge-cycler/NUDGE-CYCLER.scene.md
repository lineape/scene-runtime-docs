# Scene: nudge-cycler-v1

Target: python/1 | Privacy: public | Budget: $0.01
Entry: cycle_start
Waiver: python3 | deterministic pure-stdlib Nudge Cycler: cycles through the declared nudger sources one at a time with the off-limits list propagated, does bounded work per new item inside the nudge-cycle work dir, emits a per-action PGO prereg before any experiment work, records one receipt row per nudger, stops when a full cycle yields no new actions, then runs a weekly meta-PGO over cycler config arms; no external sends, no pushes, no live file or symlink mutations, paid calls $0 by default and optional tiny Jev only inside the $0.01 cap with ledger rows.
Axioms: dot05_clean=true, max_convergence_rounds=3, unknown_fails_closed=true, off_limits_propagated=true, dry_stop_zero=true, bounded_work_sec=240, per_action_prereg=true, meta_pgo_weekly=true, no_external_push=true, paid_default_zero=true
Outputs: start_ok, start_gate_ok, nudger_ok, nudger_gate_ok, prereg_ok, prereg_gate_ok, work_ok, work_gate_ok, receipt_ok, receipt_gate_ok, next_ok, meta_ok, meta_gate_ok, out.result

The Nudge Cycler turns nudger-cycling into one reusable loop: take the ordered nudger list from
nudge-cycler.config.json (each nudger has key, title, probe, tier and notes), pass every nudger
the same off-limits list and already-done list, ask it for the single highest-leverage NEW
action not covered by off-limits or already done, and let it do a bounded piece of work (default
240 s, writes only under provider-work/t1c-forks/nudge-cycle/<cycle>-<nudger>). Each nudger emits
one receipt row carrying cycle, nudger, arm_id, config_sha256, new_actions, executed, verified,
executed_verified_pct, offlimits_hits, duplicate_offlimits_hit_rate, wall_ms, prereg_emitted,
prereg_sha256 and verdict. After the last nudger in a cycle the cycler checks the dry-stop rule
(new actions in a full cycle <= dry_stop.new_actions_per_full_cycle, default 0, for
dry_stop.consecutive_dry_cycles consecutive cycles); a dry full cycle stops the loop. A cycle cap
(max_cycles, default 3) and a STOP flag also stop it fail-closed. PGO is built in at two levels:
per-action, any new action that is an experiment must carry a pgo_playbook-compatible prereg
(schema t1c-pgo-preregistration/1 with claim, arms including a control, primary metric,
thresholds, verdict rules, budget cap and frozen holdout/referee) BEFORE work starts; and
cycler-level weekly meta-PGO, where the cycler config itself is the arm under test (nudger set
and order, bounded_work_sec, off-limits propagation, dry-stop threshold) with metrics
new_actions_per_cycle, executed_verified_pct, duplicate_offlimits_hit_rate, wall_per_cycle_ms and
dry_cycle_index, compared across arms (for example default order vs yield-first order) by paired
sign test or pgo_playbook score; zero-yield nudgers are dropped after the configured number of
cycles and productive nudgers are promoted to the front. Deterministic fields stay authoritative;
no judge changes a count.

## Beat: cycle_start (deterministic)
Load nudge-cycler.config.json and validate it with nudge_cycler.py validate-config: schema
nudge-cycler-config/1, unique nudger keys, order is a permutation of the nudger keys, non-empty
off-limits list, dry-stop thresholds, bounded_work_sec <= 600, max_cycles <= 10, PGO flags
(per_action_prereg true, prereg_schema t1c-pgo-preregistration/1), meta-PGO arms whose orders are
each a permutation of the nudger keys, and arm_id present in meta arms. Compute config_sha256
over the canonical JSON and load or initialize state (arm_id, config_sha256, cycle, nudger_index,
dry_cycles, dry_cycle_index, cycles[]). Refuse if the config hash changed since start. Emit
start_ok.
- Run: python3 -B -O -W error nudge_cycler.py validate-config --config nudge-cycler.config.json
- Emits: start_ok
- MaxUsd: $0.00
- Next -> gate_start

## Gate: gate_start (deterministic, fail-closed)
Require config validation PASS, state schema nudge-cycler-state/1 with matching config_sha256
and arm_id, STOP flag absent, off-limits list non-empty and already_done readable, and
per-action prereg enabled. Red-control deny on invalid config, changed config hash, missing
off-limits list, STOP present, or paid budget requested without a prereg; artifact
nudge-cycle/start.json.
- Requires: start_ok
- Emits: start_gate_ok
- Check: start_ok
- Pass -> run_nudger
- Fail -> blocked

## Beat: run_nudger (deterministic)
Read the next nudger from the ordered list via nudge_cycler.py next-step, which returns cycle,
nudger, probe, tier, arm_id, config_sha256, bounded_work_sec, the full off-limits list and the
already_done list. Run the probe read-only (never post, push, mutate live files or spend).
Produce at most one highest-leverage NEW actionable item not covered by off-limits or already
done; concrete evidence only (paths, shas, measured numbers). Emit nudger_ok and the proposed
action list (possibly empty).
- Run: python3 -B -O -W error nudge_cycler.py next-step --config nudge-cycler.config.json --state nudge-cycle/state.json
- Emits: nudger_ok
- MaxUsd: $0.00
- Next -> gate_nudger

## Gate: gate_nudger (deterministic, fail-closed)
Require the nudger ran with its receipt of probe evidence, its output is DOT-05 clean (no
private paths, secrets, emails, raw transcripts), the off-limits list was respected (no
forbidden action, no duplicate of already-done work), and any item proposed is concrete and
bounded. Red-control deny when a forbidden action appears, when output is DOT-05 dirty, or when
the same item is already on the tried list; artifact nudge-cycle/<cycle>-<nudger>.md.
- Requires: nudger_ok
- Emits: nudger_gate_ok
- Check: nudger_ok
- Pass -> pgo_prereg
- Fail -> blocked

## Beat: pgo_prereg (deterministic)
Per-action PGO hook: for each new action, classify experiment vs non-experiment. If it is an
experiment (any A/B comparison, threshold change, policy or dial change whose claim depends on
measured outcomes), emit a pgo_playbook-compatible preregistration BEFORE any work via
nudge_cycler.py prereg: schema t1c-pgo-preregistration/1, id slug, claim, hypothesis, owner,
preregistered_utc, claim_type, arms (baseline A, treatment B, control C), primary metric with
direction/min_delta, guard metrics, frozen holdout item hashes, frozen referee, budget cap,
verdict rules and caveats. Record its canonical sha256 for the receipt (prereg_emitted=1). If
the action is not an experiment (read-only info gathering, draft, verification), record
prereg_emitted=0 with an explicit not-experiment marker. Emit prereg_ok.
- Run: python3 -B -O -W error nudge_cycler.py prereg --action "<new action>" --slug pgo-<slug> --out nudge-cycle/prereg-<slug>.json
- Emits: prereg_ok
- MaxUsd: $0.01
- Next -> gate_prereg

## Gate: gate_prereg (deterministic, fail-closed)
Require a valid prereg when the action is an experiment: required keys present, schema
t1c-pgo-preregistration/1, at least baseline plus treatment plus control arms, frozen primary
metric and thresholds, explicit verdict rules, budget cap finite and within the $0.01 cap (Rung
3 paid PGO frozen), holdout and referee filled before any call, prereg sha256 recorded. Require
an explicit not-experiment marker when no prereg was emitted. Red-control deny on missing
prereg for an experiment, threshold edits after any call, missing control arm, cap above the
allowance, or a prereg whose id/sha mismatches the receipt; artifact nudge-cycle/prereg.json.
- Requires: prereg_ok
- Emits: prereg_gate_ok
- Check: prereg_ok
- Pass -> bounded_work
- Fail -> blocked

## Beat: bounded_work (deterministic)
Do the bounded piece of work for the new item inside bounded_work_sec (default 240 s): a draft
patch, verification, measurement, analysis or proposal written only under
provider-work/t1c-forks/nudge-cycle/<cycle>-<nudger>.md or nudge-cycle/<slug>/, with evidence
shas and exact numbers. No live file, symlink, staged sealed pack, hourly report or Bus state is
mutated, and no calls run outside the prereg's budget cap. Emit work_ok with executed and
verified counts (verified means independently checked evidence, not just written).
- Run: python3 -B -O -W error nudge_cycler.py next-step --config nudge-cycler.config.json --state nudge-cycle/state.json
- Emits: work_ok
- MaxUsd: $0.00
- Next -> gate_work

## Gate: gate_work (deterministic, fail-closed)
Require every written artifact sits under the nudge-cycle work dir, is DOT-05 clean, stays
inside the bounded work budget and does not touch off-limits paths (live bin symlinks, staged
sealed packs, hourly-reports outside the work dir, repos, settings). Require verified <=
executed <= new_actions and wall_ms within the bound. Red-control deny on any out-of-scope
write, budget overrun or off-limits action; artifact nudge-cycle/work.check.json.
- Requires: work_ok
- Emits: work_gate_ok
- Check: work_ok
- Pass -> record_receipt
- Fail -> blocked

## Beat: record_receipt (deterministic)
Append one receipt row through nudge_cycler.py record with: cycle, nudger, arm_id,
config_sha256, new_actions (yield), executed, verified, executed_verified_pct,
offlimits_hits, duplicate_offlimits_hit_rate, wall_ms, prereg_emitted, prereg_sha256, verdict,
notes and recorded_utc. The row is appended to nudge-cycle/cycle-receipts.jsonl and the state
counters are updated atomically. Verdict is one of EXECUTED_VERIFIED, EXECUTED_UNVERIFIED,
PROPOSED_ONLY or ZERO_YIELD (or an explicit prereg verdict). Emit receipt_ok.
- Run: python3 -B -O -W error nudge_cycler.py record --config nudge-cycler.config.json --state nudge-cycle/state.json --nudger <key> --new-actions <n> --executed <n> --verified <n> --offlimits-hits <n> --wall-ms <n>
- Emits: receipt_ok
- MaxUsd: $0.00
- Next -> gate_receipt

## Gate: gate_receipt (deterministic, fail-closed)
Require the receipt row has every field with finite non-negative numbers, nudger equals the
current ordered nudger, executed <= new_actions, verified <= executed, prereg_emitted=1 implies
a 64-hex prereg_sha256, and the receipt is appended exactly once. Red-control deny on
out-of-order nudger, negative or non-finite fields, verified > executed, missing prereg sha for
an experiment, or duplicate row; artifact nudge-cycle/receipts.check.json.
- Requires: receipt_ok
- Emits: receipt_gate_ok
- Check: receipt_ok
- Pass -> next_selector
- Fail -> blocked

## Beat: next_selector (deterministic)
Decide the next transition from state after the receipt: if more nudgers remain in the current
cycle route Edge more to run_nudger; if the cycle is complete and its total new_actions <=
dry_stop.new_actions_per_full_cycle route Edge dry to dry_stop; if the cycle is complete with new
actions and cycle < max_cycles route Edge another_cycle to cycle_start; else route Edge
max_cycles to max_cycles_record. Emit next_ok with cycle, nudger_index, cycle new_actions,
dry_cycles and next target.
- Run: python3 -B -O -W error nudge_cycler.py next-step --config nudge-cycler.config.json --state nudge-cycle/state.json
- Emits: next_ok
- MaxUsd: $0.00
- Edge more -> run_nudger
- Edge dry -> dry_stop
- Edge another_cycle -> cycle_start
- Edge max_cycles -> max_cycles_record

## Beat: dry_stop (deterministic)
Record the dry-stop: a full cycle produced new_actions <= dry_stop.new_actions_per_full_cycle
for the configured consecutive cycles, so dry_cycle_index is this cycle and the loop stops
cleanly without an error. Write the dry-stop marker into the cycle state. Next ->
meta_pgo.
- Run: python3 -O -c "print('dry-stop')"
- Emits: receipt_ok
- MaxUsd: $0.00
- Next -> meta_pgo

## Beat: max_cycles_record (deterministic)
Record the max-cycles stop: max_cycles consecutive cycles ran without a dry cycle, so the cycler
stops and hands off to meta-PGO. Write the max-cycles marker into the cycle state. Next ->
meta_pgo.
- Run: python3 -O -c "print('max-cycles-stop')"
- Emits: receipt_ok
- MaxUsd: $0.00
- Next -> meta_pgo

## Beat: meta_pgo (deterministic)
Cycler-level weekly meta-PGO: treat the cycler config itself as the arm under test (nudger set
and order, bounded_work_sec, off-limits propagation, dry-stop threshold). Run nudge_cycler.py
meta-pgo over cycle-receipts.jsonl from at least two config arms (for example arm-order-default
vs arm-order-yield-first, each >= min_cycles_per_arm cycles) and compute
new_actions_per_cycle, executed_verified_pct, duplicate_offlimits_hit_rate, wall_per_cycle_ms
and dry_cycle_index per arm plus per-nudger yields. Compare arms with the paired deterministic
sign test (or pgo_playbook score) and its verdict: PROMOTE_<arm>, ITERATE or INSUFFICIENT.
Recommend zero-yield nudgers (new_actions 0 over >= drop_zero_yield_after_cycles cycles) for
dropping and the top promote_top_n nudgers for promotion to the front of the order. Emit
meta_ok.
- Run: python3 -B -O -W error nudge_cycler.py meta-pgo --arm arm-order-default=nudge-cycle/receipts-default.jsonl --arm arm-order-yield-first=nudge-cycle/receipts-yield.jsonl --out nudge-cycle/meta-pgo.json
- Emits: meta_ok
- MaxUsd: $0.00
- Next -> gate_meta

## Gate: gate_meta (deterministic, fail-closed)
Require the meta-PGO ran on frozen preregistered arms with at least min_cycles_per_arm paired
cycles, every metric finite, verdict derived from the deterministic sign test or pgo_playbook
score only, no post-hoc metric or threshold edits, and recommendations limited to dropping
zero-yield nudgers and promoting productive ones without touching off-limits items. Red-control
deny on fewer cycles than the minimum, missing arm, changed weights or thresholds, or a judge
sourced verdict; artifact nudge-cycle/meta-pgo.json.
- Requires: meta_ok
- Emits: meta_gate_ok
- Check: meta_ok
- Pass -> summarize
- Fail -> blocked

## Beat: summarize (deterministic)
Write nudge-cycle/CYCLE-SUMMARY.md: table (cycle, nudger, did_work, new_actions, executed,
verified, offlimits_hits, wall_ms, verdict, report sha), all new actionable items produced,
what was executed and verified vs proposed, the dry-cycle index or max-cycles stop, per-nudger
yield, and meta-PGO verdict with drop/promote recommendations. Main session receives only the
summary pointer and the one recommended next action.
- Run: python3 -O -c "print('summary-ok')"
- Emits: meta_gate_ok
- MaxUsd: $0.00
- Next -> done

## Handoff: done (done)
Nudger cycle complete and summarized: ordered nudger list cycled with off-limits propagated and
bounded work done; per-action PGO preregs emitted for every experiment before work; receipts
recorded per nudger with cycle, arm/config hash, yield and verdict; dry-stop or max-cycles reached
and honored; weekly meta-PGO verdict and drop/promote recommendations recorded. Spend at $0
unless a prereg allowed a tiny Jev call inside the $0.01 cap with ledger rows.
- Requires: meta_gate_ok
- Emits: out.result

## Handoff: blocked (blocked)
Fail-closed stop on any failed gate, STOP flag, invalid config or changed config hash, off-limits
violation, missing prereg for an experiment, DOT-05 hit, out-of-order or malformed receipt, or
meta-PGO misuse: record the failing gate, reason and rollback (no live state changed); resume
only after repair and a fresh prereg/config-hash check.
- Requires: start_ok
- Emits: out.result
