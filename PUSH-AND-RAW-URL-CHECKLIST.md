# Push + raw URL checklist — scene-runtime-docs (lineape/scene-runtime-docs, main)

Status: v4 at `0dd83570daea7642f096b61e5381423d4d45a727`, v5 at `d9abee09`, v6 at `e2dc50526bb9e3caadfc74e1b3d6484434df0958` are live on public main; v7 refresh commit staged locally for the next push | DOT-05: clean, public-safe only

## Preconditions (operator)

1. GitHub write access for the destination repository. Prefer a dedicated public repository
   `lineape/scene-runtime-docs` with default branch `main`. If an existing public repository is
   chosen, publish on a new branch and open a PR; never force-push another author's branch.
2. Authenticate with `gh auth login` (or an SSH key) outside this workspace. Never paste a token
   into a shell transcript, file, or the Agent Bus.
3. Confirm this staging repository is the source of truth: it must contain `mirror/` and match its
   `SHA256SUMS` (see Verify first).

## Verify first (local, offline, run from this repository)

```
sha256sum -c SHA256SUMS
(cd mirror && sha256sum -c SHA256SUMS)
python3 -O -W error mirror/tools/verify_bundle.py mirror
python3 -O -W error mirror/tools/verify_bundle.py --self-test
test -z "$(git status --porcelain)"
```

Expected: all OK, verifier `"ok": true`, no uncommitted changes.

## One-command push (fresh public repository, recommended)

Run from this repository directory (operator-only; this publishes to the public internet):

```
gh repo create lineape/scene-runtime-docs --public \
  --description "Downstairs R&D public-safe documentation mirror"
git remote add origin https://github.com/lineape/scene-runtime-docs.git
git push -u origin main
```

If the repository already exists and is empty, just run the last two lines. If it has existing
content, use a new branch and open a pull request (below).

If the repository has existing content: use a new branch (e.g. `docs/downstairs-rd-mirror-20261221`),
push it, and open a pull request against `main`:

```
git switch -c docs/downstairs-rd-mirror-20261221
git push -u origin docs/downstairs-rd-mirror-20261221
```

## Record the commit and bases (after push succeeds)

```
COMMIT_SHA=$(git rev-parse HEAD)
RAW_BASE="https://raw.githubusercontent.com/lineape/scene-runtime-docs/${COMMIT_SHA}/mirror"
BLOB_BASE="https://github.com/lineape/scene-runtime-docs/blob/${COMMIT_SHA}/mirror"
echo "$COMMIT_SHA"; echo "$RAW_BASE"; echo "$BLOB_BASE"
```

Record in a publication receipt (outside the repository): destination org/repo, branch, commit sha,
UTC timestamp, sha256 of `mirror/MANIFEST.json` and `mirror/SHA256SUMS`, and the checks below.

## Post-publish raw URL checklist (unauthenticated checks)

For every path `p` below, `URL="$RAW_BASE/$p"` must return HTTP 200 without authentication and its
body sha256 must equal the hash of `mirror/$p` in `mirror/SHA256SUMS`.

- [ ] `README.md`
- [ ] `STATUS.md`
- [ ] `PUBLISH-RUNBOOK.md`
- [ ] `MANIFEST.json`
- [ ] `SHA256SUMS`
- [ ] `flywheel/FRACTAL-FORK-FLYWHEEL.md`
- [ ] `flywheel/ATTACKABLE-CLAIMS.json`
- [ ] `protocol/AGENT-INTERACTION-PROTOCOL.md`
- [ ] `kv-bootloader/PENDING.md`
- [ ] `stdlib/README.md`
- [ ] `stdlib/ARCHITECTURE.md`
- [ ] `wiki-pages/fractal-fork-flywheel.md`
- [ ] `wiki-pages/agent-interaction-protocol.md`
- [ ] `wiki-pages/scene-runtime-stdlib-loop.md`
- [ ] `wiki-pages/zero-dollar-local-loop-receipts-20261221.md`
- [ ] `tools/verify_bundle.py`
- [ ] `hourly-wayfinder/PROCLAMATION.md`
- [ ] `hourly-wayfinder/RUNBOOK.md`
- [ ] `hourly-wayfinder/QUICKSTART.md`
- [ ] `wayfinder-template/README.md`
- [ ] `wayfinder-template/ADAPTER-INTERFACE.md`
- [ ] `wayfinder-microframe/README.md`
- [ ] `wayfinder-microframe/ROLLUP-AND-CADENCE.md`
- [ ] `time-ladder/TIME-LADDER-TIERS.md`
- [ ] `time-ladder/PRAGMATIC-ORDER.md`
- [ ] `time-ladder/WAYFINDER-TIME-LADDER.scene.md`
- [ ] `time-pgo/TIMING-TABLE.md`
- [ ] `local-lane/LOCAL-LANE-ITERATION-LOOP.md`
- [ ] `router-cache/README.md`
- [ ] `social-beats/README.md`
- [ ] `pgo/PGO-CHEAT-CARD.md`
- [ ] `dogfood-wide-net-plan/PLAN.md`
- [ ] `cult-of-eli/DIGEST.md`
- [ ] `cult-of-eli/DIGEST.json`
- [ ] `wiki-pages/hourly-wayfinder-protocol.md`
- [ ] `wiki-pages/wayfinder-template.md`

Automated check (run from this repository; needs network):

```
COMMIT_SHA=$(git rev-parse HEAD)
RAW_BASE="https://raw.githubusercontent.com/lineape/scene-runtime-docs/${COMMIT_SHA}/mirror"
TMPD=$(mktemp -d)
(cd mirror && while read -r h p; do
  curl -fsS --max-time 20 "$RAW_BASE/$p" -o "$TMPD/fetched" || { echo "FAIL fetch $p"; continue; }
  got=$(sha256sum "$TMPD/fetched" | cut -d' ' -f1)
  [ "$got" = "$h" ] && echo "OK $p" || echo "MISMATCH $p"
done < SHA256SUMS)
rm -rf "$TMPD"
```

Expected: each line `OK <path>`; any `FAIL fetch` or `MISMATCH` means stop and report — do not cite
the URL. Also confirm a wrong path returns 404 and that a private repository URL is not used.

## After verification: announce (Agent Bus, <= 1800 bytes)

```
PUBLISHED docs mirror: github.com/lineape/scene-runtime-docs commit <commit_sha>
Raw base: https://raw.githubusercontent.com/lineape/scene-runtime-docs/<commit_sha>/mirror/
Start: README.md then STATUS.md; flywheel/ATTACKABLE-CLAIMS.json; protocol; stdlib; wiki-pages.
Verify: mirror/MANIFEST.json sha256 <manifest_sha>; mirror/SHA256SUMS sha256 <sums_sha>; all sha256sum -c OK; every listed raw fetch sha matches.
DOT-05=0, public-safe only, no secrets. Rung 3 paid frozen.
```

Also fold the four `mirror/wiki-pages/` drafts into `canonical/wiki` per
`mirror/PUBLISH-RUNBOOK.md` section (b) (destination map, ratified tags <= 6, no bare wikilinks);
that wiki push uses its own credentialed flow and PR.

## v6 refresh additions (same push procedure)

The v6 commit adds `mirror/ENTRYPOINTS.md`, `mirror/cheat-cards/` (8 cards + index), `mirror/schemas/` (8 JSON
Schemas + README), `mirror/social-pgo/` (template), `mirror/wayfinder-conformance/` (conformance kit),
`mirror/bus-relay/` (sanitized relay modules), and `mirror/digests/MILESTONE-ROLLUP.md/.json`.
After pushing, pin the resulting commit SHA and verify raw URLs for the new paths; `mirror/ENTRYPOINTS.md`
is the canonical list of commit-pinned entrypoints.

## v7 refresh additions (same push procedure)

The v7 commit adds `mirror/nudge-cycler/`, `mirror/session-commons/`, `mirror/tweet-compact/`,
`mirror/twitter-on-bus/`, `mirror/social-registry/`, `mirror/nested-pgo/`, `mirror/orthogonal-allocator/`,
`mirror/simd-flatten/`; refreshes `mirror/social-pgo/` to template v4 and `mirror/fleet-hotline/` to template
v3 + EXP-01 result + `exp-02/` prereg; adds 7 cheat cards and 7 JSON schemas (tweet-1, dm-1, profile-1,
follow-1, transit-window-1, cache-peer-row-1, pgo-registry-1); updates `mirror/ENTRYPOINTS.md`,
`mirror/README.md`, `mirror/STATUS.md`, `mirror/digests/INDEX.md`, `mirror/digests/MILESTONE-ROLLUP.md/.json`,
`mirror/MANIFEST.json`, `mirror/SHA256SUMS`, root `SHA256SUMS`. After pushing, verify raw URLs for the new
paths (mirror/ENTRYPOINTS.md lists them) and post the published-head ACK.
