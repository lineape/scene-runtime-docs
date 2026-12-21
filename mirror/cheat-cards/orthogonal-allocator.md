# Cheat card — Orthogonal work allocator

Status: measured (offline tool + deterministic demo) / projected (rotation penalties are priors) | Cost: $0 local |
Pack: `t1c-orthogonal-work-allocator-v1` (manifest `e9bc3d2e…`) | Mirror copy: `orthogonal-allocator/` (12 files).

## What it is
Assigns forks/workers **orthogonal axes (lens x target x scope)**, enforces conflict-free path/pack
ownership, runs a lease/overlap check (with expired-lease reclaim), and computes novelty/orthogonality
penalties so Nudge-Cycler picks and Cached-Session-Commons auctions stop pointing at the same work.

## Rules
- **Orthogonal pair**: different lens AND different target AND no overlapping exclusive paths/packs.
- **Ownership**: exclusive_paths prefix-aware (`a/b` overlaps `a/b/c`, not `a/bc`); exclusive_packs exact.
  Overlap blocks lower-value claim with `OWNERSHIP_CONFLICT`.
- **Allocation**: claims sorted by `(-value, worker)`, keeps requested lens/target if free, else
  deterministic reassignment to first free lens/target (`reassigned: true`), else `NO_ORTHOGONAL_SLOT`.
- **Leases**: active lease blocks overlapping claims (`LEASE_HELD`); expired leases reclaimable; active
  overlapping leases `LEASE_OVERLAP`; same worker may renew.
- **Rotation**: `adjusted = base_score * (1 - novelty_penalty)` where penalty = lens_penalty*lens_density +
  target_penalty*target_density + pair_penalty*min(1, pair_density), capped at `max_penalty`; densities use
  `repeat_decay^age` over the last `window` history picks; `orthogonal_pick` skips candidates sharing a
  lens/target with an already-picked one. Canonical `assignment_sha256` / `decision_sha256`.

## CLI and demo
```
python3 -B -O -W error orthogonal_allocator.py --self-test    # 84/84
orthogonal_allocator.py allocate --claims examples/claims.example.json --axes allocator.config.json --out out.json
orthogonal_allocator.py check --claims ... --leases examples/leases.example.json --now 2026-12-21T10:00:00Z
orthogonal_allocator.py rotate --candidates examples/candidates.example.json --history examples/history.example.json --k 3
```
Exit codes: 0 ok, 2 conflict, 64 bad input. Demo: 5 claims -> 5 assigned, 0 blocked, `all_orthogonal:true`
(two `speed` workers reassigned to correctness/index and cost/oracle); rotate k=3 picked science-queue,
five-blockers, pipeline-beats and pushed down self-poker/oracle-f5/social-registry repeats.

## Files
`orthogonal_allocator.py`, `allocator.config.json` (8 lenses x 10 targets x 4 scopes), `schemas.json`,
`examples/`, `demo/`, `REPORT.md`, `README.md`.
Caveat: ownership/leases are advisory metadata (enforcement needs dispatch gate + single-writer Warden);
rotation penalties are priors not yet prereg-measured. Integration hooks: Nudge Cycler order + receipt
decision sha; commons auction `--orthogonal-pick`; lease gate before dispatch.
