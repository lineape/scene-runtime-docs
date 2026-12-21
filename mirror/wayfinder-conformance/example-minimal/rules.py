"""Minimal deterministic rule pack for the Wayfinder template example.

The conformance kit imports this module and calls rule_names() and evaluate().
All rules are pure functions over a snapshot dict and a delta dict; no I/O, no model.
"""
import sys

DEFAULT_DISK_FLOOR_GIB = 2.0


def rule_names():
    return ["cursor_lag", "unstaged_packs", "pycache_in_sealed", "disk_low", "ledger_spend"]


def evaluate(snapshot, delta=None):
    snap = snapshot if isinstance(snapshot, dict) else {}
    dlt = delta if isinstance(delta, dict) else {}
    anomalies = []
    findings = []
    cursor = snap.get("state_cursor")
    head = snap.get("bus_head")
    if isinstance(cursor, int) and isinstance(head, int) and head - cursor > 5:
        msg = "CURSOR_LAG:head=" + str(head) + ":cursor=" + str(cursor)
        anomalies.append(msg)
        findings.append({"id": "cursor_lag", "severity": "P1", "msg": msg})
    unstaged = snap.get("unstaged_packs") or []
    if isinstance(unstaged, list) and unstaged:
        msg = "UNSTAGED_PACKS:n=" + str(len(unstaged))
        anomalies.append(msg)
        findings.append({"id": "unstaged_packs", "severity": "P1", "msg": msg, "items": sorted(str(x) for x in unstaged)})
    pycache = snap.get("pycache_in_sealed") or []
    if isinstance(pycache, list) and pycache:
        msg = "PYCACHE_IN_SEALED_PACKS:n=" + str(len(pycache))
        anomalies.append(msg)
        findings.append({"id": "pycache_in_sealed", "severity": "P2", "msg": msg, "items": sorted(str(x) for x in pycache)})
    disk = snap.get("disk_free_gib")
    if isinstance(disk, (int, float)) and disk < DEFAULT_DISK_FLOOR_GIB:
        msg = "DISK_LOW:free_gib=" + str(round(float(disk), 2))
        anomalies.append(msg)
        findings.append({"id": "disk_low", "severity": "P1", "msg": msg})
    ledger = snap.get("ledger_cumulative_usd")
    if isinstance(ledger, (int, float)) and ledger > 15.0:
        msg = "LEDGER_CAP_EXCEEDED:cumulative_usd=" + str(round(float(ledger), 6))
        anomalies.append(msg)
        findings.append({"id": "ledger_spend", "severity": "P0", "msg": msg})
    return {
        "rule_names": rule_names(),
        "findings": findings,
        "anomalies": anomalies,
        "delta_present": bool(dlt.get("changed")),
        "deterministic": True,
    }


def _check(cond, name, fails):
    if not cond:
        fails.append(name)


def self_test():
    fails = []
    good = {"state_cursor": 100, "bus_head": 101, "unstaged_packs": [], "pycache_in_sealed": [], "disk_free_gib": 5.0, "ledger_cumulative_usd": 0.0}
    r = evaluate(good)
    _check(r["anomalies"] == [], "clean snapshot has no anomalies", fails)
    _check(len(r["rule_names"]) == 5, "five rule names", fails)
    bad = {"state_cursor": 90, "bus_head": 100, "unstaged_packs": ["p1"], "pycache_in_sealed": ["q"], "disk_free_gib": 1.0, "ledger_cumulative_usd": 16.0}
    r2 = evaluate(bad)
    _check(len(r2["anomalies"]) == 5, "all five rules fire", fails)
    r3 = evaluate(bad)
    _check(r2 == r3, "evaluate is deterministic", fails)
    r4 = evaluate(None, None)
    _check(r4["anomalies"] == [], "empty input tolerated", fails)
    _check(evaluate({"unstaged_packs": []}, {"changed": True})["delta_present"] is True, "delta flag passed through", fails)
    _check(evaluate({"disk_free_gib": 2.5})["anomalies"] == [], "disk above floor", fails)
    _check(len(evaluate({"ledger_cumulative_usd": 15.0})["anomalies"]) == 0, "ledger at cap not exceeded", fails)
    total = 8
    ok = total - len(fails)
    print("self-test " + str(ok) + "/" + str(total) + " passed")
    if fails:
        print("FAILED: " + ", ".join(fails))
        return 1
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    print("usage: rules.py --self-test")
    sys.exit(2)
