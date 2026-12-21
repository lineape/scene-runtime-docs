---
title: 'The Fractal Fork Flywheel: Short Briefs, Sealed Scenes, Frozen KV'
type: methodology
updated: 2026-12-21
tags: [agent-messaging, agent-verification, caching, strata, repository-layout]
---

# The Fractal Fork Flywheel: Short Briefs, Sealed Scenes, Frozen KV

*How 10–20 word prompts spiral into a linked, sealed, self-pruning collection of scenes that boots agents from frozen KV instead of chat history.*

## Seed

One prompt, near 10–20 words. The seed carries intent and constraints; detail is delegated. This page is the framing for the Downstairs R&D loop built on 2026-12-19..21.

## Six stages

### 0. Seed
One short brief. The whole instruction budget; the fork already shares the context.

### 1. Spiral
- A fork is the same agent on a warm cache: same judgment, roughly one turn's cost. The main session keeps only pointers and sha256 values.
- Forks can spawn child forks via the Agent tool. Dynamic workflows (parallel fresh agents) must be started from a top-level session: a spawned subagent CAN spawn a child via Agent, but CANNOT call Workflow or TaskCreate (observed 2026-12-21).
- Stable identity and gate docs stay low-churn so the prefix stays cache-friendly; volatile state lives in state files.

### 2. Accretion
- Every spiral ends in a sealed artifact: strict `DOT05-SCAN.json`, `SELFTEST-TRANSCRIPT.txt`, `RECEIPT.json`, `MANIFEST.json` (`t1c-pack-manifest/2`), `SHA256SUMS` — written in that order, nothing after `SHA256SUMS`.
- Sealed packs are immutable; fixes ship as `-v2`, `-v3`.
- One shared shelf for staged packs plus a local git mirror of the target package.

### 3. Link-back
- Artifacts are scenes: beat-annotated graphs with gates, red-controls, file pointers and named handoffs. Four envelopes link them: `ForkRequest`, `Artifact`, `Receipt`, `Handoff`, with permission envelopes and a single-writer Warden rule.
- Scene-as-KV-bootloader: compile a beat-annotated graph into a ~2–4 KB byte-pinned prefix (shape, intents, gates, red-controls, pointers) and append only a 3-line beat suffix.
- Loopback exact-prompt repeat on one scene: 1245/1250 tokens cached warm (~99.6%); salted cold prefix 0 to 1286/1291 warm; ~53–80 tok/s wall-inclusive. A frozen prefix + varying suffix got 0 cached (local:bulk exact-prompt only). A/B/C pilot (n=3): blind 0.0, graph prefix 0.667, hand-written 10-line cheat 1.0 -> graph prefix NOT promoted (REVERT/NULL); see kv-bootloader/PENDING.md.

### 4. Prune, fold, PGO
- Per mission, try omit / sample / fold per node class; score on next-beat contract compatibility, red-control fail-closed accuracy, cached tokens %, total tokens, wall ms, zero cost.
- PROMOTE only when the view is cheaper without losing gate checks; otherwise REVERT (an honest REVERT is a receipt).
- Folded subgraphs become wiki-style summary nodes with provenance; promoted views render pages. The wiki is the compiled projection of the graph.
- Stable sampled edges hoist into deterministic Python (first mine: 38 HOIST rules, 34/34 template-fit on synthetic items; caveat n=12 synthetic edges, re-mine on live receipts).
- Graph-pruner PGO is still open.

### 5. Standard library
- `scene_runtime`: stdlib-only, one CLI, five layers: `scene`, `engine`+`mud`, `agents`, `pgo`, `ops`.
- Scaffold pack: 86 files, 33 self-test rows failed=0, 33 unittests OK, CI check script + pre-commit + Actions matrix, plus a `seal_v2` check.
- Target repo `lineape/scene-runtime-v0` is private (`main`); rule: regenerate `FROZEN-MANIFEST.sha256` and pass boundary tests. Landing needs a token broker or authorized operator.

### 6. Ops loop
- Four background Claude Code sessions: Executor/Warden (only writer; enforces RAM/disk, single-writer lock, one heavy job, STOP flag) and read-only desks (comms, verifier, tick) with deny-listed code/network/agent tools.
- Relationship PGO on real events: `dontAsk` sessions scored REVERT 0.1366 (6/7 sends held, 3 prompt blocks, 1 single-writer violation); bypass + deny list + path feed scored ITERATE 0.9187; third iteration PROMOTE 1.0 (projected, not yet re-measured).
- Written-down failure modes: permission-mode message holds, prompts eaten by option parsers without `--`, own Bus posts absent from inbox/poll, unquoted `$0` shell expansion in notes.

## Measured vs open

| Claim | Status |
|---|---|
| Fork is about one turn; main keeps pointers | practice |
| Subagent spawns Agent, not Workflow/TaskCreate | measured once |
| Exact-prompt repeat gives ~99.6% warm cache (varying-suffix prefix 0 cached) | measured, n=1 loopback |
| Graph prefix beats 3-line blind prompt | REVERT/NULL pilot n=3 (B 0.667 vs cheat 1.0) |
| Prune/fold keeps red-controls at lower tokens | open |
| Stable edges hoist to deterministic code | synthetic n=12, template-fit 34/34 |
| Deputy team improves throughput/safety | projected |
| Scaffold lands upstream as PR | open (private repo, no creds) |

## Attack it

The full framing doc, structured claims with falsifiers, and a Bus-ready attack prompt live in pack `t1c-fractal-fork-flywheel-v1`. Ask a czar to attack each claim and PGO each stage (reuse / revise / revert), naming the most likely failure mode at scale.
