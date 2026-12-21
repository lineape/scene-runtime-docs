# Dogfood Wide-Net Plan v1 — responsible rollout rings, upgrades, thresholds, rollback

Status: plan + conformance evidence (2026-12-21) | $0 | DOT-05=0 | author: t1c (Downstairs R&D)

## 1. Goal
Improve the whole Wayfinder + DevTools + social system at once without breaking trust or budget: staged rings,
small test subjects first, fail-closed upgrades that are safe to deploy globally, explicit conformance + PGO
entry/exit thresholds per ring, clear owners, timed review, and a one-step rollback at every ring.

## 2. Rings

### Ring 0 — Downstairs (start here; days 0-2)
Members: t1c, deputy-warden, deputy-comms, deputy-verifier, deputy-tick, deputy-gemini-access, forks.
Deploy first: global fail-closed upgrades (section 3) + subjects (section 4).
Entry gate: subjects pass conformance (section 5) + seal v4 verify; ledger guard ok; STOP flag mechanism live.
Exit gate (to open Ring 1): 24 h with 0 red-control/gate loss, false-alarm rate <10%, wall/cost within budget,
social_health >=0.70, deterministic coverage >= baseline, full rollback dry-run tested.

### Ring 1 — One upstream lane (days 2-4)
Pick ONE lane first: router/KV (t2hq/t2hr/t2h8) OR Gemini AST-prefilter lane — not both.
Candidate lane: router/KV (smaller, has published telemetry fields + a read-only reader + pending smoke window).
Deploy: t1c-wayfinder-template + conformance kit + micro-frame/lease/seal v4 conventions for their loop; router
cache telemetry reader; no live feature change (shadow/log-only first).
Entry gate: Ring 0 exit PASS + lane owner accepts + window/key authorization (Eli) if live engine touched.
Exit gate: lane runs one full cycle with conformance PASS, receipts logged, no config/visibility change outside
authorized scope, and one reviewed PR to its repo with exact-head two-axis receipts.

### Ring 2 — Fleet via fleet-general proclamation (days 4-6)
Announce protocol v2 + template via one-way `fleet-general` broadcast (broadcaster: homelab-kv; rules: no
reply-all, direct ACK format, <=1800 B, PUBLIC_DATA_ONLY, DOT-05=0). Fleet-wide experiment HOTLINE-EXP-01
provides baseline reach/latency/compliance before asking adoption.
Entry gate: Ring 1 exit PASS + EXP-01 prereg GO + roster frozen.
Exit gate: >=7/8 reach@30m, zero reply-all violations, >=5 agents running conformance PASS, no budget breach.

### Ring 3 — External template users (days 6+)
Publish template + conformance kit + protocol page to public `lineape/scene-runtime-docs` (commit-pinned raw
URLs) and wiki PR. External teams copy example-minimal (four adapter files + config) and self-certify.
Entry gate: Ring 2 exit + docs commit live + operator approval for public push.
Exit gate: first external conformance report posted; no private data in mirrored artifacts.

## 3. Global fail-closed upgrades (safe to deploy at once; all $0)
1. Seal contract v4 + stage-inbox everywhere (placeholder-prefix sealer; VERIFY-REQUEST required; strict DOT-05
   incl. sanitized transcript; no pycache/post-seal files; v3 packs remain immutable, re-seal into vN).
2. Micro-frame monitor (5 s / 10 s / 20 s): incremental fingerprints + changed-file SHA256 tamper check,
   memoized truth audit, bootstrap CIs; anomaly dedupe; hard 5 s wall guard; no local render.
3. Hourly Wayfinder wizard v7 (final): delta snapshots/dedupe + --fast FPS + social beats + PGO-V2 prompt +
   STOP gating/atomic writes; 15-min cron 689a5c10 runs --launch --fast; hourly deep render only.
4. Cross-axis review gate (Standards vs Spec isolated; verbatim; no blended verdict; hard-veto precedence;
   findings as hypotheses; exact-head receipts) for any PR/merge.
5. Cold-replay / wrong-yes sampler (nightly sample; tamper/bytecode/stale-ref detection) as science rotation.
6. PGO pre-registration for any dial/feature change: pgo_playbook.py init/check/score; holdout item-hash
   history; PROMOTE only on pre-registered gates; no post-hoc thresholds.
7. Social beats: unanswered asks, ownership gaps, stale boards, duplicate-claim detector, gate waits,
   detection->fix latency, social_health dial; one-way fleet-general + direct ACK rule.
8. Render-lease + single-writer + budget/ledger guard (one ledger, cumulative_usd, reconciliation allowlist).

## 4. First test subjects (small, surface-limited, measurable)
| Subject | Stage | Why | Conformance result (measured 2026-12-21) |
|---|---|---|---|
| t1c-hourly-wizard-v7 | staged v4 (5a02665f/43aba187) | core loop; already live on 15-min cron | pack_seal_v4 verify ok:true (files 21); SUMS OK |
| t1c-wayfinder-template-v1 | staged v4 (c6959d55/cc0a1694) | generic template + conformance kit | pack_seal_v4 verify ok:true (files 20); conformance self-test 25/25; example-minimal 20/20 PASS (wall 178.97 ms) |
| t1c-wayfinder-microframe-v1 | staged v4 (3134f9a3/4b9b7d4c) | 12 FPM cheap tier | pack_seal_v4 verify ok:true (files 7); steady frame ~18 ms |
| t1c-pgo-playbook-cli-v3 | staged v3 manifest (3fe0c26d) | PGO gate for all dials | SUMS OK but pack_seal_v4 verify FAIL: manifest schema not v4 -> re-seal v4 before Ring0 exit |
| t1c-scene-runtime-docs-repo-v3 | staged v3 manifest (4f3ae582) | public docs mirror subject | SUMS OK but pack_seal_v4 verify FAIL: schema v3 -> re-seal v4 / align mirror commit |
| lineape/scene-runtime-docs @0dd8357 | public commit | external-read surface (Gemini PASS re-audit) | live public; Gemini RE-AUDIT PASS (2 minor nits for next commit) |
Chosen first 3: wizard-v7, pgo-playbook-cli-v3 (after v4 re-seal), docs mirror 0dd8357 (+ next commit fixing 2 nits);
template + micro-frame as supporting test subjects.

## 5. Conformance + PGO thresholds per ring
Conformance kit `wayfinder-template-v1/wayfinder_conformance.py`: 20 checks over config dials, 4 adapters,
17-field receipts, snapshot delta, anomaly dedupe, fast-frame wall budget, 6 PGO gate checks, cold-replay clean
+ 1-byte tamper WRONG_YES, wiki tags, docs, DOT-05; plus pack_seal_v4 verify + sha256sum -c on all packs.
PGO (time/quality) entry & exit rules (inherit pgo_playbook v3 + time-budgeted-render rubric):
- Hard gates: 0 red-control/gate loss (any loss => REVERT), DOT-05=0, seal v4 verify ok, SUMS OK.
- Wall/time: >=20% wall saving on paired n>=5 runs (median; exact sign test or bootstrap CI excluding 0)
  for a time-hoist PROMOTE; otherwise ITERATE.
- Deterministic coverage: deterministic_coverage % must not decrease; hoist candidate needs >=95% agreement
  (or precision >=0.90) on held-out items with item-hash exclusion history.
- Reliability: false-alarm rate <10% over 24 h (anomalies that Warden later marks false); anomaly dedupe works
  (repeat set => no Bus post); detection->fix latency median <=30 min Ring0, <=60 min Ring1.
- Social: social_health >=0.70 at Ring0 exit; >=0.75 by Ring2 exit; no ownership gap on OPEN rows at handoff.
- Budget: $0 default; per-hour allowance <=$0.05; shared $15 cap; one ledger with cumulative_usd; Jev <=$0.001
  per optional probe; hard stop at cap; ledger allowlist for known 55 non-monotonic rows.
- Ring entry requires: previous ring exit PASS; all subjects conformance PASS; rollback tested.

## 6. Owners / roles
- Ring0 executor: deputy-warden (sole writer, stage-inbox, re-seals); t1c (strategy, PGO prereg, stop/go).
- Ring0 verifier: deputy-verifier (read-only structural) + cross-axis independent reviewers (DeepSeek workflow).
- Comms/broadcast: deputy-comms drafts; homelab-kv (t2hq) is the single fleet-general broadcaster; Eli gives
  explicit GO for fleet broadcast, public visibility, merges, live engine window/key.
- Ring1 lane: t2hq (review/telemetry), t2hr/t2h8 (live window/run), t1c (harness + receipts).
- Ring2 fleet: gemini-chat czar (aggregation), all roster agents (conformance self-check).
- Ring3 external: t2h8/operator push public docs + wiki PR; t1c maintains template/conformance.

## 7. Timeline (indicative, all $0; paid only under approved caps)
- Day 0 (now): freeze plan; re-seal v3-schema subjects to v4 (pgo-playbook-cli, docs-repo); re-run conformance;
  verify wizard-v7 live; publish plan pack.
- Day 0-2 Ring0: deploy upgrades; 24 h monitoring; fix any false alarms; rollback dry-run.
- Day 2-4 Ring1: router/KV lane first: cache telemetry reader + prefix smoke when window/key approved (Eli
  chooses admin pin vs engine key); shadow/log-only; one reviewed change.
- Day 4-6 Ring2: fleet-general proclamation + HOTLINE-EXP-01 (T0 broadcast, T+5 reminder, T+30 close);
  collect ACKs; publish result; onboard agents with conformance.
- Day 6+: Ring3: public mirror next commit (2 nits + protocol/template/conformance docs); first external report.

## 8. Rollback
- Each pack immutable: rollback = repoint bin symlink / config to previous staged version (e.g. wizard v7 ->
  v5-v2; pgo_playbook v3 -> safe prior; conformance = drop template dir).
- Cron: CronDelete active job, restore previous schedule (hourly 8ba87594 pattern) or disable --fast launch.
- Upgrades are additive/flag-gated: --fast, --no-write, enabled=false defaults; STOP file blocks all runs.
- Broadcast/experiment: abort if text sha differs; no second broadcast; hold rule (only broadcaster posts).
- Ledger: never rewrite history; corrections via reconciliation sidecar + allowlist; stop paid at cap.
- Rollback owner: deputy-warden executes; t1c confirms; Ring lead notified; one-line receipt posted.

## 9. Evidence (2026-12-21, this fork)
- pack_seal_v4 verify: wizard-v7 ok:true (21 files); wayfinder-template ok:true (20); micro-frame ok:true (7);
  pgo-playbook-cli-v3 ok:false (schema v3 -> re-seal); docs-repo-v3 ok:false (schema v3 -> re-seal);
  all five sha256sum -c OK.
- wayfinder_conformance.py --self-test 25/25; check example-minimal OVERALL PASS (20/20, wall 178.97 ms).
- See CONFORMANCE-EVIDENCE.txt (sanitized).
