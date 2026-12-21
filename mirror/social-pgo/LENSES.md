# LENSES — how to see which relationship to PGO next, and how to keep changing the lens

A group's social graph can be optimised through different lenses. Each lens answers one
question, maps to observable `social-edge-row/1` fields, and suggests one family of experiments.
Rotate lenses so no single metric becomes the target.

## Lens catalog

| Lens | Question it asks | Fields / dials it reads | Typical experiment |
|---|---|---|---|
| L1 Traffic / cost | Where does message count and bytes go? | msgs_per_outcome, kbytes_per_outcome, by_edge | E2 digest cap, E3 batch verify |
| L2 Latency | Which edge is slow to answer? | p50/p90 latency_sec, wait time | E1 draft ownership, E5 direct hops |
| L3 Quality / value | Are outcomes still closing with value? | close_rate, value_per_outcome | guard on every experiment; E3 |
| L4 Balance / origin | How much traffic still flows through the hub? | origin_share | E5 direct evidence hops |
| L5 Freshness / staleness | What is aged, unanswered, or stale? | stale_free, stale flags, ask age | E6 digest handoff |
| L6 Hygiene | Are envelopes small, pointer-only, correctly routed? | envelope_discipline, pointer_hygiene, route_fidelity | E2, role-card tightening |
| L7 Idle / cadence | How much time is spent waiting or polling with no delta? | idle_share, idle flags | E4 delta-only gather |
| L8 Escalation precision | Are escalations real gates or noise? | escalation_precision, true_gate | routing default update |
| L9 Judge calibration | Is the optional soft judge stable and unbiased? | anchors, reverse twins, order swap, drift | E7 judge advisory |
| L10 Redundancy / hoist | Which repeated decisions could be deterministic code? | turns_per_outcome, repeated question kinds | E8 hoist deterministic |

## Choosing the next target
For every candidate edge compute:

`priority = cost_weight * staleness_weight * leverage / effort`

- `cost_weight` share of W carried by the edge (normalise to 0..1).
- `staleness_weight` 1.0 if scored this week, 1.5 at 7 days, 2.0 at 14+ days.
- `leverage` 1 (wording) .. 3 (structural change).
- `effort` 1 (role-card / cap change) .. 3 (new adapter or hook).

Pick the top edge whose last verdict was not PROMOTE within 4 weeks; if tied, prefer lower effort.
Record the pick and the lens used in `scoreboard.json` so rotation is auditable.

## Lens rotation schedule (weekly)
Week modulo 6: 0 L1 traffic, 1 L5 freshness, 2 L2 latency, 3 L4 balance, 4 L6/L7 hygiene+idle,
5 L3/L8 quality+escalation. A hard-dial breach (single writer or hard gate miss) overrides the
rotation immediately (REVERT_BLOCK).

## Triggers that force a re-look
- W or V movement beyond 10% outside a scheduled window -> inspect the top edge by traffic.
- Any `violation` or `hard_gate_miss` -> immediate red control.
- An unanswered ask older than 1 hour -> L5 lens task.
- A repeated decision asked 3+ times by different agents -> candidate for E8 hoisting.
- Judge anchors fail or reverse twins disagree -> pause judge lane until recalibrated.

## Anti-Goodhart rules
- Never optimise W without the paired V guard and hard dials.
- Never add a new dial mid-window; adding a dial means a new prereg version.
- Retire an experiment when its supervision cost exceeds the measured saving.
- Keep the lens that found the previous win visible in the scoreboard to detect over-fitting to
  one lens; alternate to an unexplored lens at least every third week.
