import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
import tempfile
import time
from pathlib import Path

CONFIG_SCHEMA = "nudge-cycler-config/1"
STATE_SCHEMA = "nudge-cycler-state/1"
RECEIPT_SCHEMA = "nudge-cycler-receipt/1"
META_SCHEMA = "nudge-cycler-meta-pgo/1"
PREREG_SCHEMA = "t1c-pgo-preregistration/1"
PLAN_SCHEMA = "nudge-cycler-plan/1"
MODES = ("micro", "fast", "hourly")
ARM_ID_RE = re.compile("^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")
NUDGER_KEY_RE = re.compile("^[a-z0-9][a-z0-9-]{1,40}$")
SLUG_RE = re.compile("^[a-z0-9][a-z0-9._-]{2,63}$")
HEX64_RE = re.compile("^[0-9a-f]{64}$")
REQUIRED_PREREG_KEYS = (
    "schema", "id", "title", "claim", "hypothesis", "owner", "preregistered_utc",
    "claim_type", "warm_prefix_claim", "arms", "treatment_arm", "control_arms",
    "primary_metric", "metrics", "guard_metrics", "holdout", "referee", "budget",
    "verdict_rules", "caveats",
)


class CyclicError(Exception):
    pass


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_hex(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def canonical_sha(obj):
    return sha256_hex(canonical_json(obj))


def _reject_constant(value):
    raise ValueError("non_finite_json_constant:" + str(value))


def strict_loads(text):
    return json.loads(text, parse_constant=_reject_constant)


def load_json_file(path):
    p = Path(path)
    if not p.is_file():
        raise CyclicError("missing_file:" + str(p))
    if p.is_symlink():
        raise CyclicError("refuse_symlink:" + str(p))
    try:
        return strict_loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        raise CyclicError("bad_json:" + str(p) + ":" + type(exc).__name__)


def write_text_atomic(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, str(p))
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def write_json_atomic(path, obj):
    write_text_atomic(path, json.dumps(obj, indent=2, sort_keys=True) + "\n")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and math.isfinite(v))


def validate_config(cfg):
    problems = []
    if not isinstance(cfg, dict):
        return ["config_not_object"]
    if cfg.get("schema") != CONFIG_SCHEMA:
        problems.append("bad_schema")
    arm_id = cfg.get("arm_id")
    if not isinstance(arm_id, str) or not ARM_ID_RE.match(arm_id):
        problems.append("bad_arm_id")
    bws = cfg.get("bounded_work_sec")
    if not is_int(bws) or bws < 1 or bws > 600:
        problems.append("bad_bounded_work_sec")
    mc = cfg.get("max_cycles")
    if not is_int(mc) or mc < 1 or mc > 10:
        problems.append("bad_max_cycles")
    ds = cfg.get("dry_stop")
    if not isinstance(ds, dict):
        problems.append("missing_dry_stop")
    else:
        na = ds.get("new_actions_per_full_cycle")
        if not is_int(na) or na < 0 or na > 100:
            problems.append("bad_dry_stop_new_actions")
        dc = ds.get("consecutive_dry_cycles")
        if not is_int(dc) or dc < 1 or dc > 5:
            problems.append("bad_dry_stop_consecutive")
    ol = cfg.get("off_limits")
    if not isinstance(ol, list) or not ol or any((not isinstance(x, str) or not x.strip()) for x in ol):
        problems.append("bad_off_limits")
    ad = cfg.get("already_done")
    if not isinstance(ad, list) or any((not isinstance(x, str) or not x.strip()) for x in ad):
        problems.append("bad_already_done")
    nudgers = cfg.get("nudgers")
    keys = []
    if not isinstance(nudgers, list) or len(nudgers) < 2:
        problems.append("nudgers_too_few")
        nudgers = []
    for n in nudgers:
        if not isinstance(n, dict):
            problems.append("nudger_not_object")
            continue
        key = n.get("key")
        if not isinstance(key, str) or not NUDGER_KEY_RE.match(key):
            problems.append("bad_nudger_key:" + str(key))
            continue
        if key in keys:
            problems.append("duplicate_nudger_key:" + key)
        keys.append(key)
        if not isinstance(n.get("title"), str) or not n["title"].strip():
            problems.append("bad_nudger_title:" + key)
        if not isinstance(n.get("probe"), str) or not n["probe"].strip():
            problems.append("bad_nudger_probe:" + key)
        if n.get("tier") not in MODES:
            problems.append("bad_nudger_tier:" + key)
    order = cfg.get("order")
    if not isinstance(order, list) or sorted(set(order)) != sorted(keys) or len(order) != len(keys):
        problems.append("bad_order")
    pgo = cfg.get("pgo")
    if not isinstance(pgo, dict):
        problems.append("missing_pgo")
    else:
        if pgo.get("per_action_prereg") is not True:
            problems.append("per_action_prereg_must_be_true")
        if pgo.get("prereg_schema") != PREREG_SCHEMA:
            problems.append("bad_prereg_schema")
        mp = pgo.get("meta_pgo")
        if not isinstance(mp, dict):
            problems.append("missing_meta_pgo")
        else:
            metrics = mp.get("metrics")
            if not isinstance(metrics, list) or not metrics or any(not isinstance(m, str) for m in metrics):
                problems.append("bad_meta_metrics")
            mcp = mp.get("min_cycles_per_arm")
            if not is_int(mcp) or mcp < 1 or mcp > 50:
                problems.append("bad_min_cycles_per_arm")
            dz = mp.get("drop_zero_yield_after_cycles")
            if not is_int(dz) or dz < 1 or dz > 50:
                problems.append("bad_drop_zero_yield_after_cycles")
            pt = mp.get("promote_top_n")
            if not is_int(pt) or pt < 1 or pt > 20:
                problems.append("bad_promote_top_n")
            arms = mp.get("arms")
            if not isinstance(arms, list) or len(arms) < 2:
                problems.append("meta_arms_too_few")
                arms = []
            seen_arm = set()
            for arm in arms:
                if not isinstance(arm, dict):
                    problems.append("meta_arm_not_object")
                    continue
                aid = arm.get("id")
                if not isinstance(aid, str) or not ARM_ID_RE.match(aid):
                    problems.append("bad_meta_arm_id")
                    continue
                if aid in seen_arm:
                    problems.append("duplicate_meta_arm:" + aid)
                seen_arm.add(aid)
                aorder = arm.get("order")
                if not isinstance(aorder, list) or sorted(aorder) != sorted(keys):
                    problems.append("bad_meta_arm_order:" + aid)
                if not isinstance(arm.get("description"), str) or not arm["description"].strip():
                    problems.append("bad_meta_arm_description:" + aid)
            if "arms" in mp and len(arms) >= 2 and cfg.get("arm_id") not in seen_arm:
                problems.append("arm_id_not_in_meta_arms")
    return problems


def load_config(path):
    cfg = load_json_file(path)
    probs = validate_config(cfg)
    if probs:
        raise CyclicError("invalid_config:" + ",".join(probs))
    return cfg, canonical_sha(cfg)


def new_state(cfg, cfg_sha):
    return {
        "schema": STATE_SCHEMA,
        "arm_id": cfg["arm_id"],
        "config_sha256": cfg_sha,
        "cycle": 1,
        "nudger_index": 0,
        "status": "running",
        "stopped_reason": None,
        "dry_cycles": 0,
        "dry_cycle_index": None,
        "steps": 0,
        "cycles": [{"cycle": 1, "new_actions": 0, "executed": 0, "verified": 0, "offlimits_hits": 0, "wall_ms": 0, "receipts": 0}],
        "created_utc": utc_now(),
        "updated_utc": utc_now(),
    }


def validate_state(state, cfg, cfg_sha):
    problems = []
    if not isinstance(state, dict) or state.get("schema") != STATE_SCHEMA:
        return ["bad_state_schema"]
    if state.get("config_sha256") != cfg_sha:
        problems.append("config_changed_since_start")
    if state.get("arm_id") != cfg["arm_id"]:
        problems.append("arm_mismatch")
    if not is_int(state.get("cycle")) or not is_int(state.get("nudger_index")):
        problems.append("bad_state_indices")
    if state.get("status") not in ("running", "dry_stop", "max_cycles_stop"):
        problems.append("bad_state_status")
    if not isinstance(state.get("cycles"), list) or not state["cycles"]:
        problems.append("bad_state_cycles")
    return problems


def state_paths(state_file):
    p = Path(state_file)
    return p, p.parent / "cycle-receipts.jsonl"


def load_state(state_file, cfg, cfg_sha):
    state = load_json_file(state_file)
    probs = validate_state(state, cfg, cfg_sha)
    if probs:
        raise CyclicError("invalid_state:" + ",".join(probs))
    return state


def cmd_validate_config(args):
    cfg = load_json_file(args.config)
    probs = validate_config(cfg)
    out = {"ok": not probs, "problems": probs, "config_sha256": canonical_sha(cfg) if isinstance(cfg, dict) else None}
    if isinstance(cfg, dict) and not probs:
        out["nudgers"] = len(cfg["nudgers"])
        out["order"] = cfg["order"]
    print(json.dumps(out, indent=2))
    return 0 if not probs else 2


def cmd_plan(args):
    cfg, cfg_sha = load_config(args.config)
    mp = cfg["pgo"]["meta_pgo"]
    out = {
        "schema": PLAN_SCHEMA,
        "arm_id": cfg["arm_id"],
        "config_sha256": cfg_sha,
        "order": cfg["order"],
        "nudgers": [{"key": n["key"], "title": n["title"], "tier": n["tier"], "probe": n["probe"]} for n in cfg["nudgers"]],
        "bounded_work_sec": cfg["bounded_work_sec"],
        "max_cycles": cfg["max_cycles"],
        "dry_stop": cfg["dry_stop"],
        "off_limits": cfg["off_limits"],
        "already_done": cfg["already_done"],
        "pgo": {
            "per_action_prereg": cfg["pgo"]["per_action_prereg"],
            "prereg_schema": cfg["pgo"]["prereg_schema"],
            "meta_pgo_metrics": mp["metrics"],
            "meta_pgo_arms": [a["id"] for a in mp["arms"]],
            "min_cycles_per_arm": mp["min_cycles_per_arm"],
            "drop_zero_yield_after_cycles": mp["drop_zero_yield_after_cycles"],
            "promote_top_n": mp["promote_top_n"],
        },
    }
    print(json.dumps(out, indent=2))
    return 0


def cmd_start(args):
    cfg, cfg_sha = load_config(args.config)
    sp, rp = state_paths(args.state)
    if sp.exists() and not args.force:
        raise CyclicError("state_exists_use_force")
    state = new_state(cfg, cfg_sha)
    write_json_atomic(sp, state)
    if not rp.exists():
        write_text_atomic(rp, "")
    print(json.dumps({"ok": True, "state": str(sp), "receipts": str(rp), "arm_id": cfg["arm_id"], "config_sha256": cfg_sha, "cycle": state["cycle"], "next": "next-step"}, indent=2))
    return 0


def cmd_next_step(args):
    cfg, cfg_sha = load_config(args.config)
    state = load_state(args.state, cfg, cfg_sha)
    if state["status"] != "running":
        out = {"action": "stopped", "status": state["status"], "stopped_reason": state["stopped_reason"], "dry_cycle_index": state["dry_cycle_index"], "cycle": state["cycle"], "next": "synthesize"}
        print(json.dumps(out, indent=2))
        return 0
    idx = state["nudger_index"]
    order = cfg["order"]
    if idx < 0 or idx >= len(order):
        raise CyclicError("bad_state_nudger_index")
    key = order[idx]
    ncfg = None
    for n in cfg["nudgers"]:
        if n["key"] == key:
            ncfg = n
            break
    if ncfg is None:
        raise CyclicError("nudger_missing_in_config:" + key)
    out = {
        "action": "invoke_nudger",
        "cycle": state["cycle"],
        "nudger": key,
        "nudger_title": ncfg["title"],
        "nudger_index": idx,
        "nudger_count": len(order),
        "probe": ncfg["probe"],
        "tier": ncfg["tier"],
        "arm_id": cfg["arm_id"],
        "config_sha256": cfg_sha,
        "bounded_work_sec": cfg["bounded_work_sec"],
        "off_limits": list(cfg["off_limits"]),
        "already_done": list(cfg["already_done"]),
        "prereg_required_if_experiment": True,
        "prereg_schema": cfg["pgo"]["prereg_schema"],
        "receipt_schema": RECEIPT_SCHEMA,
        "work_dir_hint": "provider-work/t1c-forks/nudge-cycle/c" + str(state["cycle"]) + "-" + key + ".md",
        "expected_next": "record",
    }
    print(json.dumps(out, indent=2))
    return 0


def _read_receipts(rp):
    rows = []
    p = Path(rp)
    if not p.exists():
        return rows
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = strict_loads(line)
        except Exception as exc:
            raise CyclicError("bad_receipt_line:" + str(lineno) + ":" + type(exc).__name__)
        if not isinstance(row, dict) or row.get("schema") != RECEIPT_SCHEMA:
            raise CyclicError("bad_receipt_row:" + str(lineno))
        rows.append(row)
    return rows


def build_receipt(cfg, cfg_sha, state, nudger, new_actions, executed, verified, offlimits_hits, wall_ms, prereg_emitted, prereg_sha256, verdict, notes):
    if not is_int(new_actions) or new_actions < 0:
        raise CyclicError("bad_new_actions")
    if not is_int(executed) or executed < 0 or executed > new_actions:
        raise CyclicError("bad_executed")
    if not is_int(verified) or verified < 0 or verified > executed:
        raise CyclicError("bad_verified")
    if not is_int(offlimits_hits) or offlimits_hits < 0:
        raise CyclicError("bad_offlimits_hits")
    if not is_int(wall_ms) or wall_ms < 0 or wall_ms > 3600000:
        raise CyclicError("bad_wall_ms")
    if prereg_emitted not in (0, 1):
        raise CyclicError("bad_prereg_emitted")
    if prereg_emitted == 1 and not (isinstance(prereg_sha256, str) and HEX64_RE.match(prereg_sha256)):
        raise CyclicError("prereg_emitted_requires_sha256")
    if prereg_emitted == 0 and prereg_sha256 not in ("", None):
        raise CyclicError("prereg_sha_without_flag")
    ev_pct = round(100.0 * verified / executed, 4) if executed > 0 else 0.0
    dup_rate = round(float(offlimits_hits) / float(new_actions), 4) if new_actions > 0 else 0.0
    v = verdict if isinstance(verdict, str) and verdict.strip() else None
    if v is None:
        if verified > 0:
            v = "EXECUTED_VERIFIED"
        elif executed > 0:
            v = "EXECUTED_UNVERIFIED"
        elif new_actions > 0:
            v = "PROPOSED_ONLY"
        else:
            v = "ZERO_YIELD"
    return {
        "schema": RECEIPT_SCHEMA,
        "cycle": state["cycle"],
        "nudger": nudger,
        "arm_id": cfg["arm_id"],
        "config_sha256": cfg_sha,
        "new_actions": new_actions,
        "executed": executed,
        "verified": verified,
        "executed_verified_pct": ev_pct,
        "offlimits_hits": offlimits_hits,
        "duplicate_offlimits_hit_rate": dup_rate,
        "wall_ms": wall_ms,
        "prereg_emitted": prereg_emitted,
        "prereg_sha256": prereg_sha256 or "",
        "verdict": v,
        "notes": notes or "",
        "recorded_utc": utc_now(),
    }


def apply_receipt(state, cfg, row):
    order = cfg["order"]
    idx = state["nudger_index"]
    if idx < 0 or idx >= len(order) or order[idx] != row["nudger"]:
        raise CyclicError("nudger_not_current:" + str(row["nudger"]))
    cur = None
    for c in state["cycles"]:
        if c["cycle"] == state["cycle"]:
            cur = c
            break
    if cur is None:
        raise CyclicError("cycle_entry_missing")
    cur["new_actions"] += row["new_actions"]
    cur["executed"] += row["executed"]
    cur["verified"] += row["verified"]
    cur["offlimits_hits"] += row["offlimits_hits"]
    cur["wall_ms"] += row["wall_ms"]
    cur["receipts"] += 1
    state["nudger_index"] = idx + 1
    state["steps"] += 1
    ds = cfg["dry_stop"]
    if state["nudger_index"] >= len(order):
        is_dry = cur["new_actions"] <= ds["new_actions_per_full_cycle"]
        if is_dry:
            state["dry_cycles"] += 1
            if state["dry_cycle_index"] is None:
                state["dry_cycle_index"] = state["cycle"]
        else:
            state["dry_cycles"] = 0
        if state["dry_cycles"] >= ds["consecutive_dry_cycles"]:
            state["status"] = "dry_stop"
            state["stopped_reason"] = "full_cycle_new_actions<=" + str(ds["new_actions_per_full_cycle"])
        elif state["cycle"] >= cfg["max_cycles"]:
            state["status"] = "max_cycles_stop"
            state["stopped_reason"] = "max_cycles=" + str(cfg["max_cycles"])
        else:
            state["cycle"] += 1
            state["nudger_index"] = 0
            state["cycles"].append({"cycle": state["cycle"], "new_actions": 0, "executed": 0, "verified": 0, "offlimits_hits": 0, "wall_ms": 0, "receipts": 0})
    state["updated_utc"] = utc_now()
    return state


def cmd_record(args):
    cfg, cfg_sha = load_config(args.config)
    state = load_state(args.state, cfg, cfg_sha)
    if state["status"] != "running":
        raise CyclicError("already_stopped:" + str(state["status"]))
    row = build_receipt(cfg, cfg_sha, state, args.nudger, args.new_actions, args.executed, args.verified, args.offlimits_hits, args.wall_ms, args.prereg_emitted, args.prereg_sha256, args.verdict, args.notes)
    apply_receipt(state, cfg, row)
    sp, rp = state_paths(args.state)
    with open(rp, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    write_json_atomic(sp, state)
    out = {
        "ok": True,
        "receipt": row,
        "state": {"cycle": state["cycle"], "nudger_index": state["nudger_index"], "status": state["status"], "dry_cycles": state["dry_cycles"], "dry_cycle_index": state["dry_cycle_index"], "steps": state["steps"]},
        "next": "next-step",
    }
    print(json.dumps(out, indent=2))
    return 0


def template_prereg(slug, action, owner, cap_usd, primary_metric, direction, min_delta, min_n, referee_sha):
    arms = [
        {"id": "A", "role": "baseline", "description": "Baseline: current behaviour with no treatment applied."},
        {"id": "B", "role": "treatment", "description": "Treatment: the proposed change under test."},
        {"id": "C", "role": "control", "description": "Control: trivial or hand-written cheat arm that must also be beaten."},
    ]
    return {
        "schema": PREREG_SCHEMA,
        "id": slug,
        "title": action[:120],
        "claim": "TREATMENT_CLAIM_HERE: state the falsifiable claim for this action in one sentence.",
        "hypothesis": "TREATMENT_HYPOTHESIS_HERE: what changes, why, and what would falsify it.",
        "owner": owner,
        "preregistered_utc": utc_now(),
        "claim_type": "effect",
        "warm_prefix_claim": False,
        "arms": arms,
        "treatment_arm": "B",
        "control_arms": ["C"],
        "primary_metric": primary_metric,
        "metrics": [
            {"name": primary_metric, "direction": direction, "baseline_arm": "A", "min_delta": min_delta, "min_arm_value": None},
        ],
        "guard_metrics": [
            {"name": "red_control_pass", "min": 1.0, "max": None},
        ],
        "holdout": {"held_out": True, "rotation": True, "description": "HOLDOUT_DESCRIPTION_HERE: held-out items not used to author the treatment; item_hashes are sha256 of each held-out item; recorded in the exclusion history after the run.", "item_hashes": ["0" * 64], "exclusion_ledger": "holdout-history.json"},
        "referee": {"frozen": True, "independent": True, "description": "REFEREE_HERE: frozen referee or blind judge; never the treatment author.", "sha256": referee_sha or ""},
        "budget": {"cap_usd": cap_usd, "max_call_usd": min(cap_usd, 0.05), "time_limit_minutes": 30, "ledger": "overnight-ledger", "ledger_mode": "strict"},
        "verdict_rules": {"iterate_tolerance": 0.02, "min_n": min_n},
        "statistics": {"test": "bootstrap_ci", "alpha": 0.05, "mde": min_delta, "multiple_arm_correction": "bonferroni"},
        "caveats": ["Emitted by nudge-cycler per-action PGO hook before work. Fill every PLACEHOLDER before registering; thresholds, statistics and item hashes are frozen once any call is made."],
        "nudge_cycler_action": action,
    }


def validate_prereg_min(obj):
    problems = []
    if not isinstance(obj, dict):
        return ["prereg_not_object"]
    for key in REQUIRED_PREREG_KEYS:
        if key not in obj:
            problems.append("missing_key:" + key)
    if obj.get("schema") != PREREG_SCHEMA:
        problems.append("bad_schema")
    if not isinstance(obj.get("id"), str) or not SLUG_RE.match(str(obj.get("id", ""))):
        problems.append("bad_id")
    arms = obj.get("arms")
    if not isinstance(arms, list) or len(arms) < 2:
        problems.append("arms_too_few")
    else:
        roles = set()
        ids = []
        for a in arms:
            if isinstance(a, dict):
                roles.add(a.get("role"))
                ids.append(a.get("id"))
        if not ("baseline" in roles and "treatment" in roles and "control" in roles):
            problems.append("arm_roles_missing")
        if len(set(ids)) != len(ids):
            problems.append("duplicate_arm_ids")
    if not is_num((obj.get("budget") or {}).get("cap_usd") if isinstance(obj.get("budget"), dict) else None):
        problems.append("bad_budget_cap")
    vr = obj.get("verdict_rules")
    if not isinstance(vr, dict) or not is_num(vr.get("min_n")) or not is_num(vr.get("iterate_tolerance")):
        problems.append("bad_verdict_rules")
    return problems


def cmd_prereg(args):
    slug = args.slug
    if not SLUG_RE.match(slug):
        raise CyclicError("bad_slug")
    out_path = Path(args.out)
    if out_path.is_symlink():
        raise CyclicError("refuse_symlink_out")
    if out_path.exists() and not args.force:
        raise CyclicError("out_exists_use_force")
    if args.cap_usd <= 0 or args.cap_usd > 15.0:
        raise CyclicError("bad_cap_usd")
    if args.min_delta <= 0:
        raise CyclicError("bad_min_delta")
    if args.min_n < 1:
        raise CyclicError("bad_min_n")
    if args.direction not in ("higher", "lower"):
        raise CyclicError("bad_direction")
    if args.referee_sha and not HEX64_RE.match(args.referee_sha):
        raise CyclicError("bad_referee_sha")
    obj = template_prereg(slug, args.action, args.owner, args.cap_usd, args.primary_metric, args.direction, args.min_delta, args.min_n, args.referee_sha)
    probs = validate_prereg_min(obj)
    if probs:
        raise CyclicError("prereg_invalid:" + ",".join(probs))
    write_json_atomic(out_path, obj)
    print(json.dumps({"ok": True, "out": str(out_path), "prereg_sha256": canonical_sha(obj), "schema": PREREG_SCHEMA, "keys": len(obj), "next": "fill PLACEHOLDERs then pgo_playbook check --prereg"}, indent=2))
    return 0


def sign_test_p(diffs):
    pos = sum(1 for d in diffs if d > 1e-15)
    neg = sum(1 for d in diffs if d < -1e-15)
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / float(2 ** n)
    return min(1.0, 2.0 * tail)


def arm_summary(rows, drop_after_cycles):
    by_cycle = {}
    for r in rows:
        c = r.get("cycle")
        if not is_int(c):
            raise CyclicError("bad_receipt_cycle")
        e = by_cycle.setdefault(c, {"new_actions": 0, "executed": 0, "verified": 0, "offlimits_hits": 0, "wall_ms": 0, "receipts": 0})
        for k in ("new_actions", "executed", "verified", "offlimits_hits", "wall_ms"):
            v = r.get(k)
            if not is_int(v) or v < 0:
                raise CyclicError("bad_receipt_field:" + k)
            e[k] += v
        e["receipts"] += 1
    cycles = sorted(by_cycle.keys())
    n_cycles = len(cycles)
    if n_cycles == 0:
        return {"cycles": 0, "new_actions_per_cycle": 0.0, "executed_verified_pct": None, "duplicate_offlimits_hit_rate": 0.0, "wall_per_cycle_ms": 0.0, "dry_cycle_index": None, "per_nudger": {}, "zero_yield_nudgers": [], "top_nudgers": []}
    ta = sum(e["new_actions"] for e in by_cycle.values())
    te = sum(e["executed"] for e in by_cycle.values())
    tv = sum(e["verified"] for e in by_cycle.values())
    th = sum(e["offlimits_hits"] for e in by_cycle.values())
    tw = sum(e["wall_ms"] for e in by_cycle.values())
    dry_idx = None
    for c in cycles:
        if by_cycle[c]["new_actions"] == 0:
            dry_idx = c
            break
    per = {}
    for r in rows:
        key = r.get("nudger")
        if not isinstance(key, str) or not key:
            raise CyclicError("bad_receipt_nudger")
        p = per.setdefault(key, {"new_actions": 0, "executed": 0, "verified": 0, "wall_ms": 0, "cycles": set()})
        p["new_actions"] += r["new_actions"]
        p["executed"] += r["executed"]
        p["verified"] += r["verified"]
        p["wall_ms"] += r["wall_ms"]
        p["cycles"].add(r["cycle"])
    per_out = {}
    zero = []
    for k, v in sorted(per.items()):
        per_out[k] = {"new_actions": v["new_actions"], "executed": v["executed"], "verified": v["verified"], "wall_ms": v["wall_ms"], "cycles": len(v["cycles"])}
        if v["new_actions"] == 0 and len(v["cycles"]) >= drop_after_cycles:
            zero.append(k)
    ranked = sorted(per.keys(), key=lambda k: (-per[k]["new_actions"], -per[k]["verified"], per[k]["wall_ms"], k))
    return {
        "cycles": n_cycles,
        "cycle_ids": cycles,
        "new_actions_per_cycle": round(float(ta) / float(n_cycles), 4),
        "executed_verified_pct": round(100.0 * tv / te, 4) if te > 0 else None,
        "duplicate_offlimits_hit_rate": round(float(th) / float(ta), 4) if ta > 0 else 0.0,
        "wall_per_cycle_ms": round(float(tw) / float(n_cycles), 2),
        "dry_cycle_index": dry_idx,
        "per_nudger": per_out,
        "zero_yield_nudgers": zero,
        "ranked_nudgers": ranked,
        "new_actions_by_cycle": {str(c): by_cycle[c]["new_actions"] for c in cycles},
    }


def meta_pgo(arm_rows, min_cycles, drop_after_cycles, promote_top_n, alpha=0.10):
    summaries = {}
    for arm, rows in arm_rows.items():
        summaries[arm] = arm_summary(rows, drop_after_cycles)
    names = list(arm_rows.keys())
    comparisons = []
    verdict = None
    promoted = None
    saw_iterate = False
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            sa, sb = summaries[a], summaries[b]
            common = sorted(set(sa.get("cycle_ids", [])) & set(sb.get("cycle_ids", [])))
            diffs = []
            for c in common:
                da = sa["new_actions_by_cycle"].get(str(c), 0)
                db = sb["new_actions_by_cycle"].get(str(c), 0)
                diffs.append(db - da)
            n = len(diffs)
            p = sign_test_p(diffs) if n > 0 else 1.0
            mean_diff = (sum(diffs) / float(n)) if n else 0.0
            if n < min_cycles:
                pair_verdict = "INSUFFICIENT"
            elif mean_diff > 0 and p <= alpha:
                pair_verdict = "PROMOTE_" + b
            elif mean_diff < 0 and p <= alpha:
                pair_verdict = "PROMOTE_" + a
            elif abs(mean_diff) > 1e-12:
                pair_verdict = "ITERATE"
            else:
                pair_verdict = "ITERATE"
            comparisons.append({"arm_a": a, "arm_b": b, "n_paired_cycles": n, "mean_diff_b_minus_a": round(mean_diff, 4), "sign_test_p": round(p, 6), "verdict": pair_verdict})
            if pair_verdict == "ITERATE":
                saw_iterate = True
            if pair_verdict.startswith("PROMOTE_"):
                cand = pair_verdict.split("PROMOTE_", 1)[1]
                if verdict is None:
                    verdict = pair_verdict
                    promoted = cand
                elif promoted != cand and verdict.startswith("PROMOTE_"):
                    verdict = "ITERATE"
                    saw_iterate = True
                    promoted = None
    if verdict is None:
        verdict = "ITERATE" if saw_iterate else "INSUFFICIENT"
    recs = {}
    for arm, s in summaries.items():
        recs[arm] = {"drop_zero_yield": s["zero_yield_nudgers"], "promote_top": s["ranked_nudgers"][:promote_top_n]}
    out = {
        "schema": META_SCHEMA,
        "generated_utc": utc_now(),
        "alpha": alpha,
        "min_cycles_per_arm": min_cycles,
        "drop_zero_yield_after_cycles": drop_after_cycles,
        "arms": summaries,
        "comparisons": comparisons,
        "verdict": verdict,
        "promoted_arm": promoted,
        "recommendations": recs,
    }
    return out


def _parse_arm_arg(text):
    if "=" not in text:
        raise CyclicError("arm_arg_must_be_label=path")
    label, path = text.split("=", 1)
    if not label or not path:
        raise CyclicError("arm_arg_empty")
    return label, path


def cmd_meta_pgo(args):
    arm_rows = {}
    for spec in args.arm:
        label, path = _parse_arm_arg(spec)
        rows = _read_receipts(path)
        for r in rows:
            if r.get("arm_id") != label and args.require_arm_match:
                raise CyclicError("arm_label_mismatch:" + label + ":" + str(r.get("arm_id")))
        arm_rows[label] = rows
    if len(arm_rows) < 2:
        raise CyclicError("need_two_arms")
    out = meta_pgo(arm_rows, args.min_cycles, args.drop_after_cycles, args.promote_top_n, args.alpha)
    if args.out:
        write_json_atomic(args.out, out)
    print(json.dumps(out, indent=2))
    return 0 if out["verdict"] != "INSUFFICIENT" else 0


def _check(counter, cond, name):
    if cond:
        counter[0] += 1
    else:
        counter[1] += 1
        print("FAIL " + name)


def _selftest():
    c = [0, 0]
    with tempfile.TemporaryDirectory(prefix="nudge-cycler-selftest-") as td:
        root = Path(td)
        cfg = {
            "schema": CONFIG_SCHEMA,
            "arm_id": "arm-test",
            "created_utc": "2026-12-21T09:40:00Z",
            "bounded_work_sec": 240,
            "max_cycles": 3,
            "dry_stop": {"new_actions_per_full_cycle": 0, "consecutive_dry_cycles": 1},
            "off_limits": ["no bus posts", "no git pushes", "no paid calls"],
            "already_done": ["wizard v18"],
            "pgo": {
                "per_action_prereg": True,
                "prereg_schema": PREREG_SCHEMA,
                "meta_pgo": {
                    "cadence": "weekly",
                    "min_cycles_per_arm": 2,
                    "metrics": ["new_actions_per_cycle", "executed_verified_pct", "duplicate_offlimits_hit_rate", "wall_per_cycle_ms", "dry_cycle_index"],
                    "arms": [
                        {"id": "arm-test", "order": ["alpha", "beta"], "description": "default"},
                        {"id": "arm-alt", "order": ["beta", "alpha"], "description": "reversed"},
                    ],
                    "drop_zero_yield_after_cycles": 2,
                    "promote_top_n": 1,
                },
            },
            "nudgers": [
                {"key": "alpha", "title": "Alpha nudger", "probe": "python3 -c print(1)", "tier": "micro", "notes": "a"},
                {"key": "beta", "title": "Beta nudger", "probe": "python3 -c print(2)", "tier": "fast", "notes": "b"},
            ],
            "order": ["alpha", "beta"],
        }
        _check(c, validate_config(cfg) == [], "cfg_valid")
        bad = json.loads(json.dumps(cfg))
        bad["schema"] = "wrong"
        _check(c, "bad_schema" in validate_config(bad), "cfg_bad_schema")
        bad = json.loads(json.dumps(cfg))
        bad["order"] = ["alpha"]
        _check(c, "bad_order" in validate_config(bad), "cfg_bad_order")
        bad = json.loads(json.dumps(cfg))
        bad["off_limits"] = []
        _check(c, "bad_off_limits" in validate_config(bad), "cfg_empty_offlimits")
        bad = json.loads(json.dumps(cfg))
        bad["nudgers"][1]["key"] = "alpha"
        _check(c, any(p.startswith("duplicate_nudger_key") for p in validate_config(bad)), "cfg_dup_key")
        bad = json.loads(json.dumps(cfg))
        bad["pgo"]["per_action_prereg"] = False
        _check(c, "per_action_prereg_must_be_true" in validate_config(bad), "cfg_prereg_must_true")
        bad = json.loads(json.dumps(cfg))
        bad["bounded_work_sec"] = 9000
        _check(c, "bad_bounded_work_sec" in validate_config(bad), "cfg_bad_budget")
        bad = json.loads(json.dumps(cfg))
        bad["pgo"]["meta_pgo"]["arms"][1]["order"] = ["alpha"]
        _check(c, "bad_meta_arm_order:arm-alt" in validate_config(bad), "cfg_bad_arm_order")
        cfg_path = root / "cfg.json"
        write_json_atomic(cfg_path, cfg)
        loaded, csha = load_config(cfg_path)
        _check(c, loaded["arm_id"] == "arm-test" and len(csha) == 64, "load_config_sha")
        state_file = root / "state.json"
        rc = cmd_start(argparse.Namespace(config=str(cfg_path), state=str(state_file), force=False))
        _check(c, rc == 0 and state_file.exists(), "start_writes_state")
        rp = root / "cycle-receipts.jsonl"
        _check(c, rp.exists(), "start_creates_receipts")
        st = json.loads(state_file.read_text())
        _check(c, st["cycle"] == 1 and st["nudger_index"] == 0 and st["status"] == "running", "state_initial")
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            rc = cmd_next_step(argparse.Namespace(config=str(cfg_path), state=str(state_file)))
        out = json.loads(buf.getvalue())
        _check(c, rc == 0 and out["action"] == "invoke_nudger" and out["nudger"] == "alpha", "next_step_first")
        _check(c, out["off_limits"] == cfg["off_limits"] and out["already_done"] == cfg["already_done"], "offlimits_propagated")
        _check(c, out["prereg_required_if_experiment"] is True and out["prereg_schema"] == PREREG_SCHEMA, "prereg_flag_in_step")
        _check(c, out["config_sha256"] == csha and out["bounded_work_sec"] == 240, "step_carries_arm_hash")
        r1 = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="alpha", new_actions=1, executed=1, verified=1, offlimits_hits=0, wall_ms=1000, prereg_emitted=1, prereg_sha256="a" * 64, verdict="", notes="ok")
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            rc = cmd_record(r1)
        rec = json.loads(buf.getvalue())
        _check(c, rc == 0 and rec["receipt"]["executed_verified_pct"] == 100.0 and rec["receipt"]["verdict"] == "EXECUTED_VERIFIED", "record_verified")
        _check(c, rec["state"]["cycle"] == 1 and rec["state"]["nudger_index"] == 1 and rec["state"]["status"] == "running", "after_first_record")
        bad_n = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="beta", new_actions=1, executed=2, verified=1, offlimits_hits=0, wall_ms=1000, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
        try:
            cmd_record(bad_n)
            _check(c, False, "record_rejects_executed_gt_new")
        except CyclicError:
            _check(c, True, "record_rejects_executed_gt_new")
        bad_p = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="beta", new_actions=1, executed=1, verified=1, offlimits_hits=0, wall_ms=1000, prereg_emitted=1, prereg_sha256="", verdict="", notes="")
        try:
            cmd_record(bad_p)
            _check(c, False, "record_requires_prereg_sha")
        except CyclicError:
            _check(c, True, "record_requires_prereg_sha")
        bad_nud = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="alpha", new_actions=1, executed=1, verified=1, offlimits_hits=0, wall_ms=1000, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
        try:
            cmd_record(bad_nud)
            _check(c, False, "record_rejects_out_of_order_nudger")
        except CyclicError:
            _check(c, True, "record_rejects_out_of_order_nudger")
        r2 = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="beta", new_actions=2, executed=1, verified=0, offlimits_hits=1, wall_ms=2000, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            rc = cmd_record(r2)
        rec2 = json.loads(buf.getvalue())
        _check(c, rec2["receipt"]["duplicate_offlimits_hit_rate"] == 0.5 and rec2["receipt"]["verdict"] == "EXECUTED_UNVERIFIED", "record_dup_rate")
        _check(c, rec2["state"]["cycle"] == 2 and rec2["state"]["dry_cycles"] == 0 and rec2["state"]["status"] == "running", "cycle_advances")
        for nm, na in (("alpha", 1), ("beta", 0)):
            r3 = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger=nm, new_actions=na, executed=na, verified=na, offlimits_hits=0, wall_ms=500, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
            buf.seek(0)
            buf.truncate(0)
            with redirect_stdout(buf):
                rc = cmd_record(r3)
        st2 = json.loads(state_file.read_text())
        _check(c, st2["status"] == "running" and st2["cycle"] == 3, "cycle2_nonzero_continues")
        last_new = argparse.Namespace(config=str(cfg_path), state=str(state_file), nudger="alpha", new_actions=1, executed=1, verified=1, offlimits_hits=0, wall_ms=10, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            cmd_record(last_new)
        last_new.nudger = "beta"
        last_new.new_actions = 0
        last_new.executed = 0
        last_new.verified = 0
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            cmd_record(last_new)
        st3 = json.loads(state_file.read_text())
        _check(c, st3["status"] == "max_cycles_stop", "max_cycles_stop")
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            rc = cmd_next_step(argparse.Namespace(config=str(cfg_path), state=str(state_file)))
        stop_out = json.loads(buf.getvalue())
        _check(c, stop_out["action"] == "stopped" and stop_out["status"] == "max_cycles_stop", "next_step_after_stop")
        cfg0 = json.loads(json.dumps(cfg))
        cfg0["arm_id"] = "arm-zero"
        cfg0["order"] = ["alpha", "beta"]
        cfg0["pgo"]["meta_pgo"]["arms"][0]["id"] = "arm-zero"
        cfg0["dry_stop"] = {"new_actions_per_full_cycle": 0, "consecutive_dry_cycles": 1}
        cfg0_path = root / "cfg-zero.json"
        write_json_atomic(cfg0_path, cfg0)
        s0 = root / "state-zero.json"
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            cmd_start(argparse.Namespace(config=str(cfg0_path), state=str(s0), force=False))
        for nm in ("alpha", "beta"):
            z = argparse.Namespace(config=str(cfg0_path), state=str(s0), nudger=nm, new_actions=0, executed=0, verified=0, offlimits_hits=0, wall_ms=10, prereg_emitted=0, prereg_sha256="", verdict="", notes="")
            buf.seek(0)
            buf.truncate(0)
            with redirect_stdout(buf):
                cmd_record(z)
        stz = json.loads(s0.read_text())
        _check(c, stz["status"] == "dry_stop" and stz["dry_cycle_index"] == 1, "dry_stop_first_cycle")
        ppath = root / "prereg.json"
        rc = cmd_prereg(argparse.Namespace(slug="pgo-test-action", action="test action", out=str(ppath), owner="t1c", cap_usd=0.01, primary_metric="compat_score", direction="higher", min_delta=0.05, min_n=5, referee_sha="", force=False))
        pre = json.loads(ppath.read_text())
        _check(c, rc == 0 and validate_prereg_min(pre) == [], "prereg_valid")
        _check(c, pre["budget"]["cap_usd"] == 0.01 and pre["arms"][1]["role"] == "treatment", "prereg_defaults")
        try:
            cmd_prereg(argparse.Namespace(slug="pgo-test-action", action="test action", out=str(ppath), owner="t1c", cap_usd=0.01, primary_metric="m", direction="higher", min_delta=0.05, min_n=5, referee_sha="", force=False))
            _check(c, False, "prereg_refuses_overwrite")
        except CyclicError:
            _check(c, True, "prereg_refuses_overwrite")
        try:
            cmd_prereg(argparse.Namespace(slug="BAD SLUG", action="x", out=str(root / "p2.json"), owner="t1c", cap_usd=0.01, primary_metric="m", direction="higher", min_delta=0.05, min_n=5, referee_sha="", force=False))
            _check(c, False, "prereg_refuses_bad_slug")
        except CyclicError:
            _check(c, True, "prereg_refuses_bad_slug")
        rows_a = []
        rows_b = []
        for cyc in range(1, 6):
            for nm in ("alpha", "beta"):
                ya = 1 if nm == "alpha" else 0
                yb = 2 if nm == "beta" else 1
                rows_a.append({"schema": RECEIPT_SCHEMA, "cycle": cyc, "nudger": nm, "arm_id": "arm-test", "new_actions": ya, "executed": ya, "verified": ya, "offlimits_hits": 0, "wall_ms": 1000})
                rows_b.append({"schema": RECEIPT_SCHEMA, "cycle": cyc, "nudger": nm, "arm_id": "arm-alt", "new_actions": yb, "executed": yb, "verified": yb, "offlimits_hits": 0, "wall_ms": 1000})
        outm = meta_pgo({"arm-test": rows_a, "arm-alt": rows_b}, 5, 3, 1, 0.10)
        _check(c, outm["verdict"] == "PROMOTE_arm-alt" and outm["promoted_arm"] == "arm-alt", "meta_pgo_promotes_higher")
        _check(c, outm["arms"]["arm-alt"]["new_actions_per_cycle"] == 3.0 and outm["arms"]["arm-test"]["new_actions_per_cycle"] == 1.0, "meta_pgo_means")
        _check(c, len(outm["comparisons"]) == 1 and outm["comparisons"][0]["n_paired_cycles"] == 5 and outm["comparisons"][0]["mean_diff_b_minus_a"] == 2.0, "meta_pgo_pair")
        _check(c, outm["comparisons"][0]["sign_test_p"] < 0.10, "meta_pgo_sign_p")
        outm_eq = meta_pgo({"arm-test": rows_a, "arm-alt": rows_a}, 5, 3, 1, 0.10)
        _check(c, outm_eq["verdict"] == "ITERATE", "meta_pgo_tie_iterate")
        outm_ins = meta_pgo({"arm-test": rows_a[:2], "arm-alt": rows_b[:2]}, 5, 3, 1, 0.10)
        _check(c, outm_ins["verdict"] == "INSUFFICIENT", "meta_pgo_insufficient")
        zrows = [{"schema": RECEIPT_SCHEMA, "cycle": c_, "nudger": "beta", "arm_id": "arm-x", "new_actions": 0, "executed": 0, "verified": 0, "offlimits_hits": 0, "wall_ms": 100} for c_ in (1, 2, 3)]
        s = arm_summary(zrows, 3)
        _check(c, s["zero_yield_nudgers"] == ["beta"] and s["dry_cycle_index"] == 1, "arm_zero_yield_detected")
        afile = root / "armA.jsonl"
        bfile = root / "armB.jsonl"
        afile.write_text("\n".join(json.dumps(r) for r in rows_a) + "\n")
        bfile.write_text("\n".join(json.dumps(r) for r in rows_b) + "\n")
        buf.seek(0)
        buf.truncate(0)
        with redirect_stdout(buf):
            rc = cmd_meta_pgo(argparse.Namespace(arm=["arm-test=" + str(afile), "arm-alt=" + str(bfile)], min_cycles=5, drop_after_cycles=3, promote_top_n=1, alpha=0.10, out="", require_arm_match=True))
        mout = json.loads(buf.getvalue())
        _check(c, rc == 0 and mout["verdict"] == "PROMOTE_arm-alt", "meta_pgo_cli")
        _check(c, "duplicate_offlimits_hit_rate" in mout["arms"]["arm-test"] and "executed_verified_pct" in mout["arms"]["arm-test"], "meta_pgo_metrics_present")
        try:
            cmd_meta_pgo(argparse.Namespace(arm=["arm-test=" + str(afile), "arm-alt=" + str(afile)], min_cycles=5, drop_after_cycles=3, promote_top_n=1, alpha=0.10, out="", require_arm_match=True))
            _check(c, False, "meta_pgo_arm_mismatch_fails")
        except CyclicError:
            _check(c, True, "meta_pgo_arm_mismatch_fails")
        _check(c, sign_test_p([]) == 1.0 and sign_test_p([1, 1, 1, 1, 1]) == 0.0625, "sign_test_math")
        bad_led = root / "bad.jsonl"
        bad_led.write_text("not json\n")
        try:
            _read_receipts(bad_led)
            _check(c, False, "bad_receipt_line_rejected")
        except CyclicError:
            _check(c, True, "bad_receipt_line_rejected")
        _check(c, canonical_sha(pre) == canonical_sha(json.loads(json.dumps(pre))), "canonical_sha_stable")
    print("NUDGE-CYCLER SELFTEST %d/%d PASS (failed=%d)" % (c[0], c[0] + c[1], c[1]))
    return 0 if c[1] == 0 else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Nudge Cycler deterministic CLI: config, plan, cycle state machine, receipts, per-action prereg, meta-PGO")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("validate-config")
    p.add_argument("--config", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--config", required=True)
    p = sub.add_parser("start")
    p.add_argument("--config", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("next-step")
    p.add_argument("--config", required=True)
    p.add_argument("--state", required=True)
    p = sub.add_parser("record")
    p.add_argument("--config", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--nudger", required=True)
    p.add_argument("--new-actions", type=int, required=True)
    p.add_argument("--executed", type=int, default=0)
    p.add_argument("--verified", type=int, default=0)
    p.add_argument("--offlimits-hits", type=int, default=0)
    p.add_argument("--wall-ms", type=int, default=0)
    p.add_argument("--prereg-emitted", type=int, choices=(0, 1), default=0)
    p.add_argument("--prereg-sha256", default="")
    p.add_argument("--verdict", default="")
    p.add_argument("--notes", default="")
    p = sub.add_parser("prereg")
    p.add_argument("--action", required=True)
    p.add_argument("--slug", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--owner", default="t1c")
    p.add_argument("--cap-usd", type=float, default=0.01)
    p.add_argument("--primary-metric", default="compat_score")
    p.add_argument("--direction", choices=("higher", "lower"), default="higher")
    p.add_argument("--min-delta", type=float, default=0.05)
    p.add_argument("--min-n", type=int, default=5)
    p.add_argument("--referee-sha", default="")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("meta-pgo")
    p.add_argument("--arm", action="append", required=True)
    p.add_argument("--min-cycles", type=int, default=5)
    p.add_argument("--drop-after-cycles", type=int, default=3)
    p.add_argument("--promote-top-n", type=int, default=2)
    p.add_argument("--alpha", type=float, default=0.10)
    p.add_argument("--out", default="")
    p.add_argument("--require-arm-match", dest="require_arm_match", action="store_true", default=True)
    args = parser.parse_args(argv)
    if args.self_test:
        return _selftest()
    try:
        if args.cmd == "validate-config":
            return cmd_validate_config(args)
        if args.cmd == "plan":
            return cmd_plan(args)
        if args.cmd == "start":
            return cmd_start(args)
        if args.cmd == "next-step":
            return cmd_next_step(args)
        if args.cmd == "record":
            return cmd_record(args)
        if args.cmd == "prereg":
            return cmd_prereg(args)
        if args.cmd == "meta-pgo":
            return cmd_meta_pgo(args)
        parser.print_help()
        return 2
    except CyclicError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 3


if __name__ == "__main__":
    sys.exit(main())
