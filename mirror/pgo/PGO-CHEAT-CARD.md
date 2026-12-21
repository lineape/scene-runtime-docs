# PGO CHEAT CARD (v1.3.0)
`pgo_playbook.py <cmd>`, `python3 -O -W error`
## Steps
1. `init --out prg.json --title "..." --claim "..." --budget-cap 0.50`; edit PLACEHOLDERS (hypothesis, holdout item_hashes, exclusion_ledger, referee, arms, budget.ledger/mode).
2. `check --prereg prg.json [--ledger L] [--history H] [--ledger-allowlist R|--legacy-allowlist]` -> ok:true or fix. Ledger mandatory (--ledger or budget.ledger alias `overnight-ledger`/path). No check, no spend.
3. Results `t1c-pgo-results/1`: REQUIRED total_cost_usd, wall_sec, calls[{cost_usd}]; arms A baseline/B treatment/C control each n, cost_usd, metrics, samples{<primary>:[..]} (equal-length paired >=2). Log paid calls; stop at cap.
4. `score --prereg prg.json --results res.json --out rep.json [--ledger L] [--history H]` -> verdict+reasons+stats+escalation; exit 0 PROMOTE / 2 ITERATE(HOLD) / 3 REVERT. Appends holdout hashes to exclusion_ledger (`--no-write-history` skips).
5. `budget --ledger L` -> headroom.
## Rules
- 1 baseline, 1 treatment, >=1 control. B beats baseline (>=min_delta) AND control (strictly, primary).
- `guard_metrics` hold; `warm_prefix_claim:true` -> `cache_hit_pct`>=90; `cold_prefill` arms exempt.
- `min_n>=5` (any claim_type) -> `statistics` {bootstrap_ci|paired_exact|wilcoxon, alpha, mde, multiple_arm_correction} + equal-length paired primary samples; CI/p at corrected alpha.
- `holdout.item_hashes` sha256 list; `holdout.exclusion_ledger` REQUIRED (exists; overlap -> REVERT).
- `budget`: cap_usd <= hard cap (5.0) <= ledger headroom; max_call_usd; time_limit_minutes.
- referee frozen+independent; holdout held_out true.
- Ledger STRICT default; legacy `--ledger-allowlist R`/`--legacy-allowlist` or `ledger_mode:legacy-allowlist` sidecar exact-match; else fail-closed.
## Verdicts
- PROMOTE: all gates pass. ITERATE=HOLD+mandatory `escalation`. REVERT: regression, guard/control/stats/budget/call/time/ledger fail, missing fields, invalid prereg, projected/unmeasured. Fail-closed; new thresholds=new id.
