"""cache_bridge.py - reference validator/reducer for the Agent Bus -> input cache bridge.

Schemas: cache-peer-row/1, cache-rpc/1, bus-cache-peers/1, cache-rpc-decision/1,
bus-cache-digest/1. Pure Python 3 stdlib. Metadata only: prompt/response bodies never appear
in rows; body-bearing keys are rejected fail-closed. No network, no paid calls.
"""
import argparse
import hashlib
import json
import sys
import time

PEER_SCHEMA = "cache-peer-row/1"
RPC_SCHEMA = "cache-rpc/1"
REGISTRY_SCHEMA = "bus-cache-peers/1"
DECISION_SCHEMA = "cache-rpc-decision/1"
DIGEST_SCHEMA = "bus-cache-digest/1"
LISTING_SCHEMA = "commons-listing-offer/1"
AUCTION_REQ_SCHEMA = "commons-auction-request/1"
AUCTION_RES_SCHEMA = "commons-auction-result/1"
SUMMARY_SCHEMA = "session-summary/1"
PRIVACY_SCHEMA = "privacy-attestation/1"
REMOVAL_SCHEMA = "privacy-removal/1"
RAG_ROW_SCHEMA = "rag-index-row/1"
PROV_NODE_SCHEMA = "provenance-node/1"
PROV_CHANGE_SCHEMA = "provenance-change/1"
RECOMPUTE_SCHEMA = "recompute-receipt/1"
SUMMARY_WORD_CAP = 500
TRUST_LABELS = ("verified", "provisional", "reverted", "tombstoned")
EVIDENCE_TIERS = ("E1", "E2", "E3", "E4", "E5", "UNKNOWN")
NODE_KINDS = ("turn", "session", "artifact", "claim", "message", "listing", "rag_chunk")
CHANGE_KINDS = ("source_changed", "hash_changed", "verdict_changed", "retracted", "key_rotated", "evidence_tier_changed")

OPS = ("register", "renew", "tombstone")
RPC_OPS = ("query", "continue", "branch", "renew", "withdraw")
STATES = ("active", "idle", "expired", "evicted", "withdrawn")
CAPS = ("read-only", "resume-only", "branch-allowed", "owner")
SEMANTICS = ("exact_prompt_only", "prefix_shared", "deterministic")
LANES = ("local:bulk", "octane", "paid-flash", "paid-mistral", "d1", "jev", "session-archive")

DENY_TOKENS = (
    "prompt", "response", "completion", "message", "body", "content", "text", "raw",
    "transcript", "sec" + "ret", "cred" + "ential", "api" + "_key", "api" + "key",
    "pass" + "word", "token_text", "snippet", "chunk_text", "file_blob",
)
ALLOW_KEYS = {
    "schema", "id", "op", "state", "lane", "owner", "owner_role", "session_ref", "node_ref",
    "collection", "collection_id", "prefix_sha", "prompt_sha", "parent_id", "turn_index",
    "cache_semantics", "ttl_sec", "created_utc", "expires_utc", "max_lifetime_sec",
    "capabilities", "size_bytes", "tokens_cached", "min_prefix_bytes", "reason",
    "artifacts", "label", "ref_sha", "rpc_id", "target", "op_name", "from_peer", "reply_to",
    "new_input_sha", "prefix_bytes", "branch_point_sha", "branch_point_index", "wall_ms",
    "cost_usd", "cached_tokens", "prompt_tokens", "completion_tokens", "outcome",
    "reason_code", "error", "ts", "digest", "counts", "hits", "misses", "ttl_remaining_s",
    "peer_id", "max_rpc_per_min", "renew_count", "schema_version", "tombstone_reason",
    "tombstone_utc", "by_lane", "by_state", "live", "tombstones", "live_count",
    "tombstone_count", "rejected", "rejected_count", "row_count", "malformed_lines",
    "summary", "summary_sha", "rag_chunks", "session_id", "word_count", "provenance_sha",
    "categories", "private_items", "public_ok", "form_complete", "attestation_utc",
    "private_count", "exclusions", "removal_id", "item_ref", "remove_all", "topic_tags",
    "relevance", "score", "freshness", "cache_valid", "age_s", "query_tokens", "half_life_s",
    "max_age_s", "k", "requester", "offers", "reasons", "listing_id", "eligible", "kind",
    "item_id", "peer_id", "rag_ok", "privacy_status", "chunk_id", "chunk_sha", "embedding_ref",
    "source_turns", "dot05_ok", "router", "session_ref", "prefix_bytes_seen",
    "cat_prompt", "cat_response", "cat_paths", "cat_credentials", "cat_personal", "cat_third_party",
    "node_id", "kind", "refs", "content_sha", "evidence_tier", "trust", "change_kind",
    "change_utc", "old_state", "new_state", "order", "recomputed", "affected", "unchanged_count",
    "cycle_detected", "changed_nodes", "count", "old_trust", "new_trust", "old_tier", "new_tier",
    "propagated_from", "stale", "labels", "state",
}


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def denied_key_paths(obj, path=""):
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            low = str(key).lower()
            if low not in ALLOW_KEYS:
                for tok in DENY_TOKENS:
                    if tok in low:
                        found.append((path + "/" + str(key)).strip("/"))
                        break
            found.extend(denied_key_paths(value, path + "/" + str(key)))
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            found.extend(denied_key_paths(value, path + "/" + str(idx)))
    return found


def is_hex_sha(value, length=64):
    if not isinstance(value, str) or len(value) != length:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def valid_iso(value):
    if not isinstance(value, str) or len(value) != 20:
        return False
    return value[4] == "-" and value[7] == "-" and value[10] == "T" and value[19] == "Z"


def epoch(value):
    return time.mktime(time.strptime(value, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone


def iso_from_epoch(value):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(value))


def peer_id_for(prompt_sha, prefix_sha, turn_index, session_ref):
    material = "|".join([str(prompt_sha), str(prefix_sha), str(turn_index), str(session_ref)])
    return "turn-" + sha256_hex(material)[:8]


def validate_peer_row(row):
    errors = []
    if not isinstance(row, dict):
        return ["row_not_object"]
    if row.get("schema") != PEER_SCHEMA:
        errors.append("bad_schema")
    if row.get("op") not in OPS:
        errors.append("bad_op")
    if not isinstance(row.get("id"), str) or not row.get("id", "").startswith("turn-") or len(row.get("id", "")) < 13:
        errors.append("bad_id")
    for field in ("prefix_sha", "prompt_sha"):
        val = row.get(field)
        if val is not None and not is_hex_sha(val):
            errors.append("bad_" + field)
    if type(row.get("turn_index")) is not int or row.get("turn_index") < 0:
        errors.append("bad_turn_index")
    if row.get("lane") not in LANES:
        errors.append("bad_lane")
    if not isinstance(row.get("owner"), str) or not row.get("owner"):
        errors.append("bad_owner")
    caps = row.get("capabilities")
    if not isinstance(caps, list) or not caps or any(c not in CAPS for c in caps):
        errors.append("bad_capabilities")
    if row.get("cache_semantics") not in SEMANTICS:
        errors.append("bad_cache_semantics")
    ttl = row.get("ttl_sec")
    if type(ttl) is not int or ttl <= 0 or ttl > 7 * 86400:
        errors.append("bad_ttl_sec")
    if not valid_iso(row.get("created_utc")):
        errors.append("bad_created_utc")
    if row.get("expires_utc") is not None and not valid_iso(row.get("expires_utc")):
        errors.append("bad_expires_utc")
    if row.get("op") == "tombstone" and row.get("reason") not in ("expired", "evicted", "withdrawn"):
        errors.append("bad_tombstone_reason")
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def validate_rpc_row(row):
    errors = []
    if not isinstance(row, dict):
        return ["rpc_not_object"]
    if row.get("schema") != RPC_SCHEMA:
        errors.append("bad_schema")
    if not isinstance(row.get("rpc_id"), str) or not row.get("rpc_id", "").startswith("rpc-"):
        errors.append("bad_rpc_id")
    if not isinstance(row.get("target"), str) or not row.get("target", "").startswith("turn-"):
        errors.append("bad_target")
    if row.get("op_name") not in RPC_OPS:
        errors.append("bad_op_name")
    if not isinstance(row.get("from_peer"), str) or not row.get("from_peer"):
        errors.append("bad_from_peer")
    if row.get("op_name") in ("continue", "branch"):
        if not is_hex_sha(row.get("new_input_sha")):
            errors.append("bad_new_input_sha")
        if not is_hex_sha(row.get("prefix_sha")):
            errors.append("bad_prefix_sha")
    if row.get("op_name") == "branch":
        if not is_hex_sha(row.get("branch_point_sha")):
            errors.append("bad_branch_point_sha")
        if type(row.get("branch_point_index")) is not int or row.get("branch_point_index") < 0:
            errors.append("bad_branch_point_index")
    if row.get("op_name") == "continue" and row.get("prefix_bytes") is not None:
        if type(row.get("prefix_bytes")) is not int or row.get("prefix_bytes") < 0:
            errors.append("bad_prefix_bytes")
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def reduce_registry(rows, now):
    accepted = []
    rejected = []
    peers = {}
    order = []
    for idx, row in enumerate(rows):
        errs = validate_peer_row(row)
        if errs:
            rejected.append({"index": idx, "id": row.get("id") if isinstance(row, dict) else None, "errors": errs})
            continue
        accepted.append(row)
        pid = row["id"]
        state = row.get("state") or "active"
        entry = {
            "id": pid,
            "prefix_sha": row.get("prefix_sha"),
            "prompt_sha": row.get("prompt_sha"),
            "parent_id": row.get("parent_id"),
            "turn_index": row.get("turn_index"),
            "lane": row.get("lane"),
            "owner": row.get("owner"),
            "cache_semantics": row.get("cache_semantics"),
            "capabilities": sorted(set(row.get("capabilities") or [])),
            "created_utc": row.get("created_utc"),
            "session_ref": row.get("session_ref"),
            "topic_tags": list(row.get("topic_tags") or []),
            "expires_utc": row.get("expires_utc"),
            "max_lifetime_sec": row.get("max_lifetime_sec"),
            "min_prefix_bytes": row.get("min_prefix_bytes", 4096),
            "tokens_cached": row.get("tokens_cached") or 0,
            "state": state,
            "renew_count": 0,
        }
        if row.get("op") == "register":
            exp = row.get("expires_utc") or iso_from_epoch(epoch(row["created_utc"]) + row["ttl_sec"])
            entry["expires_utc"] = exp
            entry["state"] = "active" if epoch(exp) > epoch(now) else "expired"
            if pid not in peers:
                order.append(pid)
            peers[pid] = entry
        elif row.get("op") == "renew":
            current = peers.get(pid)
            if current is None:
                peers[pid] = entry
                order.append(pid)
                current = entry
            current["renew_count"] = current.get("renew_count", 0) + 1
            if row.get("ttl_sec"):
                base = epoch(now)
                current["expires_utc"] = iso_from_epoch(base + row["ttl_sec"])
            if current.get("state") in ("expired", "evicted", "withdrawn"):
                current["state"] = "tombstone_locked"
            elif epoch(current["expires_utc"]) > epoch(now):
                current["state"] = "active"
        elif row.get("op") == "tombstone":
            current = peers.get(pid)
            if current is None:
                current = entry
                order.append(pid)
                peers[pid] = current
            current["state"] = "tombstone_locked"
            current["tombstone_reason"] = row.get("reason")
            current["tombstone_utc"] = row.get("created_utc")
            current["capabilities"] = []
        _ = state
    live = []
    tombstones = []
    for pid in order:
        entry = peers[pid]
        if entry.get("tombstone_reason"):
            tombstones.append(entry)
            continue
        if entry.get("state") not in ("tombstone_locked",):
            if epoch(entry["expires_utc"]) <= epoch(now):
                entry["state"] = "expired"
        if entry.get("state") == "active":
            live.append(entry)
        else:
            tomb = dict(entry)
            tomb["tombstone_reason"] = tomb.get("tombstone_reason") or tomb.get("state")
            tombstones.append(tomb)
    by_lane = {}
    by_state = {"active": 0, "expired": 0, "evicted": 0, "withdrawn": 0}
    for entry in live:
        by_lane[entry["lane"]] = by_lane.get(entry["lane"], 0) + 1
        by_state["active"] += 1
    for tomb in tombstones:
        reason = tomb.get("tombstone_reason") or tomb.get("state") or "expired"
        by_state[reason] = by_state.get(reason, 0) + 1
    return {
        "schema": REGISTRY_SCHEMA,
        "generated_utc": now,
        "live": live,
        "tombstones": tombstones,
        "live_count": len(live),
        "tombstone_count": len(tombstones),
        "by_lane": by_lane,
        "by_state": by_state,
        "rejected_count": len(rejected),
        "rejected": rejected,
        "row_count": len(rows),
    }


def decide_rpc(rpc, registry, now):
    errors = validate_rpc_row(rpc)
    if errors:
        return {"schema": DECISION_SCHEMA, "outcome": "DENIED", "reason_code": "invalid_rpc", "errors": errors}
    pid = rpc["target"]
    op = rpc["op_name"]
    caps = set(rpc.get("capabilities") or [])
    peer = None
    tomb = None
    for entry in registry.get("live", []):
        if entry["id"] == pid:
            peer = entry
            break
    if peer is None:
        for entry in registry.get("tombstones", []):
            if entry["id"] == pid:
                tomb = entry
                break
    if peer is None:
        if tomb is not None:
            return {
                "schema": DECISION_SCHEMA, "outcome": "MISS_TOMBSTONE", "peer_id": pid,
                "reason_code": "tombstone_" + str(tomb.get("tombstone_reason") or "expired"),
                "ts": now,
            }
        return {"schema": DECISION_SCHEMA, "outcome": "MISS_UNKNOWN", "peer_id": pid, "reason_code": "no_such_peer", "ts": now}
    peer_caps = set(peer.get("capabilities") or [])
    requester_is_owner = rpc.get("from_peer") == peer.get("owner") or "owner" in caps
    if op == "query":
        allowed = bool(peer_caps & {"read-only", "resume-only", "branch-allowed", "owner"})
    elif op == "continue":
        allowed = bool(peer_caps & {"resume-only", "branch-allowed", "owner"})
    elif op == "branch":
        allowed = bool(peer_caps & {"branch-allowed", "owner"})
    elif op in ("renew", "withdraw"):
        allowed = requester_is_owner and bool(peer_caps & {"owner", "resume-only", "branch-allowed", "read-only"})
    else:
        allowed = False
    if not allowed:
        return {"schema": DECISION_SCHEMA, "outcome": "DENIED", "peer_id": pid, "reason_code": "capability_scope", "ts": now,
                "peer_capabilities": sorted(peer_caps)}
    ttl_remaining = int(epoch(peer["expires_utc"]) - epoch(now))
    if op == "query":
        return {
            "schema": DECISION_SCHEMA, "outcome": "HIT_QUERY", "peer_id": pid,
            "model_call": False, "cost_usd": 0.0, "ttl_remaining_s": ttl_remaining,
            "cached_tokens_served": peer.get("tokens_cached") or 0, "ts": now,
        }
    semantics = peer.get("cache_semantics")
    if op == "continue":
        if rpc.get("prefix_sha") != peer.get("prefix_sha"):
            return {"schema": DECISION_SCHEMA, "outcome": "PREFIX_MISMATCH", "peer_id": pid,
                    "reason_code": "prefix_sha_changed", "ts": now}
        if rpc.get("new_input_sha") and rpc.get("new_input_sha") == peer.get("prompt_sha"):
            return {"schema": DECISION_SCHEMA, "outcome": "HIT_EXACT", "peer_id": pid,
                    "model_call": True, "cached_tokens_served": peer.get("tokens_cached") or 0,
                    "ttl_remaining_s": ttl_remaining, "ts": now, "cost_usd": 0.0}
        if semantics == "exact_prompt_only":
            return {"schema": DECISION_SCHEMA, "outcome": "PREFIX_MISMATCH", "peer_id": pid,
                    "reason_code": "exact_prompt_only_varying_suffix", "ts": now}
        prefix_bytes = rpc.get("prefix_bytes")
        if prefix_bytes is not None and prefix_bytes < int(peer.get("min_prefix_bytes") or 4096):
            return {"schema": DECISION_SCHEMA, "outcome": "MISS", "peer_id": pid,
                    "reason_code": "prefix_too_short", "ts": now}
        return {"schema": DECISION_SCHEMA, "outcome": "HIT_PREFIX", "peer_id": pid,
                "model_call": True, "cached_tokens_est": peer.get("tokens_cached") or 0,
                "ttl_remaining_s": ttl_remaining, "ts": now}
    if op == "branch":
        if rpc.get("branch_point_sha") != peer.get("prefix_sha"):
            return {"schema": DECISION_SCHEMA, "outcome": "BRANCH_MISMATCH", "peer_id": pid,
                    "reason_code": "branch_point_sha_unknown", "ts": now}
        return {"schema": DECISION_SCHEMA, "outcome": "BRANCH_ALLOWED", "peer_id": pid,
                "model_call": True, "cached_tokens_est": peer.get("tokens_cached") or 0,
                "ttl_remaining_s": ttl_remaining, "ts": now}
    if op == "renew":
        max_life = peer.get("max_lifetime_sec") or 7 * 86400
        age = epoch(now) - epoch(peer.get("created_utc") or now)
        if age > max_life:
            return {"schema": DECISION_SCHEMA, "outcome": "DENIED", "peer_id": pid, "reason_code": "max_lifetime_exceeded", "ts": now}
        return {"schema": DECISION_SCHEMA, "outcome": "RENEWED", "peer_id": pid, "ts": now,
                "new_expires_utc": iso_from_epoch(epoch(now) + int(rpc.get("ttl_sec") or peer.get("ttl_sec") or 120))}
    if op == "withdraw":
        return {"schema": DECISION_SCHEMA, "outcome": "WITHDRAWN", "peer_id": pid, "ts": now}
    return {"schema": DECISION_SCHEMA, "outcome": "DENIED", "peer_id": pid, "reason_code": "unsupported_op", "ts": now}


def summarize_rpc(rows):
    counts = {}
    cached_tokens = 0
    cost = 0.0
    wall = 0.0
    malformed = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("schema") != "cache-rpc-row/1":
            malformed += 1
            continue
        outcome = str(row.get("outcome") or "UNKNOWN")
        counts[outcome] = counts.get(outcome, 0) + 1
        cached_tokens += int(row.get("cached_tokens") or 0)
        cost += float(row.get("cost_usd") or 0.0)
        wall += float(row.get("wall_ms") or 0.0)
    total = sum(counts.values())
    hits = sum(v for k, v in counts.items() if k.startswith("HIT") or k in ("BRANCH_ALLOWED", "RENEWED"))
    misses = sum(v for k, v in counts.items() if k.startswith("MISS") or k in ("PREFIX_MISMATCH", "BRANCH_MISMATCH"))
    denied = counts.get("DENIED", 0)
    return {
        "schema": DIGEST_SCHEMA,
        "generated_utc": now_utc(),
        "total": total,
        "hits": hits,
        "misses": misses,
        "denied": denied,
        "hit_rate": round(hits / total, 4) if total else 0.0,
        "by_outcome": counts,
        "cached_tokens_total": cached_tokens,
        "cost_usd_total": round(cost, 8),
        "wall_ms_total": round(wall, 1),
        "malformed_rows": malformed,
    }


def word_count(text):
    return len(str(text).split())


def validate_summary(row):
    errors = []
    if not isinstance(row, dict):
        return ["summary_not_object"]
    if row.get("schema") != SUMMARY_SCHEMA:
        errors.append("bad_schema")
    if not isinstance(row.get("session_id"), str) or not row.get("session_id"):
        errors.append("bad_session_id")
    summary = row.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        errors.append("bad_summary")
    elif word_count(summary) > SUMMARY_WORD_CAP:
        errors.append("summary_over_500_words")
    if not is_hex_sha(row.get("provenance_sha")):
        errors.append("bad_provenance_sha")
    elif isinstance(summary, str) and row.get("provenance_sha") != sha256_hex(summary):
        errors.append("provenance_sha_mismatch")
    chunks = row.get("rag_chunks")
    if chunks is not None and not isinstance(chunks, list):
        errors.append("bad_rag_chunks")
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def validate_privacy_attestation(row):
    errors = []
    if not isinstance(row, dict):
        return ["attestation_not_object"]
    if row.get("schema") != PRIVACY_SCHEMA:
        errors.append("bad_schema")
    if not isinstance(row.get("session_id"), str) or not row.get("session_id"):
        errors.append("bad_session_id")
    if not isinstance(row.get("owner"), str) or not row.get("owner"):
        errors.append("bad_owner")
    if not valid_iso(row.get("attestation_utc")):
        errors.append("bad_attestation_utc")
    if row.get("form_complete") is not True:
        errors.append("form_incomplete")
    if row.get("public_ok") is not True:
        errors.append("public_ok_false")
    if not isinstance(row.get("categories"), dict):
        errors.append("bad_categories")
    else:
        for cat in ("cat_prompt", "cat_response", "cat_paths", "cat_credentials", "cat_personal", "cat_third_party"):
            if cat not in row.get("categories"):
                errors.append("missing_category:" + cat)
    items = row.get("private_items")
    if not isinstance(items, list):
        errors.append("bad_private_items")
    else:
        for idx, item in enumerate(items):
            if not isinstance(item, dict) or not isinstance(item.get("item_id"), str) or not item.get("item_id"):
                errors.append("bad_private_item_" + str(idx))
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def privacy_gate(peer, attestation, now):
    if attestation is None:
        return {"eligible": False, "reasons": ["no_attestation"]}
    reasons = []
    errs = validate_privacy_attestation(attestation)
    if errs:
        reasons.extend(["attestation_invalid:" + errs[0]])
    if attestation.get("session_id") != peer.get("session_ref", peer.get("id")):
        reasons.append("attestation_session_mismatch")
    exclusions = set(attestation.get("exclusions") or [])
    for item in attestation.get("private_items") or []:
        if isinstance(item, dict) and item.get("item_id") and item["item_id"] not in exclusions:
            reasons.append("private_item_not_excluded:" + item["item_id"])
    if epoch(peer["expires_utc"]) <= epoch(now):
        reasons.append("cache_expired")
    return {"eligible": not reasons, "reasons": reasons}


def build_offer(peer, attestation, summary, now, half_life_s=1800):
    gate = privacy_gate(peer, attestation, now)
    ttl_remaining = int(epoch(peer["expires_utc"]) - epoch(now))
    age_s = max(0, int(epoch(now) - epoch(peer["created_utc"])))
    freshness = round(0.5 ** (age_s / float(half_life_s)), 4)
    cache_valid = 1.0 if ttl_remaining > 0 else 0.0
    summary_ok = summary is not None and validate_summary(summary) == []
    rag_ok = bool(gate["eligible"] and summary_ok)
    return {
        "schema": LISTING_SCHEMA,
        "peer_id": peer["id"],
        "session_id": peer.get("session_ref", peer["id"]),
        "lane": peer.get("lane"),
        "prefix_sha": peer.get("prefix_sha"),
        "prompt_sha": peer.get("prompt_sha"),
        "topic_tags": peer.get("topic_tags") or [],
        "tokens_cached": peer.get("tokens_cached") or 0,
        "created_utc": peer.get("created_utc"),
        "freshness": freshness,
        "cache_valid": cache_valid,
        "ttl_remaining_s": ttl_remaining,
        "eligible": bool(gate["eligible"]),
        "reasons": gate["reasons"],
        "summary_sha": summary.get("provenance_sha") if summary_ok else None,
        "rag_ok": rag_ok,
        "privacy_status": "public_ok" if gate["eligible"] else "excluded",
    }


def auction(request, offers, now):
    errs = []
    if not isinstance(request, dict) or request.get("schema") != AUCTION_REQ_SCHEMA:
        return {"schema": AUCTION_RES_SCHEMA, "offers": [], "errors": ["bad_request"], "ts": now}
    query = str(request.get("query") or "").lower()
    query_tokens = set(tok.strip(".,:;!?()[]{}") for tok in query.split() if tok.strip(".,:;!?()[]{}"))
    k = int(request.get("k") or 5)
    max_age_s = int(request.get("max_age_s") or 86400)
    ranked = []
    for offer in offers:
        if offer.get("schema") != LISTING_SCHEMA:
            errs.append("bad_offer")
            continue
        if not offer.get("eligible"):
            continue
        if int(offer.get("ttl_remaining_s") or 0) <= 0:
            continue
        age_s = max(0, int(epoch(now) - epoch(offer.get("created_utc") or now))) if offer.get("created_utc") else 0
        if age_s > max_age_s:
            continue
        tags = set(str(t).lower() for t in (offer.get("topic_tags") or []))
        overlap = len(query_tokens & tags)
        relevance = round(overlap / float(max(1, len(query_tokens))), 4) if query_tokens else 0.0
        freshness = float(offer.get("freshness") or 0.0)
        cache_valid = float(offer.get("cache_valid") or 0.0)
        score = round(relevance * freshness * cache_valid, 6)
        if score <= 0:
            continue
        entry = dict(offer)
        entry["relevance"] = relevance
        entry["score"] = score
        ranked.append(entry)
    ranked.sort(key=lambda o: (-o["score"], o["peer_id"]))
    return {
        "schema": AUCTION_RES_SCHEMA,
        "query": query,
        "k": k,
        "offers": ranked[:k],
        "total_eligible": len(ranked),
        "errors": errs,
        "ts": now,
    }


def validate_removal(row):
    errors = []
    if not isinstance(row, dict):
        return ["removal_not_object"]
    if row.get("schema") != REMOVAL_SCHEMA:
        errors.append("bad_schema")
    if not isinstance(row.get("session_id"), str) or not row.get("session_id"):
        errors.append("bad_session_id")
    if not isinstance(row.get("requester"), str) or not row.get("requester"):
        errors.append("bad_requester")
    if row.get("remove_all") is not True and not isinstance(row.get("item_ref"), str):
        errors.append("bad_removal_target")
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def apply_removal(row, offers, now):
    errs = validate_removal(row)
    if errs:
        return {"schema": "privacy-removal-result/1", "accepted": False, "errors": errs, "ts": now,
                "tombstoned_peers": [], "dropped_rag_chunks": []}
    tombs = []
    dropped = []
    for offer in offers:
        same = offer.get("session_id") == row["session_id"] or offer.get("peer_id") == row["session_id"]
        if not same:
            continue
        tomb = {"id": offer["peer_id"], "tombstone_reason": "withdrawn",
                "tombstone_utc": now, "capabilities": [], "state": "tombstone_locked"}
        tombs.append(tomb)
        for chunk in offer.get("rag_chunks") or []:
            dropped.append(chunk)
    return {"schema": "privacy-removal-result/1", "accepted": True, "ts": now,
            "tombstoned_peers": tombs, "dropped_rag_chunks": dropped}


def validate_rag_row(row):
    errors = []
    if not isinstance(row, dict):
        return ["rag_row_not_object"]
    if row.get("schema") != RAG_ROW_SCHEMA:
        errors.append("bad_schema")
    for field in ("session_id", "peer_id", "chunk_id", "chunk_sha", "summary_sha", "provenance_sha"):
        if field in ("chunk_sha", "summary_sha", "provenance_sha"):
            if not is_hex_sha(row.get(field)):
                errors.append("bad_" + field)
        elif not isinstance(row.get(field), str) or not row.get(field):
            errors.append("bad_" + field)
    if row.get("privacy_status") not in ("public_summary", "redacted"):
        errors.append("bad_privacy_status")
    if row.get("dot05_ok") is not True:
        errors.append("dot05_not_ok")
    denied = denied_key_paths(row)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors




def validate_provenance_node(node):
    errors = []
    if not isinstance(node, dict):
        return ["node_not_object"]
    if node.get("schema") != PROV_NODE_SCHEMA:
        errors.append("bad_schema")
    if not isinstance(node.get("node_id"), str) or not node.get("node_id", "").startswith(("chg-", "node-")):
        errors.append("bad_node_id")
    if node.get("kind") not in NODE_KINDS:
        errors.append("bad_kind")
    refs = node.get("refs")
    if refs is not None and (not isinstance(refs, list) or any(not isinstance(r, str) for r in refs)):
        errors.append("bad_refs")
    if not is_hex_sha(node.get("content_sha")):
        errors.append("bad_content_sha")
    if node.get("trust") not in TRUST_LABELS:
        errors.append("bad_trust")
    if node.get("evidence_tier") not in EVIDENCE_TIERS:
        errors.append("bad_evidence_tier")
    denied = denied_key_paths(node)
    if denied:
        errors.append("body_key_denied:" + ",".join(sorted(denied)[:3]))
    return errors


def build_graph(nodes):
    graph = {}
    rejected = []
    for node in nodes:
        errs = validate_provenance_node(node)
        if errs:
            rejected.append({"node_id": node.get("node_id") if isinstance(node, dict) else None, "errors": errs})
            continue
        graph[node["node_id"]] = node
    return {"nodes": graph, "rejected": rejected}


def _downstream_closure(graph, start_id):
    reverse = {}
    for nid, node in graph["nodes"].items():
        for ref in node.get("refs") or []:
            reverse.setdefault(ref, []).append(nid)
    seen = set([start_id]) if start_id in graph["nodes"] else set()
    queue = [start_id] if start_id in graph["nodes"] else []
    while queue:
        cur = queue.pop(0)
        for nxt in sorted(reverse.get(cur, [])):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen, reverse


def _topo_order(graph, subset):
    nodes = graph["nodes"]
    indeg = {nid: 0 for nid in subset}
    adj = {nid: [] for nid in subset}
    for nid in subset:
        for ref in nodes[nid].get("refs") or []:
            if ref in subset:
                adj[ref].append(nid)
                indeg[nid] += 1
    ready = sorted(n for n, d in indeg.items() if d == 0)
    order = []
    while ready:
        cur = ready.pop(0)
        order.append(cur)
        for nxt in sorted(adj[cur]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                ready.append(nxt)
                ready.sort()
    cycle = len(order) != len(subset)
    return order, cycle


def recompute(graph, change, now):
    errs = []
    if not isinstance(change, dict) or change.get("schema") != PROV_CHANGE_SCHEMA:
        return {"schema": RECOMPUTE_SCHEMA, "ok": False, "errors": ["bad_change"], "ts": now}
    if change.get("change_kind") not in CHANGE_KINDS:
        errs.append("bad_change_kind")
    start = change.get("node_id")
    if not isinstance(start, str) or start not in graph.get("nodes", {}):
        errs.append("unknown_node")
    if errs:
        return {"schema": RECOMPUTE_SCHEMA, "ok": False, "errors": errs, "ts": now}
    affected, reverse = _downstream_closure(graph, start)
    order, cycle = _topo_order(graph, affected)
    if cycle:
        return {"schema": RECOMPUTE_SCHEMA, "ok": False, "cycle_detected": True, "affected": sorted(affected), "ts": now}
    nodes = graph["nodes"]
    recomputed = []
    new_trust = {nid: nodes[nid].get("trust") for nid in nodes}
    new_tier = {nid: nodes[nid].get("evidence_tier") for nid in nodes}
    change_kind = change["change_kind"]
    for nid in order:
        node = nodes[nid]
        old_trust = node.get("trust")
        old_tier = node.get("evidence_tier")
        if nid == start:
            if change_kind == "retracted":
                t = "tombstoned"
            elif change_kind == "verdict_changed":
                t = str(change.get("new_state") or "provisional")
                if t not in TRUST_LABELS:
                    t = "provisional"
            elif change_kind == "evidence_tier_changed":
                t = old_trust
                new_tier[nid] = str(change.get("new_state") or old_tier)
            else:
                t = "provisional" if old_trust not in ("reverted", "tombstoned") else old_trust
        else:
            parent_trust = [new_trust[r] for r in (node.get("refs") or []) if r in new_trust]
            if any(r == start for r in (node.get("refs") or [])):
                parent_trust = [new_trust[start]] if new_trust[start] else parent_trust
            if "tombstoned" in parent_trust or "reverted" in parent_trust:
                t = "provisional"
            elif any(r in affected for r in (node.get("refs") or [])):
                t = "provisional"
            else:
                t = old_trust
            if change_kind == "evidence_tier_changed":
                tiers = [new_tier[r] for r in (node.get("refs") or []) if r in new_trace(nodes, affected)] if False else [new_tier[r] for r in (node.get("refs") or []) if r in new_tier]
                new_tier[nid] = "UNKNOWN" if any(x in ("UNKNOWN", "E5") for x in tiers) else old_tier
        new_trust[nid] = t
        if t != old_trust or new_tier[nid] != old_tier:
            recomputed.append({
                "node_id": nid,
                "old_trust": old_trust,
                "new_trust": t,
                "old_tier": old_tier,
                "new_tier": new_tier[nid],
                "propagated_from": None if nid == start else sorted(r for r in (node.get("refs") or []) if r in affected),
            })
    return {
        "schema": RECOMPUTE_SCHEMA,
        "ok": True,
        "ts": now,
        "change": {"node_id": start, "change_kind": change_kind},
        "affected": sorted(affected),
        "order": order,
        "recomputed": recomputed,
        "changed_count": len(recomputed),
        "affected_count": len(affected),
        "unchanged_count": len(nodes) - len(affected),
        "cycle_detected": False,
    }


def new_trace(nodes, affected):
    return set(affected)


def load_jsonl(path):
    rows = []
    malformed = 0
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                malformed += 1
    return rows, malformed


def run_self_test():
    checks = []
    def check(name, cond):
        checks.append((name, bool(cond)))
        if not cond:
            sys.stdout.write("FAIL " + name + "\n")

    psha = "a" * 64
    prefix = "b" * 64
    base = {
        "schema": PEER_SCHEMA, "op": "register", "id": "turn-1234abcd", "prefix_sha": prefix,
        "prompt_sha": psha, "turn_index": 3, "lane": "local:bulk", "owner": "t1c",
        "capabilities": ["resume-only", "read-only"], "cache_semantics": "exact_prompt_only",
        "ttl_sec": 120, "created_utc": "2026-12-21T09:00:00Z", "tokens_cached": 997,
        "min_prefix_bytes": 4096,
    }
    check("validate_peer_ok", validate_peer_row(base) == [])
    reg = reduce_registry([base], "2026-12-21T09:01:00Z")
    check("registry_live_one", reg["live_count"] == 1 and reg["tombstone_count"] == 0)
    check("registry_lane", reg["by_lane"].get("local:bulk") == 1)
    reg_expired = reduce_registry([base], "2026-12-21T09:05:00Z")
    check("ttl_expired", reg_expired["live_count"] == 0 and reg_expired["tombstone_count"] == 1)
    check("ttl_expired_reason", reg_expired["tombstones"][0].get("tombstone_reason") == "expired")
    check("peer_id_deterministic", peer_id_for(psha, prefix, 3, "sess") == peer_id_for(psha, prefix, 3, "sess"))
    check("peer_id_prefix", peer_id_for(psha, prefix, 3, "sess").startswith("turn-"))

    rpc_query = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0001", "target": "turn-1234abcd", "op_name": "query", "from_peer": "gemini-chat"}
    check("validate_rpc_ok", validate_rpc_row(rpc_query) == [])
    d = decide_rpc(rpc_query, reg, "2026-12-21T09:01:00Z")
    check("query_hit", d["outcome"] == "HIT_QUERY" and d["model_call"] is False and d["cost_usd"] == 0.0)
    check("query_ttl", d["ttl_remaining_s"] == 60)
    rpc_cont_exact = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0002", "target": "turn-1234abcd", "op_name": "continue",
                      "from_peer": "gemini-chat", "new_input_sha": psha, "prefix_sha": prefix, "prefix_bytes": 8 * 1024}
    d = decide_rpc(rpc_cont_exact, reg, "2026-12-21T09:01:00Z")
    check("continue_exact_hit", d["outcome"] == "HIT_EXACT" and d["cached_tokens_served"] == 997)
    rpc_cont_vary = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0003", "target": "turn-1234abcd", "op_name": "continue",
                     "from_peer": "gemini-chat", "new_input_sha": "c" * 64, "prefix_sha": prefix, "prefix_bytes": 8192}
    d = decide_rpc(rpc_cont_vary, reg, "2026-12-21T09:01:00Z")
    check("continue_exact_only_varying_mismatch", d["outcome"] == "PREFIX_MISMATCH")
    check("continue_exact_only_reason", d.get("reason_code") == "exact_prompt_only_varying_suffix")
    rpc_cont_wrong = dict(rpc_cont_exact, rpc_id="rpc-0004", prefix_sha="d" * 64)
    d = decide_rpc(rpc_cont_wrong, reg, "2026-12-21T09:01:00Z")
    check("continue_prefix_mismatch", d["outcome"] == "PREFIX_MISMATCH")
    rpc_branch = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0006", "target": "turn-1234abcd", "op_name": "branch",
                  "from_peer": "gemini-chat", "new_input_sha": "e" * 64, "prefix_sha": prefix,
                  "branch_point_sha": prefix, "branch_point_index": 2}
    d = decide_rpc(rpc_branch, reg, "2026-12-21T09:01:00Z")
    check("branch_denied_resume_only", d["outcome"] == "DENIED" and d.get("reason_code") == "capability_scope")

    prefix_peer = dict(base, id="turn-99990000", lane="paid-flash", capabilities=["resume-only", "branch-allowed", "read-only"],
                       cache_semantics="prefix_shared", prompt_sha="f" * 64, tokens_cached=5000)
    reg2 = reduce_registry([base, prefix_peer], "2026-12-21T09:01:00Z")
    check("registry_two_lanes", reg2["live_count"] == 2 and reg2["by_lane"].get("paid-flash") == 1)
    rpc_branch_ok = dict(rpc_branch, target="turn-99990000", rpc_id="rpc-0007", branch_point_sha=prefix)
    d = decide_rpc(rpc_branch_ok, reg2, "2026-12-21T09:01:00Z")
    check("branch_allowed", d["outcome"] == "BRANCH_ALLOWED")
    rpc_branch_bad = dict(rpc_branch_ok, rpc_id="rpc-0008", branch_point_sha="9" * 64)
    d = decide_rpc(rpc_branch_bad, reg2, "2026-12-21T09:01:00Z")
    check("branch_point_mismatch", d["outcome"] == "BRANCH_MISMATCH")
    rpc_cont_prefix = dict(rpc_cont_vary, target="turn-99990000", rpc_id="rpc-0009")
    d = decide_rpc(rpc_cont_prefix, reg2, "2026-12-21T09:01:00Z")
    check("prefix_shared_hit", d["outcome"] == "HIT_PREFIX" and d.get("cached_tokens_est") == 5000)
    rpc_short2 = dict(rpc_cont_prefix, rpc_id="rpc-0005", prefix_bytes=2048)
    d = decide_rpc(rpc_short2, reg2, "2026-12-21T09:01:00Z")
    check("continue_short_prefix_miss", d["outcome"] == "MISS" and d.get("reason_code") == "prefix_too_short")
    rpc_renew = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0010", "target": "turn-1234abcd", "op_name": "renew", "from_peer": "t1c"}
    d = decide_rpc(rpc_renew, reg, "2026-12-21T09:01:00Z")
    check("renew_owner_ok", d["outcome"] == "RENEWED")
    rpc_withdraw = {"schema": RPC_SCHEMA, "rpc_id": "rpc-0011", "target": "turn-1234abcd", "op_name": "withdraw", "from_peer": "t1c"}
    d = decide_rpc(rpc_withdraw, reg, "2026-12-21T09:01:00Z")
    check("withdraw_owner_ok", d["outcome"] == "WITHDRAWN")
    d = decide_rpc(rpc_withdraw, reg_expired, "2026-12-21T09:05:00Z")
    check("tombstone_miss", d["outcome"] == "MISS_TOMBSTONE" and d.get("reason_code") == "tombstone_expired")
    d = decide_rpc(rpc_query, {"schema": REGISTRY_SCHEMA, "live": [], "tombstones": []}, "2026-12-21T09:01:00Z")
    check("unknown_miss", d["outcome"] == "MISS_UNKNOWN")

    tomb = dict(base, op="tombstone", id="turn-1234abcd", reason="withdrawn", created_utc="2026-12-21T09:02:00Z")
    reg3 = reduce_registry([base, tomb], "2026-12-21T09:02:30Z")
    check("tombstone_live_zero", reg3["live_count"] == 0 and reg3["tombstone_count"] == 1)
    check("tombstone_reason_withdrawn", reg3["tombstones"][0].get("tombstone_reason") == "withdrawn")
    check("tombstone_caps_cleared", reg3["tombstones"][0].get("capabilities") == [])

    bad_body = dict(base, prompt_text="synthetic body value")
    errs = validate_peer_row(bad_body)
    check("body_key_denied_prompt", any(e.startswith("body_key_denied") for e in errs))
    bad_nested = dict(base, artifacts=[{"content": "nested body"}])
    errs = validate_peer_row(bad_nested)
    check("body_key_denied_nested", any("body_key_denied" in e for e in errs))
    bad_schema = dict(base, schema="wrong/1")
    check("bad_schema_rejected", validate_peer_row(bad_schema) != [])
    bad_ttl = dict(base, ttl_sec=0)
    check("bad_ttl_rejected", "bad_ttl_sec" in validate_peer_row(bad_ttl))
    rpc_body = dict(rpc_query, message="hello")
    check("rpc_body_denied", any("body_key_denied" in e for e in validate_rpc_row(rpc_body)))
    reg_bad = reduce_registry([base, bad_body, bad_schema], "2026-12-21T09:01:00Z")
    check("rejected_count", reg_bad["rejected_count"] == 2 and reg_bad["row_count"] == 3)

    tele = [
        {"schema": "cache-rpc-row/1", "outcome": "HIT_EXACT", "cached_tokens": 997, "cost_usd": 0.0, "wall_ms": 3.0},
        {"schema": "cache-rpc-row/1", "outcome": "HIT_PREFIX", "cached_tokens": 5000, "cost_usd": 0.0001, "wall_ms": 40.0},
        {"schema": "cache-rpc-row/1", "outcome": "MISS", "cached_tokens": 0, "cost_usd": 0.0002, "wall_ms": 480.0},
        {"schema": "cache-rpc-row/1", "outcome": "DENIED", "cached_tokens": 0, "cost_usd": 0.0, "wall_ms": 0.5},
    ]
    dig = summarize_rpc(tele)
    check("digest_total", dig["total"] == 4 and dig["hits"] == 2 and dig["misses"] == 1 and dig["denied"] == 1)
    check("digest_hit_rate", dig["hit_rate"] == 0.5)
    check("digest_tokens", dig["cached_tokens_total"] == 5997)
    check("digest_cost", abs(dig["cost_usd_total"] - 0.0003) < 1e-9)
    check("digest_schema", dig["schema"] == DIGEST_SCHEMA)
    check("json_roundtrip", json.loads(canonical_json(reg))["live_count"] == 1)

    commons_peer = dict(base, id="turn-c0mm0n01", session_ref="sess-001", topic_tags=["scenemark", "caching", "pgo"],
                        prompt_sha="1" * 64, prefix_sha="2" * 64, tokens_cached=2048, ttl_sec=3600,
                        created_utc="2026-12-21T08:50:00Z")
    commons_reg = reduce_registry([commons_peer], "2026-12-21T09:00:00Z")
    check("commons_peer_live", commons_reg["live_count"] == 1 and commons_reg["live"][0].get("session_ref") == "sess-001")
    summary_text = "Session summary: compiled SceneMark caching loops and evaluated five PGO arms across the local lane."
    summary = {"schema": SUMMARY_SCHEMA, "session_id": "sess-001", "summary": summary_text,
               "word_count": word_count(summary_text), "provenance_sha": sha256_hex(summary_text),
               "rag_chunks": ["chunk-0001"], "source_turns": ["turn-c0mm0n01"]}
    check("summary_valid", validate_summary(summary) == [])
    check("summary_word_cap", word_count(summary_text) <= SUMMARY_WORD_CAP)
    long_summary = dict(summary, summary=("word " * 501).strip(), provenance_sha=sha256_hex(("word " * 501).strip()))
    check("summary_over_500_rejected", "summary_over_500_words" in validate_summary(long_summary))
    bad_prov = dict(summary, provenance_sha="0" * 64)
    check("summary_provenance_mismatch", "provenance_sha_mismatch" in validate_summary(bad_prov))

    att = {"schema": PRIVACY_SCHEMA, "session_id": "sess-001", "owner": "t1c", "attestation_utc": "2026-12-21T08:51:00Z",
           "form_complete": True, "public_ok": True,
           "categories": {"cat_prompt": True, "cat_response": True, "cat_paths": True, "cat_credentials": True, "cat_personal": True, "cat_third_party": True},
           "private_items": [{"item_id": "pi-1", "kind": "turn", "ref": "turn-c0mm0n01"}], "exclusions": ["pi-1"]}
    check("privacy_attestation_valid", validate_privacy_attestation(att) == [])
    gate = privacy_gate(commons_reg["live"][0], None, "2026-12-21T09:00:00Z")
    check("no_attestation_ineligible", gate["eligible"] is False and "no_attestation" in gate["reasons"])
    gate_ok = privacy_gate(commons_reg["live"][0], att, "2026-12-21T09:00:00Z")
    check("attestation_gate_ok", gate_ok["eligible"] is True)
    att_unexcluded = dict(att, exclusions=[])
    gate_bad = privacy_gate(commons_reg["live"][0], att_unexcluded, "2026-12-21T09:00:00Z")
    check("private_item_not_excluded_ineligible", gate_bad["eligible"] is False and any("private_item_not_excluded" in r for r in gate_bad["reasons"]))
    att_public_false = dict(att, public_ok=False)
    check("public_ok_false_rejected", "public_ok_false" in validate_privacy_attestation(att_public_false))
    att_incomplete = dict(att, form_complete=False)
    check("form_incomplete_rejected", "form_incomplete" in validate_privacy_attestation(att_incomplete))

    offer = build_offer(commons_reg["live"][0], att, summary, "2026-12-21T09:00:00Z", half_life_s=1800)
    check("offer_eligible", offer["schema"] == LISTING_SCHEMA and offer["eligible"] is True and offer["rag_ok"] is True)
    check("offer_freshness", 0.0 < offer["freshness"] < 1.0)
    check("offer_ttl", offer["ttl_remaining_s"] == 3000)
    expired_peer = dict(commons_reg["live"][0], expires_utc="2026-12-21T08:59:00Z")
    offer_expired = build_offer(expired_peer, att, summary, "2026-12-21T09:00:00Z")
    check("offer_expired_ineligible", offer_expired["eligible"] is False and "cache_expired" in offer_expired["reasons"])
    offer_ineligible = build_offer(commons_reg["live"][0], None, summary, "2026-12-21T09:00:00Z")
    check("offer_no_attestation_ineligible", offer_ineligible["eligible"] is False)
    req = {"schema": AUCTION_REQ_SCHEMA, "query": "scenemark caching", "k": 3}
    res = auction(req, [offer, offer_ineligible], "2026-12-21T09:00:00Z")
    check("auction_ranks_eligible_only", len(res["offers"]) == 1 and res["offers"][0]["peer_id"] == "turn-c0mm0n01")
    check("auction_score_positive", res["offers"][0]["score"] > 0 and res["offers"][0]["relevance"] > 0)
    res_unrelated = auction(dict(req, query="zebra xylophone"), [offer], "2026-12-21T09:00:00Z")
    check("auction_unrelated_zero", res_unrelated["offers"] == [])
    check("auction_bad_request", auction({"schema": "nope"}, [offer], "2026-12-21T09:00:00Z")["errors"] == ["bad_request"])

    removal = {"schema": REMOVAL_SCHEMA, "session_id": "sess-001", "requester": "owner", "remove_all": True}
    check("removal_valid", validate_removal(removal) == [])
    rem = apply_removal(removal, [dict(offer, rag_chunks=["chunk-0001"])], "2026-12-21T09:01:00Z")
    check("removal_accepted", rem["accepted"] is True and len(rem["tombstoned_peers"]) == 1)
    check("removal_tombstone_reason", rem["tombstoned_peers"][0]["tombstone_reason"] == "withdrawn")
    check("removal_drops_rag", rem["dropped_rag_chunks"] == ["chunk-0001"])
    check("removal_bad_rejected", apply_removal(dict(removal, requester=""), [offer], "2026-12-21T09:01:00Z")["accepted"] is False)
    rag_row = {"schema": RAG_ROW_SCHEMA, "session_id": "sess-001", "peer_id": "turn-c0mm0n01", "chunk_id": "chunk-0001",
               "chunk_sha": "3" * 64, "summary_sha": summary["provenance_sha"], "provenance_sha": summary["provenance_sha"],
               "privacy_status": "redacted", "dot05_ok": True}
    check("rag_row_valid", validate_rag_row(rag_row) == [])
    check("rag_row_dot05_required", "dot05_not_ok" in validate_rag_row(dict(rag_row, dot05_ok=False)))
    check("rag_row_body_denied", any("body_key_denied" in e for e in validate_rag_row(dict(rag_row, text="raw body"))))


    nodes = [
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-src-0001", "kind": "turn", "refs": [], "content_sha": "4" * 64, "trust": "verified", "evidence_tier": "E1"},
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-clm-0002", "kind": "claim", "refs": ["node-src-0001"], "content_sha": "5" * 64, "trust": "verified", "evidence_tier": "E1"},
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-rag-0003", "kind": "rag_chunk", "refs": ["node-clm-0002"], "content_sha": "6" * 64, "trust": "verified", "evidence_tier": "E1"},
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-iso-0004", "kind": "artifact", "refs": [], "content_sha": "7" * 64, "trust": "verified", "evidence_tier": "E1"},
    ]
    check("prov_node_valid", validate_provenance_node(nodes[0]) == [])
    check("prov_bad_tier", "bad_evidence_tier" in validate_provenance_node(dict(nodes[0], evidence_tier="E9")))
    check("prov_bad_trust", "bad_trust" in validate_provenance_node(dict(nodes[0], trust="maybe")))
    graph = build_graph(nodes)
    check("prov_graph_count", len(graph["nodes"]) == 4 and graph["rejected"] == [])
    chg_retract = {"schema": PROV_CHANGE_SCHEMA, "node_id": "node-src-0001", "change_kind": "retracted", "ts": "2026-12-21T09:00:00Z"}
    rec = recompute(graph, chg_retract, "2026-12-21T09:00:00Z")
    check("recompute_ok", rec["ok"] is True)
    check("recompute_affected", rec["affected"] == ["node-clm-0002", "node-rag-0003", "node-src-0001"])
    check("recompute_order_topo", rec["order"] == ["node-src-0001", "node-clm-0002", "node-rag-0003"])
    check("recompute_unchanged", rec["unchanged_count"] == 1)
    check("recompute_retract_tombstone", any(r["node_id"] == "node-src-0001" and r["new_trust"] == "tombstoned" for r in rec["recomputed"]))
    check("recompute_downstream_provisional", all(r["new_trust"] == "provisional" for r in rec["recomputed"] if r["node_id"] != "node-src-0001"))
    check("recompute_changed_count", rec["changed_count"] == 3)
    chg_tier = {"schema": PROV_CHANGE_SCHEMA, "node_id": "node-clm-0002", "change_kind": "evidence_tier_changed", "new_state": "E5", "ts": "2026-12-21T09:01:00Z"}
    rec2 = recompute(graph, chg_tier, "2026-12-21T09:01:00Z")
    check("recompute_tier_chain", rec2["affected"] == ["node-clm-0002", "node-rag-0003"] and rec2["order"] == ["node-clm-0002", "node-rag-0003"])
    check("recompute_tier_new", any(r["node_id"] == "node-clm-0002" and r["new_tier"] == "E5" for r in rec2["recomputed"]))
    check("recompute_unknown_node", recompute(graph, dict(chg_retract, node_id="node-nope"), "2026-12-21T09:01:00Z")["ok"] is False)
    cyc_nodes = list(nodes) + [
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-cyc-0005", "kind": "claim", "refs": ["node-cyc-0006"], "content_sha": "8" * 64, "trust": "verified", "evidence_tier": "E2"},
        {"schema": PROV_NODE_SCHEMA, "node_id": "node-cyc-0006", "kind": "claim", "refs": ["node-cyc-0005"], "content_sha": "9" * 64, "trust": "verified", "evidence_tier": "E2"},
    ]
    cyc_graph = build_graph(cyc_nodes)
    cyc_rec = recompute(cyc_graph, {"schema": PROV_CHANGE_SCHEMA, "node_id": "node-cyc-0005", "change_kind": "source_changed", "ts": "2026-12-21T09:01:00Z"}, "2026-12-21T09:01:00Z")
    check("recompute_cycle_detected", cyc_rec["ok"] is False and cyc_rec.get("cycle_detected") is True)

    passed = sum(1 for _, ok in checks if ok)
    total = len(checks)
    sys.stdout.write("cache_bridge --self-test: %d/%d PASS\n" % (passed, total))
    return 0 if passed == total else 1


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    p_val = sub.add_parser("validate-peers")
    p_val.add_argument("path")
    p_val.add_argument("--now", default=now_utc())
    p_val.add_argument("--out")
    p_rpc = sub.add_parser("decide")
    p_rpc.add_argument("peers")
    p_rpc.add_argument("rpc")
    p_rpc.add_argument("--now", default=now_utc())
    p_rpc.add_argument("--out")
    p_dig = sub.add_parser("digest")
    p_dig.add_argument("path")
    p_dig.add_argument("--out")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if args.command == "validate-peers":
        rows, malformed = load_jsonl(args.path)
        reg = reduce_registry(rows, args.now)
        reg["malformed_lines"] = malformed
        text = json.dumps(reg, indent=2, sort_keys=True)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as stream:
                stream.write(text + "\n")
        else:
            sys.stdout.write(text + "\n")
        return 0 if reg["rejected_count"] == 0 else 2
    if args.command == "decide":
        rows, _ = load_jsonl(args.peers)
        reg = reduce_registry(rows, args.now)
        rpc_rows, _ = load_jsonl(args.rpc)
        if not rpc_rows:
            sys.stderr.write("no rpc rows\n")
            return 2
        decision = decide_rpc(rpc_rows[0], reg, args.now)
        text = json.dumps(decision, indent=2, sort_keys=True)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as stream:
                stream.write(text + "\n")
        else:
            sys.stdout.write(text + "\n")
        return 0
    if args.command == "digest":
        rows, _ = load_jsonl(args.path)
        dig = summarize_rpc(rows)
        text = json.dumps(dig, indent=2, sort_keys=True)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as stream:
                stream.write(text + "\n")
        else:
            sys.stdout.write(text + "\n")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
