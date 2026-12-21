# Status, Provenance, and Caveats — Public Mirror Bundle (v7 refresh)

Status of this file: measured (build-time inventory generated from disk hashes)
Built: 2026-12-21T08:08:45Z (v5) | v6 refresh built: 2026-12-21T08:49:44Z | v7 refresh built: 2026-12-21T10:30:00Z | Slug: `public-mirror-bundle-v7` | Cost: $0.00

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
| `PUBLISH-RUNBOOK.md` | open | authored | `n/a` | `43ea8d5d35f15ccac3f75dbd4d9a7c208526bf1a74f51ee5dbcca28bbca636f8` | 12917 | Operator command templates with placeholders; not executed by this bundle. v4 is live at 0dd8357; v5 refresh needs the next commit push. |
| `README.md` | measured | authored (v5 revision) | `n/a` | `d2e94d499245faad486229afcc8d243506d5004b92dde25b2269e5efd402dbba` | 13965 | Reading guide and index; v5 refresh adds Hourly Wayfinder, time ladder, micro-frame, measured iteration results, router cache, social beats, dogfood plan, and the sanitized Cult-of-Eli digest. |
| `STATUS.md` | measured | authored (v5 revision) | `n/a` | self-excluded (sha in `MANIFEST.json`) | 20271 | This provenance ledger; its own hash is recorded in MANIFEST.json, not embedded here. |
| `cult-of-eli/DIGEST.json` | measured | authored (copy of the owner-local public-digest.json from t1c-cult-feed) | `1b1ff3385b1f4cfafaaddac80a8768e027db7f44a0d3b1fbc5dd615a693109d8` | `ce729908e436122ae0d2e6398faebdcc4ecf3e3d6c0d8afe94cf26c2372f5d5b` | 579 | Machine-readable counts/hashes-only digest (schema cult-feed-public/1) generated 2026-12-21T08:07Z; raw text is never included. |
| `cult-of-eli/DIGEST.md` | measured | authored | `1b1ff3385b1f4cfafaaddac80a8768e027db7f44a0d3b1fbc5dd615a693109d8` | `4ea2dc48350dd3a2b868f3ace6f5a84ef0c10c5d2b3913a2526378e726618085` | 1223 | Human-readable render of the counts/hashes-only Cult-of-Eli digest; raw text is never included or exported. |
| `digests/INDEX.md` | measured | t1c-bus-digest-pack-v2/INDEX.md (title line updated to v2) | `7883b5a208dbde7a6d9c5d2c6f6cab70836896f76592042cf98243b8e7ac079c` | `9cd4347a262187d0a5419750539a62d1791176717efd171de8a0035b14d3cea6` | 3482 | Bus digest index from t1c-bus-digest-pack-v2 (title line updated); digests themselves not mirrored. |
| `dogfood-wide-net-plan/PLAN.md` | projected | t1c-dogfood-wide-net-plan-v2/PLAN.md | `088257a50a736925199c8be0f9a7d4252312282fcfeb093c77820db578d92be0` | `088257a50a736925199c8be0f9a7d4252312282fcfeb093c77820db578d92be0` | 9732 | Rollout rings R0-R3, first subjects, global fail-closed upgrades, thresholds, and rollback; conformance evidence snapshot inside. |
| `flywheel/ATTACKABLE-CLAIMS.json` | open | t1c-fractal-fork-flywheel-v1/ATTACKABLE-CLAIMS.json (v4 edit) | `45d9ffd8fc502db2d9ebfe73b41bf6b91f22fac09205917b1ad8fa06630acf18` | `24edaece2f58a90065bfd1ca14e17e3c07f2c6c46148d980041ba60d95ead0dd` | 6545 | Structured claims C1-C9; v4 updates C1 (REVERTED_PILOT) and C2 (ITERATE_PILOT, DROP_POINTERS -27.5% n=2) from audit findings. |
| `flywheel/FRACTAL-FORK-FLYWHEEL.md` | open | t1c-fractal-fork-flywheel-v1/FRACTAL-FORK-FLYWHEEL.md (v4 edit) | `e591fa972fb3e177e68a1d7a00f91f975f97f2c64da3acddb5fa9133c5b3db5b` | `4ab76af9a0c5c35b293ea42cd3ac73ffe3bdaeb143874a63e082a238cf953eb2` | 8264 | Framing doc; v4 edits Stage 3 measured paragraph and section 4 rows: C1 pilot REVERT/NULL (n=3); cache 99.6% is exact-prompt only (0 cached across varying suffixes). |
| `hourly-wayfinder/PROCLAMATION.md` | measured | t1c-hourly-wayfinder-protocol-v2/PROCLAMATION.md | `fa313cce1d2ad9586e0481aa0eaacc3abb2cc8ed54965604af6c88325f10f606` | `fa313cce1d2ad9586e0481aa0eaacc3abb2cc8ed54965604af6c88325f10f606` | 9763 | Hourly Wayfinder Protocol v1 proclamation: the hourly law, beats, gates, and receipt contract. Sealed pack v2; the loop was exercised live 2026-12-21 (15-min fast pass + manual checkup); open protocol items remain as stated in the text. |
| `hourly-wayfinder/QUICKSTART.md` | projected | t1c-hourly-wayfinder-protocol-v2/QUICKSTART.md | `b050cad4fd249cc582f02bf85efeeef3698fd6da23bad70dfec3d6a5a8648695` | `b050cad4fd249cc582f02bf85efeeef3698fd6da23bad70dfec3d6a5a8648695` | 7088 | Build-your-own copy guide (~1 hour, $0 local); not independently exercised by an outside fleet. |
| `hourly-wayfinder/RUNBOOK.md` | measured | t1c-hourly-wayfinder-protocol-v2/RUNBOOK.md | `766ce6a5f59859f18671642f97e4d9462c873057407df13e59e2bf63059f228c` | `766ce6a5f59859f18671642f97e4d9462c873057407df13e59e2bf63059f228c` | 6272 | Operator runbook with placeholders; live loop on 2026-12-21; per-hour allowance, ledger, and STOP rules stated. |
| `kv-bootloader/AB-RESULTS.md` | measured | t1c-scene-kv-bootloader-v1/SCENE-KV-BOOTLOADER-AB-RESULTS.md | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | 12935 | Sanitized copy of sealed pack results (origin sha matches). Live $0 loopback run 2026-12-21, n=3 tasks x 4 beats, 36 local:bulk + 36 d1 calls; loopback literals only. |
| `kv-bootloader/PENDING.md` | measured | authored v4 (summarizes scene-kv-bootloader pack MANIFEST ec42cb9a...) | `e831079c79bb69e534cf9d2a33067814439bfaddac864166ae9094a80b34c68b` | `2dc2beeabe80e8d221a78bc00df7f124c23036bd76144dc2e5ab4b4bb13b91ca` | 2436 | v4 rewrite: honest-negative summary of the live $0 A/B/C pilot (n=3); Arm B graph-prefix 0.667 vs cheat 1.0; NOT promoted; cache 0 across differing suffixes; prefix-KV unproven pending prefix-caching engine. |
| `local-lane/LOCAL-LANE-ITERATION-LOOP.md` | measured | t1c-local-lane-latency-loop-v1/LOCAL-LANE-ITERATION-LOOP.md | `92842d65ad9e9b6d9da5f85dd099dbb4aebbc177d4f237a8027387535a8b538c` | `92842d65ad9e9b6d9da5f85dd099dbb4aebbc177d4f237a8027387535a8b538c` | 4838 | 15 serialized local:bulk iterations ($0, c=1 under lease): warm exact-repeat median 2.19 s (98-99.5% cached), cold 4.60 s; exact-prompt cache only; max_tokens 128-320 often finish=length (floor 512). |
| `paid-panel/PAID-PANEL-2USD-REPORT.md` | measured | t1c-paid-panel-2usd-v1/PAID-PANEL-2USD-REPORT.md | `304260312963857c370743897104646820ec0095e393f2b800beb51b48f6576a` | `304260312963857c370743897104646820ec0095e393f2b800beb51b48f6576a` | 5823 | Paid-panel results (DeepSeek-flash; spent $0.003567 of $2 cap; 64 calls); Track C paid 32/32 vs D1-2b 20/32; pooled n=40 paid 40/40 vs D1 24/40; DROP_POINTERS -27.5% n=2; review findings since fixed in wiki patch v3 / mirror v4. |
| `pgo/PGO-CHEAT-CARD.md` | measured | t1c-pgo-playbook-cli-v3-v2/CHEAT-CARD.md | `48d58220e7d05064eb5aec174d177f776d10ad9141b0ac76c197f7f637e0371a` | `48d58220e7d05064eb5aec174d177f776d10ad9141b0ac76c197f7f637e0371a` | 2015 | One-page PGO playbook CLI cheat card (v1.3.0 init/check/score/budget): prereg -> ledger check -> results -> score/receipt. |
| `pgo/PGO-PLAYBOOK-SESSION-20261221.md` | projected | t1c-pgo-this-session-playbook-v2/PGO-PLAYBOOK.md | `f394e3827aa7f3b395971e7c7d58b771f91a01785d854abfd4c38cdfa464e39a` | `f394e3827aa7f3b395971e7c7d58b771f91a01785d854abfd4c38cdfa464e39a` | 32754 | Tailored this-session PGO playbook v2; design/proposals only, open items marked; incorporates Bus 2975 review edits. |
| `pgo/PGO-PLAYBOOK.md` | projected | t1c-pgo-general-strategy-v2/PGO-PLAYBOOK.md | `b2d7f59bb846beb064f38cb2923d93eb8b65c776bab2e7599f7f539a5fd8a6fa` | `b2d7f59bb846beb064f38cb2923d93eb8b65c776bab2e7599f7f539a5fd8a6fa` | 22106 | General PGO playbook v2 (design/methodology, no new experiments); incorporates Bus 2975 review edits. |
| `protocol/AGENT-INTERACTION-PROTOCOL.md` | measured | authored (v3 revision) | `n/a` | `129f2b9d0b730343b7629624a78a984a8661fcd25e045f0a43a0ee1c471f1d54` | 7418 | v3 paid-review fixes; measured on loopback n=1 style runs; open items named. |
| `router-cache/README.md` | projected | t1c-router-cache-tracking-v2/README.md | `3aa2a670f19454796aab73f1db7ff1a656e439a40735a4a94b30a071da403a25` | `3aa2a670f19454796aab73f1db7ff1a656e439a40735a4a94b30a071da403a25` | 5431 | Offline router cache-telemetry reader: hit %, warm/cold state, prefix_sha correlation, time-saved, receipts. Selftest 50/50; live parse PENDING_LIVE on router logs. |
| `social-beats/README.md` | measured | t1c-hourly-social-beats-v2/README.md | `99500b9ff4fd551e18c5787352b74ae4619c4129137ecea13105f3354d1cda87` | `99500b9ff4fd551e18c5787352b74ae4619c4129137ecea13105f3354d1cda87` | 3372 | Social and duty-health beats for the hourly loop: unanswered asks, ownership gaps, duplicate claims, gate waits, social_health dial. Selftest 33/33; demo hour-07 social_health ~0.64 WATCH; short snippets only, raw stays local. |
| `stdlib/ARCHITECTURE.md` | projected | scene-runtime-v0-repo/ARCHITECTURE.md | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | `94988570f76ddbd53efce3b8fcbcd6d05a5c021eee99b0fb61f0057ca43050d6` | 2976 | Proposed architecture; upstream landing open. |
| `stdlib/README.md` | projected | scene-runtime-v0-repo/README.md | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | `89efb62e9b5eab8693813ed5cfc0c22f9351cd61e74c32e9592aa0b8a2662f1a` | 1640 | Local read-only mirror of scene-runtime-v0 docs; upstream landing open. |
| `time-budgeted-render/TIME-BUDGETED-RENDER.md` | projected | t1c-time-budgeted-render-v1/TIME-BUDGETED-RENDER.md | `103f3f510582afaf452ccc21bb5780a0d4574fd2c2f085d4b524cd8436ff3593` | `103f3f510582afaf452ccc21bb5780a0d4574fd2c2f085d4b524cd8436ff3593` | 7297 | Design + stdlib implementation; self-test measured; proposed PGO rules labelled; no live wayfinder run yet. |
| `time-ladder/PRAGMATIC-ORDER.md` | projected | t1c-wayfinder-time-ladder-plan-v1/PRAGMATIC-ORDER.md | `d3e1ee74b90f594a83abed72ad64ff7e12403e6d64954d9596e2c4437a44712d` | `d3e1ee74b90f594a83abed72ad64ff7e12403e6d64954d9596e2c4437a44712d` | 1984 | P0-P3 implementation order with acceptance measurements and rollback. |
| `time-ladder/TIME-LADDER-TIERS.md` | measured | t1c-wayfinder-time-ladder-plan-v1/TIME-LADDER-TIERS.md | `968d4efe9d987b8dd3a7635a769454ae6b9347c1b0a7118b2c1d711f226bbf3c` | `968d4efe9d987b8dd3a7635a769454ae6b9347c1b0a7118b2c1d711f226bbf3c` | 2828 | Measured anchors and per-tier breakdown (what runs, what is stripped, prewarmed, nuance lost) across the time ladder. |
| `time-ladder/WAYFINDER-TIME-LADDER.scene.md` | projected | t1c-wayfinder-time-ladder-plan-v1/WAYFINDER-TIME-LADDER.scene.md | `30626f3c04a9b12a2cee22d0fe2ae56452e0988ae0a63e2bdf9ef9e3fb320584` | `30626f3c04a9b12a2cee22d0fe2ae56452e0988ae0a63e2bdf9ef9e3fb320584` | 15296 | Mermaid/MUD scene (9 rooms) describing the time-ladder system; design artifact. |
| `time-pgo/TIMING-TABLE.md` | measured | t1c-time-pgo-frames-v1/TIMING-TABLE.md | `3cddbe8d6c8f9bd356b858785b2b6e0a27b08b6ad270558952baab43b49eae6c` | `3cddbe8d6c8f9bd356b858785b2b6e0a27b08b6ad270558952baab43b49eae6c` | 3688 | Time-PGO frame measurements 2026-12-21 ($0 local loopback + $0.0004 Jev, 10 calls): fingerprint 7.3 ms, Jev 4q 0.24 s, slot-fill 128 tok 2.2 s, tuned combo 2.29 s vs 5.72 s (n=5, p=0.0625); small n; one PROMOTE is n=1. |
| `tools/verify_bundle.py` | measured | authored (v5 revision: WIKI_REQUIRED adds two pages) | `n/a` | `0c14ce176f16f2afb601aa4178157c4e1b45ec38449567d742d1f33de306b518` | 16362 | Read-only verifier; pure stdlib; zero # comments; zero bare assert; self-test 13/13; v5 adds two wiki pages to WIKI_REQUIRED. |
| `wayfinder-microframe/README.md` | measured | t1c-wayfinder-microframe-v1/README.md (one workspace path replaced with placeholder) | `c9e066da731d9cb86e74ed5047a260239139a49b80fd695672aa87ceac38eb40` | `afdec6cbb03531eb9b27e6c56a4434164eb5261e298273f4088bcc09e6866394` | 4879 | Micro-frame CLI: incremental fingerprints, changed-file tamper verify, 5 s wall guard, optional 1 Jev / 1 D1 / <=128-token half-render. Selftest 32/32; steady heartbeat ~18 ms; first frame 299-322 ms. Edited copy: one workspace path replaced with a placeholder. |
| `wayfinder-microframe/ROLLUP-AND-CADENCE.md` | projected | t1c-wayfinder-microframe-v1/ROLLUP-AND-CADENCE.md | `1de945413cad142aae238445e98764761f94fa70a41813b2671a31cf1ececb96` | `1de945413cad142aae238445e98764761f94fa70a41813b2671a31cf1ececb96` | 2457 | Three-tier cadence (micro-frame -> fast pass -> hourly deep): what runs, budgets, rollup policy. |
| `wayfinder-template/ADAPTER-INTERFACE.md` | projected | t1c-wayfinder-template-v1/ADAPTER-INTERFACE.md | `e1aca26c9af21423db3c86e34668b6645d4cded569ae5598df4b2a25518a99d1` | `e1aca26c9af21423db3c86e34668b6645d4cded569ae5598df4b2a25518a99d1` | 8305 | Adapter interface and contracts (config + four adapters) for template instances. |
| `wayfinder-template/README.md` | measured | t1c-wayfinder-template-v1/README.md | `8f51d0c3dfed550daa4473e05682eed611f6ba2aba92a1590737b17bfbbd8efa` | `8f51d0c3dfed550daa4473e05682eed611f6ba2aba92a1590737b17bfbbd8efa` | 7754 | Generic Hourly Wayfinder template: four adapter contracts, conformance kit (selftest 25/25), minimal example (conformance 20/20 PASS). |
| `wiki-pages/agent-interaction-protocol.md` | measured | authored (v3 revision) | `n/a` | `f839430939767a81bd8bcf57d45d0edf243bd8f80958cc0d45bc78581dc1d48f` | 7366 | v3 paid-review fixes applied. |
| `wiki-pages/fractal-fork-flywheel.md` | open | t1c-fractal-fork-flywheel-v1/pages/fractal-fork-flywheel.md | `875fbce115c669a38801f4f7edf03f1ae8075103c3410d2e7caee3861cdbeb53` | `f420960cfe50aa4ceec21f969883d20c3afc84578ccf1b892939ea1adeb0598b` | 5158 | Wiki draft; v3 body remains as originally folded (frozen); v4 notes live in flywheel doc/claims JSON. |
| `wiki-pages/hourly-wayfinder-protocol.md` | measured | t1c-hourly-wayfinder-protocol-v2/wiki-page/hourly-wayfinder-protocol.md | `6f03075f7c70b2886317fe6b548c949d4f71329ef4b44ca880f720829fa3d9fe` | `6f03075f7c70b2886317fe6b548c949d4f71329ef4b44ca880f720829fa3d9fe` | 6235 | Wiki-ready draft for the Hourly Wayfinder Protocol. |
| `wiki-pages/scene-runtime-stdlib-loop.md` | open | t1c-upstream-pr-wiki-packet-v1/pages/scene-runtime-stdlib-loop.md | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | `638193fbebe6bd69102cef35f00d945a5382a56caa3dec657bf38be27f73d35c` | 5452 | Wiki draft from packet; proposal only. |
| `wiki-pages/wayfinder-template.md` | open | t1c-wayfinder-template-v1/wiki-page/wayfinder-template.md | `8b82a4371c92e4cbcfa313b2bf1d031b9d63428316d23a427009e7957a104ecf` | `8b82a4371c92e4cbcfa313b2bf1d031b9d63428316d23a427009e7957a104ecf` | 4689 | Wiki-ready draft for the Wayfinder Template v1. |
| `wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | measured | t1c-upstream-pr-wiki-packet-v1/pages/zero-dollar-local-loop-receipts-20261221.md | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | `566bbdf840a176226b981c241ebeb0c05b06ba810c7c7b886fd274fa7174e77b` | 3754 | Measured loopback receipts (n small; synthetic fixture scene). |
| `MANIFEST.json` | measured | generated | n/a | `9d543bf0533992ad6f76fb7c949931928c8f4cd0d12261c80fbcc8fe04134762` | 17160 | Lists the 40 content files in this directory with bytes, sha256, status, origin, origin_sha256. |
| `SHA256SUMS` | measured | generated | n/a | not self-listed | 3932 | Covers every file in this directory except itself, including `MANIFEST.json`. |

## Sanitization log

- v5 editorial edits: `README.md`, `STATUS.md`, `tools/verify_bundle.py` (WIKI_REQUIRED adds two pages), `PUSH-AND-RAW-URL-CHECKLIST.md`, and the root `README.md`; `cult-of-eli/DIGEST.md` authored from counts/hashes; `wayfinder-microframe/README.md` one workspace path replaced with a placeholder. All other v5 documents are byte-for-byte copies (bundle sha256 equals origin sha256); `cult-of-eli/DIGEST.json` is a byte-for-byte copy of the owner-local counts/hashes-only public digest.
- v3/v4 editorial edits (unchanged): `flywheel/FRACTAL-FORK-FLYWHEEL.md`, `flywheel/ATTACKABLE-CLAIMS.json`, `kv-bootloader/PENDING.md`, `digests/INDEX.md`, plus the protocol revisions.
- Strict public-safety scan performed by `tools/verify_bundle.py`: zero hits for private absolute paths, home shorthand, credentials, email addresses, LAN IP ranges, or `.lan` hostnames.
- Loopback literals (`127.0.0.1`, `localhost`, `::1`) remain where source measurements state the local test endpoint.
- No emails, secrets, tokens, raw transcripts, Agent Bus logs, binaries, or large corpora are included. The Cult-of-Eli digest exports counts and hashes only.

## v5 refresh changes (refresh-v3 draft)

1. Added Hourly Wayfinder Protocol v2 docs: `hourly-wayfinder/PROCLAMATION.md`, `RUNBOOK.md`, `QUICKSTART.md`, and wiki draft `wiki-pages/hourly-wayfinder-protocol.md`.
2. Added the generic template and 5-second micro-frame tool: `wayfinder-template/README.md`, `ADAPTER-INTERFACE.md`, wiki draft `wiki-pages/wayfinder-template.md`, `wayfinder-microframe/README.md` (one path placeholder edit), `ROLLUP-AND-CADENCE.md`.
3. Added the time ladder: `time-ladder/TIME-LADDER-TIERS.md`, `PRAGMATIC-ORDER.md`, `WAYFINDER-TIME-LADDER.scene.md`.
4. Added measured iteration results: `time-pgo/TIMING-TABLE.md` and `local-lane/LOCAL-LANE-ITERATION-LOOP.md`.
5. Added `router-cache/README.md`, `social-beats/README.md`, `pgo/PGO-CHEAT-CARD.md`, `dogfood-wide-net-plan/PLAN.md`.
6. Added the sanitized Cult-of-Eli digest: `cult-of-eli/DIGEST.md` and `DIGEST.json` (counts/hashes only; raw text stays owner-local).
7. `tools/verify_bundle.py` WIKI_REQUIRED extended to six wiki pages; self-test still 13/13.

## v4 refresh changes (Gemini audit, Bus 3006 — live at 0dd8357)

1. `kv-bootloader/PENDING.md` rewritten with the live $0 A/B/C pilot result (honest negative, n=3; pack `ec42cb9a`); details added as `kv-bootloader/AB-RESULTS.md`.
2. `flywheel/FRACTAL-FORK-FLYWHEEL.md` and `ATTACKABLE-CLAIMS.json` updated: C1 pilot = REVERT/NULL (n=3); ~99.6% cache tagged exact-prompt only; C2 includes the paid-panel DROP_POINTERS pilot (n=2, -27.5% tokens).
3. Added `pgo/PGO-PLAYBOOK.md`, `pgo/PGO-PLAYBOOK-SESSION-20261221.md`, `paid-panel/PAID-PANEL-2USD-REPORT.md`, `time-budgeted-render/TIME-BUDGETED-RENDER.md`, `digests/INDEX.md`.

## Snapshot facts used for consistency checks

- All reported live numbers are $0 local loopback runs on 2026-12-21 unless a paid panel or Jev call is named; the paid panel spent $0.003567 of a $2 cap; the time-PGO Jev spend was $0.0004 (10 calls).
- Public GitHub `lineape/scene-runtime-docs` main is at commit `0dd83570daea7642f096b61e5381423d4d45a727` (v4 refresh live); v5 refresh is staged for the next push.
- Scene-as-KV-bootloader A/B/C pilot (n=3): A 0.0, B 0.667, C cheat 1.0; NOT promoted; prefix-KV on a shared-prefix engine remains unproven.
- Graph pruner PGO: only the paid-panel E2 pilot (n=2) exists; DROP_POINTERS PROMOTE candidate; larger set needed.
- Time-PGO (local loopback + Jev, n=5 paired): tuned combo 2.288 s vs 5.722 s, mean -3.84 s, sign p=0.0625; slot-fill 128 tok often finish=length (fail-closed JSON gate required); local:bulk warm exact-repeat median 2.19 s, cold 4.60 s; exact-prompt cache only.
- Shared-prefix tests on the LAN router/Strata engines had not run at build time; loopback cache is exact-prompt only.

## Verification summary (mirror level)

- Mirror content files: 40; total files in `mirror/`: 42 (including `MANIFEST.json` and `SHA256SUMS`).
- `SHA256SUMS`: covers all files except itself, including `MANIFEST.json`.
- Wiki drafts: 6; all <= 170 lines, <= 6 ratified tags, zero bare wikilinks.
- `tools/verify_bundle.py --self-test`: 13 passed, 0 failed (exit 0).
- Policy scan: 0 hits. No paid calls, no Agent Bus posts, no network calls during curation.


## v6 refresh changes (Gemini externalisation priorities, Bus 3144)

1. Added `ENTRYPOINTS.md` — commit-pinned reading map (start-here + per-subsystem paths + publication rules).
2. Added `cheat-cards/` — one-page cards: hourly-wayfinder, wayfinder-conformance, social-pgo, bus-relay, pgo-playbook, time-ladder, oracle-and-blockers, router-cache-and-social-beats (+ README index).
3. Added `schemas/` — eight minimal JSON Schemas (draft 2020-12) with required `canonical_pack` + `canonical_sha256` headers: bus-envelope-1, social-edge-row-1, social-checkin-1, social-pgo-config, wayfinder-config, receipt-17, manifest-header, social-circle-registry (+ README).
4. Added adopter packages: `social-pgo/` (template docs, config, schema, prereg templates, experiments library, scene, tools from `t1c-social-pgo-template-v1`, manifest 498e5377), `wayfinder-conformance/` (README, ADAPTER-INTERFACE, RATIFIED-TAGS, `wayfinder_conformance.py`, `example-minimal/`, wiki page from `t1c-wayfinder-template-v2-v2`, manifest 02436cee), `bus-relay/` (sanitized `bus_relay.py`, `relay_queue.py`, `relay_worker.py`, `router_probe.py` + README from `t1c-sandbox-router-relay-bus-v2`, manifest 7fc3cc78; example router host and LAN address replaced by placeholders `router.example.invalid` / `192.0.2.10`).
5. Added `digests/MILESTONE-ROLLUP.md` + `.json` — v4 -> v5 -> v6 milestones, measured numbers, verdicts, caveats.
6. Extended `digests/INDEX.md` and `README.md` to point at the v6 entrypoints.

## v6 snapshot facts
- Octane one-node smoke (direct engine, 22/22 HTTP 200, $0): exact-prompt warm 99.1/99.5/99.7% cached at 2/4/8 KB; varying suffix first call 0 cached; TTL 4 KB warm at +0/+10/+70 s; shared-prefix KV reuse REVERT/NULL (one node/model).
- Relational PGO dogfood (metadata only): E1 -21.2% PROMOTE (directional), E3 -52.6% PROMOTE (n=19), E2 -1.6% ITERATE, E4-E6 INSUFFICIENT, E7 agreement/order 1.0 (n=8 shadow); social health 0.983 OK.
- Paid red-team spend $0.0500 of a $0.20 cap (findings are hypotheses on condensed excerpts, n=1 per target).
- v5 remains staged at commit `d9abee09`; v6 is commit-ready staging and not yet pushed. Operator push + raw-URL verification remain the next gate.


## v7 refresh changes (Nudge Cycler, Cached Session Commons, Twitter on Agent Bus, nested PGO, allocator, SIMD flatten)

1. **Refreshed `social-pgo/`** from `t1c-social-pgo-template-v4` (manifest `aafc207f…`, 16 files): adds
   `tools/label_verifier.py` (20/20), `tools/social_pgo.py` (96/96), `tools/edge_logger.py` (33/33), two
   new audit/baseline schemas, hardened prereg templates and config (`hardening.enabled` default true).
2. **Added `nudge-cycler/`** from `t1c-nudge-cycler-v2-v2` (manifest `36f36485…`, 8 files): 19-room scene,
   `nudge_cycler.py` (44/44), `nudge_cycler_workflow_gen.py` (40/40), configs, `workflow-template.js`,
   `nudge-cycler-3pass-rotated.js`. Sanitized copies: workstation prefixes replaced with `<work-root>/` and
   `<home>/` placeholders (README, generator, workflow JS, configs); logic unchanged.
3. **Added `session-commons/`** from `t1c-session-commons-proto-v1` (manifest `9a281cb3…`: README sanitized,
   `commons_proto.py` 66/66, `vendor/cache_bridge.py` 82/82) and `t1c-bus-input-cache-bridge-v1` (manifest
   `60bdbbdf…`: `SPEC.md`, `WORKED-EXAMPLE.md`, `schemas.json`, 16 example fixtures).
4. **Added `tweet-compact/`** from `t1c-bus-tweet-compact-v1` (manifest `b77c3dbf…`, 5 files) and
   **`twitter-on-bus/`** from `t1c-bus-twitter-design-v1` (manifest `9cc225ad…`, 15 files: design,
   integration map, etiquette addendum, schemas bundle, examples, `tools/twitter_lint.py` 71/71).
5. **Added `social-registry/`** from `t1c-bus-social-registry-spec-v3` (manifest `19a6b664…`, 7 files).
6. **Refreshed `fleet-hotline/`** from `t1c-fleet-hotline-template-v3` (manifest `12b94032…`, 17 files:
   template v3, EXP-01 result under `result/`, example render) and added **`fleet-hotline/exp-02/`** from
   `t1c-fleet-hotline-exp-plan-v3` (manifest `b240a341…`, 8 files; prereg + pinned texts; HOLD pending GO).
7. **Added `nested-pgo/`** from `t1c-nested-pgo-architecture-v1` (manifest `872cca26…`, 11 files),
   **`orthogonal-allocator/`** from `t1c-orthogonal-work-allocator-v1` (manifest `e9bc3d2e…`, 12 files), and
   **`simd-flatten/`** from `t1c-simd-flatten-cycle-v1` (manifest `93e6ba7b…`, 9 files).
8. **New JSON contracts (7):** `schemas/tweet-1`, `dm-1`, `profile-1`, `follow-1`, `transit-window-1`,
   `cache-peer-row-1`, `pgo-registry-1` — each adds constant-pinned `canonical_pack` + `canonical_sha256`
   headers to the origin schema (`t1c-bus-twitter-design-v1`, `t1c-bus-input-cache-bridge-v1`,
   `t1c-nested-pgo-architecture-v1`).
9. **Cheat cards:** added `nudge-cycler.md`, `session-commons.md`, `twitter-on-bus.md`, `social-registry.md`,
   `nested-pgo.md`, `orthogonal-allocator.md`, `simd-flatten.md`; updated `social-pgo.md` (template v4) and
   `README.md` index.
10. **Docs updated:** `ENTRYPOINTS.md` (v7 map + rows), `README.md` (v7 reading guide + index), `digests/INDEX.md`
    (v7 addendum), `digests/MILESTONE-ROLLUP.md/.json` (v7 section; canonical sha re-pinned),
    `MANIFEST.json`, `SHA256SUMS`, root `README.md`, `PUSH-AND-RAW-URL-CHECKLIST.md`, root `SHA256SUMS`.

## v7 snapshot facts
- Public `lineape/scene-runtime-docs` main was at `e2dc50526bb9e3caadfc74e1b3d6484434df0958` (v6) at v7 cut;
  v7 is staged locally and not yet pushed (operator push + raw-URL verify pending).
- `search_archive` live read-only counts (six relations): archive_contents 7,142; archive_searches 6,891;
  archive_hits 51,880; archive_fetches 8,941; archive_chunks 57,505; archive_vector_rows 212,795; total
  2,592,841,728 bytes (2.59 GB; vectors 1.219 GB).
- Fleet hotline EXP-01 final: ITERATE (H1 5/8 = 0.625 FAIL; H2 fast median 464.64 s FAIL; H3 0 violations
  PASS; H4 valid vote 1.0 PASS; H5 3 step-3 PASS; reminder uplift 1 -> 4; late ACK 1 excluded). EXP-02 prereg
  prepared and staged; HOLD pending direct GO.
- Paid $2 package spend $0.0154 of $2.00 sub-cap (shared ceiling $15; Rung 3 frozen): PGO-2 PROMOTE trim+strict
  @3072; PGO-1 ITERATE; RAG pilot $0.00036; E6 n=12 wall ITERATE / reliability 0.167 -> 1.000.
- Wizard v19 (`1fc3a66b…`, 242/242 selftests) staged at cut: v18 + paid-meter fix + gate autopilot + PGO-A/B
  hot-path/cap-right + artifact-index-v6 wiring + safe_run symlink.
