# t1c-hourly-social-beats-v1

Social and duty-health beats for the Hourly Wayfinder, plus the hour-07 false-alarm fixes for the hourly wizard.

## Files

| file | role |
|---|---|
| `social_beats.py` | standalone stdlib module/CLI: computes unanswered asks, ownership gaps, stale boards, duplicate-claim detector vs artifact index, decision-gate waits, detection-to-fix latency, per-deputy activity, 0..1 social health dial; writes `SOCIAL-DYNAMICS-<hour>.md/.json`; `--self-test` 33/33 |
| `apply_social_beats.py` | idempotent patcher for `t1c_hourly_wizard.py` (v2 or v3 source): holdout history + relative exclusion_ledger + budget.ledger normalize; pgo_playbook beat runs with cwd=work-root and `--ledger-allowlist` (reconciliation sidecar) or `--legacy-allowlist`; social beat hook after `write_reports`; `--self-test` 24/24 |
| `HOURLY-DEV-TOOLS-ADDITION.md` | text block to append to `<home>/provider-work/HOURLY-DEV-TOOLS.md` |
| `VERIFY-REQUEST.json` | seal claims |

## Run

```
python3 -O -W error social_beats.py --self-test
python3 -O -W error apply_social_beats.py --self-test
python3 -O -W error social_beats.py compute --write --now <ISO> --root <home>/provider-work --work <work-root> --out-dir <home>/provider-work/hourly-reports
python3 -O -W error apply_social_beats.py apply <path-to-t1c_hourly_wizard.py>          # writes .bak-social-beats
python3 -O -W error apply_social_beats.py apply <path-to-t1c_hourly_wizard.py> --check  # dry check
```

Install: copy `social_beats.py` next to `t1c_hourly_wizard.py` in its pack dir (the patched wizard runs the sibling `social_beats.py` and appends a Social dynamics section to the hour markdown; receipt gets `social_dynamics`).

## What the hour-07 patch fixes

1. `PLAYBOOK_CHECK_FAILED rc=1`: the auto-created prereg had an empty `holdout.exclusion_ledger` and the ledger guard failed on the legacy non-monotonic ledger history. The patcher creates `hourly-wizard/holdout-history.json` (`used_hashes: []`), sets a relative `holdout.exclusion_ledger`, ensures `budget.ledger`, and runs the check with `--ledger-allowlist <work-root>/context/multi-clock-swarm-cpu/overnight-20261219-budget-ledger.jsonl.reconciliation.json` from the work root (or `--legacy-allowlist` when the sidecar is absent).
2. `UNSTAGED_PACKS` is already a set difference against upstream-bundles minus `SUPERSEDED-PACKS.json` `dont_stage`; keep that whitelist current (quarantined/superseded packs belong in `dont_stage`).

## Caveats

- Social metrics are heuristics over local text files (inbox JSONL, blocker board, history JSONL, artifact index, file mtimes); unanswered-ask detection matches direct/addressed messages with request markers and a later own post mentioning the seq; replies without the seq are counted as unanswered.
- Duplicate-claim detection scans Bus messages from the last 6 hours containing build/proposal words; it matches exact normalized ids, a small known-alias map, or two or more long-token keyword hits; reference mentions ("holds ...", "is a staged pack") are skipped. Treat results as prompts to check, not verdicts.
- `apply_social_beats.py` was verified against copies of v2 (patched self-test 130/130) and the current v3 snapshot (anchors present, syntax compile OK).
- No paid calls; no Bus post; no state writes; read-only on the filesystem except the demo report files it writes when asked.
