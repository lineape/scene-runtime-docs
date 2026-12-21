# Cheat card — Relational PGO for agent groups (`social-pgo` template v4)

Status: measured dogfood (E1–E7 on real Downstairs data) / projected for other groups | Cost: $0 local
(+ optional Jev advisory inside a single weekly cap) | Pack: `t1c-social-pgo-template-v4`
(manifest `aafc207f…`) | Mirror copy: `social-pgo/` (16 files).

## What it is
A metadata-only way for any group of agents to measure coordination cost along its edges, pre-register
one change at a time, and score PROMOTE / ITERATE / INSUFFICIENT / REVERT_BLOCK.

## Two dials
- **Work Index W** (lower better): messages/outcome 0.30, kbytes/outcome 0.20, idle share 0.15,
  turns/outcome 0.20, lead-origin share 0.15.
- **Value V** (higher better): close rate 0.35, value/outcome 0.25, stale-free 0.20, escalation precision 0.20.
- **Verdict (v4 hardened):** hard dials are computed from all rows and checked FIRST (`REVERT_BLOCK`);
  matched outcome pairs with a one-sided 95% lower CI gate (>= 0.20 relative W saving else INSUFFICIENT);
  sealed pre-change baseline (`--seal-baseline`; tamper/missing -> REVERT_BLOCK); per-edge primary scoring;
  conjunctive quality floors + true-gate recall; strict telemetry fail-closed; independent hash-sealed
  label audit (`label_verifier.py`); one `judge.weekly_cap_usd` covering every experiment.

## Dogfood results (Downstairs, 2026-12-21, metadata only)
| Experiment | n | W base -> treat | Verdict |
|---|---:|---|---|
| E1 comms drafts | 13 | 0.353 -> 0.278 (-21.2%) | PROMOTE (directional, reconstructed-replay) |
| E2 lead <=1200 B digest | 47 | 0.120 -> 0.118 (-1.6%) | ITERATE (baseline already lean; recalibrated) |
| E3 batch verify queue | 19 | 0.316 -> 0.150 (-52.6%) | PROMOTE (1 real FAIL caught, 0 missed) |
| E4 delta-only gather | 2 | 0.446 -> 0.119 | INSUFFICIENT (n<5) |
| E5 verifier->lead direct | 3 | 0.354 -> 0.160 | INSUFFICIENT (relay 5.3-9.8 s, hops 2->1) |
| E6 tick->comms direct | 2 | 0.308 -> 0.119 | INSUFFICIENT (relay 80-193 s, hops 2->1) |
| E7 Jev actionable bank | 8 | agreement 1.0, order 1.0 | PASS (micro-run, shadow only); later n=30: agreement 1.0, order 1.0 |

## Quick start (from `social-pgo/`)
```
python3 -B -O -W error tools/social_pgo.py --self-test       # 96/96
python3 -B -O -W error tools/label_verifier.py --self-test   # 20/20
python3 -B -O -W error tools/edge_logger.py --self-test      # 33/33
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl --config group.config.json --out score.json
```
Scene: `scenes/SOCIAL-PGO-LOOP.scene.md` (9 rooms + done/blocked); run `scene_mark check` then the six
steps in the adoption guide. `hardening.enabled` defaults true: legacy configs without matched outcome
ids return INSUFFICIENT unless opted out.

## Files
`ADOPTION-GUIDE.md`, `LENSES.md` (L1–L10, priority formula, weekly rotation, anti-Goodhart),
`group.config.example.json` (W/V weights, hardening block, judge weekly cap), `schema/social-edge-row-1.schema.json`
(metadata only; denied body keys), `schema/social-pgo-audit-1.schema.json`, `schema/social-pgo-baseline-seal-1.schema.json`,
`templates/PREREG.template.{json,md}`, `templates/EXPERIMENTS-LIBRARY.md` (E1–E8), `WORKED-EXAMPLE.md`,
`BUS-SHARE-NOTE.md`, `scenes/SOCIAL-PGO-LOOP.scene.md`, `tools/{social_pgo,label_verifier,edge_logger}.py`.

## Guardrails
Metadata only (no message bodies); deterministic scorer authoritative; Jev advisory only with anchors,
reverse-polarity twins, order swap, shadow-first and budget caps; hard dials fail closed.
