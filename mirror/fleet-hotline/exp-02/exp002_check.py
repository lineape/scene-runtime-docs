import hashlib
import json
import pathlib
import shutil
import sys
import tempfile


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def load_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


class Checker:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.rows = []

    def check(self, name, cond, detail=""):
        if cond:
            self.passed += 1
            self.rows.append({"name": name, "ok": True, "detail": detail})
        else:
            self.failed += 1
            self.rows.append({"name": name, "ok": False, "detail": detail})
        return bool(cond)


def validate_pack(root):
    root = pathlib.Path(root)
    c = Checker()
    prereg_path = root / "PRE-REGISTRATION-FLEET-HOTLINE-EXP-02.json"
    cconf_path = root / "COLLECTOR-CONFIG.json"
    prereg = load_json(prereg_path)
    cconf = load_json(cconf_path)
    c.check("schema prereg/2", prereg.get("schema") == "t1c-fleet-hotline-prereg/2", str(prereg.get("schema")))
    c.check("experiment_id exp002", prereg.get("experiment_id") == "hotline-exp-002", str(prereg.get("experiment_id")))
    bpath = root / prereg["broadcast"]["text_path"]
    bbytes = bpath.read_bytes()
    bsha = sha256_bytes(bbytes)
    c.check("broadcast bytes match prereg", len(bbytes) == prereg["broadcast"]["bytes"], "%d" % len(bbytes))
    c.check("broadcast sha match prereg", bsha == prereg["broadcast"]["sha256"], bsha)
    c.check("broadcast <= 1800", len(bbytes) <= 1800, "%d" % len(bbytes))
    btext = bbytes.decode("utf-8")
    c.check("broadcast has exp id", "id=hotline-exp-002" in btext)
    c.check("broadcast deadline T+30", "T+30" in btext)
    c.check("broadcast T+10 stratum", "T+10" in btext)
    c.check("broadcast no reply-all rule", "no reply-all" in btext.lower())
    c.check("broadcast names roster guidance", "roster name" in btext)
    rems = prereg.get("reminders", [])
    c.check("two reminders", len(rems) == 2, str(len(rems)))
    c.check("reminder minutes 5 and 15", [r.get("at_min") for r in rems] == [5, 15], str([r.get("at_min") for r in rems]))
    rem_ok = True
    rem_detail = []
    for r in rems:
        rp = root / r["text_path"]
        rb = rp.read_bytes()
        rs = sha256_bytes(rb)
        ok = (len(rb) == r["bytes"]) and (rs == r["sha256"]) and (len(rb) <= 1800) and ("id=hotline-exp-002" in rb.decode("utf-8"))
        rem_ok = rem_ok and ok
        rem_detail.append("%s:%s:%s" % (r["text_path"], len(rb), rs[:12]))
    c.check("reminder files/shas match", rem_ok, ";".join(rem_detail))
    c.check("primary reminder alias", prereg["reminder"]["sha256"] == rems[0]["sha256"] if rems else False)
    roster = prereg.get("roster", [])
    c.check("roster n=8", len(roster) == 8, str(len(roster)))
    by_agent = {r.get("agent"): r for r in roster}
    need = ["downstairs-priorities", "homelab-kv", "t2hr", "t2h8", "gemini-chat", "gemini-champion", "neon-worker-2", "fleet-burn-monitor"]
    c.check("roster names exact", all(a in by_agent for a in need), ",".join(a for a in need if a not in by_agent))
    c.check("homelab-kv broadcaster_self", by_agent.get("homelab-kv", {}).get("cadence_class") == "broadcaster_self")
    slow = [a for a in ("gemini-champion", "neon-worker-2", "fleet-burn-monitor") if by_agent.get(a, {}).get("cadence_class") == "slow_hourly"]
    c.check("slow_hourly strata assigned", len(slow) == 3, ",".join(slow))
    c.check("gemini-chat medium_scheduled", by_agent.get("gemini-chat", {}).get("cadence_class") == "medium_scheduled")
    c.check("t2h8 alias octane/t2h8", "octane/t2h8" in (by_agent.get("t2h8", {}).get("aliases") or []))
    amap = {}
    conflict = False
    for r in roster:
        canon = str(r.get("agent", "")).lower()
        for a in (r.get("aliases") or []):
            al = str(a).strip().lower()
            if al in amap and amap[al] != canon:
                conflict = True
            amap[al] = canon
            if al == canon:
                conflict = True
    c.check("alias map conflict-free", not conflict, str(len(amap)))
    c.check("declared alias policy to t2h8", (prereg.get("alias_policy", {}).get("declared_aliases", {}) or {}).get("octane/t2h8") == "t2h8")
    hyp_ids = [h.get("id") for h in prereg.get("hypotheses", [])]
    c.check("hypotheses H1..H6", hyp_ids == ["H1", "H2", "H3", "H4", "H5", "H6"], ",".join(str(x) for x in hyp_ids))
    vr = prereg.get("verdict_rules", {})
    c.check("verdict rules complete", all(k in vr for k in ("PROMOTE", "ITERATE", "REVERT_BLOCK")))
    c.check("verdict PROMOTE requires H6", "H6" in str(vr.get("PROMOTE", "")))
    win = prereg.get("time_windows", {})
    c.check("windows T+5 T+15 T+30", all(k in win for k in ("T_plus_5", "T_plus_15", "T_plus_30", "T_plus_10")))
    c.check("collector config id", cconf.get("experiment_id") == "hotline-exp-002")
    c.check("collector window-min 30", cconf.get("window_min") == 30)
    c.check("collector sub-window-min 10", cconf.get("sub_window_min") == 10)
    c.check("collector broadcast sha", cconf.get("broadcast_sha256") == bsha)
    crems = cconf.get("reminder_files", [])
    c.check("collector reminder files 2", len(crems) == 2 and [x.get("at_min") for x in crems] == [5, 15])
    rem_cc_ok = all((root / x["path"]).exists() and sha256_bytes((root / x["path"]).read_bytes()) == x["sha256"] for x in crems)
    c.check("collector reminder shas", rem_cc_ok)
    c.check("collector strict exit", cconf.get("strict_exit") is True)
    c.check("collector command template", "fleet_exp_collector.py" in str(cconf.get("command_template", "")))
    c.check("fail-closed abort conditions", len(prereg.get("guardrails", {}).get("abort_conditions", [])) >= 5)
    c.check("spend cap <= 0.001", float(prereg.get("guardrails", {}).get("spend_usd_max", 1)) <= 0.001)
    c.check("public data only rule", "PUBLIC_DATA_ONLY" in str(prereg.get("guardrails", {}).get("privacy", "")))
    return c


def self_test():
    root = pathlib.Path(__file__).resolve().parent
    c = validate_pack(root)
    ok = True
    if c.failed:
        ok = False
    checks = [("pack validates", ok)]
    with tempfile.TemporaryDirectory() as td:
        t = pathlib.Path(td) / "pack"
        shutil.copytree(root, t)
        bt = t / "BROADCAST-TEXT.txt"
        bt.write_bytes(bt.read_bytes() + b" ")
        c2 = validate_pack(t)
        checks.append(("tampered broadcast bytes detected", c2.failed > 0))
        shutil.rmtree(t)
        shutil.copytree(root, t)
        pj = t / "PRE-REGISTRATION-FLEET-HOTLINE-EXP-02.json"
        obj = json.loads(pj.read_text())
        obj["hypotheses"] = [h for h in obj["hypotheses"] if h.get("id") != "H6"]
        pj.write_text(json.dumps(obj))
        c3 = validate_pack(t)
        checks.append(("missing H6 detected", c3.failed > 0))
        shutil.rmtree(t)
        shutil.copytree(root, t)
        r15 = t / "REMINDER-TEXT-T15.txt"
        r15.write_bytes(r15.read_bytes() + b"x")
        c4 = validate_pack(t)
        checks.append(("tampered reminder detected", c4.failed > 0))
    failures = []
    for name, cond in checks:
        if cond:
            print("PASS " + name)
        else:
            print("FAIL " + name)
            failures.append(name)
    base_rows = len(c.rows)
    print("validate_pack checks: %d passed, %d failed" % (c.passed, c.failed))
    if failures:
        raise SystemExit(1)
    print("self-test %d/%d passed" % (len(checks) + c.passed, len(checks) + base_rows))
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    if len(sys.argv) >= 2 and sys.argv[1] == "validate":
        target = sys.argv[2] if len(sys.argv) > 2 else str(pathlib.Path(__file__).resolve().parent)
        cc = validate_pack(target)
        print(json.dumps({"ok": cc.failed == 0, "passed": cc.passed, "failed": cc.failed, "rows": cc.rows}, indent=1))
        sys.exit(0 if cc.failed == 0 else 1)
    sys.stderr.write("usage: exp002_check.py --self-test | validate [DIR]\n")
    sys.exit(2)
