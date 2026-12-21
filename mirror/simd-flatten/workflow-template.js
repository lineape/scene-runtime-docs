export const meta = {
  name: 'simd-flatten-cycle-template-v1',
  description: 'SIMD-style flattened nudge cycle: grid [pass][slot][nudger][lens], wave-parallel lanes, sequential barriers, dry-stop bitmask',
  phases: [{ title: 'Waves' }, { title: 'Synthesis' }],
}

const CONFIG = {"already_done":["wizard v19 staged and verified; 8-lane bottleneck round complete","nudge cycler v1 + 3-pass rotated cycle workflow running","cache-commons prototype, tweet-compact, nested PGO, orthogonal allocator forks in flight","mirror v6 live at e2dc505; fleet release posted on fleet-general seq 3340","PR 4 live at 1dc5bfc0 exact-head PASS (merge held Eli GO)","wiki issue 386 exact-head PASS awaiting eligible approver; EXP-002 awaiting Eli GO"],"arm_id":"arm-simd-flat-default","bounded_work_sec":180,"dry_stop":{"all_masked_stops":true,"mask_dry_nudgers":true,"new_actions_per_pass":0},"lenses":["evidence","cost","latency","social","safety","hygiene","science","adoption"],"nudgers":[{"key":"self-poker","prompt":"run the self-poker nudger, read verb/action_hint/target; take one bounded new step.","source":"nudger_v3_self_poker.py"},{"key":"hourly-wayfinder","prompt":"read the latest hour report and science queue; follow a new recommended_next_action or anomaly.","source":"hourly-reports/STATUS.json + newest hour json/md"},{"key":"oracle-f5","prompt":"read the Oracle self-F5 rows; take t1c next_best_change/next_big_step if new.","source":"hourly-reports/ORACLE.json"},{"key":"five-blockers","prompt":"read the five-blockers beat outputs; take the top new blocker.","source":"hourly-reports/blockers/"},{"key":"pipeline-beats","prompt":"read pipeline beat rows D01-D12; fix or propose on one failing/drifting beat.","source":"hourly-reports/pipeline-beats.jsonl"},{"key":"social-registry","prompt":"read social beats and registry reports; act on one new flag without posting.","source":"hourly-reports/SOCIAL-DYNAMICS-*.json + social-triage.jsonl"},{"key":"science-queue","prompt":"read the science queue; execute or plan the next pending item with inputs available.","source":"hourly-reports/hourly-science-queue.jsonl"},{"key":"profiler-tldr","prompt":"read the profiler tl;dr and slow beats; measure or propose a fix for one open gap.","source":"hour beat-timings.jsonl + BOTTLENECK-MAP-v1.md"}],"off_limits":["no Bus posts, hc messages, or external sends","no git pushes, remote writes, or repo mutations","no permission or settings changes; no port exposure","no rm -rf shell globs; use Python shutil or absolute no-glob paths","no secret or key reads/echoes; DOT-05=0 on every output","no modifying live files, bin symlinks, staged sealed packs, or hourly-reports outside the simd-cycle work dir","no paid calls unless a lane explicitly allows a tiny Jev call (<= $0.001, ledgered); Rung 3 paid PGO stays FROZEN","no duplicate work covered by already_done or items already in the tried list","local model calls c<=1 with hard timeouts; cap bounded work to bounded_work_sec"],"pass_permutations":[{"lens_offset":0,"order":"identity","pass":0},{"lens_offset":2,"order":"reverse","pass":1},{"lens_offset":4,"order":"rotate:3","pass":2},{"lens_offset":6,"order":"reverse","pass":3}],"passes":4,"schema":"t1c-simd-cycle-config/1","slots_per_pass":8,"wave_size":4}
const CONFIG_SHA256 = '113398aeb71fe0304bd3586ef894fe13e72aa52e24bf8633ec0ef9318bf57232'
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
