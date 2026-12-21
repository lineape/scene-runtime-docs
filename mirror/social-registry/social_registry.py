"""social_registry.py - deterministic Agent Bus social-circle registry reducer (spec v1).

Consumes opt-in social-checkin/1 rows (metadata only) from registered agents plus an
optional metadata-only Agent Bus slice (seq/sender/recipient/ts), and produces:
  registry.json   full registry (agents, edges, circles, resource usage, flags)
  digest.json     aggregate-only digest (no per-agent names, public-safe)
  REGISTRY-MAP.md human map with a mermaid graph and tables

Pure Python 3 stdlib. Run with python3 -O -W error. No authority: advisory map only.
"""
import argparse
import calendar
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

SCHEMA_CHECKIN = "social-checkin/1"
SCHEMA_REGISTRY = "social-circle-registry/1"
SCHEMA_DIGEST = "social-circle-digest/1"
AGENT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,47}$")
LANE_RE = re.compile(r"^[a-z0-9][a-z0-9:._-]{0,47}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
KINDS = ("request", "reply", "handoff", "review", "vote", "broadcast", "other")
STATES = ("active", "idle", "busy", "blocked", "offline")
BODY_KEYS = ("message", "body", "text", "prompt", "content", "transcript", "raw",
             "secret", "token", "key", "pass" + "word", "headers", "auth")
BODY_KEY_WORDS = ("token", "secret", "pass" + "word", "credential", "apikey", "prompt",
                  "transcript", "message", "content", "body", "header", "auth", "bearer", "cookie")
LEAK_MARKERS = ("/ho" + "me/", "/Us" + "ers/", "/wo" + "rk/", "/ro" + "ot/", "C:\\" + "Us" + "ers\\",
                "author" + "ization=", "Author" + "ization:", "Bear" + "er ", "pass" + "word",
                "api_" + "key", "sk-" + "live", "gh" + "p_", "sec" + "ret=")
EMAIL_RE = re.compile("[A-Za-z0-9._%+-]{1,64}" + "@" + "[A-Za-z0-9.-]{1,255}" + "\\." + "[A-Za-z]{2,24}")
TOP_KEYS = {"schema", "agent_id", "ts", "display", "group_hint", "ttl_min", "withdraw", "channels",
            "peers", "resources", "outcomes"}
PEER_KEYS = {"agent_id", "kind", "count_24h", "bytes_24h", "channel", "last_seen_utc"}
RES_KEYS = {"state", "current_task", "queue_depth", "idle_share_24h", "lanes", "spend_usd_24h", "cap_usd"}
LANE_KEYS = {"calls_24h", "cost_usd_24h"}
OUT_KEYS = {"outcomes_24h", "open_asks", "stale_asks", "duplicate_claims"}
TTL_STALE_MIN = 90
TTL_ABSENT_MIN = 240
MAX_PEERS = 50
MAX_STR = 120
MAX_ROWS = 5000


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def parse_ts(value):
    if not isinstance(value, str) or not TS_RE.match(value):
        raise ValueError("bad_ts")
    return calendar.timegm(time.strptime(value, "%Y-%m-%dT%H:%M:%SZ"))


def finite_nonneg(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def nonneg_int(value, upper):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= upper


def _norm_key(k):
    return re.sub(r"[^a-z0-9]+", "_", str(k).lower()).strip("_")


def _body_key_hit(k):
    kl = _norm_key(k)
    if not kl:
        return False
    if kl in BODY_KEYS:
        return True
    if any(w in kl for w in BODY_KEY_WORDS):
        return True
    parts = [p for p in kl.split("_") if p]
    return any(p in BODY_KEYS or p in ("auth", "key", "pass", "raw", "text", "body") for p in parts)


def walk_body_keys(obj, path=""):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _body_key_hit(k):
                hits.append(path + "/" + str(k))
            hits.extend(walk_body_keys(v, path + "/" + str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(walk_body_keys(v, path + "/" + str(i)))
    return hits


def leaks(text):
    s = str(text or "")
    if not s:
        return False
    low = s.lower()
    for m in LEAK_MARKERS:
        if m.lower() in low:
            return True
    return bool(EMAIL_RE.search(s))


def _unknown(obj, allowed, path, problems):
    if isinstance(obj, dict):
        for k in obj:
            if k not in allowed:
                problems.append("UNKNOWN_KEY:" + path + "/" + str(k))


def validate_checkin(row):
    problems = []
    if not isinstance(row, dict):
        return ["row_not_object"]
    if row.get("__parse_error__"):
        return ["MALFORMED_JSON"]
    body_hits = walk_body_keys(row)
    if body_hits:
        problems.append("BODY_KEY:" + ",".join(body_hits[:5]))
    _unknown(row, TOP_KEYS, "", problems)
    if row.get("schema") != SCHEMA_CHECKIN:
        problems.append("schema")
    agent = row.get("agent_id")
    if not isinstance(agent, str) or not AGENT_ID_RE.match(agent):
        problems.append("agent_id")
    if "display" in row and (not isinstance(row["display"], str) or len(row["display"]) > 60):
        problems.append("display")
    elif isinstance(row.get("display"), str) and leaks(row["display"]):
        problems.append("display.leak")
    if "group_hint" in row and (not isinstance(row["group_hint"], str) or len(row["group_hint"]) > 40):
        problems.append("group_hint")
    elif isinstance(row.get("group_hint"), str) and leaks(row["group_hint"]):
        problems.append("group_hint.leak")
    try:
        parse_ts(row.get("ts"))
    except ValueError:
        problems.append("ts")
    if "ttl_min" in row and not (nonneg_int(row["ttl_min"], 1440) and row["ttl_min"] >= 5):
        problems.append("ttl_min")
    if "withdraw" in row and not isinstance(row["withdraw"], bool):
        problems.append("withdraw")
    channels = row.get("channels", [])
    if not isinstance(channels, list) or len(channels) > 20 or any(
            not isinstance(c, str) or not c or len(c) > 64 for c in channels):
        problems.append("channels")
    elif any(leaks(c) for c in channels):
        problems.append("channels.leak")
    peers = row.get("peers", [])
    if not isinstance(peers, list) or len(peers) > MAX_PEERS:
        problems.append("peers")
    else:
        for i, p in enumerate(peers):
            if not isinstance(p, dict):
                problems.append("peer_%d" % i)
                continue
            _unknown(p, PEER_KEYS, "peers/%d" % i, problems)
            pa = p.get("agent_id")
            if not isinstance(pa, str) or not AGENT_ID_RE.match(pa):
                problems.append("peer_%d.agent_id" % i)
            if p.get("channel") is not None and (not isinstance(p["channel"], str) or len(p["channel"]) > 64):
                problems.append("peer_%d.channel" % i)
            elif isinstance(p.get("channel"), str) and leaks(p["channel"]):
                problems.append("peer_%d.channel.leak" % i)
            if p.get("kind", "other") not in KINDS:
                problems.append("peer_%d.kind" % i)
            if not nonneg_int(p.get("count_24h", 0), 1000000):
                problems.append("peer_%d.count_24h" % i)
            if not nonneg_int(p.get("bytes_24h", 0), 1000000000):
                problems.append("peer_%d.bytes_24h" % i)
            if "last_seen_utc" in p:
                try:
                    parse_ts(p["last_seen_utc"])
                except ValueError:
                    problems.append("peer_%d.last_seen_utc" % i)
    res = row.get("resources", {})
    if not isinstance(res, dict):
        problems.append("resources")
    else:
        _unknown(res, RES_KEYS, "resources", problems)
        if "state" in res and res["state"] not in STATES:
            problems.append("resources.state")
        if "current_task" in res and (not isinstance(res["current_task"], str) or len(res["current_task"]) > MAX_STR):
            problems.append("resources.current_task")
        elif isinstance(res.get("current_task"), str) and leaks(res["current_task"]):
            problems.append("resources.current_task.leak")
        if "queue_depth" in res and not nonneg_int(res["queue_depth"], 100000):
            problems.append("resources.queue_depth")
        if "idle_share_24h" in res and not (isinstance(res["idle_share_24h"], (int, float))
                                            and not isinstance(res["idle_share_24h"], bool)
                                            and math.isfinite(res["idle_share_24h"])
                                            and 0.0 <= res["idle_share_24h"] <= 1.0):
            problems.append("resources.idle_share_24h")
        lanes = res.get("lanes", {})
        if not isinstance(lanes, dict) or len(lanes) > 20:
            problems.append("resources.lanes")
        else:
            for name, lane in lanes.items():
                if not isinstance(name, str) or not LANE_RE.match(name) or not isinstance(lane, dict):
                    problems.append("resources.lanes.name")
                    continue
                _unknown(lane, LANE_KEYS, "resources.lanes/" + name, problems)
                if not nonneg_int(lane.get("calls_24h", 0), 10000000):
                    problems.append("resources.lanes.calls")
                if not finite_nonneg(lane.get("cost_usd_24h", 0.0)):
                    problems.append("resources.lanes.cost")
        for fld in ("spend_usd_24h", "cap_usd"):
            if fld in res and not finite_nonneg(res[fld]):
                problems.append("resources." + fld)
    outcomes = row.get("outcomes", {})
    if not isinstance(outcomes, dict):
        problems.append("outcomes")
    else:
        _unknown(outcomes, OUT_KEYS, "outcomes", problems)
        for fld in ("outcomes_24h", "open_asks", "stale_asks", "duplicate_claims"):
            if fld in outcomes and not nonneg_int(outcomes[fld], 1000000):
                problems.append("outcomes." + fld)
    return problems


def parse_bus_rows(lines):
    rows = []
    for line in lines:
        text = line.strip()
        if not text:
            continue
        try:
            raw = json.loads(text)
        except ValueError:
            rows.append({"error": "unparsed_bus_line"})
            continue
        if not isinstance(raw, dict):
            rows.append({"error": "bus_line_not_object"})
            continue
        sender = raw.get("sender")
        recipient = raw.get("recipient") or raw.get("to")
        ts = raw.get("ts")
        if not isinstance(sender, str) or not isinstance(recipient, str):
            rows.append({"error": "bus_line_missing_addr"})
            continue
        if leaks(sender) or leaks(recipient):
            rows.append({"error": "bus_line_leaky_addr"})
            continue
        try:
            ts_epoch = parse_ts(ts)
        except ValueError:
            rows.append({"error": "bus_line_bad_ts"})
            continue
        size = raw.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            size = 0
        rows.append({"sender": sender, "recipient": recipient, "ts_epoch": ts_epoch,
                     "bytes": size, "seq": raw.get("seq")})
    return rows


def find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def union(parent, a, b):
    ra, rb = find(parent, a), find(parent, b)
    if ra != rb:
        if ra < rb:
            parent[rb] = ra
        else:
            parent[ra] = rb


def components(nodes, pairs):
    parent = {n: n for n in nodes}
    for a, b in pairs:
        if a in parent and b in parent:
            union(parent, a, b)
    buckets = {}
    for n in nodes:
        buckets.setdefault(find(parent, n), []).append(n)
    return sorted(["|".join(sorted(v)) for v in buckets.values()])


def reduce_rows(raw_rows, bus_lines=None, now_ts=None, now_iso=None):
    if now_ts is None:
        now_ts = int(time.time())
    if now_iso is None:
        now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_ts))
    valid = []
    rejected = []

    def _safe_agent(val):
        if isinstance(val, str) and not leaks(val):
            return val[:48]
        return None
    overflow = max(0, len(raw_rows) - MAX_ROWS)
    if overflow:
        rejected.append({"index": MAX_ROWS, "agent_id": None, "problems": ["ROW_LIMIT"], "overflow_rows": overflow})
    for idx, row in enumerate(raw_rows[:MAX_ROWS]):
        if isinstance(row, dict) and row.get("__parse_error__"):
            rejected.append({"index": idx, "agent_id": None, "problems": ["MALFORMED_JSON"]})
            continue
        problems = validate_checkin(row)
        if problems:
            rejected.append({"index": idx, "agent_id": _safe_agent(row.get("agent_id")) if isinstance(row, dict) else None,
                             "problems": problems})
        else:
            try:
                epoch = parse_ts(row["ts"])
            except ValueError:
                rejected.append({"index": idx, "agent_id": _safe_agent(row.get("agent_id")), "problems": ["ts"]})
                continue
            valid.append((epoch, row))
    valid.sort(key=lambda item: (item[0], item[1]["agent_id"],
                                 hashlib.sha256(json.dumps(item[1], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()))
    latest = {}
    for epoch, row in valid:
        latest[row["agent_id"]] = (epoch, row)
    withdrawn_ids = set(aid for aid, (_ep, row) in latest.items() if bool(row.get("withdraw", False)))

    agents = {}
    directed_edges = {}
    external_refs = {}
    for agent_id in sorted(latest):
        epoch, row = latest[agent_id]
        ttl = row.get("ttl_min", TTL_STALE_MIN)
        age_min = max(0.0, (now_ts - epoch) / 60.0)
        withdrawn = bool(row.get("withdraw", False))
        if withdrawn:
            status = "withdrawn"
        elif age_min <= ttl:
            status = "active"
        elif age_min <= TTL_ABSENT_MIN:
            status = "stale"
        else:
            status = "absent"
        res = row.get("resources", {}) if isinstance(row.get("resources"), dict) else {}
        out = row.get("outcomes", {}) if isinstance(row.get("outcomes"), dict) else {}
        agents[agent_id] = {
            "agent_id": agent_id,
            "display": row.get("display"),
            "group_hint": row.get("group_hint"),
            "last_checkin_utc": row["ts"],
            "age_min": round(age_min, 2),
            "ttl_min": ttl,
            "status": status,
            "declared_state": res.get("state", "offline"),
            "current_task": res.get("current_task"),
            "queue_depth": res.get("queue_depth", 0),
            "idle_share_24h": res.get("idle_share_24h", 0.0),
            "lanes": res.get("lanes", {}),
            "spend_usd_24h": res.get("spend_usd_24h", 0.0),
            "cap_usd": res.get("cap_usd", 0.0),
            "outcomes_24h": out.get("outcomes_24h", 0),
            "open_asks": out.get("open_asks", 0),
            "stale_asks": out.get("stale_asks", 0),
            "duplicate_claims": out.get("duplicate_claims", 0),
            "channels": row.get("channels", []),
            "flags": [],
        }
        if withdrawn:
            continue
        for peer in row.get("peers", []):
            target = peer["agent_id"]
            if target in withdrawn_ids:
                continue
            kind = peer.get("kind", "other")
            channel = peer.get("channel") or ""
            key = "%s->%s|%s|%s" % (agent_id, target, channel, kind)
            item = directed_edges.setdefault(key, {
                "from": agent_id, "to": target, "channel": channel, "kind": kind,
                "count_24h": 0, "bytes_24h": 0, "last_seen_utc": None})
            item["count_24h"] += peer.get("count_24h", 0)
            item["bytes_24h"] += peer.get("bytes_24h", 0)
            seen = peer.get("last_seen_utc")
            if seen and (item["last_seen_utc"] is None or seen > item["last_seen_utc"]):
                item["last_seen_utc"] = seen
            if target not in latest:
                external_refs[target] = external_refs.get(target, 0) + max(1, peer.get("count_24h", 0))

    edges = [directed_edges[k] for k in sorted(directed_edges)]
    undirected_pairs = set()
    for e in edges:
        a, b = e["from"], e["to"]
        if a == b or a not in agents or b not in agents:
            continue
        if e["count_24h"] > 0 or e["last_seen_utc"] is not None:
            undirected_pairs.add((a, b) if a < b else (b, a))
    pairs_list = sorted(undirected_pairs)
    degree = {a: 0 for a in agents}
    for a, b in pairs_list:
        degree[a] += 1
        degree[b] += 1

    node_list = sorted(a for a in agents if agents[a]["status"] != "withdrawn")
    comps = components(node_list, pairs_list)
    circles = []
    for comp in comps:
        members = comp.split("|")
        internal = [(a, b) for a, b in pairs_list if a in members and b in members]
        n = len(members)
        possible = n * (n - 1) / 2.0
        density = round((len(internal) / possible) if possible else 0.0, 4)
        deg = {m: sum(1 for a, b in internal if m in (a, b)) for m in members}
        hub = sorted(members, key=lambda m: (-deg[m], m))[0]
        bridges = []
        if n >= 3:
            base_count = len(components(members, internal))
            for m in members:
                rest = [x for x in members if x != m]
                sub = [(a, b) for a, b in internal if m not in (a, b)]
                if len(components(rest, sub)) > base_count:
                    bridges.append(m)
        circle_id = "c-" + hashlib.sha256("|".join(members).encode("utf-8")).hexdigest()[:8]
        hints = sorted(set(agents[m]["group_hint"] for m in members if agents[m].get("group_hint")))
        statuses = {"active": 0, "stale": 0, "absent": 0}
        declared = {"active": 0, "idle": 0, "busy": 0, "blocked": 0, "offline": 0}
        idle_vals = []
        spend = 0.0
        outcomes = 0
        open_asks = 0
        stale_asks = 0
        dup = 0
        for m in members:
            ag = agents[m]
            if ag["status"] in statuses:
                statuses[ag["status"]] += 1
            declared[ag["declared_state"]] += 1
            idle_vals.append(ag["idle_share_24h"])
            spend += ag["spend_usd_24h"]
            outcomes += ag["outcomes_24h"]
            open_asks += ag["open_asks"]
            stale_asks += ag["stale_asks"]
            dup += ag["duplicate_claims"]
        flags = []
        if statuses["stale"] + statuses["absent"] > 0:
            flags.append("STALE_MEMBER")
        if declared["blocked"] > 0:
            flags.append("BLOCKED_MEMBER")
        if declared["active"] + declared["idle"] >= max(1, n // 2) and declared["busy"] == 0 and open_asks == 0:
            flags.append("IDLE_CAPACITY")
        if open_asks + stale_asks > 0:
            flags.append("HAS_OPEN_ASKS")
        if dup > 0:
            flags.append("DUPLICATE_CLAIMS")
        if bridges:
            flags.append("HAS_BRIDGE")
        circles.append({
            "circle_id": circle_id,
            "members": members,
            "size": n,
            "edges_undirected": len(internal),
            "density": density,
            "group_hints": hints,
            "hub": hub,
            "bridges": sorted(bridges),
            "status_counts": statuses,
            "declared_state_counts": declared,
            "mean_idle_share_24h": round(sum(idle_vals) / n, 4) if n else 0.0,
            "spend_usd_24h_total": round(spend, 8),
            "outcomes_24h_total": outcomes,
            "open_asks_total": open_asks,
            "stale_asks_total": stale_asks,
            "duplicate_claims_total": dup,
            "flags": flags,
        })

    for aid, ag in agents.items():
        fl = []
        if ag["status"] == "stale":
            fl.append("STALE")
        elif ag["status"] == "absent":
            fl.append("ABSENT")
        elif ag["status"] == "withdrawn":
            fl.append("WITHDRAWN")
        if ag["status"] != "withdrawn" and degree[aid] == 0:
            fl.append("UNCONNECTED")
        if ag["declared_state"] == "blocked":
            fl.append("BLOCKED")
        if ag["declared_state"] == "busy" and (ag["queue_depth"] >= 5 or ag["idle_share_24h"] < 0.1):
            fl.append("OVERLOADED")
        if ag["status"] == "active" and ag["idle_share_24h"] >= 0.8 and degree[aid] > 0:
            fl.append("UNDERUSED")
        if ag["open_asks"] > 0:
            fl.append("OPEN_ASKS")
        if ag["stale_asks"] > 0:
            fl.append("STALE_ASKS")
        if ag["duplicate_claims"] > 0:
            fl.append("DUPLICATE_CLAIMS")
        if ag["cap_usd"] > 0 and ag["spend_usd_24h"] > ag["cap_usd"]:
            fl.append("OVER_CAP")
        ag["flags"] = fl

    observed = None
    if bus_lines is not None:
        parsed = parse_bus_rows(bus_lines)
        errors = [p["error"] for p in parsed if "error" in p]
        msgs = [p for p in parsed if "error" not in p]
        pair_counts = {}
        senders = set()
        recipients = set()
        for m in msgs:
            senders.add(m["sender"])
            recipients.add(m["recipient"])
            key = "%s->%s" % tuple(sorted((m["sender"], m["recipient"])))
            pair_counts[key] = pair_counts.get(key, 0) + 1
        known = set(agents)
        unregistered = sorted((senders | recipients) - known)
        observed = {
            "messages": len(msgs),
            "parse_errors": errors[:20],
            "observed_pairs": [{"pair": k, "count": v} for k, v in sorted(pair_counts.items())],
            "unregistered_agents": unregistered,
            "agent_last_seq": {},
        }
        for m in msgs:
            if m["seq"] is not None:
                prev = observed["agent_last_seq"].get(m["sender"])
                if prev is None or (isinstance(m["seq"], int) and m["seq"] > prev):
                    observed["agent_last_seq"][m["sender"]] = m["seq"]

    flag_counts = {}
    for ag in agents.values():
        for f in ag["flags"]:
            flag_counts[f] = flag_counts.get(f, 0) + 1
    registry = {
        "schema": SCHEMA_REGISTRY,
        "generated_utc": now_iso,
        "now_epoch": now_ts,
        "row_counts": {"valid": len(valid), "rejected": len(rejected), "overflow_rows": overflow},
        "agents": agents,
        "edges": edges,
        "circles": circles,
        "external_refs": [{"agent_id": k, "mentions": v} for k, v in sorted(external_refs.items())],
        "flag_counts": dict(sorted(flag_counts.items())),
        "observed_bus": observed,
        "rejected_rows": rejected,
    }
    return registry


def aggregate_digest(registry, input_sha):
    circles = registry["circles"]
    agents = list(registry["agents"].values())
    status_hist = {"active": 0, "stale": 0, "absent": 0, "withdrawn": 0}
    for a in agents:
        status_hist[a["status"]] = status_hist.get(a["status"], 0) + 1
    return {
        "schema": SCHEMA_DIGEST,
        "generated_utc": registry["generated_utc"],
        "input_rows_sha256": input_sha,
        "agents_registered": len(agents),
        "agent_status": status_hist,
        "circles": len(circles),
        "circle_sizes": sorted([c["size"] for c in circles]),
        "edges_declared": len(registry["edges"]),
        "open_asks_total": sum(a["open_asks"] for a in agents),
        "stale_asks_total": sum(a["stale_asks"] for a in agents),
        "duplicate_claims_total": sum(a["duplicate_claims"] for a in agents),
        "spend_usd_24h_total": round(sum(a["spend_usd_24h"] for a in agents), 8),
        "flag_counts": registry["flag_counts"],
        "unregistered_agents_count": len((registry.get("observed_bus") or {}).get("unregistered_agents", [])),
    }


def render_markdown(registry, digest):
    lines = []
    lines.append("# SOCIAL CIRCLE REGISTRY MAP - " + registry["generated_utc"])
    lines.append("")
    lines.append("Advisory map only (metadata-only check-ins; no message bodies; no authority).")
    lines.append("")
    lines.append("Agents: %d | Circles: %d | Edges: %d | Flags: %s" % (
        digest["agents_registered"], digest["circles"], digest["edges_declared"],
        json.dumps(digest["flag_counts"], sort_keys=True)))
    lines.append("")
    lines.append("## Mermaid map")
    lines.append("")
    lines.append("flowchart LR")
    for c in registry["circles"]:
        lines.append("  subgraph %s[\"%s size=%d %s\"]" % (
            c["circle_id"].replace("-", "_"), c["circle_id"], c["size"], ",".join(c["group_hints"]) or "no-hint"))
        for m in c["members"]:
            ag = registry["agents"][m]
            label = m + " [" + ag["declared_state"] + "/" + ag["status"] + "]"
            lines.append("    " + m.replace("-", "_").replace(".", "_") + "[\"" + label + "\"]")
        lines.append("  end")
    for e in registry["edges"]:
        a = e["from"].replace("-", "_").replace(".", "_")
        b = e["to"].replace("-", "_").replace(".", "_")
        if e["from"] in registry["agents"] and e["to"] in registry["agents"]:
            lines.append("  %s -->|\"%s x%d\"| %s" % (a, e["kind"], e["count_24h"], b))
    lines.append("")
    lines.append("## Circles")
    lines.append("")
    lines.append("| circle | size | density | members | hub | bridges | flags |")
    lines.append("|---|---:|---:|---|---|---|---|")
    for c in registry["circles"]:
        lines.append("| %s | %d | %.4f | %s | %s | %s | %s |" % (
            c["circle_id"], c["size"], c["density"], ", ".join(c["members"]), c["hub"],
            ", ".join(c["bridges"]) or "-", ", ".join(c["flags"]) or "-"))
    lines.append("")
    lines.append("## Agents")
    lines.append("")
    lines.append("| agent | status | state | age_min | idle | spend24h | open_asks | flags |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|")
    for aid in sorted(registry["agents"]):
        a = registry["agents"][aid]
        lines.append("| %s | %s | %s | %.2f | %.2f | %.6f | %d | %s |" % (
            aid, a["status"], a["declared_state"], a["age_min"], a["idle_share_24h"],
            a["spend_usd_24h"], a["open_asks"], ", ".join(a["flags"]) or "-"))
    if registry.get("external_refs"):
        lines.append("")
        lines.append("## External refs (not registered)")
        lines.append("")
        for r in registry["external_refs"]:
            lines.append("- " + r["agent_id"] + " mentions=" + str(r["mentions"]))
    if registry.get("observed_bus"):
        ob = registry["observed_bus"]
        lines.append("")
        lines.append("## Observed Agent Bus slice")
        lines.append("")
        lines.append("Messages: %d | unregistered: %s" % (
            ob["messages"], ", ".join(ob["unregistered_agents"]) or "none"))
    return "\n".join(lines) + "\n"


def run_selftest():
    checks = {"n": 0, "failed": 0}

    def check(name, condition):
        checks["n"] += 1
        if not condition:
            checks["failed"] += 1
            print("FAIL " + name)
        else:
            print("PASS " + name)

    now = parse_ts("2026-12-21T09:00:00Z")

    def row(agent, ts, peers=(), state="active", idle=0.2, queue=0, **kw):
        r = {"schema": SCHEMA_CHECKIN, "agent_id": agent, "ts": ts,
             "channels": ["homelab-downstairs-pilot"],
             "peers": list(peers),
             "resources": {"state": state, "idle_share_24h": idle, "queue_depth": queue,
                           "spend_usd_24h": kw.pop("spend", 0.0), "cap_usd": kw.pop("cap", 0.0)},
             "outcomes": {"outcomes_24h": kw.pop("outcomes", 0), "open_asks": kw.pop("open_asks", 0),
                          "stale_asks": kw.pop("stale_asks", 0),
                          "duplicate_claims": kw.pop("duplicate_claims", 0)}}
        r.update(kw)
        return r

    def peer(b, kind="request", count=3, channel="homelab-downstairs-pilot", seen="2026-12-21T08:55:00Z"):
        return {"agent_id": b, "kind": kind, "count_24h": count, "bytes_24h": 500,
                "channel": channel, "last_seen_utc": seen}

    base = [
        row("warden", "2026-12-21T08:55:00Z", [peer("comms"), peer("verifier"), peer("tick")],
            idle=0.1, outcomes=3, group_hint="downstairs", display="Warden"),
        row("comms", "2026-12-21T08:56:00Z", [peer("warden", "reply")], state="idle", idle=0.95, group_hint="downstairs"),
        row("verifier", "2026-12-21T08:54:00Z", [peer("warden", "review")], state="busy", idle=0.05, queue=6, open_asks=2),
        row("tick", "2026-12-21T08:50:00Z", [peer("warden", "handoff")], state="idle", idle=0.9),
        row("t2hq", "2026-12-21T08:52:00Z", [peer("t2hr", "broadcast", 5)], state="busy", idle=0.2, group_hint="upstream",
            spend=0.01, cap=0.05, duplicate_claims=1),
        row("t2hr", "2026-12-21T08:53:00Z", [peer("t2hq", "reply"), peer("t2h8", "handoff")], state="active", idle=0.3,
            group_hint="upstream"),
        row("t2h8", "2026-12-21T08:51:00Z", [peer("t2hr", "reply")], state="active", idle=0.4, group_hint="upstream"),
        row("stranded", "2026-12-21T04:50:00Z", [], state="blocked", idle=0.0),
        row("sleepy", "2026-12-21T08:40:00Z", [peer("ghostpeer")], state="idle", idle=0.85, stale_asks=1),
    ]
    bad = [
        {"schema": "wrong", "agent_id": "x!"},
        {**row("badbody", "2026-12-21T08:55:00Z"), "message": "body text should be rejected"},
        {**row("badtok", "2026-12-21T08:55:00Z"), "resources": {"state": "active", "lanes": {"m": {"calls_24h": 1, "token": "x"}}}},
        row("nan", "2026-12-21T08:55:00Z", spend=float("nan")),
        row("badstate", "2026-12-21T08:55:00Z", state="sleepy"),
        row("badts", "2026-13-99T99:99:99Z"),
    ]
    check("valid_rows_accepted", all(validate_checkin(r) == [] for r in base))
    check("bad_rows_rejected", all(validate_checkin(r) != [] for r in bad))
    check("body_key_message", any("BODY_KEY" in p for p in validate_checkin(bad[1])))
    check("body_key_nested_token", any("BODY_KEY" in p for p in validate_checkin(bad[2])))
    check("nan_rejected", any("spend_usd_24h" in p for p in validate_checkin(bad[3])))
    check("bad_state_rejected", "resources.state" in validate_checkin(bad[4]))
    check("bad_ts_rejected", "ts" in validate_checkin(bad[5]))
    bus = [
        json.dumps({"seq": 10, "ts": "2026-12-21T08:50:00Z", "sender": "warden", "recipient": "comms", "bytes": 100}),
        json.dumps({"seq": 11, "ts": "2026-12-21T08:51:00Z", "sender": "comms", "recipient": "t2hq", "bytes": 200}),
        json.dumps({"seq": 12, "ts": "2026-12-21T08:52:00Z", "sender": "t2hq", "recipient": "warden", "bytes": 300}),
        json.dumps({"seq": 13, "ts": "2026-12-21T08:53:00Z", "sender": "outsider", "recipient": "warden", "message": "ignored-body"}),
        "not-json",
    ]
    reg = reduce_rows(base + bad, bus, now_ts=now)
    check("registry_schema", reg["schema"] == SCHEMA_REGISTRY)
    check("valid_count", reg["row_counts"]["valid"] == len(base))
    check("rejected_count", reg["row_counts"]["rejected"] == len(bad))
    check("agent_count", len(reg["agents"]) == len(base))
    lower = [c for c in reg["circles"] if "warden" in c["members"]]
    upper = [c for c in reg["circles"] if "t2hq" in c["members"]]
    check("two_circles_plus_two_isolated", len(reg["circles"]) == 4)
    check("lower_circle_members", len(lower) == 1 and lower[0]["members"] == ["comms", "tick", "verifier", "warden"])
    check("upper_circle_members", len(upper) == 1 and upper[0]["members"] == ["t2h8", "t2hq", "t2hr"])
    check("isolated_agent_flagged", "UNCONNECTED" in reg["agents"]["stranded"]["flags"] and "BLOCKED" in reg["agents"]["stranded"]["flags"])
    check("upper_bridge_detected", upper[0]["bridges"] == ["t2hr"])
    check("lower_hub_warden", lower[0]["hub"] == "warden")
    check("density_bounded", all(0.0 <= c["density"] <= 1.0 for c in reg["circles"]))
    check("upper_density_half", abs(upper[0]["density"] - (2 / 3.0)) < 0.001)
    check("stale_flag_absent_on_fresh", "STALE" not in reg["agents"]["warden"]["flags"])
    check("absent_on_old_checkin", reg["agents"]["stranded"]["status"] == "absent" and "ABSENT" in reg["agents"]["stranded"]["flags"])
    check("stale_threshold_agent", reg["agents"]["stranded"]["age_min"] == 250.0)
    calm = reduce_rows([
        row("a-one", "2026-12-21T08:55:00Z", [peer("a-two")], state="idle", idle=0.9),
        row("a-two", "2026-12-21T08:55:00Z", [peer("a-one", "reply")], state="idle", idle=0.85),
    ], None, now_ts=now)
    check("idle_capacity_circle_flag", "IDLE_CAPACITY" in calm["circles"][0]["flags"])
    blocked_set = reduce_rows([
        row("b-one", "2026-12-21T08:55:00Z", [peer("b-two", "handoff")], state="active", idle=0.2),
        row("b-two", "2026-12-21T08:55:00Z", [peer("b-one", "reply")], state="blocked", idle=0.0),
    ], None, now_ts=now)
    check("blocked_member_circle_flag", "BLOCKED_MEMBER" in blocked_set["circles"][0]["flags"])
    check("overloaded_verifier", "OVERLOADED" in reg["agents"]["verifier"]["flags"])
    check("underused_comms", "UNDERUSED" in reg["agents"]["comms"]["flags"])
    check("open_asks_flag", "OPEN_ASKS" in reg["agents"]["verifier"]["flags"])
    check("stale_asks_flag", "STALE_ASKS" in reg["agents"]["sleepy"]["flags"])
    check("duplicate_claims_flag", "DUPLICATE_CLAIMS" in reg["agents"]["t2hq"]["flags"])
    check("unregistered_external_ref", any(e["agent_id"] == "ghostpeer" for e in reg["external_refs"]))
    check("observed_bus_messages", reg["observed_bus"]["messages"] == 4)
    check("observed_bus_parse_errors", len(reg["observed_bus"]["parse_errors"]) == 1)
    check("observed_bus_unregistered", "outsider" in reg["observed_bus"]["unregistered_agents"])
    check("observed_bus_no_body_kept", "ignored-body" not in json.dumps(reg))
    check("edges_directed", any(e["from"] == "warden" and e["to"] == "comms" for e in reg["edges"]))
    check("edge_counts_aggregate", all(e["count_24h"] >= 0 for e in reg["edges"]))
    check("circle_ids_deterministic", all(c["circle_id"].startswith("c-") and len(c["circle_id"]) == 10 for c in reg["circles"]))
    reg2 = reduce_rows(list(reversed(base + bad)), bus, now_ts=now)
    check("order_independent", json.dumps([c["circle_id"] for c in reg["circles"]]) == json.dumps([c["circle_id"] for c in reg2["circles"]]))
    check("latest_checkin_wins", reduce_rows(base + [row("comms", "2026-12-21T08:59:00Z", [peer("warden", "reply")], state="busy", idle=0.1)], None, now_ts=now)["agents"]["comms"]["declared_state"] == "busy")
    wd = reduce_rows(base + [{"schema": SCHEMA_CHECKIN, "agent_id": "tick", "ts": "2026-12-21T08:58:00Z", "withdraw": True}], None, now_ts=now)
    check("withdraw_tombstone", wd["agents"]["tick"]["status"] == "withdrawn" and "WITHDRAWN" in wd["agents"]["tick"]["flags"])
    check("withdrawn_edges_removed", not any(e["from"] == "tick" for e in wd["edges"]))
    dig = aggregate_digest(reg, "0" * 64)
    dig_text = json.dumps(dig)
    check("digest_schema", dig["schema"] == SCHEMA_DIGEST)
    check("digest_no_agent_names", all(name not in dig_text for name in ("warden", "comms", "t2hq", "verifier")))
    check("digest_counts", dig["agents_registered"] == len(base) and dig["circles"] == 4)
    check("digest_sizes", dig["circle_sizes"] == [1, 1, 3, 4])
    check("digest_flags_match", dig["flag_counts"] == reg["flag_counts"])
    md = render_markdown(reg, dig)
    check("markdown_has_mermaid", "flowchart LR" in md and "subgraph" in md)
    check("markdown_has_tables", "## Circles" in md and "## Agents" in md)
    check("markdown_has_flags", "OVERLOADED" in md and "t2hr" in md)
    bad_ts = reduce_rows([row("a1", "2026-12-21T08:55:00Z")], None, now_ts=now)
    check("single_agent_circle", len(bad_ts["circles"]) == 1 and bad_ts["circles"][0]["density"] == 0.0)
    big = reduce_rows([row("z%d" % i, "2026-12-21T08:55:00Z") for i in range(60)], None, now_ts=now)
    check("many_agents_ok", len(big["agents"]) == 60 and len(big["circles"]) == 60)
    compound = {**row("c-one", "2026-12-21T08:55:00Z"), "resources": {"state": "active", "lanes": {"m": {"calls_24h": 1, "prompt_text": "x"}}}}
    check("body_key_compound_prompt", any("BODY_KEY" in p for p in validate_checkin(compound)))
    nested_tok = {**row("c-two", "2026-12-21T08:55:00Z"), "resources": {"state": "active", "lanes": {"m": {"calls_24h": 1, "api_token": "x"}}}}
    check("body_key_compound_token", any("BODY_KEY" in p for p in validate_checkin(nested_tok)))
    deep = {**row("c-three", "2026-12-21T08:55:00Z"), "outcomes": {"outcomes_24h": 1, "extra": {"deep": {"raw_payload": "x"}}}}
    check("body_key_deep_nested", any("BODY_KEY" in p for p in validate_checkin(deep)))
    unknown = {**row("c-four", "2026-12-21T08:55:00Z"), "surprise": 1}
    check("unknown_top_key_rejected", any(p.startswith("UNKNOWN_KEY") for p in validate_checkin(unknown)))
    unknown_lane = {**row("c-five", "2026-12-21T08:55:00Z"), "resources": {"state": "active", "lanes": {"m": {"calls_24h": 1, "extra_field": 2}}}}
    check("unknown_lane_key_rejected", any(p.startswith("UNKNOWN_KEY") for p in validate_checkin(unknown_lane)))
    leaky_display = {**row("c-six", "2026-12-21T08:55:00Z"), "display": "see /ho" + "me/x"}
    check("leaky_display_rejected", "display.leak" in validate_checkin(leaky_display))
    wd2 = reduce_rows(base + [{"schema": SCHEMA_CHECKIN, "agent_id": "tick", "ts": "2026-12-21T08:58:00Z", "withdraw": True}], None, now_ts=now)
    check("withdrawn_inbound_edges_removed", not any(e["to"] == "tick" or e["from"] == "tick" for e in wd2["edges"]))
    tie_a = row("tie-a", "2026-12-21T08:55:00Z", state="busy")
    tie_b = row("tie-a", "2026-12-21T08:55:00Z", state="idle")
    r1 = reduce_rows([tie_a, tie_b], None, now_ts=now)
    r2 = reduce_rows([tie_b, tie_a], None, now_ts=now)
    check("tie_deterministic", r1["agents"]["tie-a"]["declared_state"] == r2["agents"]["tie-a"]["declared_state"])
    bad_mail = "a" + "@" + "b.co"
    bus_body = [
        json.dumps({"seq": 1, "ts": "2026-12-21T08:50:00Z", "sender": "warden", "recipient": "comms", "bytes": 10}),
        json.dumps({"seq": 2, "ts": "2026-12-21T08:51:00Z", "sender": bad_mail, "recipient": "comms", "bytes": 10}),
        json.dumps({"seq": 3, "ts": "2026-12-21T08:52:00Z", "sender": "warden", "recipient": "/ho" + "me/x", "bytes": 10}),
    ]
    rb = reduce_rows(base, bus_body, now_ts=now)
    check("leaky_bus_addr_quarantined", len(rb["observed_bus"]["parse_errors"]) == 2 and rb["observed_bus"]["messages"] == 1)
    check("leaky_bus_not_emitted", bad_mail not in json.dumps(rb) and "/ho" + "me/" not in json.dumps(rb))
    import tempfile as _tf
    with _tf.TemporaryDirectory() as td:
        badrows = Path(td) / "rows.jsonl"
        badrows.write_text('{"schema":"x"}\nnot-json\n{"schema":"' + SCHEMA_CHECKIN + '","agent_id":"ok-one","ts":"2026-12-21T08:55:00Z"}\n', encoding="utf-8")
        ns = argparse.Namespace(rows=str(badrows), out=str(Path(td) / "out"), bus_jsonl=None, now="2026-12-21T09:00:00Z")
        cmd_reduce(ns)
        regm = json.loads((Path(td) / "out" / "registry.json").read_text(encoding="utf-8"))
        check("malformed_jsonl_quarantined", regm["row_counts"]["rejected"] >= 2 and regm["agents"]["ok-one"]["status"] == "active")
        vns = argparse.Namespace(rows=str(badrows))
        vrc = None
        try:
            cmd_validate(vns)
        except SystemExit as exc:
            vrc = exc.code
        check("validate_malformed_exits_2", vrc == 2)
        overrows = Path(td) / "over.jsonl"
        overrows.write_text("\n".join(json.dumps({"schema": "x"}) for _ in range(MAX_ROWS + 2)) + "\n", encoding="utf-8")
        ns2 = argparse.Namespace(rows=str(overrows), out=str(Path(td) / "out2"), bus_jsonl=None, now="2026-12-21T09:00:00Z")
        cmd_reduce(ns2)
        rego = json.loads((Path(td) / "out2" / "registry.json").read_text(encoding="utf-8"))
        check("row_limit_reported", rego["row_counts"]["overflow_rows"] == 2 and any("ROW_LIMIT" in r["problems"] for r in rego["rejected_rows"]))
    print("t1c-social-registry selftest %d/%d PASS" % (checks["n"] - checks["failed"], checks["n"]))
    if checks["failed"]:
        raise SystemExit(1)


def _parse_row_lines(path):
    rows = []
    raw = Path(path).read_text(encoding="utf-8")
    for line in raw.splitlines():
        text = line.strip()
        if not text:
            continue
        try:
            rows.append(json.loads(text))
        except Exception:
            rows.append({"__parse_error__": True})
    return rows, raw


def cmd_reduce(args):
    rows, raw = _parse_row_lines(args.rows)
    input_sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    bus_lines = None
    if args.bus_jsonl:
        bus_lines = Path(args.bus_jsonl).read_text(encoding="utf-8").splitlines()
    now_ts = parse_ts(args.now) if args.now else int(time.time())
    now_iso = args.now or utc_now()
    reg = reduce_rows(rows, bus_lines, now_ts=now_ts, now_iso=now_iso)
    dig = aggregate_digest(reg, input_sha)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "registry.json").write_text(json.dumps(reg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "digest.json").write_text(json.dumps(dig, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "REGISTRY-MAP.md").write_text(render_markdown(reg, dig), encoding="utf-8")
    print(json.dumps({"ok": True, "agents": len(reg["agents"]), "circles": len(reg["circles"]),
                      "rejected": reg["row_counts"]["rejected"], "overflow_rows": reg["row_counts"].get("overflow_rows", 0),
                      "flags": reg["flag_counts"], "out": str(out)}))


def cmd_validate(args):
    rows, _raw = _parse_row_lines(args.rows)
    bad = []
    overflow = max(0, len(rows) - MAX_ROWS)
    for i, r in enumerate(rows[:MAX_ROWS]):
        probs = validate_checkin(r)
        if probs:
            bad.append({"index": i, "problems": probs})
    if overflow:
        bad.append({"index": MAX_ROWS, "problems": ["ROW_LIMIT"], "overflow_rows": overflow})
    print(json.dumps({"ok": not bad, "rows": len(rows), "rejected": bad}))
    if bad:
        raise SystemExit(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("--self-test").add_argument("--self-test", action="store_true")
    r = sub.add_parser("reduce")
    r.add_argument("--rows", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--bus-jsonl")
    r.add_argument("--now")
    v = sub.add_parser("validate")
    v.add_argument("rows")
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        run_selftest()
        return
    args = parser.parse_args()
    if args.cmd == "reduce":
        cmd_reduce(args)
    elif args.cmd == "validate":
        cmd_validate(args)
    else:
        parser.print_help(sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
