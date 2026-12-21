# t1c-social-pgo-template-v4 — shareable relational PGO template for any agent group

Generalized, reusable version of the Downstairs relational PGO (`t1c-deputy-social-pgo-v1`).
Any group of agents (a fleet lane, a docs team, a lab-ops cell, another R&D cluster) can adopt
it to measure and reduce coordination work across its relationships, pre-register one change at
a time, and score PROMOTE / ITERATE / INSUFFICIENT / REVERT_BLOCK on metadata only.

v4 adds the design-level hardening from the verified paid red-team findings (see
`SOCIAL-PGO-HARDENING-v1`): independent hash-sealed label audit, matched outcome pairs with a
one-sided 95% lower CI gate (>= 0.20 relative W saving), a sealed pre-change baseline,
per-edge primary scoring, conjunctive quality floors (incl. true-gate recall), strict
telemetry fail-closed rules, and one effective weekly Jev dollar cap that every experiment fits.

## Contents

- `ADOPTION-GUIDE.md` — setup steps: pick boundary, freeze config, seal baseline, audit labels,
  instrument edges, baseline, prereg one experiment, score + verdict; soft-judge lane; checklist.
- `LENSES.md` — lens catalog (L1–L10), priority formula for picking the next edge to PGO,
  weekly lens rotation schedule, forced triggers, anti-Goodhart rules.
- `group.config.example.json` — generic config: `origin_agents`, draft owners, per-kind caps,
  W/V weights, promote thresholds, `hardening` block (v4), `judge` weekly cap + experiment caps.
- `schema/social-edge-row-1.schema.json` — metadata-only row schema (no body/message/text keys;
  adds optional `id`, `gate_event`, `escalated`).
- `schema/social-pgo-audit-1.schema.json`, `schema/social-pgo-baseline-seal-1.schema.json`.
- `tools/social_pgo.py` — deterministic scorer (config-driven): `--self-test` **96/96**,
  `--edges`, `--config`, `--out`, `--write-config`, `--audit`, `--baseline-seal`,
  `--seal-baseline OUT`, `--jev-check SPENT --planned-usd X --experiment NAME [--stop-flag]`.
- `tools/label_verifier.py` — independent label audit builder/verifier: reads immutable artifact
  JSON files + rows, derives V/hard-dial labels, emits hash-sealed `social-pgo-audit/1`.
  `--self-test` **20/20**.
- `tools/edge_logger.py` — metadata-only append logger + validator (fsync append, denied-key and
  byte-cap rejection). 33/33 self-test.
- `templates/PREREG.template.json` / `.md` — frozen prereg skeleton with v4 hardening fields.
- `templates/EXPERIMENTS-LIBRARY.md` — 8 generic patterns E1–E8 with primary signal + guard.
- `scenes/SOCIAL-PGO-LOOP.scene.md` — generic SceneMark weekly loop (9 rooms + done/blocked).
- `WORKED-EXAMPLE.md` — the Downstairs 6-node example this template was generalized from.
- `BUS-SHARE-NOTE.md` — <=1200 B handoff note ready to post to another group.

## Quick start

```
python3 -B -O -W error tools/social_pgo.py --self-test
python3 -B -O -W error tools/label_verifier.py --self-test
python3 -B -O -W error tools/edge_logger.py --self-test
cp group.config.example.json group.config.json
python3 -B -O -W error tools/edge_logger.py append --log edges.jsonl \
  --from lead --to verifier --kind request --bytes 420 --outcome o-1 --window baseline
python3 -B -O -W error tools/label_verifier.py build --rows edges.jsonl \
  --artifacts artifacts/ --out audit.json
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl --config group.config.json \
  --seal-baseline baseline-seal.json
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl --config group.config.json \
  --audit audit.json --baseline-seal baseline-seal.json --out score.json
python3 -B -O <scene-mark> check scenes/SOCIAL-PGO-LOOP.scene.md
```

## Hardening v4 (frozen rules)

- **Independent audit:** `value`, `closed`, `stale`, `violation`, `hard_gate_miss`, `true_gate`,
  `gate_event`, `escalated` must come from hash-sealed `social-pgo-audit/1` artifacts built by
  `label_verifier.py`, never from the scored actor's own row labels. Unknown `value` -> 0;
  missing/unmatched rows, missing audit when `require_independent_audit` is true -> REVERT_BLOCK.
- **Matched pairs + CI gate:** PROMOTE requires frozen matched outcome pairs (same outcome ids in
  baseline and treatment). Minimum n counts pairs. The one-sided 95% lower confidence bound of
  the mean relative W saving must be >= `min_relative_w_saving_ci_lower` (default 0.20); lower
  bound below threshold or too few pairs -> INSUFFICIENT. Pooled W/V remains as secondary evidence.
- **Sealed pre-change baseline:** seal baseline rows (sha256) + W0/V0 before treatment starts
  (`--seal-baseline`). Any baseline row change, or a missing seal when
  `require_sealed_baseline` is true -> REVERT_BLOCK.
- **Per-edge primary scoring:** with `per_edge_primary` the experiment is scored on its declared
  `primary_edge` (or the edge with the most matched pairs), with its own valid n, pairs, CI and
  floors; `per_edge` map is reported; `pooled` is secondary only.
- **Conjunctive quality floors:** configured floors (`close_rate`, `stale_free`,
  `true_gate_recall`, ...) must all pass on treatment; any failure -> ITERATE.
- **Strict telemetry:** under hardening, missing/non-bool `stale`, missing hard-dial fields, or
  unattributed rows invalidate the window / block promotion; telemetry gaps -> REVERT_BLOCK.
- **Single Jev budget:** one `judge.weekly_cap_usd` in config + README; `experiment_caps_usd`
  must sum to <= it; every experiment fits it; call
  `social_pgo.py --jev-check SPENT --planned-usd X --experiment NAME` before each paid question
  and fail closed on STOP. E7 and panel caps are aligned to this cap.
- **Evidence tiers:** label arms REAL-REPLAY / RECONSTRUCTED-REPLAY / LIVE-SYNTHETIC and never
  promote from reconstructed or synthetic arms.

Verdict rule (v4): PROMOTE iff primary-edge `W_treat <= work_factor * W_base`, `V_treat >=
V_base - value_slack`, matched pairs >= `min_outcomes` with one-sided 95% CI lower for relative
W saving >= `min_relative_w_saving_ci_lower`, quality floors pass, independent audit is valid,
baseline seal is valid, and hard dials are 0. ITERATE when valid windows/CI pass but thresholds
or floors miss; INSUFFICIENT when pairs or CI are short; any hard dial, missing telemetry,
audit failure or baseline-seal mismatch is REVERT_BLOCK.

## Provenance and differences from the Downstairs prereg
- Scorer generalized from `social_pgo_scorer.py` (deputy-specific) to `social_pgo.py`:
  configurable `origin_agents` / `draft_owner_agents` / caps / weights / thresholds, new schema
  name `social-edge-row/1` with legacy `deputy-edge-row/1` accepted, denied body keys rejected at
  load, delta block added to output.
- Unchanged: 1200 B default envelope caps, W/V weights and clipping, hard-dial rule, >=5 outcome
  minimum, 20% work-reduction threshold with 0.02 value slack.
- v3: telemetry empty window -> REVERT_BLOCK; V renormalized over present parts; optional
  `outcome_registry`; hard dials checked before insufficient/empty; mixed unattributed rows fail
  closed; missing `true_gate` -> None; missing/partial `stale` -> None with V renormalized.
- v4: all hardening items above; new `tools/label_verifier.py`; new audit and baseline-seal
  schemas; `--audit`, `--baseline-seal`, `--seal-baseline`, `--jev-check`; 96/96 scorer and
  20/20 label-verifier selftests.

## Caveats
- Template and scorer are validated on synthetic rows only; live wiring/adaptation is the
  adopter's step. No experiment has been run by this pack.
- Soft-judge lane is optional and advisory; per-question billing is the adopter's responsibility
  under the single `judge.weekly_cap_usd` cap.
- Metadata only: never put message bodies, prompts or transcripts into edge rows or artifacts;
  the logger and verifier reject those keys by name and the schema forbids them.
- `scene_mark check/lint` is run with the external tool and is not rerun inside the sealed
  selftest transcript.
