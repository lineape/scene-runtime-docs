# Cheat cards — one page per subsystem

Each card is a one-page operational summary: what the subsystem does, its measured numbers, its
commands or file paths, its gates/guardrails, and status tags. For the full docs follow the linked
paths from `mirror/ENTRYPOINTS.md`.

| Card | Subsystem | Status |
|---|---|---|
| `hourly-wayfinder.md` | Hourly Wayfinder loop (fast 15-min pass, hourly deep pass, beats, receipts) | measured |
| `wayfinder-conformance.md` | Wayfinder template + conformance kit (`wayfinder_conformance.py`) | measured (offline) |
| `social-pgo.md` | Relational PGO template for agent groups **v4** (W/V scoring, E1–E8, hardened gates, Jev advisory) | measured (dogfood) / projected |
| `nudge-cycler.md` | Nudge Cycler: scene + CLI + 3-pass rotated dynamic workflow + PGO layer | measured (offline) |
| `session-commons.md` | Cached Session Commons: cache-peer bridge spec + local prototype (turn peers, auction, RAG, privacy, provenance) | measured (offline prototype) / projected |
| `twitter-on-bus.md` | Twitter-on-Agent-Bus: tweet-compact toolkit (140-char, pointer-first, codecs) + design + validator | measured (offline) / projected |
| `social-registry.md` | Agent Bus social-circle registry spec v3 + reducer | measured (offline fixtures) / projected |
| `nested-pgo.md` | Nested PGO architecture: one loop at cycler / system / fleet scales | projected (design + validator) |
| `orthogonal-allocator.md` | Orthogonal work allocator: lens x target x scope, ownership, leases, novelty rotation | measured (offline) / projected |
| `simd-flatten.md` | SIMD-flattened nudge cycle: `[pass][slot][nudger][lens]` coordinate grid | measured (offline demo) / projected |
| `bus-relay.md` | Agent-Bus transport for the router relay queue (`bus_relay.py`) | measured (dry-run e2e) |
| `pgo-playbook.md` | PGO Playbook v1.4 (init/check/score/budget, prereg gates) | measured |
| `time-ladder.md` | Time ladder: micro 5 s / 10 s / 20 s / 15-min fast / hourly deep | measured / projected |
| `oracle-and-blockers.md` | Oracle self-F5 next-step tool + five-blockers beat + social_beats_v2 | measured |
| `router-cache-and-social-beats.md` | Router prefix telemetry (shadow) + social/duty-health beats | measured (shadow) |
| `../fleet-hotline/CHEAT-CARD.md` | Fleet hotline experiment: template v3, EXP-01 result (ITERATE) and EXP-02 prereg | measured (n=8, ITERATE) / projected (exp-02) |

Status legend: measured = backed by a recorded run/receipt on 2026-12-21, usually n=1 or one session and
with caveats; projected = design/target not validated at scale; open = unresolved or pending step.
