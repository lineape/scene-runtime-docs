# t1c-simd-flatten-cycle-v1 — SIMD-style flattened nudge-cycle template

Turns the nested nudge cycler (passes of nudgers) into one **flat coordinate grid** instead
of nested loops or nested dynamic workflows:

```
cell = [pass][slot][nudger][lens]
pass   = time dimension        -> sequential
wave   = barrier step in pass  -> sequential
slot   = SIMD lane inside wave -> parallel
nudger = which nudger source runs in that lane (per-pass permutation table)
lens   = which optimisation lens/axis is applied (per-pass lens rotation)
```

Every worker is one cell. Lanes within a wave run in parallel; after each wave a **barrier**
reduces (a) the off-limits / tried list (union of new actions, deterministic slot order) and
(b) the **dry-stop bitmask** (one bit per nudger). A nudger that yielded nothing in a pass is
masked out of later passes; a pass with no new actions (or all nudgers masked) stops the
cycle.

## Files

| File | Role |
|---|---|
| `simd_cycle.py` | Pure-stdlib CLI + reference reducer: `validate-config`, `plan`, `run-demo`, `reduce`, `emit-workflow`, `--self-test` (115 checks) |
| `simd-cycle.config.json` | Default config: 8 nudgers, 8 lenses, 4 passes, wave_size 4, 4 per-pass permutation entries (identity / reverse / rotate:3 / reverse with rotating lens offsets), dry-stop + off-limits + already-done |
| `workflow-template.js` | Generated Workflow script (from `emit-workflow`): builds the same plan in JS, runs `parallel()` per wave, sequential across waves/passes, barrier reduction of tried + dry mask, skips masked cells, synthesis |
| `demo/` | Deterministic reference run: `simd-plan.json`, `simd-trace.jsonl` (cell/barrier/pass_end rows), `simd-state.json`, `simd-summary.json`, `SIMD-CYCLE-SUMMARY.md` |
| `VERIFY-REQUEST.json` | Seal claims: self-test count, files, workflow properties, caveats |

## Why flatten instead of nest

Nested dynamic workflows are limited to one level of `workflow()` nesting. The flattened
cycler needs **no nesting**: a single workflow script holds plain JS loops over passes and
waves (`for p ... for wi ... await parallel(cells)`), and the "recursion" is just an array of
permutation tables indexed by pass. This gives:

- unlimited depth by construction (add rows to `pass_permutations`);
- one shared concurrency cap and one budget for the whole run;
- deterministic barrier reduction between waves (results sorted by `slot` even though lanes
  complete in arbitrary order);
- resumable caching: unchanged cells replay from cache on resume;
- orthogonal movement: each pass rotates both the nudger order and the lens offset so the
  same nudger meets a different lens/axis each pass.

## Permutation tables

Each pass entry is `{"pass": p, "order": "identity" | "reverse" | "rotate:k", "lens_offset": n}`.
`order` permutes nudger keys across slots; `lens_offset` rotates the lens list so slot `s`
gets `lenses[(lens_offset + s) % len(lenses)]`. Every pass is a bijection of nudgers and a
bijection of lenses; consecutive passes use different orders/offsets.

Default arms: pass 0 identity+lens0, pass 1 reverse+lens2, pass 2 rotate:3+lens4, pass 3
reverse+lens6.

## Wave execution and barrier reduction

Reference loop (`run-demo` emulates it deterministically; the workflow uses real `agent()`
calls):

```
for pass p:
  pass_dry_bits = all bits set; seen_mask = 0
  for wave in waves(p):                # sequential in time
    results = parallel(slot cells in this wave)   # SIMD lanes
      skipped_mask if dry_mask has nudger bit
      else nudger worker -> {did_work, new_actions}
    barrier: order results by slot
      executed++; seen_mask |= bit(nudger_index)
      for actions: tried.append("[p{p} s{slot} {nudger}/{lens}] {action}"); clear bit
      record wave row: executed, skipped, wave_actions, tried_len_after
  barrier at pass end:
    pass_bits = pass_dry_bits & seen_mask
    dry_mask |= pass_bits                # mask quiet nudgers for later passes
    stop if new_actions <= 0 or dry_mask == full
```

The `reduce` CLI exposes one wave barrier as a pure function (`{"wave": {...}, "results":
[...]}` -> state), so callers can test the reduction without running agents.

## Dry-stop mask

- Bit `i` of `dry_mask` = nudger `i` (canonical config order) is masked.
- A cell whose nudger bit is set is returned as `status="skipped_mask"` and is **not** sent to
  an agent; it still occupies its slot in the trace.
- Bits only count for nudgers that actually ran this pass (`seen_mask`), so a partially
  executed pass cannot mask an unvisited nudger.
- Stop reasons: `dry_stop:no_new_actions` (pass yield <= `new_actions_per_pass`) and
  `dry_stop:all_masked` (every bit set).

## Reference demo (`demo/`)

Config `arm-simd-flat-default`: 4 passes x 8 slots x wave_size 4 = 32 cells (8 waves),
8 nudgers, 8 lenses. Deterministic simulated yield profile gives per-pass new actions
**6, 3, 1, 0**: pass 3 triggers `dry_stop:no_new_actions`. Totals: 18 executed + 14 skipped
by mask = 32 allocated cells; 10 barrier-reduced tried actions; final dry mask `11111111`.
Per-pass mask evolution: pass 0 `10010000` (pipeline-beats, profiler-tldr quiet), pass 1
adds hourly-wayfinder/five-blockers/social-registry, pass 2 adds self-poker/science-queue,
pass 3 adds oracle-f5.

## CLI

```
python3 -B -O -W error simd_cycle.py validate-config --config simd-cycle.config.json
python3 -B -O -W error simd_cycle.py plan --config simd-cycle.config.json
python3 -B -O -W error simd_cycle.py run-demo --config simd-cycle.config.json --out DIR
python3 -B -O -W error simd_cycle.py reduce --in WAVE.json
python3 -B -O -W error simd_cycle.py emit-workflow --config CFG --out workflow-template.js
python3 -B -O -W error simd_cycle.py --self-test
```

Validation failures print `{"ok": false, "error": ...}` and exit code 3 (fail closed).
`validate-config` prints the config sha256 used in every plan and receipt row.

## Using the workflow template

1. Edit `simd-cycle.config.json` (or generate your own) and run
   `simd_cycle.py emit-workflow --config CFG --out workflow.js`.
2. Save the emitted file as a workflow (or pass via Workflow `scriptPath`).
3. The script embeds CONFIG + CONFIG_SHA256, builds the plan in JS, then:
   `phase('Waves')` -> passes sequential -> waves sequential -> `parallel()` over wave cells
   (masked cells return `skipped_mask` without calling `agent()`) -> barrier reduction of
   `tried` and `dryMask` -> optional `dry_stop` -> `phase('Synthesis')` writes
   `SIMD-CYCLE-SUMMARY.md` under the work dir.

Each cell prompt carries the shared off-limits list, already-done list, the cell coordinate,
its nudger source/prompt, its lens target, and the barrier-reduced tried list snapshot.
Workers write only their own `p<pass>-s<slot>-<nudger>-<lens>.md` report.

## Guardrails

- Pure Python 3 stdlib, `python3 -B -O -W error`, zero `#` characters in code, zero bare
  asserts (explicit `check()`), DOT-05 clean outputs, no network, no paid calls, $0.
- Cells are bounded (`bounded_work_sec`); no Bus posts, no pushes, no live file edits are
  allowed by the embedded off-limits list.
- Deterministic: plan sha, trace, tried list and demo summary are byte-identical across runs.

## Caveats

- `run-demo` uses a deterministic simulated worker profile (`DEMO_PROFILE`) to exercise the
  barrier/dry-mask machinery; it does not call models or real nudger tools. The workflow
  template is the live path.
- `workflow-template.js` is generated text; it was syntax-reviewed but no JS runtime (node)
  was available inside the sandbox for an automated parse check.
- Dry-masking is per nudger, not per lens; the same nudger is skipped in all later lenses
  once quiet in a pass (`mask_dry_nudgers` can be set false to keep cycling it).
- The barrier stores real actions in `tried`; for very large cycles the snapshot passed to
  each cell is capped at the last 80 entries in the prompt (full list still in synthesis).
