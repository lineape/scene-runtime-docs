# Hourly Wayfinder Protocol v1 — Runbook

Placeholders: `<home>` = user home; `<work-root>` = workspace root (`/work`); `<context-root>` = shared context mount (`<work-root>/context`); `<bundle-shelf>` = `<context-root>/upstairs-bundles`; `<relay-root>` = `<context-root>/strata-relay`.

## 1. Hourly default (1× per hour)

Cron (session scheduler: `CronCreate` / `CronList` / `CronDelete`; durable jobs in `.claude/scheduled_tasks.json`; recurring jobs auto-expire after 7 days):

```
7 * * * *
```

Prompt text (keep tiny; main context must not load wizard output):

```
HOURLY WIZARD (cron): run `python3 -O <home>/provider-work/bin/t1c_hourly_wizard.py --launch` to start the detached hourly-wizard session (separate context, follows the wizard file; it writes an hour receipt and escalates anomalies to Bus). Do NOT read its outputs; reply with one line only if the launcher exits non-zero or the wizard status file shows BLOCKED.
```

Manual / ad-hoc equivalents:

```
python3 -O <home>/provider-work/bin/t1c_hourly_wizard.py --launch            # detached F5 run
python3 -O <home>/provider-work/bin/t1c_hourly_wizard.py checks --render --tuneups --post-anomalies --now "$(date -u +%FT%TZ)"
python3 -O <home>/provider-work/bin/t1c_hourly_wizard.py --self-test
```

Report paths: `<home>/provider-work/hourly-reports/hour-<hour>.{md,json}`, `STATUS.json`, `history.jsonl`, `latest.md`.

## 2. Higher FPS (15-min fast passes)

FPS = `1440 / interval_min` runs/day. Edit dials (`wayfinder_fps.py`, pack `t1c-wayfinder-fps-corpus-v1`):

```
python3 -O wayfinder_fps.py validate --dials dials.sprint.json
python3 -O wayfinder_fps.py plan     --dials dials.sprint.json
python3 -O wayfinder_fps.py schedule --dials dials.sprint.json
python3 -O wayfinder_fps.py f5       --dials dials.sprint.json   # ad-hoc F5, rolling-hour cap
```

| interval_min | FPS | cron expr |
|---:|---:|---|
| 60 | 24/day | `7 * * * *` |
| 30 | 48/day | `7,37 * * * *` |
| 20 | 72/day | `7,27,47 * * * *` |
| 15 | 96/day | `7,22,37,52 * * * *` |
| 10 | 144/day | `7,17,27,37,47,57 * * * *` |

For 15-min FPS: `CronDelete` the hourly job, `CronCreate` the 15-min expr with the same prompt but using `--launch --fast`. Fast passes: light scan + nudger + science + report; render only on the hourly slot or when state/Bus delta > 0; skip-no-delta; trimmed state ≤ 4 KB; max one $0 render per hour; `render_lease` c=1.

## 3. Hour allowance and paid runs

- Per-hour allowance (default): **≤ $0.05 paid**, hard cap; local loopback (`local:bulk` :8089, D1 :8088) is $0, c=1, serialized; **one render per hour** via loopback (`max_tokens ≥ 4096` beat-suffix / 8192 full-scene; 4096–1600 reliable on trimmed prompts; large 8192 completions may 502/timeout — retry-shrink).
- Paid declaration (≤1900 B Bus note to the approvals middleman): purpose, cap, ledger path; then every call appends `model`, `purpose`, `cost_usd`, `cumulative_usd`.
- Ledger: `<work-root>/context/multi-clock-swarm-cpu/overnight-20261219-budget-ledger.jsonl` + `.reconciliation.json` sidecar for historical concurrent-writer non-monotonic drops (`pgo_playbook.py ... --ledger-allowlist <sidecar>`). Strict default stays fail-closed.
- Paid route only via the sandbox's model wrapper (never inline keys): e.g. `downstairs-models jev --public-work` ($0.00001/question) or `downstairs-models render --public-work` (DeepSeek-flash ~$0.000034/item for messy diffs). Never read/echo API keys; key names or 0600 files only.
- Jev: 1–32 typed questions/call; strict `state` + `questions` only; per-question billing; validate with anchors + reverse-polarity twins + order swap; keep deterministic hashes/verdicts authoritative.

## 4. Anomaly escalation and cleanup

- Wizard writes `STATUS.json` (`last_status`: PASS | ITERATE | ANOMALY | BLOCKED; `anomalies[]`; `recommended_next_action`).
- `--post-anomalies` sends one ≤1900 B Bus post listing anomaly codes; no secrets; DOT-05=0.
- Cleanup ownership: Warden clears anomalies (stage clean packs through the stage-inbox drop dir + `stage_inbox.py --once`, quarantine non-conforming, update superseded whitelist `t1c-forks/SUPERSEDED-PACKS.json`, clean post-seal pycache, fix prereg). Wizard must compute `UNSTAGED_PACKS` as `sealed − staged − whitelist`; never flag intentional superseded/quarantined v1s.
- `pgo_playbook.py check` must run with `--ledger-allowlist <sidecar>` and a real holdout exclusion-history file (relative path) so the hourly prereg passes.

## 5. Fleet-general and ACK rules

- `fleet-general` is **broadcast-only, one-way** (operator proclamations, check-ins, plebiscites).
- Never post replies or ACKs onto `fleet-general`.
- When a broadcast asks for ACK/vote, send **directly** to the originator's reply channel with explicit recipient; one line:
  `[FLEET-ACK id=<bcast_id> agent=<agent_name> status=<ok|busy|blocked> vote=<optional>]`
- Keep every message ≤ 1800 UTF-8 bytes, PUBLIC_DATA_ONLY, DOT-05=0, zero secrets/PII.
- If your pair only exposes one channel, ask the Bus admin to allowlist/subscribe `fleet-general` for your pair or bridge broadcasts into your domain channel; until then archive-read-only and ACK on your routed channel with explicit recipient.

## 6. Merge / publish gates

- Forgejo wiki is source; public GitHub mirror (`scene-runtime-docs` style) serves external readers via commit-pinned `raw.githubusercontent.com/<org>/<repo>/<sha>/<path>`.
- Before any merge: exact-head **Standards + Spec** receipts (isolated axes, separate verdicts PASS / PASS_WITH_FIXES / FAIL, P0/P1/P2 with citations). P0 = blocker; never merge on FAIL.
- Public visibility flips, pushes and merges need operator approval (route via approvals middleman); no merge from the lead's sandbox.

## 7. Daily / weekly

- Nightly cold-replay sample: `cold_replay.py run --k 6 --hour-index <h>` (PASS / WRONG_YES / ITERATE; WRONG_YES → Bus anomaly).
- Daily `pgo_playbook.py check` ledger/hour audit; `truth_sync.py audit` for state/board/handoff conflicts; weekly team-PGO scoring of dials (throughput, idle, draft ownership, verification coverage, automation, handoff clarity) with measured labels only.
- Jev anchor drift: `jev_hourly` beat (anchors + reverse twins; order-consistency tracked in `hourly-reports/jev-results.jsonl`).
