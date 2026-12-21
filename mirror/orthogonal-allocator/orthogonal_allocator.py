"""orthogonal_allocator.py - orthogonal work allocator for forks and workers.

Assigns orthogonal work axes (lens x target x scope), enforces conflict-free path/pack
ownership, checks lease/overlap conflicts (with expired-lease reclaim), and computes
novelty/orthogonality penalties for rotation picks (Nudge Cycler order and Cached Session
Commons auction). Pure stdlib, deterministic, fail-closed.
"""
import argparse
import calendar
import hashlib
import json
import math
import re
import sys
import time

CLAIM_SCHEMA = "t1c-work-claim/1"
ASSIGN_SCHEMA = "t1c-orthogonal-assignment/1"
LEASE_SCHEMA = "t1c-lease-registry/1"
LEASE_CHECK_SCHEMA = "t1c-lease-check/1"
ROTATION_SCHEMA = "t1c-rotation-decision/1"
AXES_SCHEMA = "t1c-work-axes/1"
TIME_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
DEFAULT_POLICY = {
    "require_distinct_lens": True,
    "require_distinct_targets": True,
    "allow_partial": False,
    "reclaim_expired": True,
    "same_worker_lease_renew": True,
}


class AllocError(Exception):
    pass


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def parse_utc(text):
    if not isinstance(text, str) or not TIME_RE.match(text):
        raise AllocError("BAD_TIME: expected YYYY-MM-DDTHH:MM:SSZ")
    try:
        return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError as exc:
        raise AllocError("BAD_TIME: " + str(exc))


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def finite_num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def norm_path(path):
    if not isinstance(path, str):
        raise AllocError("BAD_PATH: must be string")
    raw = path.strip().replace("\\", "/")
    if not raw or raw == ".":
        raise AllocError("BAD_PATH: empty")
    parts = []
    for seg in raw.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            raise AllocError("BAD_PATH: parent segment rejected")
        parts.append(seg)
    if not parts:
        raise AllocError("BAD_PATH: empty after normalize")
    return "/".join(parts)


def norm_paths(items, allow_empty=True):
    if items is None:
        items = []
    if not isinstance(items, list):
        raise AllocError("BAD_PATHS: must be list")
    out = []
    seen = set()
    for item in items:
        p = norm_path(item)
        if p not in seen:
            seen.add(p)
            out.append(p)
    if not out and not allow_empty:
        raise AllocError("BAD_PATHS: at least one required")
    return sorted(out)


def paths_overlap(a, b):
    if a == b:
        return True
    return a.startswith(b + "/") or b.startswith(a + "/")


def any_path_overlap(list_a, list_b):
    for a in list_a:
        for b in list_b:
            if paths_overlap(a, b):
                return a + " <-> " + b
    return ""


def norm_ids(items, label, sort=True):
    if items is None:
        items = []
    if not isinstance(items, list):
        raise AllocError("BAD_" + label.upper() + ": must be list")
    out = []
    seen = set()
    for item in items:
        if not isinstance(item, str) or not item.strip():
            raise AllocError("BAD_" + label.upper() + ": empty id")
        key = item.strip()
        if key not in seen:
            seen.add(key)
            out.append(key)
    return sorted(out) if sort else out


def norm_string(value, label, allow_empty=False):
    if value is None and allow_empty:
        return ""
    if not isinstance(value, str) or not value.strip():
        raise AllocError("BAD_" + label.upper() + ": empty")
    return value.strip()


def validate_axes(axes):
    if not isinstance(axes, dict):
        raise AllocError("BAD_AXES: must be object")
    lenses = norm_ids(axes.get("lenses"), "lenses", sort=False)
    targets = norm_ids(axes.get("targets"), "targets", sort=False)
    scopes = norm_ids(axes.get("scopes"), "scopes", sort=False) if axes.get("scopes") is not None else []
    if not lenses:
        raise AllocError("BAD_AXES: lenses required")
    if not targets:
        raise AllocError("BAD_AXES: targets required")
    return {"schema": AXES_SCHEMA, "lenses": lenses, "targets": targets, "scopes": scopes}


def normalize_claim(raw):
    if not isinstance(raw, dict):
        raise AllocError("BAD_CLAIM: must be object")
    worker = norm_string(raw.get("worker"), "worker")
    if not ID_RE.match(worker):
        raise AllocError("BAD_CLAIM: worker id invalid")
    lens = norm_string(raw.get("lens"), "lens")
    target = norm_string(raw.get("target"), "target")
    scope = norm_string(raw.get("scope", "global"), "scope")
    paths = norm_paths(raw.get("exclusive_paths"))
    packs = norm_ids(raw.get("exclusive_packs"), "packs")
    value = raw.get("value", 1.0)
    if not finite_num(value):
        raise AllocError("BAD_CLAIM: value must be finite number")
    wall = raw.get("wall_sec", 0)
    if not finite_num(wall) or float(wall) < 0:
        raise AllocError("BAD_CLAIM: wall_sec must be non-negative finite number")
    return {
        "schema": CLAIM_SCHEMA,
        "worker": worker,
        "lens": lens,
        "target": target,
        "scope": scope,
        "exclusive_paths": paths,
        "exclusive_packs": packs,
        "value": float(value),
        "wall_sec": float(wall),
    }


def normalize_claims(raw_claims):
    if not isinstance(raw_claims, list) or not raw_claims:
        raise AllocError("BAD_CLAIMS: non-empty list required")
    claims = [normalize_claim(c) for c in raw_claims]
    seen = set()
    for c in claims:
        if c["worker"] in seen:
            raise AllocError("DUP_WORKER: " + c["worker"])
        seen.add(c["worker"])
    return claims


def normalize_lease(raw):
    if not isinstance(raw, dict):
        raise AllocError("BAD_LEASE: must be object")
    worker = norm_string(raw.get("worker"), "worker")
    if not ID_RE.match(worker):
        raise AllocError("BAD_LEASE: worker id invalid")
    paths = norm_paths(raw.get("paths"))
    packs = norm_ids(raw.get("packs"), "packs")
    if not paths and not packs:
        raise AllocError("BAD_LEASE: paths or packs required")
    acquired = raw.get("acquired_utc")
    expires = raw.get("expires_utc")
    parse_utc(acquired)
    exp_s = parse_utc(expires)
    if exp_s <= parse_utc(acquired):
        raise AllocError("BAD_LEASE: expires_utc must be after acquired_utc")
    state = raw.get("state", "active")
    if state not in ("active", "released", "revoked"):
        raise AllocError("BAD_LEASE: state invalid")
    return {
        "worker": worker,
        "paths": paths,
        "packs": packs,
        "acquired_utc": acquired,
        "expires_utc": expires,
        "state": state,
    }


def normalize_leases(raw_leases):
    if raw_leases is None:
        return []
    if not isinstance(raw_leases, list):
        raise AllocError("BAD_LEASES: must be list")
    return [normalize_lease(x) for x in raw_leases]


def lease_status(lease, now_epoch):
    exp = parse_utc(lease["expires_utc"])
    if lease["state"] != "active":
        return "inactive"
    if exp <= now_epoch:
        return "expired"
    return "active"


def check_leases(leases_in, claims_in=None, now=None, policy=None):
    pol = dict(DEFAULT_POLICY)
    if policy:
        pol.update(policy)
    now_epoch = parse_utc(now) if now else int(time.time())
    leases = normalize_leases(leases_in)
    claims = normalize_claims(claims_in) if claims_in else []
    rows = []
    for lease in leases:
        rows.append({"worker": lease["worker"], "status": lease_status(lease, now_epoch),
                     "expires_utc": lease["expires_utc"], "paths": lease["paths"], "packs": lease["packs"]})
    conflicts = []
    active = [l for l in leases if lease_status(l, now_epoch) == "active"]
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            a, b = active[i], active[j]
            if a["worker"] == b["worker"] and pol.get("same_worker_lease_renew", True):
                continue
            ov = any_path_overlap(a["paths"], b["paths"])
            if not ov:
                shared = set(a["packs"]) & set(b["packs"])
                ov = ("pack:" + sorted(shared)[0]) if shared else ""
            if ov:
                conflicts.append({"kind": "LEASE_OVERLAP", "workers": [a["worker"], b["worker"]], "detail": ov})
    claim_rows = []
    for claim in claims:
        blocked = None
        for lease in active:
            if lease["worker"] == claim["worker"] and pol.get("same_worker_lease_renew", True):
                continue
            ov = any_path_overlap(claim["exclusive_paths"], lease["paths"])
            if not ov:
                shared = set(claim["exclusive_packs"]) & set(lease["packs"])
                ov = ("pack:" + sorted(shared)[0]) if shared else ""
            if ov:
                blocked = {"worker": claim["worker"], "reason": "LEASE_HELD", "holder": lease["worker"], "detail": ov}
                break
        if blocked:
            conflicts.append({"kind": "LEASE_HELD", "workers": [claim["worker"], blocked["holder"]], "detail": blocked["detail"]})
        claim_rows.append({"worker": claim["worker"], "ok": blocked is None, "blocked": blocked})
    status_counts = {"active": 0, "expired": 0, "inactive": 0, "reclaimable_expired": 0}
    for row in rows:
        status_counts[row["status"]] += 1
    if pol.get("reclaim_expired", True):
        status_counts["reclaimable_expired"] = status_counts["expired"]
    result = {
        "schema": LEASE_CHECK_SCHEMA,
        "now_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_epoch)),
        "leases": rows,
        "claims": claim_rows,
        "conflicts": conflicts,
        "ok": len(conflicts) == 0,
        "counts": status_counts,
    }
    return result


def claim_ownership_overlaps(claims):
    conflicts = []
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            a, b = claims[i], claims[j]
            ov = any_path_overlap(a["exclusive_paths"], b["exclusive_paths"])
            kind = "PATH_OVERLAP"
            if not ov:
                shared = set(a["exclusive_packs"]) & set(b["exclusive_packs"])
                if shared:
                    ov = "pack:" + sorted(shared)[0]
                    kind = "PACK_OVERLAP"
            if ov:
                conflicts.append({"kind": kind, "workers": [a["worker"], b["worker"]], "detail": ov})
    return conflicts


def pairwise_orthogonality(assigned):
    pairs = []
    for i in range(len(assigned)):
        for j in range(i + 1, len(assigned)):
            a, b = assigned[i], assigned[j]
            shared_lens = a["lens"] == b["lens"]
            shared_target = a["target"] == b["target"]
            shared_scope = a["scope"] == b["scope"]
            ov = any_path_overlap(a["exclusive_paths"], b["exclusive_paths"])
            if not ov:
                shared = set(a["exclusive_packs"]) & set(b["exclusive_packs"])
                ov = ("pack:" + sorted(shared)[0]) if shared else ""
            orth = (not shared_lens) and (not shared_target) and (not ov)
            pairs.append({
                "workers": [a["worker"], b["worker"]],
                "same_lens": shared_lens,
                "same_target": shared_target,
                "same_scope": shared_scope,
                "ownership_overlap": ov,
                "orthogonal": orth,
            })
    return pairs


def allocate(claims_in, axes_in, policy=None, leases_in=None, now=None):
    pol = dict(DEFAULT_POLICY)
    if policy:
        pol.update(policy)
    axes = validate_axes(axes_in)
    claims = normalize_claims(claims_in)
    for c in claims:
        if c["lens"] not in axes["lenses"]:
            raise AllocError("UNKNOWN_LENS: " + c["lens"])
        if c["target"] not in axes["targets"]:
            raise AllocError("UNKNOWN_TARGET: " + c["target"])
        if axes["scopes"] and c["scope"] not in axes["scopes"]:
            raise AllocError("UNKNOWN_SCOPE: " + c["scope"])
    now_epoch = parse_utc(now) if now else int(time.time())
    lease_rows = normalize_leases(leases_in)
    active_leases = [l for l in lease_rows if lease_status(l, now_epoch) == "active"]
    ownership_conflicts = claim_ownership_overlaps(claims)
    ordered = sorted(claims, key=lambda c: (-c["value"], c["worker"]))
    assigned = []
    blocked = []
    used_lenses = set()
    used_targets = set()
    for claim in ordered:
        reason = ""
        detail = ""
        ov = ""
        for other in assigned:
            ov = any_path_overlap(claim["exclusive_paths"], other["exclusive_paths"])
            if not ov:
                shared = set(claim["exclusive_packs"]) & set(other["exclusive_packs"])
                ov = ("pack:" + sorted(shared)[0]) if shared else ""
            if ov:
                reason = "OWNERSHIP_CONFLICT"
                detail = "conflicts with " + other["worker"] + ": " + ov
                break
        if not reason:
            for lease in active_leases:
                if lease["worker"] == claim["worker"] and pol.get("same_worker_lease_renew", True):
                    continue
                ov = any_path_overlap(claim["exclusive_paths"], lease["paths"])
                if not ov:
                    shared = set(claim["exclusive_packs"]) & set(lease["packs"])
                    ov = ("pack:" + sorted(shared)[0]) if shared else ""
                if ov:
                    reason = "LEASE_HELD"
                    detail = "held by " + lease["worker"] + ": " + ov
                    break
        if reason:
            blocked.append({"worker": claim["worker"], "reason": reason, "detail": detail})
            continue
        lens = claim["lens"]
        target = claim["target"]
        lens_ok = (lens not in used_lenses) or not pol.get("require_distinct_lens", True)
        target_ok = (target not in used_targets) or not pol.get("require_distinct_targets", True)
        reassigned = False
        if not (lens_ok and target_ok):
            free_lenses = [x for x in axes["lenses"] if x not in used_lenses]
            free_targets = [x for x in axes["targets"] if x not in used_targets]
            lens_ok = (lens not in used_lenses) or not pol.get("require_distinct_lens", True)
            target_ok = (target not in used_targets) or not pol.get("require_distinct_targets", True)
            want_lens = lens if lens not in used_lenses or not pol.get("require_distinct_lens", True) else None
            want_target = target if target not in used_targets or not pol.get("require_distinct_targets", True) else None
            if want_lens is None and free_lenses:
                want_lens = free_lenses[0]
            if want_target is None and free_targets:
                want_target = free_targets[0]
            if want_lens is None or want_target is None:
                if pol.get("allow_partial", False):
                    want_lens = want_lens or lens
                    want_target = want_target or target
                else:
                    blocked.append({"worker": claim["worker"], "reason": "NO_ORTHOGONAL_SLOT",
                                    "detail": "no free orthogonal (lens,target) slot remains"})
                    continue
            if want_lens != lens or want_target != target:
                reassigned = True
            lens, target = want_lens, want_target
        used_lenses.add(lens)
        used_targets.add(target)
        entry = {
            "worker": claim["worker"],
            "lens": lens,
            "target": target,
            "scope": claim["scope"],
            "exclusive_paths": claim["exclusive_paths"],
            "exclusive_packs": claim["exclusive_packs"],
            "value": claim["value"],
            "wall_sec": claim["wall_sec"],
            "requested_lens": claim["lens"],
            "requested_target": claim["target"],
            "reassigned": reassigned,
        }
        assigned.append(entry)
    pairs = pairwise_orthogonality(assigned)
    all_orth = all(p["orthogonal"] for p in pairs) if pairs else True
    result = {
        "schema": ASSIGN_SCHEMA,
        "axes_sha256": sha256_hex(canonical_json(axes)),
        "policy": pol,
        "assigned": assigned,
        "blocked": blocked,
        "pairs": pairs,
        "all_orthogonal": all_orth,
        "ownership_conflicts": ownership_conflicts,
        "ok": len(blocked) == 0 and all_orth and len(ownership_conflicts) == 0,
        "counts": {"assigned": len(assigned), "blocked": len(blocked), "pairs": len(pairs)},
    }
    result["assignment_sha256"] = sha256_hex(canonical_json({"assigned": assigned, "blocked": blocked}))
    return result


def normalize_candidates(raw):
    if not isinstance(raw, list):
        raise AllocError("BAD_CANDIDATES: must be list")
    out = []
    seen = set()
    for i, c in enumerate(raw):
        if not isinstance(c, dict):
            raise AllocError("BAD_CANDIDATE: must be object")
        cid = norm_string(c.get("id", "cand-" + str(i)), "id")
        if cid in seen:
            raise AllocError("DUP_CANDIDATE: " + cid)
        seen.add(cid)
        lens = norm_string(c.get("lens"), "lens")
        target = norm_string(c.get("target"), "target")
        base = c.get("base_score")
        if not finite_num(base):
            raise AllocError("BAD_CANDIDATE: base_score must be finite number")
        scope = c.get("scope", "global")
        if not isinstance(scope, str) or not scope.strip():
            raise AllocError("BAD_CANDIDATE: scope invalid")
        out.append({"id": cid, "lens": lens, "target": target, "scope": scope.strip(),
                    "base_score": float(base)})
    return out


def normalize_history(raw):
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise AllocError("BAD_HISTORY: must be list")
    out = []
    for h in raw:
        if not isinstance(h, dict):
            raise AllocError("BAD_HISTORY: entries must be objects")
        out.append({"lens": norm_string(h.get("lens"), "lens"),
                    "target": norm_string(h.get("target"), "target")})
    return out


def novelty_penalties(candidates, history, window=5, lens_penalty=0.35, target_penalty=0.5,
                      pair_penalty=0.25, repeat_decay=0.8, max_penalty=0.95):
    if not finite_num(window) or int(window) < 0:
        raise AllocError("BAD_OPTION: window must be non-negative")
    for name, val in (("lens_penalty", lens_penalty), ("target_penalty", target_penalty),
                      ("pair_penalty", pair_penalty), ("max_penalty", max_penalty)):
        if not finite_num(val) or not (0.0 <= float(val) <= 1.0):
            raise AllocError("BAD_OPTION: " + name + " must be in [0,1]")
    if not finite_num(repeat_decay) or not (0.0 <= float(repeat_decay) <= 1.0):
        raise AllocError("BAD_OPTION: repeat_decay must be in [0,1]")
    w = int(window)
    recent = history[-w:] if w else []
    weighted = []
    n = len(recent)
    for idx, item in enumerate(recent):
        age = n - 1 - idx
        weight = float(repeat_decay) ** age
        weighted.append({"lens": item["lens"], "target": item["target"], "weight": weight})
    scored = []
    for cand in candidates:
        lens_density = 0.0
        target_density = 0.0
        pair_density = 0.0
        for h in weighted:
            same_lens = h["lens"] == cand["lens"]
            same_target = h["target"] == cand["target"]
            if same_lens:
                lens_density += h["weight"]
            if same_target:
                target_density += h["weight"]
            if same_lens and same_target:
                pair_density += h["weight"]
        raw_pen = (float(lens_penalty) * lens_density + float(target_penalty) * target_density
                   + float(pair_penalty) * min(1.0, pair_density))
        pen = min(float(max_penalty), raw_pen)
        adjusted = cand["base_score"] * (1.0 - pen)
        scored.append({
            "id": cand["id"], "lens": cand["lens"], "target": cand["target"], "scope": cand["scope"],
            "base_score": cand["base_score"], "lens_density": round(lens_density, 6),
            "target_density": round(target_density, 6), "pair_density": round(pair_density, 6),
            "novelty_penalty": round(pen, 6), "adjusted_score": round(adjusted, 6),
        })
    return scored


def rotate(candidates_in, history_in=None, k=1, window=5, lens_penalty=0.35, target_penalty=0.5,
           pair_penalty=0.25, repeat_decay=0.8, max_penalty=0.95, orthogonal_pick=True):
    if not finite_num(k) or int(k) < 1:
        raise AllocError("BAD_OPTION: k must be >= 1")
    k = int(k)
    candidates = normalize_candidates(candidates_in)
    history = normalize_history(history_in)
    scored = novelty_penalties(candidates, history, window=window, lens_penalty=lens_penalty,
                               target_penalty=target_penalty, pair_penalty=pair_penalty,
                               repeat_decay=repeat_decay, max_penalty=max_penalty)
    ordered = sorted(scored, key=lambda x: (-x["adjusted_score"], x["id"]))
    picks = []
    skipped = []
    picked_lenses = set()
    picked_targets = set()
    picked_ids = set()
    for row in ordered:
        if len(picks) >= k:
            break
        if orthogonal_pick and (row["lens"] in picked_lenses or row["target"] in picked_targets):
            reason = []
            if row["lens"] in picked_lenses:
                reason.append("SHARED_LENS")
            if row["target"] in picked_targets:
                reason.append("SHARED_TARGET")
            skipped.append({"id": row["id"], "reasons": reason})
            continue
        picks.append(dict(row))
        picked_ids.add(row["id"])
        picked_lenses.add(row["lens"])
        picked_targets.add(row["target"])
    for row in ordered:
        if row["id"] in picked_ids:
            continue
        if any(x["id"] == row["id"] for x in skipped):
            continue
        reason = []
        if orthogonal_pick and row["lens"] in picked_lenses:
            reason.append("SHARED_LENS")
        if orthogonal_pick and row["target"] in picked_targets:
            reason.append("SHARED_TARGET")
        if not reason:
            reason.append("NOT_SELECTED_K_FILLED")
        skipped.append({"id": row["id"], "reasons": reason})
    result = {
        "schema": ROTATION_SCHEMA,
        "config": {"k": k, "window": int(window), "lens_penalty": float(lens_penalty),
                   "target_penalty": float(target_penalty), "pair_penalty": float(pair_penalty),
                   "repeat_decay": float(repeat_decay), "max_penalty": float(max_penalty),
                   "orthogonal_pick": bool(orthogonal_pick)},
        "history_used": history[-int(window):] if int(window) else [],
        "scored": ordered,
        "picks": picks,
        "skipped": skipped,
        "underfilled": len(picks) < k,
        "picks_orthogonal": len({p["lens"] for p in picks}) == len(picks)
                            and len({p["target"] for p in picks}) == len(picks),
    }
    result["decision_sha256"] = sha256_hex(canonical_json({"picks": [p["id"] for p in picks],
                                                           "scored": [(s["id"], s["adjusted_score"]) for s in ordered]}))
    return result


def self_test():
    passed = 0
    failed = []

    def check(name, cond):
        nonlocal passed
        if cond:
            passed += 1
        else:
            failed.append(name)

    def raises(fn, *a, **kw):
        try:
            fn(*a, **kw)
        except AllocError:
            return True
        except Exception:
            return False
        return False

    check("norm_path simple", norm_path(" a/b/ ") == "a/b")
    check("norm_path backslash", norm_path("a\\b") == "a/b")
    check("norm_path collapse", norm_path("a//b/./c") == "a/b/c")
    check("norm_path reject parent", raises(norm_path, "a/../b"))
    check("norm_path reject empty", raises(norm_path, " "))
    check("norm_path reject dot", raises(norm_path, "."))
    check("overlap equal", paths_overlap("a/b", "a/b"))
    check("overlap prefix", paths_overlap("a/b/c", "a/b"))
    check("overlap reverse", paths_overlap("a/b", "a/b/c"))
    check("overlap boundary no", not paths_overlap("a/bc", "a/b"))
    check("overlap unrelated no", not paths_overlap("a/b", "x/y"))
    check("any_path_overlap detects", any_path_overlap(["a/b"], ["x/y", "a/b/c"]) == "a/b <-> a/b/c")
    check("any_path_overlap none", any_path_overlap(["a/b"], ["x/y"]) == "")
    check("parse_utc ok", parse_utc("2026-12-21T00:00:00Z") == 1797811200)
    check("parse_utc bad format", raises(parse_utc, "2026-12-21 00:00:00"))
    check("finite_num ok", finite_num(1.5) and finite_num(0))
    check("finite_num rejects bool", not finite_num(True))
    check("finite_num rejects nan", not finite_num(float("nan")))
    check("finite_num rejects inf", not finite_num(float("inf")))

    axes = {"lenses": ["speed", "correctness", "cost", "social"], "targets": ["wizard", "oracle", "index", "commons"],
            "scopes": ["core", "ops"]}
    vaxes = validate_axes(axes)
    check("validate_axes ok", vaxes["lenses"] == ["speed", "correctness", "cost", "social"])
    check("validate_axes empty rejected", raises(validate_axes, {"lenses": [], "targets": ["a"]}))

    base_claims = [
        {"worker": "fork-a", "lens": "speed", "target": "wizard", "scope": "core",
         "exclusive_paths": ["work/a"], "exclusive_packs": ["pack-a"], "value": 5},
        {"worker": "fork-b", "lens": "correctness", "target": "oracle", "scope": "core",
         "exclusive_paths": ["work/b"], "exclusive_packs": ["pack-b"], "value": 4},
        {"worker": "fork-c", "lens": "cost", "target": "index", "scope": "ops",
         "exclusive_paths": ["work/c"], "exclusive_packs": [], "value": 3},
    ]
    res = allocate(base_claims, axes)
    check("allocate basic ok", res["ok"] is True)
    check("allocate basic count", len(res["assigned"]) == 3 and len(res["blocked"]) == 0)
    check("allocate keeps requested axes", all(not a["reassigned"] for a in res["assigned"]))
    check("allocate all orthogonal", res["all_orthogonal"] is True)
    check("allocate pairs count", len(res["pairs"]) == 3)
    check("allocate deterministic sha", res["assignment_sha256"] == allocate(list(reversed(base_claims)), axes)["assignment_sha256"])
    check("allocate schema", res["schema"] == ASSIGN_SCHEMA)
    check("allocate axes sha present", len(res["axes_sha256"]) == 64)

    dup = base_claims + [dict(base_claims[0])]
    check("dup worker rejected", raises(allocate, dup, axes))

    unknown = [dict(base_claims[0], lens="bogus")]
    check("unknown lens rejected", raises(allocate, unknown, axes))
    unknown_t = [dict(base_claims[0], target="bogus")]
    check("unknown target rejected", raises(allocate, unknown_t, axes))
    unknown_s = [dict(base_claims[0], scope="bogus")]
    check("unknown scope rejected", raises(allocate, unknown_s, axes))

    bad_val = [dict(base_claims[0], value=float("nan"))]
    check("nan value rejected", raises(allocate, bad_val, axes))

    path_conflict = [
        {"worker": "fork-a", "lens": "speed", "target": "wizard", "scope": "core", "exclusive_paths": ["work/shared"], "value": 5},
        {"worker": "fork-b", "lens": "correctness", "target": "oracle", "scope": "core", "exclusive_paths": ["work/shared/sub"], "value": 4},
    ]
    pc = allocate(path_conflict, axes)
    check("path conflict blocked", len(pc["blocked"]) == 1 and pc["blocked"][0]["reason"] == "OWNERSHIP_CONFLICT")
    check("path conflict not ok", pc["ok"] is False)
    check("path conflict owner kept", pc["assigned"][0]["worker"] == "fork-a")

    pack_conflict = [
        {"worker": "fork-a", "lens": "speed", "target": "wizard", "scope": "core", "exclusive_packs": ["same-pack"], "value": 5},
        {"worker": "fork-b", "lens": "correctness", "target": "oracle", "scope": "core", "exclusive_packs": ["same-pack"], "value": 4},
    ]
    pk = allocate(pack_conflict, axes)
    check("pack conflict blocked", len(pk["blocked"]) == 1 and pk["blocked"][0]["reason"] == "OWNERSHIP_CONFLICT")

    same_axis = [
        {"worker": "fork-a", "lens": "speed", "target": "wizard", "scope": "core", "exclusive_paths": ["work/a"], "value": 5},
        {"worker": "fork-b", "lens": "speed", "target": "wizard", "scope": "core", "exclusive_paths": ["work/b"], "value": 4},
    ]
    sa = allocate(same_axis, axes)
    check("same axis reassigned", sa["assigned"][1]["reassigned"] is True)
    check("same axis all orthogonal", sa["all_orthogonal"] is True)
    check("same axis lens differs", sa["assigned"][0]["lens"] != sa["assigned"][1]["lens"])
    check("same axis target differs", sa["assigned"][0]["target"] != sa["assigned"][1]["target"])
    check("same axis ok", sa["ok"] is True)

    partial_axes = {"lenses": ["speed"], "targets": ["wizard"]}
    two = [base_claims[0], dict(base_claims[1], lens="speed", target="wizard")]
    ns = allocate(two, partial_axes)
    check("no slot blocked", len(ns["blocked"]) == 1 and ns["blocked"][0]["reason"] == "NO_ORTHOGONAL_SLOT")
    check("no slot not ok", ns["ok"] is False)
    pp = allocate(two, partial_axes, policy={"allow_partial": True})
    check("partial assigns both", len(pp["assigned"]) == 2 and len(pp["blocked"]) == 0)
    check("partial not all orthogonal", pp["all_orthogonal"] is False)
    check("partial ok false", pp["ok"] is False)

    now = "2026-12-21T10:00:00Z"
    leases = [
        {"worker": "holder", "paths": ["work/a"], "packs": ["pack-x"], "acquired_utc": "2026-12-21T09:00:00Z",
         "expires_utc": "2026-12-21T11:00:00Z", "state": "active"},
        {"worker": "old", "paths": ["work/z"], "packs": [], "acquired_utc": "2026-12-21T08:00:00Z",
         "expires_utc": "2026-12-21T09:30:00Z", "state": "active"},
        {"worker": "rel", "paths": ["work/r"], "packs": [], "acquired_utc": "2026-12-21T08:00:00Z",
         "expires_utc": "2026-12-21T11:00:00Z", "state": "released"},
    ]
    lc = check_leases(leases, None, now=now)
    check("lease check ok", lc["ok"] is True)
    check("lease active count", lc["counts"]["active"] == 1)
    check("lease expired count", lc["counts"]["expired"] == 1)
    check("lease reclaimable count", lc["counts"]["reclaimable_expired"] == 1)
    check("lease inactive count", lc["counts"]["inactive"] == 1)
    claim_hold = [{"worker": "fork-a", "lens": "speed", "target": "wizard", "exclusive_paths": ["work/a/new"], "exclusive_packs": []}]
    lc2 = check_leases(leases, claim_hold, now=now)
    check("lease held conflict", lc2["ok"] is False and lc2["conflicts"][0]["kind"] == "LEASE_HELD")
    claim_free = [{"worker": "fork-a", "lens": "speed", "target": "wizard", "exclusive_paths": ["work/z"], "exclusive_packs": ["pack-x-new"]}]
    lc3 = check_leases(leases, claim_free, now=now)
    check("expired lease does not block", lc3["ok"] is True)
    claim_pack = [{"worker": "fork-a", "lens": "speed", "target": "wizard", "exclusive_paths": [], "exclusive_packs": ["pack-x"]}]
    check("lease pack held", check_leases(leases, claim_pack, now=now)["ok"] is False)
    own_lease = [{"worker": "holder", "lens": "speed", "target": "wizard", "exclusive_paths": ["work/a"], "exclusive_packs": []}]
    check("same worker renew ok", check_leases(leases, own_lease, now=now)["ok"] is True)
    overlap_l = leases + [{"worker": "other", "paths": ["work/a/deep"], "packs": [], "acquired_utc": "2026-12-21T09:00:00Z",
                           "expires_utc": "2026-12-21T12:00:00Z", "state": "active"}]
    lc4 = check_leases(overlap_l, None, now=now)
    check("lease overlap detected", lc4["ok"] is False and any(c["kind"] == "LEASE_OVERLAP" for c in lc4["conflicts"]))
    check("bad lease times rejected", raises(check_leases, [{"worker": "x", "paths": ["a"], "acquired_utc": "2026-12-21T10:00:00Z",
                                                            "expires_utc": "2026-12-21T09:00:00Z"}], None, now))
    check("empty lease rejected", raises(normalize_lease, {"worker": "x", "paths": [], "packs": [],
                                                          "acquired_utc": "2026-12-21T09:00:00Z", "expires_utc": "2026-12-21T10:00:00Z"}))

    leases_for_alloc = [{"worker": "holder", "paths": ["work/a"], "packs": [], "acquired_utc": "2026-12-21T09:00:00Z",
                         "expires_utc": "2026-12-21T11:00:00Z", "state": "active"}]
    ac = allocate(base_claims, axes, leases_in=leases_for_alloc, now=now)
    check("alloc lease blocks", len(ac["blocked"]) == 1 and ac["blocked"][0]["reason"] == "LEASE_HELD")
    ac2 = allocate(base_claims, axes, leases_in=leases_for_alloc, now="2026-12-21T12:00:00Z")
    check("alloc expired lease freed", ac2["ok"] is True and len(ac2["assigned"]) == 3)

    cands = [
        {"id": "n1", "lens": "self-poker", "target": "wizard", "base_score": 10},
        {"id": "n2", "lens": "hourly-wayfinder", "target": "oracle", "base_score": 9},
        {"id": "n3", "lens": "self-poker", "target": "index", "base_score": 8},
        {"id": "n4", "lens": "oracle-f5", "target": "wizard", "base_score": 7},
        {"id": "n5", "lens": "pipeline-beats", "target": "commons", "base_score": 6},
    ]
    hist = [
        {"lens": "hourly-wayfinder", "target": "oracle"},
        {"lens": "self-poker", "target": "wizard"},
        {"lens": "self-poker", "target": "wizard"},
    ]
    sc = novelty_penalties(normalize_candidates(cands), hist, window=3, lens_penalty=0.35, target_penalty=0.5, pair_penalty=0.25, repeat_decay=0.8)
    by_id = {s["id"]: s for s in sc}
    check("scored count", len(sc) == 5)
    check("n1 penalized", by_id["n1"]["novelty_penalty"] > 0.5)
    check("n1 adjusted lower than n5", by_id["n1"]["adjusted_score"] < by_id["n5"]["adjusted_score"])
    check("n5 zero penalty", by_id["n5"]["novelty_penalty"] == 0.0)
    check("n2 partial penalty", 0.0 < by_id["n2"]["novelty_penalty"] < by_id["n1"]["novelty_penalty"])
    check("penalty capped", all(s["novelty_penalty"] <= 0.95 for s in sc))
    rd = rotate(cands, hist, k=3, orthogonal_pick=True)
    check("rotate picks 3", len(rd["picks"]) == 3)
    check("rotate picks orthogonal", rd["picks_orthogonal"] is True)
    check("rotate picks distinct lens", len({p["lens"] for p in rd["picks"]}) == 3)
    check("rotate picks distinct target", len({p["target"] for p in rd["picks"]}) == 3)
    check("rotate skipped some", len(rd["skipped"]) >= 1)
    check("rotate top is n5", rd["picks"][0]["id"] == "n5")
    check("rotate underfilled false", rd["underfilled"] is False)
    rd2 = rotate(cands, hist, k=5, orthogonal_pick=True)
    check("rotate orthogonal underfills k=5", len(rd2["picks"]) < 5 and rd2["underfilled"] is True)
    rd3 = rotate(cands, hist, k=5, orthogonal_pick=False)
    check("rotate non-orthogonal fills", len(rd3["picks"]) == 5)
    check("rotate deterministic", rd["decision_sha256"] == rotate(list(reversed(cands)), hist, k=3)["decision_sha256"])

    empty_hist = rotate(cands[:2], [], k=1)
    check("no history base score wins", empty_hist["picks"][0]["id"] == "n1" and empty_hist["picks"][0]["novelty_penalty"] == 0.0)
    check("window 0 disables history", novelty_penalties(normalize_candidates(cands[:1]), hist, window=0)[0]["novelty_penalty"] == 0.0)
    decay = novelty_penalties(normalize_candidates([{"id": "x", "lens": "L", "target": "T", "base_score": 10}]),
                              [{"lens": "L", "target": "T"}, {"lens": "L", "target": "T"}], window=2,
                              lens_penalty=0.1, target_penalty=0.1, pair_penalty=0.1, repeat_decay=0.5)
    check("repeat decay weights", decay[0]["lens_density"] == 1.5)
    bad_k = raises(rotate, cands, hist, k=0)
    check("k zero rejected", bad_k)
    check("bad base_score rejected", raises(rotate, [{"id": "x", "lens": "a", "target": "b", "base_score": float("nan")}], [], k=1))
    check("bad candidate lens rejected", raises(rotate, [{"id": "x", "lens": "", "target": "b", "base_score": 1}], [], k=1))

    total = passed + len(failed)
    print("self-test " + str(passed) + "/" + str(total) + " passed")
    for name in failed:
        print("FAILED: " + name)
    if failed:
        return 1
    return 0


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(obj, path):
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Orthogonal work allocator: axes assignment, ownership/lease checks, novelty rotation")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("allocate")
    p.add_argument("--claims", required=True)
    p.add_argument("--axes", required=True)
    p.add_argument("--leases")
    p.add_argument("--now")
    p.add_argument("--out", default="")
    p = sub.add_parser("check")
    p.add_argument("--claims")
    p.add_argument("--leases")
    p.add_argument("--now")
    p.add_argument("--out", default="")
    p = sub.add_parser("rotate")
    p.add_argument("--candidates", required=True)
    p.add_argument("--history", default="")
    p.add_argument("--k", type=int, default=1)
    p.add_argument("--window", type=int, default=5)
    p.add_argument("--lens-penalty", type=float, default=0.35)
    p.add_argument("--target-penalty", type=float, default=0.5)
    p.add_argument("--pair-penalty", type=float, default=0.25)
    p.add_argument("--repeat-decay", type=float, default=0.8)
    p.add_argument("--no-orthogonal-pick", action="store_true")
    p.add_argument("--out", default="")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.cmd == "allocate":
            res = allocate(load_json(args.claims), load_json(args.axes),
                           leases_in=load_json(args.leases) if args.leases else None, now=args.now)
            dump_json(res, args.out)
            return 0 if res["ok"] else 2
        if args.cmd == "check":
            claims = load_json(args.claims) if args.claims else []
            leases = load_json(args.leases) if args.leases else []
            lc = check_leases(leases, claims, now=args.now)
            occ = claim_ownership_overlaps(normalize_claims(claims)) if claims else []
            lc["ownership_conflicts"] = occ
            lc["ok"] = lc["ok"] and not occ
            dump_json(lc, args.out)
            return 0 if lc["ok"] else 2
        if args.cmd == "rotate":
            hist = load_json(args.history) if args.history else []
            res = rotate(load_json(args.candidates), hist, k=args.k, window=args.window,
                         lens_penalty=args.lens_penalty, target_penalty=args.target_penalty,
                         pair_penalty=args.pair_penalty, repeat_decay=args.repeat_decay,
                         orthogonal_pick=not args.no_orthogonal_pick)
            dump_json(res, args.out)
            return 0
        parser.print_help()
        return 64
    except AllocError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 64
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        sys.stderr.write("ERROR: " + str(exc) + "\n")
        return 64


if __name__ == "__main__":
    sys.exit(main())
