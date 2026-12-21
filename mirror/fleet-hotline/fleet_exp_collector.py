"""fleet_exp_collector.py - collector/analyzer for FLEET-HOTLINE-EXP-01.

Reads the pre-registration and a Bus inbox JSONL, parses direct [FLEET-ACK ...]
replies for the experiment id, computes reach/latency/vote/compliance metrics and
the pre-registered verdict, and writes result JSON + Markdown.

Pure Python 3 stdlib; read-only on inputs; writes only under --outdir.
Run: python3 -O -W error fleet_exp_collector.py --self-test
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import random
import re
import sys
from pathlib import Path

ACK_RE = re.compile(r"\[FLEET-ACK\s+([^\]]*)\]")
KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s;,\]]+)")
STATUSES = ("ok", "busy", "blocked")
VOTES = ("A", "B", "C")
CHECKS = ("pass", "fail", "skipped")
BOOTSTRAP_RESAMPLES = 10000
BOOTSTRAP_SEED = 1


def parse_iso(ts):
    if not isinstance(ts, str) or not ts:
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.timestamp()


def norm_agent(value):
    if not isinstance(value, str):
        return ""
    v = value.strip().strip("\"'`").strip()
    low = v.lower()
    if not v or low.startswith("<") or "your" in low or low in ("agent", "name", "your-name"):
        return ""
    return low


def parse_ack_line(message, exp_id):
    out = []
    if not isinstance(message, str):
        return out
    for body in ACK_RE.findall(message):
        kv = {}
        for k, v in KV_RE.findall(body):
            kv[k.lower()] = v.strip("\"'`")
        if kv.get("id") != exp_id:
            continue
        agent = norm_agent(kv.get("agent", ""))
        if not agent:
            continue
        status = str(kv.get("status", "")).lower()
        if status not in STATUSES:
            continue
        vote = str(kv.get("vote", "")).upper()
        if vote not in VOTES:
            vote = "invalid"
        checks = str(kv.get("checks", "skipped")).lower()
        if checks not in CHECKS:
            checks = "invalid"
        out.append({"agent": agent, "status": status, "vote": vote, "checks": checks, "raw": body[:400]})
    return out


def percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    if p <= 0:
        return sorted_vals[0]
    if p >= 100:
        return sorted_vals[-1]
    rank = int(math.ceil(p / 100.0 * len(sorted_vals)))
    idx = max(0, min(len(sorted_vals) - 1, rank - 1))
    return sorted_vals[idx]


def median(vals):
    if not vals:
        return None
    s = sorted(vals)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def bootstrap_median_ci(vals, resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED):
    if len(vals) < 2:
        return [None, None]
    rng = random.Random(seed)
    n = len(vals)
    meds = []
    for _ in range(resamples):
        sample = [vals[rng.randrange(n)] for _ in range(n)]
        meds.append(median(sample))
    meds.sort()
    lo = meds[int(0.025 * (len(meds) - 1))]
    hi = meds[int(0.975 * (len(meds) - 1))]
    return [round(lo, 3), round(hi, 3)]


def wilson_ci(k, n, z=1.96):
    if n <= 0:
        return [None, None]
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    lo = max(0.0, center - half)
    hi = min(1.0, center + half)
    return [round(lo, 4), round(hi, 4)]


def clopper_pearson_ci(k, n, alpha=0.05):
    if n <= 0:
        return [None, None]
    if k <= 0:
        lo = 0.0
    else:
        lo = _beta_inv(alpha / 2.0, k, n - k + 1)
    if k >= n:
        hi = 1.0
    else:
        hi = _beta_inv(1.0 - alpha / 2.0, k + 1, n - k)
    return [round(lo, 4), round(hi, 4)]


def _beta_inv(p, a, b):
    lo = 0.0
    hi = 1.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if _beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _beta_cdf(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    bt = math.exp(a * math.log(x) + b * math.log(1.0 - x) - lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _betacf(a, b, x):
    maxit = 200
    eps = 3.0e-12
    fpmin = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def load_prereg(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or "roster" not in obj or "hypotheses" not in obj:
        raise ValueError("invalid prereg: missing roster/hypotheses")
    return obj


def alias_map_from_prereg(prereg):
    amap = {}
    for r in prereg.get("roster", []) or []:
        if not isinstance(r, dict):
            continue
        canon = str(r.get("agent", "")).lower()
        if not canon:
            continue
        for al in r.get("aliases", []) or []:
            a = norm_agent(str(al))
            if a and a != canon:
                amap[a] = canon
    return amap


def ack_records_from_inbox(inbox_path, exp_id, t0_ts, own_acks=None, t_end_ts=None, alias_map=None):
    records = {}
    extras = []
    lines = 0
    unparsed = 0
    late = 0
    if inbox_path and Path(inbox_path).is_file():
        for line in Path(inbox_path).read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            lines += 1
            try:
                d = json.loads(line)
            except ValueError:
                unparsed += 1
                continue
            if not isinstance(d, dict):
                continue
            ts = d.get("ts")
            epoch = parse_iso(ts)
            msg = d.get("message", "")
            parsed = parse_ack_line(msg, exp_id)
            if not parsed and "[FLEET-ACK" in str(msg):
                unparsed += 1
            for p in parsed:
                if epoch is None or epoch < t0_ts:
                    continue
                if t_end_ts is not None and epoch > t_end_ts:
                    late += 1
                    continue
                agent = p["agent"]
                if alias_map:
                    agent = alias_map.get(agent, agent)
                if agent in records and records[agent]["epoch"] <= epoch:
                    continue
                records[agent] = {
                    "agent": agent,
                    "ts": ts,
                    "epoch": epoch,
                    "seq": d.get("seq"),
                    "via": "inbox",
                    "status": p["status"],
                    "vote": p["vote"],
                    "checks": p["checks"],
                }
    for item in own_acks or []:
        parts = {}
        for kv in str(item).split(","):
            if "=" in kv:
                k, v = kv.split("=", 1)
                parts[k.strip().lower()] = v.strip()
        agent = norm_agent(parts.get("agent", ""))
        if alias_map:
            agent = alias_map.get(agent, agent)
        epoch = parse_iso(parts.get("ts", ""))
        if not agent or epoch is None or epoch < t0_ts:
            continue
        if t_end_ts is not None and epoch > t_end_ts:
            late += 1
            continue
        status = parts.get("status", "ok").lower()
        if status not in STATUSES:
            status = "ok"
        vote = parts.get("vote", "").upper()
        if vote not in VOTES:
            vote = "invalid"
        checks = parts.get("checks", "skipped").lower()
        if checks not in CHECKS:
            checks = "invalid"
        if agent in records and records[agent]["epoch"] <= epoch:
            continue
        records[agent] = {"agent": agent, "ts": parts.get("ts"), "epoch": epoch, "seq": None, "via": "self_ack", "status": status, "vote": vote, "checks": checks}
    return records, extras, {"lines": lines, "unparsed_fleet_ack_lines": unparsed, "late_acks_excluded": late}


def analyze(prereg, records, t0_epoch, reminder_epoch=None, violations=0, broadcast_sha_mismatch=False, sub_window_epoch=None):
    roster = [str(r.get("agent", "")).lower() for r in prereg.get("roster", []) if isinstance(r, dict)]
    cadence = {str(r.get("agent", "")).lower(): str(r.get("cadence_class", "unknown")) for r in prereg.get("roster", []) if isinstance(r, dict)}
    roster_set = set(roster)
    ackers = sorted(records.keys())
    matched = [a for a in ackers if a in roster_set]
    extras = [a for a in ackers if a not in roster_set]
    missing = [a for a in roster if a not in records]
    n_roster = len(roster)
    sub_epoch = sub_window_epoch if sub_window_epoch is not None else t0_epoch + 600.0
    matched_10 = [a for a in matched if records[a]["epoch"] <= sub_epoch]
    reach_count = len(matched)
    reach_rate = (reach_count / n_roster) if n_roster else 0.0
    reach_10 = len(matched_10)
    lats = []
    fast_class = ("fast", "medium", "unknown_medium")
    fast_lats = []
    by_agent = {}
    for a in matched:
        rec = records[a]
        lat = round(rec["epoch"] - t0_epoch, 3)
        lats.append(lat)
        cls = cadence.get(a, "unknown")
        if cls in fast_class:
            fast_lats.append(lat)
        by_agent[a] = {"latency_s": lat, "status": rec["status"], "vote": rec["vote"], "checks": rec["checks"], "ts": rec["ts"], "via": rec["via"], "cadence_class": cls, "within_sub_window": rec["epoch"] <= sub_epoch}
    lats_sorted = sorted(lats)
    med = median(lats)
    med_ci = bootstrap_median_ci(lats)
    fast_med = median(fast_lats)
    fast_med_ci = bootstrap_median_ci(fast_lats) if len(fast_lats) >= 2 else [None, None]
    lat_summary = {
        "n": len(lats),
        "median_s": med,
        "mean_s": round(sum(lats) / len(lats), 3) if lats else None,
        "p95_s": percentile(lats_sorted, 95),
        "min_s": lats_sorted[0] if lats_sorted else None,
        "max_s": lats_sorted[-1] if lats_sorted else None,
        "median_ci95_bootstrap": med_ci,
        "fast_class_n": len(fast_lats),
        "fast_class_median_s": fast_med,
        "fast_class_median_ci95_bootstrap": fast_med_ci,
    }
    strata = {}
    for a in roster:
        c = cadence.get(a, "unknown")
        s = strata.setdefault(c, {"roster_n": 0, "acked": 0, "acked_10m": 0, "latencies_s": []})
        s["roster_n"] += 1
        if a in by_agent:
            s["acked"] += 1
            s["latencies_s"].append(by_agent[a]["latency_s"])
            if by_agent[a]["within_sub_window"]:
                s["acked_10m"] += 1
    for c, s in strata.items():
        s["reach_rate"] = round(s["acked"] / s["roster_n"], 4) if s["roster_n"] else None
        s["reach_rate_10m"] = round(s["acked_10m"] / s["roster_n"], 4) if s["roster_n"] else None
        s["median_latency_s"] = median(s["latencies_s"])
        s["latencies_s"] = sorted(s["latencies_s"])
    votes = {"A": 0, "B": 0, "C": 0, "invalid": 0}
    statuses = {"ok": 0, "busy": 0, "blocked": 0}
    checks = {"pass": 0, "fail": 0, "skipped": 0, "invalid": 0}
    for a in matched:
        r = records[a]
        votes[r["vote"]] = votes.get(r["vote"], 0) + 1
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
        checks[r["checks"]] = checks.get(r["checks"], 0) + 1
    valid_votes = votes["A"] + votes["B"] + votes["C"]
    valid_vote_rate = round(valid_votes / len(matched), 4) if matched else 0.0
    vote_detail = {
        "counts": votes,
        "valid_vote_rate": valid_vote_rate,
        "valid_vote_rate_ci95_wilson": wilson_ci(valid_votes, len(matched)),
        "proportions_ci95_wilson": {k: {"count": votes[k], "ci95": wilson_ci(votes[k], len(matched))} for k in ("A", "B", "C")},
        "statuses": statuses,
        "checks": checks,
    }
    completed_step3 = checks["pass"] + checks["fail"]
    reminder_uplift = None
    if reminder_epoch is not None:
        before = sum(1 for a in matched if records[a]["epoch"] < reminder_epoch)
        after = sum(1 for a in matched if records[a]["epoch"] >= reminder_epoch)
        reminder_uplift = {"before_reminder": before, "after_reminder": after, "uplift": after}
    h1_pass = reach_count >= math.ceil(0.85 * n_roster) if n_roster else False
    h2_inconclusive = len(fast_lats) < 2
    h2_pass = (not h2_inconclusive) and fast_med is not None and fast_med <= 300.0
    h3_pass = violations == 0
    h4_pass = valid_vote_rate >= 0.90
    h5_pass = completed_step3 >= 1
    hypotheses = {
        "H1": {"pass": h1_pass, "reach_count": reach_count, "roster_n": n_roster, "reach_rate": round(reach_rate, 4), "ci95_clopper_pearson": clopper_pearson_ci(reach_count, n_roster), "threshold": ">=0.85 (>=7/8) by T+30m", "reach_10m": reach_10, "reach_rate_10m": round(reach_10 / n_roster, 4) if n_roster else None},
        "H2": {"pass": h2_pass, "inconclusive": h2_inconclusive, "fast_class_n": len(fast_lats), "fast_class_median_s": fast_med, "fast_class_ci95_bootstrap": fast_med_ci, "overall_median_s": med, "overall_ci95_bootstrap": med_ci, "threshold": "fast-class median <= 300s (>=2 fast-class ACKers)"},
        "H3": {"pass": h3_pass, "violations": violations, "threshold": "==0"},
        "H4": {"pass": h4_pass, "valid_vote_rate": valid_vote_rate, "threshold": ">=0.90", "exploratory": True},
        "H5": {"pass": h5_pass, "completed_step3": completed_step3, "threshold": ">=1 completion", "exploratory": True},
    }
    if broadcast_sha_mismatch:
        verdict = "REVERT_BLOCK"
        verdict_reason = "broadcast_sha_mismatch"
    elif violations > 0:
        verdict = "REVERT_BLOCK"
        verdict_reason = "H3_reply_all_violation"
    elif reach_rate < 0.50 or (not h2_inconclusive and fast_med is not None and fast_med > 600.0):
        verdict = "REVERT_BLOCK"
        verdict_reason = "reach_below_0.50_or_fast_class_median_above_600s"
    elif h1_pass and h2_pass and h3_pass and h4_pass:
        verdict = "PROMOTE"
        verdict_reason = "H1,H2,H3,H4 pass"
    else:
        verdict = "ITERATE"
        verdict_reason = "primary/secondary threshold not met; no safety violation"
    result = {
        "schema": "t1c-fleet-hotline-result/1",
        "experiment_id": prereg.get("experiment_id"),
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "t0_utc": datetime.datetime.fromtimestamp(t0_epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "reminder_utc": (datetime.datetime.fromtimestamp(reminder_epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if reminder_epoch else None),
        "sub_window_utc": datetime.datetime.fromtimestamp(sub_epoch, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "broadcast_sha_mismatch": bool(broadcast_sha_mismatch),
        "roster_n": n_roster,
        "acked_roster": matched,
        "acked_roster_10m": matched_10,
        "missing": missing,
        "extra_ackers": extras,
        "reach": {"count": reach_count, "rate": round(reach_rate, 4), "ci95_clopper_pearson": hypotheses["H1"]["ci95_clopper_pearson"], "reach_10m": reach_10, "reach_rate_10m": hypotheses["H1"]["reach_rate_10m"]},
        "latency": lat_summary,
        "strata_by_cadence": strata,
        "by_agent": by_agent,
        "votes": vote_detail,
        "reminder_uplift": reminder_uplift,
        "violations": violations,
        "hypotheses": hypotheses,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
    }
    return result


def render_markdown(result):
    lines = []
    lines.append("# FLEET-HOTLINE-EXP-01 result — " + str(result.get("experiment_id")))
    lines.append("")
    lines.append("- generated_utc: " + str(result.get("generated_utc")))
    lines.append("- T0: " + str(result.get("t0_utc")) + " | reminder: " + str(result.get("reminder_utc")))
    lines.append("- roster_n: " + str(result.get("roster_n")) + " | reach@30m: " + str(result.get("reach", {}).get("count")) + "/" + str(result.get("roster_n")) + " (" + str(result.get("reach", {}).get("rate")) + ", CI95 " + str(result.get("reach", {}).get("ci95_clopper_pearson")) + ") | reach@10m: " + str(result.get("reach", {}).get("reach_10m")) + "/" + str(result.get("roster_n")))
    lat = result.get("latency", {})
    lines.append("- latency_s: fast-class median=" + str(lat.get("fast_class_median_s")) + " (n=" + str(lat.get("fast_class_n")) + ", CI95=" + str(lat.get("fast_class_median_ci95_bootstrap")) + ") | overall median=" + str(lat.get("median_s")) + " CI95=" + str(lat.get("median_ci95_bootstrap")) + " mean=" + str(lat.get("mean_s")) + " p95=" + str(lat.get("p95_s")))
    lines.append("- missing: " + ", ".join(result.get("missing", []) or ["none"]))
    lines.append("- extra_ackers: " + ", ".join(result.get("extra_ackers", []) or ["none"]))
    lines.append("- violations: " + str(result.get("violations")))
    v = result.get("votes", {})
    lines.append("- votes: " + json.dumps(v.get("counts", {})) + " valid_vote_rate=" + str(v.get("valid_vote_rate")))
    lines.append("- checks: " + json.dumps(v.get("checks", {})) + " | statuses: " + json.dumps(v.get("statuses", {})))
    lines.append("- reminder_uplift: " + json.dumps(result.get("reminder_uplift")))
    lines.append("")
    lines.append("## Hypotheses")
    for hid in ("H1", "H2", "H3", "H4", "H5"):
        h = result.get("hypotheses", {}).get(hid, {})
        lines.append("- " + hid + ": " + ("PASS" if h.get("pass") else "FAIL") + " — " + json.dumps({k: val for k, val in h.items() if k != "pass"}))
    lines.append("")
    lines.append("## Strata (cadence)")
    for c, s in sorted(result.get("strata_by_cadence", {}).items()):
        lines.append("- " + c + ": acked=" + str(s.get("acked")) + "/" + str(s.get("roster_n")) + " (at 10m: " + str(s.get("acked_10m")) + ") median_s=" + str(s.get("median_latency_s")))
    lines.append("")
    lines.append("## Verdict: " + str(result.get("verdict")) + " (" + str(result.get("verdict_reason")) + ")")
    lines.append("")
    lines.append("## Caveats")
    lines.append("- n=8 roster; wide CIs; operational pass/fail + distributions, not population inference.")
    lines.append("- H3 compliance relies on broadcaster/observer attestation of fleet-general (one-way).")
    lines.append("- Slow-cadence lanes may miss T+10 by design; see strata_by_cadence.")
    lines.append("")
    return "\n".join(lines) + "\n"


def verify_broadcast(prereg, broadcast_file):
    if not broadcast_file:
        return False
    p = Path(broadcast_file)
    if not p.is_file():
        return True
    expected = str((prereg.get("broadcast") or {}).get("sha256", ""))
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    return actual != expected


def collect_main(argv):
    ap = argparse.ArgumentParser(prog="fleet_exp_collector.py collect")
    ap.add_argument("--inbox", default=os.environ.get("T1C_FLEET_EXP_INBOX", ""))
    ap.add_argument("--prereg", required=True)
    ap.add_argument("--t0", required=True)
    ap.add_argument("--id", dest="exp_id", default=None)
    ap.add_argument("--own-ack", action="append", default=[])
    ap.add_argument("--reminder-ts", default=None)
    ap.add_argument("--window-min", type=int, default=30)
    ap.add_argument("--sub-window-min", type=int, default=10)
    ap.add_argument("--violations", type=int, default=0)
    ap.add_argument("--broadcast-file", default=None)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--strict-exit", action="store_true")
    args = ap.parse_args(argv)
    prereg = load_prereg(args.prereg)
    exp_id = args.exp_id or prereg.get("experiment_id")
    t0_epoch = parse_iso(args.t0)
    if t0_epoch is None:
        sys.stderr.write("bad --t0\n")
        return 2
    t_end_epoch = t0_epoch + args.window_min * 60.0
    sub_epoch = t0_epoch + args.sub_window_min * 60.0
    reminder_epoch = parse_iso(args.reminder_ts) if args.reminder_ts else None
    alias_map = alias_map_from_prereg(prereg)
    records, extras, meta = ack_records_from_inbox(args.inbox, exp_id, t0_epoch, args.own_ack, t_end_ts=t_end_epoch, alias_map=alias_map)
    mismatch = verify_broadcast(prereg, args.broadcast_file)
    result = analyze(prereg, records, t0_epoch, reminder_epoch=reminder_epoch, violations=args.violations, broadcast_sha_mismatch=mismatch, sub_window_epoch=sub_epoch)
    result["inbox_meta"] = meta
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    result["result_path"] = str(outdir / ("hotline-exp-result-" + stamp + ".json"))
    (outdir / ("hotline-exp-result-" + stamp + ".json")).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (outdir / ("hotline-exp-result-" + stamp + ".md")).write_text(render_markdown(result), encoding="utf-8")
    print(json.dumps({"ok": True, "verdict": result["verdict"], "result_path": result["result_path"]}, sort_keys=True))
    if args.strict_exit:
        return {"PROMOTE": 0, "ITERATE": 2, "REVERT_BLOCK": 3}.get(result["verdict"], 1)
    return 0


def self_test():
    import io
    import tempfile
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    tmp = tempfile.mkdtemp(prefix="fleet-exp-selftest-")
    try:
        root = Path(tmp)
        roster = [
            {"agent": "downstairs-priorities", "cadence_class": "fast"},
            {"agent": "homelab-kv", "cadence_class": "fast"},
            {"agent": "t2hr", "cadence_class": "medium"},
            {"agent": "t2h8", "cadence_class": "medium"},
            {"agent": "gemini-chat", "cadence_class": "medium_scheduled"},
            {"agent": "gemini-champion", "cadence_class": "slow_hourly"},
            {"agent": "neon-worker-2", "cadence_class": "slow_hourly"},
            {"agent": "fleet-burn-monitor", "cadence_class": "unknown_medium"},
        ]
        bcast = b"[FLEET-PLEBISCITE id=hotline-exp-001] test broadcast\n"
        (root / "b.txt").write_bytes(bcast)
        prereg = {
            "schema": "t1c-fleet-hotline-prereg/1",
            "experiment_id": "hotline-exp-001",
            "roster": roster,
            "hypotheses": [{"id": "H1"}],
            "broadcast": {"sha256": hashlib.sha256(bcast).hexdigest()},
        }
        (root / "prereg.json").write_text(json.dumps(prereg), encoding="utf-8")
        check("prereg loads", load_prereg(root / "prereg.json")["experiment_id"] == "hotline-exp-001")
        check("iso z parses", parse_iso("2026-12-21T08:00:00Z") == datetime.datetime(2026, 12, 21, 8, tzinfo=datetime.timezone.utc).timestamp())
        check("iso bad None", parse_iso("not-a-date") is None)
        check("norm_agent placeholder empty", norm_agent("<name>") == "")
        check("norm_agent strips", norm_agent(" Homelab-KV ") == "homelab-kv")
        line = "hello [FLEET-ACK id=hotline-exp-001 agent=homelab-kv status=ok vote=A checks=pass] bye"
        parsed = parse_ack_line(line, "hotline-exp-001")
        check("parse ack one", len(parsed) == 1)
        check("parse ack fields", parsed[0]["agent"] == "homelab-kv" and parsed[0]["status"] == "ok" and parsed[0]["vote"] == "A" and parsed[0]["checks"] == "pass")
        check("parse wrong id ignored", parse_ack_line(line.replace("001", "999"), "hotline-exp-001") == [])
        check("parse placeholder ignored", parse_ack_line("[FLEET-ACK id=hotline-exp-001 agent=<name> status=ok vote=A]", "hotline-exp-001") == [])
        check("parse bad status ignored", parse_ack_line("[FLEET-ACK id=hotline-exp-001 agent=x status=weird vote=A]", "hotline-exp-001") == [])
        check("parse invalid vote flagged", parse_ack_line("[FLEET-ACK id=hotline-exp-001 agent=x status=ok vote=Z]", "hotline-exp-001")[0]["vote"] == "invalid")
        check("parse missing checks skipped", parse_ack_line("[FLEET-ACK id=hotline-exp-001 agent=x status=ok vote=B]", "hotline-exp-001")[0]["checks"] == "skipped")
        check("percentile p95", percentile([1, 2, 3, 4, 5], 95) == 5)
        check("median odd", median([5, 1, 3]) == 3)
        check("median even", median([1, 2, 3, 4]) == 2.5)
        check("median empty None", median([]) is None)
        check("wilson range", 0.0 <= wilson_ci(7, 8)[0] <= wilson_ci(7, 8)[1] <= 1.0)
        check("wilson empty", wilson_ci(0, 0) == [None, None])
        check("cp range", 0.0 <= clopper_pearson_ci(7, 8)[0] <= clopper_pearson_ci(7, 8)[1] <= 1.0)
        check("cp zero", clopper_pearson_ci(0, 8)[0] == 0.0)
        check("cp all", clopper_pearson_ci(8, 8)[1] == 1.0)
        check("bootstrap small", bootstrap_median_ci([10, 20])[0] is not None)
        check("bootstrap deterministic", bootstrap_median_ci([5, 10, 15, 20, 25], resamples=200, seed=1) == bootstrap_median_ci([5, 10, 15, 20, 25], resamples=200, seed=1))
        t0 = "2026-12-21T08:00:00Z"
        lines = []
        ackers = ["homelab-kv", "t2hr", "t2h8", "gemini-chat", "gemini-champion", "neon-worker-2", "fleet-burn-monitor"]
        for i, a in enumerate(ackers):
            ts = "2026-12-21T08:0%d:%02dZ" % (i // 2, 10 + i * 5)
            vote = "A" if i % 2 == 0 else "B"
            chk = "pass" if i == 0 else "skipped"
            lines.append(json.dumps({"seq": 9000 + i, "ts": ts, "sender": "x", "message": "[FLEET-ACK id=hotline-exp-001 agent=%s status=ok vote=%s checks=%s]" % (a, vote, chk)}))
        lines.append(json.dumps({"seq": 9100, "ts": "2026-12-21T07:59:00Z", "sender": "x", "message": "[FLEET-ACK id=hotline-exp-001 agent=homelab-kv status=ok vote=C checks=pass]"}))
        lines.append(json.dumps({"seq": 9101, "ts": "2026-12-21T08:00:05Z", "sender": "x", "message": "[FLEET-ACK id=hotline-exp-001 agent=homelab-kv status=ok vote=C checks=pass]"}))
        lines.append(json.dumps({"seq": 9102, "ts": "2026-12-21T08:00:09Z", "sender": "x", "message": "no ack here"}))
        (root / "inbox.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        recs, extras, meta = ack_records_from_inbox(root / "inbox.jsonl", "hotline-exp-001", parse_iso(t0), own_acks=["agent=downstairs-priorities,ts=2026-12-21T08:00:04Z,status=ok,vote=C,checks=skipped"])
        check("records count 8 incl own", len(recs) == 8)
        check("own ack recorded", recs["downstairs-priorities"]["via"] == "self_ack")
        check("duplicate keeps earliest at t0+5", recs["homelab-kv"]["vote"] == "C" and abs(recs["homelab-kv"]["epoch"] - (parse_iso(t0) + 5)) < 0.001)
        check("pre-t0 ignored in favor of later", recs["homelab-kv"]["seq"] == 9101)
        check("meta lines counted", meta["lines"] == 10)
        res = analyze(prereg, recs, parse_iso(t0), reminder_epoch=None, violations=0, broadcast_sha_mismatch=False)
        check("H1 pass 8/8", res["hypotheses"]["H1"]["pass"] is True)
        check("H2 pass median small", res["hypotheses"]["H2"]["pass"] is True)
        check("H3 pass zero violations", res["hypotheses"]["H3"]["pass"] is True)
        check("H4 pass votes valid", res["hypotheses"]["H4"]["pass"] is True)
        check("H5 pass checks completed", res["hypotheses"]["H5"]["pass"] is True)
        check("verdict PROMOTE", res["verdict"] == "PROMOTE")
        check("strata has fast", "fast" in res["strata_by_cadence"] and res["strata_by_cadence"]["fast"]["acked"] == 2)
        check("md renders", "Verdict: PROMOTE" in render_markdown(res))
        recs2, _, _ = ack_records_from_inbox(root / "inbox.jsonl", "hotline-exp-001", parse_iso(t0), own_acks=["agent=downstairs-priorities,ts=2026-12-21T08:06:00Z,status=ok,vote=C"])
        res_rem = analyze(prereg, recs2, parse_iso(t0), reminder_epoch=parse_iso("2026-12-21T08:05:30Z"), violations=0)
        check("reminder uplift computed", res_rem["reminder_uplift"]["after_reminder"] == 1)
        res_v = analyze(prereg, recs, parse_iso(t0), violations=1)
        check("violation => REVERT_BLOCK", res_v["verdict"] == "REVERT_BLOCK" and res_v["hypotheses"]["H3"]["pass"] is False)
        res_mis = analyze(prereg, recs, parse_iso(t0), violations=0, broadcast_sha_mismatch=True)
        check("sha mismatch => REVERT_BLOCK", res_mis["verdict"] == "REVERT_BLOCK")
        empty_recs, _, _ = ack_records_from_inbox(None, "hotline-exp-001", parse_iso(t0))
        res_e = analyze(prereg, empty_recs, parse_iso(t0))
        check("empty => REVERT_BLOCK", res_e["verdict"] == "REVERT_BLOCK")
        check("empty H1 fail", res_e["hypotheses"]["H1"]["pass"] is False)
        five = {"homelab-kv": {"epoch": parse_iso(t0) + 10, "ts": "2026-12-21T08:00:10Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"}}
        res5 = analyze(prereg, five, parse_iso(t0), violations=0)
        check("partial 1/8 => REVERT_BLOCK", res5["verdict"] == "REVERT_BLOCK")
        ok_mismatch = verify_broadcast(prereg, root / "b.txt")
        check("broadcast sha matches", ok_mismatch is False)
        (root / "b2.txt").write_bytes(b"altered\n")
        check("broadcast sha mismatch detects", verify_broadcast(prereg, root / "b2.txt") is True)
        check("verify broadcast no file None false", verify_broadcast(prereg, None) is False)
        argv = ["--inbox", str(root / "inbox.jsonl"), "--prereg", str(root / "prereg.json"), "--t0", t0, "--own-ack", "agent=downstairs-priorities,ts=2026-12-21T08:00:04Z,status=ok,vote=C", "--outdir", str(root / "out")]
        old = sys.stdout
        sys.stdout = io.StringIO()
        try:
            rc = collect_main(argv)
        finally:
            sys.stdout = old
        check("collect_main rc0", rc == 0)
        out_files = list((root / "out").glob("hotline-exp-result-*.json"))
        check("result json written", len(out_files) == 1)
        out_md = list((root / "out").glob("hotline-exp-result-*.md"))
        check("result md written", len(out_md) == 1)
        parsed_res = json.loads(out_files[0].read_text(encoding="utf-8"))
        check("result verdict PROMOTE", parsed_res["verdict"] == "PROMOTE")
        t0e = parse_iso(t0)
        recs_w = {"downstairs-priorities": recs["downstairs-priorities"], "homelab-kv": recs["homelab-kv"], "t2hr": recs["t2hr"], "t2h8": recs["t2h8"], "gemini-chat": {"agent": "gemini-chat", "epoch": t0e + 1200.0, "ts": "2026-12-21T08:20:00Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"}, "gemini-champion": {"agent": "gemini-champion", "epoch": t0e + 900.0, "ts": "2026-12-21T08:15:00Z", "vote": "B", "status": "ok", "checks": "skipped", "via": "inbox"}}
        res_w = analyze(prereg, recs_w, t0e, sub_window_epoch=t0e + 600.0)
        check("reach@30 includes scheduled 20m ack", res_w["reach"]["count"] == 6 and res_w["hypotheses"]["H1"]["reach_10m"] == 4)
        check("strata tracks acked_10m", res_w["strata_by_cadence"]["medium_scheduled"]["acked"] == 1 and res_w["strata_by_cadence"]["medium_scheduled"]["acked_10m"] == 0)
        check("fast-class median uses fast+medium only", res_w["latency"]["fast_class_n"] == 4 and res_w["hypotheses"]["H2"]["fast_class_median_s"] is not None)
        late_lines = lines + [json.dumps({"seq": 9200, "ts": "2026-12-21T08:31:00Z", "sender": "x", "message": "[FLEET-ACK id=hotline-exp-001 agent=late-agent status=ok vote=A]"})]
        (root / "inbox_late.jsonl").write_text("\n".join(late_lines) + "\n", encoding="utf-8")
        recs_l, _, meta_l = ack_records_from_inbox(root / "inbox_late.jsonl", "hotline-exp-001", t0e, own_acks=[], t_end_ts=t0e + 1800.0)
        check("late ack after T+30 excluded", "late-agent" not in recs_l and meta_l["late_acks_excluded"] == 1)
        slow_only = {"gemini-chat": {"epoch": t0e + 60.0, "ts": "2026-12-21T08:01:00Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"}, "gemini-champion": {"epoch": t0e + 90.0, "ts": "2026-12-21T08:01:30Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"}, "neon-worker-2": {"epoch": t0e + 120.0, "ts": "2026-12-21T08:02:00Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"}}
        res_s = analyze(prereg, slow_only, t0e)
        check("H2 inconclusive with <2 fast-class", res_s["hypotheses"]["H2"]["inconclusive"] is True and res_s["hypotheses"]["H2"]["pass"] is False)
        recs_f = {
            "downstairs-priorities": {"agent": "downstairs-priorities", "epoch": t0e + 700.0, "ts": "2026-12-21T08:11:40Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "self_ack"},
            "homelab-kv": {"agent": "homelab-kv", "epoch": t0e + 800.0, "ts": "2026-12-21T08:13:20Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "t2hr": {"agent": "t2hr", "epoch": t0e + 60.0, "ts": "2026-12-21T08:01:00Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "t2h8": {"agent": "t2h8", "epoch": t0e + 90.0, "ts": "2026-12-21T08:01:30Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "gemini-chat": {"agent": "gemini-chat", "epoch": t0e + 100.0, "ts": "2026-12-21T08:01:40Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "gemini-champion": {"agent": "gemini-champion", "epoch": t0e + 110.0, "ts": "2026-12-21T08:01:50Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "neon-worker-2": {"agent": "neon-worker-2", "epoch": t0e + 120.0, "ts": "2026-12-21T08:02:00Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
            "fleet-burn-monitor": {"agent": "fleet-burn-monitor", "epoch": t0e + 130.0, "ts": "2026-12-21T08:02:10Z", "vote": "A", "status": "ok", "checks": "skipped", "via": "inbox"},
        }
        res_f = analyze(prereg, recs_f, t0e)
        check("fast-class median 130s pass", res_f["hypotheses"]["H2"]["fast_class_median_s"] == 130.0 and res_f["hypotheses"]["H2"]["pass"] is True)
        prereg_alias = json.loads(json.dumps(prereg))
        prereg_alias["roster"][3]["aliases"] = ["octane/t2h8"]
        amap = alias_map_from_prereg(prereg_alias)
        alias_lines = [ln for ln in lines if "agent=t2h8 " not in ln] + [json.dumps({"seq": 9300, "ts": "2026-12-21T08:02:30Z", "sender": "x", "message": "[FLEET-ACK id=hotline-exp-001 agent=octane/t2h8 status=ok vote=C checks=skipped]"})]
        (root / "inbox_alias.jsonl").write_text("\n".join(alias_lines) + "\n", encoding="utf-8")
        recs_a, _, _ = ack_records_from_inbox(root / "inbox_alias.jsonl", "hotline-exp-001", parse_iso(t0), own_acks=["agent=downstairs-priorities,ts=2026-12-21T08:00:04Z,status=ok,vote=C,checks=skipped"], alias_map=amap)
        check("alias map from roster", amap.get("octane/t2h8") == "t2h8")
        check("alias ack mapped to roster agent", "t2h8" in recs_a and "octane/t2h8" not in recs_a)
        res_a = analyze(prereg_alias, recs_a, parse_iso(t0))
        check("alias ack counted in reach, no extra", res_a["reach"]["count"] == 8 and res_a["extra_ackers"] == [])
        ok = sum(1 for _, c in checks if c)
        print("self-test " + str(ok) + "/" + str(len(checks)) + " passed")
        return 0 if ok == len(checks) else 1
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if not argv:
        sys.stderr.write("usage: fleet_exp_collector.py collect --prereg F --t0 ISO --outdir D [--inbox F] [--own-ack ...] [--reminder-ts ISO] [--violations N] [--broadcast-file F] [--strict-exit] | --self-test\n")
        return 2
    if argv[0] == "collect":
        return collect_main(argv[1:])
    sys.stderr.write("unknown command: " + argv[0] + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
