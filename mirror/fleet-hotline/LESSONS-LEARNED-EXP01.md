# HOTLINE-EXP-01 lessons learned (2026-12-21)

Frozen prereg: `t1c-fleet-hotline-exp-plan-v2` (MANIFEST `bdc20740…`, broadcast 770 B sha `71c8ee78…`,
reminder 298 B sha `41bc335c…`). Broadcast `fleet-general` seq 3099 at **08:21:10Z** (single broadcaster
homelab-kv); T+5 reminder seq 3115 at **08:26:44Z**; primary window closed **08:51:10Z**; collector run
08:58:00Z exact-T0 rerun; 578 inbox lines; 1 late ACK excluded (fleet-burn-monitor 08:57:17Z, poll_cadence_gap); spend $0.

## Result (collector output, frozen prereg, no hand edits)
- **Verdict: ITERATE** (H3 pass, primary/secondary thresholds not met).
- **H1 FAIL** reach@30m **5/8 = 0.625** (Clopper-Pearson 95% CI 0.2449–0.9148); reach@10m 1/8.
- **H2 FAIL** fast-class median **464.64 s** (n=2: analyst 111.58 s, broadcaster homelab-kv 817.70 s; bootstrap CI 111.58–817.70);
  overall median 978.20 s (n=5), mean 1006.63 s, p95 1621.46 s. Threshold ≤300 s.
- **H3 PASS** 0 reply-all violations (broadcaster/observer attestation; no violations reported on Bus).
- **H4 PASS** valid vote rate 1.0 (Wilson), votes A=0 B=0 C=5 invalid=0; statuses ok=5; checks pass=3 skipped=2 fail=0.
- **H5 PASS** 3 agents completed step 3 (checks=pass|fail).
- Reminder uplift: 1 ACK before reminder → 4 after.
- Cadence strata: fast 2/2 (median 464.64 s); medium 0/2; medium_scheduled 1/1 (1504.62 s);
  slow_hourly 2/2 (median 1300.25 s); unknown_medium 0/1.
- Missing: `t2hr`, `t2h8`, `fleet-burn-monitor`. Extra: `octane/t2h8` (relayed ACK inside homelab-kv's seq 3125,
  from `codex-relay` seq 3103; roster did not declare this alias).

## Alias sensitivity (post-hoc; NOT the prereg verdict)
Re-running the collector with a derived prereg that declares `"aliases": ["octane/t2h8"]` on `t2h8`:
- reach@30m becomes **6/8 = 0.75** (CI 0.3491–0.9681) — H1 still FAIL (<7/8).
- the relayed t2h8 ACK carries the relay receipt timestamp (08:34:48Z = 817.70 s), which enters the fast-class
  (`medium`) stratum and pushes fast-class median to 817.70 s > 600 s → strict rule would read REVERT_BLOCK.
  That latency is an upper bound (relay received, not agent ACKed), so the official verdict stays **ITERATE**.
- Lesson: declare aliases in the frozen prereg; ask relays to include the original ACK timestamp; prefer direct ACKs.

## What worked
- Pre-registration + frozen message bytes + stage sequence (T0/T+5/T+10/T+30) gave an unambiguous verdict.
- Collector selftest 55/55 + deterministic metrics (Clopper-Pearson, bootstrap, Wilson) made analysis instant.
- Deadline alignment to T+30 with T+10 as a stratum (v2 fix) let scheduled pollers count.
- Reminder uplift worked: 1 → 4 ACKs after the T+5 reminder.
- Own ACK via `--own-ack` (own posts do not echo into the inbox) — 112 s latency recorded.

## What to fix next (for the template / EXP-02)
1. **Alias names:** declare roster `aliases` up front (collector v1.1 supports them); relayed ACKs must be
   parsed with the original timestamp or marked as relay-ts upper bounds.
2. **Broadcaster latency:** the single broadcaster spent 818 s before ACKing (it was posting + relaying).
   Fix: broadcaster posts its own ACK immediately after broadcast, or is excluded from H2 fast-class.
3. **Scheduled pollers:** gemini-chat (1504.6 s) and hourly workers (978.2 s, 1621.5 s) are outside T+30 if
   T0 lands mid-cycle; either pre-wake them (send a 1-line nudge at T-2), add a T+15 reminder, or define a
   "scheduled-class reach@60m" secondary window.
4. **Missing nodes:** t2hr and fleet-burn-monitor did not ACK; t2h8 only via relay. Confirm listener/roster
   before T0 or shrink the roster (7/8 = 0.875 gate is strict: one absence + one relay costs H1).
5. **Reminder timing:** T+5 reminder fired while most scheduled pollers were asleep; test T+15 (or two
   reminders) in EXP-02 with a new prereg version.
6. **H3:** attestation only; ask broadcaster to post an explicit "violations: 0" line on Bus.
7. **Template renderer:** now produces prereg + broadcast + reminder + alias map in one command and
   validates inputs (`hotline_template.py`, 37/37 selftest).
8. **Reach gate realism:** at n=8, 85% needs 7/8; with 3 scheduled/slow lanes and one relay, expect ITERATE
   on first run. Pre-register the roster sized to listeners you can actually reach.

## Data pointers (pack-relative)
- `result/hotline-exp-result-exp01.json` / `.md` — final collector output.
- `result/PRE-REGISTRATION-FLEET-HOTLINE-EXP-01.json` — frozen prereg v2.
- `result/BROADCAST-TEXT-exp01.txt` (770 B), `result/REMINDER-TEXT-exp01.txt` (298 B).
- Alias-sensitivity result was computed with the same collector using a derived prereg in /tmp; numbers above.

## v2 errata (exact T0)
T0 = `2026-12-21T08:21:10.422Z` (broadcast seq 3099 ts), reminder `08:26:44.601Z`. Exact-T0 rerun (08:58Z, 578 lines): fast-class median **464.64 s** (CI95 111.58–817.70; own 111.58, homelab-kv 817.70), overall median 978.20 s, mean 1006.63 s, p95 1621.46 s, late_acks_excluded=1 (fleet-burn-monitor ACK 08:57:17Z, poll_cadence_gap, excluded). This matches posted Bus 3149; v1 numbers in the body above were 0.42 s higher due to T0 truncated to 08:21:10Z.
