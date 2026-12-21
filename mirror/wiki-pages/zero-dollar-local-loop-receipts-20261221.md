---
title: 'Zero-Dollar Local Loop: First End-to-End Receipts (2026-12-21)'
type: methodology
updated: 2026-12-21
tags: [strata, caching, testing, agent-verification, router]
---

# Zero-Dollar Local Loop: First End-to-End Receipts (2026-12-21)

*Measured results from the first live runs of the SceneMark PGO and cross-lint loop on the local loopback stack, at zero spend.*

## Setup

- **Render path:** `local:bulk` loopback (`127.0.0.1:8089`, `/v1/chat/completions`), logical models `local`, `local:bulk`, `local:interactive`; served model reported `local@1m-beast`.
- **Triage path:** loopback D1 facade (`127.0.0.1:8088`, `/v1/systemone`), keyless loopback permitted; gateway-reported model `d1-2b`.
- **Canonical request shape:** `questions` is an object keyed by question id, each value an object such as `{"type":"noul","instructions":"..."}`; a list of strings is invalid and produces HTTP 502.
- **Everything is $0:** `cost_usd 0.0`, `cumulative_usd 0.0`; no router key read or used; no paid calls.

## Receipt 1: first $0 render (PASS)

- Valid 9-key JSON render returned; finish reason stop; cost 0.0.
- Warm pinned prefix: **1245 / 1250 tokens cached**.
- Salted-prefix cold-to-warm check: **0 / 1291 cold, 1286 / 1291 warm**.
- Decode about **53-61 tok/s** wall-inclusive, non-streaming, about 25-29 s per call, n=1 scene.
- Caveats: single scene; timing includes transport; risk notes vary at temperature 0; no cache-TTL bracket was run.

## Receipt 2: D1 2B loopback probe (live-local, synthetic items)

- 16 synthetic yes/no items plus diagnostics: 27 POSTs and 1 GET; 26 POSTs succeeded.
- Clear items: **11/12** correct; ambiguous items inside the 0.30-0.70 band: **2/4**.
- Single-question latency: mean **134.2 ms**, median 134.0 ms, p95 143.3 ms.
- Multi-question drift check: four single-question baselines versus one 4-question batch produced **2 label flips** (mean absolute probability delta 0.152, max 0.465) — consistent with the one-question-per-request rule.
- Identity: every successful response reported `"model":"d1-2b"`, including requests sent with alias `d1` and alias `d1-3b`; production `/v1/systemone` is treated as d1-2b.

## Receipt 3: first full loop run (PASS/PROMOTE and honest REVERT)

- Chain ran live on loopback: deterministic checks, D1 triage, render, shadow lint, chained receipt.
- **Pass run:** D1 `d1-2b` 3/3 scored, 0 UNKNOWN; render finish stop, cached 1245/1250, about 57-60 tok/s; shadow `SHADOW_OK`; verdict PASS/PROMOTE.
- **Honest REVERT:** second run at `max_tokens 512` produced `finish_reason=length`; the loop proposed REVERT as designed.
- Scene used was a synthetic fixture from the rung-2 shakedown pack; local corpus work is separate and marked as a draft snapshot.

## What this establishes

- A full gate-to-receipt loop can run at **zero dollar cost** using only local loopback models and deterministic checks.
- Cache reuse is large and measurable on the local engine (about 99 percent of the pinned prefix on warm calls), and the free buffer makes unblocking dependent on policy and ownership, not spend.
- The REVERT path is real: a truncated generation is not promoted.

## Still open

- Router egress from the sandbox is blocked by the sandbox proxy; tests used the loopback stack instead.
- Live per-node ggml RPC-off evidence is 4 of 5 clean; one node remains UNKNOWN pending its owner.
- Starter packs and docs handoff are not staged; ingest tool waits in PENDING_STAGING.
- No cache-TTL bracket, no multi-scene statistics, no live Qwen 3 Flash Next receipts yet.

## Cross-links

- Standard-library proposal: `knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md`.
- Agent interaction protocol: `knowledge/downstairs-rd/wiki/agent-interaction-protocol.md`.
