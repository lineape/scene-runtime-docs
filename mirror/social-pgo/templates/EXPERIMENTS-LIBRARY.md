# EXPERIMENTS LIBRARY — generic relationship PGO patterns (adapt per group)

Each pattern is $0 instrumentation unless stated. Pick ONE primary per week; keep all other
conditions fixed. Every pattern uses `social-edge-row/1` rows in `edges.jsonl` with a baseline
and a treatment window (>=5 outcomes each on the affected edge).

| ID | Pattern | One-line change | Primary signal | Guard |
|---|---|---|---|---|
| E1 | Draft ownership | one role owns drafts; hub only approves/posts | draft_ownership -> 1.0, msgs_per_outcome down | accepted-draft rate not down; no stale asks |
| E2 | Digest cap + silence | status/result messages become pointer-only digest <=1200 B, batched, silence on no-change | kbytes_per_outcome down >=20% | close_rate, stale_free unchanged; hard dials 0 |
| E3 | Batch verify | one batched verify request per pack group instead of per item | turns_per_outcome down | defect catch rate not down; no FAIL missed |
| E4 | Delta-only gather | gather runs only when cursor/env delta exists; silent ticks produce nothing | idle_share down | stale_head incidents 0; useful recommendation acted |
| E5 | Direct evidence hops | executor<->verifier exchange evidence directly; hub sees pointer | origin_share down | 0 lost evidence; hashes/bytes verified |
| E6 | Structured digest handoff | gatherer hands a structured <=1200 B digest to comms; comms drafts replies | stale asks down >=30% | 0 duplicate replies; claims match digests |
| E7 | Judge advisory | optional tiny typed-question judge annotates actionability/clarity/grounding (shadow) | advisory precision >=0.75 | anchors + reverse twins + order swap PASS; decision changes 0 |
| E8 | Hoist deterministic | replace a repeated model/agent decision with deterministic code | turns_per_outcome down | accuracy unchanged; red controls fail closed |

## Choosing what to PGO next (lens selection)
Score every candidate edge with `priority = cost * staleness * leverage / effort` where:
- `cost` = share of total Work Index attributable to the edge (rows, kbytes, turns, idles).
- `staleness` = how long since that edge was last scored (older = higher; rotate).
- `leverage` = expected effect size on W or V (1..3).
- `effort` = 1 (role-card wording) .. 3 (new adapter/hook).
Run the highest-priority edge not tried in the last 4 weeks; after a verdict, record it in the
scoreboard and rotate the lens (traffic -> latency -> quality -> balance -> freshness -> cost).

## Escalation / stop rules
- STOP flag present -> no experiment actions.
- Hard dial breach -> REVERT_BLOCK immediately.
- Budget: instrumentation $0; judge lanes capped weekly inside the shared paid cap; never read or
  echo provider keys.
