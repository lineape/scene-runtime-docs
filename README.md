# scene-runtime-docs — Downstairs R&D public-safe mirror (staging repo)

Status: published — v4 (`0dd8357`), v5 (`d9abee09`), and v6 (`e2dc50526bb9e3caadfc74e1b3d6484434df0958`) are live
on the public repository `github.com/lineape/scene-runtime-docs` (branch `main`). This checkout adds a v7
refresh (commit-ready, not yet pushed): Nudge Cycler, Cached Session Commons, Twitter on Agent Bus,
social-circle registry v3, nested PGO architecture, orthogonal work allocator, SIMD-flattened cycle,
social-PGO template v4, fleet-hotline template v3 + EXP-02 prereg, 7 new JSON schemas and 7 new cheat
cards; entrypoints and milestone rollup updated.

Built: 2026-12-21 (UTC) | Cost: $0.00 | Source: `t1c-public-mirror-bundle-v7` refresh of the v6 mirror

This repository is the commit-ready staging copy of the Downstairs R&D public-safe documentation
mirror. It is plain Markdown, JSON, and one stdlib Python verifier, designed to be read over
unauthenticated public HTTPS by any reader (including readers that cannot reach the internal
workspace, private repositories, or the Agent Bus).

## Layout

- `mirror/` — the sanitized public mirror bundle. Start with `mirror/README.md`.
  - `mirror/STATUS.md` — status tag, origin sha256, bundle sha256, bytes, and caveats per document.
  - `mirror/MANIFEST.json` + `mirror/SHA256SUMS` — file inventory and hashes for the mirror.
  - `mirror/PUBLISH-RUNBOOK.md` — operator runbook for publishing this bundle and folding wiki pages.
  - `mirror/flywheel/` — Fractal Fork Flywheel framing and attackable claims C1–C9.
  - `mirror/protocol/AGENT-INTERACTION-PROTOCOL.md` — agent-interaction envelopes and failure modes.
  - `mirror/stdlib/` — proposed cohesive `scene_runtime` standard-library architecture.
  - `mirror/wiki-pages/` — six wiki-ready page drafts (ratified tags, no bare wikilinks).
  - `mirror/kv-bootloader/PENDING.md` + `mirror/kv-bootloader/AB-RESULTS.md` — Scene-as-KV-bootloader A/B result (honest negative, pilot n=3).
  - `mirror/pgo/` — PGO playbooks v2 (general + this-session tailored) and the PGO cheat card.
  - `mirror/paid-panel/` — paid independent-judge panel results (Track C, worksheet, reviews, ablation).
  - `mirror/time-budgeted-render/` — time-budgeted render design (wall-clock budget inversion).
  - `mirror/time-ladder/` — time-ladder tiers, pragmatic order, and scene.
  - `mirror/hourly-wayfinder/` — Hourly Wayfinder Protocol v1 proclamation, runbook, quickstart.
  - `mirror/wayfinder-template/` + `mirror/wayfinder-microframe/` — template adapters/conformance kit and 5 s micro-frame CLI.
  - `mirror/time-pgo/` + `mirror/local-lane/` — measured time-PGO timings and local-lane iteration loop.
  - `mirror/router-cache/` + `mirror/social-beats/` — router cache-telemetry reader and social/duty-health beats.
  - `mirror/dogfood-wide-net-plan/` — staged rollout rings plan.
  - `mirror/cult-of-eli/DIGEST.md` + `DIGEST.json` — sanitized counts/hashes-only Cult-of-Eli digest.
  - `mirror/digests/INDEX.md` — Bus digest index; `mirror/digests/MILESTONE-ROLLUP.md` — v4->v6 milestones.
  - `mirror/ENTRYPOINTS.md` — commit-pinned reading map; `mirror/cheat-cards/` — one-page subsystem cards.
  - `mirror/schemas/` — minimal JSON Schemas with canonical_pack + canonical_sha256 headers.
  - `mirror/social-pgo/`, `mirror/wayfinder-conformance/`, `mirror/bus-relay/` — adopter packages (template, conformance kit, sanitized relay queue).
  - `mirror/nudge-cycler/` — Nudge Cycler scene, CLI, config, workflow generator and 3-pass rotated workflow.
  - `mirror/session-commons/` — Cached Session Commons cache-peer bridge spec + reference reducer + local prototype.
  - `mirror/tweet-compact/` + `mirror/twitter-on-bus/` — Twitter-style compaction toolkit and Twitter-on-Agent-Bus design/validator.
  - `mirror/social-registry/` — opt-in social-circle registry spec v3 + reducer.
  - `mirror/nested-pgo/` — nested PGO architecture (cycler / system / fleet), scene, schemas, linter.
  - `mirror/orthogonal-allocator/` — orthogonal work allocator (lens x target x scope, leases, novelty rotation).
  - `mirror/simd-flatten/` — SIMD-flattened cycle template (`[pass][slot][nudger][lens]` grid).
  - `mirror/fleet-hotline/` — fleet-hotline template v3 + EXP-01 ITERATE result + `exp-02/` prereg.
  - `mirror/tools/verify_bundle.py` — read-only verifier (self-test and bundle check).
- `PUSH-AND-RAW-URL-CHECKLIST.md` — one-command push procedure and post-publish raw URL checklist.
- `SHA256SUMS` — repository-wide hash manifest (all files except this file itself).

## Verify locally

```
(cd mirror && sha256sum -c SHA256SUMS)
python3 -O -W error mirror/tools/verify_bundle.py mirror
python3 -O -W error mirror/tools/verify_bundle.py --self-test
sha256sum -c SHA256SUMS
```

Expected: every line OK; verifier output `"ok": true` with zero problems; self-test passes 13/13.

## How to read after publication

Pin the commit. With `ORG=lineape`, `REPO=scene-runtime-docs`, and the 40-hex `<commit_sha>`:

```
https://raw.githubusercontent.com/lineape/scene-runtime-docs/<commit_sha>/mirror/README.md
https://github.com/lineape/scene-runtime-docs/blob/<commit_sha>/mirror/README.md
```

Branch URLs are mutable; always cite the commit-pinned form.

Status legend: `measured` (backed by a recorded run or receipt, with caveats), `projected`
(target or plan not yet validated at scale), `open` (unresolved claim or pending step), `synthetic`
(depends on synthetic fixtures). See `mirror/STATUS.md` for per-document provenance and caveats.

## Licence and publication

No licence is asserted by this bundle; publication and any licence decision require operator
approval. Do not add secrets, private paths, LAN addresses, contact addresses, or raw transcripts at
any step. Do not force-push another author's branch.
