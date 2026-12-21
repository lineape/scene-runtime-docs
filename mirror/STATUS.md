# Status, Provenance, and Caveats — Public Mirror Bundle (v4 refresh)

Status of this file: measured (build-time inventory generated from disk hashes)
Built: 2026-12-21 (UTC) | Slug: `public-mirror-bundle-v4` | Cost: $0.00

This file records, for every document in the mirror, its status tag, the sha256 of the origin
file it was taken from, the sha256 of the bundled copy, its size, and its caveats. Origin shas
identify immutable sealed-pack content; where a copy was edited or sanitized the bundle sha differs
and the change is stated.

## Status legend

| Tag | Meaning |
|---|---|
| `measured` | Backed by a live-local or offline run with recorded counts, hashes, or receipts on 2026-12-21. Usually n=1 or one session; caveats are recorded. |
| `projected` | A design, target layout, or forward-looking plan not yet validated upstream or at scale. |
| `open` | An unresolved claim, pending artifact, or publication step; may be falsified or revised. |
| `synthetic` | Depends on synthetic fixtures or a draft corpus rather than production data. |

## Document ledger

| Path | Status | Origin | Origin sha256 | Bundle sha256 | Bytes | Caveats |
|---|---|---|---|---|---|---|
| `PUBLISH-RUNBOOK.md` | open | authored | `n/a` | `43ea8d5d35f15ccac3f75dbd4d9a7c208526bf1a74f51ee5dbcca28bbca636f8` | 12917 | Operator command templates with placeholders; not executed by this bundle. v3 files are live at 12c6119; v4 refresh needs the next commit push. |
| `README.md` | measured | authored (v4 revision) | `n/a` | `34dae71e0be67f6cef90bb5851be342348af47d2960daa5c9e6f8428a3b2902b` | 9497 | Reading guide and index; v4 updates publication status (v3 live at 12c6119) and lists the new v4 documents. |
| `STATUS.md` | measured | authored (v4 revision) | `n/a` | `fb9f2c35f8374f06a6e70e86737df2064031ac972d5fc515799525a98531017a` | 11602 | This provenance ledger; its own hash is not embedded in itself. |
| `digests/INDEX.md` | measured | t1c-bus-digest-pack-v2/INDEX.md (title line updated to v2) | `7883b5a208dbde7a6d9c5d2c6f6cab70836896f76592042cf98243b8e7ac079c` | `9cd4347a262187d0a5419750539a62d1791176717efd171de8a0035b14d3cea6` | 3482 | Bus digest index from t1c-bus-digest-pack-v2 (title line updated); digests themselves not mirrored. |
| `flywheel/ATTACKABLE-CLAIMS.json` | open | t1c-fractal-fork-flywheel-v1/ATTACKABLE-CLAIMS.json (v4 edit) | `45d9ffd8fc502db2d9ebfe73b41bf6b91f22fac09205917b1ad8fa06630acf18` | `24edaece2f58a90065bfd1ca14e17e3c07f2c6c46148d980041ba60d95ead0dd` | 6545 | Structured claims C1-C9; v4 updates C1 (REVERTED_PILOT) and C2 (ITERATE_PILOT, DROP_POINTERS -27.5% n=2) from audit findings. |
| `flywheel/FRACTAL-FORK-FLYWHEEL.md` | open | t1c-fractal-fork-flywheel-v1/FRACTAL-FORK-FLYWHEEL.md (v4 edit) | `e591fa972fb3e177e68a1d7a00f91f975f97f2c64da3acddb5fa9133c5b3db5b` | `4ab76af9a0c5c35b293ea42cd3ac73ffe3bdaeb143874a63e082a238cf953eb2` | 8264 | Framing doc; v4 edits Stage 3 measured paragraph and section 4 rows: C1 pilot REVERT/NULL (n=3); cache 99.6% is exact-prompt only (0 cached across varying suffixes). |
| `kv-bootloader/AB-RESULTS.md` | measured | t1c-scene-kv-bootloader-v1/SCENE-KV-BOOTLOADER-AB-RESULTS.md | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | 12935 | Sanitized copy of sealed pack results (origin sha matches). Live $0 loopback run 2026-12-21, n=3 tasks x 4 beats, 36 local:bulk + 36 d1 calls; loopback literals only. |
| `kv-bootloader/PENDING.md` | measured | authored v4 (summarizes scene-kv-bootloader pack MANIFEST ec42cb9a...) | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | `2dc2beeabe80e8d221a78bc00df7f124c23036bd76144dc2e5ab4b4bb13b91ca` | 2436 | v4 rewrite: honest-negative summary of the live $0 A/B/C pilot (n=3); Arm B graph-prefix 0.667 vs cheat 1.0; NOT promoted; cache 0 across differing suffixes; prefix-KV unproven pending prefix-caching engine. |
| `paid-panel/PAID-PANEL-2USD-REPORT.md` | measured | t1c-paid-panel-2usd-v1/PAID-PANEL-2USD-REPORT.md | `304260312963857c370743897104646820ec0095e393f2b800beb51b48f6576a` | `304260312963857c370743897104646820ec0095e393f2b800beb51b48f6576a` | 5823 | Paid-panel results (DeepSeek-flash; spent $0.003567 of $2 cap; 64 calls); Track C paid 32/32 vs D1-2b 20/32; pooled n=40 paid 40/40 vs D1 24/40; DROP_POINTERS -27.5% n=2; review findings since fixed in wiki patch v3 / mirror v4. |
| `pgo/PGO-PLAYBOOK-SESSION-20261221.md` | projected | t1c-pgo-this-session-playbook-v2/PGO-PLAYBOOK.md | `f394e3827aa7f3b395971e7c7d58b771f91a01785d854abfd4c38cdfa464e39a` | `f394e3827aa7f3b395971e7c7d58b771f91a01785d854abfd4c38cdfa464e39a` | 32754 | Tailored this-session PGO playbook v2; design/proposals only, open items marked; incorporates Bus 2975 review edits. |
| `pgo/PGO-PLAYBOOK.md` | projected | t1c-pgo-general-strategy-v2/PGO-PLAYBOOK.md | `b2d7f59bb846beb064f38cb2923d93eb8b65c776bab2e7599f7f539a5fd8a6fa` | `b2d7f59bb846beb064f38cb2923d93eb8b65c776bab2e7599f7f539a5fd8a6fa` | 22106 | General PGO playbook v2 (design/methodology, no new experiments); incorporates Bus 2975 review edits. |
| `protocol/AGENT-INTERACTION-PROTOCOL.md` | measured | authored (v3 revision) | `n/a` | `129f2b9d0b730343b7629624a78a984a8661fcd25e045f0a43a0ee1c471f1d54` | 7418 | v3 paid-review fixes; measured on loopback n=1 style runs; open items named. |
| `stdlib/ARCHITECTURE.md` | projected | scene-runtime-v0-repo/ARCHITECTURE.md | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | 2976 | Proposed architecture; upstream landing open. |
| `stdlib/README.md` | projected | scene-runtime-v0-repo/README.md | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | 1640 | Local read-only mirror of scene-runtime-v0 docs; upstream landing open. |
| `time-budgeted-render/TIME-BUDGETED-RENDER.md` | projected | t1c-time-budgeted-render-v1/TIME-BUDGETED-RENDER.md | `103f3f510582afaf452ccc21bb5780a0d4574fd2c2f085d4b524cd8436ff3593` | `103f3f510582afaf452ccc21bb5780a0d4574fd2c2f085d4b524cd8436ff3593` | 7297 | Design + stdlib implementation; self-test measured; proposed PGO rules labelled; no live wayfinder run yet. |
| `tools/verify_bundle.py` | measured | authored | `n/a` | `a8fc38f78e645282f0167ef7301621c88a47113b386af748fb52d7989cf3b2e6` | 16275 | Read-only verifier; pure stdlib; zero # comments; zero bare assert; self-test 13/13. |
| `wiki-pages/agent-interaction-protocol.md` | measured | authored (v3 revision) | `n/a` | `f839430939767a81bd8bcf57d45d0edf243bd8f80958cc0d45bc78581dc1d48f` | 7366 | v3 paid-review fixes applied. |
| `wiki-pages/fractal-fork-flywheel.md` | open | t1c-fractal-fork-flywheel-v1/pages/fractal-fork-flywheel.md | `875fbce115c669a38801f4f7edf03f1ae8075103c3410d2e7caee3861cdbeb53` | `875fbce115c669a38801f4f7edf03f1ae8075103c3410d2e7caee3861cdbeb53` | 4888 | Wiki draft; v3 body remains as originally folded (frozen); v4 notes live in flywheel doc/claims JSON. |
| `wiki-pages/scene-runtime-stdlib-loop.md` | open | t1c-upstream-pr-wiki-packet-v1/pages/scene-runtime-stdlib-loop.md | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | 5452 | Wiki draft from packet; proposal only. |
| `wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | measured | t1c-upstream-pr-wiki-packet-v1/pages/zero-dollar-local-loop-receipts-20261221.md | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | 3754 | Measured loopback receipts (n small; synthetic fixture scene). |
| `MANIFEST.json` | measured | generated | n/a | self-excluded (sha in `SHA256SUMS`) | n/a | Lists the 20 content files in this directory with bytes, sha256, status, origin, origin_sha256. |
| `SHA256SUMS` | measured | generated | n/a | not self-listed | n/a | Covers every file in this directory except itself, including `MANIFEST.json`. |

## Sanitization log

- v3/v4 editorial edits: `README.md`, `STATUS.md`, `flywheel/FRACTAL-FORK-FLYWHEEL.md`, `flywheel/ATTACKABLE-CLAIMS.json`, `kv-bootloader/PENDING.md` (rewritten as honest-negative summary), `digests/INDEX.md` (title line updated to v2). All other new v4 documents are byte-for-byte copies (bundle sha256 equals origin sha256).
- Strict public-safety scan performed by `tools/verify_bundle.py`: zero hits for private absolute paths, home shorthand, credentials, email addresses, LAN IP ranges, or `.lan` hostnames.
- Loopback literals (`127.0.0.1`, `localhost`, `::1`) remain where source measurements state the local test endpoint.
- No emails, secrets, tokens, raw transcripts, Agent Bus logs, binaries, or large corpora are included.

## v4 refresh changes (Gemini audit, Bus 3006)

1. `kv-bootloader/PENDING.md` rewritten with the live $0 A/B/C pilot result (honest negative, n=3; pack `ec42cb9a`, Bus 2974); details added as `kv-bootloader/AB-RESULTS.md`.
2. `flywheel/FRACTAL-FORK-FLYWHEEL.md` Stage 3 / section 4 updated: C1 pilot result = **REVERT/NULL (n=3)**; ~99.6% cache tagged **exact-prompt only** (0 cached on shared-prefix + varying suffix). `flywheel/ATTACKABLE-CLAIMS.json` C1 updated to `REVERTED_PILOT`; C2 updated with the paid-panel DROP_POINTERS pilot (`PROMOTE candidate`, n=2, -27.5% tokens).
3. `README.md` publication status: v3 bundle is live at public commit `12c611964ce212e079dbaa687366cbf3284ab925`; v4 refresh staged for the next push.
4. Added: `pgo/PGO-PLAYBOOK.md` + `pgo/PGO-PLAYBOOK-SESSION-20261221.md` (v2 with Bus 2975 edits); `paid-panel/PAID-PANEL-2USD-REPORT.md`; `time-budgeted-render/TIME-BUDGETED-RENDER.md`; `digests/INDEX.md`.

## Snapshot facts used for consistency checks

- All reported live numbers are $0 local loopback runs on 2026-12-21 unless a paid panel is named; the paid panel spent $0.003567 of a $2 cap and says so.
- v3 bundle went live on public GitHub `lineape/scene-runtime-docs` at `12c611964ce212e079dbaa687366cbf3284ab925` (2026-12-21).
- Scene-as-KV-bootloader A/B/C pilot (n=3): A 0.0, B 0.667, C cheat 1.0; NOT promoted; prefix-KV on a shared-prefix engine remains unproven.
- Graph pruner PGO: only the paid-panel E2 pilot (n=2) exists; DROP_POINTERS PROMOTE candidate; larger set needed.
- Shared-prefix tests on the LAN router/Strata engines had not run at build time; loopback cache is exact-prompt only.

## Verification summary (mirror level)

- Mirror content files: 20; total files in `mirror/`: 22 (including `MANIFEST.json` and `SHA256SUMS`).
- `SHA256SUMS`: covers all files except itself, including `MANIFEST.json`.
- Wiki drafts: 4; all <= 170 lines, <= 6 ratified tags, zero bare wikilinks.
- `tools/verify_bundle.py --self-test`: 13 passed, 0 failed (exit 0).
- Policy scan: 0 hits. No paid calls, no Agent Bus posts, no network calls during curation.
