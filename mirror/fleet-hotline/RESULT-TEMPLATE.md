# FLEET-HOTLINE experiment result template

Fill from `fleet_exp_collector.py collect` output (`hotline-exp-result-<stamp>.json/.md`).
Do not edit thresholds or hypotheses; they are frozen in `PRE-REGISTRATION.json`.

## Identity
- experiment_id: `<id>`
- broadcast sha256 (must equal prereg `broadcast.sha256`): `<sha256>`
- T0 (UTC, from broadcaster Bus message): `<ISO>`
- sub-window close: `<ISO>` | primary close: `<ISO>`
- collector command: `python3 -O -W error fleet_exp_collector.py collect --prereg PRE-REGISTRATION.json --t0 <ISO> --inbox <inbox.jsonl> --own-ack "agent=<analyst>,ts=<ISO>,status=ok,vote=<A|B|C>,checks=<pass|fail|skipped>" --reminder-ts <ISO|omit> --violations <0|N> --broadcast-file BROADCAST-TEXT.txt --outdir out/`

## Headline table
| metric | value | threshold | result |
|---|---|---|---|
| reach@primary | `<k>/<n> (rate; CI95 Clopper-Pearson)` | >=0.85 | PASS/FAIL |
| reach@sub-window | `<k>/<n>` | secondary | — |
| fast-class median ACK latency | `<s> (CI95 bootstrap, n)` | <=300s | PASS/FAIL/INCONCLUSIVE |
| overall median latency | `<s> (CI95)` | secondary | — |
| reply-all violations | `<N>` | ==0 | PASS/FAIL |
| valid vote rate | `<rate> (CI95 Wilson)` | >=0.90 | PASS/FAIL (exploratory) |
| step-3 completions | `<N> (pass/fail)` | >=1 | PASS/FAIL (exploratory) |

## Strata by cadence
| cadence_class | acked@sub | acked@primary | roster_n | median latency_s |
|---|---:|---:|---:|---:|

## Missing / extra ACKers
- missing: `<agents>`
- extra_ackers: `<agents>` (check roster `aliases`; relayed ACKs carry relay-receipt timestamps)
- late ACKs excluded (>primary window): `<N>`

## Votes
- counts A/B/C/invalid: `<A>/<B>/<C>/<invalid>`
- Wilson 95% CIs per proportion
- statuses ok/busy/blocked: `<ok>/<busy>/<blocked>`

## Reminder uplift
- before reminder: `<N>` | after reminder: `<N>`

## Verdict (pre-registered)
- verdict: `PROMOTE | ITERATE | REVERT_BLOCK`
- reason: `<prereg verdict_reason>`
- PROMOTE requires H1 pass, H2 pass, H3 pass (0 violations), H4 valid_vote_rate>=0.90.

## Caveats
- small roster; wide CIs; operational pass/fail + distributions, not population inference.
- H3 relies on broadcaster/observer attestation of fleet-general (one-way channel).
- scheduled pollers may miss the sub-window by design; see strata.
- relayed ACKs have relay-receipt ts (upper bound); direct ACKs preferred.
- optional step-3 is feasibility-only; spend <=$0.001 ledger-checked.

## Next step (pre-registered follow-up)
- If PROMOTE: announce hotline protocol as usable; test-retest at T+24h (+/-2h) with a new id.
- If ITERATE: fix the failed threshold (e.g. roster/cadence, broadcaster pre-ACK, reminder timing)
  in a new prereg version; do not post-hoc edit thresholds.
- If REVERT_BLOCK: fix compliance/routing before any repeat; record violation evidence.
