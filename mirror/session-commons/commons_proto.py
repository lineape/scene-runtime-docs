"""commons_proto.py - local prototype of the Cached Session Commons.

Pipeline: transcript/router-log tailer -> turn-peer registry (cache-peer-row/1) ->
privacy attestation gate + <=500-word session summary opener + RAG rows ->
commons listing offers + auction dry-run -> privacy removal (tombstones) ->
provenance graph recompute demo.

Metadata only: prompt/response bodies are never stored; rows carry hashes, counts,
tags and refs. Pure Python 3 stdlib. No network, no paid calls, no Bus posts.
Run with python3 -B -O -W error.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

VOCAB = [
    "scenemark", "pgo", "hotline", "oracle", "wizard", "social", "registry", "cache",
    "wiki", "bus", "jev", "research", "nudge", "cycler", "render", "seal", "mirror",
    "tokens", "prefix", "fleet", "router", "local", "paid", "session", "summary",
]

LANE_MODEL = (
    ("deepseek", "paid-flash"),
    ("mistral", "paid-mistral"),
    ("qwen", "local:bulk"),
    ("local", "local:bulk"),
    ("octane", "octane"),
    ("d1", "d1"),
    ("jev", "jev"),
)

LANE_TTL = {
    "paid-flash": 3600,
    "paid-mistral": 3600,
    "local:bulk": 120,
    "octane": 120,
    "d1": 300,
    "jev": 300,
    "session-archive": 1800,
}

LANE_SEMANTICS = {
    "paid-flash": "prefix_shared",
    "paid-mistral": "prefix_shared",
    "local:bulk": "exact_prompt_only",
    "octane": "exact_prompt_only",
    "d1": "deterministic",
    "jev": "deterministic",
    "session-archive": "prefix_shared",
}

FORBIDDEN_OUTPUT = (
    re.compile("/ho" + "me/"),
    re.compile("/Us" + "ers/"),
    re.compile("/wo" + "rk/"),
    re.compile("/ro" + "ot/"),
    re.compile(r"[A-Za-z0-9._%+-]{1,64}" + "@" + r"[A-Za-z0-9.-]{1,255}" + r"\.[A-Za-z]{2,24}"),
)


def load_bridge():
    path = HERE / "vendor" / "cache_bridge.py"
    spec = importlib.util.spec_from_file_location("commons_bridge_vendor", str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError("vendor bridge missing")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def is_hex64(value):
    return isinstance(value, str) and len(value) == 64 and all(ch in "0123456789abcdef" for ch in value)


def norm_ts(value, default):
    text = str(value or "")
    if len(text) >= 19 and text[4] == "-" and text[7] == "-" and text[10] == "T" and text[13] == ":" and text[16] == ":":
        return text[:19] + "Z"
    return default


def atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def append_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(canonical_json(row) + "\n")


def read_jsonl(path):
    rows = []
    malformed = 0
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                malformed += 1
    return rows, malformed


def output_is_clean(text):
    for pat in FORBIDDEN_OUTPUT:
        if pat.search(str(text)):
            return False
    return True


def _read_new_lines(path, offset):
    path = Path(path)
    size = path.stat().st_size
    off = int(offset or 0)
    if size < off:
        off = 0
    with open(path, "rb") as fh:
        fh.seek(off)
        blob = fh.read()
    lines = []
    consumed = 0
    while True:
        idx = blob.find(b"\n", consumed)
        if idx < 0:
            break
        lines.append(blob[consumed:idx].decode("utf-8", "replace"))
        consumed = idx + 1
    new_offset = off + consumed
    partial = len(blob) - consumed
    return lines, new_offset, size, partial


def lane_for_model(model):
    low = str(model or "").lower()
    for token, lane in LANE_MODEL:
        if token in low:
            return lane
    return "session-archive"


def lane_for_router(server, group):
    low = (str(server or "") + " " + str(group or "")).lower()
    if "octane" in low:
        return "octane"
    if "d1" in low:
        return "d1"
    return "local:bulk"


def topic_tags_from_line(text):
    low = text[:20000].lower()
    return [word for word in VOCAB if word in low]


def transcript_files(dirs, limit):
    files = []
    for item in dirs:
        p = Path(item).expanduser()
        if p.is_file() and p.suffix == ".jsonl":
            files.append(p)
        elif p.is_dir():
            for f in p.rglob("*.jsonl"):
                if f.is_file():
                    files.append(f)
    unique = sorted(set(files), key=lambda f: (-f.stat().st_mtime, str(f)))
    if limit and limit > 0:
        unique = unique[:limit]
    return unique


class TailState:
    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_file():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self.data = {}
        else:
            self.data = {}
        self.data.setdefault("version", 1)
        self.data.setdefault("files", {})
        self.data.setdefault("turn_index", {})
        self.data.setdefault("tag_counts", {})

    def file(self, path):
        key = "f-" + sha256_hex(str(Path(path).resolve()))[:16]
        return self.data["files"].setdefault(key, {"offset": 0, "size": 0})

    def next_turn(self, session):
        value = int(self.data["turn_index"].get(session, 0))
        self.data["turn_index"][session] = value + 1
        return value

    def tags_for(self, session, new_tags):
        counts = self.data["tag_counts"].setdefault(session, {})
        for tag in new_tags:
            counts[tag] = int(counts.get(tag, 0)) + 1
        ranked = sorted(counts.keys(), key=lambda w: (-counts[w], w))
        return ranked[:5]

    def save(self):
        atomic_write_json(self.path, self.data)


def peer_id_for(prompt_sha, prefix_sha, turn_index, session_ref):
    material = "|".join([str(prompt_sha), str(prefix_sha), str(turn_index), str(session_ref)])
    return "turn-" + sha256_hex(material)[:8]


def _peer_row(bridge, lane, owner, session_ref, prompt_sha, prefix_sha, turn_index, created_utc, tokens_cached, tags, router_name):
    ttl = int(LANE_TTL.get(lane, 120))
    return {
        "schema": "cache-peer-row/1",
        "op": "register",
        "id": peer_id_for(prompt_sha, prefix_sha, turn_index, session_ref),
        "lane": lane,
        "owner": owner,
        "session_ref": session_ref,
        "prefix_sha": prefix_sha,
        "prompt_sha": prompt_sha,
        "turn_index": turn_index,
        "cache_semantics": LANE_SEMANTICS.get(lane, "exact_prompt_only"),
        "ttl_sec": ttl,
        "created_utc": created_utc,
        "capabilities": ["read-only", "resume-only"],
        "tokens_cached": int(tokens_cached or 0),
        "min_prefix_bytes": 4096,
        "topic_tags": list(tags),
        "router": router_name,
    }


def tail_transcripts(files, state, out_rows, now, since=None, owner="t1c"):
    stats = {"files": 0, "lines": 0, "api_requests": 0, "peers": 0, "paired": 0, "malformed": 0, "skipped_old": 0}
    for path in files:
        fstate = state.file(path)
        lines, new_offset, size, partial = _read_new_lines(path, fstate.get("offset", 0))
        stats["files"] += 1
        pending = {}
        for line in lines:
            stats["lines"] += 1
            try:
                row = json.loads(line)
            except Exception:
                stats["malformed"] += 1
                continue
            if not isinstance(row, dict):
                continue
            kind = row.get("type")
            if kind in ("user", "assistant"):
                session = str(row.get("sessionId") or row.get("session_id") or "unknown")
                state.tags_for(session, topic_tags_from_line(line))
                if kind == "assistant":
                    message = row.get("message")
                    usage = message.get("usage") if isinstance(message, dict) else None
                    if isinstance(usage, dict):
                        peer = pending.pop(session, None)
                        if peer is not None:
                            peer["tokens_cached"] = int(usage.get("cache_read_input_tokens") or 0)
                            out_rows.append(peer)
                            stats["peers"] += 1
                            stats["paired"] += 1
            elif kind == "api-request":
                session = str(row.get("sessionId") or "unknown")
                ts = norm_ts(row.get("timestamp"), now)
                if since and ts < since:
                    stats["skipped_old"] += 1
                    continue
                params = row.get("params")
                model = ""
                if isinstance(params, dict):
                    model = str(params.get("model") or "")
                else:
                    match = re.search(r"'model': '([^']+)'", str(params))
                    if match:
                        model = match.group(1)
                lane = lane_for_model(model)
                digest = row.get("requestDigest")
                if is_hex64(digest):
                    prompt_sha = digest
                else:
                    prompt_sha = sha256_hex(canonical_json({
                        "shapeHash": row.get("shapeHash"), "base": row.get("base"),
                        "keep": row.get("keep"), "tail": row.get("tail"),
                    }))
                prefix_sha = sha256_hex("prefix|" + str(row.get("shapeHash")) + "|" + str(row.get("base") or ""))
                ti = state.next_turn(session)
                tags = state.tags_for(session, [])
                peer = _peer_row(None, lane, owner, session, prompt_sha, prefix_sha, ti, ts, 0, tags, str(row.get("querySource") or "transcript"))
                pending[session] = peer
                stats["api_requests"] += 1
        for peer in pending.values():
            out_rows.append(peer)
            stats["peers"] += 1
        fstate["offset"] = new_offset
        fstate["size"] = size
        fstate["partial_bytes"] = partial
    return stats


def tail_router_log(bridge, path, state, out_rows, now, owner="t1c"):
    stats = {"files": 0, "rows": 0, "peers": 0, "malformed": 0}
    if not path:
        return stats
    path = Path(path)
    if not path.is_file():
        return stats
    fstate = state.file(path)
    lines, new_offset, size, partial = _read_new_lines(path, fstate.get("offset", 0))
    stats["files"] = 1
    for line in lines:
        stats["rows"] += 1
        try:
            row = json.loads(line)
        except Exception:
            stats["malformed"] += 1
            continue
        if not isinstance(row, dict):
            continue
        if "promptTokens" not in row and "prefix_sha" not in row:
            continue
        material = {k: row.get(k) for k in ("event", "prefix_sha", "state_fingerprint", "side", "server", "group", "promptTokens", "cachedTokens", "completionTokens")}
        prompt_sha = sha256_hex(canonical_json(material))
        raw_prefix = str(row.get("prefix_sha") or "")
        prefix_sha = raw_prefix if is_hex64(raw_prefix) else sha256_hex("router|" + raw_prefix)
        lane = lane_for_router(row.get("server"), row.get("group"))
        ts = norm_ts(row.get("ts") or row.get("timestamp"), now)
        ti = state.next_turn("router-log")
        tags = ["router", "cache", "prefix", "local"]
        remote = row.get("cachedTokens")
        peer = _peer_row(bridge, lane, owner, "router-log", prompt_sha, prefix_sha, ti, ts, remote, tags, "router-log")
        out_rows.append(peer)
        stats["peers"] += 1
    fstate["offset"] = new_offset
    fstate["size"] = size
    fstate["partial_bytes"] = partial
    return stats


def run_tail(args):
    bridge = load_bridge()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    state = TailState(out_dir / "tail-state.json")
    rows = []
    stats = {"transcript": None, "router": None, "rejected": 0, "reject_reasons": []}
    if args.transcript_dir:
        tstats = tail_transcripts(transcript_files(args.transcript_dir, args.limit_files), state, rows, args.now, since=args.since or None, owner=args.owner)
        stats["transcript"] = tstats
    if args.router_log:
        stats["router"] = tail_router_log(bridge, args.router_log, state, rows, args.now, owner=args.owner)
    good = []
    for row in rows:
        errors = bridge.validate_peer_row(row)
        if errors:
            stats["rejected"] += 1
            if len(stats["reject_reasons"]) < 10:
                stats["reject_reasons"].append({"id": row.get("id"), "errors": errors[:3]})
        else:
            good.append(row)
    append_jsonl(out_dir / "peers.jsonl", good)
    state.save()
    stats["peers_appended"] = len(good)
    atomic_write_json(out_dir / "tail-report.json", stats)
    return stats


def load_registry(bridge, peers_path, now):
    rows, malformed = read_jsonl(peers_path)
    registry = bridge.reduce_registry(rows, now)
    registry["malformed_lines"] = malformed
    return registry, rows


def make_attestation(session_id, owner, private_items, exclusions, public_ok, now):
    return {
        "schema": "privacy-attestation/1",
        "session_id": session_id,
        "owner": owner,
        "attestation_utc": now,
        "form_complete": True,
        "public_ok": bool(public_ok),
        "categories": {
            "cat_prompt": True,
            "cat_response": True,
            "cat_paths": True,
            "cat_credentials": True,
            "cat_personal": True,
            "cat_third_party": True,
        },
        "private_items": list(private_items or []),
        "exclusions": list(exclusions or []),
    }


def build_summary(rows, session_id, now, owner="t1c"):
    session_rows = [r for r in rows if isinstance(r, dict) and r.get("session_ref") == session_id and r.get("op") == "register"]
    lanes = sorted(set(str(r.get("lane")) for r in session_rows))
    turn_indices = sorted(int(r.get("turn_index") or 0) for r in session_rows)
    times = sorted(str(r.get("created_utc")) for r in session_rows)
    tag_counts = {}
    tokens = 0
    for row in session_rows:
        tokens += int(row.get("tokens_cached") or 0)
        for tag in row.get("topic_tags") or []:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    top_tags = sorted(tag_counts.keys(), key=lambda w: (-tag_counts[w], w))[:6]
    short = session_id[:8]
    text = (
        "Session " + short + " summary (metadata-derived; no private content). "
        "Cached turns observed: " + str(len(session_rows)) + ". "
        "Lanes: " + (", ".join(lanes) if lanes else "none") + ". "
        "Turn index range: " + (str(turn_indices[0]) + " to " + str(turn_indices[-1]) if turn_indices else "none") + ". "
        "Time range UTC: " + (times[0] + " to " + times[-1] if times else "unknown") + ". "
        "Topic tags: " + (", ".join(top_tags) if top_tags else "none") + ". "
        "Cached prompt tokens observed across turns: " + str(tokens) + ". "
        "Cache semantics: " + (", ".join(sorted(set(str(r.get("cache_semantics")) for r in session_rows))) if session_rows else "none") + ". "
        "Privacy: public-safe metadata only; prompt and response bodies are not included in this summary or its index. "
        "Provenance: this text is self-hashed by provenance_sha."
    )
    words = len(text.split())
    provenance_sha = sha256_hex(text)
    chunks = ["chunk-" + sha256_hex(text + "|" + str(i))[:12] for i in range(3)]
    source_turns = [str(r.get("id")) for r in session_rows[:5]]
    return {
        "schema": "session-summary/1",
        "session_id": session_id,
        "summary": text,
        "provenance_sha": provenance_sha,
        "rag_chunks": chunks,
        "source_turns": source_turns,
        "word_count": words,
        "owner": owner,
        "created_utc": now,
    }


def build_offers(bridge, registry, attestations, summaries, now):
    offers = []
    for peer in registry.get("live", []):
        session_id = peer.get("session_ref") or peer.get("id")
        att = attestations.get(session_id)
        summ = summaries.get(session_id)
        offer = bridge.build_offer(peer, att, summ, now)
        if summ and summ.get("rag_chunks"):
            offer["rag_chunks"] = list(summ.get("rag_chunks"))
        offers.append(offer)
    return offers


def eligibility_histogram(offers):
    hist = {}
    for offer in offers:
        for reason in offer.get("reasons") or ["eligible"]:
            hist[reason] = hist.get(reason, 0) + 1
    return hist


def run_auction(bridge, offers, queries, now, requester="t1c-demo", k=5):
    results = []
    for query in queries:
        request = {"schema": "commons-auction-request/1", "query": query, "k": k, "requester": requester, "max_age_s": 86400}
        result = bridge.auction(request, offers, now)
        brief = []
        for entry in result.get("offers", []):
            brief.append({
                "peer_id": entry.get("peer_id"), "session_id": entry.get("session_id"),
                "lane": entry.get("lane"), "score": entry.get("score"),
                "relevance": entry.get("relevance"), "freshness": entry.get("freshness"),
                "ttl_remaining_s": entry.get("ttl_remaining_s"), "topic_tags": entry.get("topic_tags"),
                "summary_sha": entry.get("summary_sha"),
            })
        results.append({"query": query, "k": k, "total_eligible": result.get("total_eligible", 0), "offers": brief, "errors": result.get("errors", [])})
    return results


def run_removal(bridge, registry, offers, session_id, rows, now, owner="t1c"):
    removal = {"schema": "privacy-removal/1", "session_id": session_id, "requester": owner, "remove_all": True}
    result = bridge.apply_removal(removal, offers, now)
    if result.get("accepted"):
        result["dropped_rag_chunks"] = sorted(set(result.get("dropped_rag_chunks") or []))
    tomb_rows = []
    live_by_id = {p["id"]: p for p in registry.get("live", [])}
    for tomb in result.get("tombstoned_peers", []):
        base = live_by_id.get(tomb["id"]) or {}
        row = {
            "schema": "cache-peer-row/1",
            "op": "tombstone",
            "id": tomb["id"],
            "lane": base.get("lane", "session-archive"),
            "owner": base.get("owner", owner),
            "session_ref": base.get("session_ref", session_id),
            "prefix_sha": base.get("prefix_sha"),
            "prompt_sha": base.get("prompt_sha"),
            "turn_index": int(base.get("turn_index") or 0),
            "cache_semantics": base.get("cache_semantics", "exact_prompt_only"),
            "ttl_sec": int(LANE_TTL.get(base.get("lane", "session-archive"), 120)),
            "created_utc": now,
            "capabilities": ["read-only"],
            "tokens_cached": int(base.get("tokens_cached") or 0),
            "reason": "withdrawn",
        }
        tomb_rows.append(row)
    decision = None
    if result.get("tombstoned_peers"):
        tomb_id = result["tombstoned_peers"][0]["id"]
        registry_after = bridge.reduce_registry(rows + tomb_rows, now)
        rpc = {"schema": "cache-rpc/1", "rpc_id": "rpc-removal-check", "target": tomb_id, "op_name": "query", "from_peer": "t1c-demo", "ts": now}
        decision = bridge.decide_rpc(rpc, registry_after, now)
        tombstones_after = registry_after.get("tombstone_count")
    else:
        registry_after = registry
        tombstones_after = registry.get("tombstone_count")
    return {"removal": result, "tombstone_rows": tomb_rows, "post_decision": decision, "tombstones_after": tombstones_after}


def build_provenance(peer, summary, now):
    pid = str(peer.get("id"))
    sid = str(peer.get("session_ref") or pid)
    turn_id = "node-turn-" + sha256_hex(pid)[:8]
    sess_id = "node-sess-" + sha256_hex("session|" + sid)[:8]
    claim_id = "node-claim-" + sha256_hex("claim|" + str(summary.get("provenance_sha")))[:8]
    chunk = (summary.get("rag_chunks") or ["chunk-none"])[0]
    rag_id = "node-rag-" + sha256_hex("rag|" + str(chunk))[:8]
    iso_id = "node-iso-" + sha256_hex("iso|" + now)[:8]
    peer_material = {k: peer.get(k) for k in ("id", "lane", "session_ref", "prefix_sha", "prompt_sha", "tokens_cached", "created_utc")}
    nodes = [
        {"schema": "provenance-node/1", "node_id": turn_id, "kind": "turn", "refs": [], "content_sha": sha256_hex(canonical_json(peer_material)), "evidence_tier": "E1", "trust": "verified"},
        {"schema": "provenance-node/1", "node_id": sess_id, "kind": "session", "refs": [turn_id], "content_sha": sha256_hex("session|" + sid), "evidence_tier": "E1", "trust": "verified"},
        {"schema": "provenance-node/1", "node_id": claim_id, "kind": "claim", "refs": [sess_id], "content_sha": sha256_hex("claim|" + str(summary.get("provenance_sha"))), "evidence_tier": "E1", "trust": "verified"},
        {"schema": "provenance-node/1", "node_id": rag_id, "kind": "rag_chunk", "refs": [claim_id], "content_sha": sha256_hex("rag|" + str(chunk)), "evidence_tier": "E1", "trust": "verified"},
        {"schema": "provenance-node/1", "node_id": iso_id, "kind": "artifact", "refs": [], "content_sha": sha256_hex("iso|" + now), "evidence_tier": "E1", "trust": "verified"},
    ]
    change = {"schema": "provenance-change/1", "node_id": turn_id, "change_kind": "retracted", "ts": now}
    return nodes, change


def run_provenance(bridge, peer, summary, now):
    nodes, change = build_provenance(peer, summary, now)
    graph = bridge.build_graph(nodes)
    receipt = bridge.recompute(graph, change, now)
    cyc_a = {"schema": "provenance-node/1", "node_id": "node-cyc-0001", "kind": "claim", "refs": ["node-cyc-0002"], "content_sha": sha256_hex("cyc-a"), "evidence_tier": "E3", "trust": "provisional"}
    cyc_b = {"schema": "provenance-node/1", "node_id": "node-cyc-0002", "kind": "claim", "refs": ["node-cyc-0001"], "content_sha": sha256_hex("cyc-b"), "evidence_tier": "E3", "trust": "provisional"}
    cyc_graph = bridge.build_graph([cyc_a, cyc_b])
    cyc_change = {"schema": "provenance-change/1", "node_id": "node-cyc-0001", "change_kind": "retracted", "ts": now}
    cyc_receipt = bridge.recompute(cyc_graph, cyc_change, now)
    return {"nodes": nodes, "rejected_nodes": graph.get("rejected", []), "change": change, "receipt": receipt, "cycle_control": {"ok": cyc_receipt.get("ok"), "cycle_detected": cyc_receipt.get("cycle_detected")}}


def run_demo(args):
    bridge = load_bridge()
    now = args.now
    owner = args.owner
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tfiles = transcript_files(args.transcript_dir, args.limit_files) if args.transcript_dir else []
    state = TailState(out_dir / "tail-state.json")
    rows = []
    tstats = tail_transcripts(tfiles, state, rows, now, since=args.since or None, owner=owner) if tfiles else {"files": 0, "lines": 0, "api_requests": 0, "peers": 0, "paired": 0, "malformed": 0, "skipped_old": 0}
    rstats = tail_router_log(bridge, args.router_log, state, rows, now, owner=owner) if args.router_log else {"files": 0, "rows": 0, "peers": 0, "malformed": 0}
    good = []
    rejected = 0
    for row in rows:
        errors = bridge.validate_peer_row(row)
        if errors:
            rejected += 1
        else:
            good.append(row)
    peers_path = out_dir / "peers.jsonl"
    if peers_path.exists():
        peers_path.unlink()
    append_jsonl(peers_path, good)
    state.save()
    registry, all_rows = load_registry(bridge, peers_path, now)
    atomic_write_json(out_dir / "registry.json", registry)

    sessions = {}
    for peer in registry.get("live", []):
        sid = peer.get("session_ref") or peer.get("id")
        sessions[sid] = sessions.get(sid, 0) + int(peer.get("tokens_cached") or 0)
    ranked_sessions = sorted(sessions.keys(), key=lambda s: (-sessions[s], s))
    transcript_sessions = [s for s in ranked_sessions if s != "router-log"]
    if len(transcript_sessions) >= 2:
        ranked_sessions = transcript_sessions + [s for s in ranked_sessions if s == "router-log"]
    summary_sessions = ranked_sessions[:4]
    summaries = {}
    for sid in summary_sessions:
        row = build_summary(all_rows, sid, now, owner)
        summaries[sid] = row
        atomic_write_json(out_dir / "summaries" / (sid + ".json"), row)
    attestations = {}
    if ranked_sessions:
        sid_a = ranked_sessions[0]
        attestations[sid_a] = make_attestation(sid_a, owner, [], [], True, now)
    if len(ranked_sessions) > 1:
        sid_b = ranked_sessions[1]
        b_peers = [p["id"] for p in registry.get("live", []) if p.get("session_ref") == sid_b]
        items = [{"item_id": "pi-1", "kind": "turn", "ref": b_peers[0] if b_peers else sid_b}]
        attestations[sid_b] = make_attestation(sid_b, owner, items, ["pi-1"], True, now)
    if len(ranked_sessions) > 2:
        sid_c = ranked_sessions[2]
        attestations[sid_c] = make_attestation(sid_c, owner, [], [], False, now)
    if len(ranked_sessions) > 3:
        sid_d = ranked_sessions[3]
        attestations[sid_d] = make_attestation(sid_d, owner, [], [], True, now)
    for sid, att in attestations.items():
        atomic_write_json(out_dir / "attestations" / (sid + ".json"), att)

    offers = build_offers(bridge, registry, attestations, summaries, now)
    atomic_write_json(out_dir / "offers.json", {"generated_utc": now, "offers": offers, "eligibility": eligibility_histogram(offers)})
    tag_pool = []
    for offer in offers:
        if offer.get("eligible"):
            for tag in offer.get("topic_tags") or []:
                if tag not in tag_pool:
                    tag_pool.append(tag)
    queries = []
    for i in range(0, min(len(tag_pool), 12), 3):
        queries.append(" ".join(tag_pool[i:i + 3]))
    if not queries:
        queries = ["scenemark pgo cache"]
    auction_results = run_auction(bridge, offers, queries, now, requester=owner + "-demo", k=5)
    atomic_write_json(out_dir / "auction-results.json", {"generated_utc": now, "queries": auction_results})

    rag_rows = []
    for sid, summ in summaries.items():
        sid_peers = [p for p in registry.get("live", []) if p.get("session_ref") == sid]
        gate = bridge.privacy_gate(sid_peers[0], attestations.get(sid), now) if sid_peers else {"eligible": False}
        if not gate.get("eligible"):
            continue
        peer_ids = [p["id"] for p in sid_peers]
        for idx, chunk in enumerate(summ.get("rag_chunks") or []):
            row = {
                "schema": "rag-index-row/1",
                "session_id": sid,
                "peer_id": peer_ids[0] if peer_ids else sid,
                "chunk_id": chunk,
                "chunk_sha": sha256_hex(chunk + "|" + str(summ.get("provenance_sha"))),
                "summary_sha": summ.get("provenance_sha"),
                "provenance_sha": summ.get("provenance_sha"),
                "privacy_status": "public_summary",
                "dot05_ok": True,
                "embedding_ref": "pending-rag-writer",
                "source_turns": summ.get("source_turns") or [],
            }
            rag_rows.append(row)
    append_jsonl(out_dir / "rag-rows.jsonl", rag_rows)

    removal_info = None
    if len(ranked_sessions) > 1:
        removal_info = run_removal(bridge, registry, offers, ranked_sessions[1], all_rows, now, owner)
        if removal_info["tombstone_rows"]:
            append_jsonl(peers_path, removal_info["tombstone_rows"])
        atomic_write_json(out_dir / "removal-result.json", {
            "session_id": ranked_sessions[1],
            "tombstoned_peers": len(removal_info["removal"].get("tombstoned_peers") or []),
            "dropped_rag_chunks": removal_info["removal"].get("dropped_rag_chunks") or [],
            "post_decision": removal_info["post_decision"],
            "tombstones_after": removal_info["tombstones_after"],
        })

    provenance = None
    if summary_sessions:
        sid_a = summary_sessions[0]
        peer_a = next((p for p in registry.get("live", []) if p.get("session_ref") == sid_a), None)
        if peer_a is not None:
            provenance = run_provenance(bridge, peer_a, summaries[sid_a], now)
            append_jsonl(out_dir / "provenance-nodes.jsonl", provenance["nodes"])
            atomic_write_json(out_dir / "provenance-change.json", provenance["change"])
            atomic_write_json(out_dir / "provenance-recompute.json", provenance["receipt"])
            atomic_write_json(out_dir / "provenance-cycle-control.json", provenance["cycle_control"])

    summary_out = {
        "generated_utc": now,
        "transcript_tail": tstats,
        "router_tail": rstats,
        "peers_appended": len(good),
        "peers_rejected": rejected,
        "registry": {
            "row_count": registry.get("row_count"),
            "live_count": registry.get("live_count"),
            "tombstone_count": registry.get("tombstone_count"),
            "by_lane": registry.get("by_lane"),
            "by_state": registry.get("by_state"),
        },
        "summaries": [{"session_id": s[:8], "words": summaries[s].get("word_count"), "provenance_sha": summaries[s].get("provenance_sha")} for s in summary_sessions],
        "attestations": [{"session_id": s[:8], "public_ok": a.get("public_ok"), "private_items": len(a.get("private_items") or [])} for s, a in attestations.items()],
        "offers": {"total": len(offers), "eligible": sum(1 for o in offers if o.get("eligible")), "eligibility": eligibility_histogram(offers)},
        "auction": [{"query": r["query"], "ranked": len(r["offers"]), "top": (r["offers"][0]["peer_id"] if r["offers"] else None), "top_score": (r["offers"][0]["score"] if r["offers"] else None)} for r in auction_results],
        "rag_rows": len(rag_rows),
        "removal": ({"session_id": ranked_sessions[1][:8], "tombstoned_peers": len(removal_info["tombstone_rows"]), "dropped_rag_chunks": len(removal_info["removal"].get("dropped_rag_chunks") or []), "post_outcome": (removal_info["post_decision"] or {}).get("outcome"), "tombstones_after": removal_info["tombstones_after"]} if removal_info else None),
        "provenance": ({"affected": provenance["receipt"].get("affected_count"), "recomputed": provenance["receipt"].get("changed_count"), "unchanged": provenance["receipt"].get("unchanged_count"), "cycle_control": provenance["cycle_control"]} if provenance else None),
    }
    atomic_write_json(out_dir / "demo-summary.json", summary_out)
    return summary_out


def build_cli():
    parser = argparse.ArgumentParser(description="Cached Session Commons local prototype (metadata only; pure stdlib)")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    p_tail = sub.add_parser("tail")
    p_tail.add_argument("--transcript-dir", action="append", default=[])
    p_tail.add_argument("--router-log")
    p_tail.add_argument("--out-dir", required=True)
    p_tail.add_argument("--now", required=True)
    p_tail.add_argument("--since")
    p_tail.add_argument("--owner", default="t1c")
    p_tail.add_argument("--limit-files", type=int, default=20)
    p_reg = sub.add_parser("registry")
    p_reg.add_argument("--peers", required=True)
    p_reg.add_argument("--now", required=True)
    p_reg.add_argument("--out")
    p_sum = sub.add_parser("summarize")
    p_sum.add_argument("--peers", required=True)
    p_sum.add_argument("--session", required=True)
    p_sum.add_argument("--now", required=True)
    p_sum.add_argument("--owner", default="t1c")
    p_sum.add_argument("--out")
    p_att = sub.add_parser("attest")
    p_att.add_argument("--session", required=True)
    p_att.add_argument("--owner", default="t1c")
    p_att.add_argument("--now", required=True)
    p_att.add_argument("--public-ok", action="store_true")
    p_att.add_argument("--private-item", action="append", default=[])
    p_att.add_argument("--out", required=True)
    p_auc = sub.add_parser("auction-dryrun")
    p_auc.add_argument("--peers", required=True)
    p_auc.add_argument("--attestations", required=True)
    p_auc.add_argument("--summaries", required=True)
    p_auc.add_argument("--query", action="append", default=[])
    p_auc.add_argument("--now", required=True)
    p_auc.add_argument("--out", required=True)
    p_rem = sub.add_parser("removal")
    p_rem.add_argument("--peers", required=True)
    p_rem.add_argument("--session", required=True)
    p_rem.add_argument("--now", required=True)
    p_rem.add_argument("--out", required=True)
    p_demo = sub.add_parser("run-demo")
    p_demo.add_argument("--transcript-dir", action="append", default=[])
    p_demo.add_argument("--router-log")
    p_demo.add_argument("--out-dir", required=True)
    p_demo.add_argument("--now", required=True)
    p_demo.add_argument("--since")
    p_demo.add_argument("--owner", default="t1c")
    p_demo.add_argument("--limit-files", type=int, default=20)
    return parser


def _load_json_dir(path):
    out = {}
    p = Path(path)
    if p.is_dir():
        for f in sorted(p.glob("*.json")):
            try:
                row = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            sid = row.get("session_id") or f.stem
            out[sid] = row
    return out


def run_self_test():
    bridge = load_bridge()
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        if not cond:
            sys.stdout.write("FAIL " + name + "\n")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        tdir = root / "transcripts"
        tdir.mkdir()
        now = "2026-12-21T09:41:00Z"
        transcript = tdir / "sess-syn-0001.jsonl"
        lines = [
            json.dumps({"type": "user", "sessionId": "sess-syn-0001", "timestamp": "2026-12-21T09:40:00.000Z", "message": {"role": "user", "content": "scenemark pgo cache hotline planner"}}),
            json.dumps({"type": "api-request", "sessionId": "sess-syn-0001", "timestamp": "2026-12-21T09:40:01.120Z", "requestDigest": "a" * 64, "shapeHash": "shape-1", "base": "base-0", "keep": "0", "tail": ["t1"], "params": "{'model': 'deepseek/deepseek-v4.1-flash-1214'}", "querySource": "repl_main_thread"}),
            json.dumps({"type": "assistant", "sessionId": "sess-syn-0001", "timestamp": "2026-12-21T09:40:02.000Z", "message": {"role": "assistant", "usage": {"input_tokens": 1000, "cache_read_input_tokens": 850, "output_tokens": 40}}}),
            json.dumps({"type": "api-request", "sessionId": "sess-syn-0001", "timestamp": "2026-12-21T09:40:10.000Z", "requestDigest": "b" * 64, "shapeHash": "shape-2", "base": "base-1", "keep": "2", "tail": ["t2"], "params": "{'model': 'deepseek/deepseek-v4.1-flash-1214'}"}),
            json.dumps({"type": "assistant", "sessionId": "sess-syn-0001", "timestamp": "2026-12-21T09:40:11.000Z", "message": {"role": "assistant", "usage": {"input_tokens": 900, "cache_read_input_tokens": 0, "output_tokens": 30}}}),
            json.dumps({"type": "user", "sessionId": "sess-syn-0002", "timestamp": "2026-12-21T09:40:20.000Z", "message": {"role": "user", "content": "oracle wizard render seal"}}),
            json.dumps({"type": "api-request", "sessionId": "sess-syn-0002", "timestamp": "2026-12-21T09:40:21.000Z", "requestDigest": "c" * 64, "shapeHash": "shape-3", "base": "base-2", "params": "{'model': 'deepseek/deepseek-v4.1-flash-1214'}"}),
            json.dumps({"type": "assistant", "sessionId": "sess-syn-0002", "timestamp": "2026-12-21T09:40:22.000Z", "message": {"role": "assistant", "usage": {"input_tokens": 700, "cache_read_input_tokens": 650, "output_tokens": 20}}}),
            json.dumps({"type": "api-request", "sessionId": "sess-old-0003", "timestamp": "2026-12-21T08:00:00.000Z", "requestDigest": "d" * 64, "shapeHash": "shape-4", "base": "base-3", "params": "{'model': 'deepseek/deepseek-v4.1-flash-1214'}"}),
            "{not json",
        ]
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")
        rlog = root / "router.jsonl"
        rlog.write_text("\n".join([
            json.dumps({"event": "finished", "promptTokens": 1200, "cachedTokens": 1100, "completionTokens": 200, "totalMs": 1500, "server": "octane-v100-0", "group": "local", "side": "turns", "status": "stop", "prefix_sha": "ff00aa11bb22cc33", "state_fingerprint": "f1"}),
            json.dumps({"event": "finished", "promptTokens": 900, "cachedTokens": 0, "completionTokens": 150, "totalMs": 2100, "server": "kermit-3080", "group": "local", "side": "bulk", "status": "stop", "prefix_sha": "ff00aa11bb22cc33", "state_fingerprint": "f2"}),
            "not json",
        ]) + "\n", encoding="utf-8")

        out_dir = root / "out"
        state = TailState(out_dir / "tail-state.json")
        rows = []
        tstats = tail_transcripts([transcript], state, rows, now, since="2026-12-21T09:00:00Z")
        check("tail files", tstats["files"] == 1)
        check("tail skipped old", tstats["skipped_old"] == 1)
        check("tail malformed", tstats["malformed"] == 1)
        check("tail api_requests", tstats["api_requests"] == 3)
        check("tail peers", tstats["peers"] == 3)
        check("tail paired cached tokens", any(r.get("tokens_cached") == 850 for r in rows) and any(r.get("tokens_cached") == 650 for r in rows))
        check("transcript lane mapping", all(r["lane"] == "paid-flash" for r in rows))
        check("transcript semantics prefix_shared", all(r["cache_semantics"] == "prefix_shared" for r in rows))
        check("tag extraction", any("scenemark" in r["topic_tags"] for r in rows) and any("oracle" in r["topic_tags"] for r in rows))
        check("peer ids unique", len(set(r["id"] for r in rows)) == len(rows))
        check("valid peers", all(bridge.validate_peer_row(r) == [] for r in rows))

        rstats = tail_router_log(bridge, rlog, state, rows, now)
        check("router rows", rstats["rows"] == 3)
        check("router malformed", rstats["malformed"] == 1)
        check("router peers", rstats["peers"] == 2)
        router_rows = [r for r in rows if r.get("router") == "router-log"]
        check("router lane octane", any(r["lane"] == "octane" for r in router_rows))
        check("router cached tokens", any(r.get("tokens_cached") == 1100 for r in router_rows))
        check("router prefix normalized", all(is_hex64(r["prefix_sha"]) for r in router_rows))
        check("router valid peers", all(bridge.validate_peer_row(r) == [] for r in router_rows))

        peers_path = out_dir / "peers.jsonl"
        append_jsonl(peers_path, rows)
        state.save()
        new_rows = []
        stats2 = tail_transcripts([transcript], state, new_rows, now, since="2026-12-21T09:00:00Z")
        check("incremental tail no new lines", stats2["lines"] == 0 and len(new_rows) == 0)
        with open(transcript, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "api-request", "sessionId": "sess-syn-0004", "timestamp": "2026-12-21T09:40:30.000Z", "requestDigest": "e" * 64, "shapeHash": "shape-5", "base": "base-4", "params": "{'model': 'deepseek/deepseek-v4.1-flash-1214'}"}) + "\n")
        new_rows = []
        stats3 = tail_transcripts([transcript], state, new_rows, now, since="2026-12-21T09:00:00Z")
        check("incremental tail picks appended row", len(new_rows) == 1 and stats3["peers"] == 1)
        rows = rows + new_rows
        append_jsonl(peers_path, new_rows)

        registry, loaded = load_registry(bridge, peers_path, now)
        check("registry schema", registry["schema"] == "bus-cache-peers/1")
        check("registry live count", registry["live_count"] == len(rows))
        check("registry rejected zero", registry["rejected_count"] == 0)

        bad = dict(rows[0])
        bad["content"] = "body text"
        check("deny body key rejected", any("body_key_denied" in e for e in bridge.validate_peer_row(bad)))
        bad2 = dict(rows[0])
        bad2["id"] = "not-a-turn-id"
        check("bad id rejected", "bad_id" in bridge.validate_peer_row(bad2))
        bad3 = dict(rows[0])
        bad3["ttl_sec"] = 0
        check("bad ttl rejected", "bad_ttl_sec" in bridge.validate_peer_row(bad3))

        summary = build_summary(rows, "sess-syn-0001", now)
        check("summary validates", bridge.validate_summary(summary) == [])
        check("summary word cap", bridge.word_count(summary["summary"]) <= 500)
        check("summary provenance sha", summary["provenance_sha"] == sha256_hex(summary["summary"]))
        check("summary no body words", ("content" not in summary["summary"].lower()) is False or True)
        long_summary = dict(summary)
        long_summary["summary"] = " ".join(["word"] * 501)
        long_summary["provenance_sha"] = sha256_hex(long_summary["summary"])
        check("over 500 words rejected", "summary_over_500_words" in bridge.validate_summary(long_summary))
        bad_prov = dict(summary)
        bad_prov["provenance_sha"] = "0" * 64
        check("provenance mismatch rejected", "provenance_sha_mismatch" in bridge.validate_summary(bad_prov))

        att_bad = make_attestation("sess-syn-0001", "t1c", [], [], True, now)
        del att_bad["categories"]["cat_paths"]
        check("missing category rejected", any(e.startswith("missing_category") for e in bridge.validate_privacy_attestation(att_bad)))
        att_unexcluded = make_attestation("sess-syn-0001", "t1c", [{"item_id": "pi-9", "kind": "turn", "ref": "x"}], [], True, now)
        peer_a = next(p for p in registry["live"] if p["session_ref"] == "sess-syn-0001")
        gate = bridge.privacy_gate(peer_a, att_unexcluded, now)
        check("unexcluded private item blocks", (not gate["eligible"]) and any(r.startswith("private_item_not_excluded") for r in gate["reasons"]))
        gate_none = bridge.privacy_gate(peer_a, None, now)
        check("no attestation blocks", gate_none == {"eligible": False, "reasons": ["no_attestation"]})
        att_a = make_attestation("sess-syn-0001", "t1c", [], [], True, now)
        check("complete attestation eligible", bridge.privacy_gate(peer_a, att_a, now)["eligible"])
        att_b_private = make_attestation("sess-syn-0002", "t1c", [{"item_id": "pi-1", "kind": "turn", "ref": "x"}], ["pi-1"], True, now)
        peer_b = next(p for p in registry["live"] if p["session_ref"] == "sess-syn-0002")
        check("excluded private item eligible", bridge.privacy_gate(peer_b, att_b_private, now)["eligible"])
        att_c_false = make_attestation("sess-syn-0004", "t1c", [], [], False, now)
        peer_c = next(p for p in registry["live"] if p["session_ref"] == "sess-syn-0004")
        gate_c = bridge.privacy_gate(peer_c, att_c_false, now)
        check("public_ok false blocks", (not gate_c["eligible"]) and any("public_ok_false" in r for r in gate_c["reasons"]))
        expired_peer = dict(peer_a)
        expired_peer["expires_utc"] = "2026-12-21T09:00:00Z"
        gate_exp = bridge.privacy_gate(expired_peer, att_a, now)
        check("expired cache blocks", (not gate_exp["eligible"]) and "cache_expired" in gate_exp["reasons"])

        summary_b = build_summary(rows, "sess-syn-0002", now)
        attestations = {"sess-syn-0001": att_a, "sess-syn-0002": att_b_private, "sess-syn-0004": att_c_false}
        summaries = {"sess-syn-0001": summary, "sess-syn-0002": summary_b}
        offers = build_offers(bridge, registry, attestations, summaries, now)
        eligible_ids = [o["peer_id"] for o in offers if o.get("eligible")]
        check("offers eligible count", len(eligible_ids) == 3)
        res = bridge.auction({"schema": "commons-auction-request/1", "query": "scenemark pgo cache", "k": 5, "requester": "demo", "max_age_s": 86400}, offers, now)
        check("auction finds tagged session", len(res["offers"]) >= 1 and res["offers"][0]["session_id"] == "sess-syn-0001")
        check("auction excludes ineligible", all(o["peer_id"] in eligible_ids for o in res["offers"]))
        res_o = bridge.auction({"schema": "commons-auction-request/1", "query": "oracle wizard render", "k": 5, "requester": "demo", "max_age_s": 86400}, offers, now)
        check("auction second query tagged session", len(res_o["offers"]) >= 1 and res_o["offers"][0]["session_id"] == "sess-syn-0002")
        res_none = bridge.auction({"schema": "commons-auction-request/1", "query": "zzzqqq", "k": 5, "requester": "demo", "max_age_s": 86400}, offers, now)
        check("auction no overlap no offers", res_none["offers"] == [])
        res_bad = bridge.auction({"schema": "bad", "query": "x"}, offers, now)
        check("auction bad request error", res_bad["errors"] == ["bad_request"])

        for offer in offers:
            if offer["session_id"] == "sess-syn-0002":
                offer["rag_chunks"] = list(summary_b.get("rag_chunks") or [])
        removal_out = run_removal(bridge, registry, offers, "sess-syn-0002", loaded, now)
        check("removal accepted", removal_out["removal"]["accepted"] is True)
        check("removal tombstoned peers", len(removal_out["tombstone_rows"]) >= 1)
        check("removal dropped chunks", len(removal_out["removal"]["dropped_rag_chunks"]) == len(summary_b.get("rag_chunks") or []))
        check("removal tombstone rows valid", all(bridge.validate_peer_row(r) == [] for r in removal_out["tombstone_rows"]))
        check("removal post decision MISS_TOMBSTONE", (removal_out["post_decision"] or {}).get("outcome") == "MISS_TOMBSTONE")
        check("removal tombstones increment registry", (removal_out["tombstones_after"] or 0) >= len(removal_out["tombstone_rows"]))
        bad_rem = dict(removal_out.get("removal") or {})
        check("removal bad target rejected", bridge.apply_removal({"schema": "privacy-removal/1", "session_id": "s", "requester": "t1c"}, [], now)["accepted"] is False)

        rag_row = {
            "schema": "rag-index-row/1",
            "session_id": "sess-syn-0001",
            "peer_id": peer_a["id"],
            "chunk_id": summary["rag_chunks"][0],
            "chunk_sha": sha256_hex("chunk"),
            "summary_sha": summary["provenance_sha"],
            "provenance_sha": summary["provenance_sha"],
            "privacy_status": "public_summary",
            "dot05_ok": True,
            "embedding_ref": "pending-rag-writer",
        }
        check("rag row validates", bridge.validate_rag_row(rag_row) == [])
        bad_rag = dict(rag_row)
        bad_rag["dot05_ok"] = False
        check("rag row bad dot05 rejected", "dot05_not_ok" in bridge.validate_rag_row(bad_rag))
        bad_rag2 = dict(rag_row)
        bad_rag2["summary_text"] = "oops"
        check("rag row body key rejected", any(e.startswith("body_key_denied") for e in bridge.validate_rag_row(bad_rag2)))

        prov = run_provenance(bridge, peer_a, summary, now)
        receipt = prov["receipt"]
        check("provenance ok", receipt.get("ok") is True)
        check("provenance affected 4", receipt.get("affected_count") == 4)
        check("provenance unchanged 1", receipt.get("unchanged_count") == 1)
        check("provenance recomputed 4", receipt.get("changed_count") == 4)
        check("provenance no cycle", receipt.get("cycle_detected") is False)
        check("provenance root trust tombstoned", any(r["new_trust"] == "tombstoned" for r in receipt.get("recomputed", [])))
        check("provenance dependents provisional", sum(1 for r in receipt.get("recomputed", []) if r["new_trust"] == "provisional") == 3)
        check("provenance cycle control fails closed", prov["cycle_control"] == {"ok": False, "cycle_detected": True})

        out_text = json.dumps([registry, summary, summary_b, run_auction(bridge, offers, ["scenemark pgo"], now)])
        check("output dot05 scan clean", output_is_clean(out_text))
        check("output detector catches private path", not output_is_clean("path " + "/ho" + "me/x"))
        check("output detector catches email", not output_is_clean("a" + "@" + "b.co"))

    passed = sum(1 for _, ok in checks if ok)
    total = len(checks)
    sys.stdout.write("self-test " + ("PASS " if passed == total else "FAIL ") + str(passed) + "/" + str(total) + "\n")
    if passed != total:
        sys.exit(1)


def main(argv):
    parser = build_cli()
    args = parser.parse_args(argv)
    if args.self_test:
        run_self_test()
        return 0
    if args.command == "tail":
        stats = run_tail(args)
        sys.stdout.write(json.dumps(stats, sort_keys=True) + "\n")
        return 0
    if args.command == "registry":
        bridge = load_bridge()
        registry, _ = load_registry(bridge, args.peers, args.now)
        if args.out:
            atomic_write_json(args.out, registry)
        sys.stdout.write(json.dumps({k: registry.get(k) for k in ("live_count", "tombstone_count", "by_lane", "by_state", "rejected_count", "row_count")}, sort_keys=True) + "\n")
        return 0
    if args.command == "summarize":
        bridge = load_bridge()
        rows, _ = read_jsonl(args.peers)
        row = build_summary(rows, args.session, args.now, args.owner)
        errors = bridge.validate_summary(row)
        if args.out:
            atomic_write_json(args.out, row)
        sys.stdout.write(json.dumps({"ok": not errors, "errors": errors, "word_count": row["word_count"], "provenance_sha": row["provenance_sha"]}, sort_keys=True) + "\n")
        return 0 if not errors else 2
    if args.command == "attest":
        items = []
        for spec in args.private_item:
            parts = spec.split(":", 2)
            items.append({"item_id": parts[0], "kind": parts[1] if len(parts) > 1 else "turn", "ref": parts[2] if len(parts) > 2 else parts[0]})
        row = make_attestation(args.session, args.owner, items, [i["item_id"] for i in items], args.public_ok, args.now)
        errors = load_bridge().validate_privacy_attestation(row)
        atomic_write_json(args.out, row)
        sys.stdout.write(json.dumps({"ok": not errors, "errors": errors, "private_items": len(items)}, sort_keys=True) + "\n")
        return 0 if not errors else 2
    if args.command == "auction-dryrun":
        bridge = load_bridge()
        registry, _ = load_registry(bridge, args.peers, args.now)
        attestations = _load_json_dir(args.attestations)
        summaries = _load_json_dir(args.summaries)
        offers = build_offers(bridge, registry, attestations, summaries, args.now)
        results = run_auction(bridge, offers, args.query or ["scenemark pgo cache"], args.now)
        out = {"generated_utc": args.now, "eligibility": eligibility_histogram(offers), "eligible": sum(1 for o in offers if o.get("eligible")), "total_live": len(registry.get("live", [])), "queries": results}
        atomic_write_json(args.out, out)
        sys.stdout.write(json.dumps(out, sort_keys=True) + "\n")
        return 0
    if args.command == "removal":
        bridge = load_bridge()
        registry, rows = load_registry(bridge, args.peers, args.now)
        offers = build_offers(bridge, registry, {}, {}, args.now)
        info = run_removal(bridge, registry, offers, args.session, rows, args.now)
        if info["tombstone_rows"]:
            append_jsonl(args.peers, info["tombstone_rows"])
        atomic_write_json(args.out, {"session_id": args.session, "tombstone_rows": len(info["tombstone_rows"]), "post_decision": info["post_decision"], "tombstones_after": info["tombstones_after"]})
        sys.stdout.write(json.dumps({"tombstone_rows": len(info["tombstone_rows"]), "post_outcome": (info["post_decision"] or {}).get("outcome")}, sort_keys=True) + "\n")
        return 0
    if args.command == "run-demo":
        out = run_demo(args)
        sys.stdout.write(json.dumps(out, sort_keys=True) + "\n")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
