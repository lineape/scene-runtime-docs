# Cheat cards — one page per subsystem

Each card is a one-page operational summary: what the subsystem does, its measured numbers, its
commands or file paths, its gates/guardrails, and status tags. For the full docs follow the linked
paths from `mirror/ENTRYPOINTS.md`.

| Card | Subsystem | Status |
|---|---|---|
| `hourly-wayfinder.md` | Hourly Wayfinder loop (fast 15-min pass, hourly deep pass, beats, receipts) | measured |
| `wayfinder-conformance.md` | Wayfinder template + conformance kit (`wayfinder_conformance.py`) | measured (offline) |
| `social-pgo.md` | Relational PGO template for agent groups (W/V scoring, E1–E8, Jev advisory) | measured (dogfood) / projected |
| `bus-relay.md` | Agent-Bus transport for the router relay queue (`bus_relay.py`) | measured (dry-run e2e) |
| `pgo-playbook.md` | PGO Playbook v1.4 (init/check/score/budget, prereg gates) | measured |
| `time-ladder.md` | Time ladder: micro 5 s / 10 s / 20 s / 15-min fast / hourly deep | measured / projected |
| `oracle-and-blockers.md` | Oracle self-F5 next-step tool + five-blockers beat + social_beats_v2 | measured |
| `router-cache-and-social-beats.md` | Router prefix telemetry (shadow) + social/duty-health beats | measured (shadow) |
| `../fleet-hotline/CHEAT-CARD.md` | Fleet hotline experiment: template (render/check, collector aliases), EXP-01 result and lessons | measured (n=8, ITERATE) |

Status legend: measured = backed by a recorded run/receipt on 2026-12-21, usually n=1 or one session and
with caveats; projected = design/target not validated at scale; open = unresolved or pending step.
