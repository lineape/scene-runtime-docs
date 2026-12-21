"""nudge_cycler_workflow_gen.py - turn a Nudge Cycler config into a reusable dynamic Workflow script.

Reads a nudge-cycler config JSON (schema nudge-cycler-config/1, with optional rotation fields) and
emits a self-contained Workflow JS script: pass-rotated nudger sequences, off-limits/already-done
propagation, per-item tried list, dry-stop, bounded work, synthesis.

Commands:
  gen --config FILE [--out FILE]       print or write the generated workflow JS
  --self-test                          offline deterministic self-test

Pure Python 3 stdlib. Run with python3 -B -O -W error.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CONFIG_SCHEMA = "nudge-cycler-config/1"
GENERATOR_SCHEMA = "nudge-cycler-workflow-gen/1"
DEFAULT_STRATEGY = "reverse_rotate"
VALID_STRATEGIES = ("reverse_rotate", "rotate", "reverse_alternate")


class GenError(Exception):
    def __init__(self, code, message):
        Exception.__init__(self, code + ": " + message)
        self.code = code
        self.message = message


def check(cond, code, message):
    if not cond:
        raise GenError(code, message)


def load_config(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise GenError("CONFIG_UNREADABLE", str(exc))
    try:
        obj = json.loads(text)
    except ValueError as exc:
        raise GenError("CONFIG_BAD_JSON", str(exc))
    check(isinstance(obj, dict), "CONFIG_NOT_OBJECT", "config must be a JSON object")
    return obj


def validate_config(obj):
    schema = obj.get("schema", CONFIG_SCHEMA)
    check(schema == CONFIG_SCHEMA, "CONFIG_BAD_SCHEMA", "schema must be " + CONFIG_SCHEMA)
    nudgers = obj.get("nudgers")
    check(isinstance(nudgers, list) and nudgers, "CONFIG_NO_NUDGERS", "nudgers must be a non-empty list")
    keys = []
    for item in nudgers:
        check(isinstance(item, dict), "CONFIG_BAD_NUDGER", "each nudger must be an object")
        key = item.get("key")
        check(isinstance(key, str) and key.strip() != "", "CONFIG_BAD_KEY", "nudger key must be a non-empty string")
        check(key not in keys, "CONFIG_DUP_KEY", "duplicate nudger key: " + key)
        keys.append(key)
    order = obj.get("order")
    check(isinstance(order, list) and order, "CONFIG_NO_ORDER", "order must be a non-empty list")
    check(sorted(order) == sorted(keys), "CONFIG_ORDER_MISMATCH", "order must list every nudger key exactly once")
    passes = obj.get("passes", 1)
    check(isinstance(passes, int) and not isinstance(passes, bool) and 1 <= passes <= 6, "CONFIG_BAD_PASSES", "passes must be an integer 1..6")
    pass_orders = obj.get("pass_orders")
    if pass_orders is not None:
        check(isinstance(pass_orders, list) and pass_orders, "CONFIG_BAD_PASS_ORDERS", "pass_orders must be a non-empty list")
        check(len(pass_orders) == passes, "CONFIG_PASS_ORDERS_LEN", "pass_orders length must equal passes")
        for po in pass_orders:
            check(isinstance(po, list) and sorted(po) == sorted(keys), "CONFIG_BAD_PASS_ORDER", "each pass order must be a permutation of nudger keys")
    rotation = obj.get("rotation", {})
    check(isinstance(rotation, dict), "CONFIG_BAD_ROTATION", "rotation must be an object")
    strategy = rotation.get("strategy", DEFAULT_STRATEGY)
    check(strategy in VALID_STRATEGIES, "CONFIG_BAD_STRATEGY", "strategy must be one of " + ", ".join(VALID_STRATEGIES))
    offset = rotation.get("offset", 3)
    check(isinstance(offset, int) and not isinstance(offset, bool) and offset >= 1, "CONFIG_BAD_OFFSET", "rotation.offset must be an integer >= 1")
    bounded = obj.get("bounded_work_sec", 240)
    check(isinstance(bounded, int) and not isinstance(bounded, bool) and 30 <= bounded <= 3600, "CONFIG_BAD_BOUNDED", "bounded_work_sec must be 30..3600")
    stop_dry = obj.get("stop_on_dry_pass", True)
    check(isinstance(stop_dry, bool), "CONFIG_BAD_STOP_DRY", "stop_on_dry_pass must be boolean")
    name = obj.get("workflow_name", "nudge-cycler-rotated")
    check(isinstance(name, str) and name.strip() != "" and " " not in name, "CONFIG_BAD_NAME", "workflow_name must be a non-empty slug")
    report_dir = obj.get("report_dir", "t1c-forks/nudge-cycler-3pass")
    check(isinstance(report_dir, str) and report_dir.strip() != "", "CONFIG_BAD_REPORT_DIR", "report_dir must be a non-empty string")
    max_cycles = obj.get("max_cycles", passes)
    check(isinstance(max_cycles, int) and not isinstance(max_cycles, bool) and 1 <= max_cycles <= 12, "CONFIG_BAD_MAX_CYCLES", "max_cycles must be 1..12")
    return {"keys": keys, "order": order, "passes": passes, "pass_orders": pass_orders, "strategy": strategy,
            "offset": offset, "bounded": bounded, "stop_dry": stop_dry, "name": name, "report_dir": report_dir}


def rotated(base, strategy, offset, passes):
    n = len(base)
    out = []
    for p in range(1, passes + 1):
        if strategy == "rotate":
            shift = ((p - 1) * offset) % n
            out.append(list(base[shift:]) + list(base[:shift]))
            continue
        if strategy == "reverse_alternate":
            out.append(list(base) if p % 2 == 1 else list(reversed(base)))
            continue
        step = (p - 1) // 2
        shift = (step * offset) % n
        row = list(base[shift:]) + list(base[:shift])
        if p % 2 == 0:
            row = list(reversed(row))
        out.append(row)
    return out


def pass_orders(cfg):
    v = validate_config(cfg)
    if v["pass_orders"] is not None:
        return [list(x) for x in v["pass_orders"]], v
    return rotated(v["order"], v["strategy"], v["offset"], v["passes"]), v


def js(value):
    return json.dumps(value, ensure_ascii=False)


def build_js(cfg, config_path=None):
    orders, v = pass_orders(cfg)
    canonical = json.dumps(cfg, sort_keys=True, ensure_ascii=True).encode("utf-8")
    config_sha = hashlib.sha256(canonical).hexdigest()
    nudgers = {n["key"]: n for n in cfg["nudgers"]}
    common_lines = [
        "You are a nudger-worker in a rotated Nudge Cycler for t1c (Downstairs R&D) on the homelab sandbox (work root <home>/provider-work, context <work-root>/context, staged packs <work-root>/context/upstairs-bundles, Bus inbox <work-root>/context/local-bus/agentbus-inbox.jsonl).",
        "OFF-LIMITS (never do): " + "; ".join(str(x) for x in cfg.get("off_limits", [])) + ".",
        "ALREADY DONE / IN FLIGHT (do NOT redo): " + "; ".join(str(x) for x in cfg.get("already_done", [])) + ".",
        "ORTHOGONALITY RULE: write only under <work-root>/" + v["report_dir"] + "/p<pass>-<slug>/ and report file <work-root>/" + v["report_dir"] + "/p<pass>-<slug>.md (+json). Check the off-limits/tried list first; if another worker already covered your direction, either take a DIFFERENT orthogonal sub-direction of your nudger (same source, new angle) or return did_work=false. Never touch files another worker owns.",
        "WHAT TO DO: run your nudger source read-only (or its latest output files), pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS / ALREADY DONE / tried list, and do a bounded concrete artifact: draft patch/proposal/verification/analysis plus measured evidence and shas (work budget " + str(v["bounded"]) + " s). If nothing new, return did_work=false, new_actions=[] with reason.",
        "OUTPUT: report <work-root>/" + v["report_dir"] + "/p<pass>-<slug>.md, DOT-05 clean. Return structured object.",
    ]
    nudge_entries = []
    for key in v["order"]:
        item = nudgers[key]
        title = item.get("title", key)
        probe = item.get("probe", "use the " + key + " source")
        notes = item.get("notes", "")
        prompt = "NUDGER=" + key + ": " + title + " - probe: " + probe + ((" - " + notes) if notes else "") + " Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
        nudge_entries.append({"key": key, "prompt": prompt})
    schema = {
        "type": "object",
        "properties": {
            "nudger": {"type": "string"},
            "did_work": {"type": "boolean"},
            "new_actions": {"type": "array", "items": {"type": "string"}},
            "report_path": {"type": "string"},
            "report_sha256": {"type": "string"},
            "evidence": {"type": "array", "items": {"type": "string"}},
            "caveats": {"type": "string"},
        },
        "required": ["nudger", "did_work", "new_actions", "report_path", "report_sha256", "evidence", "caveats"],
    }
    desc = v["name"] + ": " + str(v["passes"]) + " rotated passes over " + str(len(v["order"])) + " nudger sequences, off-limits carried forward, dry-stop=" + ("on" if v["stop_dry"] else "off")
    parts = []
    parts.append("export const meta = {")
    parts.append("  name: " + js(v["name"]) + ",")
    parts.append("  description: " + js(desc) + ",")
    parts.append("  phases: [{ title: \"Passes\" }, { title: \"Synthesis\" }],")
    parts.append("}")
    parts.append("")
    parts.append("const CONFIG_SHA256 = " + js(config_sha))
    parts.append("const WORKFLOW_NAME = " + js(v["name"]))
    parts.append("const PASSES = " + str(v["passes"]))
    parts.append("const STOP_ON_DRY_PASS = " + ("true" if v["stop_dry"] else "false"))
    parts.append("const REPORT_DIR = " + js(v["report_dir"]))
    parts.append("const BOUNDED_WORK_SEC = " + str(v["bounded"]))
    parts.append("")
    parts.append("const COMMON = " + js(common_lines) + ".join(\"\\n\")")
    parts.append("const SCHEMA = " + json.dumps(schema, indent=2))
    parts.append("const NUDGERS = " + json.dumps(nudge_entries, indent=2))
    parts.append("const PASS_ORDERS = " + json.dumps(orders, indent=2))
    parts.append("")
    parts.append("const BY_KEY = {}")
    parts.append("for (const n of NUDGERS) { BY_KEY[n.key] = n }")
    parts.append("const tried = []")
    parts.append("const results = []")
    parts.append("const orders = []")
    parts.append("phase(\"Passes\")")
    parts.append("for (let pass = 1; pass <= PASSES; pass++) {")
    parts.append("  const order = (PASS_ORDERS[pass - 1] || NUDGERS.map(function (n) { return n.key }))")
    parts.append("  let newCount = 0")
    parts.append("  let attempted = 0")
    parts.append("  for (let i = 0; i < order.length; i++) {")
    parts.append("    const key = order[i]")
    parts.append("    const n = BY_KEY[key]")
    parts.append("    if (!n) continue")
    parts.append("    attempted++")
    parts.append("    const triedText = tried.length ? tried.slice(-80).map(function (x) { return \"- \" + x }).join(\"\\n\") : \"(none yet)\"")
    parts.append("    const prompt = COMMON + \"\\n\\n\" + n.prompt + \"\\n\\nPASS=\" + pass + \" (order position \" + (i + 1) + \"/\" + order.length + \"; order for this pass: \" + order.join(\" -> \") + \").\\nItems already tried/off-limits beyond the static list:\\n\" + triedText + \"\\n\\nWrite report <work-root>/\" + REPORT_DIR + \"/p\" + pass + \"-\" + n.key + \".md and return structured object.\"")
    parts.append("    let r = null")
    parts.append("    try {")
    parts.append("      r = await agent(prompt, { label: \"p\" + pass + \"-\" + n.key, phase: \"Passes\", schema: SCHEMA })")
    parts.append("    } catch (e) { r = null }")
    parts.append("    if (r) {")
    parts.append("      results.push({ pass: pass, position: i + 1, nudger: r.nudger, did_work: r.did_work, new_actions: r.new_actions, report_path: r.report_path, report_sha256: r.report_sha256, evidence: r.evidence, caveats: r.caveats })")
    parts.append("      if (r.did_work && r.new_actions && r.new_actions.length) {")
    parts.append("        newCount++")
    parts.append("        for (const a of r.new_actions) tried.push(\"[p\" + pass + \" \" + n.key + \"] \" + a)")
    parts.append("      }")
    parts.append("    }")
    parts.append("  }")
    parts.append("  orders.push({ pass: pass, order: order, attempted: attempted, new_count: newCount })")
    parts.append("  if (STOP_ON_DRY_PASS && attempted > 0 && newCount === 0) break")
    parts.append("}")
    parts.append("phase(\"Synthesis\")")
    parts.append("const synthPrompt = COMMON + \"\\n\\nNUDGER=synthesis. Read results below and reports under <work-root>/\" + REPORT_DIR + \"/. Write <work-root>/\" + REPORT_DIR + \"/3PASS-SUMMARY.md: per-pass and per-nudger table (order position, did_work, new_actions, report sha), order-effect notes (did changing order surface different items?), all NEW actionable items, what was executed vs proposed, duplicate overlap count, and whether the last pass went dry. DOT-05 clean. Return structured object.\\n\\nResults JSON:\\n\" + JSON.stringify(results).slice(0, 14000) + \"\\n\\nOrders JSON:\\n\" + JSON.stringify(orders).slice(0, 4000)")
    parts.append("const synth = await agent(synthPrompt, { label: \"synthesis\", phase: \"Synthesis\", schema: SCHEMA })")
    parts.append("return { name: WORKFLOW_NAME, config_sha256: CONFIG_SHA256, orders: orders, results: results, synthesis: synth }")
    parts.append("")
    return "\n".join(parts)


def structural_checks(js_text, v, orders):
    checks = []
    checks.append(("has meta export", js_text.startswith("export const meta = {")))
    checks.append(("meta name present", ("name: " + js(v["name"])) in js_text))
    checks.append(("phases Passes/Synthesis", ("title: \"Passes\"" in js_text) and ("title: \"Synthesis\"" in js_text)))
    checks.append(("config sha present", "const CONFIG_SHA256 = " in js_text))
    checks.append(("bounded work embedded", ("const BOUNDED_WORK_SEC = " + str(v["bounded"])) in js_text))
    checks.append(("stop dry flag embedded", (("const STOP_ON_DRY_PASS = true" if v["stop_dry"] else "const STOP_ON_DRY_PASS = false") in js_text)))
    checks.append(("report dir embedded", ("const REPORT_DIR = " + js(v["report_dir"])) in js_text))
    checks.append(("schema has required fields", all(k in js_text for k in ("\"nudger\"", "\"did_work\"", "\"new_actions\"", "\"report_path\"", "\"report_sha256\"", "\"evidence\"", "\"caveats\""))))
    checks.append(("orders embedded", ("const PASS_ORDERS = " + json.dumps(orders, indent=2)) in js_text))
    checks.append(("nudger keys all in NUDGERS", all(("\"key\": " + js(k)) in js_text for k in v["order"])))
    checks.append(("agent call with label/phase/schema", "await agent(prompt, { label: \"p\" + pass + \"-\" + n.key, phase: \"Passes\", schema: SCHEMA })" in js_text))
    checks.append(("tried propagation", "tried.push(\"[p\" + pass + \" \" + n.key + \"] \" + a)" in js_text and "tried.slice(-80)" in js_text))
    checks.append(("dry stop line", "if (STOP_ON_DRY_PASS && attempted > 0 && newCount === 0) break" in js_text))
    checks.append(("synthesis call", "const synth = await agent(synthPrompt" in js_text))
    checks.append(("return object", "return { name: WORKFLOW_NAME, config_sha256: CONFIG_SHA256, orders: orders, results: results, synthesis: synth }" in js_text))
    checks.append(("balanced braces", js_text.count("{") == js_text.count("}")))
    checks.append(("balanced parentheses", js_text.count("(") == js_text.count(")")))
    checks.append(("no backticks in generated script", "`" not in js_text))
    checks.append(("no hash comment lines", all(not line.lstrip().startswith(chr(35)) for line in js_text.splitlines())))
    return checks


def self_test():
    checks = []
    base = {
        "schema": CONFIG_SCHEMA,
        "arm_id": "arm-order-default",
        "workflow_name": "nudge-cycler-3pass-rotated",
        "passes": 3,
        "rotation": {"strategy": "reverse_rotate", "offset": 3},
        "stop_on_dry_pass": True,
        "report_dir": "t1c-forks/nudge-cycler-3pass",
        "bounded_work_sec": 240,
        "off_limits": ["no Bus posts", "quote \" and backslash \\ and newline \n stay escaped", "DOT-05=0"],
        "already_done": ["wizard v19 staged"],
        "max_cycles": 3,
        "nudgers": [
            {"key": "a", "title": "Alpha", "probe": "run alpha", "notes": "note a"},
            {"key": "b", "title": "Beta", "probe": "read beta", "notes": ""},
            {"key": "c", "title": "Gamma", "probe": "read gamma", "notes": "note c"},
            {"key": "d", "title": "Delta", "probe": "read delta", "notes": "note d"},
            {"key": "e", "title": "Epsilon", "probe": "read epsilon", "notes": "note e"},
            {"key": "f", "title": "Zeta", "probe": "read zeta", "notes": "note f"},
            {"key": "g", "title": "Eta", "probe": "read eta", "notes": "note g"},
            {"key": "h", "title": "Theta", "probe": "read theta", "notes": "note h"},
        ],
        "order": ["a", "b", "c", "d", "e", "f", "g", "h"],
    }
    orders, v = pass_orders(base)
    checks.append(("pass count 3", len(orders) == 3))
    checks.append(("pass1 natural", orders[0] == base["order"]))
    checks.append(("pass2 reversed", orders[1] == list(reversed(base["order"]))))
    checks.append(("pass3 rotate offset 3", orders[2] == ["d", "e", "f", "g", "h", "a", "b", "c"]))
    checks.append(("all orders permutations", all(sorted(o) == sorted(base["order"]) for o in orders)))
    js1 = build_js(base)
    for name, ok in structural_checks(js1, v, orders):
        checks.append((name, ok))
    js1b = build_js(base)
    checks.append(("deterministic output", js1 == js1b))
    base2 = json.loads(json.dumps(base))
    base2["arm_id"] = "arm-other"
    checks.append(("config change changes output", build_js(base2) != js1))
    base_rot = json.loads(json.dumps(base))
    base_rot["rotation"] = {"strategy": "rotate", "offset": 2}
    o_rot, _ = pass_orders(base_rot)
    checks.append(("rotate strategy", o_rot[1] == ["c", "d", "e", "f", "g", "h", "a", "b"] and o_rot[2] == ["e", "f", "g", "h", "a", "b", "c", "d"]))
    base_alt = json.loads(json.dumps(base))
    base_alt["rotation"] = {"strategy": "reverse_alternate"}
    o_alt, _ = pass_orders(base_alt)
    checks.append(("reverse_alternate strategy", o_alt[0] == base["order"] and o_alt[1] == list(reversed(base["order"])) and o_alt[2] == base["order"]))
    base_explicit = json.loads(json.dumps(base))
    base_explicit["pass_orders"] = [["b", "a", "c", "d", "e", "f", "g", "h"], ["h", "g", "f", "e", "d", "c", "b", "a"], ["a", "b", "c", "d", "e", "f", "g", "h"]]
    o_exp, _ = pass_orders(base_explicit)
    checks.append(("explicit pass_orders honored", o_exp == base_explicit["pass_orders"]))
    base_nodry = json.loads(json.dumps(base))
    base_nodry["stop_on_dry_pass"] = False
    js_nodry = build_js(base_nodry)
    checks.append(("stop_on_dry false embedded", "const STOP_ON_DRY_PASS = false" in js_nodry))
    escaped_ok = False
    try:
        js_esc = js("quote \" and backslash \\ and newline \n")
        escaped_ok = json.loads(js_esc) == "quote \" and backslash \\ and newline \n" and "\n" not in js_esc
    except Exception:
        escaped_ok = False
    checks.append(("json escaping roundtrip", escaped_ok))
    neg = [
        ("missing nudgers", {},
         "CONFIG_NO_NUDGERS"),
        ("empty nudgers", {"nudgers": []},
         "CONFIG_NO_NUDGERS"),
        ("bad order mismatch", {"nudgers": [{"key": "a"}], "order": ["a", "a"]},
         "CONFIG_ORDER_MISMATCH"),
        ("passes zero", dict(base, passes=0),
         "CONFIG_BAD_PASSES"),
        ("bad strategy", dict(base, rotation={"strategy": "zigzag"}),
         "CONFIG_BAD_STRATEGY"),
        ("pass_orders length", dict(base, pass_orders=[base["order"]]),
         "CONFIG_PASS_ORDERS_LEN"),
        ("bad bounded", dict(base, bounded_work_sec=5),
         "CONFIG_BAD_BOUNDED"),
        ("bad name space", dict(base, workflow_name="bad name"),
         "CONFIG_BAD_NAME"),
        ("duplicate keys", dict(base, nudgers=[{"key": "a"}, {"key": "a"}], order=["a", "a"]),
         "CONFIG_DUP_KEY"),
    ]
    for label, cfg, want in neg:
        got = None
        try:
            pass_orders(cfg)
        except GenError as exc:
            got = exc.code
        checks.append(("reject " + label, got == want))
    st = {}
    for label, ok in checks:
        st[label] = bool(ok)
    failed = [k for k, ok in checks if not ok]
    if failed:
        sys.stderr.write("FAILED " + str(len(failed)) + ": " + ", ".join(failed) + "\n")
    passed = len(checks) - len(failed)
    print("nudge_cycler_workflow_gen self-test " + str(passed) + "/" + str(len(checks)) + " passed")
    return 0 if not failed else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen", help="generate workflow JS from config")
    g.add_argument("--config", required=True)
    g.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        cfg = load_config(args.config)
        text = build_js(cfg, args.config)
    except GenError as exc:
        sys.stderr.write("GEN_ERROR " + exc.code + ": " + exc.message + "\n")
        return 1
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
