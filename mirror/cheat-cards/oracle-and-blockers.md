# Cheat card — Oracle (self-F5 next step) + five-blockers beat + social_beats_v2

Status: measured (wizard v13 integration) | Cost: $0 local | Packs: `t1c-oracle-v1` (`801f01fb…`),
`t1c-five-blockers-beat-v1` (`2d2f8af4…`), `t1c-hourly-social-beats-v2` (`c765243b…`).

## Oracle — always available next step
`oracle.py` answers, fresh every run (F5 = re-run), for 8 default targets (lead agent, 5 deputies,
upstream-peers, deputy-team) and any unknown target via global scan:
- **`next_best_change`** — concrete change doable in <= 30 min.
- **`next_big_step`** — signal-driven or role-default bigger move.
- scored top-5 + one-line summary:
  `ORACLE[<target>] F5#<n> | NEXT: <...> | BIG: <...> | anomalies=<n> social=<x> gates=<n> | changed=yes|no`
- Writes `hourly-reports/ORACLE.md`, `ORACLE.json`, `oracle/<target>.md|json`, `oracle-state.json`,
  `oracle-history.jsonl`. Deterministic impact x confidence scoring. Unknown targets always get an answer
  (signal -> role step -> role big step). The Oracle recommends; it never acts.

## Five-blockers beat
`five_blockers.py` asks the literal question "what are five things currently standing in your way?"
against the newest staged pack + newest fork report (up to 5 items, D1-2B scores each item `d1_p`),
writes `hourly-reports/blockers/t1c-ask.json`; the lead answers via
`five_blockers.py answer --items "..."`. The hour report gains `## Five things in your way` and
`receipt["blockers"]`. In wizard v13 it runs during `--launch --fast` (manual `checks --blockers` opt-in);
known issue: local:bulk generation can time out at ~11.7 s -> cache by target fingerprint or Jev 4q+D1 fallback.

## Social health beats (`social_beats_v2`)
Computes `SOCIAL-DYNAMICS-<hour>.md/.json` from Bus + state + board + hour history:
unanswered asks (ages), ownership gaps, stale boards, duplicate-claim detector, decision-gate waits,
detection-to-fix latency, per-deputy activity, `social_health` 0..1 dial + recommendations.
v2 adds `--outbound-log` (lead posts recorded by the Bus post tool) and `--triage-ledger`, fixing a
false-low responsiveness reading caused by inbox-only lookups. Hour-08 reading after fix: **0.983 OK**
(earlier 0.636 WATCH). Duplicate claims are aliases of existing packs flagged for upstream reuse.

## Guardrails
Metadata only (no raw transcripts); DOT-05=0; deterministic counters authoritative; optional soft judge
advisory.
