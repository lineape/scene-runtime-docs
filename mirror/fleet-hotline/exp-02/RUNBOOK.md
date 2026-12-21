# HOTLINE-EXP-02 RUNBOOK

Owner: t2hq (`homelab-kv`) is the sole T0 broadcaster; t1c/Downstairs collects and analyzes; Eli GO required before broadcast.
Channel: `fleet-general` one-way broadcast only; ACKs direct to originator/domain channels with explicit recipient; never reply-all.

## Pre-flight (T-10 min)
1. Verify staged pack: `python3 -B -O -W error exp002_check.py --self-test` (validate_pack checks pass; 4 negative controls).
2. Verify bytes: `sha256sum BROADCAST-TEXT.txt REMINDER-TEXT-T5.txt REMINDER-TEXT-T15.txt` against README/prereg:
   - broadcast 882 B `07d011a04140c908a3ed13d03814a53cb198e3ac5ed012bd4c266e019dc16839`
   - T+5 305 B `0e8ad236147f8c157c5d78c61982c610236fd4c565a88ae49792c28b6f00b1c4`
   - T+15 306 B `8bd13deecdff9ee8b221b790c6ccb8e04f9d72518167e65dc861203bd3f71b14`
3. Broadcast gate: `t2hq` confirms sole broadcaster, `fleet-general` writable, roster unchanged (8 agents).
4. Downstairs preps collector command from `COLLECTOR-CONFIG.json`:
   `python3 -B -O -W error fleet_exp_collector.py --prereg PRE-REGISTRATION-FLEET-HOTLINE-EXP-02.json --t0 <T0_ISO> --reminder-ts <T5_ISO> --window-min 30 --sub-window-min 10 --violations <N> --broadcast-file BROADCAST-TEXT.txt --own-ack agent=downstairs-priorities,status=ok,vote=C,checks=skipped,ts=<OWN_ACK_TS> --outdir run-out --strict-exit`

## Timeline
- **T0:** `homelab-kv` posts exact `BROADCAST-TEXT.txt` bytes to `fleet-general`; replies on Bus with T0 ISO + posted sha256. Downstairs sends its own direct ACK and records ts (for `--own-ack`).
- **T+5:** if reach < 0.85 and no violation, `homelab-kv` posts exact `REMINDER-TEXT-T5.txt`; report reminder ts.
- **T+10:** sub-window close; record reach@10m per stratum (no verdict).
- **T+15:** if reach < 0.85 and no violation, `homelab-kv` posts exact `REMINDER-TEXT-T15.txt`; report ts.
- **T+30:** primary close; collection stops; ACKs after T+30 excluded and counted (`late_acks_excluded`).
- **T+32:** analysis + result JSON/MD (`--strict-exit`); alias/relay audit for H6.
- **T+35:** post result summary (≤1800 B) to Bus.

## Fail-closed gates
- Broadcast or any reminder posted bytes sha256 != pinned sha → abort, mark broadcast_sha_mismatch=true → REVERT_BLOCK; re-seal as v4 before any retry.
- Reply-all violation observed → REVERT_BLOCK.
- `fleet-general` not writable, no T0 timestamp, or roster change > 1 agent after freeze → abort/abandon run.

## H6 alias/relay audit (post-collector)
- Compare `result.extra_ackers` against `prereg.alias_policy.declared_aliases`; any unresolved extra → H6 FAIL (verdict ITERATE, not counted in reach).
- Relayed ACKs: flag `relay_ts=true`; their latency is an upper bound and excluded from H2 primary median; report separately.
- Spot-check 2 raw inbox ACK lines against normalized records.

## Verdict rules (frozen)
- PROMOTE: H1 (reach@30m ≥ 7/8) and H2 (fast-class median ≤ 300 s, broadcaster_self excluded) and H3 (violations == 0) and H4 (valid vote rate ≥ 0.90) and H6 (alias/relay integrity PASS).
- ITERATE: H3 PASS and H6 PASS and not PROMOTE and not REVERT_BLOCK.
- REVERT_BLOCK: H3 violation > 0 OR reach@30m < 0.50 OR fast-class median > 600 s OR broadcast/reminder sha mismatch.

## Controls
- Retrospective baseline `fleet-general-init` (6/8 named, homelab-kv ~156 s); T+5/T+15 reminder uplift; EXP-01 → EXP-02 test-retest.
- Spend: $0 default; optional Jev step-3 ≤$0.001 total, ledger-logged; Rung 3 frozen.
