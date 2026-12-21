# t1c-fleet-hotline-exp-plan-v3 — FLEET-HOTLINE-EXP-02 pre-registration, pinned texts, collector config

Pre-registered second run of the fleet-general hotline experiment (EXP-01 verdict ITERATE, Bus 3149), applying
the EXP-01 lessons: deadline wording aligned to the primary T+30 window, declared roster aliases, broadcaster
self-ACK in its own stratum, two reminders (T+5 and T+15), slow_hourly stratum for slow pollers, H6 alias/relay
integrity gate, fail-closed text sha256 pins.

## Contents
| file | purpose |
|---|---|
| `PRE-REGISTRATION-FLEET-HOTLINE-EXP-02.json` | frozen prereg: hypotheses H1–H6, roster + aliases + strata, windows, verdict rules, guardrails, pinned shas |
| `BROADCAST-TEXT.txt` | pinned T0 broadcast (882 B, sha256 `07d011a0…c16839`); reply within 30 min, T+10 fast-listener stratum |
| `REMINDER-TEXT-T5.txt` | pinned T+5 reminder (305 B, sha256 `0e8ad236…f00b1c4`) |
| `REMINDER-TEXT-T15.txt` | pinned T+15 reminder (306 B, sha256 `8bd13dee…3f71b14`) |
| `COLLECTOR-CONFIG.json` | collector invocation config: prereg path, window 30 / sub-window 10, reminder files, outdir, strict-exit, command template |
| `RUNBOOK.md` | T-10 … T+35 sequence, fail-closed gates, alias audit, role ownership |
| `exp002_check.py` | offline consistency validator (`--self-test`); checks pinned bytes/shas, roster/aliases/strata, H1–H6, collector config, fail-closed abort list |

## Pinned hashes
- BROADCAST-TEXT.txt — 882 bytes — sha256 `07d011a04140c908a3ed13d03814a53cb198e3ac5ed012bd4c266e019dc16839`
- REMINDER-TEXT-T5.txt — 305 bytes — sha256 `0e8ad236147f8c157c5d78c61982c610236fd4c565a88ae49792c28b6f00b1c4`
- REMINDER-TEXT-T15.txt — 306 bytes — sha256 `8bd13deecdff9ee8b221b790c6ccb8e04f9d72518167e65dc861203bd3f71b14`

## Changes vs EXP-01
- Broadcast deadline text says reply within 30 min and closes T+30 (no "within 10 min" wording); T+10 is the fast-listener stratum only.
- Declared aliases up front (`octane/t2h8` → `t2h8`, `octane/t2hr` → `t2hr`, plus `@name` variants); relay prefixes normalized before matching; unmatched names reported as unresolved extras.
- Broadcaster `homelab-kv` cadence_class `broadcaster_self` → excluded from the H2 fast-class median (its EXP-01 ACK 817.7 s otherwise distorted the median).
- Two reminders: T+5 and T+15 (only if reach < 0.85 and no H3 violation).
- Strata: fast (downstairs-priorities), medium (t2hr, t2h8), medium_scheduled (gemini-chat), slow_hourly (gemini-champion, neon-worker-2, fleet-burn-monitor), broadcaster_self (homelab-kv).
- New H6 alias/relay integrity gate (PASS required for PROMOTE; failure → ITERATE).
- Fail-closed: broadcast/reminder byte shas must equal prereg; mismatch → abort/re-seal.

## Collector
Reuse the v1.1 collector from staged pack `t1c-fleet-hotline-template-v3` (`fleet_exp_collector.py`; its own self-test lives in that pack and is not run in this pack) with `COLLECTOR-CONFIG.json`; its fast-class tuple is `(fast, medium, unknown_medium)`, so `broadcaster_self` is excluded from H2 primary by construction. `--reminder-ts` takes the first reminder (T+5) timestamp for uplift; the T+15 reminder is broadcast-only.

No live broadcast was posted by this pack; no paid calls; no Bus posts by the seal.
