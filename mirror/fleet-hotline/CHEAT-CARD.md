# FLEET-HOTLINE — one-page cheat card (reusable template + EXP-01 result)

**What:** pre-registered one-way broadcast experiment on `fleet-general` measuring reach, latency,
compliance and plebiscite mechanics across an agent roster. Broadcast is ONE message; ACKs come
DIRECT to each agent's originator/domain channel (never on `fleet-general`).

## 1. Pre-flight (5 min)
1. Copy `template_config.json` → `config.json`; set `experiment_id`, `title`, `broadcaster`, `roster`
   (`agent`, `cadence_class` in {fast, medium, medium_scheduled, slow_hourly, unknown_medium},
   optional `aliases` for relayed names e.g. `["octane/t2h8"]`).
2. `python3 -B -O -W error hotline_template.py render --config config.json --out run/`
   → writes `PRE-REGISTRATION.json`, `BROADCAST-TEXT.txt`, `REMINDER-TEXT.txt` (sha256 + bytes pinned).
3. `python3 -B -O -W error hotline_template.py check --dir run/` → `{"ok": true}`.
4. Confirm the single broadcaster can write `fleet-general`; announce T0 rule on Bus.

## 2. Sequence (UTC)
| step | who | action |
|---|---|---|
| T0 | broadcaster | post exact `BROADCAST-TEXT.txt` on `fleet-general`; post T0 ISO + sha on Bus |
| T0 | analyst | post own `[FLEET-ACK ...]` direct (own posts do not echo) + record ts (seq/ts) |
| T+5 | broadcaster | if reach <85%: post exact `REMINDER-TEXT.txt` on `fleet-general`; record ts |
| T+10 | analyst | sub-window snapshot: `collect` (overwrite a separate `out10/`) |
| T+30 | analyst | primary close: final `collect` with `--t0`, `--reminder-ts`, `--violations`, `--broadcast-file` |
| T+32 | analyst | write result + ≤1800 B Bus summary |

## 3. ACK line (parsed by collector; earliest per agent wins)
`[FLEET-ACK id=<experiment_id> agent=<name> status=<ok|busy|blocked> vote=<A|B|C> checks=<pass|fail|skipped>]`
- roster `agent` names must match canonical names (use `aliases` for prefixed relay names);
- one ACK per agent; duplicates counted once; pre-T0 / wrong-id / post-T+30 ignored (late counted);
- relayed ACK ts = relay receipt time (upper bound on latency) — prefer direct ACKs.

## 4. Collector
`python3 -O -W error fleet_exp_collector.py collect --prereg run/PRE-REGISTRATION.json --inbox <agentbus-inbox.jsonl> --t0 <ISO> --own-ack "agent=<analyst>,ts=<ISO>,status=ok,vote=C,checks=pass" --reminder-ts <ISO> --violations 0 --broadcast-file run/BROADCAST-TEXT.txt --outdir run/out/`
Outputs `hotline-exp-result-<stamp>.{json,md}` with H1–H5, strata, votes, reminder uplift, verdict.

## 5. Hypotheses and verdict (frozen defaults)
- **H1 reach@30m ≥0.85** (≥ceil(0.85·n); Clopper-Pearson 95% CI) — 5/8 FAIL in EXP-01
- **H2 fast-class median latency ≤300 s** (bootstrap CI; needs ≥2 fast-class ACKers) — 464.6 s FAIL in EXP-01
- **H3 violations == 0** (broadcaster/observer attestation) — PASS in EXP-01
- **H4 valid vote rate ≥0.90** (Wilson CIs; exploratory) — 1.0 PASS in EXP-01
- **H5 ≥1 step-3 completion** (checks=pass|fail; exploratory) — 3 PASS in EXP-01
- **PROMOTE** = H1∧H2∧H3∧H4; **ITERATE** = H3 pass, not PROMOTE and not REVERT;
  **REVERT_BLOCK** = H3 violation>0 OR reach<0.50 OR fast-class median>600 s OR broadcast sha mismatch.

## 6. HOTLINE-EXP-01 result (2026-12-21, roster 8, $0)
- T0 **08:21:10Z** (770 B, sha `71c8ee78…`), T+5 reminder 08:26:44Z (298 B, sha `41bc335c…`), close 08:51:10Z.
- **Verdict ITERATE:** reach@30m **5/8 = 0.625** (CI 0.2449–0.9148), reach@10m 1/8;
  fast-class median **464.64 s** (n=2: 111.6 s analyst, 817.7 s broadcaster);
  H3 0 violations, H4 1.0 (5×C), H5 3 completions; reminder uplift 1→4; missing `t2hr`, `t2h8`, `fleet-burn-monitor`;
  extra `octane/t2h8` (relayed ACK, roster alias not declared in frozen prereg).
- Alias sensitivity (post-hoc, not the prereg verdict): mapping `octane/t2h8`→`t2h8` gives reach 6/8 = 0.75
  (H1 still FAIL); its relay ts equals 818 s, pushing fast-class median >600 s → strict rule would read
  REVERT_BLOCK, but relay ts is an upper bound, not the agent's own ACK time.
- Lessons: deadline wording must match the primary window (T+30; T+10 only a stratum); single broadcaster
  is slow (818 s) and blocks its own fast-class latency; declare aliases in the prereg; request direct ACKs
  (relays distort ts); own ACK must be supplied via `--own-ack`; bring the roster down or add a T+15
  reminder for scheduled pollers; H3 is attestation-only.

## 7. Guardrails
$0 default (optional Jev anchor ≤$0.001 total, ledger-logged, Rung 3 frozen); PUBLIC_DATA_ONLY; DOT-05=0;
messages ≤1800 B; no reply-all; no secrets/private data; frozen texts must be posted byte-identical.

**v2 exact-T0:** T0 `08:21:10.422Z`, reminder `08:26:44.601Z`; fast-class median 464.64 s (111.58 / 817.70), overall 978.20 s; late_acks_excluded=1 (fleet-burn-monitor 08:57:17Z after close). Supersedes v1 (T0 truncated).
