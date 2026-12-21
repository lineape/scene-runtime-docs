# Milestone digest rollup — public mirror v4 -> v5 -> v6 -> v7 (commit-pinned)

Status: measured (cut from recorded local runs and reviews on 2026-12-21; single-host, mostly n=1 or one
session; see caveats). Cost: $0 local unless noted. Sanitized public-safe only.

## v4 (live at commit 0dd8357...)
- First public docs mirror: flywheel framing + attackable claims C1-C9, agent interaction protocol,
  scene_runtime stdlib proposal, paid-panel results, time-budgeted render, PGO playbooks v2, honest negative
  KV-bootloader A/B/C pilot (n=3; A 0.0, B 0.667, C 1.0; REVERT/NULL), digest index.

## v5 (staged at d9abee09..., pending operator push at cut time)
- Hourly Wayfinder protocol v2 + time ladder (5 s micro / 10 s / 20 s / 15-min fast / hourly deep).
- Micro-frame 12 FPM heartbeat: steady ~18 ms (cold start 299-322 ms).
- Time-PGO (local loopback + Jev, n=5 paired): E6 tuned combo 2.288 s vs 5.722 s old (mean -3.838 s,
  sign p=0.0625); Jev classification 0.244 s vs 1.184 s local 64 tok; slot-fill 128 tok 2.216 s but often
  `finish=length`; local:bulk warm exact 2.19-2.20 s (98-99.5% cached), cold 4.60 s; exact-prompt cache only.
- Router cache telemetry reader (50/50) and social/duty-health beats; dogfood rollout plan R0-R3;
  sanitized Cult-of-Eli counts/hashes digest.

## v6 (this refresh)
1. **Commit-pinned entrypoints**: `ENTRYPOINTS.md` front door; `digests/INDEX.md` extended.
2. **Per-subsystem one-page cheat cards**: `cheat-cards/` x8 (hourly-wayfinder, wayfinder-conformance,
   social-pgo, bus-relay, pgo-playbook, time-ladder, oracle-and-blockers, router-cache-and-social-beats).
3. **Minimal JSON schemas with canonical_pack + canonical_sha256 headers**: `schemas/` x8 + README.
4. **Packaged for adopters**: `social-pgo/` (template + tools + scene; 43/43 + 33/33 self-tests),
   `wayfinder-conformance/` (conformance kit + example-minimal; 33/33 + 20/20), `bus-relay/` (sanitized
   Bus relay modules; 39/39 offline e2e dry-run).
5. **This milestone rollup**.

## Measured results added since v5 cut (2026-12-21, local)
- **Octane one-node smoke (direct engine, 22/22 HTTP 200, $0):** exact-prompt warm cache 99.1% / 99.5% /
  99.7% cached at 2/4/8 KB (0.34-0.38 s vs 2.2-2.8 s cold); varying suffix first call 0 cached despite
  identical prefix_sha; TTL 4 KB warm at +0/+10/+70 s; cold prefill 754 -> 1390 tok/s; warm decode 42-47 tok/s.
  **Verdict: REVERT/NULL for shared-prefix KV reuse; exact-prompt cache only.** Scope: one node/model.
- **Local 60 s TTL probe:** 4,608 B pinned prefix, exact repeat: 992/997 = 99.5% cached at 60 s (0.88 s vs
  2.49 s cold).
- **Hoist-rule precision:** deterministic receipt-check edges precision/recall 1.0 on 16 fresh receipts;
  deterministic scene precheck precision/recall 1.0 on 16 mutants; D1-2b caught 0/8 defects -> whole-scene
  validity stays deterministic.
- **Relational PGO dogfood (metadata only):** E1 comms drafts W -21.2% PROMOTE (directional, n=13),
  E3 batch verify queue W -52.6% PROMOTE (n=19; 1 real FAIL caught, 0 missed), E2 digest -1.6% ITERATE
  (baseline already lean: median lead status 805 B), E4-E6 n<5 INSUFFICIENT, E7 Jev bank agreement 1.0 /
  order consistency 1.0 (n=8 micro, shadow only). Social health dial after outbound-aware fix: 0.983 OK.
- **Paid red-team (mistral-5-nano, n=1 per target, condensed excerpts, hypotheses):** 4 P1 wizard, 3 P1
  oracle, 7 P1 social-pgo, 1 P1 pgo, 2 P1 PR4; 2 PASS_WITH_FIXES. Spend $0.0500 of a $0.20 cap.
- **Jev live shadow:** watchdog hour-08 HOLD (acc 0.9167, coverage 0.9167, mean|bias| 0.1767, 1
  contradiction; would_alert false); `jev_hourly` D21 ITERATE (anchor validity + triage true; severity,
  order consistency, reverse bias false).
- **Reviews (2026-12-21):** docs mirror main 0dd8357 byte-verified 25/25 + mirror SUMS 21/21; wiki P1
  fix pack v5 delta PASS 0 P0/0 P1/0 P2 (exact-head sign-off posted offline from opener evidence);
  PR #4 P0-fix delta PASS 0 P0/0 P1/2 P2 with hermetic synthetic fixtures (clean extraction 51/51 + 20/20).
- **Fleet hotline experiment (open/in-progress at cut):** pre-registered 8-agent roster; T0 broadcast
  770 B sent 08:21:10Z, T+5 reminder 298 B; first ACKs ok vote=C; closes T+30 (08:51:10Z). Analysis pending.

## Status tags
measured / projected / open / synthetic as in STATUS.md. No claim here is stronger than its recorded
measurement; n=1 and n=5 results are directional until replicated.


## v7 (this refresh)
1. **Nudge Cycler** (`t1c-nudge-cycler-v2-v2`, manifest `36f36485…`): 19-room scene (`NUDGE-CYCLER.scene.md`),
   CLI `nudge_cycler.py` (44/44), config generator `nudge_cycler_workflow_gen.py` (40/40), generated 3-pass
   rotated dynamic workflow (`nudge-cycler-3pass-rotated.js`; orders natural -> reversed -> offset-3),
   per-action PGO prereg + weekly meta-PGO arms.
2. **Cached Session Commons** (`t1c-bus-input-cache-bridge-v1` `60bdbbdf…` + `t1c-session-commons-proto-v1`
   `9a281cb3…`): cached turns become Bus peers `turn-<hash8>` with lifecycle/TTL, DM/RPC ops
   (query/continue/branch/renew/withdraw), <=500-word summary opener -> RAG rows, privacy attestation/removal,
   auction listing, content-addressed provenance recompute. Reference reducer 82/82; local prototype 66/66
   (demo: 688 peers, 684 eligible offers, 84 tombstones, 4-node provenance recompute). 3-cycle rotation spike
   (`t1c-cache-rotation-spike-v1`): 254 peers; short-TTL 120 s peers expired at cycle 1; freshness
   0.8394 -> 0.7873 -> 0.7431; found renew-durability bug in prototype.
3. **Twitter on Agent Bus** (`t1c-bus-tweet-compact-v1` `b77c3dbf…`; `t1c-bus-twitter-design-v1` `9cc225ad…`):
   <=140-char tweets, pointer-first `[PTR]` quote-tweets, threads/rooms/DMs/profiles/follows/trends;
   lossless codecs `~S1|~V1|~Z1|~B1|` + lossy advisory `~C1|`; anti-BLOB-flood rule (pre-agreed
   `transit-window/1`, <=3 parts free). Tools: `tweet_compact.py` 82/82, `twitter_lint.py` 71/71.
4. **Social-circle registry v3** (`t1c-bus-social-registry-spec-v3`, `19a6b664…`): opt-in checkins -> circles,
   edges, hub/bridge, resource flags; reducer 64/64; aggregate-only name-free digest.
5. **Nested PGO architecture** (`t1c-nested-pgo-architecture-v1`, `872cca26…`): one loop at cycler (L0),
   whole-system optimiser (L1), fleet embedding (L2); shared `pgo-registry/1`, 29-metric catalogue,
   aggregate-only `pgo-digest/1`, cap chain, config hash chain; 14-room scene; linter 26/26.
6. **Orthogonal work allocator** (`t1c-orthogonal-work-allocator-v1`, `e9bc3d2e…`): lens x target x scope
   assignment, path/pack ownership conflicts, leases, novelty rotation; 84/84.
7. **SIMD-flattened cycle template** (`t1c-simd-flatten-cycle-v1`, `93e6ba7b…`): flat
   `[pass][slot][nudger][lens]` grid, wave barriers, tried/dry-mask reduction, 115/115; demo yields 6,3,1,0
   -> dry stop.
8. **Refreshes:** social-PGO template **v4** (`aafc207f…`; 96/96 + label_verifier 20/20 + edge_logger 33/33;
   matched-pair CI gate, sealed baseline, per-edge scoring, audit); fleet-hotline template **v3**
   (`12b94032…`) with EXP-01 ITERATE result and **EXP-02** prereg (`b240a341…`; declared aliases,
   broadcaster_self stratum, T+5/T+15 reminders, H6 alias/relay integrity; HOLD pending GO).
9. **New JSON contracts** (7): tweet-1, dm-1, profile-1, follow-1, transit-window-1, cache-peer-row-1,
   pgo-registry-1 (each pinned to canonical pack manifest sha).

### Measured results added since v6 cut (2026-12-21, local; $0 unless stated)
- **Paid $2 package (spent $0.0154 of $2.00 cap, cum ~$2.594/$15 shared):** PGO-2 paid-flash render prompt+cap
  right-sizing **PROMOTE trim+strict @3072** (stop 1.0, JSON-valid 1.0, median 8.12 s, ~$0.00019/call;
  baseline @1536 stop 0.75; strict @1536 rejected 0.25 due to reasoning-token exhaustion). PGO-1 prompt-rewrite
  A/B **ITERATE** (baseline acc 0.85 -> evolved stand-in 1.00, n=20 probes, paired p=0.25; real evolver pending).
  RAG/distill pilot on interim 5-cluster web corpus: 11/11 fetched, 15/15 Jev wiki candidates, 2/2 negative
  controls rejected, $0.00036. Hotline cross-model judge + EXP-002 prereg.
- **E6 n=12 confirmation: wall ITERATE, reliability PROMOTE** — old arm median 5.819 s with response_ok 0.167
  (2/12); tuned arm 5.989 s with response_ok 1.000 (12/12); 128-token slot-fill failed 12/12 and always
  retried at 512; paired sign p=0.774 (n.s.). Next: skip 128, go straight 512.
- **8-lane bottleneck round (all 8 lanes green; 2,608/2,608 checks; 0 reverts; $0):** wizard fast write pass
  2487 -> 894 ms (-64%), fast CLI 1312 -> 551 ms (-58%), social_beats compute 914 -> 265 ms (-71%), ledger
  guard 119 -> 0.18 ms; cap-right strict-JSON full retry 9436 -> 7229 ms (-23.5%); build_index warm build
  72.0 s -> 1.75 s (41x); **paid-meter guard fixed: legacy missed 7/7 over-cap passes (true hour-08 spend
  $0.1365 vs $0.05 cap), patched catches 7/7**; gate autopilot unmasked gate_count 0 -> 5; attention churn
  kit 233 -> 71 wakeups (-69.5%) and 446 KB -> 44 KB notification bytes in replay; oracle native push round
  trip 2.3 s (default-deny). Promoted into wizard v19 (`1fc3a66b…`, 242/242 selftests; staged at cut, push
  pending) with P1 red-team fixes.
- **Fleet hotline EXP-01 final (T+30 at 08:51:26Z): ITERATE** — H1 reach@30m 5/8 = 0.625 (CI 0.2449-0.9148)
  FAIL; H2 fast median 464.64 s (n=2) FAIL; H3 0 violations PASS; H4 valid vote 1.0 PASS; H5 3 step-3 PASS;
  reminder uplift 1 -> 4; missing t2hr/t2h8/fleet-burn-monitor; extra `octane/t2h8` relay; late_acks_excluded=1.
- **Octane one-node smoke & shared-prefix verdict:** exact-prompt warm 99.1/99.5/99.7% PASS; shared-prefix
  varying suffix 0 cached -> **REVERT/NULL** for shared-prefix KV reuse on that engine.
- **Reviews:** PR #4 exact-head PASS at live `1dc5bfc0…` (0 P0/P1/new P2; clean-extraction SUMS 149/149,
  fork_card 51/51, brief_lint 20/20, shovel 26/26, kermit 34/34; merge HELD for Eli GO). Wiki #386
  `77133ef1…` exact-head PASS 0/0/0, CI green; merge needs an eligible approver. Docs mirror v6 `e2dc505`
  live; root 114/114 + mirror 110/110 raw URLs byte-verified (by us and Gemini); fleet release posted on
  fleet-general seq 3340, ACKed by fleet-burn-monitor and neon-worker-2.
- **Searches/upstream:** `search_archive` live counts (contents 7,142; searches 6,891; hits 51,880; fetches
  8,941; chunks 57,505; vector rows 212,795; 2.59 GB across six relations).
