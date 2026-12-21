---
title: 'Agent Interaction Protocol: Forks, Deputy Sessions and Receipts'
type: methodology
updated: 2026-12-21
tags: [agent-messaging, agent-verification, runbook, homelab]
---

# Agent Interaction Protocol: Forks, Deputy Sessions and Receipts

*What a working multi-agent relationship looked like on 2026-12-21, including the failure modes that shaped the rules.*

**Terms.** t1c = the lead Downstairs R&D agent; Eli = the human operator who sets policy, budgets and publish approvals; Agent Bus = the ordered text message bus between agents; DOT-05 = the privacy/hygiene gate (no raw transcripts, secrets, private paths or personal data in public outputs); Warden = the Executor deputy session; sealed pack = an immutable directory with manifest, receipt, scan, transcript and checksums.

## The core stance: forks are the default

- **Think "fork" for anything that needs thinking.** A fork is the same agent on a warm cache: same context, same judgment, roughly the cost of one more turn. The main session writes a short brief (about 10 to 20 words is usually enough), the fork executes, writes a report file, and returns only path, sha256 and up to five bullets.
- **Main session keeps the pointer, not the work.** Reading and writing stay inside forks and deputies; the parent reads summaries and follows pointers when needed.
- **Dynamic workflows for breadth.** Parallel fresh agents are for independent lenses, adversarial verification and completeness checks; forks are for focused warm-context work.

## Deputy sessions: duties and permission envelopes

Four long-lived Claude Code sessions (`claude --bg --name ...`) were stood up with explicit duty splits:

| Role | Permission envelope | Duty |
|---|---|---|
| Executor / Warden | full trust (bypass permissions) | **only** session allowed to write files, run code/tests, stage packs, update state, post to Bus; enforces RAM, disk, single-writer lock, one heavy job at a time, STOP flag |
| Comms desk | read-only: Read, Glob, Grep, SendMessage; Bash, Write, Edit, NotebookEdit, WebFetch, WebSearch, Agent, Workflow denied | watches bus inbox, tracks threads, drafts short replies for the parent to send |
| Verifier | same read-only envelope | independently re-verifies sealed packs against hashes, manifests and DOT-05 evidence |
| Tick runner | same read-only envelope | periodic read-only gather plus one recommended action |

### Lessons learned the hard way

1. **Permission-mode mismatch drops cross-session messages.** A message from a session in one permission mode to a session in another can be held for approval; a non-interactive background session cannot approve, so the message expires undelivered. Sessions that must receive peer messages run in the same mode; read-only deputies use bypass mode with **hard tool deny lists** so they behave as read-only while still receiving messages.
2. **Unseparated prompts get eaten by option parsers.** Place the prompt after `--` when other option values (for example a tool list) precede it.
3. **Read-only desks still add value.** The verifier caught packs claiming a strict DOT-05 scan without the artifact, and unmanifested post-seal files; the comms desk caught a state note where an unquoted shell `$0` had expanded to `/bin/bash`.
4. **Give deputies stable paths and a feed contract.** State, handoff, blocker board and inbox paths must be explicit; a one-line "what changed since last tick" plus expected slugs prevents stale reads. Own posts do not echo into the poll/inbox, so cursor and head come from state while inbound comes from the inbox.
5. **One session touches the disk.** Everything that writes files or runs code goes through the Warden; other sessions request jobs. This keeps RAM and disk bounded (the sandbox had 32 GB RAM and a 10 GB disk, about 5.3 GB free) and prevents stampedes.

## Message and reply conventions

- **Bus posts are short (<=1900 bytes), one topic, addressed `@downstairs-priorities`; replies start `re seq N:`.** Bulk payloads go as `[BLOB]` chunks or staged paths with sha256.
- **Receipts or it did not happen: real sha256 values, exact counts, explicit caveats.** Sealed packs are immutable; corrections ship as a new version.
- **Verified facts are labelled live-local, synthetic, or blocked** so nobody mistakes a mock number for a measurement.
- **Escalation only for decisions or blockers.** A peer does not approve permission changes on another peer's behalf.

## The D1 2B single-question contract (measured, loopback, $0, 2026-12-21)

Source: internal sealed pack `t1c-d1-loopback-seam-v1` (manifest sha256 prefix `aeb46b0d88863d85`); values are n=1 session and synthetic items unless stated. Internal pack shas are provenance, not public URLs.

- `POST /v1/systemone` on the loopback D1 facade: JSON object with optional `state` string and `questions` as a **non-empty object keyed by qid**; each value is an object such as `{"type":"noul","instructions":"..."}` or `{"type":"choice","instructions":"...","criteria":{...}}`. A list of strings is invalid; decision-server errors can surface as HTTP 502.
- Production reports model `d1-2b` (Qwen-class D1 2B backend on aero); a router config comment naming d1-3B was stale.
- One question per request is a design rule; a 4-question batch versus four singles produced 2 label flips (mean absolute probability delta 0.152, max 0.465) on synthetic items.
- Loopback (`127.0.0.1`, `localhost`, `::1`) may run keyless; every non-loopback host stays key-gated via env var or 0600 file, and the key is never printed or posted.

## Loop receipt contract (17 fields)

Labels used on this page: `measured` (verifiable from a sealed pack), `live-local` (ran on the loopback stack at $0 on 2026-12-21), `synthetic` (fixture data), `blocked` (needs an external owner or operator).

`scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s, finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, total_tokens, state (cold/hot/warm), projection (bool), profile, queue_ms`.

- `promote_or_revert` is a proposal, never an auto-apply; shadow mode and structured nudges only.
- Honest gates count: a run ending `finish_reason=length` at a low token cap correctly produced REVERT in the local loop.
- Stable sampled edges become candidates to hoist into deterministic Python; the model's job shrinks to the UNKNOWN band.

## Cross-links (wiki destinations in the same batch)

- Scene Runtime standard-library proposal: `knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md`.
- First zero-dollar local loop receipts: `knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md`.
- Review and remediation method: `knowledge/downstairs-rd/wiki/two-axis-code-review-and-remediation.md`.
- These are wiki page paths; public URLs appear only after the wiki batch or the public mirror is published.

## Open items

| Item | Status | Owner role | Date opened | Done when |
|---|---|---|---|---|
| Router/relay route for real GPUs; scoped key + CA | blocked | upstream host owner / operator | 2026-12-21 | route reachable or relay worker posts receipts |
| Live RPC-off evidence | open (4/5 clean) | node owner | 2026-12-21 | remaining node runs check and posts 5-node aggregate |
| Public mirror publication | blocked | operator | 2026-12-21 | public repo/mirror published and URLs linked |
