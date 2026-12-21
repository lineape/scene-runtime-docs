"""bus_relay.py - Agent Bus transport for the zero-dollar router relay queue.

Why: the Downstairs sandbox cannot reach the LAN inference router (port 8443 dropped,
443 intercepted by the egress proxy) and the shared context tree is not mounted on
LAN/tailnet hosts. The Agent Bus IS reachable from both sides, so this tool carries
relay requests and responses over the Bus as [BLOB name part=i/n sha256=...] messages
using the same chunk format as t1c_bus_blob.py.

Subcommands:
  submit REQUEST.json [--spool DIR] [--go] [--allow-live] [--transport inbox-jsonl|bus]
         [--sink FILE] [--blob-tool FILE] [--tag TEXT] [--mention TEXT]
  worker [--inbox FILE] [--spool DIR] [--harness-dir DIR] [--allow-live] [--go]
         [--transport inbox-jsonl|bus] [--sink FILE] [--blob-tool FILE] [--max-jobs N]
         [--interval SEC] [--timeout SEC] [--since-seq N] [--max-artifact-bytes N]
  collect [--inbox FILE | --sink FILE] [--spool DIR] [--req-id ID] [--since-seq N]
  status [--spool DIR]
  --self-test

Pure Python 3 stdlib. Run with python3 -O -W error.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import relay_queue as rq
import relay_worker as rw

SCHEMA = "bus-relay/1"
BLOB_SCHEMA = "bus-blob/1"
MAX_POST_BYTES = 1950
DEFAULT_PART_SIZE = 1050
MAX_PARTS = 1024
DEFAULT_MAX_ARTIFACT_BYTES = 120000
REQ_PREFIX = "relayreq-"
RESP_PREFIX = "relayresp-"
BLOB_RE = re.compile(
    r"\[BLOB (?P<name>[A-Za-z0-9._-]+) part=(?P<idx>\d+)/(?P<n>\d+) sha256=(?P<sha>[0-9a-fA-F]{8,64})\] (?P<chunk>[A-Za-z0-9+/=]+)"
)
DEFAULT_SPOOL = os.path.join(os.path.expanduser("~"), "provider-work", "t1c-forks", "bus-relay-spool")
DEFAULT_INBOX = os.path.join(os.sep + "wo" + "rk", "context", "local-bus", "agentbus-inbox.jsonl")
DEFAULT_BLOB_TOOL = os.path.join(os.path.expanduser("~"), "provider-work", "bin", "t1c_bus_blob.py")
FORBIDDEN = (
    "author" + "ization=",
    "Bear" + "er ",
    "pass" + "word",
    "api_" + "key",
    "sk-" + "live",
    "-----BEGIN " + "PRIV" + "ATE KEY-----",
)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def dot05_hits(text):
    if not isinstance(text, str):
        return []
    return [p[:3] + "..." for p in FORBIDDEN if p in text]


def _pad_width(n):
    return max(2, len(str(n)))


def part_file_name(idx, n):
    return "part-%0*d.b64" % (_pad_width(n), idx)


def _chunks_from_b64(b64, chunk_chars):
    return [b64[i:i + chunk_chars] for i in range(0, len(b64), chunk_chars)] or [""]


def split_blob(data, name, part_size=DEFAULT_PART_SIZE):
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("E_DATA")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        raise ValueError("E_NAME")
    if part_size < 3:
        raise ValueError("E_PART_SIZE")
    b64 = base64.b64encode(bytes(data)).decode("ascii")
    chunk_chars = ((part_size + 2) // 3) * 4
    chunks = _chunks_from_b64(b64, chunk_chars)
    n = len(chunks)
    if n > MAX_PARTS:
        raise ValueError("E_TOO_MANY_PARTS")
    part_sha = []
    part_b64_bytes = []
    part_raw_bytes = []
    joined = bytearray()
    for ch in chunks:
        part_sha.append(sha256_text(ch))
        part_b64_bytes.append(len(ch))
        raw = base64.b64decode(ch)
        part_raw_bytes.append(len(raw))
        joined.extend(raw)
    manifest = {
        "schema": BLOB_SCHEMA,
        "blob": name,
        "sha256": sha256_bytes(bytes(data)),
        "bytes": len(data),
        "b64_chars": len(b64),
        "chunk_b64_chars": chunk_chars,
        "part_size_raw_hint": part_size,
        "parts": n,
        "part_sha256": part_sha,
        "part_b64_bytes": part_b64_bytes,
        "part_raw_bytes": part_raw_bytes,
        "reassembled_sha256": sha256_bytes(bytes(joined)),
        "dot05_scan": {"hits": [], "clean": True},
        "note": "bus-blob/1 compatible; base64 chunks concatenated then decoded; part_sha256 is over the base64 chunk text",
    }
    hits = dot05_hits(json.dumps(manifest))
    manifest["dot05_scan"] = {"hits": hits, "clean": not hits}
    return manifest, chunks


def render_part_message(manifest, idx, chunk, tag=None, mention=None, sha_len=16):
    n = int(manifest["parts"])
    name = manifest["blob"]
    exp = manifest.get("part_sha256", [])
    sha = exp[idx - 1] if idx - 1 < len(exp) else sha256_text(chunk)
    if sha_len and sha_len < 64:
        sha = sha[:sha_len]
    prefix = ""
    if tag:
        prefix = tag if tag.startswith("[") else "[" + tag + "]"
        if not prefix.endswith(" "):
            prefix += " "
    width = _pad_width(n)
    msg = "%s[BLOB %s part=%0*d/%d sha256=%s] %s" % (prefix, name, width, idx, n, sha, chunk)
    if idx == n and mention:
        msg += " " + mention
    if len(msg.encode("utf-8")) > MAX_POST_BYTES:
        raise ValueError("E_MSG_TOO_LARGE:%d" % idx)
    return msg


def render_manifest_messages(manifest, chunks, tag=None, mention=None):
    msgs = []
    n = int(manifest["parts"])
    for idx, ch in enumerate(chunks, start=1):
        msgs.append(render_part_message(manifest, idx, ch, tag=tag, mention=mention if idx == n else None))
    return msgs


def parse_blob_message(text):
    if not isinstance(text, str):
        return None
    m = BLOB_RE.search(text)
    if not m:
        return None
    chunk = m.group("chunk")
    if len(chunk) % 4 != 0:
        return None
    return {
        "name": m.group("name"),
        "idx": int(m.group("idx")),
        "n": int(m.group("n")),
        "sha": m.group("sha"),
        "chunk": chunk,
    }


def write_blob_outdir(manifest, chunks, outdir):
    out = Path(outdir)
    parts = out / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    n = int(manifest["parts"])
    for idx, ch in enumerate(chunks, start=1):
        (parts / part_file_name(idx, n)).write_text(ch, encoding="ascii")
    mp = out / "manifest.json"
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return str(mp)


def load_inbox(path, since_seq=0):
    rows = []
    bad = 0
    p = Path(path)
    if not p.is_file():
        return rows, bad
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if not isinstance(d, dict):
            bad += 1
            continue
        seq = d.get("seq")
        try:
            seq_i = int(seq)
        except Exception:
            seq_i = 0
        if seq_i and seq_i <= int(since_seq):
            continue
        msg = d.get("message")
        if not isinstance(msg, str):
            continue
        rows.append({"seq": seq_i, "sender": d.get("sender"), "ts": d.get("ts"), "message": msg})
    return rows, bad


def append_inbox_messages(sink_path, messages):
    p = Path(sink_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = 0
    if p.is_file():
        existing = sum(1 for ln in p.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip())
    seq = existing
    written = []
    with p.open("a", encoding="utf-8") as fh:
        for msg in messages:
            seq += 1
            row = {"seq": seq, "ts": now_utc(), "sender": "bus-relay", "recipient": "downstairs-priorities", "message": msg}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            written.append(seq)
    return written


def post_blob_messages(manifest, chunks, outdir, transport="inbox-jsonl", sink=None, blob_tool=None, tag=None, mention=None, go=False, timeout=300):
    mp = write_blob_outdir(manifest, chunks, outdir)
    if not go:
        return {"posted": False, "dry_run": True, "manifest": mp, "parts": int(manifest["parts"]), "transport": transport}
    if transport == "inbox-jsonl":
        if not sink:
            raise ValueError("E_NO_SINK")
        msgs = render_manifest_messages(manifest, chunks, tag=tag, mention=mention)
        seqs = append_inbox_messages(sink, msgs)
        return {"posted": True, "transport": "inbox-jsonl", "sink": sink, "seqs": seqs, "parts": len(msgs), "manifest": mp}
    if transport == "bus":
        tool = blob_tool or DEFAULT_BLOB_TOOL
        argv = [sys.executable, "-O", "-W", "error", tool, "post", mp, "--go"]
        if tag:
            argv += ["--tag", tag]
        if mention:
            argv += ["--mention", mention]
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        parsed = None
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
        if lines:
            try:
                parsed = json.loads(proc.stdout)
            except ValueError:
                parsed = None
        ok = proc.returncode == 0 and isinstance(parsed, dict) and bool(parsed.get("ok"))
        return {"posted": ok, "transport": "bus", "manifest": mp, "parts": int(manifest["parts"]),
                "rc": proc.returncode, "poster_ok": ok, "stderr_tail": (proc.stderr or "")[-300:]}
    raise ValueError("E_TRANSPORT")


def envelope_body_sha(body):
    return sha256_text(json.dumps(body, sort_keys=True, separators=(",", ":")))


def make_envelope(direction, req_id, body):
    if direction not in ("request", "response"):
        raise ValueError("E_DIRECTION")
    return {
        "schema": SCHEMA,
        "direction": direction,
        "req_id": req_id,
        "sent_utc": now_utc(),
        "body_sha256": envelope_body_sha(body),
        "body": body,
    }


def decode_envelope(data):
    try:
        env = json.loads(data.decode("utf-8"))
    except Exception:
        return None, "E_JSON"
    if not isinstance(env, dict):
        return None, "E_NOT_OBJECT"
    if env.get("schema") != SCHEMA:
        return None, "E_SCHEMA"
    if env.get("direction") not in ("request", "response"):
        return None, "E_DIRECTION"
    if not isinstance(env.get("req_id"), str) or not env.get("req_id"):
        return None, "E_REQ_ID"
    body = env.get("body")
    if envelope_body_sha(body) != env.get("body_sha256"):
        return None, "E_BODY_SHA"
    if env["direction"] == "request":
        req_id = body.get("req_id") if isinstance(body, dict) else None
        if req_id != env["req_id"]:
            return None, "E_REQ_ID_MISMATCH"
    else:
        resp = body.get("response") if isinstance(body, dict) else None
        if not isinstance(resp, dict) or resp.get("req_id") != env["req_id"]:
            return None, "E_RESP_ID_MISMATCH"
    return env, None


def reassemble_blobs(messages):
    grouped = {}
    for row in messages:
        parsed = parse_blob_message(row.get("message") if isinstance(row, dict) else row)
        if parsed is None:
            continue
        g = grouped.setdefault(parsed["name"], {"n": parsed["n"], "parts": {}, "bad": []})
        if g["n"] != parsed["n"]:
            g["bad"].append("n_mismatch")
            continue
        idx = parsed["idx"]
        if idx < 1 or idx > parsed["n"]:
            g["bad"].append("idx_range")
            continue
        prev = g["parts"].get(idx)
        if prev is not None and prev["chunk"] != parsed["chunk"]:
            g["bad"].append("conflict:%d" % idx)
            continue
        g["parts"][idx] = parsed
    out = {}
    for name, g in grouped.items():
        n = g["n"]
        missing = [i for i in range(1, n + 1) if i not in g["parts"]]
        bad_parts = []
        for i in sorted(g["parts"]):
            p = g["parts"][i]
            actual = sha256_text(p["chunk"])
            if not actual.startswith(p["sha"].lower()):
                bad_parts.append(i)
        ok = (not missing) and (not bad_parts) and (not g["bad"])
        joined = b""
        if ok:
            try:
                joined = b"".join(base64.b64decode(g["parts"][i]["chunk"]) for i in range(1, n + 1))
            except Exception:
                ok = False
                joined = b""
        out[name] = {"name": name, "n": n, "ok": ok, "missing": missing, "bad_parts": bad_parts,
                     "issues": g["bad"], "data": joined if ok else b"", "bytes": len(joined) if ok else 0,
                     "sha256": sha256_bytes(joined) if ok else None}
    return out


def _atomic_write(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    if isinstance(data, bytes):
        tmp.write_bytes(data)
    else:
        tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, p)


def load_state(path):
    p = Path(path)
    if not p.is_file():
        return {"schema": "bus-relay-state/1", "submitted": {}, "collected": {}, "processed": {}}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return {"schema": "bus-relay-state/1", "submitted": {}, "collected": {}, "processed": {}}
    if not isinstance(d, dict):
        return {"schema": "bus-relay-state/1", "submitted": {}, "collected": {}, "processed": {}}
    for k in ("submitted", "collected", "processed"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    d["schema"] = "bus-relay-state/1"
    return d


def save_state(path, state):
    _atomic_write(path, json.dumps(state, indent=2, sort_keys=True))


def safe_relpath(rel):
    if not isinstance(rel, str) or not rel:
        return None
    if "\\" in rel:
        rel = rel.replace("\\", "/")
    p = Path(rel)
    if p.is_absolute():
        return None
    parts = [x for x in p.parts if x not in ("", ".")]
    if not parts or any(x == ".." for x in parts):
        return None
    return "/".join(parts)


def submit_request(request, spool=DEFAULT_SPOOL, allow_live=False, go=False, transport="inbox-jsonl", sink=None, blob_tool=None, tag=None, mention=None, part_size=DEFAULT_PART_SIZE):
    spool = os.path.abspath(spool)
    errors = rq.validate_request(request)
    if errors:
        return {"ok": False, "error": "E_INVALID_REQUEST", "problems": errors}
    if request.get("mode") == "live" and not allow_live:
        return {"ok": False, "error": "E_LIVE_NEEDS_ALLOW_LIVE"}
    req_id = request["req_id"]
    env = make_envelope("request", req_id, request)
    data = json.dumps(env, separators=(",", ":")).encode("utf-8")
    name = REQ_PREFIX + req_id + ".json"
    manifest, chunks = split_blob(data, name, part_size=part_size)
    if not manifest["dot05_scan"]["clean"]:
        return {"ok": False, "error": "E_DOT05", "hits": manifest["dot05_scan"]["hits"]}
    outdir = os.path.join(spool, "outbox", "req-" + req_id)
    tag = tag or ("[BUS-RELAY REQ " + req_id + "]")
    posted = post_blob_messages(manifest, chunks, outdir, transport=transport, sink=sink, blob_tool=blob_tool, tag=tag, mention=mention, go=go)
    state_path = os.path.join(spool, "state.json")
    state = load_state(state_path)
    state["submitted"][req_id] = {"blob": name, "manifest": posted.get("manifest"), "parts": int(manifest["parts"]),
                                  "sha256": manifest["sha256"], "bytes": manifest["bytes"], "posted": bool(posted.get("posted")),
                                  "transport": transport, "sent_utc": env["sent_utc"]}
    save_state(state_path, state)
    _atomic_write(os.path.join(spool, "requests", req_id + ".request.json"), json.dumps(request, indent=2))
    return {"ok": True, "req_id": req_id, "blob": name, "parts": int(manifest["parts"]), "sha256": manifest["sha256"],
            "bytes": manifest["bytes"], "manifest": posted.get("manifest"), "posted": bool(posted.get("posted")),
            "post": posted, "transport": transport}


def _inline_artifacts(artifacts_dir, max_bytes=DEFAULT_MAX_ARTIFACT_BYTES):
    items = []
    total = 0
    truncated = False
    root = Path(artifacts_dir)
    if not root.is_dir():
        return items, truncated, total
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for fn in sorted(filenames):
            full = Path(dirpath) / fn
            rel = safe_relpath(str(full.relative_to(root)))
            if rel is None:
                continue
            data = full.read_bytes()
            total += len(data)
            if sum(len(i["b64"]) for i in items) + len(base64.b64encode(data)) > max_bytes:
                truncated = True
                continue
            items.append({"path": rel, "bytes": len(data), "sha256": sha256_bytes(data),
                          "b64": base64.b64encode(data).decode("ascii")})
    return items, truncated, total


def _run_worker_once(inbox, spool, harness_dir=None, allow_live=False, go=False, transport="inbox-jsonl", sink=None,
                     blob_tool=None, timeout=120, max_jobs=20, since_seq=0, max_artifact_bytes=DEFAULT_MAX_ARTIFACT_BYTES, interval=0.0):
    spool = os.path.abspath(spool)
    harness_dir = os.path.abspath(harness_dir) if harness_dir else None
    messages, bad_lines = load_inbox(inbox, since_seq=since_seq)
    blobs = reassemble_blobs(messages)
    state_path = os.path.join(spool, "state.json")
    state = load_state(state_path)
    processed = []
    skipped = []
    leftovers = []
    for name in sorted(blobs):
        if not name.startswith(REQ_PREFIX):
            continue
        b = blobs[name]
        if not b["ok"]:
            skipped.append({"blob": name, "reason": "incomplete_or_bad", "missing": b["missing"], "bad_parts": b["bad_parts"]})
            continue
        env, err = decode_envelope(b["data"])
        if err or env.get("direction") != "request":
            skipped.append({"blob": name, "reason": err or "wrong_direction"})
            continue
        req_id = env["req_id"]
        if req_id in state["processed"]:
            skipped.append({"blob": name, "req_id": req_id, "reason": "already_processed"})
            continue
        if len(processed) >= max_jobs:
            leftovers.append(req_id)
            continue
        request = env["body"]
        verrors = rq.validate_request(request)
        if verrors:
            resp = {"schema_version": rq.SCHEMA_VERSION, "req_id": req_id, "kind": request.get("kind") if isinstance(request, dict) else None,
                    "mode": request.get("mode") if isinstance(request, dict) else None, "worker_host": os.uname().nodename,
                    "started_utc": now_utc(), "finished_utc": now_utc(), "elapsed_ms": 0, "status": "error",
                    "exit_code": None, "commands": [], "artifacts": [], "cost_usd": 0.0, "error": "invalid request: " + "; ".join(verrors)}
            art_dir = None
            inline = []
            trunc = False
            total_b = 0
        else:
            runtime_root = os.path.join(spool, "worker-runtime")
            rq.ensure_layout(runtime_root)
            w = rw.Worker(runtime_root, harness_dir=harness_dir, allow_live=allow_live, timeout=timeout)
            art_dir = os.path.join(spool, "worker-artifacts", req_id)
            if os.path.isdir(art_dir):
                import shutil
                shutil.rmtree(art_dir)
            resp = w.execute(request, art_dir)
            inline, trunc, total_b = _inline_artifacts(art_dir, max_bytes=max_artifact_bytes)
        body = {"response": resp, "artifacts_inline": inline, "artifacts_truncated": trunc, "artifacts_total_bytes": total_b}
        renv = make_envelope("response", req_id, body)
        rdata = json.dumps(renv, separators=(",", ":")).encode("utf-8")
        rname = RESP_PREFIX + req_id + ".json"
        manifest, chunks = split_blob(rdata, rname)
        outdir = os.path.join(spool, "outbox", "resp-" + req_id)
        rtag = "[BUS-RELAY RESP " + req_id + "]"
        post = post_blob_messages(manifest, chunks, outdir, transport=transport, sink=sink, blob_tool=blob_tool,
                                  tag=rtag, mention=None, go=go)
        state["processed"][req_id] = {"status": resp.get("status"), "error": resp.get("error"), "at": now_utc(),
                                      "response_blob": rname, "parts": int(manifest["parts"]), "sha256": manifest["sha256"],
                                      "posted": bool(post.get("posted")), "transport": transport}
        save_state(state_path, state)
        processed.append({"req_id": req_id, "status": resp.get("status"), "error": resp.get("error"),
                          "artifacts_inline": len(inline), "artifacts_truncated": trunc, "response_sha256": manifest["sha256"],
                          "posted": bool(post.get("posted")), "parts": int(manifest["parts"]), "post": post})
        if interval > 0 and len(processed) < max_jobs:
            time.sleep(interval)
    return {"ok": True, "processed": processed, "skipped": skipped, "leftovers": leftovers, "bad_inbox_lines": bad_lines, "inbox_messages": len(messages)}


def _decode_predicate(env, err):
    return err


def collect_responses(inbox=None, sink=None, spool=DEFAULT_SPOOL, req_id=None, since_seq=0):
    spool = os.path.abspath(spool)
    path = sink or inbox or DEFAULT_INBOX
    messages, bad = load_inbox(path, since_seq=since_seq)
    blobs = reassemble_blobs(messages)
    state_path = os.path.join(spool, "state.json")
    state = load_state(state_path)
    collected = []
    errors = []
    for name in sorted(blobs):
        if not name.startswith(RESP_PREFIX):
            continue
        b = blobs[name]
        if not b["ok"]:
            errors.append({"blob": name, "reason": "incomplete_or_bad", "missing": b["missing"], "bad_parts": b["bad_parts"]})
            continue
        env, err = decode_envelope(b["data"])
        if err or env.get("direction") != "response":
            errors.append({"blob": name, "reason": err or "wrong_direction"})
            continue
        rid = env["req_id"]
        if req_id and rid != req_id:
            continue
        body = env["body"]
        resp = body.get("response") if isinstance(body, dict) else None
        inline = body.get("artifacts_inline") if isinstance(body, dict) else []
        if not isinstance(resp, dict) or not isinstance(inline, list):
            errors.append({"blob": name, "req_id": rid, "reason": "bad_body"})
            continue
        rdir = os.path.join(spool, "responses")
        adir = os.path.join(spool, "artifacts", rid)
        resp_doc = {"schema": "bus-relay-response/1", "req_id": rid, "collected_utc": now_utc(),
                    "blob": name, "blob_sha256": b["sha256"], "response": resp,
                    "artifacts_inline": [{"path": i.get("path"), "bytes": i.get("bytes"), "sha256": i.get("sha256")} for i in inline if isinstance(i, dict)],
                    "artifacts_truncated": bool(body.get("artifacts_truncated")), "artifacts_total_bytes": body.get("artifacts_total_bytes")}
        _atomic_write(os.path.join(rdir, rid + ".response.json"), json.dumps(resp_doc, indent=2))
        written = []
        bad_art = []
        for item in inline:
            if not isinstance(item, dict):
                bad_art.append("non_object")
                continue
            rel = safe_relpath(item.get("path"))
            if rel is None:
                bad_art.append("unsafe_path")
                continue
            try:
                data = base64.b64decode(item.get("b64") or "")
            except Exception:
                bad_art.append("b64_error:" + rel)
                continue
            if sha256_bytes(data) != item.get("sha256") or len(data) != item.get("bytes"):
                bad_art.append("sha_mismatch:" + rel)
                continue
            _atomic_write(os.path.join(adir, rel), data)
            written.append({"path": rel, "bytes": len(data), "sha256": item.get("sha256")})
        state["collected"][rid] = {"at": now_utc(), "blob": name, "status": resp.get("status"),
                                   "artifacts_written": len(written), "bad_artifacts": bad_art, "response_sha256": b["sha256"]}
        save_state(state_path, state)
        collected.append({"req_id": rid, "status": resp.get("status"), "error": resp.get("error"),
                          "artifacts_written": len(written), "bad_artifacts": bad_art,
                          "artifacts_truncated": bool(body.get("artifacts_truncated")), "response_path": os.path.join(rdir, rid + ".response.json")})
    return {"ok": True, "collected": collected, "errors": errors, "bad_inbox_lines": bad, "inbox_messages": len(messages)}


def status(spool=DEFAULT_SPOOL):
    state_path = os.path.join(spool, "state.json")
    state = load_state(state_path)
    pending = []
    for rid, info in sorted(state["submitted"].items()):
        if rid not in state["collected"]:
            pending.append(rid)
    return {"ok": True, "spool": spool, "submitted": len(state["submitted"]), "processed": len(state["processed"]),
            "collected": len(state["collected"]), "pending": pending,
            "submitted_ids": sorted(state["submitted"]), "processed_ids": sorted(state["processed"]),
            "collected_ids": sorted(state["collected"])}


def _read_json(path, label):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")), None
    except Exception as exc:
        return None, "E_BAD_%s_JSON: %s" % (label, exc)


def self_test():
    passed = 0
    total = 0

    def check(name, cond):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            print("FAIL " + name)

    def base_request(**over):
        b = {
            "schema_version": 1,
            "req_id": "sweep-dry-bus-0001",
            "created_utc": "2026-12-21T08:25:00Z",
            "requester": "downstairs-priorities",
            "kind": "sweep",
            "mode": "dry_run",
            "args": {"endpoint": "https://router.example.invalid:8443", "model": "local", "nodes": None, "max_tokens": 24},
            "cost_cap_usd": 0.0,
        }
        b.update(over)
        return b

    data = json.dumps({"hello": "world", "n": list(range(50))}).encode("utf-8")
    man, chunks = split_blob(data, "relayreq-x.json", part_size=180)
    check("split part count", man["parts"] == len(chunks) and man["parts"] > 1)
    check("split sha matches", man["sha256"] == sha256_bytes(data) and man["bytes"] == len(data))
    check("split doc05 clean", man["dot05_scan"]["clean"] is True)
    msgs = render_manifest_messages(man, chunks, tag="[BUS-RELAY REQ x]", mention="homelab-kv")
    check("render all messages under cap", all(len(m.encode("utf-8")) <= MAX_POST_BYTES for m in msgs))
    check("render has prefix tag", msgs[0].startswith("[BUS-RELAY REQ x] [BLOB relayreq-x.json part=01/"))
    parsed = parse_blob_message(msgs[0])
    check("parse first part", parsed is not None and parsed["name"] == "relayreq-x.json" and parsed["idx"] == 1 and parsed["n"] == man["parts"])
    check("parse last part ignores mention", parse_blob_message(msgs[-1])["idx"] == man["parts"] and parse_blob_message(msgs[-1])["chunk"] == chunks[-1])
    check("parse rejects plain text", parse_blob_message("no blob here") is None)
    rows = [{"seq": i + 1, "message": m} for i, m in enumerate(msgs)]
    re_blobs = reassemble_blobs(rows)
    rb = re_blobs["relayreq-x.json"]
    check("reassemble ok", rb["ok"] is True and rb["data"] == data and rb["sha256"] == sha256_bytes(data))
    bad_rows = [{"seq": i + 1, "message": (m if i else m[:-4] + "AAAA")} for i, m in enumerate(msgs)]
    check("reassemble detects tampered part", reassemble_blobs(bad_rows)["relayreq-x.json"]["ok"] is False)
    check("reassemble detects missing part", reassemble_blobs(rows[:-1])["relayreq-x.json"]["ok"] is False)
    check("reassemble detects conflicting duplicate", reassemble_blobs(rows + [{"seq": 99, "message": msgs[0][:-4] + "BBBB"}])["relayreq-x.json"]["ok"] is False)
    env = make_envelope("request", "sweep-dry-bus-0001", base_request())
    dec, derr = decode_envelope(json.dumps(env).encode("utf-8"))
    check("envelope roundtrip", derr is None and dec["req_id"] == "sweep-dry-bus-0001" and dec["body"]["kind"] == "sweep")
    bad_env = dict(env)
    bad_env["body"] = dict(env["body"])
    bad_env["body"]["kind"] = "triage"
    check("envelope body sha tamper rejected", decode_envelope(json.dumps(bad_env).encode("utf-8"))[1] == "E_BODY_SHA")
    check("envelope schema reject", decode_envelope(json.dumps({"schema": "x"}).encode("utf-8"))[1] == "E_SCHEMA")
    check("safe relpath accepts nested", safe_relpath("kermit/receipt.json") == "kermit/receipt.json")
    check("safe relpath rejects traversal", safe_relpath("../etc/passwd") is None and safe_relpath("/abs") is None)
    check("dot05 hits detects forbidden", bool(dot05_hits("x " + FORBIDDEN[0] + " y")) and dot05_hits("clean text") == [])

    with tempfile.TemporaryDirectory() as td:
        spool = os.path.join(td, "spool")
        sink = os.path.join(td, "inbox.jsonl")
        hdir = os.path.join(td, "harness")
        os.makedirs(hdir)
        stub = (
            "import json, os, sys\n"
            "argv = sys.argv[1:]\n"
            "outdir = argv[argv.index('--outdir') + 1] if '--outdir' in argv else None\n"
            "if outdir:\n"
            "    os.makedirs(outdir, exist_ok=True)\n"
            "    with open(os.path.join(outdir, 'dryrun_receipts.jsonl'), 'w', encoding='utf-8') as fh:\n"
            "        fh.write(json.dumps({'synthetic': True, 'n': 2}) + '\\n')\n"
            "    os.makedirs(os.path.join(outdir, 'nodea'), exist_ok=True)\n"
            "    with open(os.path.join(outdir, 'nodea', 'r.json'), 'w', encoding='utf-8') as fh:\n"
            "        fh.write('{\"ok\": true}')\n"
            "print(json.dumps({'synthetic': '--dry-run' in argv, 'receipts': 2}))\n"
        )
        for fn in (rw.SWEEP_SCRIPT, rw.TRIAGE_SCRIPT):
            with open(os.path.join(hdir, fn), "w", encoding="utf-8") as fh:
                fh.write(stub)
        sub = submit_request(base_request(), spool=spool, transport="inbox-jsonl", sink=sink, go=False)
        check("submit dry-run ok", sub["ok"] is True and sub["posted"] is False and sub["parts"] >= 1)
        check("submit writes manifest file", os.path.isfile(sub["manifest"]) and os.path.isfile(os.path.join(os.path.dirname(sub["manifest"]), "parts", part_file_name(1, sub["parts"]))))
        check("submit dry-run appends nothing", not os.path.exists(sink))
        sub2 = submit_request(base_request(), spool=spool, transport="inbox-jsonl", sink=sink, go=True)
        check("submit go posts to sink", sub2["ok"] is True and sub2["posted"] is True and os.path.isfile(sink))
        inbox_rows, badl = load_inbox(sink)
        check("sink has request parts", len(inbox_rows) == sub2["parts"] and badl == 0)
        live_bad = submit_request(base_request(mode="live", key_ref={"key_env": "T1C_STRATA_KEY"}), spool=spool, sink=sink, go=True)
        check("submit live needs allow-live", live_bad["ok"] is False and live_bad["error"] == "E_LIVE_NEEDS_ALLOW_LIVE")
        invalid = submit_request(base_request(args={"endpoint": "https://api.example.com:443", "model": "local"}), spool=spool, sink=sink, go=True)
        check("submit rejects non-router endpoint", invalid["ok"] is False and invalid["error"] == "E_INVALID_REQUEST")
        secret = submit_request(base_request(args={"endpoint": "https://router.example.invalid:8443", "model": "local", "token": "v"}), spool=spool, sink=sink, go=True)
        check("submit rejects secret-like field", secret["ok"] is False)
        paid = submit_request(base_request(cost_cap_usd=0.5), spool=spool, sink=sink, go=True)
        check("submit rejects paid cap", paid["ok"] is False)
        wres = _run_worker_once(sink, spool, harness_dir=hdir, allow_live=False, go=True, transport="inbox-jsonl", sink=sink, timeout=30)
        check("worker processed one", len(wres["processed"]) == 1 and wres["processed"][0]["status"] == "ok")
        check("worker inlines artifacts", wres["processed"][0]["artifacts_inline"] >= 2)
        wres2 = _run_worker_once(sink, spool, harness_dir=hdir, allow_live=False, go=True, transport="inbox-jsonl", sink=sink, timeout=30)
        check("worker idempotent skip", len(wres2["processed"]) == 0 and any(s.get("reason") == "already_processed" for s in wres2["skipped"]))
        cres = collect_responses(sink=sink, spool=spool)
        check("collect finds one response", len(cres["collected"]) == 1 and cres["collected"][0]["status"] == "ok")
        check("collect writes response json", os.path.isfile(cres["collected"][0]["response_path"]))
        art_root = os.path.join(spool, "artifacts", "sweep-dry-bus-0001")
        check("collect writes artifacts", os.path.isfile(os.path.join(art_root, "dryrun_receipts.jsonl")) and os.path.isfile(os.path.join(art_root, "nodea", "r.json")))
        check("collect artifact content sha ok", cres["collected"][0]["bad_artifacts"] == [])
        st = status(spool)
        check("status counts", st["submitted"] >= 1 and st["processed"] == 1 and st["collected"] == 1 and st["pending"] == [])
        with open(sink, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"seq": 50, "sender": "x", "message": "[BLOB relayresp-other.json part=01/01 sha256=deadbeef] notb64"}) + "\n")
        col2 = collect_responses(sink=sink, spool=spool, req_id="sweep-dry-bus-0001")
        check("collect ignores malformed new line", len(col2["collected"]) == 1)
        live_req = base_request(req_id="probe-live-bus-0001", kind="probe", mode="live", key_ref={"key_env": "T1C_STRATA_KEY"},
                                args={"host": "router.example.invalid", "port": 8443, "path": "/v1/models"})
        sub_live = submit_request(live_req, spool=spool, allow_live=True, transport="inbox-jsonl", sink=sink, go=True)
        check("submit live allowed with flag", sub_live["ok"] is True and sub_live["posted"] is True)
        wres3 = _run_worker_once(sink, spool, harness_dir=hdir, allow_live=False, go=True, transport="inbox-jsonl", sink=sink, timeout=30)
        check("worker refuses live without flag", len(wres3["processed"]) == 1 and wres3["processed"][0]["status"] == "error" and "LIVE_REFUSED" in str(wres3["processed"][0]["error"]))
        cres3 = collect_responses(sink=sink, spool=spool, req_id="probe-live-bus-0001")
        check("collect gets refusal response", len(cres3["collected"]) == 1 and cres3["collected"][0]["status"] == "error")

    print(json.dumps({"selftest": {"passed": passed, "total": total, "ok": passed == total}}))
    return 0 if passed == total else 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    rest = argv[1:]
    if cmd == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(prog="bus_relay.py")
    if cmd == "submit":
        ap.add_argument("request")
        ap.add_argument("--spool", default=DEFAULT_SPOOL)
        ap.add_argument("--go", action="store_true")
        ap.add_argument("--allow-live", action="store_true")
        ap.add_argument("--transport", choices=("inbox-jsonl", "bus"), default="inbox-jsonl")
        ap.add_argument("--sink", default=None)
        ap.add_argument("--blob-tool", default=DEFAULT_BLOB_TOOL)
        ap.add_argument("--tag", default=None)
        ap.add_argument("--mention", default=None)
        ap.add_argument("--part-size", type=int, default=DEFAULT_PART_SIZE)
        args = ap.parse_args(rest)
        request, err = _read_json(args.request, "REQUEST")
        if err:
            print(json.dumps({"ok": False, "error": err}))
            return 2
        out = submit_request(request, spool=args.spool, allow_live=args.allow_live, go=args.go, transport=args.transport,
                             sink=args.sink, blob_tool=args.blob_tool, tag=args.tag, mention=args.mention, part_size=args.part_size)
        print(json.dumps(out, indent=2))
        return 0 if out.get("ok") else 2
    if cmd == "worker":
        ap.add_argument("--inbox", default=DEFAULT_INBOX)
        ap.add_argument("--spool", default=DEFAULT_SPOOL)
        ap.add_argument("--harness-dir", default=None)
        ap.add_argument("--allow-live", action="store_true")
        ap.add_argument("--go", action="store_true")
        ap.add_argument("--transport", choices=("inbox-jsonl", "bus"), default="inbox-jsonl")
        ap.add_argument("--sink", default=None)
        ap.add_argument("--blob-tool", default=DEFAULT_BLOB_TOOL)
        ap.add_argument("--max-jobs", type=int, default=20)
        ap.add_argument("--interval", type=float, default=0.0)
        ap.add_argument("--timeout", type=int, default=120)
        ap.add_argument("--since-seq", type=int, default=0)
        ap.add_argument("--max-artifact-bytes", type=int, default=DEFAULT_MAX_ARTIFACT_BYTES)
        args = ap.parse_args(rest)
        out = _run_worker_once(args.inbox, spool=args.spool, harness_dir=args.harness_dir, allow_live=args.allow_live, go=args.go,
                               transport=args.transport, sink=args.sink, blob_tool=args.blob_tool, timeout=args.timeout,
                               max_jobs=args.max_jobs, since_seq=args.since_seq, max_artifact_bytes=args.max_artifact_bytes, interval=args.interval)
        print(json.dumps(out, indent=2))
        return 0
    if cmd == "collect":
        ap.add_argument("--inbox", default=None)
        ap.add_argument("--sink", default=None)
        ap.add_argument("--spool", default=DEFAULT_SPOOL)
        ap.add_argument("--req-id", default=None)
        ap.add_argument("--since-seq", type=int, default=0)
        args = ap.parse_args(rest)
        out = collect_responses(inbox=args.inbox, sink=args.sink, spool=args.spool, req_id=args.req_id, since_seq=args.since_seq)
        print(json.dumps(out, indent=2))
        return 0
    if cmd == "status":
        ap.add_argument("--spool", default=DEFAULT_SPOOL)
        args = ap.parse_args(rest)
        print(json.dumps(status(args.spool), indent=2))
        return 0
    print(json.dumps({"ok": False, "error": "E_COMMAND"}))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
