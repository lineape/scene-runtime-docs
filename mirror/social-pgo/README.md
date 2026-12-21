# t1c-social-pgo-template-v1 — shareable relational PGO template for any agent group

Generalized, reusable version of the Downstairs relational PGO (`t1c-deputy-social-pgo-v1`).
Any group of agents (a fleet lane, a docs team, a lab-ops cell, another R&D cluster) can adopt
it to measure and reduce coordination work across its relationships, pre-register one change at
a time, and score PROMOTE / ITERATE / INSUFFICIENT / REVERT_BLOCK on metadata only.

## Contents

- `ADOPTION-GUIDE.md` — 6-step setup: pick boundary, freeze config, instrument edges, baseline,
  prereg one experiment, score + verdict; optional soft-judge lane; checklist; do-nots.
- `LENSES.md` — lens catalog (L1–L10), priority formula for picking the next edge to PGO,
  weekly lens rotation schedule, forced triggers, anti-Goodhart rules.
- `group.config.example.json` — generic config: nodes' hub prefixes (`origin_agents`), draft
  owners, per-kind byte caps, W/V weights, promote thresholds.
- `schema/social-edge-row-1.schema.json` — metadata-only row schema (no body/message/text keys).
- `tools/social_pgo.py` — deterministic scorer (config-driven): `--self-test`, `--edges`,
  `--config`, `--out`, `--write-config`. 43/43 self-test.
- `tools/edge_logger.py` — metadata-only append logger + validator (fsync append, denied-key and
  byte-cap rejection, oversize only with explicit `--allow-oversize`). 33/33 self-test.
- `templates/PREREG.template.json` / `.md` — frozen prereg skeleton with placeholder fields.
- `templates/EXPERIMENTS-LIBRARY.md` — 8 generic patterns E1–E8 (draft ownership, digest cap,
  batch verify, delta gather, direct evidence hops, digest handoff, judge advisory, hoist
  deterministic) with primary signal + guard each.
- `scenes/SOCIAL-PGO-LOOP.scene.md` — generic SceneMark weekly loop (9 rooms + done/blocked);
  `scene_mark check` ok true, `lint` 0 errors/0 warnings.
- `WORKED-EXAMPLE.md` — the Downstairs 6-node example this template was generalized from.
- `BUS-SHARE-NOTE.md` — <=1200 B handoff note ready to post to another group.

## Quick start

```
python3 -B -O -W error tools/social_pgo.py --self-test
python3 -B -O -W error tools/edge_logger.py --self-test
cp group.config.example.json group.config.json
python3 -B -O -W error tools/edge_logger.py append --log edges.jsonl \
  --from lead --to verifier --kind request --bytes 420 --outcome o-1 --window baseline
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl --config group.config.json --out score.json
python3 -B -O <scene-mark> check scenes/SOCIAL-PGO-LOOP.scene.md
```

Verdict rule (frozen): PROMOTE iff `W_treat <= 0.80 * W_base` and `V_treat >= V_base - 0.02`,
both windows have >= 5 outcomes, and hard dials (`single_writer_violations`,
`hard_gate_misses`) are 0. Otherwise ITERATE; too few outcomes is INSUFFICIENT; any hard dial
breach is REVERT_BLOCK.

## Provenance and differences from the Downstairs prereg
- Scorer generalized from `social_pgo_scorer.py` (deputy-specific) to `social_pgo.py`:
  configurable `origin_agents` / `draft_owner_agents` / caps / weights / thresholds, new schema
  name `social-edge-row/1` with legacy `deputy-edge-row/1` accepted, denied body keys rejected at
  load, delta block added to output.
- New: `edge_logger.py`, JSON schema, generic config, prereg templates, experiments library with
  E8, LENSES lens-selection/rotation doc.
- Unchanged: 1200 B default envelope caps, W/V weights and clipping, hard-dial rule, >=5 outcome
  minimum, 20% work-reduction threshold with 0.02 value slack.

## Caveats
- Template and scorer are validated on synthetic rows only; live wiring/adaptation is the adopter's
  step. No experiment has been run by this pack.
- Soft-judge lane is optional and advisory; per-question billing and anchor/twin/order-swap
  controls are the adopter's responsibility.
- Metadata only: never put message bodies, prompts or transcripts into edge rows; the logger
  rejects those keys by name and the schema forbids them.
