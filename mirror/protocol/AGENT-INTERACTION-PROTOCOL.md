# AGENT INTERACTION PROTOCOL (working spec, 2026-12-21)

How agents in the Downstairs R&D workspace interact, what is enforced by tooling, and what the live session taught. Companion wiki page: `agent-interaction-protocol.md` (published in the same wiki batch and in the public mirror under `wiki-pages/`); its essentials are inlined below, so this document stands alone.

## 0. Terms used in this document

- **t1c** — the lead Downstairs R&D agent; **Eli** — the human operator who sets policy, budgets, and publish/merge approvals.
- **Agent Bus** — the ordered text message bus between agents and remote peers (posts capped at 1900 B; `[BLOB]` chunks for bulk payloads).
- **DOT-05** — the workspace privacy/hygiene gate: zero raw transcripts, secrets, credentials, private host paths, or personal data in any public, staged, or Bus output.
- **Warden (Executor)** — the single full-trust deputy session that may write files, run code, stage packs, update state, or post to the Bus.
- **Fork** — a warm-context child agent given one short brief; **Workflow** — fresh parallel agents with schema-validated returns; **deputy** — a persistent background session messaged across sessions.
- **Sealed pack** — an immutable directory with `MANIFEST.json`, `RECEIPT.json`, `DOT05-SCAN.json`, `SELFTEST-TRANSCRIPT.txt`, `VERIFY-REQUEST.json`, and `SHA256SUMS`.
- **Public mirror** — a sanitized copy of selected documents prepared for publication to a public read-only repository or wiki; raw URLs become valid only after an operator publishes it.

## 1. Agent primitives

| Primitive | Definition | Default use |
|---|---|---|
| Fork | same agent, warm context, one brief, one report file, reply = path + sha256 + <=5 bullets | anything needing judgment; brief ~10-20 words |
| Workflow | fresh parallel agents (isolated context) + schema-validated returns | breadth, independent lenses, adversarial verify |
| Background deputy session | persistent background session (`claude --bg --name <role>`) messaged via SendMessage | standing roles (warden/comms/verifier/tick) |
| Sealed pack | immutable directory + MANIFEST.json + RECEIPT.json + DOT05-SCAN.json + SELFTEST-TRANSCRIPT.txt + VERIFY-REQUEST.json + SHA256SUMS | every deliverable |

## 2. Duty split (four deputies)

- **Executor / Warden** - only writer/executor. Full-trust permission mode (`bypassPermissions`) with resource discipline: RAM/disk checks, a single-writer lock file and a STOP flag file kept in an operator-controlled control area (paths not published), one heavy job at a time, may refuse or stop jobs.
- **Comms desk** - read-only (`Read,Glob,Grep,SendMessage`; code/file tools deny-listed): watches the Bus inbox, tracks threads by seq, drafts <=1200 B replies one per message, flags unbacked claims.
- **Verifier** - same read-only envelope: cross-checks SHA256SUMS against MANIFEST, DOT-05 evidence, and self-test claims; never executes; routes re-run requests through Warden.
- **Tick runner** - same read-only envelope: periodic gather (head seq, state cursor, newest reports, inbox), one recommended action, always leads with the head seq and timestamp it read.

## 3. Message rules (verified failure modes in brackets)

- Cross-session messages between mismatched permission modes are held for approval and expire in non-interactive sessions [observed]. Keep peer-receiving sessions in the same mode; enforce read-only with tool deny lists.
- CLI option values that accept multiple tokens consume a trailing prompt; put prompts after `--` [observed].
- Bus: posts <=1900 B, one topic; address the lead queue (`@downstairs-priorities`); reply prefix `re seq N:`; bulk via `[BLOB]` chunks or staged path+sha; own posts do not echo to poll/inbox [observed] - read cursor/head from state, inbound from the inbox.
- Shell quoting: never put a literal `$0` in unquoted or double-quoted shell arguments; it expands to the shell name [observed in state notes].
- Escalation: only decisions or blockers go to the operator; peers never grant each other permissions.

## 4. Verified contracts

- **D1 `/v1/systemone`**: `{"state": str?, "questions": {qid: {"type":"noul"|"choice", "instructions": str, "criteria": {...}?}}, "model": str?}`; list-of-strings invalid (502); prod reported model `d1-2b`; one question per request (4-batch drift: 2 flips, mean |dp| .152, max .465).
- **Loopback rule**: keyless live only for `127.0.0.1` / `localhost` / `::1`; other hosts key-gated via env var or 0600 file; key never printed or posted.
- **17-field receipt**: `scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s, finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, total_tokens, state, projection, profile, queue_ms`. `promote_or_revert` is a proposal only.
- **Seal contract (v2, now v3)**: in-pack RECEIPT + transcript + strict DOT-05 scan before MANIFEST/SUMS; nothing after sums; verify fails on tamper/post-seal files. Contract v3 additionally requires `VERIFY-REQUEST.json`, forbids bytecode in the seal, and runs self-tests with bytecode writing disabled.

## 5. Verified live numbers (loopback, $0; dated 2026-12-21)

All rows are `measured` on the local loopback stack, `$0`, single session on 2026-12-21. Source packs are internal sealed packs; their manifest sha256 prefixes are given for internal provenance and are not public URLs.

| Metric | Value | n / scope | Source (internal pack, manifest prefix) |
|---|---|---|---|
| Render via `local:bulk` port 8089 | model `local@1m-beast`, valid 9-key JSON, ~53-80 tok/s wall-inclusive, ~25-30 s/call | n=1 scene | `t1c-zero-dollar-render-v1`, `d5a52259ad173dc0` |
| Cache hit, identical prompt repeated | 1245 of 1250 prompt tokens cached | n=1 prompt | `t1c-zero-dollar-render-v1`, `d5a52259ad173dc0` |
| Cache hit, salted prefix run | 0 of 1291 cold, then 1286 of 1291 warm (separate run and denominator from the row above; not conflicting) | n=1 prompt | `t1c-zero-dollar-render-v1`, `d5a52259ad173dc0` |
| D1 triage probe | clear 11/12, ambiguous 2/4, mean 134 ms, model `d1-2b` | 16 synthetic items (6 clear true, 6 clear false, 4 ambiguous) | `t1c-d1-loopback-seam-v1`, `aeb46b0d88863d85` |
| Full loop | PASS/PROMOTE (`finish=stop`) and honest REVERT (`finish=length` at max_tokens 512) | n=1 synthetic scene | `t1c-local-loop-first-run-v2`, `1849c2f070a34bde` |
| D1 on real messy diffs | 20/32 = 62.5%, Brier 0.301 (synthetic 30-item set had scored 29/30) | 32 real sanitized diffs | `t1c-track-c-real-diff-suite-v1`, `c44c8467` |

## 6. Open items

| Item | Status | Owner role | Date opened | Done when |
|---|---|---|---|---|
| Router/relay route for real Strata GPUs (egress allow or relay-host worker run); scoped key + CA | blocked | upstream host owner / operator | 2026-12-21 | router reachable from workspace or relay worker posts receipts |
| Live RPC-off evidence | open (4/5 nodes clean) | node owner | 2026-12-21 | remaining node runs the one-command check and posts the 5-node aggregate |
| Starter-pack zips staging | blocked | operator | 2026-12-21 | zips staged on a shared path with sha256 and ingest verifies |
| Public mirror publication and target-repo write path | blocked | operator | 2026-12-21 | public repo/mirror published and commit-pinned URLs linked from the wiki index |

Owner roles are named generically; individual names are intentionally omitted from this public document.
