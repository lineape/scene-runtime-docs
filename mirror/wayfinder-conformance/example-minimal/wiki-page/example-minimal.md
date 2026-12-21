---
title: 'Example Minimal Wayfinder Instance'
type: methodology
updated: 2026-12-21
tags: [agent-verification, loop, runbook, testing]
---

# Example Minimal Wayfinder Instance

*The smallest conformant Wayfinder instance: eight sensors, five deterministic rules, five judge lanes, three dry-run actions, synthetic fixtures.*

Status: draft fixture (2026-12-21) · Source pack: `t1c-wayfinder-template-v1`.

## What it shows

- `config.json`: five cadence tiers (5 s, 10 s, 20 s, 15 min, hourly), hourly cap of $0.05, one render per hour, hard gates.
- `sensors.json`: state cursor, inbox tail, blocker board, stage inbox, packs dir, ledger tail, loopback D1 probe, daemon pids.
- `rules.py`: cursor lag, unstaged packs, pycache in sealed packs, low disk, ledger ceiling; deterministic and self-tested.
- `judges.json`: lanes L0 through L4 with the escalation band and anchors requirement.
- `actions.py`: noop, draft-only owner ping, draft-only stage plan; unknown actions refused.
- Fixtures: two snapshots, expected delta, synthetic receipts (one PROMOTE, one REVERT), dedupe expectation.

## Use

Copy this directory into your own instance, replace the adapters, then run the conformance kit and seal under contract v4. This example is fixture data only: no network calls, no paid calls, no host paths.
