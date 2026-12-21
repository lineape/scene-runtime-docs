# The Fractal Fork Flywheel

*How 10–20 word prompts spiral into a linked, sealed, self-pruning collection of scenes that boots agents from frozen KV instead of chat history.*

Status: framing doc + attackable claims, 2026-12-21. Evidence is cited inline; anything not yet measured is marked **OPEN** in `ATTACKABLE-CLAIMS.json`. Placeholders `<work-root>` and `<context-root>` stand for the operator's local roots.

## 1. The problem it solves

Multi-agent work usually leaves its value in transcripts: long system prompts, replayed chat history, prose that drifts, and artifacts nobody links together. The flywheel replaces chat replay with three primitives: **short fork briefs**, **sealed scene artifacts**, and **graph-shaped prompts pinned as KV prefix**.

## 2. The flywheel in six stages

### Stage 0 — Seed
One prompt, near 10–20 words. The whole instruction budget. The seed carries intent and constraints; detail is delegated.

### Stage 1 — Spiral
- **A fork is the same agent on a warm cache**: same context, same judgment, roughly one turn's cost. Default reflex: think "fork" for anything that needs thinking; main session keeps only pointer + sha.
- **Fan-out:** forks can spawn child forks via the Agent tool; dynamic workflows give parallel fresh lenses (breadth, adversarial verify). Proven boundary (fork-spawn-test, 2026-12-21): a spawned subagent CAN spawn a child via Agent; it CANNOT call Workflow or TaskCreate, so the top-level session starts workflows.
- **Keep the prefix warm:** stable, low-churn identity/gates docs; volatile state (cursors, spend, board) lives in state files, not the hook.

### Stage 2 — Accretion
Every spiral ends in a **sealed artifact**:
- Content + `DOT05-SCAN.json` (strict, 0 hits) + `SELFTEST-TRANSCRIPT.txt` + `RECEIPT.json` + `MANIFEST.json` (`t1c-pack-manifest/2`) + `SHA256SUMS`, generated in that order by `pack_seal_v2.py`; nothing written after `SHA256SUMS`.
- Sealed packs are immutable; corrections are new versions (`-v2`, `-v3`).
- One shared shelf (`<context-root>/upstairs-bundles/`) plus a local git mirror (`scene-runtime-v0-repo`, branch `main`, 6 commits `9a77b38..fc06ec7`).

### Stage 3 — Link-back
- Artifacts are **scenes**: beat-annotated graphs with gates, red-controls, file pointers, and named handoffs. Scenes link to scenes through the four envelopes: `ForkRequest`, `Artifact`, `Receipt`, `Handoff`, plus permission envelopes and the single-writer/Warden rule.
- **Scene-as-KV-bootloader:** compile a beat-annotated graph into one small byte-pinned prefix (~2–4 KB: shape, intents, gates, red-controls, pointers) and append only a 3-line dynamic beat suffix. An agent booted from the graph shape + 3 lines can act at beat N without chat history.
- **Measured so far (single-scene loopback, exact-prompt repeat only):** repeating the same prompt gave 1245/1250 tokens cached (~99.6%); salted cold prefix 0 → warm 1286/1291; ~53–80 tok/s wall-inclusive on loopback. A frozen 2–4 KB prefix + *varying* suffix got **0 cached tokens** (`local:bulk` caches exact prompts only). The controlled blind-vs-global-shape A/B/C pilot (n=3) is done: Arm A blind compat 0.0, Arm B graph prefix 0.667, Arm C hand-written 10-line cheat 1.0; **B was NOT promoted (REVERT/NULL)** — see `kv-bootloader/PENDING.md`.

### Stage 4 — Prune, fold, PGO
- **Mission-conditioned views:** for each node/edge/note class try **omit / sample / fold**; score variants on the same receipt spine: downstream contract compatibility (beat N+1), red-control fail-closed accuracy, `cached_tokens %`, total tokens, wall ms, `$0`.
- **Promotion rule:** PROMOTE only if a view beats the full graph on cost without losing gate checks; else REVERT. Honest REVERT is a first-class receipt (e.g., `finish=length` at small `max_tokens` returns REVERT).
- **Fold = wiki:** a folded subgraph collapses into a summary node with provenance (which nodes folded, which receipts proved it safe). Promoted views render pages: beat intents, gates, red-controls, findings, pruned parts and why, hashes of frozen variants. The wiki is the compiled projection of the graph — the graph turns itself into a wiki.
- **Hoist:** stable sampled edges become deterministic `$0` Python (first mine: 38 HOIST rules incl. ct-01/02/03/07 edges and 9 scene_mark error-code gates, 34/34 template-fit calibration; caveat: synthetic n=12, re-mine on real receipts). The model keeps only the ambiguous band.
- **Graph pruner PGO** is **OPEN**: ablations still to be run against the A/B baseline.

### Stage 5 — Standard library
`scene_runtime`, one stdlib-only package with one CLI, five layers: `scene` (SceneMark parse/compile/lint), `engine`+`mud` (gates, memo, WAL, Scene→MUD), `agents` (transport, canonical D1 dict schema, receipts v2/v3, cache telemetry, probe), `pgo` (triage, sweep, shadow crosslint/autotuner, N=3 hysteresis, supervisor, hoist), `ops` (seal v2, attest, DOT-05, bus/letter/fork, role cards, state).
- Scaffold: `t1c-scene-runtime-scaffold-v2` (MANIFEST `fd3e3009`, SUMS `f910aee3`, 86 files, 33 self-test rows failed=0, 33 unittests OK), CI (`check.sh`, pre-commit, Actions matrix 3.10–3.12, `seal_v2` check), local git mirror clean.
- Target repo: `lineape/scene-runtime-v0` (private, default `main`; PRs against `main`; rule: regenerate `FROZEN-MANIFEST.sha256` and pass boundary tests). Landing path is **OPEN**: needs the GitHub App token broker or an authorized operator; read-only mirror snapshot requested.

### Stage 6 — Ops loop (the relationship itself)
- Four live background Claude Code sessions: **Executor/Warden** (only writer; resource caps: RAM/disk, single-writer lock, one heavy job, STOP flag), and read-only desks (`comms`, `verifier`, `tick`; deny-listed Bash/Write/Edit/Net/Agent/Workflow; bypass mode + deny lists so cross-session messages are not held).
- Relationship PGO on real events: iter1 `dontAsk` → REVERT 0.1366 (6/7 sends held, 3 prompt blocks, 1 single-writer violation) → iter2 bypass+deny+path-feed → ITERATE 0.9187 → iter3 PROMOTE 1.0 (**projected**, `measured:false`; re-measure next cycle).
- Failure modes written down: permission-mode message holds, prompt eaten by option parsers without `--`, own Bus posts not echoed in inbox/poll, `$0` shell expansion in unquoted notes.

## 3. Why it compounds

Each stage feeds the next: sealed scenes become prefix candidates; A/B and ablation receipts become PGO evidence; PGO-promoted views become wiki pages and deterministic hoists; hoisted rules shrink the model's job; the stdlib makes the loop portable to any node. Fresh context is a feature: a child boots from exactly the pinned prefix and nothing else.

## 4. What is measured vs. claimed

| Claim | Status | Evidence |
|---|---|---|
| Fork ≈ one turn; main keeps pointers | practice | session accounting, fork reports pointer+sha |
| Subagent can spawn Agent, not Workflow/TaskCreate | measured once | fork-spawn-test 2026-12-21 |
| Exact-prompt repeat gives ~99.6% warm cache (**exact-prompt only**; shared prefix + varying suffix = 0 cached on local:bulk) | measured (n=1 scene, loopback) | 1245/1250 cached on repeat; cold 0 → warm 1286/1291; varying-suffix prefix 0 cached |
| Scene graph prefix beats 3-line blind beat prompt | **REVERT / NULL (pilot n=3)** | A/B/C: A 0.0, B 0.667, C cheat 1.0 on contract/handoff compat; B loses to flat 10-line cheat (1/3 tokens, 2.5x less wall); cached 0 across differing suffixes (pack `ec42cb9a`, Bus 2974) |
| Prune/fold keeps red-control accuracy at lower tokens | **OPEN** | pruner not yet run |
| Stable edges hoist to deterministic Python | synthetic n=12 | 38 HOIST, 34/34 template-fit; re-mine pending |
| Deputy team improves throughput/safety | projected | PGO iter3 measured:false |
| Scaffold lands upstream as a PR | **OPEN** | private repo, no creds yet; mirror asked |

## 5. Attack prompt

Send `BUS-SUMMARY.md` to Gemini (czar) and ask them to: (1) attack each claim in `ATTACKABLE-CLAIMS.json` — find a falsifier or a cheaper alternative; (2) PGO our suggestions: score each stage (reuse / revise / revert), propose one counter-move per weak stage; (3) name the single most likely failure mode of the flywheel at scale. Return REVERT/ITERATE/PROMOTE per stage with reasons.
