"""verify_bundle.py - read-only verifier for the Downstairs R&D public mirror bundle.

Usage:
  python3 -O -W error verify_bundle.py --self-test
  python3 -O -W error verify_bundle.py [MIRROR_OR_PACK_DIR]

Checks mirror/MANIFEST.json against disk, mirror/SHA256SUMS against disk (including
MANIFEST.json), required files, wiki-page frontmatter/line/wikilink rules, and a strict
public-safety scan (private absolute paths, home shorthand, credentials, emails, LAN IPs
and .lan hostnames). Pure Python 3 stdlib. Verification never writes to the bundle.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

SCHEMA = "t1c-public-mirror-bundle/1"
MANIFEST_NAME = "MANIFEST.json"
SUMS_NAME = "SHA256SUMS"
MAX_SCAN_BYTES = 2 * 1024 * 1024
REQUIRED = (
    "README.md",
    "PUBLISH-RUNBOOK.md",
    "STATUS.md",
    "flywheel/FRACTAL-FORK-FLYWHEEL.md",
    "flywheel/ATTACKABLE-CLAIMS.json",
    "protocol/AGENT-INTERACTION-PROTOCOL.md",
    "kv-bootloader/PENDING.md",
    "stdlib/README.md",
    "stdlib/ARCHITECTURE.md",
)
WIKI_REQUIRED = (
    "wiki-pages/fractal-fork-flywheel.md",
    "wiki-pages/agent-interaction-protocol.md",
    "wiki-pages/scene-runtime-stdlib-loop.md",
    "wiki-pages/zero-dollar-local-loop-receipts-20261221.md",
    "wiki-pages/hourly-wayfinder-protocol.md",
    "wiki-pages/wayfinder-template.md",
)
ALL_REQUIRED = REQUIRED + WIKI_REQUIRED
STRICT_PATTERNS = (
    ("private_path", "/ho" + "me/"),
    ("private_path", "/Us" + "ers/"),
    ("private_path", "/wo" + "rk/"),
    ("private_path", "/ro" + "ot/"),
    ("private_path", "C:\\" + "Us" + "ers\\"),
    ("private_path", "~" + "/"),
    ("credential", "author" + "ization="),
    ("credential", "Author" + "ization:"),
    ("credential", "Bear" + "er "),
    ("credential", "pass" + "word"),
    ("credential", "api_" + "key"),
    ("credential", "sk-" + "live"),
    ("credential", "sk-" + "ant-"),
    ("credential", "gh" + "p_"),
    ("credential", "AK" + "IA"),
    ("credential", "xo" + "x"),
    ("credential", "AI" + "za"),
    ("credential", "sec" + "ret="),
    ("credential", "-----BEGIN " + "PRIVATE KEY-----"),
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]{1,64}\x40[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,24}")
LAN_IP_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|169\.254\.\d{1,3}\.\d{1,3})\b"
)
LAN_HOST_RE = re.compile(r"\b[a-z0-9][a-z0-9-]*\.lan\b", re.IGNORECASE)


class BundleError(Exception):
    """Fail-closed verification error."""


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def list_files(root):
    root = Path(root)
    if not root.is_dir():
        raise BundleError("not a directory: " + str(root))
    out = []
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            p = Path(base) / name
            if p.is_symlink():
                raise BundleError("refusing symlink: " + p.relative_to(root).as_posix())
            out.append(p.relative_to(root).as_posix())
    return sorted(out)


def scan_text(text):
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for kind, pat in STRICT_PATTERNS:
            if pat in line:
                hits.append({"line": lineno, "kind": kind})
        if EMAIL_RE.search(line):
            hits.append({"line": lineno, "kind": "email"})
        if LAN_IP_RE.search(line):
            hits.append({"line": lineno, "kind": "lan_ip"})
        if LAN_HOST_RE.search(line):
            hits.append({"line": lineno, "kind": "lan_host"})
    return hits


def parse_sums(path):
    entries = {}
    problems = []
    text = Path(path).read_text(encoding="utf-8")
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\n")
        if not line:
            continue
        m = re.match(r"^([0-9a-f]{64})  (.+)$", line)
        if not m:
            problems.append("SHA256SUMS line %d malformed" % lineno)
            continue
        digest, rel = m.group(1), m.group(2)
        if rel.startswith("/") or ".." in rel.split("/"):
            problems.append("SHA256SUMS line %d unsafe path %s" % (lineno, rel))
            continue
        if rel in entries:
            problems.append("SHA256SUMS duplicate %s" % rel)
            continue
        entries[rel] = digest
    return entries, problems


def check_wiki_page(path, rel):
    problems = []
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return [rel + ": unreadable: " + str(exc)]
    lines = text.splitlines()
    if len(lines) < 5 or lines[0] != "---":
        return [rel + ": missing opening frontmatter delimiter"]
    end = None
    for idx in range(1, len(lines)):
        if lines[idx] == "---":
            end = idx
            break
    if end is None:
        return [rel + ": missing closing frontmatter delimiter"]
    keys = {}
    for row in lines[1:end]:
        if ":" in row:
            key, value = row.split(":", 1)
            keys[key.strip()] = value.strip()
    for key in ("title", "type", "updated", "tags"):
        if key not in keys:
            problems.append(rel + ": missing frontmatter key " + key)
    tags_line = keys.get("tags", "")
    tags = []
    if tags_line.startswith("[") and tags_line.endswith("]"):
        tags = [tag.strip() for tag in tags_line[1:-1].split(",") if tag.strip()]
    if not tags:
        problems.append(rel + ": no tags list")
    if len(tags) > 6:
        problems.append(rel + ": more than 6 tags")
    if len(lines) > 170:
        problems.append(rel + ": exceeds 170 lines")
    body = "\n".join(lines[end + 1:])
    if "[[" in body:
        problems.append(rel + ": bare wikilink in body")
    return problems


def verify(root, require_complete=True):
    root = Path(root)
    if not (root / MANIFEST_NAME).exists() and (root / "mirror" / MANIFEST_NAME).exists():
        root = root / "mirror"
    problems = []
    result = {
        "ok": False,
        "root": str(root),
        "files": 0,
        "scanned": 0,
        "wiki_pages": 0,
        "problems": problems,
    }
    if not root.is_dir():
        problems.append("bundle directory not found")
        return result
    try:
        files = list_files(root)
    except BundleError as exc:
        problems.append(str(exc))
        return result
    result["files"] = len(files)
    if require_complete:
        for rel in ALL_REQUIRED:
            if rel not in files:
                problems.append("missing required file: " + rel)
    manifest_path = root / MANIFEST_NAME
    if not manifest_path.exists():
        problems.append("missing " + MANIFEST_NAME)
        return result
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append("MANIFEST.json unreadable: " + str(exc))
        return result
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        problems.append("MANIFEST.json schema mismatch")
    mfiles = {}
    raw_files = manifest.get("files", []) if isinstance(manifest, dict) else []
    if not isinstance(raw_files, list):
        problems.append("MANIFEST.json files is not a list")
        raw_files = []
    for entry in raw_files:
        if not isinstance(entry, dict) or "path" not in entry or "sha256" not in entry or "bytes" not in entry:
            problems.append("MANIFEST.json malformed file entry")
            continue
        rel = entry["path"]
        if rel in mfiles:
            problems.append("MANIFEST.json duplicate " + str(rel))
            continue
        mfiles[rel] = entry
    expected_manifest_set = set(files) - {MANIFEST_NAME, SUMS_NAME}
    if set(mfiles) != expected_manifest_set:
        missing = sorted(expected_manifest_set - set(mfiles))
        extra = sorted(set(mfiles) - expected_manifest_set)
        if missing:
            problems.append("MANIFEST.json missing files: " + ", ".join(missing))
        if extra:
            problems.append("MANIFEST.json lists unknown files: " + ", ".join(extra))
    for rel, entry in sorted(mfiles.items()):
        p = root / rel
        if not p.exists():
            continue
        try:
            size = p.stat().st_size
            digest = sha256_file(p)
        except OSError as exc:
            problems.append(rel + ": unreadable: " + str(exc))
            continue
        if int(entry.get("bytes", -1)) != size:
            problems.append(rel + ": manifest bytes mismatch")
        if entry.get("sha256") != digest:
            problems.append(rel + ": manifest sha256 mismatch")
    sums_path = root / SUMS_NAME
    if not sums_path.exists():
        problems.append("missing " + SUMS_NAME)
    else:
        sums, sum_problems = parse_sums(sums_path)
        problems.extend(sum_problems)
        expected_sums_set = set(files) - {SUMS_NAME}
        if set(sums) != expected_sums_set:
            missing = sorted(expected_sums_set - set(sums))
            extra = sorted(set(sums) - expected_sums_set)
            if missing:
                problems.append("SHA256SUMS missing files: " + ", ".join(missing))
            if extra:
                problems.append("SHA256SUMS lists unknown files: " + ", ".join(extra))
        if MANIFEST_NAME not in sums:
            problems.append("SHA256SUMS must include " + MANIFEST_NAME)
        for rel, expected in sorted(sums.items()):
            p = root / rel
            if not p.exists():
                continue
            try:
                actual = sha256_file(p)
            except OSError as exc:
                problems.append(rel + ": unreadable: " + str(exc))
                continue
            if actual != expected:
                problems.append(rel + ": SHA256SUMS mismatch")
    scanned = 0
    for rel in files:
        p = root / rel
        try:
            size = p.stat().st_size
            raw = p.read_bytes()
        except OSError as exc:
            problems.append(rel + ": unreadable: " + str(exc))
            continue
        if size > MAX_SCAN_BYTES:
            problems.append(rel + ": exceeds scan size limit")
            continue
        if b"\x00" in raw:
            problems.append(rel + ": binary NUL byte in text bundle")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(rel + ": not valid UTF-8")
            continue
        scanned += 1
        for hit in scan_text(text):
            problems.append("%s:%d: public-safety hit (%s)" % (rel, hit["line"], hit["kind"]))
    result["scanned"] = scanned
    wiki_count = 0
    for rel in files:
        if rel.startswith("wiki-pages/") and rel.endswith(".md"):
            wiki_count += 1
            problems.extend(check_wiki_page(root / rel, rel))
    result["wiki_pages"] = wiki_count
    if require_complete and wiki_count != len(WIKI_REQUIRED):
        problems.append("expected %d wiki pages, found %d" % (len(WIKI_REQUIRED), wiki_count))
    result["ok"] = len(problems) == 0
    return result


def write_sums(root, rels):
    root = Path(root)
    lines = []
    for rel in rels:
        lines.append(sha256_file(root / rel) + "  " + rel)
    (root / SUMS_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_mini(root):
    root = Path(root) / "mirror"
    files = {
        "README.md": "Mini bundle\n",
        "PUBLISH-RUNBOOK.md": "Runbook\n",
        "STATUS.md": "Status\nmeasured\n",
        "flywheel/FRACTAL-FORK-FLYWHEEL.md": "Flywheel\n",
        "flywheel/ATTACKABLE-CLAIMS.json": "{\"claims\": []}\n",
        "protocol/AGENT-INTERACTION-PROTOCOL.md": "Protocol\n",
        "kv-bootloader/PENDING.md": "Pending\n",
        "stdlib/README.md": "Stdlib\n",
        "stdlib/ARCHITECTURE.md": "Architecture\n",
    }
    page = "---\ntitle: 'Page'\ntype: methodology\nupdated: 2026-12-21\ntags: [strata, testing]\n---\n\nPage body.\n"
    for rel in WIKI_REQUIRED:
        files[rel] = page
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    entries = []
    for rel in sorted(files):
        data = (root / rel).read_bytes()
        entries.append({"path": rel, "bytes": len(data), "sha256": sha256_bytes(data), "status": "open", "origin": "self-test"})
    manifest = {
        "schema": SCHEMA,
        "bundle": "self-test",
        "generated_utc": "2026-12-21T00:00:00Z",
        "files": entries,
    }
    (root / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_sums(root, sorted(list(files.keys()) + [MANIFEST_NAME]))
    return root


def self_test():
    passed = 0
    failed = 0

    def check(name, cond):
        nonlocal passed, failed
        if cond:
            passed += 1
            print("ok " + name)
        else:
            failed += 1
            print("FAIL " + name)

    clean = "Public mirror text with loopback 127.0.0.1 and localhost and <org>.\n"
    check("clean_text_passes", scan_text(clean) == [])
    check("private_home_absolute_detected", len(scan_text("see /ho" + "me/x\n")) == 1)
    check("private_workspace_absolute_detected", len(scan_text("see /wo" + "rk/x\n")) == 1)
    check("home_shorthand_detected", len(scan_text("see ~" + "/x\n")) == 1)
    check("email_detected", len(scan_text("contact a" + "@b.example\n")) >= 1)
    check("lan_ip_detected", len(scan_text("host 192." + "168.1.5\n")) >= 1)
    check("credential_detected", len(scan_text("api_" + "key=abc\n")) >= 1)

    with tempfile.TemporaryDirectory() as td:
        root = make_mini(td)
        good_files = list_files(root)
        res = verify(root)
        check("mini_bundle_valid", res["ok"] is True and res["problems"] == [])
        (root / "README.md").write_text("Mini tampered\n", encoding="utf-8")
        res_tamper = verify(root)
        check("tamper_detected", res_tamper["ok"] is False and len(res_tamper["problems"]) >= 1)
        (root / "README.md").write_text("Mini bundle\n", encoding="utf-8")
        write_sums(root, sorted(set(good_files) - {SUMS_NAME}))
        res_restored = verify(root)
        check("restored_bundle_valid", res_restored["ok"] is True)
        (root / "extra.txt").write_text("x\n", encoding="utf-8")
        res_extra = verify(root)
        check("extra_file_detected", res_extra["ok"] is False)
        (root / "extra.txt").unlink()
        sums_path = root / SUMS_NAME
        lines = [ln for ln in sums_path.read_text(encoding="utf-8").splitlines() if not ln.endswith("  " + MANIFEST_NAME)]
        sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        res_missing = verify(root)
        check("missing_manifest_in_sums_detected", res_missing["ok"] is False)
        write_sums(root, sorted(set(good_files) - {SUMS_NAME}))
        bad_page = "---\ntitle: 'Bad'\ntype: methodology\nupdated: 2026-12-21\ntags: [a, b, c, d, e, f, g]\n---\n\nBad body.\n\n[[wikilink]]\n"
        (root / WIKI_REQUIRED[0]).write_text(bad_page, encoding="utf-8")
        res_wiki = verify(root)
        tag_hit = any("more than 6 tags" in item for item in res_wiki["problems"])
        link_hit = any("bare wikilink" in item for item in res_wiki["problems"])
        check("wiki_tag_and_wikilink_rules_detected", res_wiki["ok"] is False and tag_hit and link_hit)

    print("selftest: passed=%d failed=%d" % (passed, failed))
    return 0 if failed == 0 else 1


def main(argv):
    args = list(argv[1:])
    if "--self-test" in args:
        return self_test()
    if len(args) > 1:
        print("usage: verify_bundle.py [--self-test] [MIRROR_OR_PACK_DIR]", file=sys.stderr)
        return 2
    if args:
        root = Path(args[0])
    else:
        root = Path(__file__).resolve().parent.parent
    res = verify(root)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
