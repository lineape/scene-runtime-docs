# t1c-fleet-hotline-template-v3 — reusable FLEET-HOTLINE experiment template + EXP-01 result

Reusable kit to run a pre-registered one-way broadcast experiment on the `fleet-general` Agent Bus hotline:
reach, cadence-adjusted latency, compliance (no reply-all), vote mechanics and optional step-3 checks — plus
the sealed analysis and lessons from **HOTLINE-EXP-01** (2026-12-21, verdict **ITERATE**).

## Contents
| file | purpose |
|---|---|
| `template_config.json` | example config to copy and edit (experiment_id, broadcaster, roster + aliases, windows, vote question) |
| `hotline_template.py` | stdlib renderer/validator: `--self-test` 37/37; `render --config C --out D`; `check --dir D` |
| `BROADCAST-TEMPLATE.txt` | frozen message template with `{experiment_id}` etc placeholders |
| `REMINDER-TEMPLATE.txt` | frozen T+reminder template |
| `fleet_exp_collector.py` | collector/analyzer v1.1 (`--self-test` 58/58); adds roster `aliases` normalization to v2 collector |
| `RESULT-TEMPLATE.md` | fill-in result sheet matching collector output |
| `RUNBOOK.md` | generic roles/sequence/abort conditions/guardrails/collector command |
| `CHEAT-CARD.md` | one-page operations card + EXP-01 numbers + lessons |
| `LESSONS-LEARNED-EXP01.md` | full EXP-01 analysis, alias sensitivity, fixes for next run |
| `result/` | EXP-01 final collector result (json+md), frozen prereg v2, broadcast/reminder texts |

## Quickstart (new experiment)
```
cp template_config.json config.json            # edit experiment_id, roster, title
python3 -B -O -W error hotline_template.py render --config config.json --out run/
python3 -B -O -W error hotline_template.py check --dir run/
python3 -B -O -W error fleet_exp_collector.py --self-test
```
Then follow `RUNBOOK.md` (T-10 freeze → T0 broadcast → T+5 reminder → T+10 sub-window → T+30 close →
collector → result). The collector command is in `CHEAT-CARD.md` section 4.

## HOTLINE-EXP-01 outcome (analysis only; no hand edits)
- Prereg v2: broadcast 770 B sha `71c8ee78…2dc9`, reminder 298 B sha `41bc335c…a6d7`, roster 8, T0 08:21:10Z,
  reminder 08:26:44Z, close 08:51:10Z; spend $0.
- **Verdict ITERATE** (prereg rule): H1 reach@30m **5/8 = 0.625** (CI 0.2449–0.9148) FAIL; H2 fast-class
  median **464.64 s** (n=2; CI 111.58–817.70) FAIL; H3 0 violations PASS; H4 valid vote rate 1.0 PASS
  (5×C); H5 3 step-3 completions PASS; reminder uplift 1→4; missing t2hr/t2h8/fleet-burn-monitor;
  extra `octane/t2h8` (relayed ACK).
- Alias sensitivity (post-hoc): mapping `octane/t2h8`→`t2h8` yields reach 6/8 (H1 still FAIL); relay ts
  818 s pushes fast-class median >600 s (strict rule REVERT_BLOCK) but relay ts is an upper bound; the
  official frozen-prereg verdict is ITERATE. See `LESSONS-LEARNED-EXP01.md`.

## Verification
- `python3 -B -O -W error hotline_template.py --self-test` → 37/37.
- `python3 -B -O -W error fleet_exp_collector.py --self-test` → 58/58.
- `python3 -B -O -W error <seal-tool>/pack_seal_v4.py verify <this dir>` → ok true, strict DOT-05 0.
- `sha256sum -c SHA256SUMS` → all OK.

## Provenance
Built from `t1c-fleet-hotline-exp-plan-v2` (MANIFEST `bdc20740…`) + live collector output
(`result/hotline-exp-result-exp01.json`, 2026-12-21T08:51:29Z, ITERATE). v2 plan was v1 text re-sealed with
the T+30 deadline wording. No Bus posts, no network calls, no paid calls by this build.

## Caveats
- n=8 roster; CIs wide; operational pass/fail and distributions, not population inference.
- H3 compliance rests on broadcaster/observer attestation of `fleet-general` (one-way channel).
- Relayed ACKs carry relay-receipt ts (upper bound); declare roster `aliases` in the prereg and prefer
  direct ACKs so latency is not distorted.
- Optional step-3 is feasibility-only; $0 default, Jev spend ≤$0.001 ledger-checked.
- `fleet_exp_collector.py` keeps the v2 analyzer thresholds (0.85 / 300 s / 0.90 / 600 s) fixed by design;
  change them only in a new prereg version, never post-hoc.

## v2 note (exact T0)
v2 re-runs the collector with the exact broadcast T0 `2026-12-21T08:21:10.422Z` (reminder `08:26:44.601Z`), matching the posted Bus 3149 result: fast-class median 464.64 s, own 111.58 s, broadcaster 817.70 s, overall 978.20 s; late_acks_excluded=1 (fleet-burn-monitor ACK at 08:57:17Z after close, poll_cadence_gap). v1 used T0 truncated to 08:21:10Z (numbers 0.42 s higher); v2 supersedes v1. v3 metadata-corrects: overall median 978.199 s; example render artifacts included under example-render/ (sha256 broadcast 6af3c15f, reminder 5e979ad6).
