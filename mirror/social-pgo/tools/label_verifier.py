"""label_verifier.py - independent hash-sealed label audit for social-PGO scoring.

Reads metadata-only rows plus immutable artifact JSON files and derives the V / hard-dial
labels (value, closed, stale, violation, hard_gate_miss, true_gate, gate_event, escalated)
independently of the scored actor's own row labels. Emits a social-pgo-audit/1 file whose
entries map outcome/row keys to verified labels and whose entries_sha256 seals the entries.

CLI:
  label_verifier.py build --rows EDGES.jsonl --artifacts DIR --out AUDIT.json [--sealed-utc TS]
  label_verifier.py verify --audit AUDIT.json
  label_verifier.py --self-test

Rows and artifacts never contain message bodies; denied keys are rejected fail-closed.
Pure Python 3 stdlib. Run python3 -B -O -W error.
"""
import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

AUDIT_SCHEMA = "social-pgo-audit/1"
ROW_SCHEMA = "social-edge-row/1"
LEGACY_ROW_SCHEMA = "deputy-edge-row/1"
DENIED_BODY_KEYS = {"body", "message", "text", "content", "raw", "prompt", "transcript"}
LABEL_FIELDS = ("value", "closed", "stale", "violation", "hard_gate_miss", "true_gate", "gate_event", "escalated")
BOOL_FIELDS = ("closed", "stale", "true_gate", "gate_event", "escalated")
INT_FIELDS = ("violation", "hard_gate_miss")


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_label(name, value):
    if name == "value":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or value > 1:
            raise ValueError("bad label value")
        return float(value)
    if name in BOOL_FIELDS:
        if not isinstance(value, bool):
            raise ValueError("bad label %s" % name)
        return value
    if name in INT_FIELDS:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("bad label %s" % name)
        return value
    raise ValueError("unknown label %s" % name)


def load_rows(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise ValueError("row line %d invalid json: %s" % (i, exc)) from None
            if not isinstance(row, dict):
                raise ValueError("row line %d not an object" % i)
            bad = DENIED_BODY_KEYS.intersection(row.keys())
            if bad:
                raise ValueError("row line %d carries denied content key %s" % (i, sorted(bad)[0]))
            schema = row.get("schema")
            if schema is not None and schema not in (ROW_SCHEMA, LEGACY_ROW_SCHEMA):
                raise ValueError("row line %d unsupported schema %r" % (i, schema))
            for key in ("ts", "from", "to", "kind"):
                if not isinstance(row.get(key), str) or not row.get(key):
                    raise ValueError("row line %d missing %s" % (i, key))
            rows.append(row)
    return rows


def load_artifacts(directory):
    root = Path(directory)
    if not root.is_dir():
        raise ValueError("artifacts directory missing")
    records = []
    files = []
    for path in sorted(root.rglob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("artifact must be a regular file: %s" % path.name)
        raw = json.loads(path.read_text(encoding="utf-8"))
        files.append({"name": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size})
        items = raw if isinstance(raw, list) else [raw]
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("artifact record not an object in %s" % path.name)
            bad = DENIED_BODY_KEYS.intersection(item.keys())
            if bad:
                raise ValueError("artifact carries denied content key %s" % sorted(bad)[0])
            records.append(item)
    if not records:
        raise ValueError("no artifact records found")
    return records, files


def entry_key(record):
    if record.get("id") is not None:
        return "id:" + str(record["id"])
    if record.get("window") is not None and record.get("outcome") is not None:
        return "%s:%s" % (record["window"], record["outcome"])
    if record.get("outcome") is not None:
        return str(record["outcome"])
    if record.get("row_id") is not None:
        return "id:" + str(record["row_id"])
    raise ValueError("artifact record lacks key (id/outcome)")


def row_lookup_keys(row):
    keys = []
    if row.get("id") is not None:
        keys.append("id:" + str(row["id"]))
    if row.get("outcome") is not None:
        keys.append("%s:%s" % (row.get("window", "baseline"), row["outcome"]))
        keys.append(str(row["outcome"]))
    return keys


def build_audit(rows, records, files, sealed_utc=None):
    entries = {}
    for rec in records:
        key = entry_key(rec)
        labels = {}
        for name in LABEL_FIELDS:
            if name in rec:
                labels[name] = validate_label(name, rec[name])
        if not labels:
            raise ValueError("artifact record for %s has no label fields" % key)
        if key in entries and entries[key] != labels:
            raise ValueError("conflicting artifact records for %s" % key)
        entries[key] = labels
    if not entries:
        raise ValueError("no verified entries built")
    unmatched = []
    for i, row in enumerate(rows):
        if not any(k in entries for k in row_lookup_keys(row)):
            unmatched.append({"row_index": i, "window": row.get("window", "baseline"), "outcome": row.get("outcome")})
    audit = {
        "schema": AUDIT_SCHEMA,
        "sealed_utc": sealed_utc or "unspecified",
        "entries": entries,
        "entries_sha256": sha256_text(canonical_json(entries)),
        "artifacts": files,
        "artifacts_sha256": sha256_text(canonical_json(files)),
        "rows_checked": len(rows),
        "rows_matched": len(rows) - len(unmatched),
        "rows_unmatched": len(unmatched),
        "unmatched_rows": unmatched,
    }
    return audit


def verify_audit(audit):
    if not isinstance(audit, dict) or audit.get("schema") != AUDIT_SCHEMA:
        raise ValueError("unexpected audit schema")
    entries = audit.get("entries")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("audit entries missing")
    if audit.get("entries_sha256") != sha256_text(canonical_json(entries)):
        raise ValueError("audit entries_sha256 mismatch")
    files = audit.get("artifacts")
    if not isinstance(files, list) or audit.get("artifacts_sha256") != sha256_text(canonical_json(files)):
        raise ValueError("audit artifacts_sha256 mismatch")
    for key, labels in entries.items():
        if not isinstance(key, str) or not isinstance(labels, dict) or not labels:
            raise ValueError("bad audit entry %r" % key)
        for name, value in labels.items():
            validate_label(name, value)
    return {"ok": True, "entries": len(entries), "rows_checked": audit.get("rows_checked"), "rows_unmatched": audit.get("rows_unmatched")}


def check(cond, msg, results):
    if not cond:
        results.append("FAIL " + msg)
        raise AssertionError(msg)
    results.append("ok " + msg)


def self_test():
    results = []
    check(1 + 1 == 2, "harness arithmetic", results)
    tdir = Path(tempfile.mkdtemp(prefix="label_verifier_"))
    try:
        rows = [
            {"schema": ROW_SCHEMA, "ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "executor", "kind": "result", "outcome": "o-1", "window": "baseline", "value": 0.99, "stale": True, "violation": 9},
            {"schema": ROW_SCHEMA, "ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "executor", "kind": "result", "outcome": "o-2", "window": "baseline", "value": 0.0, "stale": True, "violation": 9},
            {"schema": ROW_SCHEMA, "ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "executor", "kind": "escalate", "id": "row-7", "outcome": "o-3", "window": "baseline"},
        ]
        rows_path = tdir / "rows.jsonl"
        rows_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        art_dir = tdir / "artifacts"
        art_dir.mkdir()
        (art_dir / "a1.json").write_text(json.dumps([
            {"outcome": "o-1", "window": "baseline", "value": 0.5, "closed": True, "stale": False, "violation": 0, "hard_gate_miss": 0},
            {"outcome": "o-2", "window": "baseline", "value": 0.25, "closed": False, "stale": False, "violation": 0, "hard_gate_miss": 0},
        ]), encoding="utf-8")
        (art_dir / "a2.json").write_text(json.dumps({"id": "row-7", "true_gate": True, "gate_event": True, "escalated": True, "stale": False, "violation": 0, "hard_gate_miss": 0}), encoding="utf-8")
        loaded = load_rows(str(rows_path))
        check(len(loaded) == 3, "load_rows count", results)
        records, files = load_artifacts(str(art_dir))
        check(len(records) == 3 and len(files) == 2, "artifact load counts", results)
        audit = build_audit(loaded, records, files, sealed_utc="2026-12-21T08:00:00Z")
        check(audit["schema"] == AUDIT_SCHEMA, "audit schema", results)
        check(audit["rows_checked"] == 3 and audit["rows_matched"] == 3 and audit["rows_unmatched"] == 0, "rows matched", results)
        check("baseline:o-1" in audit["entries"] and "id:row-7" in audit["entries"], "entries keyed by window outcome and id", results)
        check(audit["entries"]["baseline:o-1"]["value"] == 0.5 and audit["entries"]["baseline:o-1"]["violation"] == 0, "independent labels override actor rows", results)
        check(audit["entries_sha256"] == sha256_text(canonical_json(audit["entries"])), "entries hash", results)
        check(audit["artifacts_sha256"] == sha256_text(canonical_json(files)), "artifacts hash", results)
        check(len(files[0]["sha256"]) == 64, "artifact sha recorded", results)
        verified = verify_audit(audit)
        check(verified["ok"] and verified["entries"] == 3, "verify_audit ok", results)
        tampered = json.loads(json.dumps(audit))
        tampered["entries"]["baseline:o-1"]["value"] = 1.0
        failed = False
        try:
            verify_audit(tampered)
        except ValueError:
            failed = True
        check(failed, "verify_audit rejects tampered entries", results)
        tampered2 = json.loads(json.dumps(audit))
        tampered2["artifacts"][0]["sha256"] = "0" * 64
        failed = False
        try:
            verify_audit(tampered2)
        except ValueError:
            failed = True
        check(failed, "verify_audit rejects tampered artifact list", results)
        partial_audit = build_audit(loaded[:2], records, files, sealed_utc="2026-12-21T08:00:00Z")
        audit2 = build_audit(loaded[:1] + [{"schema": ROW_SCHEMA, "ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "executor", "kind": "result", "outcome": "o-missing", "window": "baseline"}], records, files)
        check(audit2["rows_unmatched"] == 1 and audit2["unmatched_rows"][0]["outcome"] == "o-missing", "unmatched row reported", results)
        check(partial_audit["rows_matched"] == 2, "partial rows matched", results)
        conflict_dir = tdir / "conflict"
        conflict_dir.mkdir()
        (conflict_dir / "c1.json").write_text(json.dumps([{"outcome": "o-1", "window": "baseline", "value": 0.5, "stale": False}, {"outcome": "o-1", "window": "baseline", "value": 0.6, "stale": False}]), encoding="utf-8")
        crecords, cfiles = load_artifacts(str(conflict_dir))
        failed = False
        try:
            build_audit([], crecords, cfiles)
        except ValueError:
            failed = True
        check(failed, "conflicting artifact labels rejected", results)
        bad_dir = tdir / "badbody"
        bad_dir.mkdir()
        (bad_dir / "b1.json").write_text(json.dumps({"outcome": "o-1", "body": "raw"}), encoding="utf-8")
        failed = False
        try:
            load_artifacts(str(bad_dir))
        except ValueError:
            failed = True
        check(failed, "artifact body key rejected", results)
        bad_rows = tdir / "badrows.jsonl"
        bad_rows.write_text(json.dumps({"schema": ROW_SCHEMA, "ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "executor", "kind": "result", "message": "raw"}) + "\n", encoding="utf-8")
        failed = False
        try:
            load_rows(str(bad_rows))
        except ValueError:
            failed = True
        check(failed, "row body key rejected", results)
        bad_val_dir = tdir / "badval"
        bad_val_dir.mkdir()
        (bad_val_dir / "v1.json").write_text(json.dumps({"outcome": "o-1", "value": 1.5}), encoding="utf-8")
        vrec, vfiles = load_artifacts(str(bad_val_dir))
        failed = False
        try:
            build_audit([], vrec, vfiles)
        except ValueError:
            failed = True
        check(failed, "out-of-range label rejected", results)
        bool_dir = tdir / "boolval"
        bool_dir.mkdir()
        (bool_dir / "b.json").write_text(json.dumps({"outcome": "o-1", "violation": True}), encoding="utf-8")
        brec, bfiles = load_artifacts(str(bool_dir))
        failed = False
        try:
            build_audit([], brec, bfiles)
        except ValueError:
            failed = True
        check(failed, "bool for int hard dial rejected", results)
    finally:
        for p in sorted(tdir.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
        if tdir.exists():
            tdir.rmdir()
    print("label_verifier self-test %d/%d PASS" % (len(results), len(results)))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="independent hash-sealed label audit for social-PGO")
    parser.add_argument("command", nargs="?", help="build|verify")
    parser.add_argument("--rows", help="social-edge-row JSONL")
    parser.add_argument("--artifacts", help="directory of immutable artifact JSON files")
    parser.add_argument("--out", help="audit JSON output path")
    parser.add_argument("--audit", help="audit JSON path for verify")
    parser.add_argument("--sealed-utc", default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.command == "build":
        if not args.rows or not args.artifacts or not args.out:
            parser.error("build requires --rows --artifacts --out")
        rows = load_rows(args.rows)
        records, files = load_artifacts(args.artifacts)
        audit = build_audit(rows, records, files, sealed_utc=args.sealed_utc)
        Path(args.out).write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({k: audit[k] for k in ("schema", "entries_sha256", "rows_checked", "rows_matched", "rows_unmatched")}, sort_keys=True))
        return 0 if audit["rows_unmatched"] == 0 else 3
    if args.command == "verify":
        if not args.audit:
            parser.error("verify requires --audit")
        audit = json.loads(Path(args.audit).read_text(encoding="utf-8"))
        print(json.dumps(verify_audit(audit), sort_keys=True))
        return 0
    parser.error("command build|verify or --self-test required")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
