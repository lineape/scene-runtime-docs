export const meta = {
  name: 'nudge-cycler-template-v1',
  description: 'Reusable Nudge Cycler workflow template: cycle ordered nudgers with off-limits propagation, per-action PGO prereg, receipts, dry-stop, weekly meta-PGO',
  phases: [{ title: 'Prepare' }, { title: 'Cycle' }, { title: 'MetaPGO' }],
}

const CONFIG_PATH = '<home>/provider-work/vibe-builds-20261221/t1c-nudge-cycler-v1/nudge-cycler.config.json'
const RECEIPTS_PATH = '<home>/provider-work/t1c-forks/nudge-cycle/cycle-receipts.jsonl'
const WORKDIR_HINT = '<home>/provider-work/t1c-forks/nudge-cycle'
const REPO_ROOT = '<home>/provider-work'

const CONFIG = {
  arm_id: 'arm-order-default',
  schema: 'nudge-cycler-config/1',
  bounded_work_sec: 240,
  max_cycles: 3,
  dry_stop: { new_actions_per_full_cycle: 0, consecutive_dry_cycles: 1 },
  off_limits: [
    'no Bus posts, hc messages or external sends',
    'no git pushes, remote writes or repo mutations',
    'no permission or settings changes; no ports',
    'no rm -rf shell globs; use Python shutil or absolute no-glob paths',
    'no secret/key reads or echoes; DOT-05=0 on every output',
    'no modifying live files, bin symlinks, staged sealed packs, or hourly-reports outside the nudge-cycle work dir',
    'no paid calls unless a lane explicitly allows a tiny Jev call (<= $0.001, ledgered); Rung 3 paid PGO stays FROZEN',
    'no duplicate work already covered by the already_done list or items already tried in this run',
    'local model calls c<=1 with hard timeouts; cap bounded work to bounded_work_sec',
  ],
  already_done: [
    'wizard v18 live (2cdcf084)',
    'paid-package PGO-1 prompt A/B and PGO-2 render prompt/cap right-sizing completed',
    '8-lane bottleneck-fix workflow (PGO A/B/C, gate autopilot, relay probe, oracle push, attention churn, paid meter)',
    'mirror v6 e2dc505 push pending operator',
    'PR #4 1c0c206 push pending operator',
    'wiki #386 77133ef1 merge blocked by auto-mode classifier',
    'research-envelope/1 live; web-search-cache answer posted',
    'hotline EXP-01 ITERATE result + template v3',
    'social-PGO v4, template v3, registry spec v3, metadata lint',
    'waiting on external inputs: Sprint-100 zips, search_archive RAG access, hotline-exp-002 GO',
  ],
  nudgers: [
    { key: 'self-poker', title: 'Self-poker nudger', probe: 'python3 -O <home>/provider-work/bin/nudger_v3_self_poker.py', tier: 'micro' },
    { key: 'hourly-wayfinder', title: 'Hourly Wayfinder check-in', probe: 'read <home>/provider-work/hourly-reports/STATUS.json + newest hour-*.json/.md', tier: 'hourly' },
    { key: 'oracle-f5', title: 'Oracle self-F5', probe: 'python3 -B -O <home>/provider-work/bin/oracle.py --all --write --json', tier: 'fast' },
    { key: 'five-blockers', title: 'Five-blockers beat', probe: 'read <home>/provider-work/hourly-reports/blockers/ (t1c-ask.json, t1c-answer.json, local-cache.json)', tier: 'fast' },
    { key: 'pipeline-beats', title: 'Pipeline beats D01-D12', probe: 'python3 -O <home>/provider-work/bin/hourly_pipeline_beats.py run', tier: 'fast' },
    { key: 'social-registry', title: 'Social beats + registry flags', probe: 'read <home>/provider-work/hourly-reports/SOCIAL-DYNAMICS-*.json + social-triage.jsonl + bus-outbound.jsonl', tier: 'fast' },
    { key: 'science-queue', title: 'Science queue', probe: 'read <home>/provider-work/hourly-reports/hourly-science-queue.jsonl + jev-results.jsonl', tier: 'hourly' },
    { key: 'profiler-tldr', title: 'Profiler tl;dr', probe: 'read newest hour-*.json receipt.profiler/tl_dr + beat-timings.jsonl + BOTTLENECK-MAP-v1.md', tier: 'micro' },
  ],
  order: ['self-poker', 'hourly-wayfinder', 'oracle-f5', 'five-blockers', 'pipeline-beats', 'social-registry', 'science-queue', 'profiler-tldr'],
  meta_pgo: {
    min_cycles_per_arm: 5,
    metrics: ['new_actions_per_cycle', 'executed_verified_pct', 'duplicate_offlimits_hit_rate', 'wall_per_cycle_ms', 'dry_cycle_index'],
    arms: [
      { id: 'arm-order-default', order: ['self-poker', 'hourly-wayfinder', 'oracle-f5', 'five-blockers', 'pipeline-beats', 'social-registry', 'science-queue', 'profiler-tldr'] },
      { id: 'arm-order-yield-first', order: ['oracle-f5', 'self-poker', 'science-queue', 'five-blockers', 'social-registry', 'pipeline-beats', 'profiler-tldr', 'hourly-wayfinder'] },
    ],
    drop_zero_yield_after_cycles: 3,
    promote_top_n: 2,
  },
}

const OFF_LIMITS_TEXT = CONFIG.off_limits.map((x, i) => (i + 1) + '. ' + x).join('\n')
const ALREADY_DONE_TEXT = CONFIG.already_done.map(x => '- ' + x).join('\n')

const COMMON = [
  'You are a nudger-worker in the Nudge Cycler (t1c, Downstairs R&D, homelab sandbox; work root <home>/provider-work; staged packs <work-root>/context/upstairs-bundles).',
  'NUDGER CYCLER CONTRACT: you get one nudger source, the shared off-limits list and the already-done list; run the probe read-only, pick the single highest-leverage NEW actionable item not covered by off-limits or already done, and do a bounded piece of concrete work (<= ' + CONFIG.bounded_work_sec + ' s): write a draft patch, verification, measurement, analysis or proposal ONLY under ' + WORKDIR_HINT + '/<slug>/ and report <home>/provider-work/t1c-forks/nudge-cycle/<slug>.md. No live file, bin symlink, staged sealed pack, hourly report, repo or Bus state may be mutated.',
  'OFF-LIMITS LIST (must never be violated):\n' + OFF_LIMITS_TEXT,
  'ALREADY DONE / IN FLIGHT (do not redo):\n' + ALREADY_DONE_TEXT,
  'PER-ACTION PGO HOOK: if the new item you choose is an experiment (any A/B comparison, threshold/policy/dial change whose claim depends on measured outcomes), emit a pgo_playbook-compatible prereg BEFORE work via: python3 -B -O -W error ' + CONFIG_PATH.replace('nudge-cycler.config.json', 'nudge_cycler.py') + ' prereg --action "<action>" --slug pgo-<slug> --out ' + WORKDIR_HINT + '/prereg-<slug>.json . It writes schema t1c-pgo-preregistration/1 with claim/arms(baseline,treatment,control)/primary metric/thresholds/verdict rules/budget cap (within $0.01)/frozen holdout/referee. Record prereg_emitted=1 and prereg_sha256; if the item is not an experiment record prereg_emitted=0 with notes "not_experiment".',
  'RECEIPT: your return object is one receipt row: cycle, nudger, arm_id, config_sha256 (from Prepare), new_actions (0 or 1), executed (0 or 1), verified (0 or 1), offlimits_hits (0 or 1 if a candidate was rejected as duplicate/off-limits), wall_ms, prereg_emitted, prereg_sha256, verdict (EXECUTED_VERIFIED | EXECUTED_UNVERIFIED | PROPOSED_ONLY | ZERO_YIELD), report_path, report_sha256, notes. DOT-05=0 on every output; never echo secrets or private paths.',
].join('\n')

const PREP_SCHEMA = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' },
    arm_id: { type: 'string' },
    config_sha256: { type: 'string' },
    order: { type: 'array', items: { type: 'string' } },
    notes: { type: 'string' },
  },
  required: ['ok', 'arm_id', 'config_sha256', 'order', 'notes'],
}

const NUDGER_SCHEMA = {
  type: 'object',
  properties: {
    cycle: { type: 'integer' },
    nudger: { type: 'string' },
    arm_id: { type: 'string' },
    config_sha256: { type: 'string' },
    did_work: { type: 'boolean' },
    new_actions: { type: 'integer' },
    executed: { type: 'integer' },
    verified: { type: 'integer' },
    offlimits_hits: { type: 'integer' },
    wall_ms: { type: 'integer' },
    prereg_emitted: { type: 'integer' },
    prereg_sha256: { type: 'string' },
    verdict: { type: 'string' },
    report_path: { type: 'string' },
    report_sha256: { type: 'string' },
    new_item: { type: 'string' },
    tried: { type: 'array', items: { type: 'string' } },
    notes: { type: 'string' },
  },
  required: ['cycle', 'nudger', 'arm_id', 'config_sha256', 'did_work', 'new_actions', 'executed', 'verified', 'offlimits_hits', 'wall_ms', 'prereg_emitted', 'prereg_sha256', 'verdict', 'report_path', 'report_sha256', 'new_item', 'tried', 'notes'],
}

const SYNTH_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string' },
    promoted_arm: { type: 'string' },
    dry_cycle_index: { type: 'integer' },
    drop_zero_yield: { type: 'array', items: { type: 'string' } },
    promote_top: { type: 'array', items: { type: 'string' } },
    summary_path: { type: 'string' },
    summary_sha256: { type: 'string' },
    notes: { type: 'string' },
  },
  required: ['verdict', 'promoted_arm', 'dry_cycle_index', 'drop_zero_yield', 'promote_top', 'summary_path', 'summary_sha256', 'notes'],
}

phase('Prepare')
const prep = await agent(
  'Nudge Cycler PREP. Run: python3 -B -O -W error ' + REPO_ROOT + '/bin/nudge_cycler.py validate-config --config ' + CONFIG_PATH + ' ; and python3 -B -O -W error ' + REPO_ROOT + '/bin/nudge_cycler.py plan --config ' + CONFIG_PATH + ' . Create work dir ' + WORKDIR_HINT + ' if absent. Return ok, arm_id, config_sha256, order, notes. Dot-05 clean. Do not run paid calls or post anything.',
  { label: 'prepare', phase: 'Prepare', schema: PREP_SCHEMA }
)
const armId = prep && prep.ok ? prep.arm_id : CONFIG.arm_id
const configSha = prep && prep.ok ? prep.config_sha256 : 'unknown'
const order = prep && prep.ok && prep.order && prep.order.length ? prep.order : CONFIG.order

const receipts = []
const tried = []
let dryCycle = null
let dryCycleIndex = -1

phase('Cycle')
outer:
for (let cycle = 1; cycle <= CONFIG.max_cycles; cycle++) {
  let cycleNewActions = 0
  for (let i = 0; i < order.length; i++) {
    const key = order[i]
    const nd = CONFIG.nudgers.find(n => n.key === key) || { key, title: key, probe: 'read latest state', tier: 'fast' }
    let r
    try {
      r = await agent(
        COMMON + '\n\nCYCLE=' + cycle + ' NUDGER_INDEX=' + i + ' NUDGER_KEY=' + nd.key + ' NUDGER_TITLE=' + nd.title + ' PROBE=' + nd.probe + ' TIER=' + nd.tier + ' ARM_ID=' + armId + ' CONFIG_SHA256=' + configSha + '\n\nItems already tried in this run (treat as off-limits duplicates):\n' + (tried.length ? tried.map(x => '- ' + x).join('\n') : '(none yet)') + '\n\nWrite report to ' + WORKDIR_HINT + '/c' + cycle + '-' + nd.key + '.md and return the receipt row object.',
        { label: 'c' + cycle + '-' + nd.key, phase: 'Cycle', schema: NUDGER_SCHEMA }
      )
    } catch (e) {
      r = {
        cycle, nudger: nd.key, arm_id: armId, config_sha256: configSha, did_work: false,
        new_actions: 0, executed: 0, verified: 0, offlimits_hits: 0, wall_ms: 0,
        prereg_emitted: 0, prereg_sha256: '', verdict: 'ZERO_YIELD', report_path: '',
        report_sha256: '', new_item: '', tried: [], notes: 'agent_error',
      }
    }
    if (!r) continue
    receipts.push(r)
    cycleNewActions += Math.max(0, r.new_actions || 0)
    if (r.tried && r.tried.length) tried.push(...r.tried)
    if (r.new_item && r.new_item.trim()) tried.push('[' + nd.key + ' c' + cycle + '] ' + r.new_item.trim())
  }
  if (cycleNewActions <= CONFIG.dry_stop.new_actions_per_full_cycle) {
    dryCycle = cycle
    dryCycleIndex = cycle
    break outer
  }
}

phase('MetaPGO')
const synth = await agent(
  COMMON + '\n\nYou are the Nudge Cycler SYNTHESIS + META-PGO agent. Write all receipt rows to ' + RECEIPTS_PATH + ' (JSONL, one row per entry; fill missing cycle/nudger/arm_id/config_sha256). Then run: python3 -B -O -W error ' + REPO_ROOT + '/bin/nudge_cycler.py meta-pgo --arm ' + armId + '=' + RECEIPTS_PATH + ' [--arm <other-arm>=<other-receipts.jsonl> if a second config arm receipts file exists at ' + WORKDIR_HINT + '/cycle-receipts-*.jsonl] --out ' + WORKDIR_HINT + '/meta-pgo.json . Meta-PGO compares cycler config arms (nudger set/order, bounded_work_sec, off-limits propagation, dry-stop threshold) with metrics new_actions_per_cycle, executed_verified_pct, duplicate_offlimits_hit_rate, wall_per_cycle_ms, dry_cycle_index; verdict PROMOTE_<arm> / ITERATE / INSUFFICIENT; recommend zero-yield nudgers to drop and top productive nudgers to promote. Write ' + WORKDIR_HINT + '/CYCLE-SUMMARY.md (cycle table, new items, executed/verified vs proposed, dry cycle index or max-cycles stop, per-nudger yield, meta-PGO verdict and drop/promote recommendations). Return structured object. DOT-05 clean, no commits, no paid calls.',
  { label: 'synthesis-metapgo', phase: 'MetaPGO', schema: SYNTH_SCHEMA }
)

return { arm_id: armId, config_sha256: configSha, cycles_run: dryCycleIndex >= 0 ? dryCycleIndex : CONFIG.max_cycles, dry_cycle_index: dryCycleIndex, receipts, synthesis: synth }
