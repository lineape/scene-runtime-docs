# Scene: nested-pgo-v1

Target: python/1 | Privacy: public | Budget: $0.01
Entry: preflight
Waiver: python3 | deterministic selection, prereg gate and aggregate digest only; an optional tiny typed-question judge lane is capped at $0.001 per cycle and 6 questions per hour, shadow-first with anchors; no paid calls by default; no external sends; Rung 3 paid PGO stays frozen.
Axioms: dot05_clean=true, max_convergence_rounds=2, unknown_fails_closed=true, budget_cap_usd=0.01, paid_rung_frozen=true, single_writer_zero=true, hard_gate_zero=true, max_cycles=3, work_budget_s=240, cap_rule=child_le_parent, dry_stop=true, min_pairs=5, alpha_small_n=0.10, digest_aggregate_only=true, config_hash_chain=true
Outputs: preflight_ok, preflight_gate_ok, select_ok, select_gate_ok, pick_ok, pick_gate_ok, source_ok, source_gate_ok, work_ok, work_gate_ok, verdict_ok, verdict_gate_ok, digest_ok, digest_gate_ok, out.result

Nested PGO scene: one loop at three scales. The cycler (L0) turns nudger sources into at most
one new actionable item per source, preregisters it when it is an experiment, does bounded work
under inherited caps and off-limits rules, and scores the verdict from the frozen prereg. The
system optimiser (L1) picks the lens and target from the bottleneck map with a deterministic
selector and a UCB1 lens bandit, then turns the cycler's results into the next brief. The fleet
layer (L2) embeds the same registry, metrics and aggregate-only digest into group configs,
hotline experiments, scenes and upstream peers. Nothing here skips a parent cap or freeze.

## Beat: preflight (deterministic)
Load the inherited config chain, the off-limits list, the metrics taxonomy, the registry and the
bottleneck map snapshot. Check that the STOP flag is absent and that the effective cap is the
minimum of level cap, parent cap and package cap. Emit preflight_ok.
- Run: python3 -O -c "print('preflight-ok')"
- Emits: preflight_ok
- MaxUsd: $0.00
- Next -> gate_preflight

## Gate: gate_preflight (deterministic, fail-closed)
Require a valid config hash chain, metrics taxonomy loaded, registry schema pgo-registry/1,
STOP absent, budget cap <= 0.01, and paid_rung_frozen=true. Red-control deny on unknown cap,
missing taxonomy, edited threshold, or freeze lifted; artifact preflight.json.
- Requires: preflight_ok
- Emits: preflight_gate_ok
- Check: preflight_ok
- Pass -> select_lens
- Fail -> blocked

## Beat: select_lens (deterministic)
L1 selection: score candidate targets from the bottleneck map and target list with impact x
tractability x freshness x cost/risk penalty, pick the lens with the deterministic UCB1 bandit
(seeded by UTC hour, cooldowns, anti-monoculture), and apply event overrides for anomalies or
budget overruns. Emit select_ok.
- Run: python3 -O -c "print('select-ok')"
- Emits: select_ok
- MaxUsd: $0.00
- Next -> gate_select

## Gate: gate_select (deterministic, fail-closed)
Require one lens and at most three targets, each with metric id from the taxonomy, direction,
and a freshness timestamp; require event overrides recorded when active. Red-control deny on
unknown metric, no lens, or unmeasured baseline marked as projected effect; artifact
select.json.
- Requires: select_ok
- Emits: select_gate_ok
- Check: select_ok
- Pass -> pick_nudger
- Fail -> blocked

## Beat: pick_nudger (deterministic)
L0 entry: iterate the nudger sources in config order, skip any source whose top item is already
in the off-limits or already-done list, and record duplicate hits. If every source is dry, set
dry_cycle_index and jump to digest. Emit pick_ok.
- Run: python3 -O -c "print('pick-ok')"
- Emits: pick_ok
- MaxUsd: $0.00
- Next -> gate_pick

## Gate: gate_pick (deterministic, fail-closed)
Require off-limits list loaded and append-only from parent, duplicate-hit accounting present,
and at most one candidate item per source. Red-control deny on missing off-limits, item outside
source, or item from an already-scored hypothesis hash; artifact pick.json.
- Requires: pick_ok
- Emits: pick_gate_ok
- Check: pick_ok
- Pass -> run_source
- Fail -> blocked

## Beat: run_source (deterministic)
Run the chosen nudger source read-only (self-poker, hourly-wayfinder, oracle-f5,
five-blockers, pipeline-beats, social-registry, science-queue or profiler-tldr) and capture its
top new actionable item with evidence pointer and wall time. Emit source_ok.
- Run: python3 -O -c "print('source-ok')"
- Emits: source_ok
- MaxUsd: $0.00
- Next -> gate_source

## Gate: gate_source (deterministic, fail-closed)
Require the source command completed with rc=0, output parsed, evidence pointer present and no
external send or mutation in the action. Red-control deny on rc!=0, missing evidence, or an
action that needs a Bus post, push, port or permission change; artifact source.json.
- Requires: source_ok
- Emits: source_gate_ok
- Check: source_ok
- Pass -> bounded_work
- Fail -> blocked

## Beat: bounded_work (deterministic)
For an experiment item, write a pgo-registry/1 row at level cycler with claim, arms, metric,
threshold, verdict rule, n, guards, cap and rollback before work; then do at most one bounded
piece of work (<= work_budget_s, inherited cap, $0 default, no live file mutation). Emit
work_ok.
- Run: python3 -O -c "print('work-ok')"
- Emits: work_ok
- MaxUsd: $0.01
- Next -> gate_work

## Gate: gate_work (deterministic, fail-closed)
Require registry row valid against the schema, metric id in taxonomy, cap <= parent cap,
rollback and guards non-empty, and spend within cap and ledgered if nonzero. Red-control deny on
missing prereg_sha, cap breach, or off-limits violation; artifact work.json.
- Requires: work_ok
- Emits: work_gate_ok
- Check: work_ok
- Pass -> score_verdict
- Fail -> blocked

## Beat: score_verdict (deterministic)
Score the current or previous item against its frozen prereg: paired n>=5, alpha 0.10 at small
n, hard dials equal zero, direction-aware metric, judge advisory only. Emit verdict_ok.
- Run: python3 -O -c "print('verdict-ok')"
- Emits: verdict_ok
- MaxUsd: $0.00
- Next -> gate_verdict

## Gate: gate_verdict (deterministic, fail-closed)
Require verdict derived from frozen thresholds only: PROMOTE, ITERATE, REVERT, REVERT_BLOCK or
INSUFFICIENT; require n and hard dials reported; deny post-hoc threshold edits or PROMOTE with
a hard dial breach; artifact verdict.json.
- Requires: verdict_ok
- Emits: verdict_gate_ok
- Check: verdict_ok
- Pass -> digest_up
- Fail -> blocked

## Beat: digest_up (deterministic)
Roll the registry rows into an aggregate-only pgo-digest/1 row (counts, sums, spend, primary
delta, guard state, per-level rows; scope hash only, no names or message content) and hand
constraints or next targets down through the config hash chain. Emit digest_ok.
- Run: python3 -O -c "print('digest-ok')"
- Emits: digest_ok
- MaxUsd: $0.00
- Next -> gate_digest

## Gate: gate_digest (deterministic, fail-closed)
Require digest schema pgo-digest/1, aggregate-only fields (no body, name or text keys), totals
equal the sum of level rows, and zero hard dials nonzero. Red-control deny on any name or body
key, mismatched totals or nonzero hard dial; artifact digest.json.
- Requires: digest_ok
- Emits: digest_gate_ok
- Check: digest_ok
- Pass -> done
- Fail -> blocked

## Handoff: done (done)
Nested PGO cycle complete: lens and target selected, nudger item sourced, bounded work plus
prereg registry row recorded, verdict scored, aggregate digest emitted for the next level. Main
context sees only the verdict pointer, primary delta and caveats; spend within the inherited
cap; off-limits intact.
- Requires: digest_gate_ok
- Emits: out.result

## Handoff: blocked (blocked)
Stop on any failed gate, STOP flag, cap or freeze breach, off-limits violation or threshold
edit: record the failing gate, reason and rollback (no live change, no registry mutation beyond
the blocked row); resume only after repair and prereg recheck.
- Requires: preflight_ok
- Emits: out.result
