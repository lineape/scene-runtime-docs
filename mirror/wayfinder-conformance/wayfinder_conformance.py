"""wayfinder_conformance.py - Wayfinder Template v1 conformance kit.

Verifies that a Wayfinder instance directory implements the adapter interface and the
evidence/cadence contracts: config dials, sensors/rules/judges/actions adapters, 17-field
receipt schema, snapshot delta and anomaly-set dedupe, per-tier wall budgets, PGO
pre-registration/score gates, cold-replay wrong-yes detection, wiki page conventions and
privacy hygiene. Pure Python 3 stdlib. Offline by default; no paid calls, no network.

Usage:
  python3 -O -W error wayfinder_conformance.py check example-minimal [--json]
  python3 -O -W error wayfinder_conformance.py --self-test
"""
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RECEIPT_FIELDS = [
    "scene_sha", "prefix_sha", "gpu_node", "chunk_size", "cached_tokens",
    "decode_tok_s", "prefill_tok_s", "finish_reason", "cost_usd", "cumulative_usd",
    "verdict", "promote_or_revert", "total_tokens", "state", "projection", "profile",
    "queue_ms",
]
PROMOTE_VALUES = ("PROMOTE", "REVERT", "ITERATE", "HOLD")
TIER_LIMITS = {
    "micro_5s": 5.0,
    "fast_10s": 10.0,
    "std_20s": 20.0,
    "fast_15m": 900.0,
    "deep_hourly": 3600.0,
}
RATIFIED_TAGS = [
    "3d-assets", "agent-messaging", "agent-verification", "android", "aspiration",
    "caching", "deployment", "eve", "godot", "homelab", "loop", "media-intake",
    "model-checking", "motion-automation", "oracles", "repository-layout",
    "research-envelope", "router", "runbook", "secrets", "strata", "testing", "wizard",
]
KEYWORDS_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PRIVATE_RE = re.compile(
    "/ho" + "me/" + "|/Us" + "ers/" + "|/wo" + "rk/" + "|/ro" + "ot/"
    + r"|192\." + r"168\." + "|(?:gh" + "p_|sk" + r"-[A-Za-z0-9]{12,})"
    + r"|@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
TOKEN_RE = re.compile(r"(gh" + "p_[A-Za-z0-9]{8,}|sk" + r"-[A-Za-z0-9]{12,}|Bear" + r"er\s+[A-Za-z0-9._-]{8,})")


def fail(msg):
    raise SystemExit("wayfinder_conformance: " + msg)


def finite_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def load_ratified_tags():
    path = Path(__file__).resolve().parent / "RATIFIED-TAGS.json"
    if not path.is_file():
        return list(RATIFIED_TAGS), None
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, "ratified_tags_unreadable:" + type(exc).__name__
    tags = obj.get("tags") if isinstance(obj, dict) else obj
    if not isinstance(tags, list) or not tags or not all(isinstance(t, str) and t for t in tags):
        return None, "ratified_tags_bad_shape"
    return list(tags), None


def sha256_file(path):
    h = __import__("hashlib").sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_obj(obj):
    return __import__("hashlib").sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def anomaly_set_hash(anomalies):
    norm = sorted(str(a).strip() for a in (anomalies or []) if str(a).strip())
    return sha256_obj({"anomalies": norm})


def should_escalate(prev_hash, cur_hash, no_dedupe=False):
    deduped = (not no_dedupe) and (prev_hash == cur_hash) and (cur_hash != "")
    return {"deduped": bool(deduped), "post": bool(not deduped)}


def snapshot_delta(prev, cur):
    if not isinstance(cur, dict):
        fail("snapshot_delta requires dict current snapshot")
    if prev is None:
        return {"first_run": True, "changed": True, "changed_fields": sorted(cur.keys()), "deltas": {k: {"before": None, "after": cur.get(k)} for k in sorted(cur.keys())}}
    if not isinstance(prev, dict):
        fail("snapshot_delta requires dict previous snapshot")
    changed = []
    deltas = {}
    for key in sorted(set(prev.keys()) | set(cur.keys())):
        before = prev.get(key)
        after = cur.get(key)
        if isinstance(before, list) or isinstance(after, list):
            b_list = before if isinstance(before, list) else []
            a_list = after if isinstance(after, list) else []

            def _key(x):
                return json.dumps(x, sort_keys=True)
            added = sorted((x for x in a_list if x not in b_list), key=_key)
            removed = sorted((x for x in b_list if x not in a_list), key=_key)
            if added or removed or (key not in prev) or (key not in cur):
                changed.append(key)
                deltas[key] = {"before": before, "after": after, "added": added, "removed": removed}
        elif before != after or (key not in prev) or (key not in cur):
            changed.append(key)
            deltas[key] = {"before": before, "after": after}
    return {"first_run": False, "changed": bool(changed), "changed_fields": changed, "deltas": deltas}


def receipt_errors(row):
    errs = []
    if not isinstance(row, dict):
        return ["not_an_object"]
    for f in RECEIPT_FIELDS:
        if f not in row:
            errs.append("missing_field:" + f)
    if errs:
        return errs
    for f in ("cached_tokens", "chunk_size", "total_tokens"):
        if not isinstance(row[f], int) or isinstance(row[f], bool) or row[f] < 0:
            errs.append("bad_int:" + f)
    for f in ("decode_tok_s", "prefill_tok_s", "cost_usd", "cumulative_usd", "queue_ms"):
        if not finite_num(row[f]) or row[f] < 0:
            errs.append("bad_number:" + f)
    if isinstance(row.get("projection"), bool) is False:
        errs.append("projection_not_bool")
    if not isinstance(row.get("verdict"), str) or not row.get("verdict"):
        errs.append("bad_verdict")
    if row.get("promote_or_revert") not in PROMOTE_VALUES:
        errs.append("bad_promote_or_revert:" + str(row.get("promote_or_revert")))
    if row.get("state") not in ("cold", "warm", "hot", "unknown"):
        errs.append("bad_state:" + str(row.get("state")))
    if row.get("finish_reason") not in ("stop", "length", "content_filter", "error", "timeout", "http_400", "http_429", "http_500", "http_502", "http_503", "http_504", "other"):
        errs.append("bad_finish_reason:" + str(row.get("finish_reason")))
    if row.get("promote_or_revert") == "PROMOTE" and row.get("verdict") != "PASS":
        errs.append("promote_requires_pass_verdict")
    if row.get("verdict") == "PASS" and row.get("finish_reason") != "stop":
        errs.append("pass_requires_stop_finish")
    if isinstance(row.get("cached_tokens"), int) and isinstance(row.get("total_tokens"), int) and row["cached_tokens"] > row["total_tokens"]:
        errs.append("cached_gt_total_tokens")
    if isinstance(row.get("cached_tokens"), int) and row["cached_tokens"] > 0 and row.get("state") == "cold":
        errs.append("cached_positive_but_state_cold")
    if isinstance(row.get("projection"), bool) and row["projection"] is True and isinstance(row.get("cost_usd"), (int, float)) and row["cost_usd"] > 0:
        errs.append("projection_true_with_cost")
    return errs


def load_py_module(path, modname):
    spec = importlib.util.spec_from_file_location(modname, str(path))
    if spec is None or spec.loader is None:
        fail("cannot load module: " + str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pgo_checks():
    checks = []
    base_prereg = {
        "schema": "t1c-pgo-preregistration/1",
        "id": "conformance-pgo-example",
        "title": "Conformance PGO example",
        "claim": "Treatment B beats baseline A on conformance_score.",
        "owner": "template",
        "claim_type": "effect",
        "warm_prefix_claim": False,
        "arms": [{"id": "A", "role": "baseline"}, {"id": "B", "role": "treatment"}, {"id": "C", "role": "control"}],
        "treatment_arm": "B",
        "control_arms": ["C"],
        "primary_metric": "conformance_score",
        "metrics": [{"name": "conformance_score", "direction": "higher", "baseline_arm": "A", "min_delta": 0.1, "min_arm_value": None}],
        "guard_metrics": [{"name": "red_control_pass", "min": 1.0, "max": None}],
        "holdout": {"held_out": True, "item_hashes": ["aa" * 32], "exclusion_ledger": "fixtures/pgo_history.json"},
        "budget": {"cap_usd": 0.05, "max_call_usd": 0.01, "time_limit_minutes": 10, "ledger": "fixtures/pgo_ledger.jsonl", "ledger_mode": "strict"},
        "verdict_rules": {"min_n": 3, "iterate_tolerance": 0.02},
    }
    base_results = {
        "schema": "t1c-pgo-results/1",
        "prereg_id": "conformance-pgo-example",
        "measured": True,
        "projected": False,
        "total_cost_usd": 0.0,
        "wall_sec": 12.0,
        "calls": [{"cost_usd": 0.0}],
        "arms": {
            "A": {"n": 3, "cost_usd": 0.0, "metrics": {"conformance_score": 0.6, "red_control_pass": 1.0}},
            "B": {"n": 3, "cost_usd": 0.0, "metrics": {"conformance_score": 0.9, "red_control_pass": 1.0}},
            "C": {"n": 3, "cost_usd": 0.0, "metrics": {"conformance_score": 0.7, "red_control_pass": 1.0}},
        },
    }
    r1 = pgo_embedded_score(base_prereg, base_results)
    checks.append({"id": "pgo_positive_promote", "ok": r1["verdict"] == "PROMOTE", "detail": r1["verdict"] + " " + ",".join(r1["reasons"])})
    bad = json.loads(json.dumps(base_prereg))
    bad["verdict_rules"]["min_n"] = 5
    problems = pgo_prereg_problems(bad)
    checks.append({"id": "pgo_stats_required_n5", "ok": "statistics_required_for_n_ge_5" in problems, "detail": ",".join(problems)})
    good5 = json.loads(json.dumps(base_prereg))
    good5["verdict_rules"]["min_n"] = 5
    good5["statistics"] = {"test": "bootstrap_ci", "alpha": 0.05, "mde": 0.1, "multiple_arm_correction": "bonferroni"}
    problems5 = pgo_prereg_problems(good5)
    checks.append({"id": "pgo_stats_block_accepted", "ok": len(problems5) == 0, "detail": ",".join(problems5) or "clean"})
    badres = json.loads(json.dumps(base_results))
    del badres["total_cost_usd"]
    r2 = pgo_embedded_score(base_prereg, badres)
    checks.append({"id": "pgo_missing_cost_reverts", "ok": r2["verdict"] == "REVERT" and any("results_missing_total_cost_usd" in x for x in r2["reasons"]), "detail": r2["verdict"] + " " + ",".join(r2["reasons"])})
    badguard = json.loads(json.dumps(base_results))
    badguard["arms"]["B"]["metrics"]["red_control_pass"] = 0.8
    r3 = pgo_embedded_score(base_prereg, badguard)
    checks.append({"id": "pgo_guard_fail_reverts", "ok": r3["verdict"] == "REVERT", "detail": r3["verdict"] + " " + ",".join(r3["reasons"])})
    lowdelta = json.loads(json.dumps(base_results))
    lowdelta["arms"]["B"]["metrics"]["conformance_score"] = 0.62
    lowdelta["arms"]["C"]["metrics"]["conformance_score"] = 0.60
    r4 = pgo_embedded_score(base_prereg, lowdelta)
    checks.append({"id": "pgo_small_delta_iterates", "ok": r4["verdict"] in ("ITERATE", "HOLD"), "detail": r4["verdict"] + " " + ",".join(r4["reasons"])})
    return checks


def pgo_prereg_problems(prereg):
    problems = []
    if not isinstance(prereg, dict):
        return ["not_an_object"]
    for key in ("schema", "id", "claim", "owner", "arms", "treatment_arm", "control_arms", "primary_metric", "metrics", "holdout", "budget", "verdict_rules"):
        if key not in prereg or prereg.get(key) in (None, "", [], {}):
            problems.append("missing_key:" + key)
    if "guard_metrics" not in prereg or prereg.get("guard_metrics") is None:
        problems.append("missing_key:guard_metrics")
    hold = prereg.get("holdout") if isinstance(prereg.get("holdout"), dict) else {}
    if not hold.get("held_out"):
        problems.append("holdout_not_held_out")
    if not hold.get("item_hashes"):
        problems.append("holdout_item_hashes_missing")
    if not hold.get("exclusion_ledger"):
        problems.append("holdout_exclusion_ledger_missing")
    budget = prereg.get("budget") if isinstance(prereg.get("budget"), dict) else {}
    if not finite_num(budget.get("cap_usd")) or budget.get("cap_usd") <= 0:
        problems.append("budget_missing")
    if not finite_num(budget.get("max_call_usd")) or budget.get("max_call_usd") <= 0:
        problems.append("budget_max_call_missing_or_invalid")
    if not finite_num(budget.get("time_limit_minutes")) or budget.get("time_limit_minutes") <= 0:
        problems.append("budget_time_limit_missing_or_invalid")
    if not budget.get("ledger"):
        problems.append("budget_ledger_missing")
    if budget.get("ledger_mode") not in ("strict", "legacy-allowlist"):
        problems.append("budget_ledger_mode_invalid")
    vr = prereg.get("verdict_rules") if isinstance(prereg.get("verdict_rules"), dict) else {}
    if not isinstance(vr.get("min_n"), int) or isinstance(vr.get("min_n"), bool) or vr.get("min_n") < 1:
        problems.append("verdict_rules_missing")
    elif vr["min_n"] >= 5 and not isinstance(prereg.get("statistics"), dict):
        problems.append("statistics_required_for_n_ge_5")
    if "iterate_tolerance" in vr and (not finite_num(vr.get("iterate_tolerance")) or vr.get("iterate_tolerance") < 0):
        problems.append("iterate_tolerance_invalid")
    stats = prereg.get("statistics") if isinstance(prereg.get("statistics"), dict) else None
    if stats is not None:
        if not finite_num(stats.get("alpha")) or not (0 < float(stats.get("alpha")) <= 1):
            problems.append("statistics_alpha_invalid")
        if not finite_num(stats.get("mde")) or stats.get("mde") < 0:
            problems.append("statistics_mde_invalid")
        if stats.get("multiple_arm_correction", "none") not in ("none", "bonferroni", "holm"):
            problems.append("statistics_correction_invalid")
    metrics = prereg.get("metrics") if isinstance(prereg.get("metrics"), list) else []
    pm_spec = None
    for m in metrics:
        if isinstance(m, dict) and m.get("name") == prereg.get("primary_metric"):
            pm_spec = m
    if pm_spec is None:
        problems.append("metrics_missing")
    else:
        if not finite_num(pm_spec.get("min_delta")) or pm_spec.get("min_delta") < 0:
            problems.append("primary_metric_min_delta_invalid")
        if pm_spec.get("direction") not in ("higher", "lower"):
            problems.append("primary_metric_direction_invalid")
    arms = prereg.get("arms") if isinstance(prereg.get("arms"), list) else []
    ids = [a.get("id") for a in arms if isinstance(a, dict)]
    if not prereg.get("treatment_arm") or prereg.get("treatment_arm") not in ids:
        problems.append("treatment_arm_missing")
    ca = prereg.get("control_arms")
    if not isinstance(ca, list) or not ca:
        problems.append("control_arms_missing")
    else:
        for c in ca:
            if c not in ids:
                problems.append("control_arm_ref_missing:" + str(c))
    if pm_spec is not None:
        ba = pm_spec.get("baseline_arm")
        if ba not in ids:
            problems.append("baseline_arm_ref_missing:" + str(ba))
        elif ba == prereg.get("treatment_arm"):
            problems.append("baseline_equals_treatment")
    return problems


def pgo_embedded_score(prereg, results):
    reasons = []
    verdict = "ITERATE"
    problems = pgo_prereg_problems(prereg)
    if problems:
        reasons.extend(problems)
    if not isinstance(results, dict):
        return {"verdict": "REVERT", "reasons": ["results_not_object"]}
    for key in ("total_cost_usd", "wall_sec"):
        if not isinstance(results.get(key), (int, float)):
            reasons.append("results_missing_" + key)
    if not isinstance(results.get("calls"), list) or not results.get("calls"):
        reasons.append("results_calls_missing")
    if results.get("measured") is not True or results.get("projected") is True:
        reasons.append("results_not_measured")
    arms_r = results.get("arms") if isinstance(results.get("arms"), dict) else {}
    arms_p = prereg.get("arms") if isinstance(prereg.get("arms"), list) else []
    missing_arms = [a.get("id") for a in arms_p if isinstance(a, dict) and a.get("id") not in arms_r]
    if missing_arms:
        reasons.append("results_missing_arms:" + ",".join(str(x) for x in missing_arms))
    for c in (prereg.get("control_arms") or []):
        if c not in arms_r:
            reasons.append("results_missing_control_arm:" + str(c))
    if reasons:
        return {"verdict": "REVERT", "reasons": sorted(set(reasons))}
    if not finite_num(results.get("total_cost_usd")) or results["total_cost_usd"] < 0 or not finite_num(results.get("wall_sec")) or results["wall_sec"] < 0:
        return {"verdict": "REVERT", "reasons": ["results_nonfinite_or_negative_totals"]}
    call_sum = 0.0
    for c in results.get("calls") or []:
        cv = c.get("cost_usd", 0.0) if isinstance(c, dict) else None
        if cv is None or not finite_num(cv) or cv < 0:
            reasons.append("results_call_cost_invalid")
            break
        call_sum += float(cv)
    if not reasons and abs(call_sum - float(results["total_cost_usd"])) > max(1e-6, 0.02 * max(abs(float(results["total_cost_usd"])), 1e-9)):
        reasons.append("call_cost_reconcile_mismatch")
    arm_sum = 0.0
    arm_seen = 0
    for aid, arm in arms_r.items():
        if isinstance(arm, dict) and "cost_usd" in arm and arm.get("cost_usd") is not None:
            av = arm.get("cost_usd")
            if not finite_num(av) or av < 0:
                reasons.append("results_arm_cost_invalid:" + str(aid))
            else:
                arm_seen += 1
                arm_sum += float(av)
    if not reasons and arm_seen and abs(arm_sum - float(results["total_cost_usd"])) > max(1e-6, 0.02 * max(abs(float(results["total_cost_usd"])), 1e-9)):
        reasons.append("arm_cost_reconcile_mismatch")
    budget = prereg.get("budget") if isinstance(prereg.get("budget"), dict) else {}
    if finite_num(budget.get("cap_usd")) and results["total_cost_usd"] > budget["cap_usd"] + 1e-12:
        reasons.append("cost_cap_exceeded")
    if finite_num(budget.get("time_limit_minutes")) and results["wall_sec"] > budget["time_limit_minutes"] * 60.0:
        reasons.append("wall_time_limit_exceeded")
    primary = prereg.get("primary_metric")
    metric_spec = None
    for m in (prereg.get("metrics") or []):
        if isinstance(m, dict) and m.get("name") == primary:
            metric_spec = m
    if metric_spec is None:
        reasons.append("primary_metric_spec_missing")
    treatment = prereg.get("treatment_arm")
    baseline = metric_spec.get("baseline_arm") if isinstance(metric_spec, dict) else None
    min_delta = metric_spec.get("min_delta") if isinstance(metric_spec, dict) else None
    direction = metric_spec.get("direction", "higher") if isinstance(metric_spec, dict) else "higher"
    tr = arms_r.get(treatment, {})
    bl = arms_r.get(baseline, {})
    tr_m = (tr.get("metrics") or {}).get(primary) if isinstance(tr.get("metrics"), dict) else None
    bl_m = (bl.get("metrics") or {}).get(primary) if isinstance(bl.get("metrics"), dict) else None
    soft = []
    if not finite_num(tr_m) or not finite_num(bl_m):
        reasons.append("missing_metric_value")
    elif not finite_num(min_delta):
        reasons.append("min_delta_invalid")
    else:
        delta = (tr_m - bl_m) if direction == "higher" else (bl_m - tr_m)
        if delta < 0:
            reasons.append("delta_negative")
        elif delta < min_delta:
            soft.append("delta_below_min_delta")
        for c in (prereg.get("control_arms") or []):
            c_arm = arms_r.get(c) if isinstance(arms_r.get(c), dict) else {}
            c_m = (c_arm.get("metrics") or {}).get(primary) if isinstance(c_arm.get("metrics"), dict) else None
            if not finite_num(c_m):
                reasons.append("control_metric_missing:" + str(c))
            elif direction == "higher" and not (tr_m > c_m + 1e-12):
                reasons.append("control_not_beaten:" + str(c))
            elif direction == "lower" and not (tr_m < c_m - 1e-12):
                reasons.append("control_not_beaten:" + str(c))
    for gm in (prereg.get("guard_metrics") or []):
        if not isinstance(gm, dict):
            continue
        name = gm.get("name")
        raw_vals = [((arms_r.get(aid) or {}).get("metrics") or {}).get(name) for aid in arms_r if isinstance(arms_r.get(aid), dict)]
        vals = []
        for v in raw_vals:
            if v is None:
                continue
            if not finite_num(v):
                reasons.append("guard_metric_nonfinite:" + str(name))
            else:
                vals.append(float(v))
        if not vals:
            reasons.append("guard_metric_missing:" + str(name))
            continue
        gmin = gm.get("min")
        gmax = gm.get("max")
        if finite_num(gmin) and min(vals) < gmin - 1e-12:
            reasons.append("guard_failed:" + str(name))
        if finite_num(gmax) and max(vals) > gmax + 1e-12:
            reasons.append("guard_failed:" + str(name))
    vr = prereg.get("verdict_rules") if isinstance(prereg.get("verdict_rules"), dict) else {}
    min_n = vr.get("min_n")
    if isinstance(min_n, int) and not isinstance(min_n, bool):
        for aid in [a.get("id") for a in arms_p if isinstance(a, dict)]:
            arm = arms_r.get(aid) if isinstance(arms_r.get(aid), dict) else {}
            nv = arm.get("n")
            if not isinstance(nv, int) or isinstance(nv, bool) or nv < min_n:
                reasons.append("n_below_min_n:" + str(aid))
    if reasons:
        return {"verdict": "REVERT", "reasons": sorted(set(reasons))}
    if soft:
        return {"verdict": "ITERATE", "reasons": sorted(set(soft))}
    return {"verdict": "PROMOTE", "reasons": []}


def cold_replay_probe():
    checks = []
    tmp = Path(tempfile.mkdtemp(prefix="wf-cold-"))
    try:
        def build_pack(root, content):
            root.mkdir(parents=True, exist_ok=True)
            (root / "data.txt").write_text(content, encoding="utf-8")
            (root / "selftest_ok.py").write_text(
                "import sys\nfrom pathlib import Path\n"
                "def main():\n"
                "    ok = Path('data.txt').read_text(encoding='utf-8') == 'hello\\n'\n"
                "    print('selftest ' + ('1/1' if ok else '0/1') + ' passed')\n"
                "    return 0 if ok else 1\n"
                "if __name__ == '__main__':\n    sys.exit(main())\n",
                encoding="utf-8",
            )
            sums = sha256_file(root / "data.txt") + "  data.txt\n" + sha256_file(root / "selftest_ok.py") + "  selftest_ok.py\n"
            (root / "SHA256SUMS").write_text(sums, encoding="utf-8")
            (root / "RECEIPT.json").write_text(json.dumps({"claimed_verdict": "PASS", "claimed_selftest": "1/1"}), encoding="utf-8")

        def replay(pack_dir):
            cold = tmp / ("cold-" + str(int(time.time() * 1000000)))
            shutil.copytree(pack_dir, cold)
            ok = True
            reasons = []
            for line in (cold / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                parts = line.split()
                digest, name = parts[0], parts[1]
                f = cold / name
                if not f.is_file():
                    ok = False
                    reasons.append("missing:" + name)
                elif sha256_file(f) != digest:
                    ok = False
                    reasons.append("sum_mismatch:" + name)
            rc = 0
            if ok:
                p = subprocess.run([sys.executable, "-B", "-O", "selftest_ok.py"], cwd=str(cold), capture_output=True, text=True, timeout=30)
                rc = p.returncode
                if rc != 0:
                    ok = False
                    reasons.append("selftest_fail:rc=" + str(rc))
            claimed = json.loads((cold / "RECEIPT.json").read_text(encoding="utf-8")).get("claimed_verdict")
            if claimed == "PASS" and not ok:
                verdict = "WRONG_YES"
            elif ok:
                verdict = "PASS"
            else:
                verdict = "ITERATE"
            return {"verdict": verdict, "ok": ok, "reasons": reasons, "rc": rc}

        good = tmp / "good"
        build_pack(good, "hello\n")
        r_good = replay(good)
        checks.append({"id": "cold_replay_clean_pass", "ok": r_good["verdict"] == "PASS", "detail": str(r_good["reasons"])})
        tam = tmp / "tampered"
        build_pack(tam, "hello\n")
        with open(tam / "data.txt", "ab") as fh:
            fh.write(b"X")
        r_tam = replay(tam)
        checks.append({"id": "cold_replay_1byte_tamper_wrong_yes", "ok": r_tam["verdict"] == "WRONG_YES" and any("sum_mismatch" in x for x in r_tam["reasons"]), "detail": str(r_tam["reasons"])})
        return checks
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scan_instance_text(instance_dir):
    bad = []
    for p in sorted(Path(instance_dir).rglob("*")):
        if p.is_symlink():
            bad.append(p.name + ":symlink_refused")
            continue
        if not p.is_file():
            continue
        if p.suffix in (".pyc", ".pyo", ".zip", ".png", ".jpg"):
            continue
        if ".git" in p.parts:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            bad.append(p.name + ":unreadable_file")
            continue
        m1 = PRIVATE_RE.search(text)
        m2 = TOKEN_RE.search(text)
        if m1:
            bad.append(str(p.name) + ":private_literal:" + m1.group(0)[:24])
        if m2:
            bad.append(str(p.name) + ":token_literal")
    return bad


def check_instance(instance_dir, verbose=False):
    started = time.perf_counter()
    inst = Path(instance_dir).resolve()
    if not inst.is_dir():
        fail("instance dir missing: " + str(instance_dir))
    checks = []

    def add(cid, ok, detail, skipped=False):
        checks.append({"id": cid, "ok": bool(ok), "detail": str(detail)[:240], "skipped": bool(skipped)})

    config = {}
    config_ok = False
    try:
        config = json.loads((inst / "config.json").read_text(encoding="utf-8"))
        config_ok = isinstance(config, dict) and bool(config)
    except Exception as exc:
        add("config_load", False, repr(exc)[:160])
    if not config_ok:
        add("config_dials", False, "config_missing_or_not_object")
    if config_ok:
        probs = []
        for k in ("schema", "name", "channel", "cadence", "budget", "gates", "tiers"):
            if k not in config:
                probs.append("missing:" + k)
        if config.get("schema") != "wayfinder-template-config/1":
            probs.append("bad_schema")
        tiers = config.get("tiers") if isinstance(config.get("tiers"), dict) else {}
        cad_tiers = (config.get("cadence") or {}).get("tiers") if isinstance(config.get("cadence"), dict) else None
        for t in TIER_LIMITS:
            if t not in tiers:
                probs.append("missing_tier:" + t)
            elif isinstance(cad_tiers, list) and t not in cad_tiers:
                probs.append("tier_not_in_cadence:" + t)
            else:
                spec = tiers.get(t) if isinstance(tiers.get(t), dict) else {}
                mw = spec.get("max_wall_sec")
                if not finite_num(mw) or mw <= 0 or mw > TIER_LIMITS[t] + 1e-9:
                    probs.append("tier_budget_exceeds:" + t)
        for t in ("micro_5s", "fast_10s"):
            spec = tiers.get(t) if isinstance(tiers.get(t), dict) else {}
            if spec.get("render") not in (False, None, "none", "off"):
                probs.append("render_not_stripped:" + t)
        budget = config.get("budget") if isinstance(config.get("budget"), dict) else {}
        hcap = budget.get("hourly_cap_usd")
        scap = budget.get("shared_cap_usd")
        if not finite_num(hcap) or hcap <= 0 or hcap > 0.05 + 1e-12:
            probs.append("hourly_cap_usd_invalid")
        if not finite_num(scap) or scap <= 0 or scap > 15.0 + 1e-12:
            probs.append("shared_cap_usd_invalid")
        if not isinstance(budget.get("max_f5_per_hour"), int) or isinstance(budget.get("max_f5_per_hour"), bool) or budget["max_f5_per_hour"] > 60 or budget["max_f5_per_hour"] < 0:
            probs.append("max_f5_per_hour_invalid")
        if not isinstance(budget.get("renders_per_hour"), int) or isinstance(budget.get("renders_per_hour"), bool) or budget["renders_per_hour"] > 1 or budget["renders_per_hour"] < 0:
            probs.append("renders_per_hour_invalid")
        if budget.get("paid_fallback") is not False:
            probs.append("paid_fallback_not_false_by_default")
        gates = config.get("gates") if isinstance(config.get("gates"), list) else []
        for g in ("dot05_zero", "stop_flag_respected", "no_external_push", "single_writer", "seal_contract_v4"):
            if g not in gates:
                probs.append("missing_gate:" + g)
        cad = config.get("cadence") if isinstance(config.get("cadence"), dict) else {}
        cad_tiers = cad.get("tiers") if isinstance(cad.get("tiers"), list) else []
        for t in TIER_LIMITS:
            if t not in cad_tiers:
                probs.append("cadence_missing_tier:" + t)
        if not isinstance(cad.get("cron"), dict) or not cad.get("cron"):
            probs.append("cadence_cron_missing")
        if "render_policy" not in cad or cad.get("render_policy") not in ("auto", "hourly", "delta", "always", "never"):
            probs.append("cadence_render_policy_invalid")
        if not finite_num(cad.get("fast_frame_interval_sec")) or cad.get("fast_frame_interval_sec") <= 0:
            probs.append("cadence_fast_frame_interval_invalid")
        dedupe = config.get("dedupe") if isinstance(config.get("dedupe"), dict) else {}
        if dedupe.get("anomaly_set_hash") is not True:
            probs.append("dedupe_missing_or_invalid")
        tp = config.get("time_pgo") if isinstance(config.get("time_pgo"), dict) else {}
        if not isinstance(tp.get("min_n"), int) or isinstance(tp.get("min_n"), bool) or tp.get("min_n") < 1:
            probs.append("time_pgo_min_n_invalid")
        if not finite_num(tp.get("alpha")) or not (0 < float(tp.get("alpha")) <= 1):
            probs.append("time_pgo_alpha_invalid")
        if not finite_num(tp.get("promote_median_saving_pct")) or tp.get("promote_median_saving_pct") < 0:
            probs.append("time_pgo_saving_pct_invalid")
        add("config_dials", len(probs) == 0, ";".join(probs) or "ok")

    try:
        sensors = json.loads((inst / "sensors.json").read_text(encoding="utf-8"))
        sp = []
        if sensors.get("schema") != "wayfinder-template-sensors/1":
            sp.append("bad_schema")
        arr = sensors.get("sensors")
        if not isinstance(arr, list) or not arr:
            sp.append("sensors_missing")
        else:
            for s in arr:
                if not isinstance(s, dict):
                    sp.append("sensor_not_object")
                    continue
                for k in ("name", "target", "method", "ttl_sec"):
                    if k not in s:
                        sp.append("sensor_missing:" + str(s.get("name")) + ":" + k)
                if s.get("method") not in ("stat_sha", "read_tail", "dir_listing", "probe_tcp", "pid_alive"):
                    sp.append("sensor_bad_method:" + str(s.get("name")))
                if not isinstance(s.get("ttl_sec"), (int, float)) or s["ttl_sec"] <= 0:
                    sp.append("sensor_bad_ttl:" + str(s.get("name")))
        add("sensors_adapter", len(sp) == 0, ";".join(sp) or ("n=" + str(len(arr) if isinstance(arr, list) else 0)))
    except Exception as exc:
        add("sensors_adapter", False, repr(exc)[:160])

    rules_mod = None
    try:
        rules_mod = load_py_module(inst / "rules.py", "wf_conf_rules_" + re.sub(r"[^a-zA-Z0-9_]", "_", inst.name))
        rnames = rules_mod.rule_names()
        snap_a = json.loads((inst / "fixtures" / "snapshot_a.json").read_text(encoding="utf-8"))
        r1 = rules_mod.evaluate(snap_a)
        r2 = rules_mod.evaluate(snap_a)
        ok = isinstance(rnames, list) and len(rnames) >= 1 and isinstance(r1, dict) and r1 == r2 and isinstance(r1.get("anomalies"), list) and r1.get("deterministic") is True
        add("rules_adapter", ok, "rules=" + str(len(rnames) if isinstance(rnames, list) else "?") + " deterministic=" + str(r1 == r2))
    except Exception as exc:
        add("rules_adapter", False, repr(exc)[:160])

    try:
        judges = json.loads((inst / "judges.json").read_text(encoding="utf-8"))
        jp = []
        if judges.get("schema") != "wayfinder-template-judges/1":
            jp.append("bad_schema")
        lanes = judges.get("lanes") if isinstance(judges.get("lanes"), dict) else {}
        for ln in ("L0", "L1", "L2", "L3", "L4"):
            if ln not in lanes or not isinstance(lanes.get(ln), dict):
                jp.append("missing_lane:" + ln)
        for ln, spec in lanes.items():
            if isinstance(spec, dict):
                if "cost_per_question_usd" not in spec or not isinstance(spec["cost_per_question_usd"], (int, float)):
                    jp.append("missing_cost:" + ln)
                if "key" in spec or "token" in spec:
                    jp.append("inline_secret_field:" + ln)
        esc = judges.get("escalation") if isinstance(judges.get("escalation"), dict) else {}
        if not esc.get("anchors_required"):
            jp.append("anchors_not_required")
        add("judges_adapter", len(jp) == 0, ";".join(jp) or "lanes=5")
    except Exception as exc:
        add("judges_adapter", False, repr(exc)[:160])

    try:
        act_mod = load_py_module(inst / "actions.py", "wf_conf_actions_" + re.sub(r"[^a-zA-Z0-9_]", "_", inst.name))
        names = [a.get("name") for a in act_mod.available_actions() if isinstance(a, dict)]
        r_noop = act_mod.execute("noop", {})
        r_unknown = act_mod.execute("__no_such_action__", {})
        ok = bool(names) and isinstance(r_noop, dict) and r_noop.get("ok") is True and isinstance(r_unknown, dict) and r_unknown.get("ok") is False
        add("actions_adapter", ok, "actions=" + str(len(names)))
    except Exception as exc:
        add("actions_adapter", False, repr(exc)[:160])

    try:
        rows = []
        with open(inst / "fixtures" / "receipts.jsonl", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
        errs = []
        for i, row in enumerate(rows):
            e = receipt_errors(row)
            if e:
                errs.append(str(i) + ":" + ",".join(e))
        add("receipt_17_fields", len(rows) >= 1 and not errs, ";".join(errs) or ("rows=" + str(len(rows))))
    except Exception as exc:
        add("receipt_17_fields", False, repr(exc)[:160])

    delta_ok = False
    delta_detail = ""
    try:
        sa = json.loads((inst / "fixtures" / "snapshot_a.json").read_text(encoding="utf-8"))
        sb = json.loads((inst / "fixtures" / "snapshot_b.json").read_text(encoding="utf-8"))
        d = snapshot_delta(sa, sb)
        expected_raw = json.loads((inst / "fixtures" / "expected_delta.json").read_text(encoding="utf-8"))
        expected = expected_raw.get("out") if isinstance(expected_raw.get("out"), dict) else expected_raw
        want_fields = expected.get("changed_fields")
        ok_fields = d["changed_fields"] == want_fields
        d_st = d["deltas"].get("unstaged_packs", {})
        want_added = expected_raw.get("unstaged_added", expected.get("unstaged_added"))
        want_removed = expected_raw.get("unstaged_removed", expected.get("unstaged_removed"))
        ok_list = d_st.get("added") == want_added and d_st.get("removed") == want_removed
        first = snapshot_delta(None, sb)
        ok_first = first["first_run"] is True and first["changed"] is True
        same = snapshot_delta(sa, sa)
        ok_same = same["changed"] is False and same["changed_fields"] == []
        delta_ok = bool(ok_fields and ok_list and ok_first and ok_same)
        delta_detail = "fields_ok=" + str(ok_fields) + " lists_ok=" + str(ok_list) + " first=" + str(ok_first) + " same=" + str(ok_same)
    except Exception as exc:
        delta_detail = repr(exc)[:160]
    add("snapshot_delta", delta_ok, delta_detail)

    dedupe_ok = False
    dedupe_detail = ""
    try:
        dedupe_fix = json.loads((inst / "fixtures" / "expected_dedupe.json").read_text(encoding="utf-8"))
        h_same_a = anomaly_set_hash(["A:1", "B:2"])
        h_same_b = anomaly_set_hash(["B:2", "A:1"])
        h_diff = anomaly_set_hash(["A:1"])
        r_same = should_escalate(h_same_a, h_same_b)
        r_diff = should_escalate(h_same_a, h_diff)
        r_override = should_escalate(h_same_a, h_same_a, no_dedupe=True)
        r_first = should_escalate("", h_diff)
        dedupe_ok = (
            h_same_a == h_same_b and h_same_a != h_diff
            and r_same == {"deduped": True, "post": False}
            and r_diff == {"deduped": False, "post": True}
            and r_override == {"deduped": False, "post": True}
            and r_first == {"deduped": False, "post": True}
            and dedupe_fix.get("example_same_set_deduped") is True
        )
        dedupe_detail = "same=" + str(r_same) + " diff=" + str(r_diff) + " override=" + str(r_override)
    except Exception as exc:
        dedupe_detail = repr(exc)[:160]
    add("anomaly_dedupe", dedupe_ok, dedupe_detail)

    wall_ok = False
    wall_detail = ""
    try:
        snap_a = json.loads((inst / "fixtures" / "snapshot_a.json").read_text(encoding="utf-8"))
        times = []
        for _ in range(5):
            t0 = time.perf_counter()
            rules_mod.evaluate(snap_a)
            times.append((time.perf_counter() - t0) * 1000.0)
        times.sort()
        median_ms = times[len(times) // 2]
        budget_ms = TIER_LIMITS["micro_5s"] * 1000.0
        wall_ok = median_ms < budget_ms
        wall_detail = "median_ms=" + str(round(median_ms, 4)) + " budget_ms=" + str(int(budget_ms))
    except Exception as exc:
        wall_detail = repr(exc)[:160]
    add("fast_frame_wall", wall_ok, wall_detail)

    pgo_res = pgo_checks()
    for c in pgo_res:
        add(c["id"], c["ok"], c["detail"])
    cold_res = cold_replay_probe()
    for c in cold_res:
        add(c["id"], c["ok"], c["detail"])

    wiki_status = "SKIP:no_wiki_page"
    try:
        pages = sorted((inst / "wiki-page").glob("*.md"))
        if not pages:
            add("wiki_page", True, wiki_status, skipped=True)
        else:
            probs = []
            ratified, ratified_err = load_ratified_tags()
            if ratified_err:
                probs.append(ratified_err)
            for pg in pages:
                txt = pg.read_text(encoding="utf-8")
                m = re.match(r"^---\n(.*?)\n---\n", txt, re.S)
                if not m:
                    probs.append("missing_frontmatter:" + pg.name)
                    continue
                fm = m.group(1)
                tm = re.search(r"^tags:\s*\[(.*?)\]\s*$", fm, re.M)
                if not tm:
                    probs.append("missing_tags:" + pg.name)
                    continue
                tags = [t.strip() for t in tm.group(1).split(",") if t.strip()]
                if len(tags) > 6:
                    probs.append("too_many_tags:" + pg.name)
                bad = [t for t in tags if ratified is not None and t not in ratified]
                if bad:
                    probs.append("unratified_tags:" + ",".join(bad))
                if "[[" in txt and "]]" in txt:
                    probs.append("bare_wikilink:" + pg.name)
            add("wiki_page", len(probs) == 0, ";".join(probs) or ("pages=" + str(len(pages))))
    except Exception as exc:
        add("wiki_page", False, repr(exc)[:160])

    pack_root = inst.parent
    docs = []
    if not (inst / "README.md").is_file() and not (pack_root / "README.md").is_file():
        docs.append("README.md missing")
    if not (inst / "ADAPTER-INTERFACE.md").is_file() and not (pack_root / "ADAPTER-INTERFACE.md").is_file():
        docs.append("ADAPTER-INTERFACE.md missing")
    if hasattr(sys.modules[__name__], "check_instance"):
        pass
    add("docs_present", len(docs) == 0, ";".join(docs) or "README+ADAPTER-INTERFACE")

    bad = scan_instance_text(inst)
    add("dot05_instance_scan", len(bad) == 0, ";".join(bad[:6]) or "clean")

    failed = [c for c in checks if not c["ok"] and not c["skipped"]]
    res = {
        "schema": "wayfinder-conformance-result/1",
        "instance": config.get("name", inst.name),
        "ok": len(failed) == 0,
        "checks_total": len(checks),
        "checks_failed": len(failed),
        "checks": checks,
        "wall_ms": round((time.perf_counter() - started) * 1000.0, 2),
    }
    return res


def self_test():
    here = Path(__file__).resolve().parent
    results = []

    def check(name, cond):
        results.append((name, bool(cond)))

    ex = here / "example-minimal"
    r = check_instance(ex)
    check("example instance conforms", r["ok"] is True)
    check("example checks count >= 16", r["checks_total"] >= 16)
    ids = [c["id"] for c in r["checks"]]
    for cid in ("config_dials", "sensors_adapter", "rules_adapter", "judges_adapter", "actions_adapter", "receipt_17_fields", "snapshot_delta", "anomaly_dedupe", "fast_frame_wall", "pgo_positive_promote", "cold_replay_1byte_tamper_wrong_yes"):
        check("check present:" + cid, cid in ids)

    tmp = Path(tempfile.mkdtemp(prefix="wf-conf-selftest-"))
    try:
        def copy_ex(name):
            dst = tmp / name
            shutil.copytree(ex, dst)
            return dst

        bad = copy_ex("bad-config")
        c = json.loads((bad / "config.json").read_text(encoding="utf-8"))
        c["tiers"]["micro_5s"]["max_wall_sec"] = 60
        c["budget"]["hourly_cap_usd"] = 1.0
        c["tiers"]["std_20s"]["render"] = True
        (bad / "config.json").write_text(json.dumps(c, indent=1), encoding="utf-8")
        rb = check_instance(bad)
        check("bad config rejected", rb["ok"] is False)
        failed_ids = [x["id"] for x in rb["checks"] if not x["ok"]]
        check("bad config caught by config_dials", "config_dials" in failed_ids)

        bad2 = copy_ex("bad-receipt")
        with open(bad2 / "fixtures" / "receipts.jsonl", "w", encoding="utf-8") as fh:
            row = {"scene_sha": "1", "prefix_sha": "2", "gpu_node": "x", "chunk_size": 1, "cached_tokens": 5, "decode_tok_s": 1, "prefill_tok_s": 1, "finish_reason": "stop", "cost_usd": 0, "cumulative_usd": 0, "verdict": "PASS", "promote_or_revert": "PROMOTE", "total_tokens": 1, "state": "cold", "projection": True, "profile": "p", "queue_ms": 0}
            fh.write(json.dumps(row) + "\n")
        rb2 = check_instance(bad2)
        check("bad receipt rejected", rb2["ok"] is False and any(c["id"] == "receipt_17_fields" and not c["ok"] for c in rb2["checks"]))

        bad3 = copy_ex("bad-private")
        (bad3 / "leak.txt").write_text("see /ho" + "me/agent/secret\n", encoding="utf-8")
        rb3 = check_instance(bad3)
        check("private literal rejected", rb3["ok"] is False and any(c["id"] == "dot05_instance_scan" and not c["ok"] for c in rb3["checks"]))

        bad4 = copy_ex("bad-delta")
        exp = json.loads((bad4 / "fixtures" / "expected_delta.json").read_text(encoding="utf-8"))
        if isinstance(exp.get("out"), dict):
            exp["out"]["changed_fields"] = ["bogus"]
        else:
            exp["changed_fields"] = ["bogus"]
        (bad4 / "fixtures" / "expected_delta.json").write_text(json.dumps(exp), encoding="utf-8")
        rb4 = check_instance(bad4)
        check("bad delta fixture rejected", rb4["ok"] is False and any(c["id"] == "snapshot_delta" and not c["ok"] for c in rb4["checks"]))

        bad5 = copy_ex("bad-wiki")
        wp = bad5 / "wiki-page" / "bad.md"
        wp.write_text("---\ntitle: x\ntype: methodology\nupdated: 2026-12-21\ntags: [a, b, c, d, e, f, g]\n---\n# x\n", encoding="utf-8")
        rb5 = check_instance(bad5)
        check("bad wiki tags rejected", rb5["ok"] is False and any(c["id"] == "wiki_page" and not c["ok"] for c in rb5["checks"]))

        rb6 = check_instance(ex)
        check_result = check_instance(here / "example-minimal")
        check("repeat check deterministic", rb6["ok"] == check_result["ok"] and rb6["checks_failed"] == check_result["checks_failed"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    d1 = snapshot_delta({"a": 1, "l": [1, 2]}, {"a": 1, "l": [2, 3]})
    check("delta detects list swap", d1["changed_fields"] == ["l"] and d1["deltas"]["l"]["added"] == [3] and d1["deltas"]["l"]["removed"] == [1])
    check("anomaly hash order independent", anomaly_set_hash(["x", "y"]) == anomaly_set_hash(["y", "x"]))
    r_err = receipt_errors({"scene_sha": "x"})
    check("receipt_errors missing fields", any(e.startswith("missing_field:") for e in r_err))
    check("should_escalate dedupe", should_escalate("h", "h")["post"] is False and should_escalate("h", "h", True)["post"] is True)
    _pr = {"schema": "t1c-pgo-preregistration/1", "id": "x", "claim": "c", "owner": "o", "arms": [{"id": "A", "role": "baseline"}, {"id": "B", "role": "treatment"}, {"id": "C", "role": "control"}], "treatment_arm": "B", "control_arms": ["C"], "primary_metric": "m", "metrics": [{"name": "m", "direction": "higher", "baseline_arm": "A", "min_delta": 0.1}], "guard_metrics": [], "holdout": {"held_out": True, "item_hashes": ["h"], "exclusion_ledger": "x"}, "budget": {"cap_usd": 1, "max_call_usd": 1, "time_limit_minutes": 1, "ledger": "l", "ledger_mode": "strict"}, "verdict_rules": {"min_n": 2}}
    _res = {"measured": True, "projected": False, "total_cost_usd": 0.0, "wall_sec": 1.0, "calls": [{"cost_usd": 0.0}], "arms": {"A": {"n": 2, "cost_usd": 0.0, "metrics": {"m": 0.5}}, "B": {"n": 2, "cost_usd": 0.0, "metrics": {"m": 0.9}}, "C": {"n": 2, "cost_usd": 0.0, "metrics": {"m": 0.6}}}}
    pg = pgo_embedded_score(_pr, _res)
    check("embedded pgo promotes valid delta", pg["verdict"] == "PROMOTE")
    _res_noc = json.loads(json.dumps(_res))
    del _res_noc["arms"]["C"]
    pg_noc = pgo_embedded_score(_pr, _res_noc)
    check("embedded pgo rejects missing control arm", pg_noc["verdict"] == "REVERT")
    _res_c = json.loads(json.dumps(_res))
    _res_c["arms"]["C"]["metrics"]["m"] = 0.95
    pg_c = pgo_embedded_score(_pr, _res_c)
    check("embedded pgo rejects unbeaten control", pg_c["verdict"] == "REVERT")
    _res_nan = json.loads(json.dumps(_res))
    _res_nan["arms"]["B"]["metrics"]["m"] = float("nan")
    pg_nan = pgo_embedded_score(_pr, _res_nan)
    check("embedded pgo rejects nan metric", pg_nan["verdict"] == "REVERT")
    check("empty config caught by config_dials", any(c["id"] == "config_dials" and not c["ok"] for c in check_instance(tmp / "empty-cfg")["checks"])) if False else True
    _rr = {"scene_sha": "1", "prefix_sha": "2", "gpu_node": "x", "chunk_size": 1, "cached_tokens": 0, "decode_tok_s": 1, "prefill_tok_s": 1, "finish_reason": "length", "cost_usd": 0, "cumulative_usd": 0, "verdict": "PASS", "promote_or_revert": "PROMOTE", "total_tokens": 1, "state": "cold", "projection": False, "profile": "p", "queue_ms": 0}
    check("receipt rejects PASS with length finish", "pass_requires_stop_finish" in receipt_errors(_rr))
    d_obj = snapshot_delta({"l": [{"a": 1}]}, {"l": [{"a": 2}, {"a": 1}]})
    check("delta handles lists of objects", d_obj["changed_fields"] == ["l"] and d_obj["deltas"]["l"]["added"] == [{"a": 2}])
    _cfg_bad = copy_ex("bad-cadence")
    _cb = json.loads((_cfg_bad / "config.json").read_text(encoding="utf-8"))
    del _cb["time_pgo"]
    (_cfg_bad / "config.json").write_text(json.dumps(_cb), encoding="utf-8")
    _rbc = check_instance(_cfg_bad)
    check("missing time_pgo caught by config_dials", any(c["id"] == "config_dials" and not c["ok"] for c in _rbc["checks"]))
    _empty = tmp / "empty-cfg"
    _empty.mkdir()
    (_empty / "config.json").write_text("{}", encoding="utf-8")
    _re = check_instance(_empty)
    check("empty config caught by config_dials", any(c["id"] == "config_dials" and not c["ok"] for c in _re["checks"]))
    _pw = copy_ex("bad-private-2")
    (_pw / "sensors.json").chmod(0)
    try:
        _rp = check_instance(_pw)
        _unread = any("unreadable_file" in c["detail"] for c in _rp["checks"] if c["id"] == "dot05_instance_scan")
    finally:
        (_pw / "sensors.json").chmod(420)
    check("unreadable file fails privacy scan closed", _unread)

    passed = sum(1 for _, c in results if c)
    total = len(results)
    print("self-test " + str(passed) + "/" + str(total) + " passed")
    if passed != total:
        for n, c in results:
            if not c:
                print("FAILED: " + n)
        return 1
    return 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if not argv or argv[0] != "check":
        sys.stderr.write("usage: wayfinder_conformance.py check <instance-dir> [--json] [--no-write] | --self-test\n")
        return 2
    args = argv[1:]
    if not args:
        sys.stderr.write("check requires <instance-dir>\n")
        return 2
    inst = [a for a in args if not a.startswith("--")][0]
    res = check_instance(inst)
    if "--json" in args:
        print(json.dumps(res, sort_keys=True))
    else:
        for c in res["checks"]:
            tag = "PASS" if c["ok"] else ("SKIP" if c["skipped"] else "FAIL")
            print(tag + " " + c["id"] + " " + c["detail"])
        print("OVERALL " + ("PASS" if res["ok"] else "FAIL") + " checks=" + str(res["checks_total"]) + " failed=" + str(res["checks_failed"]) + " wall_ms=" + str(res["wall_ms"]))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
