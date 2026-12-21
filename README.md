# scene-runtime-docs — Downstairs R&D public-safe mirror (staging repo)

Status: published — live at commit `12c611964ce212e079dbaa687366cbf3284ab925` on the public repository
`github.com/lineape/scene-runtime-docs` (branch `main`). This checkout adds a v4 refresh (commit-ready,
not yet pushed): Scene-as-KV-bootloader honest negative, PGO playbook v2, paid-panel results,
time-budgeted-render spec, Bus digest index, and audit fixes.

Built: 2026-12-21 (UTC) | Cost: $0.00 | Source: `t1c-public-mirror-bundle-v4` refresh of the v3 mirror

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
  - `mirror/wiki-pages/` — four wiki-ready page drafts (ratified tags, no bare wikilinks).
  - `mirror/kv-bootloader/PENDING.md` + `mirror/kv-bootloader/AB-RESULTS.md` — Scene-as-KV-bootloader A/B result (honest negative, pilot n=3).
  - `mirror/pgo/` — PGO playbooks v2 (general + this-session tailored).
  - `mirror/paid-panel/` — paid independent-judge panel results (Track C, worksheet, reviews, ablation).
  - `mirror/time-budgeted-render/` — time-budgeted render design (wall-clock budget inversion).
  - `mirror/digests/INDEX.md` — Bus digest index.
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
