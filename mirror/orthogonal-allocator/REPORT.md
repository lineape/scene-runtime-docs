# t1c-orthogonal-work-allocator-v1 - build report

Task: design and build an orthogonal work allocator so forks/workers take non-overlapping
directions (lens x target x scope), claim exclusive paths/packs without conflicts, respect
leases, and get novelty/orthogonality-penalised rotation picks for the Nudge Cycler order and
Cached Session Commons auction.

## What was built

- `orthogonal_allocator.py` (pure stdlib, deterministic, fail-closed): `allocate` (orthogonal
  axis slots + ownership/lease blocking + reassignment + pairwise orthogonality report),
  `check` (lease/ownership conflict check, expired-lease reclaim, same-worker renewal),
  `rotate` (novelty penalty from last `window` history picks with geometric decay, orthogonal
  greedy selection of `k` picks, skipped reasons, underfill flag), canonical sha receipts.
- `allocator.config.json` (axes catalogue + policy + rotation defaults + integration notes),
  `schemas.json` (claim/assignment/lease/lease_check/rotation), `examples/` + `demo/`.
- Selftest: `orthogonal_allocator.py --self-test` -> self-test 84/84 passed, exit 0 under
  `PYTHONDONTWRITEBYTECODE=1 python3 -B -O -W error`; zero `#` characters in source.

## Demo evidence

- allocate on 5 claims with a live lease at 2026-12-21T10:00:00Z: 5 assigned, 0 blocked,
  all_orthogonal true, ok true; two speed-lens workers reassigned to correctness/index and
  cost/oracle; assignment_sha256 20c157cd...
- check on 3 leases: ok true, conflicts [], 1 active, 2 expired (both reclaimable), 0 inactive.
- rotate with k=3 over 8 nudger candidates and 3-pick history: picks science-queue (penalty 0.0,
  adjusted 6.0), five-blockers (0.32, 5.1), pipeline-beats (0.28, 5.04); picks_orthogonal true;
  heavily repeated self-poker (0.704) and social-registry (0.95) pushed down.

## Caveats

- Ownership and leases are advisory metadata; enforcement depends on dispatching through the
  allocator/lease check and on the Warden single-writer rule for shared paths.
- Rotation penalties are configurable priors, not yet a prereg-measured effect; calibrate before
  treating pick order as a proven win.
- No network, no Bus posts, no paid calls, no modifications outside this pack directory.
