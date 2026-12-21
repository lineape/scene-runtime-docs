"""simd_cycle.py - SIMD-style flattened nested nudge-cycle template (pure stdlib).

Flat coordinate grid [pass][slot][nudger][lens] instead of nested loops or nested
dynamic workflows:
  pass  = time dimension (sequential, outer loop)
  wave  = sequential barrier step inside a pass
  slot  = SIMD lane inside a wave (executed in parallel)
  nudger, lens = per-slot axis chosen by a per-pass permutation table

After every wave a barrier reduces the off-limits/tried list (union of new actions,
deterministic slot order) and the dry-stop bitmask (one bit per nudger). A nudger that
yielded nothing in a pass can be masked out of later passes; a pass with no new actions
(or all nudgers masked) stops the cycle.

Commands:
  validate-config --config CFG
  plan --config CFG
  run-demo --config CFG --out DIR
  reduce --in FILE
  emit-workflow --config CFG --out FILE
  --self-test
"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

SCHEMA_CONFIG = "t1c-simd-cycle-config/1"
SCHEMA_PLAN = "t1c-simd-cycle-plan/1"

LENS_TARGETS = {
    "evidence": "verify newest staged pack claims against receipts",
    "cost": "reconcile hourly ledger window against the shared cap",
    "latency": "profile the slowest beat in the latest pass",
    "social": "check unanswered asks and ownership gaps without posting",
    "safety": "audit fail-closed doors and red controls on newest version",
    "hygiene": "sweep pycache, temp files, and index drift",
    "science": "advance the next pending science item with inputs present",
    "adoption": "tighten onboarding inputs and one-command handoffs",
}

DEMO_PROFILE = {
    "self-poker": [1, 1, 0, 0],
    "hourly-wayfinder": [1, 0, 0, 0],
    "oracle-f5": [1, 1, 1, 0],
    "five-blockers": [1, 0, 0, 0],
    "pipeline-beats": [0, 0, 0, 0],
    "social-registry": [1, 0, 0, 0],
    "science-queue": [1, 1, 0, 0],
    "profiler-tldr": [0, 0, 0, 0],
}

STATS = {"checks": 0}


def check(cond, msg):
    STATS["checks"] += 1
    if not cond:
        raise RuntimeError("FAIL: " + msg)


def canonical_sha(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_config(path):
    with open(path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    validate_config(cfg)
    return cfg


def validate_config(cfg):
    if not isinstance(cfg, dict):
        raise ValueError("config must be a JSON object")
    if cfg.get("schema") != SCHEMA_CONFIG:
        raise ValueError("unexpected schema")
    if not isinstance(cfg.get("arm_id"), str) or not cfg["arm_id"]:
        raise ValueError("arm_id must be a non-empty string")
    passes = cfg.get("passes")
    if not isinstance(passes, int) or isinstance(passes, bool) or passes < 1:
        raise ValueError("passes must be an integer >= 1")
    wave_size = cfg.get("wave_size")
    if not isinstance(wave_size, int) or isinstance(wave_size, bool) or wave_size < 1:
        raise ValueError("wave_size must be an integer >= 1")
    bw = cfg.get("bounded_work_sec")
    if not isinstance(bw, (int, float)) or isinstance(bw, bool) or not (bw > 0):
        raise ValueError("bounded_work_sec must be positive")
    nudgers = cfg.get("nudgers")
    if not isinstance(nudgers, list) or not nudgers:
        raise ValueError("nudgers must be a non-empty list")
    keys = []
    for item in nudgers:
        if not isinstance(item, dict) or not isinstance(item.get("key"), str) or not item["key"]:
            raise ValueError("each nudger needs a non-empty key")
        if not isinstance(item.get("prompt"), str) or not item["prompt"]:
            raise ValueError("each nudger needs a non-empty prompt")
        if item["key"] in keys:
            raise ValueError("duplicate nudger key: " + item["key"])
        keys.append(item["key"])
    lenses = cfg.get("lenses")
    if not isinstance(lenses, list) or not lenses:
        raise ValueError("lenses must be a non-empty list")
    if any((not isinstance(x, str) or not x) for x in lenses):
        raise ValueError("lenses must be non-empty strings")
    if len(set(lenses)) != len(lenses):
        raise ValueError("duplicate lens")
    slots = cfg.get("slots_per_pass")
    if not isinstance(slots, int) or isinstance(slots, bool) or slots != len(keys):
        raise ValueError("slots_per_pass must equal the number of nudgers")
    perms = cfg.get("pass_permutations")
    if not isinstance(perms, list) or len(perms) != passes:
        raise ValueError("pass_permutations must have one entry per pass")
    for idx, spec in enumerate(perms):
        if not isinstance(spec, dict) or spec.get("pass") != idx:
            raise ValueError("pass_permutations entries must be indexed 0..passes-1 in order")
        order = spec.get("order")
        if not isinstance(order, str):
            raise ValueError("order must be a string")
        if order not in ("identity", "reverse") and not order.startswith("rotate:"):
            raise ValueError("unknown order spec: " + order)
        if order.startswith("rotate:"):
            try:
                k = int(order.split(":", 1)[1])
            except ValueError:
                raise ValueError("rotate order needs an integer") from None
            if k < 0:
                raise ValueError("rotate offset must be >= 0")
        loff = spec.get("lens_offset", 0)
        if not isinstance(loff, int) or isinstance(loff, bool) or loff < 0:
            raise ValueError("lens_offset must be an integer >= 0")
    ds = cfg.get("dry_stop")
    if not isinstance(ds, dict):
        raise ValueError("dry_stop must be an object")
    if not isinstance(ds.get("new_actions_per_pass"), int) or isinstance(ds.get("new_actions_per_pass"), bool):
        raise ValueError("dry_stop.new_actions_per_pass must be an integer")
    for flag in ("mask_dry_nudgers", "all_masked_stops"):
        if flag in ds and not isinstance(ds[flag], bool):
            raise ValueError("dry_stop." + flag + " must be a boolean")
    for list_key in ("off_limits", "already_done"):
        if not isinstance(cfg.get(list_key), list) or any(not isinstance(x, str) for x in cfg[list_key]):
            raise ValueError(list_key + " must be a list of strings")
    return cfg


def order_indices(spec, n):
    if spec == "identity":
        return list(range(n))
    if spec == "reverse":
        return list(range(n - 1, -1, -1))
    if spec.startswith("rotate:"):
        k = int(spec.split(":", 1)[1])
        return [(i + k) % n for i in range(n)]
    raise ValueError("unknown order spec: " + spec)


def build_plan(cfg):
    keys = [item["key"] for item in cfg["nudgers"]]
    n = len(keys)
    lenses = cfg["lenses"]
    nl = len(lenses)
    passes = cfg["passes"]
    ws = cfg["wave_size"]
    waves = []
    grid = []
    perms = []
    for p in range(passes):
        spec = cfg["pass_permutations"][p]
        idx = order_indices(spec["order"], n)
        loff = spec.get("lens_offset", 0)
        slot_nudgers = [keys[i] for i in idx]
        slot_lenses = [lenses[(loff + s) % nl] for s in range(n)]
        perms.append({
            "pass": p,
            "order": spec["order"],
            "lens_offset": loff,
            "nudgers": slot_nudgers,
            "lenses": slot_lenses,
            "nudger_indices": idx,
            "nudger_bitmask": [1 << i for i in idx],
        })
        w = 0
        s = 0
        while s < n:
            cells = []
            for slot in range(s, min(s + ws, n)):
                cell = {
                    "coord": [p, slot, slot_nudgers[slot], slot_lenses[slot]],
                    "pass": p,
                    "wave": w,
                    "slot": slot,
                    "nudger_index": idx[slot],
                    "nudger": slot_nudgers[slot],
                    "lens": slot_lenses[slot],
                }
                cells.append(cell)
                grid.append(cell)
            waves.append({"pass": p, "wave": w, "cells": cells})
            s += ws
            w += 1
    return {
        "schema": SCHEMA_PLAN,
        "arm_id": cfg["arm_id"],
        "config_sha256": canonical_sha(cfg),
        "dims": {
            "passes": passes,
            "slots_per_pass": n,
            "nudgers": n,
            "lenses": nl,
            "wave_size": ws,
            "waves_per_pass": len(waves) // passes if passes else 0,
            "total_waves": len(waves),
            "total_cells": len(grid),
        },
        "permutations": perms,
        "waves": waves,
        "grid": grid,
    }


def new_state(nudgers_count):
    return {
        "tried": [],
        "dry_mask": 0,
        "pass_dry_bits": None,
        "seen_mask": 0,
        "pass_new_actions": 0,
        "pass": None,
        "executed": 0,
        "skipped": 0,
        "wave_log": [],
        "pass_log": [],
        "stop": None,
        "nudgers_count": nudgers_count,
    }


def start_pass(state, p, nudgers_count):
    state["pass"] = p
    state["pass_dry_bits"] = (1 << nudgers_count) - 1
    state["seen_mask"] = 0
    state["pass_new_actions"] = 0
    return state


def reduce_wave(state, wave, results):
    ordered = sorted(results, key=lambda r: r["slot"])
    wave_actions = 0
    executed = 0
    skipped = 0
    wave_tried = []
    for r in ordered:
        if r.get("status") == "skipped_mask":
            skipped += 1
            state["skipped"] += 1
            continue
        executed += 1
        state["executed"] += 1
        state["seen_mask"] |= 1 << r["nudger_index"]
        acts = r.get("new_actions") or []
        if acts:
            for a in acts:
                tagged = "[p%d s%d %s/%s] %s" % (r["pass"], r["slot"], r["nudger"], r["lens"], a)
                state["tried"].append(tagged)
                wave_tried.append(tagged)
            state["pass_new_actions"] += len(acts)
            wave_actions += len(acts)
            bit = 1 << r["nudger_index"]
            state["pass_dry_bits"] &= ~bit
    entry = {
        "pass": wave["pass"],
        "wave": wave["wave"],
        "executed": executed,
        "skipped": skipped,
        "wave_actions": wave_actions,
        "tried_len_after": len(state["tried"]),
        "dry_mask_after": state["dry_mask"],
        "wave_tried": wave_tried,
    }
    state["wave_log"].append(entry)
    return state


def finish_pass(state, cfg, p):
    ds = cfg["dry_stop"]
    pass_bits = state["pass_dry_bits"] & state["seen_mask"]
    masked_before = state["dry_mask"]
    if ds.get("mask_dry_nudgers", True):
        state["dry_mask"] |= pass_bits
    new_in_pass = state["pass_new_actions"]
    full = (1 << state["nudgers_count"]) - 1
    stop = None
    if new_in_pass <= ds["new_actions_per_pass"]:
        stop = "dry_stop:no_new_actions"
    elif ds.get("all_masked_stops", True) and state["dry_mask"] == full:
        stop = "dry_stop:all_masked"
    state["pass_log"].append({
        "pass": p,
        "new_actions": new_in_pass,
        "pass_dry_bits": pass_bits,
        "masked_before": masked_before,
        "dry_mask_after": state["dry_mask"],
        "stop": stop,
    })
    state["pass_new_actions"] = 0
    state["pass_dry_bits"] = full
    state["seen_mask"] = 0
    state["stop"] = stop
    return stop


def simulate_cell(cell, cfg, tried_len):
    key = cell["nudger"]
    profile = DEMO_PROFILE.get(key, [1, 0, 0, 0])
    flag = profile[cell["pass"]] if cell["pass"] < len(profile) else 0
    if not flag:
        return {"did_work": False, "new_actions": []}
    lens = cell["lens"]
    target = LENS_TARGETS.get(lens, "advance the " + lens + " lens target")
    seed = hashlib.sha256(("%s|%d|%d|%s|%s|%d" % (cfg["arm_id"], cell["pass"], cell["slot"], key, lens, tried_len)).encode("utf-8")).hexdigest()[:8]
    action = "%s (sim %s)" % (target, seed)
    return {"did_work": True, "new_actions": [action]}


def run_demo(cfg, out_dir):
    plan = build_plan(cfg)
    n = len(cfg["nudgers"])
    full = (1 << n) - 1
    state = new_state(n)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    trace_rows = []
    for p in range(cfg["passes"]):
        if state["stop"] is not None:
            break
        start_pass(state, p, n)
        for wave in [w for w in plan["waves"] if w["pass"] == p]:
            results = []
            for cell in wave["cells"]:
                if state["dry_mask"] & (1 << cell["nudger_index"]):
                    results.append({
                        "pass": p,
                        "wave": wave["wave"],
                        "slot": cell["slot"],
                        "nudger": cell["nudger"],
                        "lens": cell["lens"],
                        "nudger_index": cell["nudger_index"],
                        "status": "skipped_mask",
                        "did_work": False,
                        "new_actions": [],
                    })
                else:
                    sim = simulate_cell(cell, cfg, len(state["tried"]))
                    results.append({
                        "pass": p,
                        "wave": wave["wave"],
                        "slot": cell["slot"],
                        "nudger": cell["nudger"],
                        "lens": cell["lens"],
                        "nudger_index": cell["nudger_index"],
                        "status": "executed",
                        "did_work": sim["did_work"],
                        "new_actions": sim["new_actions"],
                    })
            for r in sorted(results, key=lambda x: x["slot"]):
                trace_rows.append({"type": "cell", **{k: r[k] for k in ("pass", "wave", "slot", "nudger", "lens", "status", "did_work")}, "n_actions": len(r["new_actions"])})
            reduce_wave(state, wave, results)
            entry = state["wave_log"][-1]
            trace_rows.append({"type": "barrier", **{k: entry[k] for k in ("pass", "wave", "executed", "skipped", "wave_actions", "tried_len_after", "dry_mask_after")}})
        stop = finish_pass(state, cfg, p)
        trace_rows.append({"type": "pass_end", **state["pass_log"][-1]})
        if stop:
            break
    passes_run = len(state["pass_log"])
    summary = {
        "schema": "t1c-simd-cycle-demo/1",
        "arm_id": cfg["arm_id"],
        "config_sha256": plan["config_sha256"],
        "dims": plan["dims"],
        "passes_run": passes_run,
        "stop": state["stop"],
        "dry_stop_triggered": state["stop"] is not None,
        "executed": state["executed"],
        "skipped_mask": state["skipped"],
        "allocated_cells": plan["dims"]["total_cells"],
        "tried_count": len(state["tried"]),
        "pass_log": state["pass_log"],
        "wave_log": state["wave_log"],
        "tried": state["tried"],
        "final_dry_mask": state["dry_mask"],
        "final_dry_mask_bin": format(state["dry_mask"], "0%db" % n),
    }
    (out / "simd-plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    with open(out / "simd-trace.jsonl", "w", encoding="utf-8") as fh:
        for row in trace_rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    (out / "simd-state.json").write_text(json.dumps({k: state[k] for k in ("tried", "dry_mask", "executed", "skipped", "stop", "pass_log")}, indent=2) + "\n", encoding="utf-8")
    (out / "simd-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    md = []
    md.append("SIMD flattened nudge-cycle demo")
    md.append("")
    md.append("- arm: " + cfg["arm_id"])
    md.append("- config sha256: " + plan["config_sha256"])
    md.append("- dims: passes=%d slots=%d nudgers=%d lenses=%d wave_size=%d waves_per_pass=%d total_cells=%d" % (
        plan["dims"]["passes"], plan["dims"]["slots_per_pass"], plan["dims"]["nudgers"], plan["dims"]["lenses"],
        plan["dims"]["wave_size"], plan["dims"]["waves_per_pass"], plan["dims"]["total_cells"]))
    md.append("- passes run: %d; stop: %s" % (passes_run, state["stop"]))
    md.append("- cells executed: %d; skipped by dry mask: %d; tried actions: %d" % (state["executed"], state["skipped"], len(state["tried"])))
    md.append("")
    md.append("PER-PASS REDUCTION")
    md.append("")
    md.append("| pass | new_actions | pass_dry_bits | dry_mask_after | stop |")
    md.append("|---:|---:|---|---|---|")
    for row in state["pass_log"]:
        md.append("| %d | %d | %s | %s | %s |" % (row["pass"], row["new_actions"], format(row["pass_dry_bits"], "0%db" % n), format(row["dry_mask_after"], "0%db" % n), row["stop"] or "-"))
    md.append("")
    md.append("WAVE BARRIERS")
    md.append("")
    md.append("| pass | wave | executed | skipped | wave_actions | tried_len_after |")
    md.append("|---:|---:|---:|---:|---:|---:|")
    for row in state["wave_log"]:
        md.append("| %d | %d | %d | %d | %d | %d |" % (row["pass"], row["wave"], row["executed"], row["skipped"], row["wave_actions"], row["tried_len_after"]))
    md.append("")
    md.append("TRIED LIST (barrier-reduced, deterministic slot order)")
    md.append("")
    for t in state["tried"]:
        md.append("- " + t)
    md.append("")
    (out / "SIMD-CYCLE-SUMMARY.md").write_text("\n".join(md), encoding="utf-8")
    return summary


def reduce_file(payload):
    wave = payload["wave"]
    results = payload["results"]
    state = new_state(payload.get("nudgers_count", 8))
    if isinstance(payload.get("state"), dict):
        for k in ("tried", "dry_mask", "pass_dry_bits", "executed", "skipped", "nudgers_count"):
            if k in payload["state"]:
                state[k] = payload["state"][k]
    if state.get("pass_dry_bits") is None:
        state["pass_dry_bits"] = (1 << state["nudgers_count"]) - 1
    reduce_wave(state, wave, results)
    return state


WORKFLOW_TEMPLATE = r'''export const meta = {
  name: 'simd-flatten-cycle-template-v1',
  description: 'SIMD-style flattened nudge cycle: grid [pass][slot][nudger][lens], wave-parallel lanes, sequential barriers, dry-stop bitmask',
  phases: [{ title: 'Waves' }, { title: 'Synthesis' }],
}

const CONFIG = __CONFIG_JSON__
const CONFIG_SHA256 = '__CONFIG_SHA__'
const WORKDIR = '<home>/provider-work/t1c-forks/simd-cycle'

const COMMON = [
  'You are one SIMD lane worker for t1c (Downstairs R&D) on the homelab sandbox (work root <home>/provider-work, context <work-root>/context, staged packs <work-root>/context/upstairs-bundles, Bus inbox <work-root>/context/local-bus/agentbus-inbox.jsonl).',
  'OFF-LIMITS: ' + CONFIG.off_limits.join('; ') + '.',
  'ALREADY DONE: ' + CONFIG.already_done.join('; ') + '.',
  'You are cell (pass, slot, nudger, lens) of a flat coordinate grid; do NOT touch files or targets of any other cell. Write only under ' + WORKDIR + '/<cell>.md (+ optional .json).',
  'Run your nudger source read-only, pick one highest-leverage NEW actionable item for your lens that is not in the tried list, and do a bounded piece of work (<= ' + CONFIG.bounded_work_sec + ' s): draft patch/proposal/verification/analysis with measured evidence and shas. If nothing new exists, return did_work=false and new_actions=[].',
  'DOT-05=0 on all output. Return the structured object.',
].join('\n')

const SCHEMA = {
  type: 'object',
  properties: {
    nudger: { type: 'string' },
    lens: { type: 'string' },
    did_work: { type: 'boolean' },
    new_actions: { type: 'array', items: { type: 'string' } },
    report_path: { type: 'string' },
    report_sha256: { type: 'string' },
    evidence: { type: 'array', items: { type: 'string' } },
    caveats: { type: 'string' },
  },
  required: ['nudger', 'lens', 'did_work', 'new_actions', 'report_path', 'report_sha256', 'evidence', 'caveats'],
}

const orderIndices = (spec, n) => {
  const out = []
  if (spec === 'identity') { for (let i = 0; i < n; i++) out.push(i) }
  else if (spec === 'reverse') { for (let i = n - 1; i >= 0; i--) out.push(i) }
  else {
    const k = parseInt(spec.split(':')[1], 10)
    for (let i = 0; i < n; i++) out.push((i + k) % n)
  }
  return out
}

const buildPlan = (cfg) => {
  const keys = cfg.nudgers.map(x => x.key)
  const n = keys.length
  const lenses = cfg.lenses
  const nl = lenses.length
  const waves = []
  const perms = []
  for (let p = 0; p < cfg.passes; p++) {
    const spec = cfg.pass_permutations[p]
    const idx = orderIndices(spec.order, n)
    const loff = spec.lens_offset || 0
    const slotNudgers = idx.map(i => keys[i])
    const slotLenses = []
    for (let s = 0; s < n; s++) slotLenses.push(lenses[(loff + s) % nl])
    perms.push({ pass: p, order: spec.order, nudgers: slotNudgers, lenses: slotLenses, nudgerIndices: idx })
    let w = 0
    for (let s = 0; s < n; s += cfg.wave_size) {
      const cells = []
      for (let slot = s; slot < Math.min(s + cfg.wave_size, n); slot++) {
        cells.push({ pass: p, wave: w, slot: slot, nudgerIndex: idx[slot], nudger: slotNudgers[slot], lens: slotLenses[slot] })
      }
      waves.push({ pass: p, wave: w, cells: cells })
      w++
    }
  }
  return { perms: perms, waves: waves, n: n }
}

const plan = buildPlan(CONFIG)
const fullMask = (1 << plan.n) - 1
const tried = []
let dryMask = 0
let stop = null
const cellResults = []
const waveLog = []
const passLog = []

const promptFor = (cell, triedNow) => COMMON
  + '\n\nCELL pass=' + cell.pass + ' slot=' + cell.slot + ' nudger=' + cell.nudger + ' lens=' + cell.lens
  + '\nNudger source: ' + (CONFIG.nudgers.find(x => x.key === cell.nudger) || { prompt: cell.nudger }).prompt
  + '\nLens target: ' + cell.lens
  + '\nWrite report to ' + WORKDIR + '/p' + cell.pass + '-s' + cell.slot + '-' + cell.nudger + '-' + cell.lens + '.md'
  + '\nTried (barrier-reduced so far):\n' + (triedNow.length ? triedNow.slice(-80).map(x => '- ' + x).join('\n') : '(none yet)')
  + '\nReturn the structured object.'

phase('Waves')
for (let p = 0; p < CONFIG.passes && stop === null; p++) {
  let passDryBits = fullMask
  let passNew = 0
  const wavesP = plan.waves.filter(w => w.pass === p)
  for (let wi = 0; wi < wavesP.length && stop === null; wi++) {
    const wave = wavesP[wi]
    const triedSnapshot = tried.slice()
    const out = await parallel(wave.cells.map(cell => () => {
      if (dryMask & (1 << cell.nudgerIndex)) {
        return Promise.resolve({ pass: cell.pass, wave: cell.wave, slot: cell.slot, nudger: cell.nudger, lens: cell.lens, nudgerIndex: cell.nudgerIndex, status: 'skipped_mask', did_work: false, new_actions: [] })
      }
      return agent(promptFor(cell, triedSnapshot), { label: 'p' + cell.pass + '-w' + cell.wave + '-s' + cell.slot + '-' + cell.nudger + '-' + cell.lens, phase: 'Waves', schema: SCHEMA })
        .then(r => Object.assign({}, cell, { status: 'executed' }, r || { did_work: false, new_actions: [] }))
    }))
    const ordered = out.filter(Boolean).slice().sort((a, b) => a.slot - b.slot)
    let executed = 0
    let skipped = 0
    let waveActions = 0
    const waveTried = []
    for (const r of ordered) {
      const row = { pass: p, wave: wave.wave, slot: r.slot, nudger: r.nudger, lens: r.lens, nudgerIndex: r.nudgerIndex, status: r.status || 'executed', did_work: !!r.did_work, new_actions: r.new_actions || [], report_path: r.report_path || null }
      cellResults.push(row)
      if (row.status === 'skipped_mask') { skipped++; continue }
      executed++
      const acts = row.new_actions || []
      if (acts.length) {
        for (const a of acts) {
          const tagged = '[p' + p + ' s' + r.slot + ' ' + r.nudger + '/' + r.lens + '] ' + a
          tried.push(tagged)
          waveTried.push(tagged)
        }
        passNew += acts.length
        waveActions += acts.length
        passDryBits &= ~(1 << r.nudgerIndex)
      }
    }
    waveLog.push({ pass: p, wave: wave.wave, executed: executed, skipped: skipped, wave_actions: waveActions, tried_len_after: tried.length, dry_mask_after: dryMask })
  }
  const maskedBefore = dryMask
  if (CONFIG.dry_stop.mask_dry_nudgers) dryMask |= passDryBits
  let thisStop = null
  if (passNew <= CONFIG.dry_stop.new_actions_per_pass) thisStop = 'dry_stop:no_new_actions'
  else if (CONFIG.dry_stop.all_masked_stops && dryMask === fullMask) thisStop = 'dry_stop:all_masked'
  passLog.push({ pass: p, new_actions: passNew, pass_dry_bits: passDryBits, masked_before: maskedBefore, dry_mask_after: dryMask, stop: thisStop })
  if (thisStop !== null) stop = thisStop
}

phase('Synthesis')
const summary = [
  'SIMD flattened cycle synthesis',
  '',
  '- arm: ' + CONFIG.arm_id + ' | config sha256: ' + CONFIG_SHA256,
  '- grid: passes=' + CONFIG.passes + ' slots=' + plan.n + ' nudgers=' + plan.n + ' lenses=' + CONFIG.lenses.length + ' wave_size=' + CONFIG.wave_size,
  '- stop: ' + stop + ' | dry_mask=' + dryMask + '/' + fullMask,
  '',
  '| pass | new_actions | pass_dry_bits | dry_mask_after | stop |',
  '|---:|---:|---:|---:|---|',
  ...passLog.map(r => '| ' + r.pass + ' | ' + r.new_actions + ' | ' + r.pass_dry_bits + ' | ' + r.dry_mask_after + ' | ' + (r.stop || '-') + ' |'),
  '',
  'TRIED ACTIONS (' + tried.length + ')',
  ...tried.map(t => '- ' + t),
  '',
  'CELL RESULTS',
  ...cellResults.map(r => '- p' + r.pass + ' s' + r.slot + ' ' + r.nudger + '/' + r.lens + ' status=' + r.status + ' did_work=' + r.did_work + ' actions=' + (r.new_actions ? r.new_actions.length : 0) + (r.report_path ? ' report=' + r.report_path : '')),
].join('\n')
const written = await agent('Write this synthesis to ' + WORKDIR + '/SIMD-CYCLE-SUMMARY.md using the Write tool, DOT-05 clean, do not change content, then return a structured object confirming the written path and sha256.\n\n' + summary, { label: 'synthesis', phase: 'Synthesis', schema: SCHEMA })

return { config_sha256: CONFIG_SHA256, stop: stop, dry_mask: dryMask, pass_log: passLog, wave_log: waveLog, tried: tried, written: written }
'''


def emit_workflow(cfg):
    payload = json.dumps(cfg, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    sha = canonical_sha(cfg)
    return (WORKFLOW_TEMPLATE
            .replace("__CONFIG_JSON__", payload)
            .replace("__CONFIG_SHA__", sha))


def cmd_validate_config(argv):
    args = parse_kv(argv)
    cfg = load_config(args["config"])
    print(json.dumps({"ok": True, "config_sha256": canonical_sha(cfg)}, sort_keys=True))
    return 0


def parse_kv(argv):
    out = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and i + 1 < len(argv):
            out[a[2:]] = argv[i + 1]
            i += 2
        else:
            out[a.lstrip("-")] = True
            i += 1
    return out


def cmd_plan(argv):
    args = parse_kv(argv)
    cfg = load_config(args["config"])
    plan = build_plan(cfg)
    print(json.dumps(plan, indent=2, sort_keys=True))
    return 0


def cmd_run_demo(argv):
    args = parse_kv(argv)
    cfg = load_config(args["config"])
    out = args.get("out")
    if not out:
        raise ValueError("--out DIR is required")
    summary = run_demo(cfg, out)
    print(json.dumps({"ok": True, "out": str(out), "passes_run": summary["passes_run"], "stop": summary["stop"], "executed": summary["executed"], "skipped_mask": summary["skipped_mask"], "tried": summary["tried_count"], "final_dry_mask": summary["final_dry_mask"]}, sort_keys=True))
    return 0


def cmd_reduce(argv):
    args = parse_kv(argv)
    src = args.get("in")
    if not src:
        raise ValueError("--in FILE is required")
    with open(src, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    state = reduce_file(payload)
    print(json.dumps(state, sort_keys=True))
    return 0


def cmd_emit_workflow(argv):
    args = parse_kv(argv)
    cfg = load_config(args["config"])
    js = emit_workflow(cfg)
    out = args.get("out")
    if out:
        Path(out).write_text(js, encoding="utf-8")
        print(json.dumps({"ok": True, "out": out, "bytes": len(js.encode("utf-8")), "sha256": hashlib.sha256(js.encode("utf-8")).hexdigest()}, sort_keys=True))
    else:
        sys.stdout.write(js)
    return 0


def _write_cfg(path, cfg):
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def self_test():
    base_cfg = {
        "schema": SCHEMA_CONFIG,
        "arm_id": "selftest-arm",
        "passes": 4,
        "wave_size": 4,
        "slots_per_pass": 8,
        "bounded_work_sec": 60,
        "dry_stop": {"new_actions_per_pass": 0, "mask_dry_nudgers": True, "all_masked_stops": True},
        "off_limits": ["no sends", "no pushes"],
        "already_done": ["nothing"],
        "nudgers": [{"key": k, "prompt": "do " + k} for k in DEMO_PROFILE.keys()],
        "lenses": ["evidence", "cost", "latency", "social", "safety", "hygiene", "science", "adoption"],
        "pass_permutations": [
            {"pass": 0, "order": "identity", "lens_offset": 0},
            {"pass": 1, "order": "reverse", "lens_offset": 2},
            {"pass": 2, "order": "rotate:3", "lens_offset": 4},
            {"pass": 3, "order": "reverse", "lens_offset": 6},
        ],
    }
    cfg = json.loads(json.dumps(base_cfg))
    validate_config(cfg)
    check(canonical_sha(cfg) == canonical_sha(json.loads(json.dumps(base_cfg))), "config sha deterministic")

    bad = json.loads(json.dumps(base_cfg))
    bad["nudgers"][1]["key"] = bad["nudgers"][0]["key"]
    try:
        validate_config(bad)
        check(False, "duplicate nudger key must fail")
    except ValueError:
        check(True, "duplicate nudger key rejected")

    bad = json.loads(json.dumps(base_cfg))
    bad["passes"] = 0
    try:
        validate_config(bad)
        check(False, "passes 0 must fail")
    except ValueError:
        check(True, "passes 0 rejected")

    bad = json.loads(json.dumps(base_cfg))
    bad["wave_size"] = 0
    try:
        validate_config(bad)
        check(False, "wave_size 0 must fail")
    except ValueError:
        check(True, "wave_size 0 rejected")

    bad = json.loads(json.dumps(base_cfg))
    bad["pass_permutations"][0]["order"] = "spiral"
    try:
        validate_config(bad)
        check(False, "unknown order must fail")
    except ValueError:
        check(True, "unknown order rejected")

    bad = json.loads(json.dumps(base_cfg))
    bad["slots_per_pass"] = 7
    try:
        validate_config(bad)
        check(False, "slots mismatch must fail")
    except ValueError:
        check(True, "slots_per_pass mismatch rejected")

    bad = json.loads(json.dumps(base_cfg))
    bad["lenses"] = ["a", "a"]
    try:
        validate_config(bad)
        check(False, "duplicate lens must fail")
    except ValueError:
        check(True, "duplicate lens rejected")

    check(order_indices("identity", 8) == list(range(8)), "identity order")
    check(order_indices("reverse", 8) == list(range(7, -1, -1)), "reverse order")
    check(order_indices("rotate:3", 8) == [3, 4, 5, 6, 7, 0, 1, 2], "rotate:3 order")

    plan = build_plan(cfg)
    check(plan["schema"] == SCHEMA_PLAN, "plan schema")
    check(plan["dims"]["passes"] == 4, "plan passes dim")
    check(plan["dims"]["slots_per_pass"] == 8, "plan slots dim")
    check(plan["dims"]["nudgers"] == 8, "plan nudgers dim")
    check(plan["dims"]["lenses"] == 8, "plan lenses dim")
    check(plan["dims"]["wave_size"] == 4, "plan wave_size dim")
    check(plan["dims"]["waves_per_pass"] == 2, "plan waves per pass")
    check(plan["dims"]["total_waves"] == 8, "plan total waves")
    check(plan["dims"]["total_cells"] == 32, "plan total cells")
    check(len(plan["grid"]) == 32, "grid length")
    check(len(plan["waves"]) == 8, "waves length")
    for p in range(4):
        perm = plan["permutations"][p]
        check(sorted(perm["nudgers"]) == sorted(DEMO_PROFILE.keys()), "pass %d nudger permutation bijective" % p)
        check(len(set(perm["nudgers"])) == 8, "pass %d nudger unique" % p)
        check(len(set(perm["lenses"])) == 8, "pass %d lens unique" % p)
        check(perm["nudger_bitmask"] == [1 << i for i in perm["nudger_indices"]], "pass %d bitmask matches indices" % p)
    check(plan["permutations"][0]["nudgers"] != plan["permutations"][1]["nudgers"], "pass 0 and pass 1 orders differ")
    check(plan["permutations"][1]["nudgers"] == list(reversed(plan["permutations"][0]["nudgers"])), "pass 1 is reverse of pass 0")
    check(plan["permutations"][2]["lenses"] == ["safety", "hygiene", "science", "adoption", "evidence", "cost", "latency", "social"], "pass 2 lens offset 4 rotation")
    w0 = plan["waves"][0]["cells"]
    w1 = plan["waves"][1]["cells"]
    check([c["slot"] for c in w0] == [0, 1, 2, 3], "wave 0 slots 0..3")
    check([c["slot"] for c in w1] == [4, 5, 6, 7], "wave 1 slots 4..7")
    check(all(c["wave"] == 0 for c in w0) and all(c["wave"] == 1 for c in w1), "wave index tagged")
    check([w["wave"] for w in plan["waves"]] == [0, 1, 0, 1, 0, 1, 0, 1], "wave order across passes")
    check([w["pass"] for w in plan["waves"]] == [0, 0, 1, 1, 2, 2, 3, 3], "pass order across waves")
    check(plan["grid"][0]["coord"] == [0, 0, "self-poker", "evidence"], "first cell coord")
    check(plan["grid"][-1]["coord"][0] == 3 and plan["grid"][-1]["slot"] == 7, "last cell coord pass/slot")
    check(plan["config_sha256"] == canonical_sha(cfg), "plan config sha")
    check(build_plan(cfg) == plan, "plan deterministic")

    st = new_state(8)
    start_pass(st, 0, 8)
    wave = plan["waves"][0]
    res = []
    for c in wave["cells"]:
        res.append({"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "executed", "did_work": True, "new_actions": ["act-" + c["nudger"]]})
    reduce_wave(st, wave, res)
    check(len(st["tried"]) == 4, "barrier union size 4")
    check(st["tried"][0] == "[p0 s0 self-poker/evidence] act-self-poker", "barrier prefix tag")
    check(st["wave_log"][-1]["wave_actions"] == 4, "wave actions count")
    check(st["wave_log"][-1]["tried_len_after"] == 4, "wave tried len after")
    check(st["pass_dry_bits"] == (full_mask_for_test := ((1 << 8) - 1) & ~((1 << 4) - 1)), "bits cleared for yielded wave cells only")

    st2 = new_state(8)
    start_pass(st2, 0, 8)
    res2 = []
    for c in wave["cells"]:
        did = c["nudger"] not in ("five-blockers",)
        acts = ["a-" + c["nudger"]] if did else []
        res2.append({"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "executed", "did_work": did, "new_actions": acts})
    reduce_wave(st2, wave, res2)
    fb_idx = [c for c in wave["cells"] if c["nudger"] == "five-blockers"][0]["nudger_index"]
    check(st2["pass_dry_bits"] & (1 << fb_idx), "dry bit set for quiet nudger")
    expected_bits = 255
    for c in wave["cells"]:
        if c["nudger"] != "five-blockers":
            expected_bits &= ~(1 << c["nudger_index"])
    check(st2["pass_dry_bits"] == expected_bits, "only yielded nudger bits cleared in wave")
    reduce_wave(st2, plan["waves"][1], [{"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "executed", "did_work": True, "new_actions": ["x"]} for c in plan["waves"][1]["cells"]])
    check(st2["tried"][0].startswith("[p0 s0 "), "tried keeps deterministic tag order")
    check(st2["tried"][-1].startswith("[p0 s7 "), "last tried slot 7")

    st3 = new_state(8)
    start_pass(st3, 0, 8)
    res3 = [{"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "executed", "did_work": False, "new_actions": []} for c in wave["cells"]]
    reduce_wave(st3, wave, res3)
    stop3 = finish_pass(st3, cfg, 0)
    check(stop3 == "dry_stop:no_new_actions", "finish_pass dry on zero actions")
    check(st3["dry_mask"] == 0b1111, "mask covers wave 0 nudgers")
    st4 = new_state(8)
    start_pass(st4, 0, 8)
    st4["dry_mask"] = 0b101
    res4 = []
    for c in wave["cells"]:
        if st4["dry_mask"] & (1 << c["nudger_index"]):
            res4.append({"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "skipped_mask", "did_work": False, "new_actions": []})
        else:
            res4.append({"pass": 0, "slot": c["slot"], "nudger": c["nudger"], "nudger_index": c["nudger_index"], "lens": c["lens"], "status": "executed", "did_work": True, "new_actions": ["y"]})
    reduce_wave(st4, wave, res4)
    check(st4["skipped"] >= 1, "skipped_mask counted")
    check(st4["executed"] + st4["skipped"] == 4, "executed plus skipped equals cells")
    check(st4["wave_log"][-1]["skipped"] == st4["skipped"], "wave skipped count")
    for r in res4:
        if r["status"] == "skipped_mask":
            check(r["new_actions"] == [], "skipped cell has no actions")

    tmp = tempfile.mkdtemp(prefix="simd_cycle_selftest_")
    tmp_path = Path(tmp)
    try:
        cfg_path = tmp_path / "cfg.json"
        _write_cfg(cfg_path, cfg)
        loaded = load_config(str(cfg_path))
        check(canonical_sha(loaded) == canonical_sha(cfg), "load_config roundtrip sha")
        summary = run_demo(cfg, str(tmp_path / "out"))
        check(summary["passes_run"] == 4, "demo ran 4 passes")
        check(summary["stop"] == "dry_stop:no_new_actions", "demo stops dry at pass 3")
        check(summary["dry_stop_triggered"] is True, "dry_stop flag")
        check([p["new_actions"] for p in summary["pass_log"]] == [6, 3, 1, 0], "per pass yields 6,3,1,0")
        check(summary["executed"] + summary["skipped_mask"] == 32, "allocated equals executed plus skipped")
        check(summary["executed"] == 18, "executed cells 18")
        check(summary["skipped_mask"] == 14, "skipped cells 14")
        check(summary["final_dry_mask"] == 255, "final dry mask all ones")
        check(summary["final_dry_mask_bin"] == "11111111", "final dry mask bin")
        check(summary["tried_count"] == 10, "tried count 10")
        check(summary["pass_log"][0]["dry_mask_after"] == (1 << 4) + (1 << 7), "pass0 mask pipeline-beats and profiler-tldr bits")
        check(summary["pass_log"][1]["pass_dry_bits"] == ((1 << 1) + (1 << 3) + (1 << 5)), "pass1 dry bits hw/fb/sr")
        check(summary["pass_log"][1]["dry_mask_after"] == ((1 << 4) + (1 << 7) + (1 << 1) + (1 << 3) + (1 << 5)), "pass1 cumulative mask")
        check(summary["pass_log"][0]["new_actions"] == 6 and summary["pass_log"][0]["stop"] is None, "pass0 no stop")
        out_dir = tmp_path / "out"
        for name in ("simd-plan.json", "simd-trace.jsonl", "simd-state.json", "simd-summary.json", "SIMD-CYCLE-SUMMARY.md"):
            check((out_dir / name).exists(), "demo output " + name)
        trace_lines = [json.loads(x) for x in (out_dir / "simd-trace.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        barriers = [r for r in trace_lines if r.get("type") == "barrier"]
        cells = [r for r in trace_lines if r.get("type") == "cell"]
        check(len(barriers) == 8, "trace has 8 barrier rows")
        check(len(cells) == 32, "trace has 32 cell rows")
        check([b["pass"] for b in barriers] == [0, 0, 1, 1, 2, 2, 3, 3], "barrier pass sequence")
        check(all(barriers[i]["tried_len_after"] <= barriers[i + 1]["tried_len_after"] for i in range(len(barriers) - 1)), "tried monotonic across barriers")
        check(any(r["status"] == "skipped_mask" for r in cells), "trace includes skipped_mask cells")
        check(barriers[0]["tried_len_after"] == 4, "barrier0 tried after wave0 yields 4")
        check(barriers[1]["tried_len_after"] == 6, "barrier1 tried after wave1 yields 6")
        summary2 = run_demo(cfg, str(tmp_path / "out2"))
        check(summary2["tried"] == summary["tried"], "demo deterministic tried list")
        check(summary2["pass_log"] == summary["pass_log"], "demo deterministic pass log")
        check((out_dir / "simd-trace.jsonl").read_text(encoding="utf-8") == (tmp_path / "out2" / "simd-trace.jsonl").read_text(encoding="utf-8"), "demo deterministic trace")
        text_all = (out_dir / "SIMD-CYCLE-SUMMARY.md").read_text(encoding="utf-8") + (out_dir / "simd-summary.json").read_text(encoding="utf-8")
        check("skipped_mask" in text_all or "skipped" in text_all, "summary mentions skipped")
        check("dry_stop:no_new_actions" in text_all, "summary mentions dry stop reason")
        private_root = "/" + "home" + "/"
        check(private_root not in text_all and "openrouter" not in text_all, "demo outputs carry no private paths or key names")

        payload = {"wave": {"pass": 0, "wave": 0}, "results": res, "nudgers_count": 8}
        st5 = reduce_file(payload)
        check(st5["wave_log"][-1]["wave_actions"] == 4, "reduce_file wave actions")
        check(len(st5["tried"]) == 4, "reduce_file tried")

        js = emit_workflow(cfg)
        check("export const meta" in js, "workflow has meta literal")
        check("name: 'simd-flatten-cycle-template-v1'" in js, "workflow meta name")
        check("phase('Waves')" in js and "phase('Synthesis')" in js, "workflow phases")
        check("parallel(" in js, "workflow uses parallel within wave")
        check("for (let wi = 0; wi < wavesP.length" in js, "workflow sequential waves")
        check("for (let p = 0; p < CONFIG.passes" in js, "workflow sequential passes")
        check("dryMask |= passDryBits" in js, "workflow dry mask update")
        check("skipped_mask" in js, "workflow skip masked cells")
        check("tried.push(tagged)" in js, "workflow barrier reduction of tried")
        check("sort((a, b) => a.slot - b.slot)" in js, "workflow deterministic slot order reduction")
        check("dry_stop:no_new_actions" in js and "dry_stop:all_masked" in js, "workflow dry stop reasons")
        check(canonical_sha(cfg) in js, "workflow embeds config sha")
        check(js == emit_workflow(cfg), "emit_workflow deterministic")
        check(len(js.encode("utf-8")) > 4000, "workflow size sane")
        js_path = tmp_path / "wf.js"
        js_path.write_text(js, encoding="utf-8")
        check(js_path.read_text(encoding="utf-8") == js, "workflow write roundtrip")
    finally:
        for p in sorted(tmp_path.rglob("*"), reverse=True):
            if p.is_file() or p.is_symlink():
                p.unlink()
            else:
                p.rmdir()
        tmp_path.rmdir()
    total = STATS["checks"]
    print("self-test: %d/%d passed" % (total, total))
    return 0


def main(argv):
    if not argv or argv[0] == "--self-test":
        return self_test()
    cmd = argv[0]
    rest = argv[1:]
    try:
        if cmd == "validate-config":
            return cmd_validate_config(rest)
        if cmd == "plan":
            return cmd_plan(rest)
        if cmd == "run-demo":
            return cmd_run_demo(rest)
        if cmd == "reduce":
            return cmd_reduce(rest)
        if cmd == "emit-workflow":
            return cmd_emit_workflow(rest)
        sys.stderr.write("unknown command: " + cmd + "\n")
        return 2
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, sort_keys=True))
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
