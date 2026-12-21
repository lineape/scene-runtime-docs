# WORKED EXAMPLE — Downstairs 6-node group (public-safe summary)

This template is the generalized form of `t1c-deputy-social-pgo-v1`. That plan modeled a 6-node
graph: a lead agent, four specialist desks (write/executor, comms/drafting, verifier, tick
gatherer) and an optional soft-judge advisor.

## What the Downstairs plan measured
- 10 lead<->desk edges and 5 desk<->desk crossover edges, each with purpose, kinds, byte caps
  (1200 B draft/status/verdict/gather/request/result, 1800 B absolute) and expected value.
- Metadata-only edge rows: `ts, from, to, kind, bytes, outcome, window, turns, idle, latency_sec,
  pointer_only, expected_route, value, stale, violation, hard_gate_miss` (no message bodies).
- Loops L0–L5: row telemetry -> hourly social beats -> deterministic scorer -> optional soft-judge
  advisory (shadow first) -> weekly PGO (one primary arm) -> monthly meta-PGO that retires
  overhead-heavy lanes.
- Existing baseline hints in the plan: one desk (write/executor) carried 42 of 50 desk replies
  with a ~51 s median reply and >99% prompt-cache hit; three desks were >90% idle; one lane had
  zero output and was unreachable. Those numbers motivated the work-cut levers: batch asks into
  one envelope, comms owns drafts, round-robin/verify batching, delta-only gather, direct
  desk<->desk evidence hops, and hoisting repeated decisions into deterministic code.
- 7 prereg experiments (E1–E7) plus the generic E8 hoist pattern in this template; all $0 for
  instrumentation with an optional advisory judge ceiling under the shared paid cap.

## v4 hardening applied to the example
The Downstairs group's v4 adoption uses the same 6 nodes and edges plus: an independent audit file
for V/hard dials (hash-sealed), a sealed pre-change baseline (rows sha256 + W0), matched outcome
pairs per edge with a one-sided 95% lower CI gate (>= 0.20 relative W saving), per-edge primary
scoring (pooled W/V secondary), conjunctive quality floors (close_rate, stale_free,
true_gate_recall), and one weekly Jev cap ($0.05) with experiment caps E7 $0.003 / panel $0.007.

## How to reuse the example
1. Replace the role names with your group's roles in `group.config.json`.
2. Keep caps and weights unless your group has a measured reason to change; if changed, do it
   before freezing the prereg and state why.
3. Pick the highest-priority edge via `LENSES.md`; run one pattern from
   `templates/EXPERIMENTS-LIBRARY.md` for a week; score; rotate lens.

## What NOT to copy blindly
- The Downstairs baseline numbers are illustrative, not targets; compute your own baseline first.
- Direct desk<->desk hops are only enabled after the corresponding lead<->desk flow was PROMOTEd.
- The judge advisor never decides anything; deterministic counters and hard dials stay authoritative.
