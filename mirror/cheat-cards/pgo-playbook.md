# Cheat card — PGO Playbook v1.4 (`pgo_playbook.py`)

Status: measured (140 -> 150 self-test checks; v1.4.0) | Cost: $0 | Pack: `t1c-pgo-playbook-cli-v4-v2` (`74b64ace…`)

## What it is
A pre-registration and scoring harness for PGO experiments: declare arms, metrics, thresholds, judge,
budget and holdout hashes BEFORE running anything, then score measured results and get
PROMOTE / ITERATE(HOLD) / REVERT with a receipt.

## Commands
```
pgo_playbook.py init      # write a frozen pre-registration (claim, arms A/B/C, metrics, thresholds, judge, budget, holdout)
pgo_playbook.py check     # budget/ledger guard, DOT-05, STOP flag, single-writer, no external push
pgo_playbook.py score     # score measured results against the frozen prereg -> verdict + receipt
pgo_playbook.py budget    # spend/cap view from the shared ledger
pgo_playbook.py show      # display prereg / receipts
```

## Rules enforced (v1.4)
- Strict JSON: NaN/Infinity rejected everywhere; finite-only numbers.
- Results must reference `prereg_id` + 64-hex `prereg_sha256` and set `measured: true`.
- Cold-prefill exemption is prereg-only (results-side claims rejected).
- Per-call/arm cost reconciliation against the ledger; control paired samples validated.
- n>=5 requires a `statistics` block (bootstrap CI / paired exact / Wilcoxon / Bonferroni).
- Empty or malformed ledger errors; `budget` is nonzero on missing data (fail-closed).
- `init` defaults strict; `--out`/history symlink + collision refusal; DOT-05 scans keys.
- HOLD = ITERATE + mandatory escalation.

## Guardrails
Ledger sidecar allowlist for historical non-monotonic `cumulative_usd` drops; strict default fails
closed; paid calls only via the approved provider CLI with a declared cap; Rung 3 paid ladder frozen.

## Cheat sheet in one line
"Prereg first, measure, score; PROMOTE only if the frozen threshold holds; otherwise ITERATE/HOLD or REVERT."
