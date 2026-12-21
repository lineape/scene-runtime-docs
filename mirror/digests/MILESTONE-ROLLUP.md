# Milestone digest rollup — public mirror v4 -> v5 -> v6 (commit-pinned)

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
