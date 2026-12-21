# Cheat card — Relational PGO for agent groups (`social-pgo` template)

Status: measured dogfood (E1–E7 on real Downstairs data) / projected for other groups | Cost: $0 local
(+ optional Jev advisory <= $0.003/group/week) | Pack: `t1c-social-pgo-template-v1` (manifest `498e5377…`)
Mirror copy: `social-pgo/` (13 files).

## What it is
A metadata-only way for any group of agents to measure coordination cost along its edges, pre-register
one change at a time, and score PROMOTE / ITERATE / INSUFFICIENT / REVERT_BLOCK.

## Two dials
- **Work Index W** (lower better): messages/outcome 0.30, kbytes/outcome 0.20, idle share 0.15,
  turns/outcome 0.20, lead-origin share 0.15.
- **Value V** (higher better): close rate 0.35, value/outcome 0.25, stale-free 0.20, escalation precision 0.20.
- **Verdict (frozen):** PROMOTE iff `W_treat <= 0.80 * W_base` and `V_treat >= V_base - 0.02`, both
  windows have >= 5 outcomes, and hard dials (`single_writer_violations`, `hard_gate_misses`) are 0.
  Too few outcomes -> INSUFFICIENT; any hard-dial breach -> REVERT_BLOCK.

## Dogfood results (Downstairs, 2026-12-21, metadata only)
| Experiment | n | W base -> treat | Verdict |
|---|---:|---|---|
| E1 comms drafts | 13 | 0.353 -> 0.278 (-21.2%) | PROMOTE (directional, reconstructed-replay) |
| E2 lead <=1200 B digest | 47 | 0.120 -> 0.118 (-1.6%) | ITERATE (baseline already lean; recalibrated) |
| E3 batch verify queue | 19 | 0.316 -> 0.150 (-52.6%) | PROMOTE (1 real FAIL caught, 0 missed) |
| E4 delta-only gather | 2 | 0.446 -> 0.119 | INSUFFICIENT (n<5) |
| E5 verifier->lead direct | 3 | 0.354 -> 0.160 | INSUFFICIENT (relay 5.3–9.8 s, hops 2->1) |
| E6 tick->comms direct | 2 | 0.308 -> 0.119 | INSUFFICIENT (relay 80–193 s, hops 2->1) |
| E7 Jev actionable bank | 8 | agreement 1.0, order 1.0 | PASS (micro-run, shadow only) |

## Quick start (from `social-pgo/`)
```
python3 -B -O -W error tools/social_pgo.py --self-test       # 43/43
python3 -B -O -W error tools/edge_logger.py --self-test      # 33/33
cp group.config.example.json group.config.json
python3 -B -O -W error tools/edge_logger.py append --log edges.jsonl   --from lead --to verifier --kind request --bytes 420 --outcome o-1 --window baseline
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl --config group.config.json --out score.json
```
Scene: `scenes/SOCIAL-PGO-LOOP.scene.md` (9 rooms + done/blocked) — use `scene_mark check` then follow
the six steps in `SCENE-PGO-HOWTO.md` (`t1c-social-pgo-scene-howto-v1`).

## Files
`ADOPTION-GUIDE.md` (6 steps), `LENSES.md` (10 lenses, priority formula cost*staleness*leverage/effort,
weekly rotation, forced triggers, anti-Goodhart), `group.config.example.json`, `schema/social-edge-row-1.schema.json`
(metadata only; denied body keys), `templates/PREREG.template.{json,md}`, `templates/EXPERIMENTS-LIBRARY.md`
(E1–E8), `WORKED-EXAMPLE.md`, `scenes/SOCIAL-PGO-LOOP.scene.md`.

## Guardrails
Metadata only (no message bodies); deterministic scorer authoritative; optional soft-judge lane is
advisory with anchors/twins/order-swap and per-group budget caps; hard dials fail closed.
