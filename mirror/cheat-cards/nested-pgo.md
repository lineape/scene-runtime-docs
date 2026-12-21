# Cheat card — Nested PGO architecture (one loop, three scales)

Status: projected (design pack + reference validator; no live wiring) | Cost: $0 local | Pack:
`t1c-nested-pgo-architecture-v1` (manifest `872cca26…`) | Mirror copy: `nested-pgo/` (11 files).

## What it is
One optimisation loop running at three scales over one backbone:
- **L0 cycler** — nudger sources -> at most one new item each -> per-item prereg registry row -> bounded
  work under inherited cap/off-limits -> verdict; the cycler config itself is a meta-PGO arm (yield
  metrics, dry-stop index).
- **L1 whole-system optimiser** — bottleneck map + registry outcomes; target score = impact x tractability
  x freshness x cost/risk; deterministic UCB1 lens bandit (cooldowns, anti-monoculture, event override);
  tiers micro / fast / hourly / weekly meta-PGO.
- **L2 fleet embedding** — social-PGO / Agent Bus social-circle registry configs emit `level=fleet` rows
  and flags that become L1 targets; hotline templates are fleet experiments; SPRINT-100 /
  scene-runtime-v0 contribute prefix-stability, golden-hit, catalog schema gate; upstream peers receive
  aggregate digests + content-addressed pointers.

## Shared substrate
- `pgo-registry/1`: single record shape (claim, arms, metric, direction, threshold, verdict rule, n,
  guards, rollback, cap, status, parent_id, hypothesis_hash) with duplicate detection and parent/cap chain.
- `pgo-metric-catalogue/1`: 29 versioned metric ids across cycler/system/social/fleet scopes.
- `pgo-digest/1`: aggregate-only reconciled digest (no names or message content).
- Cap chain: `effective_cap = min(level, parent remaining, package remaining)`; reserve-before-call; fail closed.
- Config hash chain recorded per row; authority ladder deterministic > advisory judge > Eli gates;
  rollback = config/symlink repoint.

## Files and checks
`DESIGN.md`, `scenes/NESTED-PGO.scene.md` (14 rooms, gates at every step, done/blocked handoffs;
scene_mark check ok true, dot05_clean true), `schema/pgo-registry-1.schema.json`,
`schema/pgo-metrics-1.schema.json`, `schema/metrics-taxonomy.json`, `schema/pgo-digest-1.schema.json`,
`config/nested-pgo.config.example.json`, `examples/registry.example.json` (fleet -> system -> cycler chain),
`examples/digest.example.json`, `tools/nested_pgo_lint.py`.

```
python3 -B -O -W error tools/nested_pgo_lint.py --self-test   # 26/26
python3 -B -O -W error tools/nested_pgo_lint.py check          # lint OK problems=0
```
Caveat: design pack only; registry/digest are conventions over existing tools; cited numbers are snapshots.
