"""edge_logger.py - metadata-only append logger for social-edge-row/1 exchange rows.

Commands:
  append --log FILE --from A --to B --kind K --bytes N [--outcome ID] [--window baseline|treatment]
         [--turns N] [--idle] [--latency-sec X] [--pointer-only] [--expected-route]
         [--value X] [--closed|--no-closed] [--stale] [--violation N] [--hard-gate-miss N]
         [--true-gate|--no-true-gate] [--ts ISO] [--config FILE]
  validate --log FILE [--config FILE]
  --self-test

Rows never carry message bodies: denied keys (body, message, text, content, raw, prompt,
transcript) are rejected. Bytes above the kind cap are rejected unless --allow-oversize is
given (use only when recording a real envelope-discipline breach). Append is fsync'd.

Pure Python 3 stdlib. Run python3 -B -O -W error.
"""
import argparse
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROW_SCHEMA = "social-edge-row/1"
ALLOWED_KINDS = ("request", "result", "draft", "status", "verdict", "gather", "ping", "escalate", "other")
DENIED_KEYS = {"body", "message", "text", "content", "raw", "prompt", "transcript"}
DEFAULT_CAPS = {"draft": 1200, "status": 1200, "verdict": 1200, "gather": 1200, "request": 1200, "result": 1200, "ping": 1200}
DEFAULT_CAP = 1800


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cap_for(kind, caps_by_kind=None, default_cap=DEFAULT_CAP):
    caps = caps_by_kind or DEFAULT_CAPS
    return caps.get(kind, default_cap)


def load_caps(config_path):
    if not config_path:
        return dict(DEFAULT_CAPS), DEFAULT_CAP
    raw = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("config must be a JSON object")
    caps = dict(DEFAULT_CAPS)
    for k, v in raw.get("caps_by_kind", {}).items():
        if not isinstance(k, str) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError("bad cap for kind %r" % k)
        caps[k] = int(v)
    default_cap = raw.get("default_cap_bytes", DEFAULT_CAP)
    if not isinstance(default_cap, (int, float)) or not math.isfinite(default_cap) or default_cap <= 0:
        raise ValueError("bad default_cap_bytes")
    return caps, int(default_cap)


def validate_row(row, caps_by_kind=None, default_cap=DEFAULT_CAP, allow_oversize=False):
    if not isinstance(row, dict):
        raise ValueError("row must be an object")
    for key in ("ts", "from", "to", "kind"):
        if not isinstance(row.get(key), str) or not row.get(key):
            raise ValueError("missing %s" % key)
    if row["kind"] not in ALLOWED_KINDS:
        raise ValueError("unsupported kind %r" % row.get("kind"))
    bad = DENIED_KEYS.intersection(row.keys())
    if bad:
        raise ValueError("denied content key %s" % sorted(bad)[0])
    if row.get("schema") not in (None, ROW_SCHEMA):
        raise ValueError("unsupported schema")
    b = row.get("bytes")
    if not isinstance(b, (int, float)) or not math.isfinite(b) or b < 0:
        raise ValueError("bad bytes")
    if not allow_oversize and b > cap_for(row["kind"], caps_by_kind, default_cap):
        raise ValueError("bytes %s exceeds cap %s for kind %s" % (b, cap_for(row["kind"], caps_by_kind, default_cap), row["kind"]))
    for key in ("turns", "violation", "hard_gate_miss"):
        if key in row and (not isinstance(row[key], int) or row[key] < 0):
            raise ValueError("bad %s" % key)
    for key in ("latency_sec", "value"):
        if key in row and (not isinstance(row[key], (int, float)) or not math.isfinite(row[key]) or row[key] < 0):
            raise ValueError("bad %s" % key)
    if "value" in row and row["value"] > 1.0:
        raise ValueError("value must be <= 1.0")
    for key in ("idle", "pointer_only", "expected_route", "closed", "stale", "true_gate"):
        if key in row and not isinstance(row[key], bool):
            raise ValueError("bad %s" % key)
    return True


def append_row(log_path, row):
    path = Path(log_path)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def validate_file(log_path, caps_by_kind=None, default_cap=DEFAULT_CAP):
    count = 0
    with Path(log_path).open("r", encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise ValueError("line %d invalid json: %s" % (i, exc)) from None
            try:
                validate_row(row, caps_by_kind, default_cap, allow_oversize=True)
            except ValueError as exc:
                raise ValueError("line %d: %s" % (i, exc)) from None
            count += 1
    return count


def check(cond, msg, results):
    if not cond:
        results.append("FAIL " + msg)
        raise AssertionError(msg)
    results.append("ok " + msg)


def self_test():
    results = []
    base = {"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "verifier", "kind": "request", "bytes": 300}
    check(validate_row(base), "valid row accepted", results)
    bad_cases = [
        ({**base, "kind": "chat"}, "unknown kind rejected"),
        ({**base, "body": "raw"}, "body key rejected"),
        ({**base, "message": "x"}, "message key rejected"),
        ({**base, "text": "x"}, "text key rejected"),
        ({**base, "content": "x"}, "content key rejected"),
        ({**base, "raw": "x"}, "raw key rejected"),
        ({**base, "prompt": "x"}, "prompt key rejected"),
        ({**base, "transcript": "x"}, "transcript key rejected"),
        ({**base, "bytes": -1}, "negative bytes rejected"),
        ({**base, "bytes": 1201, "kind": "draft"}, "oversize draft rejected"),
        ({**base, "bytes": 1801, "kind": "other"}, "oversize default rejected"),
        ({**base, "ts": ""}, "empty ts rejected"),
        ({**base, "from": ""}, "empty from rejected"),
        ({**base, "to": ""}, "empty to rejected"),
        ({**base, "value": 1.5}, "value above 1 rejected"),
        ({**base, "value": -0.1}, "value below 0 rejected"),
        ({**base, "turns": -1}, "negative turns rejected"),
        ({**base, "violation": -1}, "negative violation rejected"),
        ({**base, "idle": "yes"}, "non-bool idle rejected"),
        ({**base, "latency_sec": float("nan")}, "nan latency rejected"),
        ({**base, "schema": "bogus/1"}, "bad schema rejected"),
        ({**base, "bytes": 100, "kind": "draft", "schema": ROW_SCHEMA}, None),
    ]
    for row, label in bad_cases:
        if label is None:
            check(validate_row(row), "explicit schema accepted", results)
            continue
        failed = False
        try:
            validate_row(row)
        except ValueError:
            failed = True
        check(failed, label, results)
    check(validate_row({**base, "bytes": 5000}, allow_oversize=True), "oversize allowed with explicit flag", results)
    caps = {"draft": 500}
    check(validate_row({**base, "kind": "draft", "bytes": 500}, caps_by_kind=caps), "custom cap boundary accepted", results)
    failed = False
    try:
        validate_row({**base, "kind": "draft", "bytes": 501}, caps_by_kind=caps)
    except ValueError:
        failed = True
    check(failed, "custom cap enforced", results)
    tmp_dir = Path(tempfile.mkdtemp(prefix="social_edge_logger_"))
    tmp = tmp_dir / "edges.jsonl"
    try:
        append_row(str(tmp), {**base, "schema": ROW_SCHEMA, "outcome": "o1", "window": "baseline"})
        append_row(str(tmp), {**base, "from": "verifier", "to": "lead", "kind": "result", "outcome": "o1", "window": "baseline", "value": 0.8})
        lines = tmp.read_text(encoding="utf-8").strip().splitlines()
        check(len(lines) == 2, "two rows appended", results)
        check(json.loads(lines[0])["bytes"] == 300, "row roundtrip", results)
        check(validate_file(str(tmp)) == 2, "validate_file counts rows", results)
        with tmp.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**base, "body": "leak"}) + "\n")
        failed = False
        try:
            validate_file(str(tmp))
        except ValueError:
            failed = True
        check(failed, "validate_file rejects body key", results)
        check(utc_now().endswith("Z") and len(utc_now()) == 20, "utc_now shape", results)
        cfg_path = tmp_dir / "cfg.json"
        cfg_path.write_text(json.dumps({"caps_by_kind": {"draft": 700}, "default_cap_bytes": 1500}), encoding="utf-8")
        c_caps, c_def = load_caps(str(cfg_path))
        check(c_caps["draft"] == 700 and c_def == 1500, "load_caps custom", results)
        cfg_path.write_text(json.dumps({"caps_by_kind": {"draft": -5}}), encoding="utf-8")
        failed = False
        try:
            load_caps(str(cfg_path))
        except ValueError:
            failed = True
        check(failed, "load_caps rejects negative cap", results)
    finally:
        for p in (tmp, tmp_dir / "cfg.json"):
            if p.exists():
                p.unlink()
        if tmp_dir.exists():
            tmp_dir.rmdir()
    print("edge_logger self-test %d/%d PASS" % (len(results), len(results)))
    return 0


def build_row(args, caps_by_kind, default_cap):
    row = {
        "schema": ROW_SCHEMA,
        "ts": args.ts or utc_now(),
        "from": args.src,
        "to": args.dst,
        "kind": args.kind,
        "bytes": args.nbytes,
    }
    if args.outcome is not None:
        row["outcome"] = args.outcome
    if args.window is not None:
        row["window"] = args.window
    if args.turns is not None:
        row["turns"] = args.turns
    if args.idle:
        row["idle"] = True
    if args.latency_sec is not None:
        row["latency_sec"] = args.latency_sec
    if args.pointer_only:
        row["pointer_only"] = True
    if args.expected_route:
        row["expected_route"] = True
    if args.value is not None:
        row["value"] = args.value
    if args.closed is not None:
        row["closed"] = bool(args.closed)
    if args.stale:
        row["stale"] = True
    if args.violation is not None:
        row["violation"] = args.violation
    if args.hard_gate_miss is not None:
        row["hard_gate_miss"] = args.hard_gate_miss
    if args.true_gate is not None:
        row["true_gate"] = bool(args.true_gate)
    validate_row(row, caps_by_kind, default_cap, allow_oversize=args.allow_oversize)
    return row


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    ap = sub.add_parser("append")
    ap.add_argument("--log", required=True)
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--to", dest="dst", required=True)
    ap.add_argument("--kind", required=True, choices=ALLOWED_KINDS)
    ap.add_argument("--bytes", dest="nbytes", required=True, type=float)
    ap.add_argument("--outcome")
    ap.add_argument("--window", choices=("baseline", "treatment"))
    ap.add_argument("--turns", type=int)
    ap.add_argument("--idle", action="store_true")
    ap.add_argument("--latency-sec", type=float)
    ap.add_argument("--pointer-only", action="store_true")
    ap.add_argument("--expected-route", action="store_true")
    ap.add_argument("--value", type=float)
    ap.add_argument("--closed", dest="closed", action="store_true", default=None)
    ap.add_argument("--no-closed", dest="closed", action="store_false")
    ap.add_argument("--stale", action="store_true")
    ap.add_argument("--violation", type=int)
    ap.add_argument("--hard-gate-miss", type=int)
    ap.add_argument("--true-gate", dest="true_gate", action="store_true", default=None)
    ap.add_argument("--no-true-gate", dest="true_gate", action="store_false")
    ap.add_argument("--ts")
    ap.add_argument("--config")
    ap.add_argument("--allow-oversize", action="store_true")
    vp = sub.add_parser("validate")
    vp.add_argument("--log", required=True)
    vp.add_argument("--config")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.command == "append":
        caps_by_kind, default_cap = load_caps(args.config)
        row = build_row(args, caps_by_kind, default_cap)
        if float(int(row["bytes"])) == row["bytes"]:
            row["bytes"] = int(row["bytes"])
        append_row(args.log, row)
        print(json.dumps({"ok": True, "appended": row}))
        return 0
    if args.command == "validate":
        caps_by_kind, default_cap = load_caps(args.config)
        count = validate_file(args.log, caps_by_kind, default_cap)
        print(json.dumps({"ok": True, "rows": count}))
        return 0
    parser.error("append, validate or --self-test required")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
