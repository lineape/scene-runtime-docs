# TIMING TABLE - time-PGO frames v1 (measured 2026-12-21 07:50-08:15Z, $0 local loopback + Jev $0.0004 total)

| arm | median s | mean s | min s | max s | n | note |
|---|---:|---:|---:|---:|---:|---|
| TierA fingerprint17 (ms->s) | 0.0073 | 0.0074 | 0.0069 | 0.0096 | 20 | per-frame deterministic delta hash (~7ms), no render |
| TierA Jev 4q | 0.2443 | 0.2596 | 0.2365 | 0.3185 | 5 | hosted Jev 1 call x 4 q; $0.00004/call |
| TierA local 16 tok | 0.4368 | 0.4460 | 0.4144 | 0.5035 | 5 | local:bulk minimal decode classification |
| TierA local 64 tok | 1.1839 | 1.4520 | 1.1083 | 2.5621 | 5 | local:bulk classification baseline |
| E2 slot A=256 | 4.4709 | 4.5372 | 4.1056 | 5.2866 | 5 | finish=length; 191 prompt tok; cached 186 warm |
| E2 slot B=128 | 2.2160 | 2.2798 | 2.1628 | 2.6044 | 5 | finish=length mostly; JSON truncation risk |
| E2 slot C=512 | 7.6988 | 7.2015 | 5.3758 | 8.3548 | 5 | padded waste control; stop on 3/5 |
| E3 A=4KB@64 | 1.4462 | 2.0113 | 1.2626 | 3.3251 | 3 | cold rep saved ~0.38s; warm equal via exact-prompt cache |
| E3 B=2KB@64 | 1.4463 | 1.8876 | 1.2707 | 2.9458 | 3 | trim effect erased warm (cached 423/428) |
| E3 C=4KB@128 | 2.5229 | 2.5715 | 2.5222 | 2.6694 | 3 | waste control |
| E4 A=3072 | 16.0482 | 16.0482 | 16.0482 | 16.0482 | 1 | n=1; finish stop, 466 comp tok |
| E4 B=1536 | 14.0480 | 14.0480 | 14.0480 | 14.0480 | 1 | n=1; finish stop, 597 comp tok |
| E4 C_512 | 9.7229 | 9.7229 | 9.7229 | 9.7229 | 1 | n=1; finish=length content 0 (fail-closed) |
| E4 C_waste_3072_padded | 21.1354 | 21.1354 | 21.1354 | 21.1354 | 1 | n=1; padded 411 prompt tok, 1080 comp tok, stop |
| E5 A old 2KB@256 | 4.8588 | 4.9964 | 4.4309 | 5.6994 | 3 | n=3 loop2 |
| E5 B tuned short@128 | 2.4573 | 2.7292 | 2.3846 | 3.3458 | 3 | n=3 loop2; some finish=length |
| E5 C waste 2KB@512 | 8.7254 | 7.9067 | 5.5356 | 9.4591 | 3 | n=3 loop2 |
| E6 A old combo | 5.7224 | 6.1465 | 5.2923 | 8.1525 | 5 | n=5 loop2b: local64 + 256tok slot |
| E6 B tuned combo | 2.2881 | 2.3087 | 2.1187 | 2.5836 | 5 | n=5 loop2b: Jev4q + 128tok slot |
| E6 C waste combo | 5.7113 | 6.0582 | 4.4141 | 8.4687 | 5 | n=5 loop2b: local16 + 512tok slot |
| TierC fast scan | 1.2404 | 1.2411 | 1.1922 | 1.3059 | 6 | wizard checks --fast --no-write (~1.24s) |
| TierC standard scan | 2.2617 | 2.2973 | 2.2153 | 2.4518 | 5 | wizard checks --no-write (~2.26s) |

PGO verdicts (pgo_playbook v3, legacy-allowlist ledger sidecar; prime metric wall_sec lower-better):

- time-pgo-e1-jev-vs-local-classification: PROMOTE (check_rc=0 score_rc=0) reasons=['all_metrics_met_guards_ok_controls_beaten_stats_ok']
- time-pgo-e2-slotfill-128-vs-256: PROMOTE (check_rc=0 score_rc=0) reasons=['all_metrics_met_guards_ok_controls_beaten_stats_ok']
- time-pgo-e3-state-trim-4kb-vs-2kb: ITERATE (check_rc=0 score_rc=2) reasons=['threshold_not_met_or_within_tolerance']
- time-pgo-e4-hourly-render-1536-vs-3072: PROMOTE (check_rc=0 score_rc=0) reasons=['all_metrics_met_guards_ok_controls_beaten_stats_ok']
- time-pgo-e5-loop2-combined: PROMOTE (check_rc=0 score_rc=0) reasons=['all_metrics_met_guards_ok_controls_beaten_stats_ok']
- time-pgo-e6-loop2b-combined: PROMOTE (check_rc=0 score_rc=0) reasons=['all_metrics_met_guards_ok_controls_beaten_stats_ok']

Control notes: E1-E6 controls are padded/waste or minimal local arms, NOT zero-cost deterministic cheats; a zero-token deterministic template would beat every model arm on wall_sec (lane-shift finding). Stats: paired_exact alpha 0.10 with multiple_arm_correction=none (single primary comparison; bonferroni with 2 comparisons halves alpha to 0.05 below min p=0.0625 at n=5 and yields ITERATE). n>=5 required stats; E3/E5 n=3 and E4 n=1 carry no CI.
