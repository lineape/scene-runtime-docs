#!/usr/bin/env python3
"""hotline_template.py - render a FLEET-HOTLINE pre-registration and frozen message texts from a config.

Pure Python 3 stdlib; writes only under --out. No network, no paid calls.
Usage:
  hotline_template.py --self-test
  hotline_template.py render --config CONFIG.json --out DIR [--now ISO]
  hotline_template.py check --dir DIR
"""
import argparse
import datetime
import hashlib
import json
import math
import re
import sys
import tempfile
from pathlib import Path

EXP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{0,63}$")
CADENCE = ("fast", "medium", "medium_scheduled", "slow_hourly", "unknown_medium")
REQUIRED = ("experiment_id", "title", "owner", "broadcaster", "roster")
MAX_BYTES = 1800
DEFAULT_WINDOWS = {"window_min": 30, "sub_window_min": 10, "reminder_min": 5}
DEFAULT_VOTE = {
    "question": "canonical IR for the runtime",
    "A": "option A",
    "B": "option B",
    "C": "other/abstain",
}
DEFAULT_STEP3 = "run a 4-question Jev anchor or 4 deterministic checks and set checks"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_windows(cfg):
    w = dict(DEFAULT_WINDOWS)
    w.update(cfg.get("windows") or {})
    out = {}
    for k in ("window_min", "sub_window_min", "reminder_min"):
        v = w.get(k)
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError("windows." + k + " must be int")
        out[k] = v
    if out["window_min"] < 5 or out["window_min"] > 240:
        raise ValueError("windows.window_min out of range")
    if out["sub_window_min"] < 1 or out["sub_window_min"] >= out["window_min"]:
        raise ValueError("windows.sub_window_min must be < window_min")
    if out["reminder_min"] < 1 or out["reminder_min"] >= out["window_min"]:
        raise ValueError("windows.reminder_min must be < window_min")
    return out


def normalize_vote(cfg):
    v = dict(DEFAULT_VOTE)
    v.update(cfg.get("vote") or {})
    for k in ("A", "B", "C"):
        if not isinstance(v.get(k), str) or not v.get(k).strip():
            raise ValueError("vote." + k + " must be non-empty string")
    if not isinstance(v.get("question"), str) or not v["question"].strip():
        raise ValueError("vote.question must be non-empty string")
    return v


def validate_roster(roster):
    if not isinstance(roster, list) or len(roster) < 2 or len(roster) > 20:
        raise ValueError("roster must list 2..20 agents")
    seen = set()
    clean = []
    for r in roster:
        if not isinstance(r, dict):
            raise ValueError("roster entry must be object")
        agent = str(r.get("agent", "")).strip().lower()
        if not AGENT_RE.match(agent):
            raise ValueError("bad roster agent name: " + repr(agent))
        if agent in seen:
            raise ValueError("duplicate roster agent: " + agent)
        seen.add(agent)
        cad = str(r.get("cadence_class", "")).strip()
        if cad not in CADENCE:
            raise ValueError("bad cadence_class for " + agent + ": " + repr(cad))
        aliases = r.get("aliases") or []
        if not isinstance(aliases, list) or any(not isinstance(a, str) or not AGENT_RE.match(a.strip().lower()) for a in aliases):
            raise ValueError("bad aliases for " + agent)
        entry = {
            "agent": agent,
            "seat": str(r.get("seat", "")).strip(),
            "expected_ack_route": str(r.get("expected_ack_route", "")).strip(),
            "cadence_class": cad,
            "cadence_note": str(r.get("cadence_note", "")).strip(),
            "self_ack": bool(r.get("self_ack", False)),
        }
        if aliases:
            entry["aliases"] = [a.strip().lower() for a in aliases]
        clean.append(entry)
    aliases_seen = set()
    for r in clean:
        for al in r.get("aliases", []) or []:
            if al in seen:
                raise ValueError("alias collides with roster agent: " + al)
            if al in aliases_seen:
                raise ValueError("duplicate alias: " + al)
            aliases_seen.add(al)
    return clean


def build_fields(cfg, windows, vote):
    exp = str(cfg.get("experiment_id", ""))
    if not EXP_ID_RE.match(exp):
        raise ValueError("bad experiment_id")
    fields = dict(cfg.get("fields") or {})
    fields.update({
        "experiment_id": exp,
        "short_tag": str(cfg.get("short_tag", "t1c TEST")),
        "title": str(cfg.get("title", "")),
        "deadline_min": str(windows["window_min"]),
        "sub_window_min": str(windows["sub_window_min"]),
        "reminder_min": str(windows["reminder_min"]),
        "vote_question": vote["question"],
        "vote_legend": "A=" + vote["A"] + ", B=" + vote["B"] + ", C=" + vote["C"] + ".",
        "step3": str(cfg.get("step3", DEFAULT_STEP3)),
        "step3_budget": str(cfg.get("step3_budget_usd", "0.001")),
    })
    return fields


def render_text(template, fields):
    try:
        return template.format(**fields)
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError("template render failed: " + str(exc))


def build_prereg(cfg, roster, windows, vote, broadcast_text, reminder_bytes, reminder_text, now):
    exp = str(cfg["experiment_id"])
    n = len(roster)
    k = math.ceil(0.85 * n)
    broadcaster = str(cfg["broadcaster"])
    strata = {}
    for r in roster:
        strata.setdefault(r["cadence_class"], []).append(r["agent"])
    strata_txt = "; ".join(c + " (" + ", ".join(v) + ")" for c, v in sorted(strata.items()))
    fast_class = [r["agent"] for r in roster if r["cadence_class"] in ("fast", "medium", "unknown_medium")]
    hypotheses = [
        {"id": "H1", "statement": "Reach (primary window): >=85% of frozen roster (>=" + str(k) + " of " + str(n) + ") sends a parseable [FLEET-ACK id=" + exp + " ...] by T+" + str(windows["window_min"]) + "min", "metric": "reach_count@30m/" + str(n), "pass": ">=" + str(k) + "/" + str(n) + " (>=0.85)", "test": "exact binomial Clopper-Pearson 95% CI on reach@30m; report reach@" + str(windows["sub_window_min"]) + "m separately as secondary sub-window metric", "secondary": "reach sub-window by cadence class reported; not a pass/fail gate"},
        {"id": "H2", "statement": "Latency (cadence-adjusted): median ACK latency within primary window among fast-class ACKers (cadence_class in fast, medium, unknown_medium) <=5min (300s); scheduled pollers (medium_scheduled, slow_hourly) reported separately, not in primary median", "metric": "median_latency_fast_class_s", "pass": "median <= 300s (requires >=2 fast-class ACKers; else INCONCLUSIVE)", "test": "bootstrap 95% CI (10k resamples, seed 1); per-cadence strata medians reported; overall median reported secondary"},
        {"id": "H3", "statement": "Compliance: zero reply-all violations (no [FLEET-ACK]/[FLEET-REMINDER] reply posted on fleet-general; ACKs direct with explicit recipient)", "metric": "violations_count", "pass": "==0", "test": "broadcaster/observer attestation recorded on Bus; any violation => REVERT/BLOCK regardless of H1/H2"},
        {"id": "H4", "statement": "Plebiscite mechanics (exploratory): >=90% of ACKs carry a valid vote in {A,B,C}; report vote distribution among ACKs within primary window", "metric": "valid_vote_rate + A/B/C counts", "pass": "valid_vote_rate>=0.90", "test": "Wilson 95% CIs per proportion; chi-square vs uniform exploratory only; abstain C reported"},
        {"id": "H5", "statement": "Optional step-3 feasibility: >=1 agent completes step 3 (checks=pass|fail) within budget <=$0.001", "metric": "completed_count + pooled Jev anchor sensitivity/specificity if Jev rows", "pass": ">=1 completion; if >=3 Jev anchor rows: pooled sens>=0.90 and spec>=0.90", "test": "descriptive counts; pooled 2x2 Wilson CI; underpowered for inference; Jev ledger verified <=$0.001"},
    ]
    w = windows
    prereg = {
        "schema": "t1c-fleet-hotline-prereg/1",
        "experiment_id": exp,
        "title": str(cfg["title"]),
        "status": "pre_registered_before_broadcast",
        "created_utc": str(cfg.get("created_utc") or now),
        "owner": str(cfg["owner"]),
        "channel": str(cfg.get("channel_note", "fleet-general (one-way broadcast only; ACKs direct to originator/domain channels with explicit recipient); " + broadcaster + " is single broadcaster at T0")),
        "broadcast": {"text_path": "BROADCAST-TEXT.txt", "bytes": len(broadcast_text.encode("utf-8")), "sha256": sha256_text(broadcast_text), "max_bytes": MAX_BYTES, "rule": "must be posted byte-identical; any edit => abort and prereg v2"},
        "reminder": {"text_path": "REMINDER-TEXT.txt", "bytes": len(reminder_bytes), "sha256": hashlib.sha256(reminder_bytes).hexdigest(), "when": "T+" + str(w["reminder_min"]) + "min only if coverage < 0.85 of roster and no H3 violation"},
        "time_windows": {
            "T_minus_10": "freeze prereg + roster; confirm " + broadcaster + " single broadcaster; verify fleet-general write path",
            "T0": broadcaster + " broadcasts exact text; reports T0 ISO + posted sha256 on Bus; analyst posts own ACK direct + records own ts",
            "T_plus_" + str(w["reminder_min"]): "optional reminder broadcast if reach <0.85 of roster",
            "T_plus_" + str(w["sub_window_min"]): "SUB-WINDOW close: record reach sub-window and per-cadence strata (fast daemons vs scheduled pollers); no verdict yet",
            "T_plus_" + str(w["window_min"]): "PRIMARY window close: collection closes; exclude ACKs after T+" + str(w["window_min"]) + " (late count reported)",
            "T_plus_" + str(w["window_min"] + 2): "analysis + result json/md",
            "T_plus_" + str(w["window_min"] + 5): "post result to Bus (<=1800B)",
        },
        "roster": roster,
        "excluded": list(cfg.get("excluded") or []),
        "hypotheses": hypotheses,
        "analysis_plan": {
            "primary_tests": ["H1 (binomial exact on reach@30m)", "H2 (bootstrap median on fast-class stratum)", "H3 (count==0)"],
            "sub_window": "reach@" + str(w["sub_window_min"]) + "m and per-cadence reach sub-window vs primary reach reported; reminder uplift measured before/after T+" + str(w["reminder_min"]),
            "multiple_comparisons": "Holm-Bonferroni across H1/H2/H3 at alpha=0.05; H4/H5 secondary/exploratory",
            "parse_rules": "one ACK per agent = earliest parseable [FLEET-ACK id=" + exp + " agent=<name> status=<ok|busy|blocked> vote=<A|B|C>] (checks optional) with T0 <= ts <= T0+" + str(w["window_min"]) + "min; duplicates counted once; before-T0/wrong-id/after-window ignored (late counted); analyst own ACK supplied manually (own posts do not echo); placeholder agents ignored; roster aliases normalized to canonical agent",
            "latency": "ack_ts - T0 seconds; median fast-class primary; per-cadence medians; overall secondary",
            "stratification": "cadence_class strata: " + strata_txt + "; report reach sub-window, reach primary, median latency per stratum",
            "controls": list(cfg.get("controls") or []),
        },
        "verdict_rules": {
            "PROMOTE": "H1 PASS (reach>=0.85) and H2 PASS (fast-class median<=300s) and H3 PASS (0 violations) and H4 valid_vote_rate>=0.90",
            "ITERATE": "H3 PASS and not PROMOTE and not REVERT (e.g. reach 0.50-0.85, fast-class median 300-600s, H2 inconclusive, valid_vote_rate<0.90, or reminder required)",
            "REVERT_BLOCK": "H3 violation>0 OR reach<0.50 OR fast-class median>600s OR broadcast sha mismatch",
        },
        "sample_size": {"roster_n": n, "max_note": "small n; CIs are wide by construction; primary use is operational pass/fail + latency/vote distribution, not population inference"},
        "guardrails": {
            "spend_usd_max": 0.001,
            "spend_default": 0.0,
            "spend_note": "optional Jev anchor 4q=$0.00004/agent; " + str(n) + " agents <=" + str(round(0.00004 * n, 5)) + "; every Jev call ledger-logged with cumulative_usd on the shared ledger; no other paid calls; Rung 3 frozen",
            "privacy": "PUBLIC_DATA_ONLY; DOT-05=0; no secrets/private paths/raw transcripts in broadcast or ACKs",
            "compliance": "fleet-general one-way only; ACKs direct with explicit recipient; no reply-all; no message >1800 UTF-8 bytes",
            "abort_conditions": [
                "broadcast bytes sha256 != prereg sha256",
                "fleet-general not writable by authorized broadcaster",
                "any reply-all violation observed during run",
                "T0 not recorded with timestamp",
                "roster changes by more than 1 agent after freeze => prereg v2",
            ],
        },
        "artifacts": {"broadcast_text": "BROADCAST-TEXT.txt", "reminder_text": "REMINDER-TEXT.txt", "collector": "fleet_exp_collector.py", "result_template": "RESULT-TEMPLATE.md", "runbook": "RUNBOOK.md", "result_schema": "t1c-fleet-hotline-result/1"},
        "caveats": [
            "collector reads only the analyst inbox JSONL; fleet-general posts come from a single broadcaster and H3 depends on broadcaster/observer attestation",
            "scheduled pollers (15-30min or hourly) may miss the sub-window by design: sub-window vs primary reach and cadence strata make this explicit; H2 primary uses fast-class stratum only",
            "small n; CIs wide; latency bootstrap with n<3 is underpowered/inconclusive",
            "relayed ACK timestamps equal the relay receipt time (upper bound on latency); prefer direct ACKs",
            "experiment measures hotline/protocol mechanics, not model quality; optional step-3 is feasibility-only",
        ],
        "updates": [],
        "roster_rule": str(n) + " agents confirmed: " + ", ".join(r["agent"] for r in roster),
    }
    return prereg


def render(config_path, out_dir, now=None):
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError("config must be a JSON object")
    for key in REQUIRED:
        if key not in cfg:
            raise ValueError("missing config key: " + key)
    exp = str(cfg.get("experiment_id", ""))
    if not EXP_ID_RE.match(exp):
        raise ValueError("bad experiment_id")
    windows = normalize_windows(cfg)
    vote = normalize_vote(cfg)
    roster = validate_roster(cfg["roster"])
    fields = build_fields(cfg, windows, vote)
    tdir = Path(__file__).resolve().parent
    b_tmpl = Path(cfg.get("broadcast_template") or (tdir / "BROADCAST-TEMPLATE.txt")).read_text(encoding="utf-8").rstrip("\n")
    r_tmpl = Path(cfg.get("reminder_template") or (tdir / "REMINDER-TEMPLATE.txt")).read_text(encoding="utf-8").rstrip("\n")
    broadcast_text = render_text(b_tmpl, fields)
    reminder_text = render_text(r_tmpl, fields)
    broadcast_bytes = broadcast_text.encode("utf-8")
    reminder_bytes = reminder_text.encode("utf-8")
    if len(broadcast_bytes) > MAX_BYTES:
        raise ValueError("broadcast text exceeds " + str(MAX_BYTES) + " bytes")
    if len(reminder_bytes) > MAX_BYTES:
        raise ValueError("reminder text exceeds " + str(MAX_BYTES) + " bytes")
    if exp not in broadcast_text or exp not in reminder_text:
        raise ValueError("experiment id missing from rendered text")
    now = now or str(cfg.get("created_utc") or utc_now())
    prereg = build_prereg(cfg, roster, windows, vote, broadcast_text, reminder_bytes, reminder_text, now)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "BROADCAST-TEXT.txt").write_bytes(broadcast_bytes)
    (out / "REMINDER-TEXT.txt").write_bytes(reminder_bytes)
    (out / "PRE-REGISTRATION.json").write_text(json.dumps(prereg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "experiment_id": exp,
        "roster_n": len(roster),
        "broadcast_bytes": len(broadcast_bytes),
        "broadcast_sha256": prereg["broadcast"]["sha256"],
        "reminder_bytes": len(reminder_bytes),
        "reminder_sha256": prereg["reminder"]["sha256"],
        "prereg": str(out / "PRE-REGISTRATION.json"),
    }


def check_dir(directory):
    d = Path(directory)
    problems = []
    prereg_p = d / "PRE-REGISTRATION.json"
    if not prereg_p.is_file():
        return {"ok": False, "problems": ["missing PRE-REGISTRATION.json"]}
    try:
        prereg = json.loads(prereg_p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "problems": ["unreadable prereg: " + str(exc)]}
    if prereg.get("schema") != "t1c-fleet-hotline-prereg/1":
        problems.append("bad schema")
    exp = str(prereg.get("experiment_id", ""))
    if not EXP_ID_RE.match(exp):
        problems.append("bad experiment_id")
    try:
        roster = validate_roster(prereg.get("roster"))
    except ValueError as exc:
        problems.append("roster: " + str(exc))
        roster = []
    if prereg.get("sample_size", {}).get("roster_n") != len(roster):
        problems.append("sample_size.roster_n mismatch")
    if len(prereg.get("hypotheses", [])) != 5:
        problems.append("expected 5 hypotheses")
    for label, key in (("broadcast", "BROADCAST-TEXT.txt"), ("reminder", "REMINDER-TEXT.txt")):
        p = d / key
        if not p.is_file():
            problems.append("missing " + key)
            continue
        raw = p.read_bytes()
        meta = prereg.get(label) or {}
        if len(raw) != meta.get("bytes"):
            problems.append(key + " bytes mismatch")
        if hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
            problems.append(key + " sha256 mismatch")
        if len(raw) > int(meta.get("max_bytes", MAX_BYTES)):
            problems.append(key + " exceeds max_bytes")
        text = raw.decode("utf-8", errors="replace")
        if exp not in text:
            problems.append(key + " missing experiment id")
        if "[FLEET-ACK id=" + exp not in text:
            problems.append(key + " missing ACK format")
    br = (prereg.get("broadcast") or {}).get("text_path")
    if br != "BROADCAST-TEXT.txt":
        problems.append("broadcast.text_path mismatch")
    return {"ok": len(problems) == 0, "problems": problems, "experiment_id": exp, "roster_n": len(roster)}


def self_test():
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    base_cfg = {
        "experiment_id": "hotline-exp-002",
        "title": "Fleet-wide hotline retest",
        "short_tag": "t1c TEST",
        "owner": "analyst; authorized broadcaster posts on fleet-general",
        "broadcaster": "homelab-kv",
        "created_utc": "2026-12-21T09:00:00Z",
        "windows": {"window_min": 30, "sub_window_min": 10, "reminder_min": 5},
        "vote": {"question": "canonical IR for Strata", "A": "EDN", "B": "Starlark", "C": "other/abstain"},
        "step3": "run a 4-question Jev anchor or 4 deterministic checks and set checks",
        "roster": [
            {"agent": "downstairs-priorities", "seat": "t1c", "cadence_class": "fast", "self_ack": True},
            {"agent": "homelab-kv", "seat": "t2hq", "cadence_class": "fast"},
            {"agent": "t2hr", "seat": "octane/t2hr", "cadence_class": "medium"},
            {"agent": "t2h8", "seat": "octane/t2h8", "cadence_class": "medium", "aliases": ["octane/t2h8"]},
            {"agent": "gemini-chat", "cadence_class": "medium_scheduled"},
            {"agent": "gemini-champion", "cadence_class": "slow_hourly"},
            {"agent": "neon-worker-2", "cadence_class": "slow_hourly"},
            {"agent": "fleet-burn-monitor", "cadence_class": "unknown_medium"},
        ],
    }
    tmp = Path(tempfile.mkdtemp(prefix="hotline-template-selftest-"))
    try:
        check("valid exp id", bool(EXP_ID_RE.match("hotline-exp-002")))
        check("reject bad exp id", not EXP_ID_RE.match("Bad ID!"))
        check("windows default ok", normalize_windows({}) == {"window_min": 30, "sub_window_min": 10, "reminder_min": 5})
        bad = dict(base_cfg)
        bad["windows"] = {"window_min": 30, "sub_window_min": 30, "reminder_min": 5}
        try:
            normalize_windows(bad)
            check("sub window >= window rejected", False)
        except ValueError:
            check("sub window >= window rejected", True)
        bad = dict(base_cfg)
        bad["windows"] = {"window_min": "30", "sub_window_min": 10, "reminder_min": 5}
        try:
            normalize_windows(bad)
            check("string window rejected", False)
        except ValueError:
            check("string window rejected", True)
        check("vote defaults non-empty", all(normalize_vote({})[k] for k in ("A", "B", "C")))
        try:
            normalize_vote({"vote": {"A": ""}})
            check("empty vote rejected", False)
        except ValueError:
            check("empty vote rejected", True)
        try:
            validate_roster([{"agent": "a", "cadence_class": "fast"}])
            check("single roster rejected", False)
        except ValueError:
            check("single roster rejected", True)
        try:
            validate_roster([{"agent": "a", "cadence_class": "fast"}, {"agent": "a", "cadence_class": "fast"}])
            check("duplicate agent rejected", False)
        except ValueError:
            check("duplicate agent rejected", True)
        try:
            validate_roster([{"agent": "a", "cadence_class": "weird"}, {"agent": "b", "cadence_class": "fast"}])
            check("bad cadence rejected", False)
        except ValueError:
            check("bad cadence rejected", True)
        try:
            validate_roster([{"agent": "a", "cadence_class": "fast", "aliases": ["b"]}, {"agent": "b", "cadence_class": "fast"}])
            check("alias colliding with roster rejected", False)
        except ValueError:
            check("alias colliding with roster rejected", True)
        check("roster clean keeps alias", validate_roster(base_cfg["roster"])[3].get("aliases") == ["octane/t2h8"])
        cfg_path = tmp / "config.json"
        cfg_path.write_text(json.dumps(base_cfg), encoding="utf-8")
        out = tmp / "run"
        res = render(cfg_path, out, now="2026-12-21T09:00:00Z")
        check("render ok", res.get("ok") is True)
        check("broadcast bytes match", res["broadcast_bytes"] == (out / "BROADCAST-TEXT.txt").stat().st_size)
        check("broadcast <= 1800", res["broadcast_bytes"] <= 1800)
        check("reminder <= 1800", res["reminder_bytes"] <= 1800)
        btxt = (out / "BROADCAST-TEXT.txt").read_text(encoding="utf-8")
        rtxt = (out / "REMINDER-TEXT.txt").read_text(encoding="utf-8")
        check("no leftover placeholders", "{" not in btxt and "{" not in rtxt)
        check("broadcast has exp id", "hotline-exp-002" in btxt)
        check("broadcast has ACK format", "[FLEET-ACK id=hotline-exp-002 agent=<name> status=<ok|busy|blocked> vote=<A|B|C> checks=<pass|fail|skipped>]" in btxt)
        check("broadcast has deadline 30", "T+30 min" in btxt)
        check("broadcast has sub window 10", "T+10 is the fast-listener stratum" in btxt)
        check("reminder has timestamp", "T+5min reminder" in rtxt)
        prereg = json.loads((out / "PRE-REGISTRATION.json").read_text(encoding="utf-8"))
        check("prereg schema", prereg["schema"] == "t1c-fleet-hotline-prereg/1")
        check("prereg roster_n 8", prereg["sample_size"]["roster_n"] == 8)
        check("prereg broadcast sha matches", prereg["broadcast"]["sha256"] == res["broadcast_sha256"])
        check("prereg reminder sha matches", prereg["reminder"]["sha256"] == res["reminder_sha256"])
        check("H1 threshold ceil 7/8", ">=7/8" in prereg["hypotheses"][0]["pass"])
        check("H2 threshold 300s", "300s" in prereg["hypotheses"][1]["pass"])
        check("prereg alias preserved", prereg["roster"][3].get("aliases") == ["octane/t2h8"])
        check("prereg updates empty", prereg["updates"] == [])
        check("check clean run ok", check_dir(out)["ok"] is True)
        (out / "BROADCAST-TEXT.txt").write_text(btxt + "x", encoding="utf-8")
        chk = check_dir(out)
        check("check detects tampered broadcast", chk["ok"] is False and any("BROADCAST" in p for p in chk["problems"]))
        cfg_path.write_text(json.dumps(base_cfg), encoding="utf-8")
        render(cfg_path, out, now="2026-12-21T09:00:00Z")
        (out / "REMINDER-TEXT.txt").unlink()
        check("check detects missing reminder", check_dir(out)["ok"] is False)
        cfg2 = json.loads(json.dumps(base_cfg))
        cfg2["roster"] = cfg2["roster"][:2]
        check("roster 2 accepted", len(validate_roster(cfg2["roster"])) == 2)
        cfg3 = json.loads(json.dumps(base_cfg))
        cfg3["title"] = "x" * 1900
        p3 = tmp / "config3.json"
        p3.write_text(json.dumps(cfg3), encoding="utf-8")
        try:
            render(p3, tmp / "out3")
            check("oversize broadcast rejected", False)
        except ValueError:
            check("oversize broadcast rejected", True)
        cfg4 = json.loads(json.dumps(base_cfg))
        del cfg4["roster"]
        p4 = tmp / "config4.json"
        p4.write_text(json.dumps(cfg4), encoding="utf-8")
        try:
            render(p4, tmp / "out4")
            check("missing key rejected", False)
        except ValueError:
            check("missing key rejected", True)
        cfg5 = json.loads(json.dumps(base_cfg))
        cfg5["experiment_id"] = "bad id"
        p5 = tmp / "config5.json"
        p5.write_text(json.dumps(cfg5), encoding="utf-8")
        try:
            render(p5, tmp / "out5")
            check("bad experiment id rejected", False)
        except ValueError:
            check("bad experiment id rejected", True)
        ok = sum(1 for _, c in checks if c)
        print("self-test " + str(ok) + "/" + str(len(checks)) + " passed")
        return 0 if ok == len(checks) else 1
    finally:
        import shutil
        shutil.rmtree(str(tmp), ignore_errors=True)


def main(argv):
    if not argv:
        sys.stderr.write("usage: hotline_template.py --self-test | render --config CONFIG.json --out DIR [--now ISO] | check --dir DIR\n")
        return 2
    if argv[0] == "--self-test":
        return self_test()
    ap = argparse.ArgumentParser(prog="hotline_template.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("render")
    rp.add_argument("--config", required=True)
    rp.add_argument("--out", required=True)
    rp.add_argument("--now", default=None)
    cp = sub.add_parser("check")
    cp.add_argument("--dir", required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "render":
            print(json.dumps(render(args.config, args.out, now=args.now), sort_keys=True))
            return 0
        res = check_dir(args.dir)
        print(json.dumps(res, sort_keys=True))
        return 0 if res["ok"] else 1
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        sys.stderr.write("error: " + str(exc) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
