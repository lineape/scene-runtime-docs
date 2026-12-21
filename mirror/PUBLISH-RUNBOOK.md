# Publish Runbook — Public Mirror Bundle v3

Status: open (operator action pending) | Audience: publishing operator with repository and wiki write access

This runbook turns the sealed local `mirror/` directory into readable public URLs. It assumes the
bundle is intact and has not been edited. Do not add secrets, tokens, private paths, LAN addresses,
emails, or raw transcripts at any step. Do not push to the private Scene Runtime repository; this
bundle targets a public documentation repository or a public branch and, separately, the canonical wiki.

Placeholders used below: `<bundle-dir>` (the sealed pack or extracted copy containing `mirror/`),
`<org>` and `<repo>` (public GitHub destination), `<branch>`, `<commit_sha>` (40 hex characters),
`<wiki-org>`, `<wiki-repo>`, `<wiki_commit_sha>`, then `raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/<path>`.

## 0. Pre-flight verification (local, offline)

```
export BUNDLE_DIR="<bundle-dir>"
(cd "$BUNDLE_DIR/mirror" && sha256sum -c SHA256SUMS)
python3 -O -W error "$BUNDLE_DIR/mirror/tools/verify_bundle.py" "$BUNDLE_DIR/mirror"
python3 -O -W error "$BUNDLE_DIR/mirror/tools/verify_bundle.py" --self-test
```

Expected: `sha256sum -c` reports every line OK; the verifier prints `"ok": true` with zero
problems; the self-test exits 0 with zero failures. Confirm `git status` or your copy tool shows no
untracked files under `mirror/` beyond the listed set. If any check fails, stop and re-extract the
bundle from the sealed pack; do not publish a repaired copy without a new version and receipt.

## (a) Create or push to a public repository or branch

Choose one path:

- **A. Fresh public repository** (recommended for a first mirror): the bundle lives under `mirror/`
  on the default branch, so raw URLs begin `.../<commit_sha>/mirror/`.
- **B. New branch in an existing public repository**: add `mirror/` on a branch, open a PR if the
  repository uses review, and merge with owner approval. Never force-push another author's branch.
  If `mirror/` already exists there, use a new versioned branch or get owner approval before
  replacing contents.

### A. Fresh public repository

```
export ORG="<org>"
export REPO="<repo>"
export BRANCH="<branch>"
export WORK="$(mktemp -d)"
gh repo create "$ORG/$REPO" --public --description "Downstairs R&D public-safe documentation mirror bundle v1"
git clone "https://github.com/$ORG/$REPO.git" "$WORK/repo"
cd "$WORK/repo"
git switch -c "$BRANCH"
mkdir -p mirror
cp -R "$BUNDLE_DIR/mirror/." mirror/
git status --short
git add mirror
git commit -m "docs: add public-safe Downstairs R&D mirror bundle v1"
git push -u origin "$BRANCH"
```

If the empty repository's default branch is not yet initialized, `git switch -c "$BRANCH"` still
works; the push creates the branch. Create the repository as public only after the pre-flight checks
and owner approval. `gh auth login` must be completed outside this runbook; never paste or commit a
token.

### B. New branch in an existing public repository

```
export ORG="<org>"
export REPO="<repo>"
export BRANCH="<branch>"
export WORK="$(mktemp -d)"
git clone "https://github.com/$ORG/$REPO.git" "$WORK/repo"
cd "$WORK/repo"
git fetch origin
git switch -c "$BRANCH" "origin/main"
mkdir -p mirror
cp -R "$BUNDLE_DIR/mirror/." mirror/
git status --short
git add mirror
git commit -m "docs: add public-safe Downstairs R&D mirror bundle v1"
git push -u origin "$BRANCH"
```

Substitute the repository's real default branch for `origin/main` if different. If branch
protection requires a PR, open one against the default branch and wait for review instead of
pushing to the protected branch.

### Produce commit-pinned URLs (only after the push succeeds)

```
cd "$WORK/repo"
export COMMIT_SHA="$(git rev-parse HEAD)"
export RAW_BASE="https://raw.githubusercontent.com/$ORG/$REPO/$COMMIT_SHA/mirror"
export BLOB_BASE="https://github.com/$ORG/$REPO/blob/$COMMIT_SHA/mirror"
printf 'commit=%s\nraw=%s\nblob=%s\n' "$COMMIT_SHA" "$RAW_BASE" "$BLOB_BASE"
```

Record in a publication receipt (outside the mirror): repository, branch, `COMMIT_SHA`, timestamp
UTC, `sha256sum "$BUNDLE_DIR/mirror/SHA256SUMS"`, `sha256sum "$BUNDLE_DIR/mirror/MANIFEST.json"`,
and the verification results from section (c). Use the raw base pattern
`https://raw.githubusercontent.com/<org>/<repo>/<commit_sha>/mirror/<path>` in any Bus or wiki
pointer. Branch URLs are mutable; always publish the commit-pinned form.

## (b) Fold files into canonical/wiki pages

Destination mapping (the stdlib page filename changes at the destination):

| Bundle source | Canonical wiki destination |
|---|---|
| `mirror/wiki-pages/fractal-fork-flywheel.md` | `knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md` |
| `mirror/wiki-pages/agent-interaction-protocol.md` | `knowledge/downstairs-rd/wiki/agent-interaction-protocol.md` |
| `mirror/wiki-pages/scene-runtime-stdlib-loop.md` | `knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md` |
| `mirror/wiki-pages/zero-dollar-local-loop-receipts-20261221.md` | `knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md` |

### Wiki rules

- Keep frontmatter keys `title`, `type`, `updated`, `tags`; keep `type: methodology` unless the wiki
  owner says otherwise.
- Tags must come only from the ratified tag vocabulary in `knowledge/CONTEXT.md` (`## Tags`); at
  most 6 tags per page. The drafts currently use 4–5 ratified tags each. Do not invent a tag.
- At most 170 lines per page. Check with `wc -l`.
- No bare wikilinks (`[[...]]`) in the body. Cross-links use the plain repository path form, for
  example `knowledge/downstairs-rd/wiki/agent-interaction-protocol.md`.
- No emoji, no private paths, no LAN IPs, no emails, no tokens. Loopback literals
  (`127.0.0.1`, `localhost`, `::1`) are the only addresses retained from measurements.
- A parallel single-page wiki quick-PR handles the flywheel page. Before applying, check the target
  branch and recent commits: if `knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md` already
  exists from that PR, skip it here or reconcile with its owner instead of creating a duplicate.
  Do not overwrite unrelated edits.
- Reuse the proposed branch `docs/downstairs-rd-20261221` only if it does not already carry other
  in-flight work; otherwise choose a fresh branch from the current default branch.

### Commands

```
export WIKI_DIR="<canonical-wiki-repo-dir>"
export WIKI_BRANCH="docs/downstairs-rd-20261221"
cd "$WIKI_DIR"
git fetch origin
git switch -c "$WIKI_BRANCH" "origin/main"
mkdir -p knowledge/downstairs-rd/wiki
cp "$BUNDLE_DIR/mirror/wiki-pages/fractal-fork-flywheel.md" knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md
cp "$BUNDLE_DIR/mirror/wiki-pages/agent-interaction-protocol.md" knowledge/downstairs-rd/wiki/agent-interaction-protocol.md
cp "$BUNDLE_DIR/mirror/wiki-pages/scene-runtime-stdlib-loop.md" knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md
cp "$BUNDLE_DIR/mirror/wiki-pages/zero-dollar-local-loop-receipts-20261221.md" knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md
wc -l knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md knowledge/downstairs-rd/wiki/agent-interaction-protocol.md knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md
grep -n '\[\[' knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md knowledge/downstairs-rd/wiki/agent-interaction-protocol.md knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md || true
git diff --check
```

Then run the canonical wiki repository's own catalog build and link-report gate before committing.
The earlier batch for this area used a catalog build plus a link report in gate mode; use the
repository's documented command names, and do not merge if the link gate reports findings.

```
git add knowledge/downstairs-rd/wiki/fractal-fork-flywheel.md knowledge/downstairs-rd/wiki/agent-interaction-protocol.md knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md knowledge/downstairs-rd/wiki/zero-dollar-local-loop-receipts-20261221.md
git commit -m "docs(downstairs-rd): add flywheel, protocol, stdlib proposal and local-loop receipts"
git push -u origin "$WIKI_BRANCH"
```

Open one wiki PR per batch; do not force-push; record the wiki PR URL, branch head sha, catalog
result, and link-report result in the publication receipt.

## (c) Verification curl checklist

Run after the raw repository commit exists. Set the destination and commit pin:

```
export ORG="<org>"
export REPO="<repo>"
export COMMIT_SHA="<commit_sha>"
export RAW_BASE="https://raw.githubusercontent.com/$ORG/$REPO/$COMMIT_SHA/mirror"
```

### 1. HTTP status and size for every bundle path

```
for p in README.md STATUS.md PUBLISH-RUNBOOK.md MANIFEST.json SHA256SUMS \
  flywheel/FRACTAL-FORK-FLYWHEEL.md flywheel/ATTACKABLE-CLAIMS.json \
  protocol/AGENT-INTERACTION-PROTOCOL.md kv-bootloader/PENDING.md \
  stdlib/README.md stdlib/ARCHITECTURE.md \
  wiki-pages/fractal-fork-flywheel.md wiki-pages/agent-interaction-protocol.md \
  wiki-pages/scene-runtime-stdlib-loop.md wiki-pages/zero-dollar-local-loop-receipts-20261221.md \
  tools/verify_bundle.py; do
  curl -fsSL -o /dev/null -w '%{http_code} %{size_download} %{url_effective}\n' "$RAW_BASE/$p"
done
```

Every line must show HTTP `200` and a nonzero size. A `404` means the repository or branch is not
public, the commit sha is wrong, or the path is wrong.

### 2. SHA-256 check of every downloaded file against published SHA256SUMS

```
WORK="$(mktemp -d)"
curl -fsSL "$RAW_BASE/SHA256SUMS" -o "$WORK/SHA256SUMS"
sha256sum "$WORK/SHA256SUMS"
while read -r expected rel; do
  mkdir -p "$WORK/$(dirname "$rel")"
  curl -fsSL "$RAW_BASE/$rel" -o "$WORK/$rel"
  actual="$(sha256sum "$WORK/$rel" | cut -d' ' -f1)"
  if [ "$actual" = "$expected" ]; then
    printf 'OK       %s\n' "$rel"
  else
    printf 'MISMATCH %s expected=%s actual=%s\n' "$rel" "$expected" "$actual"
  fi
done < "$WORK/SHA256SUMS"
rm -rf "$WORK"
```

Every line must print `OK`. Compare the printed `sha256sum` of the downloaded `SHA256SUMS` with
`<expected_sums_sha256>` from the sealed pack receipt; they must match. The published
`SHA256SUMS` does not list itself, so this outer comparison is the check for `SHA256SUMS` itself.

### 3. Unauthenticated access and commit pin

```
env -u GH_TOKEN -u GITHUB_TOKEN -u GITHUB_ENTERPRISE_TOKEN \
  curl -fsS -o /dev/null -w '%{http_code}\n' "$RAW_BASE/README.md"
git ls-remote "https://github.com/$ORG/$REPO.git" "refs/heads/<branch>"
curl -fsSL "$RAW_BASE/MANIFEST.json" | python3 -O -W error -c 'import json,sys; d=json.load(sys.stdin); print(d["schema"], len(d["files"]))'
curl -fsSL "$RAW_BASE/README.md" | head -n 5
```

Expected: `200`; the branch head matches `<commit_sha>` at publication time (if the branch later
advances, keep using `<commit_sha>` for the mirror); `MANIFEST.json` prints
`t1c-public-mirror-bundle/1` and the expected file count; the README first lines match locally.
Also open the human page once in a private/incognito browser:
`https://github.com/<org>/<repo>/blob/<commit_sha>/mirror/README.md`.

### 4. Wiki pages, after merge

```
curl -fsSL "https://raw.githubusercontent.com/<wiki-org>/<wiki-repo>/<wiki_commit_sha>/knowledge/downstairs-rd/wiki/scene-runtime-stdlib-loop-proposal.md" | head -n 12
curl -fsSL "https://raw.githubusercontent.com/<wiki-org>/<wiki-repo>/<wiki_commit_sha>/knowledge/downstairs-rd/wiki/agent-interaction-protocol.md" | head -n 12
```

Each response must start with the page frontmatter (`---`, title, type, updated, tags) and return
HTTP 200 without authentication. Record the wiki commit sha in the publication receipt.

### Checklist before announcing the mirror

- [ ] Pre-flight `sha256sum -c` and verifier passed locally.
- [ ] Public repository or branch pushed; `COMMIT_SHA` recorded (40 hex).
- [ ] All 16 raw paths return HTTP 200; every `SHA256SUMS` line verifies `OK`.
- [ ] Downloaded `SHA256SUMS` sha matches the sealed pack receipt.
- [ ] Unauthenticated curl (tokens unset) returns 200; commit pin confirmed.
- [ ] Wiki pages passed catalog and link gates; no duplicate or clobbered pages; PR recorded.
- [ ] Publication receipt written outside the bundle; no secrets or tokens recorded.
- [ ] Announcement uses commit-pinned raw URLs and carries no private paths, LAN IPs, or tokens.

## Caveats

- GitHub raw responses can be cached briefly; trust the sha256 and the commit pin, not a branch URL.
- If the destination requires authentication for raw files, Gemini and other public readers cannot
  use it; the repository must be public for this bundle to serve its purpose.
- If any file must change after publication, publish a new commit and a new receipt; do not edit a
  published commit or silently replace files.
