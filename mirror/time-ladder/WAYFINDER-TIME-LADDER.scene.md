# Scene: wayfinder-time-ladder-plan

Target: python/1 | Privacy: public | Budget: $0.00
Entry: prewarm_caches
Waiver: python3 | static planning scene for the refactored Hourly Wayfinder time ladder; no model, network or paid calls in this scene; run commands are declarative placeholder prints
Axioms: dot05_clean=true, max_convergence_rounds=3, unknown_fails_closed=true, tiers=5, frame_5s_cap_sec=5, frame_10s_cap_sec=10, frame_20s_cap_sec=20, hourly_renders_max=1, fast_frames_no_local_render=true, deterministic_authority=true
Outputs: prewarm_ok, prewarm_gate_ok, frame5_ok, frame5_gate_ok, frame10_ok, frame10_gate_ok, frame20_ok, frame20_gate_ok, fast_ok, fast_gate_ok, deep_ok, deep_gate_ok, refactor_ok, refactor_gate_ok, order_ok, order_gate_ok, stats_ok, stats_gate_ok, out.result

Wayfinder time-ladder plan (monolith): the refactored Hourly Wayfinder as one scene spanning five
time budgets plus the refactors that move work up-bucket. Tiers: T1 5 s frame (12 frames/min,
deterministic incremental fingerprint delta + rules + optional single Jev call, never a local
render); T2 10 s frame (6/min, adds rotating micro-science: 1 D1 item + 1 Jev anchor per frame
and pure-stdlib bootstrap/MC CIs); T3 20 s frame (3/min, adds slot-fill half-render: deterministic
template plus at most 128 model tokens, or a Jev closed-enum choice); T4 15-min fast pass (full
lite scan, nudger, science slice, social beats, snapshot delta, anomaly-set dedupe, render only
on delta or hour slot); T5 hourly deep pass (one full render 4096-8192 tokens with prompt
pruning, cold-replay sample, failure injection, ledger/receipt reconciliation, hour report).
The expensive part of a pass is completion tokens through local:bulk (21 s at 1536 tokens, 38-65 s
at 4096, 64-68 s at 8192, 60-90 tok/s); Jev is ~260 ms and $0.00001 per question; scans, hashing
and subprocess beats are sub-2 s combined. Refactors: fingerprint everything and verify only what
changed; in-process imports instead of subprocesses; rotating 1-item micro-science; deterministic
template plus <=128-token slot-fill; changed-file-only SHA256 verify; MC bootstrap CIs in L0.
Pragmatic order: P0 incremental fingerprints, 5 s micro-frame CLI and changed-file hash verify;
P1 in-process imports and rotating micro-science with MC CIs; P2 slot-fill half-render and Jev
closed-enum choice; P3 full render prompt pruning, prefix stability and router-cache telemetry.
Every gate fails closed: any gate failure blocks the frame; no external push or send; $0 local-first
with the hourly $0.05 paid allowance unchanged.

## Beat: prewarm_caches (deterministic)
Load and cache everything a 5-20 s frame needs so frames do no cold work: memoized last snapshot
(hashes plus inbox and ledger byte offsets), cached pid and loopback port map (refreshed every
60 s by the fast pass), last full-scan results and directory listing fingerprints, cached ledger
tail, deterministic rule tables, SUPERSEDED-PACKS whitelist and ledger allowlist, Jev anchor
baselines from the last hour, D1 held-out sample rotation table, trimmed render template with
prompt-token budget, and the resolved model and endpoint config. Prewarm must complete before
any frame emits a delta; record cache ages so stale caches are visible.
- Run: python3 -O -c "print('prewarm-ok')"
- Emits: prewarm_ok
- MaxUsd: $0.00
- Next -> gate_prewarm

## Gate: gate_prewarm (deterministic, fail-closed)
Require snapshot, offsets, whitelist, allowlist, rule tables and render template present with
recorded age; STOP flag absent; render lease free or known holder; ledger reconciliation sidecar
readable; DOT-05 clean on generated frame text. Red-control deny on missing cache, stale offset
beyond one frame interval, STOP present, or unreadable ledger sidecar; artifact
prewarm.check.json.
- Requires: prewarm_ok
- Emits: prewarm_gate_ok
- Check: prewarm_ok
- Pass -> t1_5s_frame
- Fail -> blocked

## Beat: t1_5s_frame (deterministic)
T1 5 s frame (12 frames per minute): no local render, no full scan, no subprocess spawn. Compute
incremental fingerprints (os.scandir name+mtime+size hash over vibe-builds, upstream-bundles,
stage-inbox dirs; mtime/size/sha of T19-STATE, inbox tail from offset, BLOCKER-BOARD, hourly
latest; os.kill pid probes plus four loopback connects; changed files only) and compare to the
memoized snapshot: emit no_delta heartbeat or a typed delta. On delta run deterministic anomaly
rules and optional ONE Jev call (1-4 questions, ~260 ms, $0.00001 per question, cap $0.00004)
for classification; never a generative model call. Append one line to hourly-reports/
micro-frames.jsonl and hold a hard 5 s wall guard; steady frame is 50-200 ms.
- Run: python3 -O -c "print('frame5-ok')"
- Emits: frame5_ok
- MaxUsd: $0.00
- Next -> gate_5s

## Gate: gate_5s (deterministic, fail-closed)
Require wall_ms under 5000, local render calls 0, subprocess spawns 0, paid spend at most $0.00004
and ledger row if spent, delta or no_delta explicitly labelled, and DOT-05 clean on the frame
line. Red-control deny on any render call, subprocess spawn, spend above cap, wall over 5 s or
unlabelled delta; artifact frame5.check.json.
- Requires: frame5_ok
- Emits: frame5_gate_ok
- Check: frame5_ok
- Pass -> t2_10s_frame
- Fail -> blocked

## Beat: t2_10s_frame (deterministic)
T2 10 s frame (6 frames per minute): adds rotating micro-science to the 5 s core. Each frame
scores ONE D1 held-out item (strict single question, canonical dict schema, 134-500 ms) and ONE
Jev anchor or reverse-polarity twin (~260 ms), rotating by frame index so coverage reaches 6-12
items per minute instead of 8 per 15 min. Maintain rolling accuracy, Brier and band counts over
the cached sample array and compute pure-stdlib bootstrap or Monte Carlo confidence intervals
in-process (thousands of resamples, milliseconds). No local render; no full scan; no cold replay.
- Run: python3 -O -c "print('frame10-ok')"
- Emits: frame10_ok
- MaxUsd: $0.00
- Next -> gate_10s

## Gate: gate_10s (deterministic, fail-closed)
Require wall_ms under 10000, exactly one D1 question per request, at most one Jev call and
$0.00004 paid cap with ledger row, sample history appended with item hash so no item repeats
inside its exclusion window, CI method recorded, and no local render. Red-control deny on
batched D1 payload, repeated item hash, unlabelled point estimate presented as CI, or render
call; artifact frame10.check.json.
- Requires: frame10_ok
- Emits: frame10_gate_ok
- Check: frame10_ok
- Pass -> t3_20s_frame
- Fail -> blocked

## Beat: t3_20s_frame (deterministic)
T3 20 s frame (3 frames per minute): adds one synthesis-bearing step within budget, either a
slot-fill half-render (deterministic template computes all structured fields; local:bulk
generates at most 128 tokens for the human summary or next-action line, ~2-4 s at 60-90 tok/s,
composited into a validated 17-field receipt) or a Jev closed-enum choice (~260 ms) for top
anomaly or next action. Triggered only on delta. Strip the full 64 s scene render and cold
replay from this tier; on finish_reason length emit fail-closed REVERT, never a partial receipt.
- Run: python3 -O -c "print('frame20-ok')"
- Emits: frame20_ok
- MaxUsd: $0.00
- Next -> gate_20s

## Gate: gate_20s (deterministic, fail-closed)
Require wall_ms under 20000, model tokens generated at most 128, finish_reason stop for any
accepted output else REVERT, all 17 receipt fields present, deterministic fields computed not
generated, local:bulk acquired under render lease, cost_usd 0.0. Red-control deny on truncated
output promoted, generated structured fields, receipt field missing, or lease bypass; artifact
frame20.check.json.
- Requires: frame20_ok
- Emits: frame20_gate_ok
- Check: frame20_ok
- Pass -> t4_15min_fast
- Fail -> blocked

## Beat: t4_15min_fast (deterministic)
T4 15-min fast pass (current live cron 7,22,37,52 --launch --fast): full lite fleet scan, nudger
verdict, one science slice, social beats, snapshot delta and anomaly-set-hash dedupe, in-process
imports of pgo_playbook check and stage-inbox scanning (subprocess only on new-pack delta). One
$0 render happens only on delta or the hourly slot per render-policy auto (cap one per hour).
Strips full deep verification and the mandatory render on no-delta passes; keeps coverage of
packs, git mirrors, followers and science that the micro-frames do not scan.
- Run: python3 -O -c "print('fast-ok')"
- Emits: fast_ok
- MaxUsd: $0.00
- Next -> gate_fast

## Gate: gate_fast (deterministic, fail-closed)
Require wall_ms under fast wall budget 60 s or standard 150 s, render count at most one per hour,
anomaly_set_hash dedupe applied or overridden explicitly, science item labelled measured or
projected, DOT-05 0 and paid spend at most $0.05 per hour with ledger rows. Red-control deny on
duplicate Bus anomaly post, over-cap spend, missing snapshot delta or unlabelled science claim;
artifact fast.check.json.
- Requires: fast_ok
- Emits: fast_gate_ok
- Check: fast_ok
- Pass -> t5_hourly_deep
- Fail -> blocked

## Beat: t5_hourly_deep (deterministic)
T5 hourly deep pass: the full Hourly Wayfinder hour report. ONE full render of the hour prompt
(4096-8192 tokens, 38-68 s, render lease, prompt-pruning DROP_POINTERS -27.5 percent tokens,
stable prefix for the router cache when calls route there), cold-replay sample of sealed packs,
failure-injection gate test, ledger and frozen-hash reconciliation, weekly digest and hour
report pointer plus one recommendation. This is the only tier allowed to spend 20-90 s of local
bulk render; everything slower or flaky (cold replay, large completions, 502 retries) lives here.
- Run: python3 -O -c "print('deep-ok')"
- Emits: deep_ok
- MaxUsd: $0.05
- Next -> gate_deep

## Gate: gate_deep (deterministic, fail-closed)
Require 17-field render receipt with finish_reason and verdict, DOT-05 0 on report, paid spend
within $0.05 hourly allowance and single ledger with cumulative_usd, render count one, cold-replay
sample executed or explicitly deferred with renderer-busy reason, no external push or send.
Red-control deny on missing receipt, over-cap spend, unlabelled projection, or any push; artifact
deep.check.json.
- Requires: deep_ok
- Emits: deep_gate_ok
- Check: deep_ok
- Pass -> refactor_moves
- Fail -> blocked

## Beat: refactor_moves (deterministic)
Enumerate the refactors that move work up-bucket and their nuance recovery: incremental
fingerprints give full coverage at 5 s; in-process imports remove 50-100 ms spawns; rotating 1
D1 item plus 1 Jev anchor per frame turns 8 items per 15 min into 12 per minute; the slot-fill
half-render or Jev closed-enum moves synthesis from hourly to 20 s; changed-file-only SHA256
verify detects tamper in milliseconds; MC bootstrap CIs replace point estimates at zero wall
cost. Each move keeps deterministic authority and a PROMOTE gate (agreement >=0.95 or precision
>=0.90 held-out, 0 gate loss, >=20 percent wall saving) with rollback equal drop the variant.
- Run: python3 -O -c "print('refactor-ok')"
- Emits: refactor_ok
- MaxUsd: $0.00
- Next -> gate_refactor

## Gate: gate_refactor (deterministic, fail-closed)
Require every refactor move has tier, prewarm requirement, nuance recovered, measured or
projected label, PROMOTE threshold and rollback; unknown state fails closed. Red-control deny on
a move without pre-registration, without rollback, or claiming deterministic authority for a
model judgment; artifact refactor.check.json.
- Requires: refactor_ok
- Emits: refactor_gate_ok
- Check: refactor_ok
- Pass -> pragmatic_order
- Fail -> blocked

## Beat: pragmatic_order (deterministic)
Pragmatic implementation order, most pragmatic first: P0 incremental directory and file
fingerprints, the 5 s micro-frame CLI (once/loop interval 5-10-20) and changed-file hash verify;
P1 in-process imports for pgo_playbook and stage_inbox plus rotating micro-science with MC CIs;
P2 slot-fill half-render and Jev closed-enum choice; P3 render prompt pruning, stable prefix and
router-cache tracking beat. Owners: Downstairs forks build and seal each item under contract v4;
Warden verifies and stages; t1c wires cron and social beats; upstream owners supply router logs
and node window. Each milestone ships a sealed v4 pack, self-test and one measured hourly report
before the next begins.
- Run: python3 -O -c "print('order-ok')"
- Emits: order_ok
- MaxUsd: $0.00
- Next -> gate_order

## Gate: gate_order (deterministic, fail-closed)
Require ordered milestones each with owner, artifact, acceptance measurement and dependency;
no milestone requires paid spend beyond the $0.05 hourly allowance or an external push; every
milestone has a fallback to the prior tier. Red-control deny on unordered plan, missing owner,
missing acceptance test or unbounded spend; artifact order.check.json.
- Requires: order_ok
- Emits: order_gate_ok
- Check: order_ok
- Pass -> stats_mc_notes
- Fail -> blocked

## Beat: stats_mc_notes (deterministic)
Record where extrapolation, statistical means and Monte Carlo are used per tier. Extrapolation:
cold-vs-warm time_saved_ms_cold_estimate static model, PGO dials estimated, D1 drift from a
rotating 8-14 item sample, Jev calibration from 6 anchors, cost averages $0.00001 per Jev
question and $0.000034 per DeepSeek item, wall-budget sizing 60 s fast and 150 s standard.
Statistical means: latency mean median p95, accuracy Brier AUC, band rates; paired exact sign or
Wilcoxon or bootstrap CI plus minimum detectable effect and multiple-arm correction for any n>=5
dial claim; holdout item-hash exclusion. Monte Carlo: not in the live loop today except synthetic
mocks; add pure-stdlib MC bootstrap over cached Track-C 32 arrays for accuracy and Brier CIs,
MC frame-time distributions over input sizes, and MC budget projection against the $15 cap, all
L0 in-process at thousands of resamples per second and pre-registered.
- Run: python3 -O -c "print('stats-ok')"
- Emits: stats_ok
- MaxUsd: $0.00
- Next -> gate_stats

## Gate: gate_stats (deterministic, fail-closed)
Require each tier has extrapolation, statistical and MC notes; point estimates are labelled
point estimates; every MC or CI claim carries its seed, n and resample count; no CI is reported
from n=1. Red-control deny on unlabelled extrapolation, CI without seed or n, or a claim
computed outside a pre-registered gate; artifact stats.check.json.
- Requires: stats_ok
- Emits: stats_gate_ok
- Check: stats_ok
- Pass -> done
- Fail -> blocked

## Handoff: done (done)
Time-ladder plan complete: five tiers specified with what runs, what is stripped, prewarmed
caches, nuance lost and refactors moving work up-bucket, pragmatic order P0-P3 with owners and
acceptance, and statistics/extrapolation/MC notes; all gates passed at $0 with deterministic
authority intact. Re-run this scene whenever tier budgets change; reference implementation
details live in TIME-LADDER-TIERS.md, REFACTORS-UPBUCKET.md, PRAGMATIC-ORDER.md and
STATS-EXTRAPOLATION-MC.md beside this scene.
- Requires: stats_gate_ok
- Emits: out.result

## Handoff: blocked (blocked)
Stop on any failed gate or unknown state: record the failing gate, reason and spent amount; no
state change applied, rollback equals no tier change; repair the input and rerun from the failing
beat.
- Requires: prewarm_ok
- Emits: out.result
