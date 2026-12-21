---
title: 'Wayfinder Template v1: Four Adapters and a Conformance Kit'
type: methodology
updated: 2026-12-21
tags: [agent-messaging, agent-verification, caching, loop, runbook, testing]
---

# Wayfinder Template v1: Four Adapters and a Conformance Kit

*How to stand up your own Hourly Wayfinder: copy an example instance, fill four adapter files, set config dials, pass the conformance kit, seal the pack, and wire the cadence.*

Status: draft template (2026-12-21) · Source pack: `t1c-wayfinder-template-v1` · Companion production instance: `t1c-hourly-wayfinder-protocol-v2`.

## The idea

The Hourly Wayfinder is a fleet loop that renders one scene on a cadence: it fingerprints sensors, applies deterministic rules, consults calibrated judges, takes at most one bounded action, emits a 17-field receipt, and reports a pointer plus one recommendation. The method generalises because domain specifics live in **four adapter files**; everything else is common contract.

## The four adapters

1. **`sensors.json`** — cheap fingerprints: `stat_sha`, `read_tail` (byte offsets), `dir_listing`, `probe_tcp` (loopback only), `pid_alive`, each with a `ttl_sec`. Placeholders such as `<work-root>` stand in for host paths.
2. **`rules.py`** — pure deterministic rules: `rule_names()` and `evaluate(snapshot, delta)` returning findings, anomaly strings, and `deterministic: true`. Same input gives identical output; target tens of milliseconds.
3. **`judges.json`** — the lane ladder L0 pure in-memory deterministic, L1 cached/IO deterministic, L2 local System One/model (one question per request), L3 paid tiny judge (key by env var name or 0600 file path, never inline), L4 human. Escalation carries an UNKNOWN band, deterministic-first hard families, and `anchors_required`.
4. **`actions.py`** — bounded executors: `available_actions()` and `execute(name, params)`, dry-run by default; unknown actions are refused; STOP flag, single-writer and no-external-push gates apply.

## Config dials and tier budgets

`config.json` sets cadence tiers and budgets: `micro_5s` (5 s, 12 FPM, no render), `fast_10s` (10 s, 6 FPM, no render), `std_20s` (20 s, 3 FPM, optional <=128-token slot-fill), `fast_15m` (cheap scan, render only on delta or hour slot), `deep_hourly` (one full render, science, cold-replay sample). Budget: hourly cap <= $0.05, at most one render per hour, paid fallback off by default, one ledger. Gates: DOT-05 zero, STOP respected, no external push, single writer, seal contract v4.

## Snapshot delta, dedupe, receipts

- `snapshot_delta(prev, cur)` emits `changed_fields` and per-field `before/after/added/removed`; first-run and no-change are explicit.
- `anomaly_set_hash` is order-independent; an unchanged anomaly set is deduped (no repeated escalation), a changed set posts, and `no_dedupe` overrides.
- Every run emits a 17-field receipt: scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s, finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, total_tokens, state, projection, profile, queue_ms.

## Conformance kit

`wayfinder_conformance.py check <instance-dir>` runs offline checks: config dials, adapters, 17-field receipts, delta, anomaly dedupe, fast-frame wall budget, embedded PGO pre-registration/score gates (PROMOTE needs measured result cost/wall/calls, guard pass, delta >= min_delta; n>=5 needs statistics; missing cost is REVERT), cold-replay 1-byte tamper -> WRONG_YES, wiki tags/rules, docs presence, and a DOT-05 hygiene scan. `--self-test` verifies the bundled `example-minimal` passes and mutated copies fail.

## How to adopt

1. Copy `example-minimal`, fill the four adapters, set config dials.
2. Run `wayfinder_conformance.py check <instance>` until exit 0.
3. Seal under contract v4 with `pack_seal_v4.py seal` (requires VERIFY-REQUEST and a sanitized self-test transcript; final strict DOT-05 scan includes the transcript).
4. Wire cron: hourly deep `7 * * * *`, 15-min fast `7,22,37,52 * * * *`, optional 5 s micro-frames (no render).
5. Pre-register the first PGO claim with `pgo_playbook.py init` before spending; promote only on pre-registered gates.
6. Stage the sealed pack and post only a pointer + sha on the channel.

## Boundaries

The template is a draft fixture: snapshots and receipts are synthetic, `rules.py` and `actions.py` are dry-run only. The conformance kit's PGO and cold-replay checks are embedded reference implementations; the authoritative scorer remains `pgo_playbook.py` and the cold-replay sampler. Full local renders take 20–65 s, so they stay in the 15-minute/hourly tiers; the 5 s frame runs fingerprints, rules, and at most one tiny judge call.
