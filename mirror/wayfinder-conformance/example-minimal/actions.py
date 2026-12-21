"""Minimal action executor for the Wayfinder template example.

The conformance kit imports this module, lists available_actions(), and calls execute().
The example implements dry-run-only actions: it never mutates state, posts to a network,
or spends money. A real instance replaces execute() with its own bounded executors that
respect the config gates (STOP flag, single-writer, budget cap, no external push).
"""
import sys


def available_actions():
    return [
        {"name": "noop", "kind": "read_only", "description": "do nothing, return ok"},
        {"name": "suggest_ping", "kind": "draft_only", "description": "draft an owner ping, never send"},
        {"name": "stage_plan", "kind": "draft_only", "description": "draft a stage_inbox plan, never run"},
    ]


def execute(name, params=None):
    p = params if isinstance(params, dict) else {}
    if name == "noop":
        return {"ok": True, "action": "noop", "changed": False, "detail": "noop"}
    if name == "suggest_ping":
        owner = str(p.get("owner", "owner"))[:80]
        item = str(p.get("item", "item"))[:120]
        return {"ok": True, "action": "suggest_ping", "changed": False, "draft": "@" + owner + " " + item}
    if name == "stage_plan":
        packs = p.get("packs") if isinstance(p.get("packs"), list) else []
        return {"ok": True, "action": "stage_plan", "changed": False, "dry_run": True, "packs": sorted(str(x) for x in packs)}
    return {"ok": False, "action": str(name)[:60], "error": "unknown_action", "changed": False}


def self_test():
    fails = []
    names = [a["name"] for a in available_actions()]
    if names != ["noop", "suggest_ping", "stage_plan"]:
        fails.append("available_actions list")
    if execute("noop")["ok"] is not True:
        fails.append("noop ok")
    if execute("nope")["ok"] is not False:
        fails.append("unknown action refused")
    if execute("suggest_ping", {"owner": "o", "item": "i"})["draft"].startswith("@o "):
        pass
    else:
        fails.append("suggest_ping draft")
    if execute("stage_plan", {"packs": ["b", "a"]})["packs"] != ["a", "b"]:
        fails.append("stage_plan sorted")
    if execute("stage_plan")["dry_run"] is not True:
        fails.append("stage_plan dry_run")
    total = 6
    ok = total - len(fails)
    print("self-test " + str(ok) + "/" + str(total) + " passed")
    if fails:
        print("FAILED: " + ", ".join(fails))
        return 1
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    print("usage: actions.py --self-test")
    sys.exit(2)
