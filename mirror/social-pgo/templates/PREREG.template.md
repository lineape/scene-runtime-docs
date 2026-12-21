# SOCIAL-PGO PREREG TEMPLATE — `<GROUP>` (owner `<OWNER>`, `<UTC>`)

Copy this file to `PREREGISTRATION.md`, fill every `<...>`, freeze (sha256 it), then run one
primary experiment per week. Edit thresholds NEVER after the window opens; a change starts a new
pre-registration (vN).

## 1. Group and roles
- Nodes: `<lead>`, `<executor>`, `<verifier>`, `<comms>`, `<judge-optional>` (add/remove as needed).
- Single writer: `<agent>` owns all shared files; other roles read pointers only.
- Origin agents (`origin_agents`): `<lead>` prefixes.
- Draft owner (`draft_owner_agents`): `<comms>` prefixes.

## 2. Edge contracts
Fill `SOCIAL-PGO-RELATION-MAP.md`-style table: for every directed edge, state purpose, kinds,
byte cap (default 1200 B, max 1800 B), frequency target, and the value it is expected to produce.
Enable a deputy<->deputy crossover only after the lead<->deputy version of the same flow is
PROMOTEd.

## 3. Frozen dials and metrics
- Hard dials (must equal 0): `single_writer_violations`, `hard_gate_misses`.
- Work Index W (lower better): `0.30 * msgs_per_outcome/4 + 0.20 * kbytes_per_outcome/8 +
  0.15 * 2*idle_share + 0.20 * turns_per_outcome/8 + 0.15 * origin_share` (each term clipped 2.0).
- Value V (higher better): `0.35 * close_rate + 0.25 * value_per_outcome + 0.20 * stale_free +
  0.20 * escalation_precision`.
- Config JSON may change weights only in a NEW prereg, never mid-window.

## 4. Frozen verdict rule (v4 hardening)
PROMOTE iff primary-edge `W_treat <= 0.80 * W_base` and `V_treat >= V_base - 0.02`, >= 5 matched
outcome pairs with one-sided 95% CI lower for relative W saving >= 0.20, configured quality
floors pass (close_rate / stale_free / true_gate_recall), independent audit is valid, baseline
seal is valid, and hard dials == 0. Otherwise ITERATE when windows and CI pass but thresholds or
floors miss; fewer than 5 matched pairs or CI lower below threshold is INSUFFICIENT; any hard
dial breach, missing/invalid telemetry, audit failure or baseline-seal mismatch is REVERT_BLOCK.

- Baseline seal: `<baseline-seal.json sha256>` (baseline rows sha + W0/V0) taken before treatment.
- Audit: `<audit.json sha256>` built by tools/label_verifier.py from immutable artifacts;
  actor self-labels ignored. Unknown value => 0; unknown stale/violation => REVERT_BLOCK.
- Per-edge primary: `primary_edge` = `<from->to>`; pooled W/V is secondary evidence only.

## 5. Week plan (one primary experiment)
- Baseline window: `<start>..<end>` (>=5 outcomes per active edge)
- Treatment window: `<start>..<end>` (>=5 outcomes per active edge)
- Primary experiment: `<E1..E8 from templates/EXPERIMENTS-LIBRARY.md>`
- Single knob changed: `<describe the one change>`
- Rollback: restore prior role cards + routing; keep edge log; mark losing arm retired.

## 6. Optional judge advisory lane
- Role: advisory only; deterministic counts stay authoritative.
- Question banks: actionability triage, handoff clarity, draft grounding, escalation locality.
- Controls: anchors (known-good / known-bad), reverse-polarity twins, order swap every 4th hour.
- Caps: ONE effective weekly cap `judge.weekly_cap_usd = <USD <= 0.05>` in config + README; every
  experiment cap in `judge.experiment_caps_usd` fits inside it (E7 <= 0.003, panel <= 0.007);
  check `social_pgo.py --jev-check SPENT --planned-usd X --experiment NAME` before each paid
  question; STOP flag fails closed; shadow first 7 days; no severity or authority questions.

## 7. Risks and red controls
1. Goodhart on W -> paired V guard + hard dials.
2. Silent message drop -> close_rate + stale_free dials.
3. Threshold creep -> frozen sha in the prereg header; scorer prints verdict_reason.
4. Judge overreach -> anchors/twins/order swap + advisory only.
5. Content leak into logs -> metadata-only schema; logger rejects body/message/text/content keys.

## 8. Calendar and review
- Daily: edge logger appends; weekly: score + verdict; monthly: meta-PGO (retire experiments whose
  overhead exceeds savings; hoist stable decisions into deterministic code — pattern E8).
