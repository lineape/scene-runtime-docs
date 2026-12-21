SIMD flattened nudge-cycle demo

- arm: arm-simd-flat-default
- config sha256: 113398aeb71fe0304bd3586ef894fe13e72aa52e24bf8633ec0ef9318bf57232
- dims: passes=4 slots=8 nudgers=8 lenses=8 wave_size=4 waves_per_pass=2 total_cells=32
- passes run: 4; stop: dry_stop:no_new_actions
- cells executed: 18; skipped by dry mask: 14; tried actions: 10

PER-PASS REDUCTION

| pass | new_actions | pass_dry_bits | dry_mask_after | stop |
|---:|---:|---|---|---|
| 0 | 6 | 10010000 | 10010000 | - |
| 1 | 3 | 00101010 | 10111010 | - |
| 2 | 1 | 01000001 | 11111011 | - |
| 3 | 0 | 00000100 | 11111111 | dry_stop:no_new_actions |

WAVE BARRIERS

| pass | wave | executed | skipped | wave_actions | tried_len_after |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 4 | 0 | 4 | 4 |
| 0 | 1 | 4 | 0 | 2 | 6 |
| 1 | 0 | 2 | 2 | 1 | 7 |
| 1 | 1 | 4 | 0 | 2 | 9 |
| 2 | 0 | 1 | 3 | 0 | 9 |
| 2 | 1 | 2 | 2 | 1 | 10 |
| 3 | 0 | 0 | 4 | 0 | 10 |
| 3 | 1 | 1 | 3 | 0 | 10 |

TRIED LIST (barrier-reduced, deterministic slot order)

- [p0 s0 self-poker/evidence] verify newest staged pack claims against receipts (sim 24acad32)
- [p0 s1 hourly-wayfinder/cost] reconcile hourly ledger window against the shared cap (sim 159e10a9)
- [p0 s2 oracle-f5/latency] profile the slowest beat in the latest pass (sim b6b6a8c7)
- [p0 s3 five-blockers/social] check unanswered asks and ownership gaps without posting (sim 5d3d1643)
- [p0 s5 social-registry/hygiene] sweep pycache, temp files, and index drift (sim e3ad2ee2)
- [p0 s6 science-queue/science] advance the next pending science item with inputs present (sim 35794b16)
- [p1 s1 science-queue/social] check unanswered asks and ownership gaps without posting (sim fc953bf6)
- [p1 s5 oracle-f5/adoption] tighten onboarding inputs and one-command handoffs (sim d69d6599)
- [p1 s7 self-poker/cost] reconcile hourly ledger window against the shared cap (sim 2caebf3e)
- [p2 s7 oracle-f5/social] check unanswered asks and ownership gaps without posting (sim 99277f67)
