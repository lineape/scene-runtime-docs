"""social_pgo.py - deterministic relationship PGO scorer for any agent group.

Input: JSONL of metadata-only exchange rows. Row schema social-edge-row/1 (legacy alias deputy-edge-row/1):
  schema (optional), ts (ISO UTC), from, to, kind (request|result|draft|status|verdict|gather|ping|escalate|other),
  bytes (int >= 0), outcome (optional id grouping rows of one unit of work), window (baseline|treatment),
  turns (int, optional), idle (bool, optional), latency_sec (num, optional), pointer_only (bool, optional),
  expected_route (bool, optional), value (float 0..1, optional), closed (bool, optional), stale (bool, optional),
  violation (int, optional), hard_gate_miss (int, optional), true_gate (bool, optional for escalate rows).

Config (optional JSON, schema social-pgo-config/1):
  group (name), origin_agents (list of agent-name prefixes treated as the hub/lead),
  draft_owner_agents (list of prefixes owning draft rows), caps_by_kind, default_cap_bytes,
  weights {w:{...}, v:{...}}, promote {work_factor, value_slack, min_outcomes}.

Output: per-window dials, Work Index W (lower better), Value V (higher better), delta and verdict
PROMOTE / ITERATE / INSUFFICIENT / REVERT_BLOCK. Rows carry no message bodies.

Pure Python 3 stdlib. Run python3 -B -O -W error.
"""
import argparse
import hashlib
import json
import math
import statistics
import sys
import tempfile
from pathlib import Path

SCHEMA = "social-pgo-score/1"
CONFIG_SCHEMA = "social-pgo-config/1"
ROW_SCHEMA = "social-edge-row/1"
LEGACY_ROW_SCHEMA = "deputy-edge-row/1"
DEFAULT_CAP_BYTES_BY_KIND = {"draft": 1200, "status": 1200, "verdict": 1200, "gather": 1200, "request": 1200, "result": 1200, "ping": 1200}
DEFAULT_CAP_BYTES = 1800
DEFAULT_W_WEIGHTS = {"msgs_per_outcome": 0.30, "kbytes_per_outcome": 0.20, "idle_share": 0.15, "turns_per_outcome": 0.20, "origin_share": 0.15}
DEFAULT_V_WEIGHTS = {"close_rate": 0.35, "value_per_outcome": 0.25, "stale_free": 0.20, "escalation_precision": 0.20}
DEFAULT_PROMOTE = {"work_factor": 0.80, "value_slack": 0.02, "min_outcomes": 5}
DEFAULT_OUTCOME_REGISTRY = []
DEFAULT_ORIGIN_AGENTS = ["lead", "t1c"]
DEFAULT_DRAFT_OWNERS = ["comms", "deputy-comms"]
DENIED_BODY_KEYS = {"body", "message", "text", "content", "raw", "prompt", "transcript"}
AUDIT_SCHEMA = "social-pgo-audit/1"
BASELINE_SEAL_SCHEMA = "social-pgo-baseline-seal/1"
DEFAULT_HARDENING = {
    "enabled": True,
    "require_independent_audit": False,
    "matched_pairs": True,
    "min_relative_w_saving_ci_lower": 0.20,
    "quality_floors": {},
    "require_sealed_baseline": False,
    "per_edge_primary": False,
    "primary_edge": None,
}
DEFAULT_JUDGE = {"weekly_cap_usd": 0.05, "experiment_caps_usd": {}}
T_ONE_SIDED_95 = {1: 6.314, 2: 2.920, 3: 2.353, 4: 2.132, 5: 2.015, 6: 1.943, 7: 1.895, 8: 1.860, 9: 1.833, 10: 1.812, 11: 1.796, 12: 1.782, 13: 1.771, 14: 1.761, 15: 1.753, 16: 1.746, 17: 1.740, 18: 1.734, 19: 1.729, 20: 1.725, 21: 1.721, 22: 1.717, 23: 1.714, 24: 1.711, 25: 1.708, 26: 1.706, 27: 1.703, 28: 1.701, 29: 1.699, 30: 1.697}
QUALITY_FLOOR_KEYS = ("close_rate", "stale_free", "true_gate_recall", "value_per_outcome", "escalation_precision")


def _canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


SEAL_EXCLUDE_FIELDS = {"value", "closed", "stale", "violation", "hard_gate_miss", "true_gate", "gate_event", "escalated"}


def _strip_private(row):
    return {k: v for k, v in row.items() if not str(k).startswith("_")}


def _seal_row(row):
    return {k: v for k, v in row.items() if not str(k).startswith("_") and k not in SEAL_EXCLUDE_FIELDS}


def default_config():
    return {
        "schema": CONFIG_SCHEMA,
        "group": "example-group",
        "origin_agents": list(DEFAULT_ORIGIN_AGENTS),
        "draft_owner_agents": list(DEFAULT_DRAFT_OWNERS),
        "caps_by_kind": dict(DEFAULT_CAP_BYTES_BY_KIND),
        "default_cap_bytes": DEFAULT_CAP_BYTES,
        "weights": {"w": dict(DEFAULT_W_WEIGHTS), "v": dict(DEFAULT_V_WEIGHTS)},
        "promote": dict(DEFAULT_PROMOTE),
        "outcome_registry": list(DEFAULT_OUTCOME_REGISTRY),
        "hardening": {**DEFAULT_HARDENING, "quality_floors": {}},
        "judge": {"weekly_cap_usd": DEFAULT_JUDGE["weekly_cap_usd"], "experiment_caps_usd": {}},
    }


def load_config(path):
    cfg = default_config()
    if not path:
        return cfg
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("config must be a JSON object")
    if raw.get("schema") not in (None, CONFIG_SCHEMA):
        raise ValueError("unexpected config schema")
    if "group" in raw:
        if not isinstance(raw["group"], str) or not raw["group"]:
            raise ValueError("config group must be a non-empty string")
        cfg["group"] = raw["group"]
    for key in ("origin_agents", "draft_owner_agents"):
        if key in raw:
            val = raw[key]
            if not isinstance(val, list) or not all(isinstance(x, str) and x for x in val):
                raise ValueError("config %s must be a list of non-empty strings" % key)
            cfg[key] = list(val)
    if "caps_by_kind" in raw:
        if not isinstance(raw["caps_by_kind"], dict):
            raise ValueError("caps_by_kind must be an object")
        for k, v in raw["caps_by_kind"].items():
            if not isinstance(k, str) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                raise ValueError("bad cap for kind %r" % k)
            cfg["caps_by_kind"][k] = int(v)
    if "default_cap_bytes" in raw:
        v = raw["default_cap_bytes"]
        if not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError("bad default_cap_bytes")
        cfg["default_cap_bytes"] = int(v)
    if "weights" in raw:
        weights = raw["weights"]
        if not isinstance(weights, dict):
            raise ValueError("weights must be an object")
        for wkey, defs in (("w", DEFAULT_W_WEIGHTS), ("v", DEFAULT_V_WEIGHTS)):
            if wkey in weights:
                sub = weights[wkey]
                if not isinstance(sub, dict) or set(sub) != set(defs):
                    raise ValueError("weights.%s keys must equal %s" % (wkey, sorted(defs)))
                total = 0.0
                for k, v in sub.items():
                    if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                        raise ValueError("bad weight %s.%s" % (wkey, k))
                    total += float(v)
                if abs(total - 1.0) > 1e-6:
                    raise ValueError("weights.%s must sum to 1.0" % wkey)
                cfg["weights"][wkey] = {k: float(v) for k, v in sub.items()}
    if "outcome_registry" in raw:
        reg = raw["outcome_registry"]
        if not isinstance(reg, list) or not all(isinstance(x, str) and x for x in reg):
            raise ValueError("outcome_registry must be a list of non-empty strings")
        cfg["outcome_registry"] = list(reg)
    if "promote" in raw:
        pr = raw["promote"]
        if not isinstance(pr, dict):
            raise ValueError("promote must be an object")
        for k in DEFAULT_PROMOTE:
            if k in pr:
                v = pr[k]
                if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                    raise ValueError("bad promote.%s" % k)
                cfg["promote"][k] = float(v) if k != "min_outcomes" else int(v)
    if "hardening" in raw:
        h = raw["hardening"]
        if not isinstance(h, dict):
            raise ValueError("hardening must be an object")
        for k in DEFAULT_HARDENING:
            if k not in h:
                continue
            v = h[k]
            if k in ("enabled", "require_independent_audit", "matched_pairs", "require_sealed_baseline", "per_edge_primary"):
                if not isinstance(v, bool):
                    raise ValueError("hardening.%s must be bool" % k)
                cfg["hardening"][k] = v
            elif k == "min_relative_w_saving_ci_lower":
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > 1:
                    raise ValueError("bad hardening.min_relative_w_saving_ci_lower")
                cfg["hardening"][k] = float(v)
            elif k == "quality_floors":
                if not isinstance(v, dict):
                    raise ValueError("hardening.quality_floors must be an object")
                floors = {}
                for fk, fv in v.items():
                    if fk not in QUALITY_FLOOR_KEYS or isinstance(fv, bool) or not isinstance(fv, (int, float)) or not math.isfinite(fv) or fv < 0 or fv > 1:
                        raise ValueError("bad quality floor %r" % fk)
                    floors[fk] = float(fv)
                cfg["hardening"]["quality_floors"] = floors
            elif k == "primary_edge":
                if v is not None and (not isinstance(v, str) or not v):
                    raise ValueError("hardening.primary_edge must be null or a non-empty string")
                cfg["hardening"]["primary_edge"] = v
    if "judge" in raw:
        j = raw["judge"]
        if not isinstance(j, dict):
            raise ValueError("judge must be an object")
        cap = j.get("weekly_cap_usd", DEFAULT_JUDGE["weekly_cap_usd"])
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or not math.isfinite(cap) or cap < 0:
            raise ValueError("bad judge.weekly_cap_usd")
        caps_raw = j.get("experiment_caps_usd", {})
        if not isinstance(caps_raw, dict):
            raise ValueError("judge.experiment_caps_usd must be an object")
        caps = {}
        total = 0.0
        for name, val in caps_raw.items():
            if not isinstance(name, str) or not name or isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
                raise ValueError("bad judge experiment cap %r" % name)
            caps[name] = float(val)
            total += float(val)
        if total > float(cap) + 1e-9:
            raise ValueError("sum(judge.experiment_caps_usd) exceeds judge.weekly_cap_usd")
        cfg["judge"] = {"weekly_cap_usd": float(cap), "experiment_caps_usd": caps}
    return cfg


def check_judge_budget(spent_usd, planned_usd, cfg=None, experiment=None, stop_flag_active=False):
    cfg = cfg or default_config()
    j = cfg.get("judge") or {}
    cap = float(j.get("weekly_cap_usd", 0.0))
    caps = j.get("experiment_caps_usd") or {}
    if stop_flag_active:
        return False, "stop_flag_active"
    for value in (spent_usd, planned_usd):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            return False, "bad_budget_numbers"
    if float(spent_usd) + float(planned_usd) > cap + 1e-9:
        return False, "weekly_cap_exceeded"
    if experiment is not None:
        if experiment not in caps:
            return False, "experiment_not_registered"
        if float(planned_usd) > caps[experiment] + 1e-9:
            return False, "experiment_cap_exceeded"
    return True, "ok"


def load_audit(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema") != AUDIT_SCHEMA:
        raise ValueError("unexpected audit schema")
    entries = raw.get("entries")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("audit entries missing")
    digest = raw.get("entries_sha256")
    if not isinstance(digest, str) or digest != _sha256_text(_canonical_json(entries)):
        raise ValueError("audit entries_sha256 mismatch")
    if "artifacts" in raw:
        files = raw.get("artifacts")
        if not isinstance(files, list) or raw.get("artifacts_sha256") != _sha256_text(_canonical_json(files)):
            raise ValueError("audit artifacts_sha256 mismatch")
    return raw


def apply_audit(rows, audit):
    entries = audit["entries"]
    out = []
    matched = 0
    for r in rows:
        nr = dict(r)
        key = None
        if nr.get("id") is not None and ("id:" + str(nr["id"])) in entries:
            key = "id:" + str(nr["id"])
        elif nr.get("id") is not None and str(nr["id"]) in entries:
            key = str(nr["id"])
        elif ("%s:%s" % (nr.get("window", "baseline"), nr.get("outcome"))) in entries:
            key = "%s:%s" % (nr.get("window", "baseline"), nr.get("outcome"))
        elif nr.get("outcome") is not None and str(nr["outcome"]) in entries:
            key = str(nr["outcome"])
        if key is None:
            nr["_audit_matched"] = False
            out.append(nr)
            continue
        ent = entries[key]
        if not isinstance(ent, dict):
            raise ValueError("audit entry not object: %s" % key)
        for fld in ("value", "closed", "stale", "violation", "hard_gate_miss", "true_gate", "gate_event", "escalated"):
            if fld in ent:
                nr[fld] = ent[fld]
        if "value" not in ent:
            nr["value"] = 0.0
        nr["_audit_matched"] = True
        matched += 1
        out.append(nr)
    return out, matched


def seal_baseline(rows, cfg=None, sealed_utc=None):
    cfg = cfg or default_config()
    brows = window_rows(rows, "baseline")
    digest = _sha256_text("\n".join(_canonical_json(_seal_row(r)) for r in brows))
    w = compute_window(brows, cfg)
    return {
        "schema": BASELINE_SEAL_SCHEMA,
        "group": cfg.get("group"),
        "sealed_utc": sealed_utc or "unspecified",
        "baseline_rows_sha256": digest,
        "n_rows": len(brows),
        "n_outcomes": w.get("outcomes"),
        "W0": w.get("work_index"),
        "V0": w.get("value_index"),
    }


def load_baseline_seal(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("schema") != BASELINE_SEAL_SCHEMA:
        raise ValueError("unexpected baseline seal schema")
    for k in ("baseline_rows_sha256", "n_rows", "n_outcomes"):
        if k not in raw:
            raise ValueError("baseline seal missing %s" % k)
    return raw


def verify_baseline_seal(seal, rows):
    brows = window_rows(rows, "baseline")
    digest = _sha256_text("\n".join(_canonical_json(_seal_row(r)) for r in brows))
    return digest == seal.get("baseline_rows_sha256") and len(brows) == int(seal.get("n_rows", -1))


def _edge_key(r):
    return "%s->%s" % (r.get("from"), r.get("to"))


def _outcome_w(rows, cfg):
    w_weights = cfg["weights"]["w"]
    n = len(rows)
    if n == 0:
        return None
    total_bytes = sum(float(r.get("bytes", 0)) for r in rows)
    idle_share = sum(1 for r in rows if r.get("idle")) / n
    turns_sum = sum(float(r.get("turns", 1)) for r in rows)
    origin_share = sum(1 for r in rows if is_origin(r.get("from", ""), cfg)) / n
    ex = {
        "msgs_per_outcome": min(2.0, n / 4.0),
        "kbytes_per_outcome": min(2.0, (total_bytes / 1024.0) / 8.0),
        "idle_share": min(2.0, idle_share * 2.0),
        "turns_per_outcome": min(2.0, turns_sum / 8.0),
        "origin_share": min(2.0, origin_share),
    }
    return sum(w_weights[k] * ex[k] for k in w_weights)


def matched_pair_stats(brows, trows, cfg):
    b = {}
    t = {}
    for r in brows:
        if r.get("outcome") is not None:
            b.setdefault(str(r["outcome"]), []).append(r)
    for r in trows:
        if r.get("outcome") is not None:
            t.setdefault(str(r["outcome"]), []).append(r)
    ids = sorted(set(b) & set(t))
    savings = []
    wins = losses = ties = 0
    for oid in ids:
        wb = _outcome_w(b[oid], cfg)
        wt = _outcome_w(t[oid], cfg)
        if wb is None or wt is None:
            continue
        s = 0.0 if wb <= 0 else (wb - wt) / wb
        savings.append(s)
        if s > 1e-12:
            wins += 1
        elif s < -1e-12:
            losses += 1
        else:
            ties += 1
    n = len(savings)
    if n == 0:
        return {"pairs": 0, "mean_saving": None, "sd": None, "ci_lower_95": None, "wins": 0, "losses": 0, "ties": 0}
    mean = sum(savings) / n
    if n == 1:
        return {"pairs": 1, "mean_saving": round(mean, 4), "sd": None, "ci_lower_95": None, "wins": wins, "losses": losses, "ties": ties}
    sd = math.sqrt(sum((x - mean) ** 2 for x in savings) / (n - 1))
    tcrit = T_ONE_SIDED_95.get(n - 1, 1.645)
    ci_lower = round(mean - tcrit * sd / math.sqrt(n), 4)
    return {"pairs": n, "mean_saving": round(mean, 4), "sd": round(sd, 4), "ci_lower_95": ci_lower, "wins": wins, "losses": losses, "ties": ties}


def true_gate_recall(rows):
    gate_rows = [r for r in rows if r.get("gate_event") is True]
    if not gate_rows:
        return None
    escalated = sum(1 for r in gate_rows if bool(r.get("escalated", r.get("kind") == "escalate")))
    return escalated / len(gate_rows)


def floors_check(treat, cfg):
    h = cfg.get("hardening") or {}
    floors = h.get("quality_floors") or {}
    if not floors:
        return True, []
    qual = treat.get("quality") or {}
    reasons = []
    for k, minv in floors.items():
        val = qual.get(k)
        if val is None:
            reasons.append("floor_missing:%s" % k)
        elif float(val) < float(minv) - 1e-9:
            reasons.append("floor_fail:%s=%.4f<%.2f" % (k, float(val), float(minv)))
    return len(reasons) == 0, reasons


def cap_for(kind, cfg=None):
    cfg = cfg or default_config()
    return cfg["caps_by_kind"].get(kind, cfg["default_cap_bytes"])


def is_origin(agent, cfg):
    name = str(agent)
    return any(name.startswith(prefix) for prefix in cfg["origin_agents"])


def is_draft_owner(agent, cfg):
    name = str(agent)
    return any(name.startswith(prefix) for prefix in cfg["draft_owner_agents"])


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
                raise ValueError("line %d invalid json: %s" % (i, exc)) from None
            if not isinstance(row, dict):
                raise ValueError("line %d not an object" % i)
            for key in ("ts", "from", "to", "kind"):
                if not isinstance(row.get(key), str) or not row.get(key):
                    raise ValueError("line %d missing %s" % (i, key))
            schema = row.get("schema")
            if schema is not None and schema not in (ROW_SCHEMA, LEGACY_ROW_SCHEMA):
                raise ValueError("line %d unsupported schema %r" % (i, schema))
            bad = DENIED_BODY_KEYS.intersection(row.keys())
            if bad:
                raise ValueError("line %d carries denied content key %s" % (i, sorted(bad)[0]))
            b = row.get("bytes", 0)
            if not isinstance(b, (int, float)) or not math.isfinite(b) or b < 0:
                raise ValueError("line %d bad bytes" % i)
            rows.append(row)
    return rows


def window_rows(rows, window):
    return [r for r in rows if r.get("window", "baseline") == window]


def median_or_none(values):
    return statistics.median(values) if values else None


def _hard_dials(rows):
    def _sum(key):
        total = 0
        for r in rows:
            v = r.get(key, 0)
            if isinstance(v, bool):
                total += 1 if v else 0
            elif isinstance(v, (int, float)) and math.isfinite(v):
                total += int(v)
        return total
    return {"single_writer_violations": _sum("violation"), "hard_gate_misses": _sum("hard_gate_miss")}


def compute_window(rows, cfg):
    n = len(rows)
    if n == 0:
        return {"n": 0, "outcomes": 0, "work_index": None, "value_index": None, "dials": _hard_dials(rows),
                "insufficient": True, "unattributed_rows": 0, "insufficient_reason": "empty_window",
                "telemetry_ok": False, "telemetry_reasons": ["empty_window"]}
    w_weights = cfg["weights"]["w"]
    v_weights = cfg["weights"]["v"]
    min_outcomes = int(cfg["promote"]["min_outcomes"])
    outcomes = {}
    unattributed = 0
    for r in rows:
        oid = r.get("outcome")
        if oid is None:
            unattributed += 1
            continue
        outcomes.setdefault(str(oid), []).append(r)
    n_outcomes = len(outcomes)
    telemetry_reasons = []
    if n_outcomes == 0:
        telemetry_reasons.append("no_outcome_ids")
    hard_missing = sum(1 for r in rows if "violation" not in r or "hard_gate_miss" not in r
                       or isinstance(r.get("violation"), bool) or isinstance(r.get("hard_gate_miss"), bool))
    if hard_missing:
        telemetry_reasons.append("hard_dial_fields_missing:%d" % hard_missing)
    strict = bool((cfg.get("hardening") or {}).get("enabled", True))
    if strict:
        stale_missing = sum(1 for r in rows if "stale" not in r or not isinstance(r.get("stale"), bool))
        if stale_missing:
            telemetry_reasons.append("stale_field_missing:%d" % stale_missing)
        audit_missing = sum(1 for r in rows if r.get("_audit_matched") is False)
        if audit_missing:
            telemetry_reasons.append("audit_missing_rows:%d" % audit_missing)
    registry = cfg.get("outcome_registry") if isinstance(cfg.get("outcome_registry"), list) else []
    if registry:
        unknown = sorted({str(o) for o in outcomes if str(o) not in set(registry)})
        if unknown:
            telemetry_reasons.append("outcome_not_in_registry:" + ",".join(unknown[:4]))
    n_outcomes_safe = max(1, n_outcomes)
    msgs_per_outcome = n / n_outcomes_safe
    total_bytes = sum(float(r.get("bytes", 0)) for r in rows)
    kbytes_per_outcome = (total_bytes / 1024.0) / n_outcomes_safe
    idle_share = sum(1 for r in rows if r.get("idle")) / n
    turns_sum = sum(float(r.get("turns", 1)) for r in rows)
    turns_per_outcome = turns_sum / n_outcomes_safe
    origin_count = sum(1 for r in rows if is_origin(r.get("from", ""), cfg))
    origin_share = origin_count / n
    w_excess = {
        "msgs_per_outcome": min(2.0, msgs_per_outcome / 4.0),
        "kbytes_per_outcome": min(2.0, kbytes_per_outcome / 8.0),
        "idle_share": min(2.0, idle_share * 2.0),
        "turns_per_outcome": min(2.0, turns_per_outcome / 8.0),
        "origin_share": min(2.0, origin_share),
    }
    work_index = round(sum(w_weights[k] * w_excess[k] for k in w_weights), 4)
    closed = sum(1 for oid, rs in outcomes.items() if any(bool(r.get("closed", True)) for r in rs))
    close_rate = closed / n_outcomes_safe if n_outcomes else 0.0
    values = [float(r.get("value", 0.0)) for r in rows if r.get("value") is not None]
    value_per_outcome = min(1.0, (sum(values) / n_outcomes_safe) if values else 0.0)
    stale_flags = [r.get("stale") for r in rows if "stale" in r]
    stale_complete = bool(rows) and len(stale_flags) == len(rows) and all(isinstance(s, bool) for s in stale_flags)
    stale_free = (1.0 - (sum(1 for s in stale_flags if s) / len(stale_flags))) if stale_complete else None
    esc_rows = [r for r in rows if r.get("kind") == "escalate"]
    if esc_rows:
        gate_flags = [r.get("true_gate") for r in esc_rows]
        if all(isinstance(g, bool) for g in gate_flags):
            escalation_precision = sum(1 for g in gate_flags if g) / len(esc_rows)
        else:
            escalation_precision = None
    else:
        escalation_precision = None
    value_parts = {
        "close_rate": close_rate,
        "value_per_outcome": value_per_outcome,
        "stale_free": stale_free,
        "escalation_precision": escalation_precision,
    }
    present = [k for k in v_weights if value_parts.get(k) is not None]
    v_weight_sum = sum(float(v_weights[k]) for k in present)
    value_index = round(sum(float(v_weights[k]) * value_parts[k] for k in present) / v_weight_sum, 4) if v_weight_sum > 0 else None
    over_cap = sum(1 for r in rows if float(r.get("bytes", 0)) > cap_for(r.get("kind", ""), cfg))
    pointer_flags = [bool(r.get("pointer_only")) for r in rows if "pointer_only" in r]
    pointer_share = (sum(1 for p in pointer_flags if p) / len(pointer_flags)) if pointer_flags else None
    route_flags = [bool(r.get("expected_route")) for r in rows if "expected_route" in r]
    route_fidelity = (sum(1 for p in route_flags if p) / len(route_flags)) if route_flags else None
    drafts = [r for r in rows if r.get("kind") == "draft"]
    if drafts:
        owned = sum(1 for r in drafts if is_draft_owner(r.get("from", ""), cfg))
        draft_ownership = owned / len(drafts)
    else:
        draft_ownership = None
    latencies = [float(r["latency_sec"]) for r in rows if r.get("latency_sec") is not None]
    by_edge = {}
    for r in rows:
        key = "%s->%s" % (r.get("from"), r.get("to"))
        by_edge[key] = by_edge.get(key, 0) + 1
    dials = {
        "envelope_discipline": round(1.0 - over_cap / n, 4),
        "idle_discipline": round(1.0 - idle_share, 4),
        "draft_ownership": None if draft_ownership is None else round(draft_ownership, 4),
        "pointer_hygiene": None if pointer_share is None else round(pointer_share, 4),
        "route_fidelity": None if route_fidelity is None else round(route_fidelity, 4),
        "single_writer_violations": _hard_dials(rows)["single_writer_violations"],
        "hard_gate_misses": _hard_dials(rows)["hard_gate_misses"],
    }
    return {
        "n": n,
        "outcomes": n_outcomes,
        "messages_per_outcome": round(msgs_per_outcome, 4),
        "kbytes_per_outcome": round(kbytes_per_outcome, 4),
        "idle_share": round(idle_share, 4),
        "origin_share": round(origin_share, 4),
        "median_envelope_bytes": median_or_none([float(r.get("bytes", 0)) for r in rows]),
        "p50_latency_sec": median_or_none(latencies),
        "p90_latency_sec": (sorted(latencies)[min(len(latencies) - 1, int(math.ceil(0.9 * len(latencies))) - 1)] if latencies else None),
        "work_index": work_index,
        "value_index": value_index,
        "value_parts": {k: (None if v is None else round(v, 4)) for k, v in value_parts.items()},
        "w_excess": {k: round(v, 4) for k, v in w_excess.items()},
        "dials": dials,
        "by_edge": by_edge,
        "unattributed_rows": unattributed,
        "insufficient": (n_outcomes < min_outcomes) or unattributed > 0,
        "insufficient_reason": ("unattributed_rows>0" if unattributed > 0 else ("zero_outcomes" if n_outcomes == 0 else None)),
        "telemetry_ok": len(telemetry_reasons) == 0,
        "telemetry_reasons": telemetry_reasons,
        "quality": {
            "close_rate": round(close_rate, 4),
            "stale_free": None if stale_free is None else round(stale_free, 4),
            "true_gate_recall": None if true_gate_recall(rows) is None else round(true_gate_recall(rows), 4),
        },
    }


def verdict(base, treat, cfg, pairs=None, floors_ok=True, floors_reasons=None):
    pr = cfg["promote"]
    h = cfg.get("hardening") or {}
    hardening_enabled = bool(h.get("enabled", True))
    min_outcomes = int(pr["min_outcomes"])
    bd = base.get("dials") or {}
    td = treat.get("dials") or {}
    hard_fail = (int(bd.get("single_writer_violations", 0) or 0) + int(td.get("single_writer_violations", 0) or 0) > 0) or (
        int(bd.get("hard_gate_misses", 0) or 0) + int(td.get("hard_gate_misses", 0) or 0) > 0
    )
    if hard_fail:
        return "REVERT_BLOCK", "hard dial failed: single_writer_violations or hard_gate_misses > 0"
    if base.get("n", 0) == 0 or treat.get("n", 0) == 0:
        return "REVERT_BLOCK", "telemetry missing: empty baseline or treatment window"
    t_reasons = list(base.get("telemetry_reasons") or []) + list(treat.get("telemetry_reasons") or [])
    if base.get("telemetry_ok") is False or treat.get("telemetry_ok") is False or t_reasons:
        return "REVERT_BLOCK", "telemetry incomplete: " + ",".join(sorted(set(t_reasons))[:4] or ["unknown"])
    if base.get("insufficient") or treat.get("insufficient"):
        reason = "fewer than %d outcomes in a window" % min_outcomes
        for side in (base, treat):
            if side.get("insufficient_reason"):
                reason = reason + " (" + str(side.get("insufficient_reason")) + ")"
                break
        return "INSUFFICIENT", reason
    if hardening_enabled and h.get("matched_pairs", True):
        pairs = pairs or {}
        n_pairs = int(pairs.get("pairs") or 0)
        if n_pairs < min_outcomes:
            return "INSUFFICIENT", "matched pairs %d < %d" % (n_pairs, min_outcomes)
        ci = pairs.get("ci_lower_95")
        thr = float(h.get("min_relative_w_saving_ci_lower", 0.20))
        if ci is None or float(ci) < thr:
            return "INSUFFICIENT", "relative W saving one-sided 95%% CI lower %s < %.2f" % (
                "None" if ci is None else "%.4f" % float(ci), thr)
    if hardening_enabled and not floors_ok:
        return "ITERATE", "quality floor failed: " + "; ".join(floors_reasons or [])
    wb = base["work_index"]
    wt = treat["work_index"]
    vb = base["value_index"]
    vt = treat["value_index"]
    work_factor = float(pr["work_factor"])
    value_slack = float(pr["value_slack"])
    w_improved = wb is not None and wt is not None and wb > 0 and wt <= work_factor * wb
    v_ok = vb is not None and vt is not None and vt >= vb - value_slack
    if w_improved and v_ok:
        return "PROMOTE", "work_index down %.1f%% (threshold %.0f%%) and value_index within %.2f" % (
            (1.0 - wt / wb) * 100.0, (1.0 - work_factor) * 100.0, value_slack)
    reasons = []
    if not w_improved:
        reasons.append("work_index reduction below threshold (%.4f -> %.4f)" % (wb if wb is not None else -1, wt if wt is not None else -1))
    if not v_ok:
        reasons.append("value_index dropped more than %.2f (%.4f -> %.4f)" % (value_slack, vb if vb is not None else -1, vt if vt is not None else -1))
    return "ITERATE", "; ".join(reasons)


def _window_summary(w):
    return {
        "n": w.get("n"), "outcomes": w.get("outcomes"),
        "work_index": w.get("work_index"), "value_index": w.get("value_index"),
        "quality": w.get("quality"), "dials": w.get("dials"),
        "telemetry_ok": w.get("telemetry_ok"), "telemetry_reasons": w.get("telemetry_reasons"),
        "insufficient": w.get("insufficient"), "insufficient_reason": w.get("insufficient_reason"),
        "unattributed_rows": w.get("unattributed_rows"),
    }


def _delta(base, treat):
    delta = {}
    if base.get("work_index") is not None and treat.get("work_index") is not None:
        delta["work_index"] = round(treat["work_index"] - base["work_index"], 4)
        delta["work_pct"] = round((treat["work_index"] / base["work_index"] - 1.0) * 100.0, 2) if base["work_index"] else None
    if base.get("value_index") is not None and treat.get("value_index") is not None:
        delta["value_index"] = round(treat["value_index"] - base["value_index"], 4)
    return delta


def _base_result(cfg):
    return {
        "schema": SCHEMA,
        "row_schema": ROW_SCHEMA,
        "group": cfg.get("group"),
        "origin_agents": list(cfg["origin_agents"]),
        "draft_owner_agents": list(cfg["draft_owner_agents"]),
        "weights": cfg["weights"],
        "promote_rule": cfg["promote"],
        "hardening": cfg.get("hardening"),
        "judge": cfg.get("judge"),
    }


def score_rows(rows, cfg=None, audit=None, baseline_seal=None):
    cfg = cfg or default_config()
    h = cfg.get("hardening") or {}
    hardening_enabled = bool(h.get("enabled", True))
    audit_status = {"provided": audit is not None, "required": bool(h.get("require_independent_audit")), "matched_rows": None}
    seal_status = {"provided": baseline_seal is not None, "required": bool(h.get("require_sealed_baseline")), "valid": None}
    if audit is not None:
        rows, matched = apply_audit(rows, audit)
        audit_status["matched_rows"] = matched
    if hardening_enabled and h.get("require_independent_audit") and audit is None:
        out = _base_result(cfg)
        out["audit"] = audit_status
        out["baseline_seal"] = seal_status
        out["baseline"] = compute_window(window_rows(rows, "baseline"), cfg)
        out["treatment"] = compute_window(window_rows(rows, "treatment"), cfg)
        out["delta"] = {}
        out["verdict"] = "REVERT_BLOCK"
        out["verdict_reason"] = "independent audit required but missing"
        return out
    if baseline_seal is not None:
        valid = verify_baseline_seal(baseline_seal, rows)
        seal_status["valid"] = valid
        if not valid:
            out = _base_result(cfg)
            out["audit"] = audit_status
            out["baseline_seal"] = seal_status
            out["baseline"] = compute_window(window_rows(rows, "baseline"), cfg)
            out["treatment"] = compute_window(window_rows(rows, "treatment"), cfg)
            out["delta"] = {}
            out["verdict"] = "REVERT_BLOCK"
            out["verdict_reason"] = "baseline seal mismatch: baseline rows changed after seal"
            return out
    elif hardening_enabled and h.get("require_sealed_baseline"):
        out = _base_result(cfg)
        out["audit"] = audit_status
        out["baseline_seal"] = seal_status
        out["baseline"] = compute_window(window_rows(rows, "baseline"), cfg)
        out["treatment"] = compute_window(window_rows(rows, "treatment"), cfg)
        out["delta"] = {}
        out["verdict"] = "REVERT_BLOCK"
        out["verdict_reason"] = "sealed baseline required but missing"
        return out
    base_rows = window_rows(rows, "baseline")
    treat_rows = window_rows(rows, "treatment")
    out = _base_result(cfg)
    out["audit"] = audit_status
    out["baseline_seal"] = seal_status
    pooled_base = compute_window(base_rows, cfg)
    pooled_treat = compute_window(treat_rows, cfg)
    pooled_pairs = matched_pair_stats(base_rows, treat_rows, cfg) if hardening_enabled and h.get("matched_pairs", True) else None
    pooled_floors_ok, pooled_floor_reasons = floors_check(pooled_treat, cfg)
    pooled_verdict, pooled_reason = verdict(pooled_base, pooled_treat, cfg, pairs=pooled_pairs, floors_ok=pooled_floors_ok, floors_reasons=pooled_floor_reasons)
    out["pooled"] = {
        "baseline": _window_summary(pooled_base), "treatment": _window_summary(pooled_treat),
        "delta": _delta(pooled_base, pooled_treat), "pairs": pooled_pairs, "quality": pooled_treat.get("quality"),
        "verdict": pooled_verdict, "verdict_reason": pooled_reason,
    }
    per_edge = {}
    if hardening_enabled and h.get("per_edge_primary"):
        edges = sorted({_edge_key(r) for r in base_rows} | {_edge_key(r) for r in treat_rows})
        for e in edges:
            eb = [r for r in base_rows if _edge_key(r) == e]
            et = [r for r in treat_rows if _edge_key(r) == e]
            wb = compute_window(eb, cfg)
            wt = compute_window(et, cfg)
            prs = matched_pair_stats(eb, et, cfg) if h.get("matched_pairs", True) else None
            fok, frs = floors_check(wt, cfg)
            vd, vr = verdict(wb, wt, cfg, pairs=prs, floors_ok=fok, floors_reasons=frs)
            per_edge[e] = {"baseline": _window_summary(wb), "treatment": _window_summary(wt), "delta": _delta(wb, wt), "pairs": prs, "verdict": vd, "verdict_reason": vr}
        primary_edge = h.get("primary_edge")
        if primary_edge is None:
            candidates = [e for e in edges if (per_edge[e]["pairs"] or {}).get("pairs", 0) > 0]
            primary_edge = sorted(candidates, key=lambda e: (-(per_edge[e]["pairs"] or {}).get("pairs", 0), e))[0] if candidates else None
        if primary_edge is None or primary_edge not in per_edge:
            out["baseline"] = pooled_base
            out["treatment"] = pooled_treat
            out["delta"] = _delta(pooled_base, pooled_treat)
            out["pairs"] = pooled_pairs
            out["quality"] = pooled_treat.get("quality")
            out["per_edge"] = per_edge
            out["primary"] = {"edge": primary_edge, "verdict": "INSUFFICIENT", "verdict_reason": "no matched pairs on any edge"}
            out["verdict"] = "INSUFFICIENT"
            out["verdict_reason"] = "no matched pairs on any edge"
            return out
        eb = [r for r in base_rows if _edge_key(r) == primary_edge]
        et = [r for r in treat_rows if _edge_key(r) == primary_edge]
        pb = compute_window(eb, cfg)
        pt = compute_window(et, cfg)
        p_pairs = matched_pair_stats(eb, et, cfg) if h.get("matched_pairs", True) else None
        p_fok, p_frs = floors_check(pt, cfg)
        p_vd, p_vr = verdict(pb, pt, cfg, pairs=p_pairs, floors_ok=p_fok, floors_reasons=p_frs)
        out["baseline"] = pb
        out["treatment"] = pt
        out["delta"] = _delta(pb, pt)
        out["pairs"] = p_pairs
        out["quality"] = pt.get("quality")
        out["per_edge"] = per_edge
        out["primary"] = {"edge": primary_edge, "verdict": p_vd, "verdict_reason": p_vr}
        out["verdict"] = p_vd
        out["verdict_reason"] = p_vr
        return out
    out["baseline"] = pooled_base
    out["treatment"] = pooled_treat
    out["delta"] = _delta(pooled_base, pooled_treat)
    out["pairs"] = pooled_pairs
    out["quality"] = pooled_treat.get("quality")
    out["verdict"] = pooled_verdict
    out["verdict_reason"] = pooled_reason
    return out


def check(cond, msg, results):
    if not cond:
        results.append("FAIL " + msg)
        raise AssertionError(msg)
    results.append("ok " + msg)


def make_rows(window, n_outcomes, msgs_per, bytes_per, idle_every, turns_per, origin_share_wanted, value=0.5, violation=0, hard_miss=0, stale=False, from_kind="executor", origin="lead", other="verifier"):
    rows = []
    for o in range(n_outcomes):
        for m in range(msgs_per):
            key = "outcome-%d" % o
            turn_units = max(1, turns_per // max(1, msgs_per))
            use_origin = (m == 0 and origin_share_wanted > 0 and (o % max(1, int(round(1.0 / max(origin_share_wanted, 0.01)))) == 0))
            row = {
                "schema": ROW_SCHEMA,
                "ts": "2026-12-21T08:00:00Z",
                "from": origin if use_origin else from_kind,
                "to": other if use_origin else origin,
                "kind": "result" if m == msgs_per - 1 else "request",
                "bytes": bytes_per,
                "outcome": key,
                "window": window,
                "turns": turn_units,
                "idle": bool(idle_every and o % idle_every == 0 and m == 0),
                "value": value if m == msgs_per - 1 else 0.0,
                "closed": True,
                "stale": stale,
                "violation": violation if o == 0 and m == 0 else 0,
                "hard_gate_miss": hard_miss if o == 0 and m == 0 else 0,
                "pointer_only": True,
                "expected_route": True,
                "gate_event": False,
            }
            rows.append(row)
    return rows


def self_test():
    results = []
    check(1 + 1 == 2, "harness arithmetic", results)
    cfg = default_config()
    rows = make_rows("baseline", 5, 4, 1000, 2, 4, 0.5, origin="lead", from_kind="executor")
    res = score_rows(rows, cfg)
    check(res["schema"] == SCHEMA, "schema", results)
    check(res["baseline"]["n"] == 20, "baseline n", results)
    check(res["baseline"]["outcomes"] == 5, "baseline outcomes", results)
    check(abs(res["baseline"]["messages_per_outcome"] - 4.0) < 1e-9, "messages per outcome", results)
    check(abs(res["baseline"]["kbytes_per_outcome"] - 20 * 1000 / 1024 / 5) < 1e-3, "kbytes per outcome", results)
    check(res["baseline"]["dials"]["envelope_discipline"] == 1.0, "envelope discipline clean", results)
    check(res["baseline"]["dials"]["single_writer_violations"] == 0, "single writer 0", results)
    check(res["verdict"] == "REVERT_BLOCK", "empty treatment telemetry blocks", results)
    treat = make_rows("treatment", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    res2 = score_rows(rows + treat, cfg)
    check(res2["treatment"]["n"] == 10, "treatment n", results)
    check(res2["treatment"]["work_index"] < res2["baseline"]["work_index"], "treatment work index lower", results)
    check(res2["verdict"] == "PROMOTE", "promote when work drops and value holds", results)
    check(res2["delta"]["work_index"] < 0, "delta work index negative on promote", results)
    check("value_index" in res2["treatment"], "value index present", results)
    same = make_rows("treatment", 5, 4, 1000, 2, 4, 0.5, origin="lead", from_kind="executor")
    res3 = score_rows(rows + same, cfg)
    check(res3["verdict"] == "INSUFFICIENT", "identical windows insufficient (CI lower < 0.20)", results)
    legacy_cfg = default_config()
    legacy_cfg["hardening"]["matched_pairs"] = False
    res3_legacy = score_rows(rows + same, legacy_cfg)
    check(res3_legacy["verdict"] == "ITERATE", "identical windows iterate with matched-pairs disabled", results)
    badv = make_rows("treatment", 5, 2, 400, None, 2, 0.1, value=0.0, origin="lead", from_kind="executor")
    res4 = score_rows(rows + badv, cfg)
    check(res4["verdict"] == "ITERATE", "value drop iterates", results)
    viol = make_rows("treatment", 5, 2, 400, None, 2, 0.1, violation=1, origin="lead", from_kind="executor")
    res5 = score_rows(rows + viol, cfg)
    check(res5["verdict"] == "REVERT_BLOCK", "single writer violation reverts", results)
    hm = make_rows("treatment", 5, 2, 400, None, 2, 0.1, hard_miss=1, origin="lead", from_kind="executor")
    res6 = score_rows(rows + hm, cfg)
    check(res6["verdict"] == "REVERT_BLOCK", "hard gate miss reverts", results)
    big = make_rows("baseline", 5, 2, 5000, None, 2, 0.1, origin="lead", from_kind="executor")
    resbig = score_rows(big + treat, cfg)
    check(resbig["baseline"]["dials"]["envelope_discipline"] == 0.0, "oversize envelopes penalized", results)
    small = make_rows("treatment", 3, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    ressmall = score_rows(rows + small, cfg)
    check(ressmall["verdict"] == "INSUFFICIENT", "too few treatment outcomes insufficient", results)
    lat_rows = make_rows("baseline", 5, 1, 400, None, 1, 0.0, origin="lead", from_kind="executor")
    for i, r in enumerate(lat_rows):
        r["latency_sec"] = float(i)
    reslat = score_rows(lat_rows, cfg)
    check(reslat["baseline"]["p50_latency_sec"] == 2.0, "p50 latency", results)
    check(reslat["baseline"]["p90_latency_sec"] == 4.0, "p90 latency", results)
    stale_rows = make_rows("baseline", 5, 2, 400, None, 2, 0.1, stale=True, origin="lead", from_kind="executor")
    resstale = score_rows(stale_rows, cfg)
    check(resstale["baseline"]["value_parts"]["stale_free"] == 0.0, "stale penalized", results)
    esc_rows = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    esc_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "comms", "kind": "escalate", "bytes": 200, "outcome": "esc-1", "window": "baseline", "true_gate": True, "stale": False, "violation": 0, "hard_gate_miss": 0})
    esc_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "comms", "kind": "escalate", "bytes": 200, "outcome": "esc-2", "window": "baseline", "true_gate": False, "stale": False, "violation": 0, "hard_gate_miss": 0})
    rese = score_rows(esc_rows, cfg)
    check(abs(rese["baseline"]["value_parts"]["escalation_precision"] - 0.5) < 1e-9, "escalation precision", results)
    dr_rows = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    dr_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "comms", "to": "lead", "kind": "draft", "bytes": 500, "outcome": "d-1", "window": "baseline", "stale": False, "violation": 0, "hard_gate_miss": 0})
    dr_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "other-team", "kind": "draft", "bytes": 500, "outcome": "d-2", "window": "baseline", "stale": False, "violation": 0, "hard_gate_miss": 0})
    resdr = score_rows(dr_rows, cfg)
    check(abs(resdr["baseline"]["dials"]["draft_ownership"] - 0.5) < 1e-9, "draft ownership", results)
    empty = compute_window([], cfg)
    check(empty["work_index"] is None and empty["insufficient"], "empty window", results)
    vf = verdict(base=res["baseline"], treat=empty, cfg=cfg)
    check(vf[0] == "REVERT_BLOCK", "verdict reverts block on empty telemetry", results)
    check(median_or_none([]) is None, "median empty", results)
    check(cap_for("draft", cfg) == 1200 and cap_for("unknown", cfg) == 1800, "cap table default", results)
    custom = default_config()
    custom["group"] = "fleet-lane"
    custom["origin_agents"] = ["coordinator"]
    custom["draft_owner_agents"] = ["scribe"]
    custom["caps_by_kind"]["draft"] = 900
    custom["promote"] = {"work_factor": 0.90, "value_slack": 0.05, "min_outcomes": 3}
    custom["weights"]["w"] = {"msgs_per_outcome": 0.40, "kbytes_per_outcome": 0.15, "idle_share": 0.15, "turns_per_outcome": 0.15, "origin_share": 0.15}
    c_rows = make_rows("baseline", 3, 4, 800, None, 4, 0.5, origin="coordinator", from_kind="scribe")
    c_rows[0]["from"] = "lead"
    c_res = score_rows(c_rows + make_rows("treatment", 3, 3, 700, None, 3, 0.3, origin="coordinator", from_kind="scribe"), custom)
    check(c_res["group"] == "fleet-lane", "custom group in output", results)
    check(c_res["baseline"]["origin_share"] < 1.0, "custom origin prefix only counts coordinator", results)
    check(cap_for("draft", custom) == 900, "custom cap", results)
    check(c_res["baseline"]["outcomes"] == 3 and not c_res["baseline"]["insufficient"], "custom min_outcomes", results)
    check(c_res["verdict"] in ("PROMOTE", "ITERATE", "INSUFFICIENT") and c_res["pairs"]["pairs"] == 3, "custom verdict computed", results)
    miss_rows = [dict(r) for r in rows]
    miss_rows[0].pop("violation", None)
    check(score_rows(miss_rows + treat, cfg)["verdict"] == "REVERT_BLOCK", "missing hard-dial field reverts block", results)
    reg_cfg = default_config()
    reg_cfg["outcome_registry"] = ["other-outcome-id"]
    check(score_rows(rows + treat, reg_cfg)["verdict"] == "REVERT_BLOCK", "unknown outcome id reverts block", results)
    check(score_rows(rows + treat, cfg)["baseline"]["value_parts"]["escalation_precision"] is None, "no escalations gives null precision", results)
    check(score_rows(rows + treat, cfg)["verdict"] == "PROMOTE", "promote still holds without escalations", results)
    viol_small = make_rows("treatment", 2, 2, 400, None, 2, 0.1, violation=1, origin="lead", from_kind="executor")
    res_viol_small = score_rows(rows + viol_small, cfg)
    check(res_viol_small["verdict"] == "REVERT_BLOCK", "hard dial enforced even when n<min_outcomes", results)
    check(res_viol_small["treatment"]["dials"]["single_writer_violations"] == 1, "hard dial counted with few outcomes", results)
    viol_zero = make_rows("treatment", 1, 1, 400, None, 1, 0.0, violation=1, origin="lead", from_kind="executor")
    for r in viol_zero:
        r.pop("outcome", None)
    res_viol_zero = score_rows(rows + viol_zero, cfg)
    check(res_viol_zero["verdict"] == "REVERT_BLOCK", "hard dial enforced with zero outcomes", results)
    check(res_viol_zero["treatment"]["dials"]["single_writer_violations"] == 1, "hard dial counted with zero outcomes", results)
    mixed = make_rows("treatment", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    mixed.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "verifier", "kind": "request", "bytes": 100, "window": "treatment", "stale": False, "violation": 0, "hard_gate_miss": 0})
    res_mixed = score_rows(rows + mixed, cfg)
    check(res_mixed["verdict"] == "INSUFFICIENT" and res_mixed["treatment"]["unattributed_rows"] == 1,
          "mixed unattributed rows fail closed", results)
    check("unattributed_rows>0" in res_mixed["verdict_reason"], "unattributed reason reported", results)
    esc_missing = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    esc_missing.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "comms", "kind": "escalate", "bytes": 200, "outcome": "esc-x", "window": "baseline", "stale": False, "violation": 0, "hard_gate_miss": 0})
    res_esc_missing = compute_window(esc_missing, cfg)
    vp = res_esc_missing["value_parts"]
    check(vp["escalation_precision"] is None, "missing true_gate fails closed (None)", results)
    check(vp["stale_free"] == 1.0, "stale telemetry still complete on esc fixture", results)
    exp_esc = round((0.35 * vp["close_rate"] + 0.25 * vp["value_per_outcome"] + 0.20 * vp["stale_free"]) / 0.80, 4)
    check(abs(res_esc_missing["value_index"] - exp_esc) < 1e-9, "value renormalized when escalation precision absent", results)
    no_stale = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    for r in no_stale:
        r.pop("stale", None)
    res_no_stale = compute_window(no_stale, cfg)
    check(res_no_stale["value_parts"]["stale_free"] is None, "missing stale telemetry -> stale_free None", results)
    exp_v = round((0.35 * 1.0 + 0.25 * 0.5) / 0.60, 4)
    check(abs(res_no_stale["value_index"] - exp_v) < 1e-9, "value renormalized when stale telemetry absent", results)
    part_stale = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    part_stale[0].pop("stale", None)
    res_part = compute_window(part_stale, cfg)
    check(res_part["value_parts"]["stale_free"] is None, "partial stale telemetry -> stale_free None", results)
    vpp = res_part["value_parts"]
    exp_part = round((0.35 * vpp["close_rate"] + 0.25 * vpp["value_per_outcome"]) / 0.60, 4)
    check(abs(res_part["value_index"] - exp_part) < 1e-9, "partial stale telemetry -> V renormalized", results)
    tmp_dir = Path(tempfile.mkdtemp(prefix="social_pgo_tpl_"))
    tmp = tmp_dir / "edges.jsonl"
    cfg_path = tmp_dir / "config.json"
    try:
        tmp.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        loaded = load_rows(str(tmp))
        check(len(loaded) == 20, "load_rows jsonl", results)
        legacy = dict(rows[0])
        legacy["schema"] = LEGACY_ROW_SCHEMA
        tmp.write_text(json.dumps(legacy) + "\n", encoding="utf-8")
        check(len(load_rows(str(tmp))) == 1, "legacy row schema accepted", results)
        tmp.write_text(json.dumps({**rows[0], "schema": "bogus/1"}) + "\n", encoding="utf-8")
        failed = False
        try:
            load_rows(str(tmp))
        except ValueError:
            failed = True
        check(failed, "load_rows rejects unknown schema", results)
        tmp.write_text(json.dumps({**rows[0], "body": "raw text"}) + "\n", encoding="utf-8")
        failed = False
        try:
            load_rows(str(tmp))
        except ValueError:
            failed = True
        check(failed, "load_rows rejects message bodies", results)
        tmp.write_text("not json\n", encoding="utf-8")
        failed = False
        try:
            load_rows(str(tmp))
        except ValueError:
            failed = True
        check(failed, "load_rows rejects bad json", results)
        cfg_path.write_text(json.dumps({**default_config(), "group": "sample"}), encoding="utf-8")
        loaded_cfg = load_config(str(cfg_path))
        check(loaded_cfg["group"] == "sample", "load_config roundtrip", results)
        cfg_path.write_text(json.dumps({**default_config(), "weights": {"w": {"msgs_per_outcome": 0.5}}}), encoding="utf-8")
        failed = False
        try:
            load_config(str(cfg_path))
        except ValueError:
            failed = True
        check(failed, "load_config rejects incomplete weights", results)
        cfg_path.write_text(json.dumps({**default_config(), "weights": {"w": {"msgs_per_outcome": 0.5, "kbytes_per_outcome": 0.1, "idle_share": 0.1, "turns_per_outcome": 0.1, "origin_share": 0.1}}}), encoding="utf-8")
        failed = False
        try:
            load_config(str(cfg_path))
        except ValueError:
            failed = True
        check(failed, "load_config rejects weights not summing to 1", results)
        cfg_path.write_text("{bad", encoding="utf-8")
        failed = False
        try:
            load_config(str(cfg_path))
        except ValueError:
            failed = True
        check(failed, "load_config rejects malformed json", results)
    finally:
        for p in (tmp, cfg_path):
            if p.exists():
                p.unlink()
        if tmp_dir.exists():
            tmp_dir.rmdir()
    res2_pairs = res2.get("pairs") or {}
    check(res2_pairs.get("pairs") == 5, "matched pairs count = 5", results)
    check(res2_pairs.get("ci_lower_95") is not None and res2_pairs["ci_lower_95"] >= 0.20, "matched-pair CI lower >= 0.20 on promote", results)
    unpaired = make_rows("treatment", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    for r in unpaired:
        r["outcome"] = "unpaired-" + r["outcome"]
    res_unpaired = score_rows(rows + unpaired, cfg)
    check(res_unpaired["pairs"]["pairs"] == 0, "different outcome ids yield 0 pairs", results)
    check(res_unpaired["verdict"] == "INSUFFICIENT" and "matched pairs" in res_unpaired["verdict_reason"], "no matched pairs insufficient", results)
    tiny = make_rows("treatment", 5, 4, 990, 2, 4, 0.5, origin="lead", from_kind="executor")
    res_tiny = score_rows(rows + tiny, cfg)
    check(res_tiny["pairs"]["ci_lower_95"] < 0.20, "tiny saving CI lower below threshold", results)
    check(res_tiny["verdict"] == "INSUFFICIENT" and "CI lower" in res_tiny["verdict_reason"], "CI lower below threshold insufficient", results)
    stair = make_rows("treatment", 1, 4, 1000, 2, 4, 0.5, origin="lead", from_kind="executor")
    check(matched_pair_stats(rows, stair, cfg)["ci_lower_95"] is None, "single pair CI lower None", results)
    floor_cfg = default_config()
    floor_cfg["hardening"]["quality_floors"] = {"close_rate": 0.95, "stale_free": 0.95, "true_gate_recall": 1.0}
    floor_rows = make_rows("baseline", 5, 4, 1000, 2, 4, 0.5, origin="lead", from_kind="executor")
    floor_treat = make_rows("treatment", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    floor_treat[0]["gate_event"] = True
    floor_treat[0]["escalated"] = True
    res_floor = score_rows(floor_rows + floor_treat, floor_cfg)
    check(res_floor["quality"]["true_gate_recall"] == 1.0, "true gate recall 1.0", results)
    check(res_floor["verdict"] == "PROMOTE", "floors pass promotes", results)
    floor_treat2 = [dict(r) for r in floor_treat]
    floor_treat2[0]["escalated"] = False
    res_floor_fail = score_rows(floor_rows + floor_treat2, floor_cfg)
    check(res_floor_fail["verdict"] == "ITERATE" and "quality floor failed" in res_floor_fail["verdict_reason"], "true gate recall floor fails iterations", results)
    floor_treat3 = [dict(r) for r in floor_treat]
    for r in floor_treat3:
        r["stale"] = True
    res_floor_stale = score_rows(floor_rows + floor_treat3, floor_cfg)
    check(res_floor_stale["verdict"] == "ITERATE" and "stale_free" in res_floor_stale["verdict_reason"], "stale floor fails iterations", results)
    audit_rows = [dict(r) for r in rows]
    audit_treat = [dict(r) for r in treat]
    for r in audit_rows + audit_treat:
        r["violation"] = 99
    entries = {}
    for o in range(5):
        entries["outcome-%d" % o] = {"value": 0.5, "closed": True, "stale": False, "violation": 0, "hard_gate_miss": 0}
    audit = {"schema": AUDIT_SCHEMA, "entries": entries, "entries_sha256": _sha256_text(_canonical_json(entries))}
    res_audit_bad = score_rows(audit_rows + audit_treat, cfg)
    check(res_audit_bad["verdict"] == "REVERT_BLOCK", "actor self-labels violation reverts without audit", results)
    res_audit = score_rows(audit_rows + audit_treat, cfg, audit=audit)
    check(res_audit["audit"]["provided"] and res_audit["audit"]["matched_rows"] == 30, "audit matched rows", results)
    check(res_audit["verdict"] == "PROMOTE", "audit overrides actor labels and promotes", results)
    req_audit_cfg = default_config()
    req_audit_cfg["hardening"]["require_independent_audit"] = True
    res_req_audit = score_rows(audit_rows + audit_treat, req_audit_cfg)
    check(res_req_audit["verdict"] == "REVERT_BLOCK" and "audit required" in res_req_audit["verdict_reason"], "required audit missing reverts block", results)
    partial_entries = {k: v for k, v in entries.items() if k != "outcome-4"}
    partial_audit = {"schema": AUDIT_SCHEMA, "entries": partial_entries, "entries_sha256": _sha256_text(_canonical_json(partial_entries))}
    partial_rows = [dict(r) for r in rows + treat]
    for r in partial_rows:
        r["violation"] = 0
    res_partial_audit = score_rows(partial_rows, cfg, audit=partial_audit)
    check(res_partial_audit["verdict"] == "REVERT_BLOCK" and "audit_missing_rows" in res_partial_audit["verdict_reason"], "partial audit reverts block", results)
    applied_rows, applied_n = apply_audit([{k: v for k, v in audit_rows[0].items() if k != "value"}], {"entries": {"outcome-0": {"closed": True, "stale": False, "violation": 0, "hard_gate_miss": 0}}, "schema": AUDIT_SCHEMA})
    check(applied_rows[0]["value"] == 0.0 and applied_n == 1, "audit unknown value defaults to 0", results)
    bad_audit = {"schema": AUDIT_SCHEMA, "entries": entries, "entries_sha256": "0" * 64}
    tdir = Path(tempfile.mkdtemp(prefix="social_pgo_audit_"))
    try:
        ap = tdir / "audit.json"
        ap.write_text(json.dumps(bad_audit), encoding="utf-8")
        failed = False
        try:
            load_audit(str(ap))
        except ValueError:
            failed = True
        check(failed, "load_audit rejects tampered hash", results)
        ap.write_text(json.dumps(audit), encoding="utf-8")
        check(load_audit(str(ap))["entries_sha256"] == audit["entries_sha256"], "load_audit accepts valid audit", results)
    finally:
        for f in tdir.iterdir():
            f.unlink()
        tdir.rmdir()
    seal_cfg = default_config()
    seal = seal_baseline(rows + treat, seal_cfg, sealed_utc="2026-12-21T00:00:00Z")
    check(seal["schema"] == BASELINE_SEAL_SCHEMA and seal["n_outcomes"] == 5 and seal["W0"] == res["baseline"]["work_index"], "baseline seal recorded", results)
    check(verify_baseline_seal(seal, rows + treat), "baseline seal verifies unchanged rows", results)
    res_sealed = score_rows(rows + treat, seal_cfg, baseline_seal=seal)
    check(res_sealed["verdict"] == "PROMOTE" and res_sealed["baseline_seal"]["valid"] is True, "sealed baseline promotes", results)
    tampered = [dict(r) for r in rows + treat]
    tampered[0]["bytes"] = 1500
    res_tampered = score_rows(tampered, seal_cfg, baseline_seal=seal)
    check(res_tampered["verdict"] == "REVERT_BLOCK" and "baseline seal mismatch" in res_tampered["verdict_reason"], "tampered baseline reverts block", results)
    req_seal_cfg = default_config()
    req_seal_cfg["hardening"]["require_sealed_baseline"] = True
    res_req_seal = score_rows(rows + treat, req_seal_cfg)
    check(res_req_seal["verdict"] == "REVERT_BLOCK" and "sealed baseline required" in res_req_seal["verdict_reason"], "required baseline seal missing reverts block", results)
    edge_cfg = default_config()
    edge_cfg["hardening"]["per_edge_primary"] = True
    edge_cfg["hardening"]["primary_edge"] = "executor->lead"
    res_edge = score_rows(rows + treat, edge_cfg)
    check(res_edge["primary"]["edge"] == "executor->lead" and res_edge["verdict"] == res_edge["primary"]["verdict"], "per-edge primary verdict used", results)
    check(len(res_edge["per_edge"]) == 2 and "pooled" in res_edge, "per-edge map plus pooled secondary present", results)
    edge_bad_cfg = default_config()
    edge_bad_cfg["hardening"]["per_edge_primary"] = True
    edge_bad_cfg["hardening"]["primary_edge"] = "lead->nobody"
    res_edge_bad = score_rows(rows + treat, edge_bad_cfg)
    check(res_edge_bad["verdict"] == "INSUFFICIENT" and "no matched pairs on any edge" in res_edge_bad["verdict_reason"], "missing primary edge insufficient", results)
    auto_edge = default_config()
    auto_edge["hardening"]["per_edge_primary"] = True
    res_auto_edge = score_rows(rows + treat, auto_edge)
    check(res_auto_edge["primary"]["edge"] in res_auto_edge["per_edge"], "auto primary edge chosen", results)
    stale_missing_rows = [dict(r) for r in rows]
    stale_missing_rows[0].pop("stale", None)
    res_stale_missing = score_rows(stale_missing_rows + treat, cfg)
    check(res_stale_missing["verdict"] == "REVERT_BLOCK" and "stale_field_missing" in res_stale_missing["verdict_reason"], "missing stale telemetry reverts block", results)
    jev_cfg = default_config()
    jev_cfg["judge"] = {"weekly_cap_usd": 0.05, "experiment_caps_usd": {"E7": 0.003, "panel": 0.007, "research": 0.01}}
    check(check_judge_budget(0.01, 0.001, jev_cfg, experiment="E7")[0], "jev budget allows in-cap experiment", results)
    check(check_judge_budget(0.049, 0.002, jev_cfg, experiment="E7")[1] == "weekly_cap_exceeded", "jev budget denies weekly over-cap", results)
    check(check_judge_budget(0.0, 0.004, jev_cfg, experiment="E7")[1] == "experiment_cap_exceeded", "jev budget denies experiment over-cap", results)
    check(check_judge_budget(0.0, 0.001, jev_cfg, experiment="unregistered")[1] == "experiment_not_registered", "jev budget denies unregistered experiment", results)
    check(check_judge_budget(0.0, 0.001, jev_cfg, experiment="E7", stop_flag_active=True)[1] == "stop_flag_active", "jev budget fails closed on STOP", results)
    bad_jev_cfg = default_config()
    bad_jev_cfg["judge"] = {"weekly_cap_usd": 0.05, "experiment_caps_usd": {"E7": 0.04, "panel": 0.02}}
    jpath = Path(tempfile.mkdtemp(prefix="social_pgo_jev_")) / "cfg.json"
    try:
        jpath.write_text(json.dumps(bad_jev_cfg), encoding="utf-8")
        failed = False
        try:
            load_config(str(jpath))
        except ValueError:
            failed = True
        check(failed, "load_config rejects experiment caps exceeding weekly cap", results)
    finally:
        if jpath.exists():
            jpath.unlink()
        if jpath.parent.exists():
            jpath.parent.rmdir()
    print("social_pgo self-test %d/%d PASS" % (len(results), len(results)))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="deterministic relationship PGO scorer for any agent group")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--edges", help="JSONL of social-edge-row/1 rows")
    parser.add_argument("--config", help="optional social-pgo-config/1 JSON")
    parser.add_argument("--out", help="optional output json path")
    parser.add_argument("--write-config", help="write the default group config example to PATH and exit")
    parser.add_argument("--audit", help="independent hash-sealed audit JSON (social-pgo-audit/1)")
    parser.add_argument("--baseline-seal", help="sealed baseline JSON (social-pgo-baseline-seal/1)")
    parser.add_argument("--seal-baseline", metavar="OUT", help="write a baseline seal JSON for --edges and exit")
    parser.add_argument("--sealed-utc", default=None, help="sealed_utc for --seal-baseline")
    parser.add_argument("--jev-check", type=float, metavar="SPENT_USD", help="check weekly Jev budget with spent USD")
    parser.add_argument("--planned-usd", type=float, default=0.0, help="planned Jev spend for --jev-check")
    parser.add_argument("--experiment", default=None, help="experiment name for --jev-check")
    parser.add_argument("--stop-flag", action="store_true", help="simulate STOP flag active for --jev-check")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.write_config:
        Path(args.write_config).write_text(json.dumps(default_config(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote example config to %s" % args.write_config)
        return 0
    if args.jev_check is not None:
        cfg = load_config(args.config)
        ok, reason = check_judge_budget(args.jev_check, args.planned_usd, cfg, experiment=args.experiment, stop_flag_active=args.stop_flag)
        print(json.dumps({"allowed": ok, "reason": reason, "spent_usd": args.jev_check, "planned_usd": args.planned_usd, "experiment": args.experiment, "judge": cfg.get("judge")}, sort_keys=True))
        return 0 if ok else 1
    if not args.edges:
        parser.error("--edges FILE, --write-config FILE, --jev-check or --self-test required")
    cfg = load_config(args.config)
    rows = load_rows(args.edges)
    if args.seal_baseline:
        seal = seal_baseline(rows, cfg, sealed_utc=args.sealed_utc)
        Path(args.seal_baseline).write_text(json.dumps(seal, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(seal, sort_keys=True))
        return 0
    audit = load_audit(args.audit) if args.audit else None
    baseline_seal = load_baseline_seal(args.baseline_seal) if args.baseline_seal else None
    res = score_rows(rows, cfg, audit=audit, baseline_seal=baseline_seal)
    text = json.dumps(res, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
