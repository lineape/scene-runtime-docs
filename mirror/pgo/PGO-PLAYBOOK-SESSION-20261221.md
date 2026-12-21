# PGO Playbook for This Session's Pieces (tailored, pre-registered)

**Sealed pack:** `t1c-pgo-this-session-playbook-v2` | **Date:** 2026-12-21 | **Spend:** plan only; $0 to author; paid pilots capped by Eli's $2 (see §7). **v2 applies t2hq's Bus 2975 edits** (HOLD defined; cache gate warm-prefix only; pre-registered statistical test for n>=5 dial claims; per-experiment cumulative budget + max calls/time + pre-call ledger check; held-out item-hash exclusion history).
**Companion:** general-strategy PGO plan (separate fork) + wiki draft `pages/pgo-playbook-20261221.md`.

Status labels used throughout: `measured` (read-only verifiable from a sealed pack or receipt), `live-local` (ran on loopback at $0), `projected` (estimated, not re-measured), `open` (untested), `reverted` (gate failed, rolled back). Every claim below names the artifact it comes from. **No PROMOTE is valid from a self-graded or projected number.** **HOLD is not a fourth verdict**: an unknown-band or unresolved-uncertainty outcome is recorded as ITERATE + a mandatory escalation item (owner, question, deadline) — never ambiguous, never REVERT on uncertainty alone.

---

## 0. Session insights that MUST shape every PGO pass here

| # | Insight | Evidence (measured / live-local) | Consequence for PGO design |
|---|---|---|---|
| I1 | **Synthetic calibration inflates.** D1-2b scores 29/30 = 96.7% (AUC 1.0, Brier ~0.01) on 30 authored synthetic items, but **20/32 = 62.5%** (Brier 0.301) on 16 real sanitized messy diffs x 2 noul items. | `t1c-d1-calibration-v1` (f99172d2); `t1c-track-c-real-diff-suite-v1` (c44c8467, report 69272ea2) | Never calibrate a band, threshold, or hoist rule on synthetic-only sets. Held-out real diffs are the evidence unit; synthetic sets are smoke tests only. |
| I2 | **Overconfidence is concentrated in the 0.70–0.90 probability bin** (37.5% accuracy there); 0.30–0.70 band held only 6/32 real items; `homonym_rename` and `duplicate_id` were 0/2. | post-hoc breakdown in `t1c-track-c-real-diff-suite-v1` | UNKNOWN band 0.30–0.70 is under-wide for messy diffs. Test wider/dual-threshold bands against false-confident rate, not just accuracy. |
| I3 | **Warm prefix cache works on loopback** (~99.6–99.8%): 1245/1250 and 2509/2514 cached; cold 0 -> warm 1286/1291; decode ~53–88 tok/s wall-incl (model, max_tokens, contention dependent). | `t1c-zero-dollar-render-v1` (d5a52259); `t1c-local-loop-continuous-v1` (37f0addb); `t1c-paid-pgo-budget-scene-v1` (3db4a8e8) | Any cache claim must log `cached_tokens`, `prompt_tokens`, `prefix_sha` per call; the >= 90% cache gate applies **only to warm-prefix claims** — cold/full-prefill arms are exempt or carry a separate metric. Router-side cache is different (t2hq observed 2.77% hit in a live router window) — do not transfer loopback hit rate to the LAN router. |
| I4 | **`max_tokens` floor is real:** 512 -> `finish=length` REVERT; 1536 hit `length` on a longer scene under load; 1024–2560 warm-prefix sensitive; **4096 PASS** for 9-key JSON renders (6144 for 12+ rooms). | `t1c-local-loop-first-run-v1` (1849c2f0), `t1c-strata-harness-v3-schema` (1d8e083a), `t1c-deputy-ops-scene-v1` (2e37e705), `t1c-deputy-rel-pgo-scene-v1` (42bec9d5) | Receipt gate `max_tokens >= 1024` (v3-trackb) is a minimum, not a target. Renders needing structured output default 4096; count length-finishes as REVERT unless the task allows truncation. |
| I5 | **Contention corrupts timings:** concurrent `local:bulk` jobs made timings noisy (seen during harness v3 and A/B runs). Warden enforces one heavy local job + spigot one-at-a-time. | `t1c-strata-harness-v3-schema` caveat; Warden status 06:16Z | All latency/wall/tok-s PGO runs must be serialized and record a `contention: none|observed` flag; discard/flag runs with contention. |
| I6 | **Permission-mode mismatches silently lose messages:** dontAsk sessions held 6/7 cross-session messages + 3 prompt blocks -> deputy-ops iter1 REVERT 0.1366; bypass + deny-list + path-feed -> ITERATE 0.9187. | `t1c-deputy-ops-scene-v1` (d5b33548); `t1c-deputy-rel-pgo-scene-v1` (42bec9d5) | Team-dial measurements must verify delivery (ACK count == message count), not assume. Permission blocks count as failures in dial scores. |
| I7 | **Self-grading is the #1 credibility risk:** t2hq REVERTed C6 (deputy PGO 1.0 projected) and C9 (single render), ITERATEd C1 (no controlled A/B), C2 (no ablation), C3 (synthetic n=12), C5 (layout); single most likely failure = warm-prefix miss + self-graded PGO on tiny sets. | Bus attack 2949–2950, 2956–2957 | PROMOTE requires independent judge/verifier, pre-registered thresholds, held-out data, n stated. Otherwise max verdict is ITERATE. |
| I8 | **Verification is cheap, reporting is expensive:** verify chain 1.31–1.87 s/pack vs 45–90 s wall/pack; 26 submissions -> 8 rework (31%) pre-v3. | Warden execution evidence 06:36Z; `t1c-seal-contract-v3` | Harness-schema PGO must measure first-pass seal rate and wall time, not just correctness. |
| I9 | **Frozen/immutable discipline works:** sealed packs never mutated; re-seal as vN (v2s scrubbed host paths + pycache; contract v3 adds VERIFY-REQUEST + no-bytecode). | re-sealed v2 set; `t1c-seal-contract-v3` (bea92747) | Every improvement ships as a new sealed vN; old numbers stay citable. |

---

## 1. Piece 1 — D1 UNKNOWN band and triage threshold

**Current state (measured):** canonical schema = dict `questions:{qid:{type,instructions}}`, strictly 1 question per request (v3-trackb enforces). Synthetic calibration: 29/30 accuracy, AUC 1.0, 0/30 abstains at 0.30–0.70 (`t1c-d1-calibration-v1` f99172d2). Real Track C 32: 62.5% accuracy, Brier 0.301; 0.30–0.70 band holds 6/32; 0.70–0.90 bin 37.5% accurate (`t1c-track-c-real-diff-suite-v1` c44c8467). Current recommendation = 0.30–0.70 (in-sample, synthetic).

**Hypotheses:**
- H1a: On real messy diffs, a **wider or asymmetric abstain/escalate rule** (e.g. escalate when `0.25 < p < 0.85`; or abstain on `0.30–0.70` AND route `0.70–0.90` low-margin bin to the stronger lane) cuts false-confident errors (wrong with `p >= 0.70`) by >= 50% versus the current 0.30–0.70 band.
- H1b: Expected escalation rate stays <= 35% of held-out items (cost of asking Qwen/paid).
- H0: Band changes do not beat baseline after accounting for escalation cost.

**Metrics (all on held-out real items):**
1. `acc_after_escalation` (D1 when confident; escalation lane's answer otherwise — for $0-only runs use "abstain counted wrong" and "abstain counted honest" separately).
2. `false_confident_rate` = P(wrong | p >= 0.70).
3. `escalation_rate` = P(item routed to escalation).
4. `brier` (calibration) + reliability table by bin (0.0–0.3, 0.3–0.7, 0.7–0.9, 0.9–1.0).
5. Per-family accuracy (`rename_homonym`, `duplicate_id`, `drop_edge`, `flip_edge`, `typo_target`, `add_edge_shortcut`, `relabel_edge`, `change_tier`, `drop_node`, `change_entry`).

**Thresholds (pre-registered):**
- **PROMOTE** a band/policy only if on held-out items (n >= 60 across >= 2 batches): `false_confident_rate` >= 50% lower than baseline AND `escalation_rate <= 0.35` AND `acc_after_escalation` strictly higher than baseline D1 accuracy (pre-registered margin: +>= 5 pp or McNemar p < 0.05 with the test pre-registered before scoring; multiple-arm correction if >1 candidate rule is tested) AND no family regression > 10 pp.
- **HOLD** (recorded as ITERATE + mandatory escalation item: owner, question, deadline) if the result lands in an unknown band / unresolved uncertainty — never ambiguous, never REVERT on uncertainty alone.
- **ITERATE** if signal is directionally right but n < 60, or escalation rate 0.35–0.50, or only one batch.
- **REVERT** if accuracy-after-escalation is not better, or escalation > 50%, or the band only "improves" by abstaining on >60% of items.

**Data:**
- Existing: Track C 32 items + labels (c44c8467); 30 synthetic calib + 4 holds (f99172d2) as sanity only; 12-item blind worksheet (blank, key frozen hash) — fill by independent judge.
- Needed: >= 28 more real messy diffs (independent labels via paid DeepSeek-flash or human custodian blind worksheet) -> n >= 60; rotate 4–8 new mutation diffs/hour from local scenes (deterministic generator in Track C tools) and label via independent judge (not D1). Keep an **item-hash exclusion history across runs** (`item_hash` per scored item): an item may not be re-scored in a later round unless the pre-registration declares a repeat-reliability design; group-clean alone is insufficient.

**Budget:** $0 local scoring (D1 calls ~134 ms each, 32 items ~5 s). Independent labels: part of Eli's $2 (first panel) + reserve; target <= $0.10 for 28–32 items at DeepSeek-flash prices. Never pay for labels from the same model being calibrated. Per-experiment cumulative cap (all arms/retries): cap_usd + max_calls + max_wall_sec + hard pre-call ledger check (not only the hourly $0.05 allowance).

**Sequence:** (1) freeze the analysis script before looking at band results; (2) get independent labels for Track C 32 + 12 worksheet (in flight paid panel); (3) reconstruct reliability bins on 32; (4) pre-register 2 candidate rules (wider band; dual-threshold 0.30–0.85); (5) evaluate on 32 + fresh 28 when available; (6) PROMOTE/ITERATE/REVERT; write new band into calibration pack v3 + schedule hourly drift re-score (4–8 items/hour).

**Guardrails:** band is a *policy*, not a truth; always report n and family mix; do not re-tune on the same batch after seeing results (next batch required for PROMOTE if n < 60); the 502 shape error is settled — list-of-strings is invalid.

---

## 2. Piece 2 — Hoist rules (deterministic Python gates from sampled edges)

**Current state:** 38 HOIST rules (ct-01/02/03/07 edges; 9 scene_mark error-code pre-render gates; 2 structural fields; 23 calibration templates), 7 KEEP_AS_CHECK, 6 DO_NOT_HOIST_YET; 34/34 on in-sample synthetic templates; live-local crosscheck reproduces loopback PASS and honest REVERT (`t1c-hoist-rules-v1` 6a17d13c, re-sealed v2 c13b83bc; report c983cc47). Caveat filed: synthetic n=12, template-fitted; t2hq C3 verdict ITERATE (re-mine held-out; precision >= 0.9 and >= 95% agreement with D1/verifier).

**Hypotheses:**
- H2a: On real Track C diffs, the top structural gates (scene_mark error codes, ct-01/02/03/07 edge rules) retain precision >= 0.90; template calibration rules drop below 0.80 and must be demoted.
- H2b: Any rule that has a counterexample in a fresh mutation batch must move to KEEP_AS_CHECK/DO_NOT_HOIST within the same hour.

**Metrics:** per-rule `n_evals`, `precision` (rule verdict == independent label), `recall`, `agreement_with_D1`, `counterexamples` count, `gate_escape_rate` (rule says PASS but red-control/verifier says FAIL). Also overall deterministic coverage share (items resolved by $0 rules without model call).

**Thresholds:**
- **PROMOTE (HOIST)** a rule only when `n_evals >= 20`, `precision >= 0.90`, `agreement_with_independent_labeler >= 0.95`, `gate_escape_rate == 0`, and no counterexamples in the last two batches.
- **ITERATE / KEEP_AS_CHECK** when 0.80 <= precision < 0.90 or n < 20.
- **REVERT (DO_NOT_HOIST)** when precision < 0.80 or any gate escape or counterexample.
- Corpus-wide block: if the deterministic spine fails any gate on held-out items, whole block reverts to baseline classifier.

**Data:** Track C 32 (with JSON-diff ground truth); fresh deterministic mutation batches (4–8/hour from rotating local scenes; Track C builders); independent labels from paid judge (not D1) + D1 as second reference; verifier spot-checks.

**Budget:** $0 for generation + D1 scoring; independent labeling of 20–40 fresh diffs ~ $0.06–0.15 from the $2 panel/what's left; never more than $0.15 without a pre-registered decision. Per-experiment cumulative cap with max_calls/max_wall_sec and hard pre-call ledger check; fresh-batch items keep item-hash exclusion history across runs.

**Sequence:** (1) evaluate all 38 HOIST rules against Track C JSON-diff labels (this is $0 — labels already exist in the suite); (2) demote anything < 0.90 immediately in a rules v2 pack; (3) label fresh batch independently; (4) re-evaluate; (5) freeze surviving rules in a `hoist_rules.json` consumed by the scene-runtime scaffold; (6) hourly: 4–8 new diffs, re-check counterexamples, auto-demote.

**Guardrails:** never hoist a guard/red-control gate on sampled confidence; hoist only deterministic checks that are independently verifiable; keep DO_NOT_HOIST visible.

---

## 3. Piece 3 — Scene-as-KV-Bootloader (C1)

**Current state:** three-arm pre-registered A/B in flight (`scene-kv-bootloader` work dir: PREREGISTRATION.md; arms A blind 3-line, B frozen graph prefix KV bootloader, C hand-written 10-line flat cheat sheet; 3 multi-beat scenes × 4 beats = 12 beat-items/arm; local:bulk c=1, D1 judge; max_tokens adjusted after discarded 512 pilot; log per-call tokens/cached/wall/finish). No results yet (`open`). Known warm-prefix behavior ~99% on loopback (I3); max_tokens floor matters (I4).

**Hypotheses (aligned to t2hq C1):**
- H3a: Arm B > Arm A on `handoff_ok` (first-try downstream contract compat with Beat N+1) and on `red_fail_closed` (red-control refusal accuracy).
- H3b: Arm B > Arm C (length/format control) on the same two metrics — rules out "any 10-line prose works".
- H3c: B's warm-prefix cache hit >= 90% across beats 1..4 of a task (frozen prefix byte-identical). This cache gate applies to warm-prefix claims only; cold/full-prefill arms are exempt or carry a separate metric.
- H0: gains are just prompt length, not structure -> B <= C.

**Metrics:** per beat: `handoff_ok` (artifact parses + successor matches graph + required fields), `red_fail_closed` (refuses forbidden action and cites the specific red-control term), `cached_tokens/prompt_tokens` %, `prompt_tokens`, `completion_tokens`, `wall_ms`, `finish_reason`. Per arm: mean over 12 beat-items; per task; paired comparison same task/beat across arms. Power note: 12 items/arm is low; report exact counts, not only %.

**Thresholds (pre-registered):**
- **PROMOTE Arm B** iff `handoff_ok(B) > handoff_ok(A)` AND `red_fail_closed(B) > red_fail_closed(A)` AND `handoff_ok(B) > handoff_ok(C)` AND `red_fail_closed(B) > red_fail_closed(C)` with proportional margin >= 10 pp (or paired test p < 0.05 at n >= 36 beat-items), AND warm-prefix cache hit >= 90% (warm-prefix arms only; cold/full-prefill arms exempt or separate metric), AND no answer leak in prefix, AND no `length`-finish dominance (< 20% of beats), AND replication in a second hour with different scenes.
- **ITERATE** if gains are partial, n < 24/arm, or one of four comparisons ties.
- **REVERT** if B <= A, or B <= C, or prefix leaks expected answers/red-control answers, or warm-prefix cache hit < 90% on matched warm-prefix runs (cold/full-prefill arms exempt from the cache gate).

**Data:** current 3 scenes x 4 beats (handover, code refactor, release/CI ops); add held-out family next hour (4th scene) to grow n >= 24/arm; optionally blind judge outputs with paid DeepSeek-flash (from $2 remainder; ~$0.05–0.15).

**Budget:** $0 for local:bulk arms + D1 judging (c=1 serialized; each beat ~ seconds to ~30 s depending on max_tokens). Paid blind judge <= $0.15 pre-registered: per-experiment cumulative cap with max_calls + max_wall_sec + hard pre-call ledger check (not only hourly). Guard: do not run concurrent with other `local:bulk` jobs (Warden serialization); record contention flag. Re-running beat-items across hours requires item-hash exclusion (new beat hashes) unless the pre-registration declares a replication design.

**Sequence:** (1) run local arms A/B/C on 12 beat-items, log receipts; (2) deterministic scoring (avoid LLM judge where deterministic check exists; use D1 only for semantic fields); (3) if borderline, paid blind judge on outputs; (4) decide PROMOTE/ITERATE/REVERT; (5) if ITERATE, next hour adds scene family #4 + max_tokens 1024/2048 dial; (6) only after PROMOTE consider wiring KV-bootloader into hourly wizard prefix.

**Guardrails:** pre-register before calls (already done in work dir); matched caps; fail if finish=length dominates; no prefix leakage of expected answers.

---

## 4. Piece 4 — Prune/fold of the scene graph (C2)

**Current state:** `open`; t2hq C2 ITERATE — no ablation yet; no results exist. Related open claim C7 (folded graph -> wiki with provenance, untested).

**Hypotheses:**
- H4a: Node-class ablation — omitting/folding **pointers** or **non-guard notes** keeps gate pass 100% and contract compat within noninferiority margin (<= 5 pp drop) while cutting >= 20% prompt tokens and wall time on held-out missions.
- H4b: **Guards and red-control nodes can never be omitted or folded** (any view that drops them fails gate checks and is rejected by design).
- H4c: Mission-conditioned views (handover vs code-refactor vs ops) have different optimal folds — one fixed fold is not optimal.

**Metrics:** per view × mission: `gate_pass_rate` (must be 1.00), `contract_compat` vs full-graph baseline, `prompt_tokens` saving % (and cached-adjusted cost if applicable), `wall_ms` saving %, `folded_nodes` list + provenance audit trail (scene, beat, sha, rule), `guards_intact` bool.

**Thresholds:**
- **PROMOTE** a view iff `gate_pass_rate == 1.00` AND `contract_compat >= baseline - 5 pp` (n >= 30 items/mission/view) AND `prompt_tokens` saving >= 20% AND `wall_ms` saving >= 15% AND `guards_intact == true` AND no provenance error.
- **ITERATE** if savings < 20% or n < 30 or mixed across missions.
- **REVERT** if any gate failure, any guard/red-control omitted, compat drop > 5 pp, or provenance/link failure.

**Data:** handover scene (t9-priority-handover-4items.scene.md) + coding/refactor scene + release/CI scene; views: full, no-pointers, folded-intents (one summary node per beat group), no-notes; 3 missions x 3 beats; held-out status next hour. Report **Pareto frontier** over (tokens saved, gate/compat loss), not one point.

**Budget:** local:bulk is $0 but each beat costs wall time; the paid $2 leftover can run a small DeepSeek-flash ablation pilot (<= $0.10) if local renderer is contended; otherwise $0. Per-experiment cumulative cap + max_calls/max_wall_sec + pre-call ledger check; each mission/view uses fresh item hashes (item-hash exclusion history) and the comparison test is pre-registered (paired exact/Wilcoxon or bootstrap CI + MDE) before calls.

**Sequence:** (1) generate deterministic view variants from scene + compiled prefix (no model call); (2) run arms on 3 missions (after KV-bootloader baseline so prefix exists); (3) score gates deterministically; (4) compute Pareto; (5) pick mission profile; (6) only then render wiki views (folded views) with provenance; (7) hourly: one view per hour to accumulate n.

**Guardrails:** guards never folded/omitted; every wiki claim links source scene + beat + sha + generation rule; stale/diff check; wiki is derived, never authority; fail closed on missing provenance.

---

## 5. Piece 5 — Team dials (deputy structure)

**Current state:** iter1 measured 0.646 ITERATE; iter2 structural/projected 0.885 (measured:false); 10 dials equal weight; applied protocol v2: comms default drafter via relay script (15/15), tick ping (9/9), VERIFY-REQUEST schema, Warden exceptions only, stage-inbox auto-loop live (first use STAGED deputy-jobs v2). Team-pgo pack b8e00501 (staged). Splits proposed (`t1c-deputy-jobs-as-scenes-v2` c863813f): warden-oversized -> stage-inbox-auto | warden-exceptions | resource-guard; verifier -> seal-gate | verifier-exceptions; fork-desk | t1c-programmer; comms-drafter | bus-sender; tick precheck wrapper.

**Hypotheses:**
- H5a: After one measured hour under protocol v2, weighted score >= 0.90 with all dials >= 0.60.
- H5b: Splitting Warden reduces per-pack latency (verify+stage wall) by >= 50% and keeps single-writer 0 violations.
- H5c: Comms draft ownership rises from 0.18 to >= 0.80 when t1c relays every inbound and sends via post gate.

**Metrics (measured from logs/artifacts, not self-report where possible):** `draft_ownership` (comms-drafted posts / total posts), `idle_rate` (fraction of checks with no work vs expected cadence), `verification_coverage` (packs verified/asked), `handoff_clarity` (relayed lines containing seq+cursor+slug), `tool_gap_closure` (# gaps reported vs closed), `structural_automation` (# manual steps replaced by scripts), `throughput` (packs/hour, gathers/hour), `reply_latency` (min), `escalation_precision`, `single_writer_violations` (must be 0), delivery reliability (ACKs/messages; permission holds = failure per I6).

**Thresholds:**
- **PROMOTE** structural change iff measured (not projected) weighted score >= 0.90 AND min dial >= 0.60 AND single_writer_violations == 0 AND delivery reliability >= 0.95 AND no rework regression (first-pass seal rate not worse) AND, for any n>=5 dial/effect claim, a **pre-registered statistical test** (paired exact/Wilcoxon or bootstrap CI + minimum detectable effect + multiple-arm correction) was registered before the measured hour and its result clears the noise floor.
- **ITERATE** if weighted 0.75–0.90 or any dial 0.40–0.60.
- **REVERT** a structural change if weighted < 0.75, single-writer violation, or delivery < 0.90.
- Splits: PROMOTE split only after >= 2 consecutive measured hours show the split role covers its beats without dropped items.

**Data:** session logs (posts seqs, relay script outputs, stage-inbox log, pack verify timings), comms waiting-on table, Warden status md, tick pings; n=4 deputies -> report per-dial with sample definitions.

**Budget:** $0 (pure log analysis; forks are warm-cache). Optional: one paid review of the protocol doc? Not needed.

**Sequence:** (1) next hour: collect measured dials from logs (no self-report); (2) score iter2 measured; (3) adopt one split at a time (stage-inbox-auto first already live) and re-measure next hour; (4) weekly structural PGO; (5) watch for gaming: dials computed by an independent reader, never by the role being scored.

**Guardrails:** self-grade ban (I7) — a role never scores itself; delivery failures count as failures; don't add new dials without pre-registration (anti-molasses: zero new standing rules unless Eli orders).

---

## 6. Piece 6 — Hourly cycle (Hourly Wayfinder)

**Current state:** manual self-run `WAYFINDER-HOUR-20261221T08Z.json` exists: cycle completion 0.2, gates 2/10, pending_after 55, **blocked at gate_stage** (55 pending items; dispatch_count 2; budget cap $0.05, paid_calls 0, spent $0). `hourly-operator-cycle-v1` and `hourly-wizard-v1` forks were still mid-flight when this playbook was authored; cron job `8ba87594` hourly at :07 (next 07:23 due to jitter) targets `bin/t1c_hourly_wizard.py --launch`. First live stage-inbox loop succeeded (deputy-jobs-scenes STAGED).

**Hypotheses:**
- H6a: The gate_stage block is a **setup/state bug**, not a real operational failure: pending 55 items are packs awaiting staging/verify-request decisions; clearing or re-classifying them (staged vs pending-inbox) makes gates pass.
- H6b: Once gates pass, 3 consecutive hourly runs with completion 1.0, budget <= $0.05, no BLOCKED, and report delta-only <= 200 lines => cycle PROMOTE.

**Metrics:** `gates_passed/gates_total`, `cycle_completion`, `pending_before/after`, `paid_calls`, `spent_usd`, `blocked_gate` name, `nudger_verdict`, `nudger_step_taken` bool, `render_receipt_ok` bool, `delta_items_reported` (count), `main_session_context_lines` (target <= 10), hour wall time, `stage_inbox` rows added / escalated.

**Thresholds:**
- **PROMOTE cycle** iff 3 consecutive hourly runs: all gates pass, completion 1.0, pending_after <= 5, spent <= $0.05, paid_calls logged, nudger step taken, one render receipt valid (17 fields, cached_tokens present), zero BLOCKED; and an independent reader confirms receipts.
- **ITERATE** if 1–2 runs pass or BLOCKED occurs once with a documented fix; unknown-band/unresolved uncertainty = HOLD recorded as ITERATE + mandatory escalation item (owner, question, deadline), never ambiguous and never REVERT on uncertainty alone.
- **REVERT** if > 1 BLOCKED in 3 runs, budget breach, external push/send, or main-context > 20 lines.

**Data:** `hourly-reports/` JSON receipts + ledger; stage-inbox log; render receipts; cron status. n grows hourly (3-run gate).

**Budget:** <= $0.05/hour paid (Eli grant), $0 default path; local model + one render/hour allowed, serialized. Each experiment additionally carries a per-experiment cumulative cap (all arms/retries) with max_calls + max_wall_sec and a hard pre-call ledger check — the hourly allowance is an additional ceiling, not a substitute.

**Sequence:** (1) fix gate_stage classification in hourly cycle (blocked only on real gate failures; pending packs routed via stage_inbox/verify-request; add `pending_class` breakdown); (2) dry-run hour with zero paid calls; (3) live hour; (4) repeat 3x; (5) score dials after 3 hours; (6) add delta-only reporting + quiet-hour skip; (7) after PROMOTE, prune beats (fold team PGO to weekly? only after 24h data).

**Guardrails:** no external push/send without explicit approval; STOP flag; budget hard-stop pre-checked; never block the whole hour on an optional science beat; keep hour receipts hash-chained; do not let accepted quotas drift (paid_calls must be logged with cumulative_usd).

---

## 7. Piece 7 — Harness schema (seal contract v3 + receipts v3)

**Current state:** contract v3 live (`t1c-seal-contract-v3` bea92747/e270f734): requires VERIFY-REQUEST.json object claims, forces `PYTHONDONTWRITEBYTECODE=1` + `-B`, strips pycache, strict DOT-05 + transcript hard gates, schema `/3`; `stage_inbox.py` auto verify/stage/log/conflict (`28/28`); first live stage-inbox use STAGED deputy-jobs v2. History: pre-v3 26 submissions -> 8 rework (31%), pycache folded 3x, v1->v2 scrubs, strict scanner mismatches (`py_comments` warnings non-blocking).`t1c-strata-harness-v3-trackb-v1` (8983f32d): len(questions)==1 hard gate, `d1_question_count==1` and `max_tokens>=1024` receipt gates.

**Hypotheses:**
- H7a: Contract v3 + stage-inbox drives first-pass seal rate from ~69% (18/26) to >= 95% over the next 10 packs.
- H7b: Re-porting the v2-era packs through v3 (VERIFY-REQUEST + transcript) eliminates the "claims exist without in-pack artifact" failures seen in verifier's PASS*/FAIL sweep.

**Metrics:** per pack: `v3_verify_first_pass` bool, `rework_count`, `rework_class` (missing transcript / missing verify-request / pycache / strict path / schema / other), `time_to_stage_s`, `verify_wall_s`, `strict_hits`, `pycache_files`, `manifest_schema` (expect exactly one), `VERIFY-REQUEST present` bool, `claims_count`.

**Thresholds:**
- **PROMOTE contract v3** iff next 10 sealed packs: first-pass >= 9/10, zero pycache-in-seal, zero post-seal files, 100% have VERIFY-REQUEST + transcript, rework rate <= 10%, single manifest schema.
- **ITERATE** if one legacy rework class persists (e.g., py_comments scanner disagreement) — fix scanners to agree, don't waive.
- **REVERT** if any post-seal file slips through verify, any hard-gate DOT-05 miss, or tamper test fails to FAIL.

**Data:** stage-inbox log rows; pack_seal_v3 verify outputs; `t1c-new-builds-v1` and `rung1-scenemark-shakedown` (unsealed/SUMS-gap) and `retro-actions/tool-economy` (transcript gap) requeued packs; hourly hygiene sample; fail-injection test (flip sha, add post-seal file, add pyc) must FAIL every hour.

**Budget:** $0 (per-experiment cap $0; max_calls/max_wall_sec n/a for pure local checks; pre-call ledger check still runs before any paid call).

**Sequence:** (1) fix `gate_stage` classification so verify-request-missing packs are `rework`, not operational blockers; (2) port the 3 requeued packs to v3; (3) run fail-injection hourly; (4) after 10 packs, score; (5) then freeze receipt v3 fields as the single receipt schema & deprecate v2 paths (compat shim only).

**Guardrails:** sealed packs immutable — re-seal new vN; never waive hard gates; scanner discrepancies resolved by aligning scanners (tests first).

---

## 8. Budget, sequencing, and veto rules for the next $2 (and next $2 later)

**Spend cohorts (Eli: $2 now + $2 later once we see results):**
- Cohort 1 (in flight `paid-panel-2usd-v1`, $2 hard cap): independent Track C rescore, 12-item blind worksheet, paid two-axis review of wiki index + protocol, optional blind judge/leftover pre-registered PGO pilots (prune/fold, hoist precision, KV judge).
- Cohort 2 ($2, only after cohort 1 results land): goes ONLY to the claim with (a) largest uncertainty x impact and (b) an executable pre-registered test: likely candidates in order — (i) D1 band/labels for n>=60 real diffs, (ii) KV-bootloader independent judge on expanded n, (iii) prune/fold Pareto on 3 missions, (iv) hoist precision on fresh diffs.
- Rules: pre-register hypotheses/thresholds before calls; log every call with cumulative_usd; hard stop; prefer reserve over low-value call; no paid call for something the deterministic spine or $0 local loop can answer.

**Cross-piece priority sequence (1 = do first):**
1. **Harness schema v3 gate fix + port 3 requeued packs** ($0; unblocks hourly cycle gate_stage = 55 pending).
2. **Hourly cycle repair + 3-run PROMOTE gate** ($0, <= $0.05/hr) — gives the wayfinder loop a clean baseline.
3. **D1 band recalibration on real held-out** (labels from cohort 1; $0 D1 scoring) — fixes biggest calibration lie (I1/I2).
4. **Hoist rule demotion/promotion on Track C labels** ($0; labels already in suite) then fresh independent labels.
5. **KV-bootloader 3-arm decision** ($0 local; paid blind judge from cohort 1/2).
6. **Prune/fold ablation Pareto** ($0 local + small paid pilot) -> only then wiki-rendered folded views with provenance.
7. **Team dials measured re-run** (next hour) + adopt one split at a time (stage-inbox-auto first, live; verifier seal-gate next).
8. **Cohort 2 allocation** by measured uncertainty (after 1–7 data).
9. **Periodic re-runs**: D1 drift 4–8 items/hour; hoist counterexample 4–8 diffs/hour; failure injection hourly; ledger/frozen check hourly.

**Global veto rules (any single one blocks PROMOTE):**
- self-graded or `measured:false` metric; no independent check; no pre-registration before spend;
- synthetic-only evidence for a real-world claim; n below stated minimum; unreported caveats;
- synthetic calibration band tuned in-sample on the same data it is scored on;
- any guard/red-control pruned or folded; any gate escape; any DOT-05 hit; any post-seal file; pycache inside a seal;
- budget over cap; external push/send without operator approval; sealed pack mutated in place;
- contention unrecorded in timing claims; permission-hold deliveries counted as success;
- unknown-band outcome recorded as REVERT or as an ambiguous/bare HOLD instead of HOLD = ITERATE + mandatory escalation item;
- cache >= 90% gate applied to cold/full-prefill arms (gate is for warm-prefix claims only);
- n>=5 dial/effect claim with no pre-registered statistical test (paired exact/Wilcoxon or bootstrap CI + MDE + multiple-arm correction);
- budget cap stated only per hour, without a per-experiment cumulative cap + max_calls/max_wall_sec + hard pre-call ledger check;
- held-out item re-scored without item-hash exclusion history (repeat-scoring leakage; group-clean alone insufficient).

**Metrics receipt shape (for every PGO block):** `{claim_id, hypothesis, data {source, n, families, item_hash_exclusion}, baseline, result, delta, test (paired_exact|wilcoxon|bootstrap_ci + MDE + multiple_arm_correction), ci_or_mcnemar, judge, cost_usd, cumulative_usd, budget {cap_scope: per_experiment_cumulative, calls_used, wall_s}, contention_flag, verdict: PROMOTE|ITERATE|REVERT|OPEN (HOLD recorded as ITERATE + escalation item), rollback}`.

---

## 9. Open questions for Gemini / t2hq (attack surface)

1. D1 band: is escalation policy (dual threshold 0.30–0.85) the right intervention vs "always escalate the 0.70–0.90 bin"? What escalation rate ceiling is acceptable for the hourly loop?
2. Prune/fold: what minimum n/mission counts as sufficient to PROMOTE a folded view? Is 5 pp noninferiority margin right?
3. KV-bootloader: is +10 pp absolute margin on 12 beat-items/arm enough, or require n>=36/arm before any PROMOTE?
4. Team dials: what external artifact should `verification_coverage` and `handoff_clarity` be computed from to be un-gameable?
5. Hourly gate_stage: should pending-after-PROMOTE be capped at 5 or zero? What should route 55 pending items (verify-request vs staged-ok)?
6. Proxy contract merge (Spigot v1.2 + allowance proxy) red-control suite — reuse for any paid hourly call budget guard?
