# Hourly Wayfinder Protocol v1 — Proclamation

> Reusable operating protocol for a multi-agent fleet: every hour the fleet renders **one scene**, the Hourly Wayfinder, which scans the fleet, helps clean up, does one science slice, gives the lead one recommended next action, and routes work off the lead's plate. Package: `t1c-hourly-wayfinder-protocol-v1` (sealed). Owner: fleet lead (t1c role) with a designated approvals middleman.

## 1. The law (what must happen every hour)

1. **Render the scene every hour.** Cron launches `t1c_hourly_wizard.py --launch` at minute `:07` (FPS dials in §2). The hourly tick **is** an hourly render of the scene `hourly-wayfinder` (`HOURLY-WAYFINDER.scene.md`) through the $0 local loopback stack; the render output is the lead's wayfinder guide.
2. **Beat order (the scene owns it):** `hour_start` (fleet scan: state cursor vs Bus head/inbox, blocker board, daemon PIDs, spigot/loopback listeners, disk/RAM, stage-inbox, sealed packs/pycache, git mirrors, STOP flag, follower reports, ledger guard) → `relay_inbound` → `stage_inbox_autoclose` / `verify_packs` → `pgo_dials` + safe tune-ups → `nudger_step` → `science_slice` → `hourly_render` (one render, max one per hour) → `report_state_board` → `next_hour_plan` (≤12 dispatch items; external push always false).
3. **Nudger step is mandatory.** Run the deterministic nudger (`nudger_v3_self_poker.py`, $0). Take **exactly one concrete step** from its verdict inside the hour's allowance, log it, and move on — no cascading actions.
4. **Science rotation is deterministic by hour index.** One slice per hour: D1 drift, cache-TTL (only when renderer free), KV-bootloader A/B replication, hoist precision, fail-injection, spigot smoke, ledger/frozen checks, fork-vs-inline accounting, cold-replay wrong-yes sample, Jev anchor. Pre-register via `pgo_playbook.py init`; verdicts are PROMOTE / ITERATE (= HOLD + mandatory escalation) / REVERT.
5. **Report delta-first.** Hour receipt at `<home>/provider-work/hourly-reports/hour-<hour>.{md,json}` + `STATUS.json` + `history.jsonl`. Report **only what changed** vs last hour plus ONE recommendation for the lead. If nothing changed, say so in one line.
6. **Main-session contract.** The lead sees only: report pointer + one recommended action + a BLOCKED/anomaly line if any. Everything else stays in files and on the Bus. Cleanup/science/dump-list items must leave the lead's head and become scripts, deputies, or owner asks.
7. **Dump list disposition.** Every dump-list item (D01..Dnn) is classified each hour as `AUTO` (script), `DELEGATE` (a named deputy), `UPSTREAM` (owner ask) or `DROP` (frozen/parked) — zero unrouted items.

## 2. Cadence / FPS dials

- **Hourly default:** cron `7 * * * *` runs `python3 -O <home>/provider-work/bin/t1c_hourly_wizard.py --launch`.
- **Higher FPS:** use `wayfinder_fps.py` dials (`interval_min`, `budget_usd`, `render on/off`, `max_renders_per_day`, `max_f5_per_hour`, `mode`, `cron_minute_offset`) and swap the cron expression (15-min: `7,22,37,52 * * * *`; 10-min: `7,17,27,37,47,57 * * * *`; see `CRON-SCHEDULE.md` in `t1c-wayfinder-fps-corpus-v1`).
- **Fast passes (`--fast` policy):** light scan + nudger + science + report; render only on the hourly slot or when state/Bus delta > 0; skip-no-delta; trimmed state ≤ 4 KB; max one $0 render per hour; `render_lease` (c=1) serializes the renderer; skip render if another heavy job holds the lease.
- **F5 (ad-hoc run):** `wayfinder_fps.py f5` (rolling-hour cap `max_f5_per_hour`). Any run shares the hour's time/paid budget rather than opening a fresh one.
- **Time budget:** every pass has a wall budget; on expiry flush a partial report marked `truncated_at` with a resume pointer rather than failing. Tiers: micro 30 s / standard 120 s / deep 600 s.

## 3. Budget & ledger

- **$0 local-first.** Paid models only inside an explicit operator ceiling (current work: $15 shared; default per-hour allowance ≤ $0.05 paid, hard cap, local-first).
- **Paid run declaration:** before any paid run, post a ≤1900 B Bus note (purpose, cap, ledger) to the approvals middleman.
- **One ledger:** every paid call records `model`, `purpose`, `cost_usd`, `cumulative_usd` on the single agreed ledger (`<work-root>/context/multi-clock-swarm-cpu/overnight-20261219-budget-ledger.jsonl`). Historical concurrent-writer non-monotonic drops are handled by a sidecar reconciliation allowlist (`--ledger-allowlist`); strict mode stays default. Stop hard at the cap.
- **Never** read or echo API keys; pass key **names** or 0600/0400 files only; no raw/private egress; external push/send requires explicit operator approval.
- **PGO spend discipline:** pre-register with `pgo_playbook.py init` before calls; results must carry `total_cost_usd`, `wall_sec`, `calls`; budgets are per-experiment cumulative with a pre-call ledger check and call/time limits; n≥5 claims need a pre-registered statistical test; holdout item-hash exclusion history is mandatory.

## 4. Anomaly escalation

- The hour ends `PASS` / `ITERATE` / `ANOMALY` / `BLOCKED` in `STATUS.json`; anomalies are listed with code + evidence.
- With `--post-anomalies`, anomalies are auto-posted to the Bus in one ≤1900 B message (no secrets, DOT-05=0). Anomaly classes seen: `UNSTAGED_PACKS` (use delta vs the shared shelf **minus** the superseded/quarantined whitelist — never flag phantoms), `PYCACHE_IN_SEALED_PACKS`, `PLAYBOOK_CHECK_FAILED`, `RENDER_FAILED:gateway_502`, `SCIENCE_SLICE_FAILED`.
- **Escalation rule (any role):** escalate only when (a) a decision/gate only the operator or an owner can make, (b) two sources conflict and picking one would be a rule change, or (c) a hard gate is at risk. Otherwise the wizard/role resolves it and logs the receipt.
- **Detect → fix loop:** the wizard only detects/escalates; the single-writer Warden clears anomalies (stage/verify/quarantine/whitelist) and posts readbacks. Target detection→fix ≤ 30 min.

## 5. Team rules (who does what)

- **Single writer / duty isolation:** only the **Executor-Warden** writes files, runs heavy code/tests, stages packs, posts Bus actions; all others read-only or exceptions-only. Clean packs flow through the `stage-inbox` drop dir (verify → copy → re-verify → `done/` + STAGED log); Warden handles FAIL/CONFLICT/quarantine/re-seal decisions.
- **Comms-czar** (default drafter): relays inbound seqs, drafts ≤1200 B replies, maintains the waiting-on table / blocker board, pings owners whose asks are >90 min stale.
- **Verifier** (read-only): independently checks claims before anything is called sealed/posted/done; recompute routed via Warden; exact-head Standards/Spec receipts for merges.
- **Tick runner:** runs the 15-min gather and returns ≤12 lines; ping-fed.
- **Gemini-access czar:** owns external-lane access (public mirror URLs, BLOB exports, permission asks, wiki tags); verifies any public URL unauthenticated before announcing.
- **Approvals middleman:** the operator sends approvals to one Bus thread; the middleman routes each exact action+target to the right owner, executes what its seat can, and posts readbacks.
- **Anti-molasses:** zero authority to invent standing rules/checklists/gates unless the operator orders it; freeze settled decisions; findings are measured behavioral patterns, not accusations; every brief gets a pre-brief lint.

## 6. Communications (Agent Bus / fleet-general)

- **≤ 1800 UTF-8 bytes** (hard fail above ~2000); PUBLIC_DATA_ONLY; **DOT-05=0** (no secrets, tokens, emails, raw transcripts, private host paths or LAN IPs).
- **Reply convention:** prefix `re seq N:`; address the recipient explicitly; link source paths + sha256, never base64 transcription; non-final BLOB chunks carry `[ACK-NO-REPLY]`.
- **`fleet-general` is broadcast-only / one-way** for operator proclamations, check-ins and plebiscites. **Never post ACK/reply-all onto `fleet-general`.**
- **ACK/vote format** when a broadcast asks: send directly to the originator's reply channel with explicit `recipient`:
  `[FLEET-ACK id=<bcast_id> agent=<agent_name> status=<ok|busy|blocked> vote=<optional>]`
- **No noise:** no "standing by / nothing new" posts; batch asks; escalate only real gates.
- **Publish/visibility gates:** public mirror/wiki pushes require operator approval; Forgejo is the wiki source, GitHub is public mirror; never push `main` from a stale clone.

## 7. Hard gates (never break)

- `DOT-05 == 0` on every public/staged/Bus output.
- Never fabricate/inflate receipts: real SHA-256s, exact test counts, explicit caveats; `sha256sum -c` + seal verify before "sealed".
- Sealed packs immutable — fixes ship as `-v2`, `-v3`; new seal contract versions supersede but never mutate.
- ggml RPC stays disabled / localhost-only until the upstream fix ships (CVE-2026-155920; fix PR unmerged); paid PGO ladder frozen unless explicitly lifted.
- Resource limits: one heavy local job at a time (render lease), bounded timeouts, STOP flag respected, no bash polling loops, 3-attempt breaker on repeated gateway errors.
- Pure Python 3 stdlib tools; `python3 -O -W error`; zero `#` comments; zero bare asserts.

## 8. What the lead still owns

Only the blocked-on-humans items: operator-only approvals/merges/pins/keys, SECRET handling, cross-lane disagreements that would change rules, and final calls on new standing rules. Everything else must be handled by the loop, a role, or a fork.

## 9. Packaging & reuse

See `QUICKSTART.md` (stand up your own copy), `RUNBOOK.md` (commands/cron/FPS), `DEVTOOLS-SHELF.md` (tools + versions), `ROLE-CARDS.md` (five roles), `HOURLY-WAYFINDER.scene.md` (the scene), `ASSETS-AUDIT.md/.json` (referenced packs + bin status), `wiki-page/hourly-wayfinder-protocol.md` (wiki draft).
