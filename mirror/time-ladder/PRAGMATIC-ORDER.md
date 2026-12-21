# Pragmatic implementation order (most pragmatic first)

| Priority | Item | Owner | Artifact | Acceptance measurement | Rollback |
|---|---|---|---|---|---|
| P0 | Incremental directory/file fingerprints + changed-file hash verify + 5 s micro-frame CLI (--once/--loop --interval 5|10|20, no render, optional 1 Jev, micro-frames.jsonl, 5 s wall guard) | Downstairs fork wayfinder-microframe-v1; Warden verify+stage; t1c wires cron | t1c-wayfinder-microframe-v1 sealed v4 pack | frame wall <=5 s (steady 50-200 ms); no_delta skip on unchanged; delta on touched file; full coverage fingerprint equals fast-scan list on current dirs | drop micro-frame; keep 15-min fast pass |
| P1 | In-process imports for pgo_playbook check and stage_inbox scan; liveness probe cache; rotating micro-science (1 D1 + 1 Jev anchor/frame) with MC bootstrap CIs | Downstairs fork budget-shift-implement; Warden; t1c | t1c-budget-shift-v1 sealed v4 pack | CIs match bootstrap reference; per-frame <=10 s; item rotation exclusivity; spawn count 0 | revert to subprocess calls and batch science |
| P2 | Slot-fill half-render (<=128 tok) and Jev closed-enum choice at T3; normalized receipt | Downstairs fork; Warden; t1c | t1c-slotfill-halfrender-v1 sealed v4 pack | frame <=20 s; 17 fields valid; finish_reason length => REVERT; PROMOTE decision measured on paired n>=5 | keep 5-10 s frames without synthesis; hourly render only |
| P3 | Render prompt pruning DROP_POINTERS (-27.5% tokens), stable prefix + prefix_sha, router-cache tracking beat D22 when logs available | Downstairs fork; t2hq/Gemini telemetry; t2hr/t2h8 node window | t1c-router-cache-tracking-v1 (staged) + wizard v4/v5 | cached_tokens/prompt_tokens tracked; wall reduction vs baseline; hit% >=0.90 claim only on prefix-caching engine | disable router routing, loopback only |

Each milestone: sealed v4 pack, selftest transcript, one measured hour report, then next. No milestone exceeds the $0.05 hourly allowance or pushes externally.
