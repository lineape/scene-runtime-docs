# PGO PLAYBOOK — Profile-Guided Optimization for Scenes, Loops and Agent Teams (v2)

*v2 incorporates t2hq's Bus 2975 review edits: explicit HOLD definition; cache gate scoped to warm-prefix claims; pre-registered statistical test for n>=5 dial claims; per-experiment cumulative budget with max calls/time; held-out item-hash exclusion history.*

*General strategy for running PGO in this system. Grounded in the 2026-12-19..21 Downstairs R&D session (Strata `$0` loop, Scene-as-KV-Bootloader, hoist rules, golden eval, team PGO, independent attacks). Design/playbook only — it runs no new experiments.*

**Status labels used throughout:** `measured` (read-only verifiable from a sealed pack), `live-local` (ran at $0 on the loopback stack), `projected` (estimated, not re-measured), `open` (not yet tested), `synthetic` (authored fixture, not real held-out data).

---

## 1. What PGO means here

PGO = **Profile-Guided Optimization**: a controlled, pre-registered comparison of candidate *views* against a frozen baseline, scored on one primary objective plus non-negotiable gates, ending in an explicit **PROMOTE / ITERATE / REVERT** verdict with receipts.

A **view** can be:

- a prompt / scene prefix (full graph, pruned graph, folded graph, 3-line beat);
- a pipeline setting (chunk size, `max_tokens`, model/route, cache pinning);
- a scene graph itself (which nodes/edges/notes are kept, sampled, folded or omitted);
- a team or cycle structure (deputy roles, permission envelopes, hourly wayfinder beats);
- a document structure (wiki/playbook layout).

The loop is the same at every level: **target → pre-register → arms/baseline → frozen referee + blind judge → held-out data → bounded ledgered run → receipts → verdict → hoist what became deterministic**.

---

## 2. When to PGO — and when not to

**Do PGO when:**

1. A decision is *sampled* repeatedly and its model cost exceeds a deterministic alternative (the classic candidate: a rule the model keeps getting right).
2. A structural or parameter change to a pipeline, scene, prompt, team or schedule is claimed to improve quality, cost, speed or cache behavior.
3. A claim is about to leave the building (wiki page, public mirror, PR, report to Eli/upstream).
4. A new held-out wave, new model, new node class or new task family lands.
5. A previously hoisted rule needs a precision re-audit.

**Do NOT PGO when:**

1. The decision is a one-off or an emergency (use judgment; record the receipt).
2. The decision is already frozen by the operator or a settled-decisions registry (re-litigating frozen items wastes budget).
3. There is no measurable metric or no independent judge available yet — fix measurement first.
4. A deterministic `$0` check already passes the gate (PGO the model is then a regression).
5. The run would need more samples than the budget allows — an underpowered PGO is worse than none; write `ITERATE` or wait.

---

## 3. The eight-step loop

### Step 0 — Target, objective, gates

Name the target view, the baseline, the **one primary metric** (for example: next-beat contract compatibility, claim exact-match, accuracy on held-out items, token count, wall ms, cache-hit rate) and the **hard gates** that must never regress:

- red-control / fail-closed behavior 100%;
- correctness or contract compatibility noninferiority on held-out families;
- `DOT-05 = 0` on public/staged output;
- cost cap and ledger discipline (`cost_usd`, `cumulative_usd`);
- provenance intact on any rendered or folded artifact.

If a gate fails, the primary metric does not matter — the verdict is REVERT.

### Step 1 — Pre-register (BEFORE any call)

Write the hypotheses, arms, sample size, thresholds, judge and kill rules to a file **before** the first call; hash it and cite the hash in every receipt. No threshold may be moved after seeing data. Use `PREREGISTRATION-TEMPLATE.json`.

Session evidence for why:

- **C1 (graph prefix vs blind beat):** pre-register three arms at matched token/wall caps with a blind judge on held-out families — **A** blind 3-line beat prompt, **B** graph-prefix KV bootloader, **C** hand-written 10-line cheat/control. **B must beat both A and C** on compatibility and red-controls. Suggested thresholds: compatibility >= 95% (or a stated margin), red-control fail-closed 100%, cache hit >= 90% **for warm-prefix arms only** (cold / full-prefill arms are exempt from the cache gate or carry a separate metric), wall/tokens <= 0.8x, fail if the prefix leaks answers or an unseen family drops. Report per-miss reasons, not only aggregates.
- **C2 (prune / fold):** node-class ablation (guards and red-control nodes are **never** omitted). Promote only if **zero gate/compat loss AND >= 20% token+wall savings** on held-out missions; report the Pareto curve, not a single point.
- **C3 (hoist rules):** re-mine on held-out authors/templates/scenes; require precision >= 0.9 and >= 95% agreement with the judge; keep the DO_NOT_HOIST list.
- **C4 (fork vs inline):** same-task inline vs fork, n >= 5, counting **all** tokens and wall including staging and verification; promote only if fork total <= 0.8x inline at equal quality, with `cached_tokens` logged per fork.
- **C9 (dial tuning):** alternating n >= 5 renders per dial on >= 2 scenes, fixed seeds where possible; **pre-register the statistical test before the first render** — paired exact test or Wilcoxon signed-rank for small n, or bootstrap CI — and state the minimum detectable effect (MDE) plus any multiple-arm correction. n >= 5 without a pre-registered test spec is underpowered and cannot PROMOTE; promote only if the dial effect exceeds the noise floor (CI excludes zero) and replicates.

### Step 2 — Arms, baselines, controls

- The baseline must be the **best current** (strong, not a strawman).
- Include a **control/cheat arm** and, where possible, a no-op/random arm — they bound how much the real arm actually adds.
- **Matched caps**: same token ceilings, wall-time ceilings, input set and tool permissions across arms.
- **Randomize order**; run sequentially (c=1) so contention does not masquerade as an effect.
- Log per call: prompt/prefix sha, `cached_tokens`, `prompt_tokens`, `completion_tokens`, `finish_reason`, wall ms, queue ms, `cost_usd`.

### Step 3 — Frozen referee and blind judge

- The **referee** (scoring script, rubric, golden set) is frozen and hashed before the run and is untouched by any arm. Never tune the referee mid-run.
- The **judge is blind**: opaque IDs, randomized order, no expected labels in the prompt, no model anchoring across arms.
- Prefer an **independent** judge (a different model, a read-only verifier session, or a human custodian). **No self-grading.** Session lesson (C6): a projected, self-graded "1.0" was correctly REVERTed; the next measured cycle must be judged by an independent read-only verifier from immutable logs, include failure counts (lost messages, prompt blocks, single-writer violations, interventions), pre-register thresholds, and pass fault-injection (two writers, writes outside a desk).
- For code and documentation reviews use the **two-axis** skill: Standards findings and Spec findings separately (see `t1c-two-axis-code-review-skill-v1`).

### Step 4 — Held-out data

- Split train / dev / **holdout** before scoring; holdout is never tuned against.
- Make splits **group-clean** (no parent group, scene family, domain or topology crosses splits). Session example (QLoRA shakedown v4): `holdout_domain` = groups touching two unseen domains (250 rows, zero in train/val), `holdout_topology` = 20 of 134 signatures (15%, group-clean).
- Prefer **real, sanitized** items from the local corpus over authored fixtures; rotate subsets so the same item is not scored repeatedly.
- **Item-hash exclusion history across runs** (`data.item_hash_history`): keep a persistent record of scored item hashes per target view/metric; an item may not be re-scored in a later PGO or hourly-rotation round unless the pre-registration explicitly declares a repeat-reliability design. Group-clean splits alone do not prevent repeat-scoring leakage.
- **Synthetic inflation is the default assumption to test.** Session evidence (`live-local`, 2026-12-21):
  - 30-item synthetic calibration: agreement 29/30 = **96.7%**, AUC 1.0, 0/30 in the 0.30–0.70 UNKNOWN band — scores strongly polarized;
  - Track C real messy diffs (16 real sanitized diffs across 10 mutation kinds, 32 binary items): accuracy **20/32 = 62.5%**, Brier 0.301, 0.30–0.70 band holds only 6/32, the 0.70–0.90 bin is **37.5%** accurate (overconfident), `homonym_rename` and `duplicate_id` 0/2.
  - Lesson: any threshold or UNKNOWN band fitted on synthetic items must be re-mined on held-out real items before it gates anything.

### Step 5 — Run bounded and ledgered

- **$0 local first**: deterministic Python checks, then the local single-question D1 (`127.0.0.1:8088`, canonical dict schema: `questions` = non-empty object keyed by qid, each value an object such as `{"type":"noul","instructions":"..."}`; list-of-strings is invalid), then the local bulk loopback renderer (`127.0.0.1:8089`).
- Serialize heavy work: one heavy local job at a time, c=1 within a lane, bounded timeouts, STOP flag honored, no shell rm-with-relative-glob patterns (use stdlib tree removal or explicit absolute paths).
- **Every paid call is logged** with `cost_usd` and `cumulative_usd` in the append-only budget ledger before the next call; check the ledger tail before spending; hard stop at the cap; keep a small reserve rather than spend the last cents on a low-value call.
- Never read or echo provider credentials; paid routes go through the sanctioned wrapper, never inline on the Bus.
- The **budget cap is per experiment (cumulative across all arms and retries)** — not only an hourly allowance: the pre-registration states `budget.cap_usd`, `max_calls` and `max_wall_sec`, and the runner performs a **hard pre-call ledger check** before every paid call; hitting any of the three limits ends the run.

### Step 6 — Receipts and ledger

- One **17-field receipt** per run/call:

  `scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s, finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, total_tokens, state (cold/hot/warm), projection (bool), profile, queue_ms`

- Add per-experiment fields as needed: `wall_ms`, `cached_pct`, `finish_reason`, `measured` (bool), `judge_id`, `prereg_sha`, `arm`, `item_id`, `item_hash`, `budget_calls_used`, `budget_cap_hit` (none|cap_usd|max_calls|max_wall_sec).
- Ledgers are **append-only, hash-chained JSONL** (`prev_hash` per row) with a verify command and tamper detection; N=3 hysteresis ledgers persist across runs.
- A standard `$0` render from the loopback stack (n=1, `live-local`): valid 9-key JSON output, warm pinned prefix **1245/1250 cached (~99.6%)**, decode ~53–80 tok/s wall-inclusive, cold 0/1291 to warm 1286/1291; honest REVERT at `max_tokens=512` because `finish_reason=length`; render floor found at `max_tokens >= 4096` for a full render.
- Receipts are for **all** arms, including failures and killed runs; a missing receipt is a REVERT of process, not a silent skip.

### Step 7 — Verdict rules

| Verdict | When | Action |
|---|---|---|
| **PROMOTE** | ALL pre-registered thresholds met; every hard gate 100%; independent blind judge agrees; reproducible on repeat; held-out noninferior; n >= pre-registered n; **measured** (not projected, not self-graded); rollback defined | Adopt the view; record rollback; write the receipt pointer; schedule a re-audit |
| **ITERATE** | Mixed or underpowered result, noisy CI, missing data, partial gate coverage, or **HOLD** (unknown-band / unresolved uncertainty) | Do NOT ship; refine hypothesis/arms; new pre-registration for the next round; HOLD adds a mandatory escalation item |
| **REVERT** | Any threshold fail; any red-control escape; prefix leak; provenance loss; cost blowout; projected/self-graded only; non-reproducible | Revert to baseline; append a NO entry to the list of no's; retry needs a new pre-registration |

- **HOLD is not a fourth verdict**: an "unknown band" or unresolved-uncertainty outcome is recorded as **ITERATE + a mandatory escalation item** (owner, question, deadline) — never ambiguous, never a raw HOLD label, and never REVERT on uncertainty alone (a REVERT on uncertainty biases toward doing nothing).
- Every report keeps **measured vs projected** labels explicit, plus caveats (n, one model, one run, synthetic vs live-local).

### Step 8 — Hoist stable edges to deterministic `$0` Python

The point of sampling is to make the model's job smaller. Hoist a sampled edge/rule into deterministic Python when:

1. It agrees with the independent judge on **>= 95%** of >= N held-out cases (pre-register N; a minimum of 30 real items is a sensible default);
2. Precision **>= 0.9** on the held-out set, with zero gate/compat loss;
3. The deterministic rule reproduces the same gate decisions (including red-control fail-closed) as the sampled path.

Until then the edge stays in **KEEP_AS_CHECK** or **DO_NOT_HOIST_YET**. Session status (`synthetic`, n=12): 38 HOIST candidates (ct-01/02/03/07 cross-lint edges, 9 scene-mark error-code pre-render gates, 2 structural fields, 23 calibration templates), 7 KEEP_AS_CHECK, 6 DO_NOT_HOIST_YET — these are **hypotheses** until re-mined on the real held-out suite. Re-audit hoisted rules periodically (hourly rotation is a good cadence); demote on drift or counterexample.

---

## 4. Budgets and ledger discipline

| Scope | Default cap | Notes |
|---|---|---|
| Local deterministic + D1 single-question + loopback render | `$0` | local-first; canonical 1-question dict schema; serialize heavy jobs |
| Hourly wizard / wayfinder run | `$0.05` per run (operator grant) | ledger every paid call; hard stop at cap; skip render when busy |
| One-off paid panel / experiment | explicit operator grant (e.g. `$2`, second `$2` released only after results) | pre-register; ledger every call; reserve preferred over low-value call |
| Paid ladder rungs | explicit operator approval per rung | frozen unless released |
| Hard total | operator cap | reconcile ledger tail before and after every run |

Every experiment states a **per-experiment cumulative** cap (`budget.cap_usd`, `max_calls`, `max_wall_sec`) in addition to any hourly allowance; the cap counts all arms and retries combined, and a hard pre-call ledger check runs before every paid call (not only a post-hoc hourly sum).

Ledger rules: append-only JSONL; every row carries `cost_usd` and `cumulative_usd`; reconcile row counts and cumulative totals after runs; a mismatch is an incident; never read or echo provider credentials; paid routes only through the sanctioned wrapper.

---

## 5. Standard pre-registration template

Use `PREREGISTRATION-TEMPLATE.json` in this pack. Minimum fields:

- `experiment_id`, `date_utc`, `target_view`, `baseline`
- `primary_metric` (name + formula), `secondary_metrics`, `hard_gates`
- `arms` (id, description, cost/cap class; include control/cheat arm)
- `sample_size` (n per arm), `statistical_test` (for n>=5 dial/effect claims: paired exact/Wilcoxon or bootstrap CI + MDE + multiple-arm correction), `data` (source, split, held-out definition, group-clean rule, `item_hash_history` exclusion across runs)
- `judge` (independent judge identity, blindness rules, randomization), `referee` (frozen sha)
- `thresholds` (numeric, pass/fail; cache gate scoped to warm-prefix claims only), `hold_rule` (HOLD = ITERATE + mandatory escalation item; never ambiguous), `kill_rules`, `budget` (`cap_usd` cumulative per experiment, `max_calls`, `max_wall_sec`, `pre_call_ledger_check: true`), `ledger_path`
- `rollback`, `reaudit_cadence`
- `prereg_sha256` (filled after hashing the file before the first call)

---

## 6. Failure-mode checklist (audit every PGO against this)

1. **Warm-prefix miss / cache assumption untested** — a live router window can be all-cold (seen: chat cache hit 2.77%); a loopback n=1 warm hit (99.6%) does not prove router or fork cache. Always log `cached_tokens` and `prefix_sha` per call; fail the economics claim if hit < 90%; the >= 90% cache gate applies only to warm-prefix claims — cold/full-prefill arms are exempt or carry a separate metric.
2. **Synthetic inflation** — authored fixtures overstate performance (96.7% synthetic vs 62.5% real). Always include real held-out items.
3. **Self-graded PGO** — the author scoring their own work; no PROMOTE on self-graded or projected numbers.
4. **Small n / one-shot noise** — n=1 renders vary at temp 0 (risk notes differed); dial effects need n >= 5 alternating runs above noise **and a pre-registered statistical test** (paired exact/Wilcoxon or bootstrap CI + MDE + multiple-arm correction); n=5 with no test spec is underpowered.
5. **Goodhart / collapse** — optimizing a proxy while the gate erodes; keep a frozen referee, held-out missions, monotone red-control gates; never prune guard/fail-closed nodes.
6. **Provenance loss when folding** — folded views/wiki claims must carry status labels (`measured|projected|open|synthetic`) and link source scene + beat + sha + generation rule; the wiki is derived, never authority; CI/diff fails on stale or missing provenance.
7. **Answer leak in the prefix** — if the graph prefix contains expected outcomes, the win is fake; add adversarial leak probes; fail on leak.
8. **Contamination / referee drift** — holdout rows used during tuning, groups spanning splits, repeat-scoring of the same item across runs, or the referee tweaked mid-run; hash the referee, enforce group-clean splits, and keep an item-hash exclusion history across runs.
9. **Budget creep** — retries or extra arms silently consuming the cap; the cap is cumulative per experiment with `max_calls` and `max_wall_sec`, checked against the ledger before every paid call (not just an hourly sum) and enforced by hard stop.
10. **Stale-state / time-of-day drift** — hour-of-day effects, load windows, model or route changes; rotate and timestamp; compare like hours.
11. **Wrong objective** — optimizing token count while compatibility silently drops; every run has one primary metric and explicit gates.
12. **Writer / state conflicts** — concurrent writers corrupt receipts or state; single-writer discipline, locks, one heavy job at a time.
13. **Tooling false confidence** — strict scanners can skip binaries or large files; read-only verifiers cannot recompute bytes; require an independent recompute of checksums and self-tests, reject unmanifested or post-seal files, and run tamper tests that must fail closed.
14. **Alert fatigue / noise** — delta-first reporting, silent no-op when nothing changed; escalate only anomalies or blocked gates.
15. **Polarized calibration / meaningless UNKNOWN band** — on strongly bimodal scores an abstention band can record 0 abstains and catch 0 errors; report per-bin accuracy and the overconfidence bin, not only overall accuracy.

---

## 7. Worked examples from 2026-12-21 (evidence map)

| Result | Status | Evidence pointer |
|---|---|---|
| First full `$0` loop PASS/PROMOTE; honest REVERT on `finish=length` at 512 | live-local | `t1c-local-loop-first-run-v1` (MANIFEST `3e1eea52`) |
| Warm pinned prefix 1245/1250 cached; cold 0/1291 to warm 1286/1291 | live-local | `t1c-zero-dollar-render-v1` (MANIFEST `d5a52259`) |
| Render floor `max_tokens >= 4096` (1024/2048 hit length) | live-local | `t1c-deputy-ops-scene-v1` |
| D1-2b synthetic 29/30 (96.7%, AUC 1.0, 0/30 abstain) | live-local | `t1c-d1-calibration-v1` (MANIFEST `f99172d2` / v2) |
| D1-2b real messy diffs 20/32 = 62.5%, Brier 0.301, 0.70–0.90 bin 37.5% | live-local | `t1c-track-c-real-diff-suite-v1` (MANIFEST `c44c8467`) |
| 38 HOIST candidates / 7 KEEP / 6 DO_NOT_HOIST_YET; templates 34/34 | synthetic | `t1c-hoist-rules-v1` (MANIFEST `6a17d13c`, re-sealed v2) |
| Frozen Top-12 golden eval rubric (PROMOTE iff overall >= 0.95, min source mean >= 0.90, hard gate 100%, zero missing) | measured/offline | `t1c-golden-eval-top12-v1` (MANIFEST `e70e39c2`) |
| Continuous loop 3 PASS / 2 REVERT on 5 scenes in 82 s, ledger verified | live-local | `t1c-local-loop-continuous-v1` (MANIFEST `37f0addb`) |
| Team PGO iter-1 measured 0.646 ITERATE; iter-2 projected 0.885 (not promoted) | measured/projected | `t1c-team-pgo-v1` (MANIFEST `b8e00501`) |
| Deputy-role PGO iter-1 0.1366 REVERT (dontAsk held 6/7 sends) -> iter-2 0.9187 -> iter-3 1.0 projected | measured/projected | `t1c-deputy-rel-pgo-scene-v1` (MANIFEST `42bec9d5`) |
| PACK-05 spigot v1.2 loopback 34/34 checks, loopback only, revoke-all verified | live-local | `t1c-pack05-spigot-loopback-activation-v1` (MANIFEST `1cfd39db`) |
| Seal contract v3: VERIFY-REQUEST required, zero bytecode in packs | measured | `t1c-seal-contract-v3` (MANIFEST `bea92747`) |

---

## 8. One-screen checklist before any PGO

1. Target view, baseline, primary metric, hard gates written down.
2. Pre-registration file written and hashed before the first call (arms incl. control, n, thresholds, judge, kill rules, rollback).
3. Held-out set is real where possible, group-clean, never tuned on.
4. Referee frozen + hashed; judge blind and independent; opaque IDs.
5. Local `$0` first; heavy jobs serialized; paid cap and ledger tail checked.
6. Every call/arm receipted (17 fields + measured flag); failures receipted too.
7. Verdict by the table in Step 7; `measured` only; HOLD recorded as ITERATE + mandatory escalation item; labels + caveats explicit.
8. Hoist only what clears the Step 8 bar; keep DO_NOT_HOIST until re-mined on real held-out data; schedule re-audit.
9. If a cache gate is used, it applies only to warm-prefix claims (cold/full-prefill arms exempt or separate metric); n>=5 dial claims carry a pre-registered statistical test; per-experiment cumulative budget + max calls/time set; item-hash exclusion history checked.
9. Record the result in the ledger and list of no's; report pointer + sha + <=5 bullets.
