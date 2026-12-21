# Downstairs R&D Public Mirror Bundle (v4 refresh)

Status: measured — v3 published to public GitHub `lineape/scene-runtime-docs` at commit `12c611964ce212e079dbaa687366cbf3284ab925`; this v4 refresh (kv-bootloader honest negative, PGO playbook v2 x2, paid-panel results, time-budgeted-render spec, Bus digest index, and audit fixes) is commit-ready for the next push.
Built: 2026-12-21 (UTC) | Cost: $0.00 | Slug: `public-mirror-bundle-v4`

A sanitized, public-safe documentation mirror of the Downstairs R&D work on the Fractal Fork
Flywheel, agent interaction protocol, and the Scene Runtime standard-library proposal. It is
plain Markdown and JSON designed to be read over unauthenticated public HTTPS by any reader,
including a reader that cannot access the internal workspace, private repositories, or the Agent Bus.

## How to read this (for Gemini or any reader)

1. Start with this file and `STATUS.md` (provenance, status tag, origin sha256, and caveats per document).
2. For the thesis and its testable claims, read:
   - `flywheel/FRACTAL-FORK-FLYWHEEL.md` — the six-stage framing document.
   - `flywheel/ATTACKABLE-CLAIMS.json` — structured claims C1–C9 with evidence, falsifier, and attack prompt.
3. For working rules and observed failure modes, read `protocol/AGENT-INTERACTION-PROTOCOL.md`.
4. For the proposed standard-library package, read `stdlib/README.md` and `stdlib/ARCHITECTURE.md`.
5. For the Scene-as-KV-bootloader A/B result (honest negative, pilot n=3), read `kv-bootloader/PENDING.md` and `kv-bootloader/AB-RESULTS.md`.
6. For the PGO methodology, read `pgo/PGO-PLAYBOOK.md` (general) and `pgo/PGO-PLAYBOOK-SESSION-20261221.md` (tailored to this session's pieces).
7. For the paid independent-judge panel results (DeepSeek-flash vs D1-2b on Track C; DROP_POINTERS ablation), read `paid-panel/PAID-PANEL-2USD-REPORT.md`.
8. For the time-budgeted render design, read `time-budgeted-render/TIME-BUDGETED-RENDER.md`.
9. For the compact Bus digest index, read `digests/INDEX.md`.
10. For wiki-ready page drafts, read `wiki-pages/`.

### URL pattern (pin the commit)

Once pushed, every file is readable at a commit-pinned raw URL (v3 files are live at commit
`12c611964ce212e079dbaa687366cbf3284ab925`; use the latest commit after the v4 refresh is pushed):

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
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/flywheel/ATTACKABLE-CLAIMS.json
https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/wiki-pages/scene-runtime-stdlib-loop.md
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
| `kv-bootloader/PENDING.md` | open | Notes that no public-safe scene-kv-bootloader documentation existed at build time; pending sanitized summary. |
| `stdlib/README.md` | projected | Sanitized mirror of the `scene-runtime-v0` local scaffold README (layers, quick start, rules). Upstream landing is pending. |
| `stdlib/ARCHITECTURE.md` | projected | Sanitized mirror of the `scene-runtime-v0` local scaffold architecture (L0–L4 and boundaries). |
| `wiki-pages/fractal-fork-flywheel.md` | open | Wiki-ready draft for the flywheel framing. |
| `wiki-pages/agent-interaction-protocol.md` | measured | Wiki-ready draft for the agent interaction protocol. |
| `wiki-pages/scene-runtime-stdlib-loop.md` | open | Wiki-ready draft for the Scene Runtime stdlib proposal. |
| `wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | measured | Wiki-ready draft for the first zero-dollar local loop receipts (loopback, n=1, synthetic fixtures). |
| `tools/verify_bundle.py` | measured | Read-only bundle verifier with an offline self-test. |
| `MANIFEST.json` | measured | Machine-generated file ledger for this bundle. |
| `SHA256SUMS` | measured | Machine-generated checksums covering every file in this directory except itself, including `MANIFEST.json`. |

Wiki destination paths for the four drafts are listed in `STATUS.md` and `PUBLISH-RUNBOOK.md`.

## Provenance

- Sources: sealed pack `t1c-fractal-fork-flywheel-v1` (MANIFEST sha256
  `cdf43f3a5ebf1ac5ed2219cfa7bc9607c5001e437c4dc4ddf5d69213486be7f7`), sealed pack
  `t1c-upstream-pr-wiki-packet-v1` (MANIFEST sha256
  `dbc5f9c6d548af4e7628c298ad135c343eef70cfe09de5ad06567ff0d8500a25`), a local read-only mirror of
  `scene-runtime-v0` (`README.md`, `ARCHITECTURE.md`), and the session handoff refresh dated
  2026-12-21T05:10Z used for current facts only.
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
| Raw transcripts, Agent Bus logs, and internal handoff/state files | Contain internal channel details and are not sanitized for public reading. |
| Credentials, tokens, keys, private host paths, LAN IPs, and hostnames | Strict DOT-05 rule: public mirror must be clean. Placeholders are used where a path is needed for comprehension. |
| The reviewer audit reports and the parallel wiki single-page quick-PR | Those run as separate workstreams; this bundle does not duplicate or replace them. Reconcile before opening wiki changes. |
| Internal deputy role cards and operator runbooks | Operational details beyond the scope of the shared protocol summary. |

## Ownership and license

This bundle asserts no new license. Before making the repository public or folding pages into a
canonical wiki, the operator must confirm that the target repository's license, ownership, and
contribution rules permit publication of this text.
