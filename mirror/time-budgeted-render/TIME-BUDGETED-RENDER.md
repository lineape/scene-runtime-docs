# Time-Budgeted Render: inverting the Hourly Wayfinder budget from money to wall-clock

Status: design + stdlib implementation + self-tests (`measured` = self-test; proposed rules labelled). Cost: $0, no network, no paid calls.

## 1. The inversion

Money budgets answer "how much may this run spend?". A time budget answers "how much wall-clock may this run consume before it must return something useful?". For a local-first loop the second question matters more: local renders cost $0 but take 30-90 s each, and the hourly wayfinder competes for one renderer (`local:bulk` c=1) with forks and Warden.

| Money budget | Time budget (this pack) |
|---|---|
| `budget_usd` cap ($0 / $0.05 / $2) | `wall_budget_sec` cap (micro 30 s / standard 120 s / deep 600 s, or custom) |
| spend ledger guard | per-beat deadline + elapsed + est_sec; stopwatch receipts (`wall_ms`) |
| over-cap -> fail-closed | anytime early-stop: `truncated_at` last finished beat + `resume_pointer` for the next beat |
| pay for tokens | pay for time: priority queue by `value / est_sec`; skip beats that do not fit |
| cheaper call | shorter pipeline: precheck-first render skipping, prompt pruning, deterministic hoist, exact-prompt cache reuse |

## 2. Tiers

- `micro` = 30 s: required beats only plus cheap high-density optional beats. A full-scene render (~68 s cold) does not fit; the planner drops it with reason `budget` instead of overrunning.
- `standard` = 120 s: all seven default wayfinder beats fit (est 115 s) with ~5 s headroom.
- `deep` = 600 s: same beats plus room for science slices or multiple renders; headroom is returned in the plan so the caller can schedule follow-ups or a second render.

## 3. Beat model and priority queue

A beat is `{id, est_sec, value (0..1), required (bool), delta (bool, default true)}`.

1. Required beats always run (in input order). If required work alone exceeds the budget, the plan reports `over_budget_required_sec`; the runner still stops honestly when time is exhausted.
2. Optional beats with `delta=false` are dropped with reason `no_delta` when `skip_no_delta=true` (default): nothing changed since last hour means nothing to redo.
3. Remaining optional beats are sorted by worth density `value / est_sec` (descending, stable by input order) and admitted greedily while they fit the remaining budget; anything that does not fit is dropped with reason `budget` and recorded in the plan.

## 4. Anytime execution, truncation and resume

- Before each beat the runner reads `budget.remaining()`. If it is zero, the run stops with `status=truncated`, `verdict=ITERATE`, `truncated_at` = the last finished beat, and `resume` = `{next_index, next_beat, remaining_beats, completed, elapsed_sec, budget_left_sec}`.
- Each beat gets `deadline_sec = min(remaining, 1.5 * est_sec)`; the executor receives that deadline.
- Every beat record carries `est_sec`, `deadline_sec`, `elapsed_sec`, `wall_ms`, `est_error_sec`.
- A required beat whose gate fails stops the run fail-closed: `status=blocked`, `verdict=REVERT`, `blocked_beat`, no resume.
- The top-level receipt carries `wall_ms`, `tier`, `wall_budget_sec`, `elapsed_sec`, `truncated_at`, `resume_pointer` alongside the 17 base receipt fields.

## 5. Precheck-first render skipping

Deterministic prechecks run before any render call. The first failing precheck skips the render entirely and records `saved_est_sec` in the outcome. The render is also skipped (with explicit reason) when the remaining wall budget is zero or smaller than the render estimate. Nothing is rendered speculatively; a skipped render is a first-class result, not an error.

## 6. Exact-prompt cache note (evidence bound)

`local:bulk` caches **exact prompts only**: an identical repeat hit 708/713 prompt tokens, while a frozen 2-4 KB prefix with differing 3-line suffixes showed 0 cached tokens in the scene-kv-bootloader A/B (36 calls). Therefore:

- `exact_cache_key(prompt)` = SHA-256 of the exact prompt text. A repeated exact prompt may use `estimate_render_sec(..., warm_exact=True)` (5 percent of cold estimate, floor 1 s).
- No prefix-KV savings are claimed on `local:bulk`. A real shared-prefix KV test belongs on an engine with prefix caching (router / vLLM APC) and needs `cached_tokens` + `prefix_sha` logged before any KV claim.
- Calibration anchor: cold full-scene render 8192 max_tokens took 68.3 s for 4278 tokens at 62.6 tok/s; the default estimate uses `output_tokens / 62.6` plus a small prefill term.

## 7. Render pipeline optimisation

- **Precheck-first skipping** (section 5): deterministic checks (`hoist_deterministic_prechecks`) decide whether a render is needed at all.
- **Prompt pruning views** (`prune_prompt_views`): `DROP_POINTERS` removes pointer/path/arrow lines; `FOLD_INTENTS` folds intent lines to a count marker; `OMIT_NOTES` drops note lines. Evidence from the paid C2 pilot (handover scene, 2 missions): DROP_POINTERS cut prompt tokens 27.5 percent with 4/4 gates intact (PROMOTE candidate, n=2); FOLD_INTENTS -16 percent and OMIT_NOTES -8.6 percent at 4/4 gates (ITERATE). n=2 is a pilot: confirm on >=5 tasks before promoting a default view.
- **Deterministic hoist**: stable rules become pure Python (`hoist_deterministic_prechecks`), taking model work off the clock.
- **Schema floor**: full-scene render needs `max_tokens >= 8192` (4096 finished `length`); active-beat suffix renders fit 4096.

## 8. Time-PGO rubric

`time_pgo(base_wall_ms, cand_wall_ms, gates_base, gates_cand)`:

- Paired runs only; equal lengths; `n >= 5` (else REVERT `insufficient_n`).
- Gate loss = any pair where baseline gate passed and candidate failed. Any gate loss -> **REVERT**.
- Median wall saving >= 20 percent and paired two-sided exact sign test `p <= alpha` (default alpha 0.10: the smallest two-sided exact p at n=5 is 0.0625, so alpha 0.10 is the minimum sensible level at n=5; tighten with larger n) -> **PROMOTE**.
- Faster with zero gate loss but below threshold or not significant -> **ITERATE**.
- Slower or equal -> **REVERT**.
- Report fields: n, medians, savings_pct, gate_losses, sign counts, p_value, alpha, threshold, verdict, reason. For multi-arm screens apply a multiple-arm correction (e.g. Bonferroni alpha / arms) before claiming PROMOTE; pre-register the test in `PREREGISTRATION-TEMPLATE.json` before the first run.

## 9. Files

| file | role |
|---|---|
| `time_budgeted_render.py` | planner, budget/clock, anytime runner, precheck-first, pruning views, hoist helper, time_pgo, receipts, CLI (`--self-test`, `plan`, `score`, `prune`) |
| `PREREGISTRATION-TEMPLATE.json` | pre-registration scaffold for a time-PGO experiment |
| `pages/time-budgeted-render.md` | wiki page draft |
| `README.md` | pack usage |
| `VERIFY-REQUEST.json` | contract v3 verification claims |

## 10. Caveats

- Self-test evidence only (`measured` = 88/88 selftest, CLI smoke); the interleaved-hour wall saving of the full wayfinder is a hypothesis for the next measured cycle, not a result.
- Render time estimates are calibrated on local loopback `local:bulk`; router/Strata timings differ and need their own anchor.
- Time-PGO alpha at n=5 is weak by construction; use larger n or repeated hourly slices.
- Prompt pruning evidence is n=2 from a paid pilot; treat views as candidates pending replication.
