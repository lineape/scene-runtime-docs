# Paid panel $2 — results report (DeepSeek-flash via downstairs-models render)

Date: 2026-12-21T06:2x-06:3xZ. Operator approval: Eli ("Spend, my friend, spend. In fact, you have $2 and then another $2 later..."). Hard cap $2.00.
Spend: **$0.003567** across **64 logged calls** (0.18% of cap). Ledger cumulative after: **2.42304124**. Every call logged in the overnight budget ledger with `cumulative_usd`; paid route only through `downstairs-models render --model deepseek/deepseek-v4.1-flash-1214 --public-work`; no key read or echoed.
Data: public/synthetic only — local draft-corpus sanitized scenes (Track C protocol), synthetic calibration items, public-safe docs.

## Headline findings (all measured unless labelled)
1. **Track C held-out 32: paid DeepSeek-flash 32/32 = 100% (Brier 0.0625) vs D1-2b 20/32 = 62.5% (Brier 0.3011); agreement 20/32.**
   - The messy-diff task is solvable; the 62.5% is **D1-2b's limitation**, not task hardness. D1 missed 12/32 across 10 families: consistency_duplicate 0/2, homonym_rename 0/2, topology_flip 2/4, entry_change 2/4, topology_count 2/4, topology_drop 1/2, consistency_dangling 1/2, + rtc-0003-1, rtc-0004-2, rtc-0007-2, rtc-0011-1, rtc-0014-2, rtc-0016-2.
   - Paid answers were extreme-confidence (p_yes in {0.0:3, 0.01:6, 0.99:1, 1.0:22}) and all correct; accuracy at extremes cannot validate calibration (no mid-range samples).
   - Implication: D1-2b triage gate is overconfident on real messy diffs (D1 0.70-0.90 bin 37.5% acc on Track C); escalate messy-diff items to a stronger lane; paid cost per item ≈ $0.000034 (32 items $0.00107).
2. **12-item blind worksheet: paid 12/12, D1 12/12, agreement 12/12.** The worksheet does **not** expose D1 overconfidence — both models perfect on these synthetic items. D1 overconfidence appears on real messy diffs (Track C), not this worksheet. Paid probability semantics were inconsistent (NO with prob 1.0 and 0.0; prompt wording "probability that the answer is YES" was misread as answer-confidence) -> paid Brier on worksheet (0.3317) not interpretable; answer labels valid.
3. **Two-axis paid reviews (before public release):**
   - `downstairs-rd-index-20261221.md`: **FAIL** (8 findings). P0/spec: public index relies on an inaccessible shared shelf/private repo, so rows are unverifiable; P1: companion pages have no public links; undefined status labels (`synthetic`, `draft-for-review`); promised `source_sha` absent from sections; status label conflict (measured vs projected on calibration); P2: private repo slug exposed, "measured" overclaim, private-thread reference. **Fix before wiki push.**
   - `AGENT-INTERACTION-PROTOCOL.md`: **PASS_WITH_FIXES** (7 findings): private local paths exposed; relative companion link unusable publicly; undefined internal terms (Eli/t1c/Bus/DOT-05); missing report links/sha/date for "verified live numbers"; missing measured/projected labels + n/date; ambiguous cache denominators; unnamed owners for open items.
4. **E1 widened Track C (pre-registered): fresh 8 items (mutations typo_target, duplicate_id, relabel_edge, change_tier): paid 8/8 = 100%; D1-2b 4/8 = 50% (Brier 0.3717).** Pooled n=40: **paid 40/40 = 100%, D1 24/40 = 60%.** Hypothesis (paid >= 0.90) PASS.
5. **E2 C2 prune/fold ablation pilot (pre-registered; handover scene, 2 missions, 4 views, paid model):**
   - FULL: 1322 prompt tokens, 4/4 gate checks (both missions).
   - DROP_POINTERS (drop Run/Emits/MaxUsd/Requires/Check/Outputs lines): 958 tokens (-27.5%), 4/4 gate checks both missions -> **PROMOTE per pre-registered rule (0 gate loss, >=20% savings)**. n=2 missions caveat.
   - FOLD_INTENTS: 1111 tokens (-16.0%), 4/4 -> ITERATE.
   - OMIT_NOTES: 1208 tokens (-8.6%), 4/4 -> ITERATE.
6. **E3 C1 blind judge for KV-bootloader A/B/C: DEFERRED.** Outputs exist (RECEIPTS.json 36 calls + results md) but raw answers are not retained (only 320-char answer_head), so blind judge would need a re-run; noted for second $2.

## Suggested claim verdicts (feeding flywheel C1-C9)
- C1 (graph prefix vs blind): not re-tested here; prior local-bulk run B>A compat 0.667 vs 0, C cheat 1.0, cached 0% -> ITERATE (unchanged).
- C2 (prune/fold): ITERATE -> **PROMOTE candidate** on DROP_POINTERS pilot (0 loss, 27.5% saving, n=2); need larger mission set.
- C3 (hoist rules generalize): still OPEN/ITERATE; Track C D1-vs-paid gap reinforces need for verified holdout labels; re-mine on 40 held-out items.
- C4/C5/C6/C7/C8/C9: unchanged.
- New: D1-2b triage gate calibration on real messy diffs is material (62.5% -> 50% fresh; paid 100%); recommend routing threshold change + paid fallback lane measured at $0.000034/item.

## Cost breakdown (ledger rows agent=t1c-paid-panel-2usd)
| batch | calls | cost_usd |
|---|---:|---:|
| track_c (32 core) | 32 | 0.00106752 |
| ws (12 worksheet) | 12 | 0.00010078 |
| review (2 docs x 2 attempts; first 2 hit finish=length) | 4 | 0.00170940 |
| extra (8 fresh Track C) | 8 | 0.00027954 |
| abl (8 ablation) | 8 | 0.00040976 |
| **total** | **64** | **0.00356699 (~$0.00357)** |

## Caveats
- Single paid model (DeepSeek-flash), single run per item, temperature default; paid probability semantics ambiguous (answer-confidence vs P(YES)) -> use answer labels, not paid probabilities, for calibration claims.
- Track C and E1 questions derived from real local draft-corpus scenes by deterministic mutations; labels computed from JSON diff, not human-adjudicated; sanitized snapshot (not authoritative upstream repo).
- E2 n=2 missions x 4 views; deterministic keyword gates (artifact/gate/red-control/next-beat) validated model output, not full downstream handoff.
- Review findings are a paid model's judgment (not authoritative); wiki doc pending push was inspected as staged snapshot.
- No Bus post made; no t9 wake; no repo/state edits; no keys read/echoed.
