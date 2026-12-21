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
DEFAULT_ORIGIN_AGENTS = ["lead", "t1c"]
DEFAULT_DRAFT_OWNERS = ["comms", "deputy-comms"]
DENIED_BODY_KEYS = {"body", "message", "text", "content", "raw", "prompt", "transcript"}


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
    return cfg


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


def compute_window(rows, cfg):
    n = len(rows)
    if n == 0:
        return {"n": 0, "outcomes": 0, "work_index": None, "value_index": None, "dials": {}, "insufficient": True}
    w_weights = cfg["weights"]["w"]
    v_weights = cfg["weights"]["v"]
    min_outcomes = int(cfg["promote"]["min_outcomes"])
    outcomes = {}
    for r in rows:
        oid = r.get("outcome")
        if oid is not None:
            outcomes.setdefault(str(oid), []).append(r)
    n_outcomes = len(outcomes)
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
    stale_flags = [bool(r.get("stale")) for r in rows if "stale" in r]
    stale_share = (sum(1 for s in stale_flags if s) / len(stale_flags)) if stale_flags else 0.0
    stale_free = 1.0 - stale_share
    esc_rows = [r for r in rows if r.get("kind") == "escalate"]
    if esc_rows:
        true_gates = sum(1 for r in esc_rows if bool(r.get("true_gate", True)))
        escalation_precision = true_gates / len(esc_rows)
    else:
        escalation_precision = 1.0
    value_parts = {
        "close_rate": close_rate,
        "value_per_outcome": value_per_outcome,
        "stale_free": stale_free,
        "escalation_precision": escalation_precision,
    }
    value_index = round(sum(v_weights[k] * value_parts[k] for k in v_weights), 4)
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
        "single_writer_violations": sum(int(r.get("violation", 0)) for r in rows),
        "hard_gate_misses": sum(int(r.get("hard_gate_miss", 0)) for r in rows),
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
        "value_parts": {k: round(v, 4) for k, v in value_parts.items()},
        "w_excess": {k: round(v, 4) for k, v in w_excess.items()},
        "dials": dials,
        "by_edge": by_edge,
        "insufficient": n_outcomes < min_outcomes,
    }


def verdict(base, treat, cfg):
    pr = cfg["promote"]
    min_outcomes = int(pr["min_outcomes"])
    if base.get("insufficient") or treat.get("insufficient") or base.get("n", 0) == 0 or treat.get("n", 0) == 0:
        return "INSUFFICIENT", "fewer than %d outcomes in a window" % min_outcomes
    bd = base.get("dials", {})
    td = treat.get("dials", {})
    hard_fail = (bd.get("single_writer_violations", 0) + td.get("single_writer_violations", 0) > 0) or (
        bd.get("hard_gate_misses", 0) + td.get("hard_gate_misses", 0) > 0
    )
    if hard_fail:
        return "REVERT_BLOCK", "hard dial failed: single_writer_violations or hard_gate_misses > 0"
    wb = base["work_index"]
    wt = treat["work_index"]
    vb = base["value_index"]
    vt = treat["value_index"]
    work_factor = float(pr["work_factor"])
    value_slack = float(pr["value_slack"])
    w_improved = wb is not None and wt is not None and wb > 0 and wt <= work_factor * wb
    v_ok = vb is not None and vt is not None and vt >= vb - value_slack
    if w_improved and v_ok:
        return "PROMOTE", "work_index down %.1f%% (threshold %.0f%%) and value_index within %.2f" % ((1.0 - wt / wb) * 100.0, (1.0 - work_factor) * 100.0, value_slack)
    reasons = []
    if not w_improved:
        reasons.append("work_index reduction below threshold (%.4f -> %.4f)" % (wb if wb is not None else -1, wt if wt is not None else -1))
    if not v_ok:
        reasons.append("value_index dropped more than %.2f (%.4f -> %.4f)" % (value_slack, vb if vb is not None else -1, vt if vt is not None else -1))
    return "ITERATE", "; ".join(reasons)


def score_rows(rows, cfg=None):
    cfg = cfg or default_config()
    base = compute_window(window_rows(rows, "baseline"), cfg)
    treat = compute_window(window_rows(rows, "treatment"), cfg)
    verdict_name, verdict_reason = verdict(base, treat, cfg)
    delta = {}
    if base.get("work_index") is not None and treat.get("work_index") is not None:
        delta["work_index"] = round(treat["work_index"] - base["work_index"], 4)
        delta["work_pct"] = round((treat["work_index"] / base["work_index"] - 1.0) * 100.0, 2) if base["work_index"] else None
    if base.get("value_index") is not None and treat.get("value_index") is not None:
        delta["value_index"] = round(treat["value_index"] - base["value_index"], 4)
    return {
        "schema": SCHEMA,
        "row_schema": ROW_SCHEMA,
        "group": cfg.get("group"),
        "origin_agents": list(cfg["origin_agents"]),
        "draft_owner_agents": list(cfg["draft_owner_agents"]),
        "weights": cfg["weights"],
        "promote_rule": cfg["promote"],
        "baseline": base,
        "treatment": treat,
        "delta": delta,
        "verdict": verdict_name,
        "verdict_reason": verdict_reason,
    }


def check(cond, msg, results):
    if not cond:
        results.append("FAIL " + msg)
        raise AssertionError(msg)
    results.append("ok " + msg)


def make_rows(window, n_outcomes, msgs_per, bytes_per, idle_every, turns_per, origin_share_wanted, value=0.5, violation=0, hard_miss=0, stale=False, from_kind="executor", origin="lead", other="verifier"):
    rows = []
    for o in range(n_outcomes):
        for m in range(msgs_per):
            key = "outcome-%s-%d" % (window, o)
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
    check(res["verdict"] == "INSUFFICIENT", "empty treatment insufficient", results)
    treat = make_rows("treatment", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    res2 = score_rows(rows + treat, cfg)
    check(res2["treatment"]["n"] == 10, "treatment n", results)
    check(res2["treatment"]["work_index"] < res2["baseline"]["work_index"], "treatment work index lower", results)
    check(res2["verdict"] == "PROMOTE", "promote when work drops and value holds", results)
    check(res2["delta"]["work_index"] < 0, "delta work index negative on promote", results)
    check("value_index" in res2["treatment"], "value index present", results)
    same = make_rows("treatment", 5, 4, 1000, 2, 4, 0.5, origin="lead", from_kind="executor")
    res3 = score_rows(rows + same, cfg)
    check(res3["verdict"] == "ITERATE", "identical windows iterate", results)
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
    esc_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "comms", "kind": "escalate", "bytes": 200, "outcome": "esc-1", "window": "baseline", "true_gate": True})
    esc_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "comms", "kind": "escalate", "bytes": 200, "outcome": "esc-2", "window": "baseline", "true_gate": False})
    rese = score_rows(esc_rows, cfg)
    check(abs(rese["baseline"]["value_parts"]["escalation_precision"] - 0.5) < 1e-9, "escalation precision", results)
    dr_rows = make_rows("baseline", 5, 2, 400, None, 2, 0.1, origin="lead", from_kind="executor")
    dr_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "comms", "to": "lead", "kind": "draft", "bytes": 500, "outcome": "d-1", "window": "baseline"})
    dr_rows.append({"ts": "2026-12-21T08:00:00Z", "from": "lead", "to": "other-team", "kind": "draft", "bytes": 500, "outcome": "d-2", "window": "baseline"})
    resdr = score_rows(dr_rows, cfg)
    check(abs(resdr["baseline"]["dials"]["draft_ownership"] - 0.5) < 1e-9, "draft ownership", results)
    empty = compute_window([], cfg)
    check(empty["work_index"] is None and empty["insufficient"], "empty window", results)
    vf = verdict(base=res["baseline"], treat=empty, cfg=cfg)
    check(vf[0] == "INSUFFICIENT", "verdict insufficient on empty", results)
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
    check(c_res["verdict"] in ("PROMOTE", "ITERATE"), "custom verdict computed", results)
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
    print("social_pgo self-test %d/%d PASS" % (len(results), len(results)))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="deterministic relationship PGO scorer for any agent group")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--edges", help="JSONL of social-edge-row/1 rows")
    parser.add_argument("--config", help="optional social-pgo-config/1 JSON")
    parser.add_argument("--out", help="optional output json path")
    parser.add_argument("--write-config", help="write the default group config example to PATH and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.write_config:
        Path(args.write_config).write_text(json.dumps(default_config(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote example config to %s" % args.write_config)
        return 0
    if not args.edges:
        parser.error("--edges FILE, --write-config FILE or --self-test required")
    cfg = load_config(args.config)
    rows = load_rows(args.edges)
    res = score_rows(rows, cfg)
    text = json.dumps(res, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
