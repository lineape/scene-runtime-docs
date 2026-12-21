# Status, Provenance, and Caveats — Public Mirror Bundle v3

Status of this file: measured (build-time inventory generated from disk hashes)
Built: 2026-12-21 (UTC) | Slug: `public-mirror-bundle-v3` | Cost: $0.00

This file records, for every document in the mirror, its status tag, the sha256 of the origin
file it was taken from, the sha256 of the bundled copy, its size, and its caveats. Origin shas
identify immutable sealed-pack content; where a copy was sanitized the bundle sha differs and the
exact change is stated.

## Status legend

| Tag | Meaning |
|---|---|
| `measured` | Backed by a live-local or offline run with recorded counts, hashes, or receipts on 2026-12-21. Usually n=1 or one session; caveats are recorded. |
| `projected` | A design, target layout, or forward-looking plan not yet validated upstream or at scale. |
| `open` | An unresolved claim, pending artifact, or publication step; may be falsified or revised. |
| `synthetic` | Depends on synthetic fixtures or a draft corpus rather than production data. No whole document is tagged `synthetic`; individual claims/receipts inside the documents are marked synthetic where applicable. |

## Document ledger

Origin labels: `flywheel-pack` = sealed pack `t1c-fractal-fork-flywheel-v1` (MANIFEST sha256
`cdf43f3a5ebf1ac5ed2219cfa7bc9607c5001e437c4dc4ddf5d69213486be7f7`); `packet` = sealed pack
`t1c-upstream-pr-wiki-packet-v1` (MANIFEST sha256
`dbc5f9c6d548af4e7628c298ad135c343eef70cfe09de5ad06567ff0d8500a25`); `repo-mirror` = local
read-only `scene-runtime-v0` mirror; `authored` = written for this bundle.

| Path | Status | Origin | Origin sha256 | Bundle sha256 | Bytes | Caveats |
|---|---|---|---|---|---|---|
| `README.md` | open | authored | n/a | `cfeb3bf86ef757268ea1d34a84c2f733ac37e371e4aae4698dc0e4eb448579e7` | 8619 | Reading guide and index; publication to a public URL is pending an operator action. URL examples use placeholders until published. |
| `STATUS.md` | measured | authored | n/a | self (recorded in `MANIFEST.json` and `SHA256SUMS`) | self | This provenance ledger; its own hash is not embedded in itself. |
| `PUBLISH-RUNBOOK.md` | open | authored | n/a | `fbb95f35efe7b1d47dd2c5f73921291e9068103a582137cfdc13adcd00c8df75` | 12917 | Operator command templates with placeholders; not executed by this pack. Requires repository/wiki write authority and owner approval before publication. |
| `flywheel/FRACTAL-FORK-FLYWHEEL.md` | open | flywheel-pack / `FRACTAL-FORK-FLYWHEEL.md` | `e591fa972fb3e177e68a1d7a00f91f975f97f2c64da3acddb5fa9133c5b3db5b` | `e591fa972fb3e177e68a1d7a00f91f975f97f2c64da3acddb5fa9133c5b3db5b` | 7666 | Unchanged copy. Framing synthesis, not new measurements; unmeasured claims are marked OPEN/PROJECTED. Loopback cache numbers are n=1 single scene; blind-vs-graph A/B and graph-pruner PGO were open at source time; C3 hoist evidence is synthetic n=12. |
| `flywheel/ATTACKABLE-CLAIMS.json` | open | flywheel-pack / `ATTACKABLE-CLAIMS.json` | `45d9ffd8fc502db2d9ebfe73b41bf6b91f22fac09205917b1ad8fa06630acf18` | `45d9ffd8fc502db2d9ebfe73b41bf6b91f22fac09205917b1ad8fa06630acf18` | 5934 | Unchanged copy. Doc-level tag `open` because most claims are open; per-claim statuses: C1, C2, C5, C7 OPEN; C3 SYNTHETIC_ONLY; C4 UNMEASURED; C6 PROJECTED (`measured:false`); C8 MEASURED_PARTIAL; C9 ANECDOTAL. Generated timestamp in the file is 2026-12-21T06:40:00Z. |
| `protocol/AGENT-INTERACTION-PROTOCOL.md` | measured | authored (v3 revision of packet copy) | n/a | `129f2b9d0b730343b7629624a78a984a8661fcd25e045f0a43a0ee1c471f1d54` | 7418 | v3 paid-review fixes: private path literals abstracted to an unpublished control area; companion note made standalone; glossary of terms added; measurements labelled with n/date/source pack manifest prefixes; cache rows split with denominators; open items given owner roles, dates and done criteria. Observations from one live session on 2026-12-21; loopback numbers n=1. |
| `kv-bootloader/PENDING.md` | open | scene-kv-bootloader source directory | n/a (no source doc); inspected code `5fbfc2faa629263043d739a639147ccaad3280528797605fc59eed1d9f1983a5`, specs `eeffd89daee4e6f692fc9847ecfadd956dc5d779b24cda19ba3aef305a87d42b` | `85b3be23f7d3ac050c6c98596bfa20ef0efd077b4e49788d3e416e67115d7c59` | 1299 | Placeholder note; only code and task fixtures existed at build time, with no public-safe documentation and an empty output directory. Code and fixtures are not included because the fixtures carry internal operational details. |
| `stdlib/README.md` | projected | repo-mirror / `README.md` | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | 1640 | Unchanged copy. P0 local scaffold (`v0.1.0a0 P0 scaffold`); upstream path and write access pending; not a released package. |
| `stdlib/ARCHITECTURE.md` | projected | repo-mirror / `ARCHITECTURE.md` | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | 2976 | Unchanged copy. Describes the intended L0–L4 package layout of the local scaffold; upstream landing open. Loopback literals (`127.0.0.1`, `localhost`, `::1`) are retained as loopback-only, not LAN addresses. |
| `wiki-pages/fractal-fork-flywheel.md` | open | flywheel-pack / `pages/fractal-fork-flywheel.md` | `875fbce115c669a38801f4f7edf03f1ae8075103c3410d2e7caee3861cdbeb53` | `875fbce115c669a38801f4f7edf03f1ae8075103c3410d2e7caee3861cdbeb53` | 4888 | Unchanged copy; 68 lines; 5 ratified tags; no bare wikilinks. Draft-for-review. A parallel single-page wiki quick-PR may target this page; reconcile before folding. |
| `wiki-pages/agent-interaction-protocol.md` | measured | authored (v3 revision of packet copy) | n/a | `f839430939767a81bd8bcf57d45d0edf243bd8f80958cc0d45bc78581dc1d48f` | 7366 | v3 paid-review fixes: glossary terms, measured/date/source labels, defined status labels, wiki cross-links marked as destinations pending publication, open-items table with owner roles/dates/criteria. 78 lines; 4 ratified tags; no bare wikilinks. |
| `wiki-pages/scene-runtime-stdlib-loop.md` | open | packet / `pages/scene-runtime-stdlib-loop.md` | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | 5452 | Unchanged copy; 59 lines; 5 ratified tags; no bare wikilinks. Draft-for-review. Wiki destination filename differs: `scene-runtime-stdlib-loop-proposal.md`. Proposal is unlanded; loopback evidence is n=1 and uses synthetic fixtures. |
| `wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | measured | packet / `pages/zero-dollar-local-loop-receipts-20261221.md` | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | 3754 | Unchanged copy; 58 lines; 5 ratified tags; no bare wikilinks. Draft-for-review. Live-local loopback receipts n=1; D1 probe used 16 synthetic items; scene was a synthetic rung-2 fixture. No multi-scene statistics, no cache-TTL bracket, no live router/GPU runs. |
| `tools/verify_bundle.py` | measured | authored | n/a | `a8fc38f78e645282f0167ef7301621c88a47113b386af748fb52d7989cf3b2e6` | 16275 | Read-only verifier; pure stdlib; zero `#`; zero bare `assert`; runs under `python3 -O -W error`. Offline self-test: 13 passed, 0 failed. Checks manifest/sums sets, public-safety scan, and wiki frontmatter/line/wikilink rules; it cannot attest remote publication or wiki catalog/link gates. |
| `MANIFEST.json` | measured | generated | n/a | self-excluded (sha in `SHA256SUMS`) | n/a | Lists the 14 content files in this directory with bytes, sha256, status, and origin; excludes `MANIFEST.json` and `SHA256SUMS`. |
| `SHA256SUMS` | measured | generated | n/a | not self-listed (outer sha recorded in the sealed-pack receipt) | n/a | 15 lines covering every file in this directory except itself, including `MANIFEST.json`. |

## Sanitization log

- `protocol/AGENT-INTERACTION-PROTOCOL.md`: v3 replaces the two private workspace path literals with an abstract description ("a single-writer lock file and a STOP flag file kept in an operator-controlled control area; paths not published"), and adds a glossary plus provenance labels. No private path literals remain.
- `wiki-pages/agent-interaction-protocol.md`: v3 applies the same review fixes to the wiki page (glossary, provenance labels, defined status labels, open-items table).
- All other source documents were copied byte-for-byte; their origin and bundle shas match above.
- Strict public-safety scan performed by `tools/verify_bundle.py`: zero hits for private absolute
  paths, home shorthand, credentials, email addresses, LAN IP ranges, or `.lan` hostnames.
- Loopback literals (`127.0.0.1`, `localhost`, `::1`) remain where the source measurements state
  the local test endpoint. They are loopback-only, not LAN or public addresses.
- No emails, secrets, tokens, raw transcripts, Agent Bus logs, binaries, or large corpora are
  included.

## v3 changes (paid two-axis review fixes)

The v2 bundle copies of `protocol/AGENT-INTERACTION-PROTOCOL.md` and `wiki-pages/agent-interaction-protocol.md` were revised in v3 to address the paid two-axis review findings (review report in internal pack `t1c-paid-panel-2usd-v1`): private path literals removed, companion dependency made standalone, undefined terms added to a glossary, measurements labelled with n/date/source provenance, cache numbers separated by run and denominator, and open items given owner roles, dates and done criteria. No other files changed except this ledger, `MANIFEST.json`, `SHA256SUMS`, and version strings.

## Snapshot facts used for consistency checks

Facts were checked against the session handoff refresh dated 2026-12-21T05:10Z (with later
same-day addenda to 05:47Z) and the two source packs; they are recorded here only so a reader can
tell what was current at build time:

- All reported live numbers are $0 local loopback runs on 2026-12-21; no paid calls are claimed in
  this bundle, and none were made to build it.
- Target repository `lineape/scene-runtime-v0` was not cloneable from the workspace at build time
  (private/404); the stdlib docs are from a local read-only mirror, and upstream landing is open.
- Real-GPU/router runs were blocked by sandbox egress and pending key/route arrangements; loopback
  proofs are single-scene and use synthetic fixtures.
- Read-only ggml RPC-off evidence was 4 of 5 nodes clean with one node pending at source time.
- The blind-vs-graph-prefix A/B and graph-pruner PGO were still open when the source documents
  were written; this bundle does not claim their outcomes.
- The sealed packs referenced here remain immutable internal artifacts; this mirror contains only
  public-safe extracted documents and is not a substitute for their full receipts.

## Verification summary (mirror level)

- Mirror content files: 14; total files in `mirror/`: 16 (including `MANIFEST.json` and `SHA256SUMS`).
- `SHA256SUMS`: 15 entries; covers all files except itself, including `MANIFEST.json`.
- Wiki drafts: 4; line counts 68, 63, 59, 58 (all <= 170); tags 5, 4, 5, 5 (all <= 6); zero bare
  wikilinks.
- `tools/verify_bundle.py --self-test`: 13 passed, 0 failed (exit 0).
- Policy scan: 0 hits. No paid calls, no Agent Bus posts, no network calls during curation.
- Pack-level seal (pack `MANIFEST.json`, `SHA256SUMS`, `DOT05-SCAN.json`, `RECEIPT.json`,
  `SELFTEST-TRANSCRIPT.txt`) lives at the pack root, outside `mirror/`, and is verified separately.
