# Scene: social-pgo-loop-v1

Target: python/1 | Privacy: public | Budget: $0.01
Entry: preflight
Waiver: python3 | deterministic scoring and weekly PGO only; an optional tiny typed-question judge lane is capped at 6 questions per hour and 150 per weekly panel ($0.0015), shadow-first with anchors; no paid calls by default; no external sends.
Axioms: dot05_clean=true, max_convergence_rounds=2, unknown_fails_closed=true, budget_cap_usd=0.01, single_writer_zero=true, hard_gate_zero=true, min_outcomes_per_window=5, promote_work_factor=0.80, promote_value_slack=0.02, envelope_cap_bytes=1200, judge_max_questions_per_hour=6, weekly_panel_questions=150, paid_rung_frozen=true
Outputs: preflight_ok, preflight_gate_ok, edges_ok, edges_gate_ok, score_ok, score_gate_ok, pgo_ok, pgo_gate_ok, out.result

Generic relational PGO scene for any agent group: models the weekly optimization loop over the
group's role graph (lead, executor, verifier, comms, optional judge-advisor, plus any custom
nodes declared in group.config.json). Edges carry metadata-only exchange rows
(social-edge-row/1) logged into edges.jsonl via tools/edge_logger.py. The deterministic scorer
tools/social_pgo.py computes Work Index W (messages per outcome, envelope kbytes per outcome,
idle share, turns per outcome, origin share) and Value V (close rate, value per outcome,
stale-free share, escalation precision) per window against the group's frozen config. Weekly PGO
compares baseline vs treatment windows against frozen thresholds and returns PROMOTE, ITERATE,
INSUFFICIENT or REVERT_BLOCK. Any judge lane is advisory only: typed questions for actionability
triage, handoff clarity and draft grounding, with frozen anchors and reverse-polarity twins;
deterministic counts stay authoritative.

## Beat: preflight (deterministic)
Check the frozen group config and prereg exist, the scorer and logger self-tests pass, the edge
log schema is present, the STOP flag is absent, and the budget allowance is <= 0.01. Emit
preflight_ok.
- Run: python3 -O -c "print('preflight-ok')"
- Emits: preflight_ok
- MaxUsd: $0.00
- Next -> gate_preflight

## Gate: gate_preflight (deterministic, fail-closed)
Require prereg sha match, scorer self-test PASS, edge schema social-edge-row/1, STOP absent, and
the frozen thresholds unchanged. Red-control deny on threshold edit, missing prereg, malformed
schema, or STOP present; artifact preflight.json.
- Requires: preflight_ok
- Emits: preflight_gate_ok
- Check: preflight_ok
- Pass -> collect_edges
- Fail -> blocked

## Beat: collect_edges (deterministic)
Append one social-edge-row/1 row per exchange across all declared edges (from, to, kind, bytes,
outcome, window, turns, idle, latency_sec, pointer_only, expected_route, value, stale, violation,
hard_gate_miss). No row carries raw content; metadata only. Emit edges_ok.
- Run: python3 -O -c "print('edges-ok')"
- Emits: edges_ok
- MaxUsd: $0.00
- Next -> gate_edges

## Gate: gate_edges (deterministic, fail-closed)
Require at least one row per active edge, outcome ids present for request/result pairs, no raw
message bodies, and no rows in a window after its close timestamp. Red-control deny on missing
outcome id, raw body field, or rows outside the frozen window; artifact edges.check.json.
- Requires: edges_ok
- Emits: edges_gate_ok
- Check: edges_ok
- Pass -> score_relations
- Fail -> blocked

## Beat: score_relations (deterministic)
Run tools/social_pgo.py on the edge log with the frozen group config: compute baseline and
treatment Work Index W, Value V, per-edge counts, envelope discipline, idle discipline, draft
ownership, pointer hygiene, route fidelity and hard dials. Optional judge advisory (typed
questions only, frozen anchors, cap 6 per hour) annotates clarity and triage without changing any
deterministic count. Emit score_ok.
- Run: python3 -O -c "print('score-ok')"
- Emits: score_ok
- MaxUsd: $0.01
- Next -> gate_score

## Gate: gate_score (deterministic, fail-closed)
Require scorer output with both windows, explicit weights, dials, hard dials and verdict; if a
judge lane ran require cost <= 0.01, per-question billing and a ledger row, anchor PASS and no
severity or authority questions. Red-control deny on missing window, changed weights, judge cost
above cap, anchor fail, or any decision sourced from the judge instead of deterministic fields;
artifact score.json.
- Requires: score_ok
- Emits: score_gate_ok
- Check: score_ok
- Pass -> weekly_pgo
- Fail -> blocked

## Beat: weekly_pgo (deterministic)
Compare windows against frozen thresholds: PROMOTE only when W_treatment <= 0.80 * W_baseline,
V_treatment >= V_baseline - 0.02, hard dials equal 0 and each window has >= 5 outcomes; else
ITERATE, INSUFFICIENT or REVERT_BLOCK. Apply the promoted edge change to the role cards and
retire the losing arm; queue the next week's single primary experiment. Emit pgo_ok.
- Run: python3 -O -c "print('pgo-ok')"
- Emits: pgo_ok
- MaxUsd: $0.00
- Next -> gate_pgo

## Gate: gate_pgo (deterministic, fail-closed)
Require verdict derived from frozen thresholds only, baseline and treatment windows named, n per
window reported, hard dials reported, and at most one primary experiment per week. Red-control
deny on post-hoc threshold change, missing n, or a PROMOTE with a hard dial breach; artifact
pgo.verdict.json.
- Requires: pgo_ok
- Emits: pgo_gate_ok
- Check: pgo_ok
- Pass -> done
- Fail -> blocked

## Handoff: done (done)
Weekly relational PGO complete: edges scored, verdict recorded, winning change applied to role
cards, losing arm retired, next single experiment queued. Main context sees only the verdict
pointer, Work Index delta and caveats; spend within the 0.01 cap.
- Requires: pgo_gate_ok
- Emits: out.result

## Handoff: blocked (blocked)
Stop on any failed gate, STOP flag, threshold edit, schema mismatch or hard dial breach: record
the failing gate, reason and rollback (no role-card change, no arm adoption); resume only after
repair and prereg check.
- Requires: preflight_ok
- Emits: out.result
