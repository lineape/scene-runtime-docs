#!/usr/bin/env python3
"""nested_pgo_lint.py - validator for the nested PGO architecture pack.

Checks:
  - pgo-metric-catalogue/1 taxonomy shape and metric ids
  - nested-pgo-config/1 config shape, cap ladder and config hash
  - pgo-registry/1 rows: required fields, metric ids/direction compatibility, hypothesis hash,
    parent chain, cap chain, promotion evidence, duplicate ids/hypotheses, forbidden keys
  - pgo-digest/1: aggregate-only rows, totals reconciliation, primary metric ids, forbidden keys
  - scenes/NESTED-PGO.scene.md: room labels, edge targets exist, outputs declared

Usage: nested_pgo_lint.py check [ROOT] [--json] | --self-test
"""
import copy
import json
import re
import sys
from pathlib import Path

MET_SCHEMA = "pgo-metric-catalogue/1"
CFG_SCHEMA = "nested-pgo-config/1"
REG_SCHEMA = "pgo-registry/1"
DIG_SCHEMA = "pgo-digest/1"
LEVEL_RANK = {"cycler": 0, "system": 1, "fleet": 2}
SCOPES = {"cycler", "system", "social", "fleet"}
UNITS = {"count", "ratio", "ms", "s", "min", "tok_s", "usd", "usd_per_task", "gi_byte_per_hour", "chars", "index", "score"}
AGGS = {"median", "mean", "p50", "p95", "sum", "last", "share"}
DIRS = {"lower", "higher"}
STATUSES = {"candidate", "preregistered", "running", "scored", "promoted", "iterate", "reverted", "blocked"}
VERDICTS = {"PROMOTE", "ITERATE", "REVERT", "REVERT_BLOCK", "INSUFFICIENT"}
GUARD_STATES = {"clean", "warn", "violation", "unknown"}
LEVEL_SCOPE_OK = {"cycler": {"cycler"}, "system": {"system"}, "fleet": {"fleet", "social"}}
FORBIDDEN_KEYS = {
    "body", "message", "messages", "prompt", "prompts", "content", "contents", "transcript",
    "transcripts", "raw", "text", "sec" + "rets", "sec" + "ret", "token", "tokens",
    "pass" + "words", "pass" + "word", "api" + "_key", "api" + "_keys", "author" + "ization",
    "email", "emails", "credential", "credentials",
}
REG_KEYS = {
    "id", "level", "parent_id", "scope_hash", "owner_role", "target", "lens", "claim",
    "hypothesis_hash", "arms", "metric", "direction", "threshold", "verdict_rule", "n_required",
    "guards", "rollback", "cap_usd", "spend_usd", "status", "verdict", "prereg_sha", "result_sha",
    "config_hash", "supersedes", "tags", "created_utc", "updated_utc",
}
REG_REQUIRED = [
    "id", "level", "parent_id", "target", "lens", "claim", "hypothesis_hash", "arms", "metric",
    "direction", "threshold", "verdict_rule", "n_required", "guards", "rollback", "cap_usd",
    "status", "created_utc", "updated_utc",
]
LEVEL_KEYS = ["experiments", "promoted", "iterate", "reverted", "blocked", "spend_usd", "primary_metric", "primary_delta"]
TOTAL_KEYS = ["experiments", "promoted", "iterate", "reverted", "blocked", "spend_usd", "hard_dials_nonzero"]
HEX16 = re.compile(r"^[0-9a-f]{16}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
METRIC_RE = re.compile(r"^[a-z0-9_]+@v[0-9]+$")
ID_RE = re.compile(r"^pgo-(cycler|system|fleet)-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{4}$")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}")


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_obj(obj):
    import hashlib
    return hashlib.sha256(canon(obj)).hexdigest()


def scan_forbidden(obj, path, problems):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k.lower() in FORBIDDEN_KEYS:
                problems.append("forbidden key at " + path + "." + str(k))
            scan_forbidden(v, path + "." + str(k), problems)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_forbidden(v, path + "[" + str(i) + "]", problems)
    elif isinstance(obj, str):
        if EMAIL_RE.search(obj):
            problems.append("email-like value at " + path)


def validate_metrics(met, problems):
    if not isinstance(met, dict):
        problems.append("metrics: not an object")
        return {}
    if met.get("schema") != MET_SCHEMA:
        problems.append("metrics: wrong schema")
    metrics = met.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        problems.append("metrics: empty or missing")
        return {}
    if set(met.keys()) != {"schema", "metrics"}:
        problems.append("metrics: unexpected top-level keys")
    for mid, row in metrics.items():
        if not METRIC_RE.match(str(mid)):
            problems.append("metrics: bad id " + str(mid))
        if not isinstance(row, dict):
            problems.append("metrics: row not object " + str(mid))
            continue
        allowed = {"scope", "unit", "direction", "aggregation", "definition", "hard_dial", "source"}
        if set(row.keys()) - allowed:
            problems.append("metrics: extra keys in " + str(mid))
        if row.get("scope") not in SCOPES:
            problems.append("metrics: bad scope " + str(mid))
        if row.get("unit") not in UNITS:
            problems.append("metrics: bad unit " + str(mid))
        if row.get("direction") not in DIRS:
            problems.append("metrics: bad direction " + str(mid))
        if row.get("aggregation") not in AGGS:
            problems.append("metrics: bad aggregation " + str(mid))
        if not isinstance(row.get("definition"), str) or len(row.get("definition", "")) < 8:
            problems.append("metrics: weak definition " + str(mid))
        if "hard_dial" in row and not isinstance(row.get("hard_dial"), bool):
            problems.append("metrics: hard_dial not bool " + str(mid))
    return metrics


def validate_config(cfg, problems):
    if not isinstance(cfg, dict):
        problems.append("config: not an object")
        return
    if cfg.get("schema") != CFG_SCHEMA:
        problems.append("config: wrong schema")
    levels = cfg.get("levels")
    if not isinstance(levels, dict) or not all(k in levels for k in ("cycler", "system", "fleet")):
        problems.append("config: missing levels")
        return
    c_cap = levels["cycler"].get("cap_usd_per_run")
    s_cap = levels["system"].get("cap_usd_per_hour")
    f_cap = levels["fleet"].get("shared_cap_usd")
    for name, val in (("cycler", c_cap), ("system", s_cap), ("fleet", f_cap)):
        if not isinstance(val, (int, float)) or isinstance(val, bool) or val < 0:
            problems.append("config: bad cap for " + name)
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (c_cap, s_cap, f_cap)):
        if c_cap > s_cap or s_cap > f_cap:
            problems.append("config: cap ladder violated")
    if cfg.get("polarity", {}).get("paid_rung_frozen") is not True:
        problems.append("config: paid_rung_frozen must be true")
    if not isinstance(cfg.get("nudgers"), list) or not cfg.get("nudgers"):
        problems.append("config: nudgers list empty")
    if not isinstance(cfg.get("lenses"), list) or not cfg.get("lenses"):
        problems.append("config: lenses list empty")
    if not isinstance(cfg.get("off_limits"), list) or not cfg.get("off_limits"):
        problems.append("config: off_limits empty")
    rule = cfg.get("promote_rule", {})
    if rule.get("hard_dials_must_equal") != 0:
        problems.append("config: promote_rule hard_dials_must_equal must be 0")
    own = {k: v for k, v in cfg.items() if k != "config_hash"}
    computed = sha256_obj(own)
    declared = cfg.get("config_hash")
    if declared is not None and declared != computed:
        problems.append("config: config_hash mismatch")
    scan_forbidden(own, "config", problems)


def validate_registry(reg, metrics, cfg, problems):
    if not isinstance(reg, dict):
        problems.append("registry: not an object")
        return
    if reg.get("schema") != REG_SCHEMA:
        problems.append("registry: wrong schema")
    if set(reg.keys()) - {"schema", "generated_utc", "config_hash", "entries"}:
        problems.append("registry: extra top-level keys")
    entries = reg.get("entries")
    if not isinstance(entries, list):
        problems.append("registry: entries not a list")
        return
    scan_forbidden(reg, "registry", problems)
    ids = {}
    hyps = {}
    for idx, e in enumerate(entries):
        where = "registry.entries[" + str(idx) + "]"
        if not isinstance(e, dict):
            problems.append(where + ": not object")
            continue
        for k in REG_REQUIRED:
            if k not in e:
                problems.append(where + ": missing " + k)
        extra = set(e.keys()) - REG_KEYS
        if extra:
            problems.append(where + ": extra keys " + ",".join(sorted(extra)))
        eid = e.get("id")
        if not isinstance(eid, str) or not ID_RE.match(eid):
            problems.append(where + ": bad id")
        elif eid in ids:
            problems.append(where + ": duplicate id " + eid)
        else:
            ids[eid] = e
        lvl = e.get("level")
        if lvl not in LEVEL_RANK:
            problems.append(where + ": bad level")
        mid = e.get("metric")
        if not isinstance(mid, str) or not METRIC_RE.match(mid) or mid not in metrics:
            problems.append(where + ": unknown metric " + str(mid))
        else:
            mrow = metrics[mid]
            if lvl in LEVEL_RANK and mrow.get("scope") not in LEVEL_SCOPE_OK[lvl]:
                problems.append(where + ": metric scope incompatible with level")
            if e.get("direction") != mrow.get("direction"):
                problems.append(where + ": direction differs from taxonomy")
        arms = e.get("arms")
        if not isinstance(arms, list) or not arms or any(not isinstance(a, dict) or "id" not in a or "desc" not in a for a in arms):
            problems.append(where + ": bad arms")
        else:
            expect = sha256_obj({"target": e.get("target"), "lens": e.get("lens"), "claim": e.get("claim"), "arms": arms})
            if e.get("hypothesis_hash") != expect:
                problems.append(where + ": hypothesis_hash mismatch")
            h = e.get("hypothesis_hash")
            if isinstance(h, str):
                st = e.get("status")
                if h in hyps and st not in ("blocked", "reverted") and hyps[h] not in ("blocked", "reverted"):
                    problems.append(where + ": duplicate hypothesis_hash")
                hyps[h] = st
        nreq = e.get("n_required")
        if not isinstance(nreq, int) or isinstance(nreq, bool) or nreq < 1:
            problems.append(where + ": bad n_required")
        guards = e.get("guards")
        if not isinstance(guards, list) or not guards or any(not isinstance(g, str) or not g for g in guards):
            problems.append(where + ": guards must be non-empty strings")
        if not isinstance(e.get("rollback"), str) or len(e.get("rollback", "")) < 4:
            problems.append(where + ": rollback missing")
        cap = e.get("cap_usd")
        spend = e.get("spend_usd", 0.0)
        if not isinstance(cap, (int, float)) or isinstance(cap, bool) or cap < 0:
            problems.append(where + ": bad cap_usd")
        if not isinstance(spend, (int, float)) or isinstance(spend, bool) or spend < 0:
            problems.append(where + ": bad spend_usd")
        elif isinstance(cap, (int, float)) and spend > cap + 1e-12:
            problems.append(where + ": spend exceeds cap")
        st = e.get("status")
        if st not in STATUSES:
            problems.append(where + ": bad status")
        v = e.get("verdict")
        if v is not None and v not in VERDICTS:
            problems.append(where + ": bad verdict")
        if st == "promoted":
            if not (isinstance(e.get("prereg_sha"), str) and HEX64.match(e.get("prereg_sha") or "")):
                problems.append(where + ": promoted needs prereg_sha")
            if not (isinstance(e.get("result_sha"), str) and HEX64.match(e.get("result_sha") or "")):
                problems.append(where + ": promoted needs result_sha")
            if v != "PROMOTE":
                problems.append(where + ": promoted needs verdict PROMOTE")
        if st in ("iterate", "reverted") and v is None:
            problems.append(where + ": " + st + " needs verdict")
        if st == "reverted" and not e.get("result_sha"):
            problems.append(where + ": reverted needs result_sha")
        ch = e.get("config_hash")
        if ch is not None and cfg and ch != cfg.get("config_hash"):
            problems.append(where + ": config_hash differs from config")
    for idx, e in enumerate(entries):
        if not isinstance(e, dict):
            continue
        pid = e.get("parent_id")
        if pid is None:
            if e.get("level") != "fleet":
                problems.append("registry.entries[" + str(idx) + "]: non-fleet row without parent")
            continue
        if pid not in ids:
            problems.append("registry.entries[" + str(idx) + "]: parent_id not found")
            continue
        parent = ids[pid]
        if LEVEL_RANK.get(parent.get("level"), -1) <= LEVEL_RANK.get(e.get("level"), 99):
            problems.append("registry.entries[" + str(idx) + "]: parent level must be higher")
        if isinstance(e.get("cap_usd"), (int, float)) and isinstance(parent.get("cap_usd"), (int, float)):
            if e.get("cap_usd") > parent.get("cap_usd") + 1e-12:
                problems.append("registry.entries[" + str(idx) + "]: cap exceeds parent cap")


def validate_digest(dig, metrics, problems):
    if not isinstance(dig, dict):
        problems.append("digest: not an object")
        return
    if dig.get("schema") != DIG_SCHEMA:
        problems.append("digest: wrong schema")
    if set(dig.keys()) - {"schema", "window", "scope_hash", "generated_utc", "levels", "totals"}:
        problems.append("digest: extra top-level keys")
    scan_forbidden(dig, "digest", problems)
    w = dig.get("window")
    if not isinstance(w, dict) or set(w.keys()) != {"from_utc", "to_utc"}:
        problems.append("digest: bad window")
    sh = dig.get("scope_hash")
    if not isinstance(sh, str) or not HEX16.match(sh):
        problems.append("digest: bad scope_hash")
    levels = dig.get("levels")
    totals = dig.get("totals")
    if not isinstance(levels, dict) or not all(k in levels for k in ("cycler", "system", "fleet")):
        problems.append("digest: missing levels")
        return
    if not isinstance(totals, dict) or set(totals.keys()) != set(TOTAL_KEYS):
        problems.append("digest: bad totals keys")
        return
    sums = {"experiments": 0, "promoted": 0, "iterate": 0, "reverted": 0, "blocked": 0, "spend_usd": 0.0}
    for name in ("cycler", "system", "fleet"):
        row = levels.get(name)
        if not isinstance(row, dict):
            problems.append("digest: level row not object " + name)
            continue
        allowed = set(LEVEL_KEYS) | {"guard_state", "dry_cycle_index", "adoption_rate"}
        if set(row.keys()) - allowed:
            problems.append("digest: extra keys in " + name)
        for k in LEVEL_KEYS:
            if k not in row:
                problems.append("digest: missing " + k + " in " + name)
        for k in ("experiments", "promoted", "iterate", "reverted", "blocked"):
            v = row.get(k)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                problems.append("digest: bad count " + k + " in " + name)
            else:
                sums[k] += v
        sp = row.get("spend_usd")
        if not isinstance(sp, (int, float)) or isinstance(sp, bool) or sp < 0:
            problems.append("digest: bad spend in " + name)
        else:
            sums["spend_usd"] += float(sp)
        pm = row.get("primary_metric")
        if pm is not None and (not isinstance(pm, str) or pm not in metrics):
            problems.append("digest: unknown primary_metric in " + name)
        pd = row.get("primary_delta")
        if pd is not None and (not isinstance(pd, (int, float)) or isinstance(pd, bool)):
            problems.append("digest: bad primary_delta in " + name)
        if "guard_state" in row and row["guard_state"] not in GUARD_STATES:
            problems.append("digest: bad guard_state in " + name)
        if row.get("adoption_rate") is not None:
            ar = row.get("adoption_rate")
            if not isinstance(ar, (int, float)) or isinstance(ar, bool) or ar < 0 or ar > 1:
                problems.append("digest: bad adoption_rate in " + name)
    for k in ("experiments", "promoted", "iterate", "reverted", "blocked"):
        if totals.get(k) != sums[k]:
            problems.append("digest: totals mismatch for " + k)
    if not isinstance(totals.get("spend_usd"), (int, float)) or abs(float(totals.get("spend_usd", -1)) - sums["spend_usd"]) > 1e-6:
        problems.append("digest: totals spend mismatch")
    hd = totals.get("hard_dials_nonzero")
    if not isinstance(hd, int) or isinstance(hd, bool) or hd < 0:
        problems.append("digest: bad hard_dials_nonzero")


def parse_scene(text, problems):
    H = chr(35)
    if not isinstance(text, str) or len(text) < 100:
        problems.append("scene: too short")
        return
    rooms = set()
    for m in re.finditer("^" + H * 2 + " (Beat|Gate|Handoff): ([a-z0-9_]+)", text, re.M):
        rooms.add(m.group(2))
    if len(rooms) < 8:
        problems.append("scene: too few rooms")
    for m in re.finditer("^" + H * 2 + " Gate: ([a-z0-9_]+)", text, re.M):
        if m.group(1) not in rooms:
            problems.append("scene: gate parse failure")
    declared_outputs = set()
    mo = re.search(r"^Outputs: (.+)$", text, re.M)
    if not mo:
        problems.append("scene: missing Outputs line")
    else:
        declared_outputs = {x.strip() for x in mo.group(1).split(",") if x.strip()}
    emits = set()
    for m in re.finditer(r"^- Emits: (.+)$", text, re.M):
        for tok in m.group(1).split(","):
            t = tok.strip()
            if t:
                emits.add(t)
    missing_declared = emits - declared_outputs
    if missing_declared:
        problems.append("scene: emits not declared in Outputs: " + ",".join(sorted(missing_declared)))
    edges = set()
    for pat in (r"^- Next -> ([a-z0-9_]+)$", r"^- Pass -> ([a-z0-9_]+)$", r"^- Fail -> ([a-z0-9_]+)$"):
        for m in re.finditer(pat, text, re.M):
            edges.add(m.group(1))
    unknown = edges - rooms
    if unknown:
        problems.append("scene: edges to unknown rooms: " + ",".join(sorted(unknown)))
    entry = re.search(r"^Entry: ([a-z0-9_]+)$", text, re.M)
    if not entry or entry.group(1) not in rooms:
        problems.append("scene: entry room missing")
    if ("Handoff: done" not in text) or ("Handoff: blocked" not in text):
        problems.append("scene: missing done/blocked handoff")


def check_root(root):
    root = Path(root)
    problems = []
    try:
        met = json.loads((root / "schema" / "metrics-taxonomy.json").read_text(encoding="utf-8"))
        cfg = json.loads((root / "config" / "nested-pgo.config.example.json").read_text(encoding="utf-8"))
        reg = json.loads((root / "examples" / "registry.example.json").read_text(encoding="utf-8"))
        dig = json.loads((root / "examples" / "digest.example.json").read_text(encoding="utf-8"))
        scene = (root / "scenes" / "NESTED-PGO.scene.md").read_text(encoding="utf-8")
    except OSError as exc:
        return ["load error: " + str(exc)]
    except ValueError as exc:
        return ["json parse error: " + str(exc)]
    metrics = validate_metrics(met, problems)
    validate_config(cfg, problems)
    validate_registry(reg, metrics, cfg, problems)
    validate_digest(dig, metrics, problems)
    parse_scene(scene, problems)
    return problems


def self_test():
    root = Path(__file__).resolve().parent.parent
    base = {"metrics": json.loads((root / "schema" / "metrics-taxonomy.json").read_text(encoding="utf-8")),
            "cfg": json.loads((root / "config" / "nested-pgo.config.example.json").read_text(encoding="utf-8")),
            "reg": json.loads((root / "examples" / "registry.example.json").read_text(encoding="utf-8")),
            "dig": json.loads((root / "examples" / "digest.example.json").read_text(encoding="utf-8")),
            "scene": (root / "scenes" / "NESTED-PGO.scene.md").read_text(encoding="utf-8")}
    checks = []

    def check(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    def run_case(met=None, cfg=None, reg=None, dig=None, scene=None):
        p = []
        m = validate_metrics(met if met is not None else base["metrics"], p)
        c = cfg if cfg is not None else base["cfg"]
        validate_config(c, p)
        validate_registry(reg if reg is not None else base["reg"], m, c, p)
        validate_digest(dig if dig is not None else base["dig"], m, p)
        parse_scene(scene if scene is not None else base["scene"], p)
        return p

    check("baseline clean", not run_case())
    check("metrics count at least 25", len(base["metrics"]["metrics"]) >= 25, str(len(base["metrics"]["metrics"])))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["hypothesis_hash"] = "0" * 64
    check("hypothesis hash mismatch caught", any("hypothesis_hash" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["metric"] = "nope@v1"
    check("unknown metric caught", any("unknown metric" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["direction"] = "higher"
    check("direction mismatch caught", any("direction differs" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][1]["parent_id"] = "pgo-fleet-20261221T090000Z-ffff"
    check("missing parent caught", any("parent_id not found" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][2]["cap_usd"] = 5.0
    check("child cap over parent caught", any("cap exceeds parent" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["prereg_sha"] = None
    check("promoted missing prereg caught", any("promoted needs prereg_sha" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["verdict"] = "ITERATE"
    check("promoted wrong verdict caught", any("promoted needs verdict PROMOTE" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][1]["id"] = bad["entries"][0]["id"]
    check("duplicate id caught", any("duplicate id" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][2]["hypothesis_hash"] = bad["entries"][1]["hypothesis_hash"]
    check("duplicate hypothesis caught", any("duplicate hypothesis_hash" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["body"] = "x"
    check("forbidden key caught", any("forbidden key" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["weird"] = 1
    check("extra key caught", any("extra keys" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["spend_usd"] = -1
    check("negative spend caught", any("bad spend_usd" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["entries"][0]["spend_usd"] = 999
    check("spend over cap caught", any("spend exceeds cap" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["cfg"])
    bad["config_hash"] = "f" * 64
    check("config hash mismatch caught", any("config_hash mismatch" in x for x in run_case(cfg=bad)))
    bad = copy.deepcopy(base["cfg"])
    bad["levels"]["cycler"]["cap_usd_per_run"] = 9.0
    check("cap ladder caught", any("cap ladder violated" in x for x in run_case(cfg=bad)))
    bad = copy.deepcopy(base["cfg"])
    bad["polarity"]["paid_rung_frozen"] = False
    check("freeze lift caught", any("paid_rung_frozen" in x for x in run_case(cfg=bad)))
    bad = copy.deepcopy(base["dig"])
    bad["totals"]["experiments"] = 99
    check("digest totals caught", any("totals mismatch" in x for x in run_case(dig=bad)))
    bad = copy.deepcopy(base["dig"])
    bad["levels"]["fleet"]["body"] = []
    check("digest forbidden key caught", any("forbidden key" in x for x in run_case(dig=bad)))
    bad = copy.deepcopy(base["dig"])
    bad["levels"]["fleet"]["primary_metric"] = "nope@v1"
    check("digest metric unknown caught", any("unknown primary_metric" in x for x in run_case(dig=bad)))
    H = chr(35)
    bad = base["scene"].replace(H * 2 + " Gate: gate_work", H * 2 + " Room: gate_work")
    check("scene gate removal caught", any("edges to unknown rooms" in x for x in run_case(scene=bad)))
    bad = base["scene"].replace("- Emits: work_ok", "- Emits: work_ok_missing")
    check("scene undeclared emit caught", any("emits not declared" in x for x in run_case(scene=bad)))
    bad = copy.deepcopy(base["reg"])
    bad["schema"] = "wrong/1"
    check("wrong registry schema caught", any("wrong schema" in x for x in run_case(reg=bad)))
    bad = copy.deepcopy(base["metrics"])
    bad["metrics"]["new_actions_per_cycle@v1"]["unit"] = "frobs"
    check("bad metric unit caught", any("bad unit" in x for x in run_case(met=bad)))
    check("roundtrip stable", not run_case(cfg=copy.deepcopy(base["cfg"]), reg=copy.deepcopy(base["reg"]), dig=copy.deepcopy(base["dig"]), scene=base["scene"]))
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if detail and not ok else ""))
    print("self-test " + str(passed) + "/" + str(len(checks)) + " passed")
    return 0 if passed == len(checks) else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if not argv or argv[0] != "check":
        sys.stderr.write("usage: nested_pgo_lint.py check [ROOT] [--json] | --self-test\n")
        return 2
    root = None
    as_json = "--json" in argv
    for a in argv[1:]:
        if a != "--json":
            root = a
    if root is None:
        root = str(Path(__file__).resolve().parent.parent)
    problems = check_root(root)
    ok = not problems
    if as_json:
        print(json.dumps({"ok": ok, "problems": problems}, sort_keys=True))
    else:
        for p in problems:
            print("PROBLEM " + p)
        print("lint " + ("OK" if ok else "FAIL") + " problems=" + str(len(problems)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
