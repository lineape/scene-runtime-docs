export const meta = {
  name: "nudge-cycler-3pass-rotated",
  description: "nudge-cycler-3pass-rotated: 3 rotated passes over 8 nudger sequences, off-limits carried forward, dry-stop=on",
  phases: [{ title: "Passes" }, { title: "Synthesis" }],
}

const CONFIG_SHA256 = "517b80289249fad872b70f437e9efe60fa9c0a6146dda0e81c9a58888d80283e"
const WORKFLOW_NAME = "nudge-cycler-3pass-rotated"
const PASSES = 3
const STOP_ON_DRY_PASS = true
const REPORT_DIR = "t1c-forks/nudge-cycler-3pass"
const BOUNDED_WORK_SEC = 240

const COMMON = ["You are a nudger-worker in a rotated Nudge Cycler for t1c (Downstairs R&D) on the homelab sandbox (work root <home>/provider-work, context <work-root>/context, staged packs <work-root>/context/upstairs-bundles, Bus inbox <work-root>/context/local-bus/agentbus-inbox.jsonl).", "OFF-LIMITS (never do): no Bus posts, hc messages or external sends; no git pushes, remote writes or repo mutations; no permission or settings changes; no ports; no rm -rf shell globs; use Python shutil or absolute no-glob paths; no secret/key reads or echoes; DOT-05=0 on every output; no modifying live files, bin symlinks, staged sealed packs, or hourly-reports outside the nudge-cycle work dir; no paid calls unless a lane explicitly allows a tiny Jev call (<= $0.001, ledgered); Rung 3 paid PGO stays FROZEN; no duplicate work already covered by the already_done list or items already tried in this run; local model calls c<=1 with hard timeouts; cap bounded work to bounded_work_sec.", "ALREADY DONE / IN FLIGHT (do NOT redo): wizard v19 staged+verified (1fc3a66b: paid-meter, gate autopilot, PGO-A hotpath, PGO-B cap-right, index-v6 wiring, safe_run); 8-lane bottleneck-fix round complete (2,608 checks, 0 reverts); paid-package $2: PGO-1 prompt-rewrite ITERATE, PGO-2 render prompt/cap right-sizing PROMOTE trim+strict 3072; RAG/distill pilot on Gemini interim corpus (15/15 candidates, 2/2 negative controls rejected); E6 n=12 wall ITERATE / reliability 12/12 vs 2/12; mirror v6 live e2dc505 (114/114 root, 110/110 mirror) + fleet release posted fleet-general seq 3340; PR #4 live 1dc5bfc0 exact-head PASS (merge HELD for Eli GO); wiki #386 77133ef1 exact-head PASS, merge needs eligible approver; wiki docs batch v4 staged; hotline EXP-01 ITERATE 5/8; EXP-02 ready, HOLD for Eli GO; social-PGO template v4, commons proto, tweet-compact toolkit, nested PGO architecture, research-envelope live, nudge cycler v1; handoff 0950Z + evidence index written; in flight: orthogonal allocator, cache rotation spike, PGO-1 blob rerun, 4-spec red-team by Gemini, orthogonal 3-pass cycle.", "ORTHOGONALITY RULE: write only under <work-root>/t1c-forks/nudge-cycler-3pass/p<pass>-<slug>/ and report file <work-root>/t1c-forks/nudge-cycler-3pass/p<pass>-<slug>.md (+json). Check the off-limits/tried list first; if another worker already covered your direction, either take a DIFFERENT orthogonal sub-direction of your nudger (same source, new angle) or return did_work=false. Never touch files another worker owns.", "WHAT TO DO: run your nudger source read-only (or its latest output files), pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS / ALREADY DONE / tried list, and do a bounded concrete artifact: draft patch/proposal/verification/analysis plus measured evidence and shas (work budget 240 s). If nothing new, return did_work=false, new_actions=[] with reason.", "OUTPUT: report <work-root>/t1c-forks/nudge-cycler-3pass/p<pass>-<slug>.md, DOT-05 clean. Return structured object."].join("\n")
const SCHEMA = {
  "type": "object",
  "properties": {
    "nudger": {
      "type": "string"
    },
    "did_work": {
      "type": "boolean"
    },
    "new_actions": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "report_path": {
      "type": "string"
    },
    "report_sha256": {
      "type": "string"
    },
    "evidence": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "caveats": {
      "type": "string"
    }
  },
  "required": [
    "nudger",
    "did_work",
    "new_actions",
    "report_path",
    "report_sha256",
    "evidence",
    "caveats"
  ]
}
const NUDGERS = [
  {
    "key": "self-poker",
    "prompt": "NUDGER=self-poker: Self-poker nudger - probe: python3 -O <work-root>/bin/nudger_v3_self_poker.py - Deterministic verb/action_hint/target; $0; read-only. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "hourly-wayfinder",
    "prompt": "NUDGER=hourly-wayfinder: Hourly Wayfinder check-in - probe: read <work-root>/hourly-reports/STATUS.json + newest hour-*.json/.md - Recommended next action / anomalies from the 15-min fast pass; carries $0.05/hour paid allowance only when explicitly budgeted. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "oracle-f5",
    "prompt": "NUDGER=oracle-f5: Oracle self-F5 - probe: python3 -B -O <work-root>/bin/oracle.py --all --write --json - next_best_change + next_big_step per target; F5 counter; deterministic scoring. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "five-blockers",
    "prompt": "NUDGER=five-blockers: Five-blockers beat - probe: read <work-root>/hourly-reports/blockers/ (t1c-ask.json, t1c-answer.json, local-cache.json) - Local-agent answer to what is in the way; cache hit 0 ms, Jev/D1 fast fallback. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "pipeline-beats",
    "prompt": "NUDGER=pipeline-beats: Pipeline beats D01-D12 - probe: python3 -O <work-root>/bin/hourly_pipeline_beats.py run - Drift/anomaly checks for packs, board, ledger, loopback, index, tools. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "social-registry",
    "prompt": "NUDGER=social-registry: Social beats + registry flags - probe: read <work-root>/hourly-reports/SOCIAL-DYNAMICS-*.json + social-triage.jsonl + bus-outbound.jsonl - Unanswered asks, ownership gaps, overload/underuse flags, duplicate claims. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "science-queue",
    "prompt": "NUDGER=science-queue: Science queue - probe: read <work-root>/hourly-reports/hourly-science-queue.jsonl + jev-results.jsonl - Next pending preregistered science item; $0 local or tiny Jev only within cap. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  },
  {
    "key": "profiler-tldr",
    "prompt": "NUDGER=profiler-tldr: Profiler tl;dr - probe: read newest hour-*.json receipt.profiler/tl_dr + beat-timings.jsonl + BOTTLENECK-MAP-v1.md - Top slow beat / gap not already covered by the bottleneck workflow. Pick the single highest-leverage NEW actionable item not covered by OFF-LIMITS/ALREADY DONE/tried list and do a bounded concrete artifact; if nothing new, return did_work=false, new_actions=[] with reason."
  }
]
const PASS_ORDERS = [
  [
    "self-poker",
    "hourly-wayfinder",
    "oracle-f5",
    "five-blockers",
    "pipeline-beats",
    "social-registry",
    "science-queue",
    "profiler-tldr"
  ],
  [
    "profiler-tldr",
    "science-queue",
    "social-registry",
    "pipeline-beats",
    "five-blockers",
    "oracle-f5",
    "hourly-wayfinder",
    "self-poker"
  ],
  [
    "five-blockers",
    "pipeline-beats",
    "social-registry",
    "science-queue",
    "profiler-tldr",
    "self-poker",
    "hourly-wayfinder",
    "oracle-f5"
  ]
]

const BY_KEY = {}
for (const n of NUDGERS) { BY_KEY[n.key] = n }
const tried = []
const results = []
const orders = []
phase("Passes")
for (let pass = 1; pass <= PASSES; pass++) {
  const order = (PASS_ORDERS[pass - 1] || NUDGERS.map(function (n) { return n.key }))
  let newCount = 0
  let attempted = 0
  for (let i = 0; i < order.length; i++) {
    const key = order[i]
    const n = BY_KEY[key]
    if (!n) continue
    attempted++
    const triedText = tried.length ? tried.slice(-80).map(function (x) { return "- " + x }).join("\n") : "(none yet)"
    const prompt = COMMON + "\n\n" + n.prompt + "\n\nPASS=" + pass + " (order position " + (i + 1) + "/" + order.length + "; order for this pass: " + order.join(" -> ") + ").\nItems already tried/off-limits beyond the static list:\n" + triedText + "\n\nWrite report <work-root>/" + REPORT_DIR + "/p" + pass + "-" + n.key + ".md and return structured object."
    let r = null
    try {
      r = await agent(prompt, { label: "p" + pass + "-" + n.key, phase: "Passes", schema: SCHEMA })
    } catch (e) { r = null }
    if (r) {
      results.push({ pass: pass, position: i + 1, nudger: r.nudger, did_work: r.did_work, new_actions: r.new_actions, report_path: r.report_path, report_sha256: r.report_sha256, evidence: r.evidence, caveats: r.caveats })
      if (r.did_work && r.new_actions && r.new_actions.length) {
        newCount++
        for (const a of r.new_actions) tried.push("[p" + pass + " " + n.key + "] " + a)
      }
    }
  }
  orders.push({ pass: pass, order: order, attempted: attempted, new_count: newCount })
  if (STOP_ON_DRY_PASS && attempted > 0 && newCount === 0) break
}
phase("Synthesis")
const synthPrompt = COMMON + "\n\nNUDGER=synthesis. Read results below and reports under <work-root>/" + REPORT_DIR + "/. Write <work-root>/" + REPORT_DIR + "/3PASS-SUMMARY.md: per-pass and per-nudger table (order position, did_work, new_actions, report sha), order-effect notes (did changing order surface different items?), all NEW actionable items, what was executed vs proposed, duplicate overlap count, and whether the last pass went dry. DOT-05 clean. Return structured object.\n\nResults JSON:\n" + JSON.stringify(results).slice(0, 14000) + "\n\nOrders JSON:\n" + JSON.stringify(orders).slice(0, 4000)
const synth = await agent(synthPrompt, { label: "synthesis", phase: "Synthesis", schema: SCHEMA })
return { name: WORKFLOW_NAME, config_sha256: CONFIG_SHA256, orders: orders, results: results, synthesis: synth }
