# Cheat card — SIMD-flattened nudge cycle (coordinate grid)

Status: measured (offline reference reducer + simulated demo) / projected (live template not yet run) | Cost: $0 local |
Pack: `t1c-simd-flatten-cycle-v1` (manifest `93e6ba7b…`) | Mirror copy: `simd-flatten/` (9 files).

## What it is
Turns a nested nudge cycle into one flat coordinate grid instead of nested loops or nested dynamic
workflows:
`cell = [pass][slot][nudger][lens]` — pass = sequential time dimension; wave = sequential barrier step
within a pass; slot = parallel SIMD lane; nudger + lens chosen per slot by per-pass permutation tables.
No `workflow()` nesting: plain JS loops over passes/waves with one `parallel()` per wave -> unlimited depth,
one shared budget/cap, deterministic barriers, orthogonal rotation of nudger order and lens.

## Reduction semantics
After each wave a barrier: (a) union of new actions into the off-limits/tried list in deterministic slot
order; (b) dry-stop bitmask (one bit per nudger) — a nudger that yielded nothing in a pass is masked out
of later passes (`seen_mask` ensures only nudgers that actually ran can be masked); a pass with no new
actions or all masked stops the cycle (`dry_stop:no_new_actions` / `dry_stop:all_masked`).

## Files and checks
`simd_cycle.py` (115/115 self-test; commands `validate-config`, `plan`, `run-demo`, `reduce`,
`emit-workflow`), `simd-cycle.config.json` (8 nudgers x 8 lenses x 4 passes, wave_size 4, permutation
tables identity+0 / reverse+2 / rotate:3+4 / reverse+6, dry-stop + off-limits + already_done),
`workflow-template.js` (11 KB generated workflow; embeds CONFIG+sha, rebuilds plan in JS, `skipped_mask`
bypass, barrier reduction, synthesis writes SIMD-CYCLE-SUMMARY.md), `demo/` (plan 32 cells / 8 waves,
trace, state, summary, SIMD-CYCLE-SUMMARY.md).

Demo (simulated deterministic worker profile — template is the live path): yields per pass **6, 3, 1, 0**
-> `dry_stop:no_new_actions`; 18 executed + 14 skipped_mask = 32 cells; 10 tried; dry mask
`10010000 -> 10111010 -> 11111011 -> 11111111`; deterministic across runs.

## Why flatten
Nested dynamic workflows allow only one level of `workflow()` nesting. Flattening needs no nesting,
adds dimensions by appending rows to `pass_permutations`, shares one concurrency cap and budget, and
keeps deterministic barrier reduction between waves. Caveats: no Node runtime in the build sandbox for
JS parse checks (hand-reviewed + selftest text checks); cell prompts cap the tried snapshot at 80 entries.
