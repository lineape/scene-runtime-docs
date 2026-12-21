# t1c-orthogonal-work-allocator-v1

Orthogonal work allocator for forks and workers: assign **orthogonal axes (lens x target x scope)**,
enforce **conflict-free path/pack ownership**, run a **lease/overlap check** (with expired-lease
reclaim), and compute **novelty/orthogonality penalties** for rotation picks so the Nudge Cycler
order and the Cached Session Commons auction never keep pointing at the same work.

Pure Python 3 stdlib, deterministic, fail-closed, `python3 -B -O -W error` clean, zero `#` comments,
zero bare `assert`, DOT-05 clean. Self-test: `orthogonal_allocator.py --self-test` -> **84/84**.

## Why

Forks and workers were overlapping: several lanes patched the same wizard base, two workers could
pick the same pack name, and rotation kept re-picking the same nudger/lens. This tool makes the
work surface a small orthogonal grid so concurrent workers occupy different cells and never write
the same files or packs.

## Model

| Concept | Rule |
|---|---|
| **Axis slot** | `(lens, target, scope)`. Lenses, targets, scopes come from the axes catalogue (`allocator.config.json`, order preserved). |
| **Orthogonal pair** | two assigned workers are orthogonal iff `lens` differs AND `target` differs AND their exclusive paths/packs do not overlap. |
| **Ownership** | `exclusive_paths` (prefix-aware: `a/b` overlaps `a/b/c`, not `a/bc`) and `exclusive_packs` (exact ids). Any overlap blocks the lower-value claim with `OWNERSHIP_CONFLICT`. |
| **Allocation** | Claims sorted by `(-value, worker)`; a claim keeps its requested lens/target when both are free; otherwise it is deterministically reassigned to the first free lens and first free target in catalogue order (`reassigned: true`); if no free slot remains the claim is blocked `NO_ORTHOGONAL_SLOT` (or accepted non-orthogonal only when `policy.allow_partial` is true, and then `ok` is false). |
| **Leases** | A lease holds paths and/or packs by a worker until `expires_utc`. Active leases block other workers' claims overlapping them (`LEASE_HELD`); expired leases are `reclaimable_expired` and do not block; active leases overlapping each other are `LEASE_OVERLAP`; the same worker may renew its own lease (`same_worker_lease_renew`). |
| **Rotation** | Each candidate is scored `adjusted = base_score * (1 - novelty_penalty)` where penalty = `lens_penalty*lens_density + target_penalty*target_density + pair_penalty*min(1, pair_density)`, capped at `max_penalty`. Densities sum `repeat_decay^age` weights over the last `window` history picks. Selection sorts by `(-adjusted_score, id)` and, with `orthogonal_pick`, skips candidates sharing a lens or target with an already-picked candidate (so the `k` picks are pairwise orthogonal). |
| **Determinism** | Canonical JSON hashing: `assignment_sha256` covers `{assigned, blocked}` and `decision_sha256` covers picks + ordered scores, so repeated or order-reversed inputs yield the same sha. |

## CLI

    python3 -B -O -W error orthogonal_allocator.py --self-test
    orthogonal_allocator.py allocate --claims claims.json --axes allocator.config.json [--leases leases.json] [--now ISO] [--out assignment.json]
    orthogonal_allocator.py check    [--claims claims.json] [--leases leases.json] [--now ISO] [--out check.json]
    orthogonal_allocator.py rotate   --candidates cands.json [--history history.json] [--k 3] [--window 5]
                                     [--lens-penalty 0.35] [--target-penalty 0.5] [--pair-penalty 0.25]
                                     [--repeat-decay 0.8] [--no-orthogonal-pick] [--out decision.json]

Exit codes: `0` ok, `2` conflict blocked (`allocate`/`check` `ok:false`), `64` bad input / usage.

## Demo (`examples/` -> `demo/`)

- `allocate --claims examples/claims.example.json --axes allocator.config.json --leases examples/leases.example.json --now 2026-12-21T10:00:00Z`
  -> 5 assigned, 0 blocked, `all_orthogonal: true`, `ok: true`; two `speed`-lens workers were
  reassigned to `correctness/index` and `cost/oracle`; `assignment_sha256 20c157cd...`.
- `check --claims ... --leases ... --now ...` -> `ok: true`, conflicts [], 1 active lease,
  2 expired leases (both reclaimable), the active `provider-work/bin` lease does not collide with
  any claim.
- `rotate --candidates examples/candidates.example.json --history examples/history.example.json --k 3`
  -> picks `science-queue` (penalty 0.0, 6.0), `five-blockers` (0.32, 5.1), `pipeline-beats`
  (0.28, 5.04) — three distinct lenses and targets; heavy repeats (`self-poker`, `oracle-f5`,
  `social-registry`) are pushed down by penalties 0.704, 0.624, 0.95.

## Integration hooks

- **Nudge Cycler:** before building a cycle order, call `rotate --candidates <nudgers.json>
  --history <pick-history.jsonl> --k <order-len> --no-orthogonal-pick` (or `k=1` per step) so the
  next cycle's nudger order favours lenses/targets not used recently; append the picks to history;
  record `decision_sha256` in the cycle receipt as the rotation arm for meta-PGO.
- **Cached Session Commons auction:** compute the base offer score (`relevance x freshness x
  cache_valid`), map `lens = lane` and `target = session_cluster`, then run `rotate
  --orthogonal-pick --k <slots>` before listing; the auction surfaces different lanes/clusters
  across rotations instead of the same warm sessions.
- **Lease/ownership gate:** run `check --claims --leases --now` before dispatching a wave; claims
  with `LEASE_HELD` or `OWNERSHIP_CONFLICT` are parked or reassigned by the allocator
  (`allocate --leases`). Warden keeps the single-writer lease for shared paths such as `bin/`.

## Files

| File | Role |
|---|---|
| `orthogonal_allocator.py` | Pure-stdlib CLI + library: `allocate`, `check` (leases/ownership), `rotate` (novelty/orthogonality), `--self-test` (84/84) |
| `allocator.config.json` | Axes catalogue (lenses, targets, scopes), allocation policy, rotation defaults, integration notes |
| `schemas.json` | JSON Schema (draft-07 subset) for claim, assignment, lease/check, rotation decision |
| `examples/`, `demo/` | Synthetic claims/leases/candidates/history and the generated assignment/check/rotation outputs |
| `REPORT.md` | Short build report + caveats |
| `VERIFY-REQUEST.json` | Seal claims |

## Caveats

- Ownership is advisory metadata; enforcement rests on the Warden single-writer rule and the lease
  check being run before dispatch.
- Rotation penalties are priors (0.35 lens, 0.5 target, 0.25 pair, decay 0.8); calibrate them with
  a prereg experiment before treating pick ordering as a measured win.
- Lease expiry uses UTC seconds and eval at `--now` (default wall clock); no daemon is started.
- No network, no Bus posts, no paid calls, no symlink or live-file changes in this pack.
