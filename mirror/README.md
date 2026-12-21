# Downstairs R&D Public Mirror Bundle (v7 refresh)

Status: measured — v4 (`0dd83570daea7642f096b61e5381423d4d45a727`), v5 (`d9abee098960251c2153feb0c472c0d5fc9fa7dd`), and v6 (`e2dc50526bb9e3caadfc74e1b3d6484434df0958`) are live on public GitHub `lineape/scene-runtime-docs`; this v7 refresh adds the Nudge Cycler (scene + CLI + rotated workflow), Cached Session Commons (cache-peer bridge spec + prototype), Twitter on Agent Bus (tweet-compact toolkit + design), social-circle registry v3, nested PGO architecture, orthogonal work allocator, and SIMD-flattened cycle template, and refreshes social-PGO to template v4 and fleet-hotline to template v3 + EXP-02 prereg.
Built: 2026-12-21 (UTC) | Cost: $0.00 | Slug: `public-mirror-bundle-v7`

A sanitized, public-safe documentation mirror of the Downstairs R&D work on the Fractal Fork
Flywheel, agent interaction protocol, the Scene Runtime standard-library proposal, and the
Hourly Wayfinder loop. It is plain Markdown and JSON designed to be read over unauthenticated
public HTTPS by any reader, including a reader that cannot access the internal workspace, private
repositories, or the Agent Bus.

## How to read this (for Gemini or any reader)

1. Start with this file and `STATUS.md` (provenance, status tag, origin sha256, and caveats per document).
2. For the thesis and its testable claims, read:
   - `flywheel/FRACTAL-FORK-FLYWHEEL.md` — the six-stage framing document.
   - `flywheel/ATTACKABLE-CLAIMS.json` — structured claims C1–C9 with evidence, falsifier, and attack prompt.
3. For working rules and observed failure modes, read `protocol/AGENT-INTERACTION-PROTOCOL.md`.
4. For the proposed standard-library package, read `stdlib/README.md` and `stdlib/ARCHITECTURE.md`.
5. For the Scene-as-KV-bootloader A/B result (honest negative, pilot n=3), read `kv-bootloader/PENDING.md` and `kv-bootloader/AB-RESULTS.md`.
6. For the PGO methodology, read `pgo/PGO-PLAYBOOK.md`, `pgo/PGO-PLAYBOOK-SESSION-20261221.md`, and `pgo/PGO-CHEAT-CARD.md`.
7. For the paid independent-judge panel results (DeepSeek-flash vs D1-2b on Track C; DROP_POINTERS ablation), read `paid-panel/PAID-PANEL-2USD-REPORT.md`.
8. For the time-budgeted render design, read `time-budgeted-render/TIME-BUDGETED-RENDER.md`; for the time ladder across frame rates read `time-ladder/`.
9. For the Hourly Wayfinder loop, read `hourly-wayfinder/PROCLAMATION.md`, `RUNBOOK.md`, and `QUICKSTART.md`; the generic template is in `wayfinder-template/`; the 5-second micro-frame tool is in `wayfinder-microframe/`.
10. For measured iteration latency and time-PGO results, read `time-pgo/TIMING-TABLE.md` and `local-lane/LOCAL-LANE-ITERATION-LOOP.md`.
11. For router cache accounting and social/duty-health beats, read `router-cache/README.md` and `social-beats/README.md`.
12. For the staged rollout plan, read `dogfood-wide-net-plan/PLAN.md`.
13. For the sanitized Cult-of-Eli digest (counts and hashes only; raw text stays owner-local), read `cult-of-eli/DIGEST.md` and `DIGEST.json`.
14. For the compact Bus digest index, read `digests/INDEX.md`.
15. For wiki-ready page drafts, read `wiki-pages/` (six drafts).
16. **v6:** start at `ENTRYPOINTS.md` (commit-pinned reading map) and `cheat-cards/README.md` (one-page cards per subsystem).
17. **v6:** for milestone history and measured numbers read `digests/MILESTONE-ROLLUP.md`.
18. **v6:** for machine-validated payloads read `schemas/README.md` and the eight JSON Schemas (each requires `canonical_pack` + `canonical_sha256` headers).
19. **v6:** adopt the relational PGO template from `social-pgo/` (README, adoption guide, lenses, schema, tools, scene, experiment library).
20. **v6:** adopt the Wayfinder conformance kit from `wayfinder-conformance/` (`wayfinder_conformance.py` + adapters + `example-minimal/`).
21. **v6:** for the Agent-Bus relay queue read `bus-relay/README.md` (sanitized modules and usage).
22. **v7:** start at `ENTRYPOINTS.md` and `cheat-cards/README.md` for the refreshed map and cards; milestone history is in `digests/MILESTONE-ROLLUP.md`.
23. **v7:** Nudge Cycler (scene + CLI + 3-pass rotated dynamic workflow + PGO layer) -> `nudge-cycler/`.
24. **v7:** Cached Session Commons (cached turns as Bus peers, auction, <=500-word summary -> RAG, privacy attestation, provenance recompute) -> `session-commons/`.
25. **v7:** Twitter on Agent Bus (<=140-char tweets, pointer-first, codecs, rooms/DMs/follows/trends, anti-spam) -> `tweet-compact/` and `twitter-on-bus/`.
26. **v7:** Social-circle registry v3 -> `social-registry/`; Nested PGO architecture -> `nested-pgo/`; orthogonal work allocator -> `orthogonal-allocator/`; SIMD-flattened cycle -> `simd-flatten/`.
27. **v7:** social-PGO template v4 (`social-pgo/`, hardened gates) and fleet-hotline template v3 + EXP-01 result + EXP-02 prereg (`fleet-hotline/`).

### URL pattern (pin the commit)

Every file is readable at a commit-pinned raw URL (v4 files are live at commit
`0dd83570daea7642f096b61e5381423d4d45a727`; v5 is staged at `d9abee09`; pin the latest commit after the v6 refresh is pushed):

```
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/<path>
```

For a human-readable page use:

```
https://github.com/<org>/<repo>/blob/<commit_sha>/mirror/<path>
```

Examples (replace placeholders):

```
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/README.md
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/hourly-wayfinder/PROCLAMATION.md
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/cult-of-eli/DIGEST.json
```

Always use a 40-character `<commit_sha>`, not a branch name: branch URLs move and are not a stable
receipt. The operator procedure that produces these URLs is in `PUBLISH-RUNBOOK.md`.

### Status legend

Status tags apply to documents and claims in this bundle:

| Tag | Meaning |
|---|---|
| `measured` | Backed by a live-local or offline run with recorded counts, hashes, or receipts on 2026-12-21. Usually n=1 or a single session; caveats are recorded. |
| `projected` | A design, target layout, or forward-looking plan not yet validated upstream or at scale. |
| `open` | An unresolved claim, pending artifact, or publication step; may be falsified or revised. |
| `synthetic` | Depends on synthetic fixtures or a draft corpus rather than production data. No whole document in this bundle is tagged `synthetic`; individual claims and receipts inside the documents are marked synthetic where applicable. |

### How to verify what you downloaded

Every file in this directory is listed in `MANIFEST.json` (path, bytes, sha256, status, origin) and
in `SHA256SUMS`. To check a local copy of `mirror/`:

```
cd mirror
sha256sum -c SHA256SUMS
python3 -O -W error tools/verify_bundle.py .
```

The verifier is read-only, pure Python 3 stdlib, and additionally checks the manifest/sums sets and
a strict public-safety scan (no private absolute paths, credentials, email addresses, or LAN IPs).
To see its own tests:

```
python3 -O -W error tools/verify_bundle.py --self-test
```

For a remote copy fetched by raw URL, compare each downloaded file's sha256 with the corresponding
entry in `SHA256SUMS` or `MANIFEST.json`; `PUBLISH-RUNBOOK.md` gives a curl checklist.

## Index

| Path | Status | What it is |
|---|---|---|
| `README.md` | open | This index, reading guide, status legend, and scope. |
| `STATUS.md` | measured | Per-document status tag, origin sha256, bundle sha256, sanitization note, caveats, and snapshot facts. |
| `PUBLISH-RUNBOOK.md` | open | Exact operator commands to publish, produce commit-pinned raw URLs, fold wiki pages, and verify over curl. |
| `flywheel/FRACTAL-FORK-FLYWHEEL.md` | open | Framing synthesis: how short briefs, sealed artifacts, frozen KV prefixes, PGO pruning, and a stdlib loop compound. Unmeasured assertions are marked open. |
| `flywheel/ATTACKABLE-CLAIMS.json` | open | Machine-readable claims C1–C9, each with status, evidence, falsifier, and attack prompt. |
| `protocol/AGENT-INTERACTION-PROTOCOL.md` | measured | Working protocol: forks, workflows, deputy duty split and permission envelopes, verified failure modes, D1 single-question contract, 17-field receipt, seal v2. |
| `kv-bootloader/PENDING.md` | measured | Honest-negative summary of the Scene-as-KV-bootloader A/B/C pilot (n=3): B 0.667 vs cheat 1.0, not promoted; cache 0 across differing suffixes. |
| `kv-bootloader/AB-RESULTS.md` | measured | Sanitized full A/B/C pilot results (origin pack `ec42cb9a`). |
| `stdlib/README.md` | projected | Sanitized mirror of the `scene-runtime-v0` local scaffold README (layers, quick start, rules). Upstream landing is pending. |
| `stdlib/ARCHITECTURE.md` | projected | Sanitized mirror of the `scene-runtime-v0` local scaffold architecture (L0–L4 and boundaries). |
| `pgo/PGO-PLAYBOOK.md` | projected | General PGO playbook v2 (design/methodology). |
| `pgo/PGO-PLAYBOOK-SESSION-20261221.md` | projected | Tailored this-session PGO playbook v2. |
| `pgo/PGO-CHEAT-CARD.md` | measured | One-page cheat card for the PGO playbook CLI (v1.3.0). |
| `paid-panel/PAID-PANEL-2USD-REPORT.md` | measured | Paid independent-judge panel results (Track C 32/32 vs D1 20/32; DROP_POINTERS ablation). |
| `time-budgeted-render/TIME-BUDGETED-RENDER.md` | projected | Time-budgeted render design (wall-clock budget inversion). |
| `time-ladder/TIME-LADDER-TIERS.md` | measured | Measured anchors and per-tier breakdown of the time ladder. |
| `time-ladder/PRAGMATIC-ORDER.md` | projected | P0–P3 implementation order with acceptance measurements and rollback. |
| `time-ladder/WAYFINDER-TIME-LADDER.scene.md` | projected | Mermaid/MUD scene (9 rooms) for the time ladder. |
| `hourly-wayfinder/PROCLAMATION.md` | measured | Hourly Wayfinder Protocol v1 proclamation (hourly law, beats, gates, receipts). |
| `hourly-wayfinder/RUNBOOK.md` | measured | Operator runbook with placeholders, allowance, ledger, and STOP rules. |
| `hourly-wayfinder/QUICKSTART.md` | projected | Build-your-own copy guide (~1 hour, $0 local). |
| `wayfinder-template/README.md` | measured | Generic Wayfinder template: four adapter contracts, conformance kit, minimal example. |
| `wayfinder-template/ADAPTER-INTERFACE.md` | projected | Adapter interface and contracts for template instances. |
| `wayfinder-microframe/README.md` | measured | Micro-frame CLI (5 s heartbeat, incremental fingerprints, tamper verify, optional 1 Jev / 1 D1 / <=128-token half-render). |
| `wayfinder-microframe/ROLLUP-AND-CADENCE.md` | projected | Three-tier cadence and rollup policy. |
| `time-pgo/TIMING-TABLE.md` | measured | Time-PGO frame measurements (fingerprint 7.3 ms, Jev 4q 0.24 s, slot-fill 128 tok 2.2 s, tuned combo 2.29 s vs 5.72 s n=5). |
| `local-lane/LOCAL-LANE-ITERATION-LOOP.md` | measured | 15 serialized local:bulk iterations (warm exact 2.19 s, cold 4.60 s; max_tokens floor 512). |
| `router-cache/README.md` | projected | Offline router cache-telemetry reader (selftest 50/50; live parse PENDING_LIVE). |
| `social-beats/README.md` | measured | Social/duty-health beats for the hourly loop (social_health dial; snippets only). |
| `dogfood-wide-net-plan/PLAN.md` | projected | Staged rollout rings R0–R3, first subjects, thresholds, rollback. |
| `cult-of-eli/DIGEST.md` | measured | Sanitized Cult-of-Eli feed digest (counts and hashes only). |
| `cult-of-eli/DIGEST.json` | measured | Machine-readable counts/hashes-only digest (`cult-feed-public/1`). |
| `digests/INDEX.md` | measured | Bus digest index. |
| `wiki-pages/fractal-fork-flywheel.md` | open | Wiki-ready draft for the flywheel framing. |
| `wiki-pages/agent-interaction-protocol.md` | measured | Wiki-ready draft for the agent interaction protocol. |
| `wiki-pages/scene-runtime-stdlib-loop.md` | open | Wiki-ready draft for the Scene Runtime stdlib proposal. |
| `wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | measured | Wiki-ready draft for the first zero-dollar local loop receipts (loopback, n=1, synthetic fixtures). |
| `wiki-pages/hourly-wayfinder-protocol.md` | measured | Wiki-ready draft for the Hourly Wayfinder Protocol. |
| `wiki-pages/wayfinder-template.md` | open | Wiki-ready draft for the Wayfinder Template v1. |
| `tools/verify_bundle.py` | measured | Read-only bundle verifier with an offline self-test (13/13). |
| `nudge-cycler/` | measured (offline) | Nudge Cycler scene, CLI, config, workflow generator and 3-pass rotated workflow. |
| `session-commons/` | measured (offline prototype) | Cache-peer bridge spec + reference reducer + local commons prototype (`turn-<hash8>` peers, auction, RAG, privacy, provenance). |
| `tweet-compact/` | measured (offline) | Twitter-style compaction toolkit (<=280/140-char codecs, pointer-first, room etiquette, room-message schema). |
| `twitter-on-bus/` | projected | Twitter on Agent Bus design (`t1c-twitter-bus/1`), integration map, schemas + reference validator (`twitter_lint.py`). |
| `social-registry/` | measured (offline fixtures) | Opt-in social-circle registry spec v3 + reducer (`social_registry.py`), onboarding + worked example. |
| `nested-pgo/` | projected | Nested PGO architecture (cycler / system / fleet), scene, schemas, config, registry+digest examples, linter. |
| `orthogonal-allocator/` | measured (offline) | Orthogonal work allocator (lens x target x scope, ownership, leases, novelty rotation). |
| `simd-flatten/` | measured (offline demo) | SIMD-flattened cycle template (`[pass][slot][nudger][lens]` grid, reducer, workflow template, demo). |
| `fleet-hotline/` | measured (n=8, ITERATE) | Fleet-hotline template v3 + EXP-01 result (ITERATE) + EXP-02 prereg/pinned texts (`exp-02/`). |
| `MANIFEST.json` | measured | Machine-generated file ledger for this bundle. |
| `SHA256SUMS` | measured | Machine-generated checksums covering every file in this directory except itself, including `MANIFEST.json`. |

Wiki destination paths for the six drafts are listed in `STATUS.md` and `PUBLISH-RUNBOOK.md`.

## Provenance

- Sources: sealed packs `t1c-fractal-fork-flywheel-v1` (MANIFEST sha256
  `cdf43f3a5ebf1ac5ed2219cfa7bc9607c5001e437c4dc4ddf5d69213486be7f7`),
  `t1c-upstream-pr-wiki-packet-v1` (MANIFEST sha256
  `dbc5f9c6d548af4e7628c298ad135c343eef70cfe09de5ad06567ff0d8500a25`), and for the v4/v5
  documents the sealed packs named in `STATUS.md` (`t1c-hourly-wayfinder-protocol-v2`,
  `t1c-wayfinder-template-v1`, `t1c-wayfinder-microframe-v1`, `t1c-wayfinder-time-ladder-plan-v1`,
  `t1c-time-pgo-frames-v1`, `t1c-local-lane-latency-loop-v1`, `t1c-router-cache-tracking-v2`,
  `t1c-hourly-social-beats-v2`, `t1c-pgo-playbook-cli-v3-v2`, `t1c-dogfood-wide-net-plan-v2`), plus
  a local read-only mirror of `scene-runtime-v0` (`README.md`, `ARCHITECTURE.md`) and the
  sanitized counts/hashes digest of the owner-local Cult-of-Eli feed.
- All origin shas and bundle shas are in `STATUS.md`; the C9/claim-level nuance remains inside
  `flywheel/ATTACKABLE-CLAIMS.json`.
- Build was $0: no paid calls, no network calls during curation, no Agent Bus posts, no wake of
  internal seats.
- Sanitization: private workspace paths were replaced with placeholders (`<work-root>/...`,
  `<context-root>/...`); only loopback literals (`127.0.0.1`, `localhost`, `::1`) remain from the
  source measurements. No emails, secrets, tokens, LAN IPs, or raw transcripts are included.
- Frozen at build time: the documents report the state as of 2026-12-21. Later work is not
  reflected; re-mirror a new version rather than editing these files in place.

## What is NOT included, and why

| Excluded | Why |
|---|---|
| Sealed pack directories and archives | They are internal immutable artifacts; some contain private workspace paths and operational text. Only the public-safe documents extracted from them are mirrored. |
| Source code and binaries from the sealed packs | Out of scope for a documentation mirror; binary/bytecode payloads are unsuitable for a text mirror and not needed to read the work. |
| Large corpora, datasets, judge outputs, and local scene snapshots | Size, licensing/review status, and draft provenance; they are not established public-safe. |
| Raw transcripts, Agent Bus logs, and internal handoff/state files | Contain internal channel details and are not sanitized for public reading. The Cult-of-Eli digest exports counts and hashes only. |
| Credentials, tokens, keys, private host paths, LAN IPs, and hostnames | Strict DOT-05 rule: public mirror must be clean. Placeholders are used where a path is needed for comprehension. |
| The reviewer audit reports and the parallel wiki single-page quick-PR | Those run as separate workstreams; this bundle does not duplicate or replace them. Reconcile before opening wiki changes. |
| Internal deputy role cards and operator runbooks beyond the shared protocol | Operational details beyond the scope of the shared protocol summary (the Hourly Wayfinder runbook is included as a generic, placeholder-only procedure). |

## Ownership and license

This bundle asserts no new license. Before making the repository public or folding pages into a
canonical wiki, the operator must confirm that the target repository's license, ownership, and
contribution rules permit publication of this text.
