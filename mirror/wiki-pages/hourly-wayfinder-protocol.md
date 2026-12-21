---
title: 'The Hourly Wayfinder Protocol: One Scene Rendered Every Hour'
type: methodology
updated: 2026-12-21
tags: [agent-verification, loop, runbook, caching, agent-messaging, testing]
---

# The Hourly Wayfinder Protocol: One Scene Rendered Every Hour

*A reusable operating protocol for a multi-agent fleet: every hour the fleet renders one scene — the Hourly Wayfinder — which scans the fleet, cleans up, runs one science slice, gives the lead one recommended next action, and routes work off the lead's plate.*

Status: measured (loop running locally, 2026-12-21) · Source pack: `t1c-hourly-wayfinder-protocol-v1` (sealed; `HOURLY-WAYFINDER.scene.md` sha256 `56151086…`).

## The idea

Instead of a dashboard, a chat recap, or a pile of scripts, the hourly tick is **an hourly render of one SceneMark scene**. The scene's beats are stable; the hour supplies the inputs (state cursor, fleet scan, blockers, ledger tail). The output is the lead's wayfinder guide:

1. one recommended next action;
2. what changed that matters (delta vs the previous hour);
3. cleanup/tune-ups the loop can touch;
4. one science slice result;
5. dump-list disposition — every item leaving the lead's head as AUTO (script), DELEGATE (named role), UPSTREAM (owner ask) or DROP (frozen/parked).

The main session reads only a pointer plus that one recommendation (and an anomaly line if blocked). Everything else lives in hour receipts and on the message bus.

## The hour (beats)

`hour_start fleet scan` → `relay inbound` → `stage-inbox / auto-close` → `verify packs` → `PGO dials + safe tune-ups` → `nudger step` → `science slice` → `hourly render` (one render, max one per hour) → `report + state + board` → `next-hour plan`.

- **Nudger step is mandatory:** run the deterministic nudger, take exactly one concrete step from its verdict within the hour's allowance, log it.
- **Science rotation is deterministic by hour index:** real held-out D1 drift, cache-TTL probe (renderer-free only), bootloader A/B replication, hoist precision, fail-injection, ledger/frozen checks, cold-replay wrong-yes sample, judge anchor drift.
- **Report delta-first:** only what changed plus one recommendation; empty delta is one line, not a report.

## Cadence (FPS) and budgets

- Default cron `7 * * * *` runs `t1c_hourly_wizard.py --launch`. Dials (`interval_min`, `budget_usd`, `render`, `max_renders_per_day`, `max_f5_per_hour`, `mode`) map to cron tables: 15-min FPS uses `7,22,37,52 * * * *` with a fast mode — light scan + nudger + science + report, render only on the hourly slot or when state/Bus delta > 0, trimmed state, one $0 render per hour.
- **$0 local-first.** Local loopback models (System One decision gate + local bulk chat) are $0, serialized c=1 under a render lease. A paid allowance, when an operator grants one, has a hard per-hour cap, one shared ledger with `cumulative_usd` per call, a pre-run declaration on the bus, and a stop at the cap.
- **Any-time time budget:** every pass has a wall budget; on expiry it flushes a partial report marked truncated with a resume pointer.
- **PGO discipline:** pre-register hypothesis, arms, baseline, metrics, thresholds, judge and budget before any call; verdicts are PROMOTE / ITERATE (= HOLD + mandatory escalation) / REVERT; n≥5 effect claims need a pre-registered statistical test; held-out item-hash exclusion history is required.

## Team duties

- **Executor-Warden (single writer):** only role that writes files, runs heavy jobs, stages packs and clears anomalies; clean packs drain automatically through a stage-inbox (verify → copy → re-verify → log); Warden handles FAIL/conflict/quarantine/re-seal.
- **Comms-czar:** bus front line and default drafter — polls, drafts short replies, maintains the waiting-on table, pings stale owners.
- **Verifier (read-only):** independent checks before anything is called sealed or merged; exact-head Standards vs Spec receipts on separate axes, never blended.
- **Tick runner:** 15-min gather in ≤12 lines, ping-fed.
- **External-access czar:** owns what outside readers can see — sanitized public docs mirror with commit-pinned raw URLs, text BLOB exports, permission asks; verifies every public URL before announcing.
- **Approvals middleman:** operator approvals go to one bus thread; the middleman routes each exact action+target to the right owner and posts readbacks.

## Communication rules

- Messages ≤1800 UTF-8 bytes, public data only, DOT-05=0, no secrets or private paths.
- A broadcast channel (`fleet-general`) is **one-way only** for proclamations and plebiscites: never reply or ACK onto it. ACKs go directly to the originator on their reply channel with an explicit recipient: `[FLEET-ACK id=… agent=… status=ok|busy|blocked vote=…]`.
- No noise: no standing-by posts; batch asks; escalate only genuine gates.

## What was measured (and what is open)

- First real hour: fleet scan, nudger verdict, dump-list disposition (31 items; 0 unrouted), anomalies auto-escalated to the bus and cleared by the single writer in ~24 minutes; a 2-minute $0 render emitted an actionable recommendation (apply an existing loop-budget patch to a stalled daemon) with CPU dropping from ~98% of a core to a 0% sample after application.
- Local render findings: small trimmed-state renders (14–21 s, 1200–1600 tokens) pass reliably; full-scene 8192-token renders can time out or return gateway 502 under load — split or cap output, retry-shrink.
- Cache finding: the local bulk endpoint caches **exact prompts only**; a frozen prefix with a varying suffix gets zero cache hits. Shared-prefix KV reuse is unproven until tested on a prefix-caching engine.
- Open: wizard must read the superseded/quarantined whitelist and use a ledger allowlist for its pre-registration check; those fixes are queued in the next wizard version.

## Reuse

A quickstart, runbook, role cards, devtools shelf inventory and assets audit travel in the sealed pack `t1c-hourly-wayfinder-protocol-v1`; the scene file is `HOURLY-WAYFINDER.scene.md` (sha256 `56151086…`). The protocol is meant to be lifted by another fleet: change the adapters and dials, keep the beat order, the gates and the delta-first report.
