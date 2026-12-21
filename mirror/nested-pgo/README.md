# t1c-nested-pgo-architecture-v1

Design pack for **Nested PGO**: one optimisation loop that runs at three scales at once —
the nudge **cycler** (L0), the **whole-system optimiser** (L1: lens/target selector +
bottleneck map), and the **fleet embedding** (L2: social-PGO/Agent Bus registry, hotline
experiments, SPRINT-100 + scene-runtime-v0, upstream peers) — over one registry, one metrics
taxonomy, one aggregate-only digest, one cap chain and one config hash chain.

## Contents

- `DESIGN.md` — the architecture: three layers, shared backbone, cross-level data flow,
  target selection at each level, guardrails/anti-Goodhart, build phases, reuse map, caveats.
- `scenes/NESTED-PGO.scene.md` — declarative scene for the nested loop (14 rooms, gates at
  every step, done/blocked handoffs); validated externally with `scene_mark check`
  (ok true, errors 0, warnings 0, dot05_clean true).
- `schema/pgo-registry-1.schema.json` — `pgo-registry/1` experiment record (single row shape
  for cycler, system and fleet levels: claim, arms, metric, threshold, verdict rule, guards,
  rollback, cap, status, verdict, prereg/result shas).
- `schema/pgo-metrics-1.schema.json` + `schema/metrics-taxonomy.json` — `pgo-metric-catalogue/1`
  with 29 versioned metric ids across cycler, system, social and fleet scopes.
- `schema/pgo-digest-1.schema.json` — `pgo-digest/1` aggregate-only digest (counts, spend,
  primary delta, guard state; no names or message content).
- `config/nested-pgo.config.example.json` — `nested-pgo-config/1` cap ladder, cadence tiers,
  8 nudger sources, 13 lenses, promote rules, off-limits list and config hash.
- `examples/registry.example.json` — three linked rows (fleet promoted -> system promoted ->
  cycler preregistered) showing the parent/cap/config chain.
- `examples/digest.example.json` — aggregate-only digest whose level rows reconcile to totals.
- `tools/nested_pgo_lint.py` — stdlib validator: taxonomy, config/cap ladder/config hash,
  registry rows (hypothesis hash, metric scope/direction, parent chain, cap chain, promotion
  evidence, duplicates, forbidden keys), digest reconciliation, scene rooms/edges/outputs.
- `VERIFY-REQUEST.json` — verification claims for this pack.

## Quickstart

```
PYTHONDONTWRITEBYTECODE=1 python3 -B -O -W error tools/nested_pgo_lint.py --self-test
PYTHONDONTWRITEBYTECODE=1 python3 -B -O -W error tools/nested_pgo_lint.py check
```

Validator self-test: `self-test 26/26 passed`. Lint on the pack: `lint OK problems=0`.

## How the nesting works, in one paragraph

The cycler runs a nudger source read-only, takes at most one new actionable item, writes a
`pgo-registry/1` row at `level=cycler` with a frozen prereg when the item is an experiment, does
bounded work under inherited caps and off-limits, scores the verdict, and folds the rows into an
aggregate `pgo-digest/1`. The system optimiser consumes the registry outcome stats and the
bottleneck map, picks the next lens (UCB1 bandit, cooldowns, anti-monoculture, event override)
and target (impact x tractability x freshness x cost/risk), and writes its own `level=system`
rows. The fleet layer embeds the same primitives in group configs, social-PGO scores, the
Agent Bus social-circle registry, hotline experiment templates and scene templates; it exchanges
only aggregate digests and content-addressed pointers, dedupes experiments by `hypothesis_hash`,
and keeps the shared cap and frozen Rung 3 policy at the top of the cap chain.

## Caveats

- Design pack only: no live file, symlink, ledger, Bus or repo was modified; $0 spent.
- The registry is a convention over existing tools; no Bus server or runtime change is implied.
- Numbers in `DESIGN.md` are cited prior measurements, not re-measured here.
