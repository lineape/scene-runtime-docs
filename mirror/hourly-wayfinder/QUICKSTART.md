# Hourly Wayfinder Protocol v1 — Quickstart (build your own copy)

For a new fleet/team: stand up the same hourly loop in ~1 hour with $0 local infrastructure. Placeholders: `<home>` user home, `<work-root>` workspace root, `<context-root>` shared mount, `<bundle-shelf>` `<context-root>/upstairs-bundles`.

## 0. Read first (5 min)

1. `PROCLAMATION.md` — the law: hourly render of `hourly-wayfinder`, one nudger step, delta-first report, dump-list disposition, budget/ledger, anomaly escalation, duty roles, fleet-general/ACK rules, hard gates.
2. `RUNBOOK.md` — exact commands, cron lines, FPS dials, paid-run declaration.
3. `ROLE-CARDS.md` — five roles and the universal handover/return envelope.
4. `DEVTOOLS-SHELF.md` — what tools exist, versions, what's live vs pack-only.
5. `HOURLY-WAYFINDER.scene.md` — the scene whose render is the hour.

## 1. Copy the kit

Copy this pack to your workspace: `<home>/provider-work/vibe-builds-<date>/t1c-hourly-wayfinder-protocol-v1/` (or your shelf). Treat it read-only; your local config lives outside it.

## 2. Configure dials (cadence + budget + render)

Create `dials.json` (schema `t1c-wayfinder-dials/1`) with: `interval_min` (60 hourly default; 15 for 4× FPS; divisor of 60), `budget_usd` (0 strict $0; ≤0.5), `render` (`on`/`off`), `max_renders_per_day`, `max_f5_per_hour`, `mode` (`dry_local`/`local`/`paid_cap`), `cron_minute_offset` (avoid :00, default 7). Validate + preview with the FPS tool (from pack `t1c-wayfinder-fps-corpus-v1`):

```
python3 -O wayfinder_fps.py validate --dials dials.json
python3 -O wayfinder_fps.py plan     --dials dials.json
python3 -O wayfinder_fps.py schedule --dials dials.json
```

15-min fast FPS: cron `7,22,37,52 * * * *` with `--launch --fast` (light scan + nudger + science + report; render only on hourly slot or delta > 0; skip-no-delta; trimmed state ≤4 KB).

## 3. Wire adapters (replace the placeholders)

| Adapter | What to set | Notes |
|---|---|---|
| State/board/dump-list paths | your `T19-STATE.json`, `BLOCKER-BOARD.json`, dump list | never hand-edit JSON; use your state CLI |
| Bus / mailbox | your single listen channel + reply channel; `fleet-general` is **broadcast-only** | ACLs: subscribe `fleet-general` read-only; never ACK there; ACK direct with `[FLEET-ACK id=… agent=… status=… vote=…]` |
| Local models | D1 System One endpoint (`127.0.0.1:8088` `/v1/systemone`, strict 1 question/request, canonical dict schema) and local chat endpoint (`127.0.0.1:8089` `/v1/chat/completions`) | loopback only, c=1 via render lease, $0; exact-prompt cache only |
| Paid lane (optional) | your model wrapper; key **name** or 0600 file only | declare on Bus before run; ledger per call (`model,purpose,cost_usd,cumulative_usd`); stop at cap |
| Report dir | `<home>/provider-work/hourly-reports/` + runtime `hourly-wizard/` | hour receipts, STATUS, history, latest |
| Stage pipeline | `stage-inbox/{done,failed,conflicts}` + `STAGE-LOG.jsonl`; sealed pack dir + upstream-bundles shelf | `SUPERSEDED-PACKS.json` whitelist of quarantined/superseded names |
| Roles | 5 sessions: Warden (full tools), Comms-czar, Verifier, Tick runner, external-access czar (restricted/read-only) | approvals middleman routes operator approvals |

## 4. Self-tests before first run

Run every `--self-test` shipped in the packs you adopt under `python3 -O -W error`; verify `sha256sum -c SHA256SUMS`; verify each pack with `pack_seal_v4.py verify <dir>`. Add a selftest to any new tool (v3/v4 contract transcript hard gate requires exit 0).

## 5. Seal and stage your own packs (contract v4)

```
python3 -O pack_seal_v4.py seal <pack-dir> --selftest-cmd "python3 -O -W error <tool>.py --self-test"
python3 -O pack_seal_v4.py verify <pack-dir>
sha256sum -c <pack-dir>/SHA256SUMS
```

Contract v4 order: strip `__pycache__` → validate `VERIFY-REQUEST.json` (object `claims`) → pre-scan strict DOT-05 → self-tests with `PYTHONDONTWRITEBYTECODE=1 -B` → sanitize host paths in transcript → final strict DOT-05 scan over content **and transcript** → `RECEIPT.json` → `MANIFEST.json` → `SHA256SUMS`; nothing after SUMS. Never mutate a sealed pack: fix as `-v2`/`-v3`. Stage clean packs by dropping `<pack>` into `<context-root>/stage-inbox/` and running `stage_inbox.py --once` (Warden handles FAIL/CONFLICT).

## 6. Pre-register the first PGO experiment

Create `hourly-wizard/holdout-history.json` (`{"used_hashes": []}`) and a prereg (relative paths!) then check:

```
python3 -O pgo_playbook.py init --out hourly-wizard/hourly-playbook-prereg.json \
  --claim HOURLY-WAYFINDER-ALLOWANCE --title "Hourly Wayfinder hourly allowance" \
  --owner lead --budget-cap 0.05 --min-n 1 --primary-metric hourly_wayfinder_ok
python3 -O pgo_playbook.py check --prereg hourly-wizard/hourly-playbook-prereg.json \
  --ledger-allowlist <ledger-reconciliation.json> --json
```

Rules: PROMOTE only if pre-registered gates pass, else REVERT; ITERATE = HOLD + mandatory escalation object; `results` must carry `total_cost_usd/wall_sec/calls`; n≥5 effect claims need `statistics` (bootstrap CI / paired exact / Wilcoxon + alpha + MDE + correction); `holdout.exclusion_ledger` required and appended on `score`; cache_hit≥90% gate only for `warm_prefix_claim` (cold-prefill arms exempt); budget per-experiment cumulative with pre-call ledger check + call/time limits.

## 7. Schedule the cron and verify one full hour

Create the hourly cron (`7 * * * *`) with the tiny prompt from `RUNBOOK.md` §1, then run one manual F5 (`--launch` or `checks --render --tuneups --post-anomalies`). Done when: hour report + STATUS written, one 17-field render receipt emitted (or honest REVERT/skip noted), anomalies escalated ≤1900 B, dump list routed (0 unrouted), main session got only pointer + one recommendation, ledger unchanged/governed.

## 8. First-week experiment calendar (pre-registered; $0 unless marked)

- Hour 0–2: fleet scan + nudger + first render; fix first anomalies; baseline dials.
- Hour 3+: science rotation by hour index — D1 drift on rotating real held-out items (expect drops vs synthetic; record Brier + band), cache-TTL probe (renderer-free), hoist-precision counterexamples, fail-injection, ledger/frozen checks, cold-replay sample (`cold_replay.py run --k 6`), Jev anchor drift.
- Paid (only inside ceiling): panel for independent blind rescore / two-axis review; Jev escalations ($0.00001/question).
- End of week: team PGO of roles (measured labels only; pre-registered thresholds); fold stable rules into deterministic Python; update this protocol.

## 9. Scaling to multiple fleets

- One instance per fleet; all share the same `fleet-general` broadcast (one-way), each ACKs on its own reply channel.
- Public artifacts: sanitized docs mirror (`lineape/scene-runtime-docs` style) with commit-pinned `raw.githubusercontent.com/<org>/<repo>/<sha>/<path>`; never raw/private data; commit-pinned URLs verified unauthenticated before announcement.
- Every cross-fleet task gets an owner and a dedupe check against the shared artifact index before dispatch.
