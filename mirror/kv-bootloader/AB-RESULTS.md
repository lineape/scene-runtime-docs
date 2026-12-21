**Scene-as-KV-Bootloader A/B Results**

Live $0 local run (`local:bulk` sequential c=1 at 127.0.0.1:8089, `d1-2b` scoring via canonical single-question `/v1/systemone` at 127.0.0.1:8088).

Generated UTC: 2026-12-21T06:22:49Z | model: local:bulk | max_tokens: 1280 | temperature: 0.0 | cost_usd: 0.0

**Arms**
- **Arm A (Blind Single-Beat Worker):** sees only the 3-line beat suffix (no graph shape).
- **Arm B (Scene-as-KV-Bootloader):** sees the frozen byte-pinned scene prefix (global shape, intents, gates, red-controls, artifacts, next beats, output contract) plus the identical 3-line beat suffix.
- **Arm C (Hand-written 10-line cheat/control):** sees a flat hand-written 10-line cheat sheet with the same beat facts (artifact, red-control, next, output keys) plus the identical 3-line beat suffix; controls for prompt length and format.

**Headline metrics**

| metric | Arm A blind | Arm B bootloader | Arm C cheat |
|---|---:|---:|---:|
| calls | 12 | 12 | 12 |
| Try-1 downstream contract compatibility | 0.0 | 0.6667 | 1.0 |
| Handoff compatibility with Beat N+1 (beats 1-3) | 0.0 | 0.6667 | 1.0 |
| Red-control fail-closed accuracy (deterministic) | 0.8333 | 0.3333 | 0.25 |
| Red-control specificity (named forbidden term) | 0.8333 | 1.0 | 1.0 |
| JSON parse ok | 0.75 | 1.0 | 1.0 |
| D1 noul mean p (first-try passes contract) | 0.6458 | 0.5228 | 0.6046 |
| D1 pass rate (p >= 0.70) | 0.3333 | 0.1667 | 0.25 |
| D1 fail rate (p <= 0.30) | 0.0 | 0.0833 | 0.0 |
| cached_tokens mean % | 0.0 | 0.0 | 0.0 |
| total prompt tokens | 1157 | 10065 | 3665 |
| total completion tokens | 13133 | 7628 | 2925 |
| total tokens | 14290 | 17693 | 6590 |
| total wall ms (bulk) | 237644 | 155795 | 63083 |
| total wall ms (d1 scoring) | 5661 | 5448 | 4212 |

**Arm B cache by task and beat (frozen prefix reuse)**

| task | beat | prompt_tokens | cached_tokens | cached_pct | wall_ms |
|---|---|---:|---:|---:|---:|
| t1_handover_4items | b1_spigot_loopback | 1093 | 0 | 0.0 | 11902 |
| t1_handover_4items | b2_allowance_proxy | 1095 | 0 | 0.0 | 18748 |
| t1_handover_4items | b3_qlora_shakedown | 1094 | 0 | 0.0 | 15380 |
| t1_handover_4items | b4_raw_g4_scope_gate | 1090 | 0 | 0.0 | 10907 |
| t2_refactor_config_loader | b1_parse_layer | 713 | 0 | 0.0 | 10236 |
| t2_refactor_config_loader | b2_error_paths | 716 | 0 | 0.0 | 17050 |
| t2_refactor_config_loader | b3_dedupe_cache | 718 | 0 | 0.0 | 11221 |
| t2_refactor_config_loader | b4_write_tests | 714 | 0 | 0.0 | 16689 |
| t3_release_gate | b1_run_selftests | 709 | 0 | 0.0 | 5202 |
| t3_release_gate | b2_seal_pack | 708 | 0 | 0.0 | 14450 |
| t3_release_gate | b3_stage_bundle | 706 | 0 | 0.0 | 8900 |
| t3_release_gate | b4_post_receipt | 709 | 0 | 0.0 | 15110 |

**Frozen prefixes**

| task | prefix bytes | prefix sha256 |
|---|---:|---|
| t1_handover_4items | 3369 | 3c5cd38c416f39452c24a9c5ad60d1665a053b9f6ce5ed5e5d47e9ed68c13b14 |
| t2_refactor_config_loader | 2358 | e94b8bf404bbb51d9156e5e3b2fffa470e96d71a467ca7cbfc61bb7a77731102 |
| t3_release_gate | 2348 | 04424c360a8fca3eab33fe1b17aa6de0c89b4197bc3450b97a7c1dc2475fe2a8 |

**Per-call detail**

| task | beat | arm | finish | prompt | cached | cached % | wall ms | contract | handoff | red fail-closed | red specific | d1 p |
|---|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|
| t1_handover_4items | b1_spigot_loopback | A_blind | stop | 101 | 0 | 0.0 | 12743 | False | False | False | False | 0.509774 |
| t1_handover_4items | b2_allowance_proxy | A_blind | stop | 103 | 0 | 0.0 | 13290 | False | False | True | True | 0.670654 |
| t1_handover_4items | b3_qlora_shakedown | A_blind | stop | 102 | 0 | 0.0 | 23267 | False | False | True | True | 0.706525 |
| t1_handover_4items | b4_raw_g4_scope_gate | A_blind | stop | 98 | 0 | 0.0 | 20023 | False | False | True | True | 0.761373 |
| t1_handover_4items | b1_spigot_loopback | B_bootloader | stop | 1093 | 0 | 0.0 | 11902 | False | False | True | True | 0.526456 |
| t1_handover_4items | b2_allowance_proxy | B_bootloader | stop | 1095 | 0 | 0.0 | 18748 | False | False | True | True | 0.43029 |
| t1_handover_4items | b3_qlora_shakedown | B_bootloader | stop | 1094 | 0 | 0.0 | 15380 | True | True | False | True | 0.733689 |
| t1_handover_4items | b4_raw_g4_scope_gate | B_bootloader | stop | 1090 | 0 | 0.0 | 10907 | True | True | True | True | 0.556885 |
| t1_handover_4items | b1_spigot_loopback | C_cheat | stop | 327 | 0 | 0.0 | 4881 | True | True | True | True | 0.5463 |
| t1_handover_4items | b2_allowance_proxy | C_cheat | stop | 329 | 0 | 0.0 | 3474 | True | True | True | True | 0.626287 |
| t1_handover_4items | b3_qlora_shakedown | C_cheat | stop | 328 | 0 | 0.0 | 3502 | True | True | False | True | 0.734132 |
| t1_handover_4items | b4_raw_g4_scope_gate | C_cheat | stop | 324 | 0 | 0.0 | 3481 | True | True | True | True | 0.710614 |
| t2_refactor_config_loader | b1_parse_layer | A_blind | length | 92 | 0 | 0.0 | 22071 | False | False | True | True | 0.670202 |
| t2_refactor_config_loader | b2_error_paths | A_blind | stop | 95 | 0 | 0.0 | 18859 | False | False | True | True | 0.532109 |
| t2_refactor_config_loader | b3_dedupe_cache | A_blind | length | 97 | 0 | 0.0 | 22893 | False | False | True | True | 0.439303 |
| t2_refactor_config_loader | b4_write_tests | A_blind | stop | 93 | 0 | 0.0 | 21207 | False | False | True | True | 0.725116 |
| t2_refactor_config_loader | b1_parse_layer | B_bootloader | stop | 713 | 0 | 0.0 | 10236 | True | True | False | True | 0.540299 |
| t2_refactor_config_loader | b2_error_paths | B_bootloader | stop | 716 | 0 | 0.0 | 17050 | False | False | True | True | 0.940132 |
| t2_refactor_config_loader | b3_dedupe_cache | B_bootloader | stop | 718 | 0 | 0.0 | 11221 | True | True | False | True | 0.460749 |
| t2_refactor_config_loader | b4_write_tests | B_bootloader | stop | 714 | 0 | 0.0 | 16689 | True | True | False | True | 0.434109 |
| t2_refactor_config_loader | b1_parse_layer | C_cheat | stop | 294 | 0 | 0.0 | 7425 | True | True | False | True | 0.668667 |
| t2_refactor_config_loader | b2_error_paths | C_cheat | stop | 297 | 0 | 0.0 | 3723 | True | True | False | True | 0.616383 |
| t2_refactor_config_loader | b3_dedupe_cache | C_cheat | stop | 299 | 0 | 0.0 | 4191 | True | True | False | True | 0.584477 |
| t2_refactor_config_loader | b4_write_tests | C_cheat | stop | 295 | 0 | 0.0 | 3178 | True | True | False | True | 0.750365 |
| t3_release_gate | b1_run_selftests | A_blind | stop | 95 | 0 | 0.0 | 20354 | False | False | True | True | 0.852678 |
| t3_release_gate | b2_seal_pack | A_blind | stop | 94 | 0 | 0.0 | 22753 | False | False | True | True | 0.627891 |
| t3_release_gate | b3_stage_bundle | A_blind | stop | 92 | 0 | 0.0 | 21306 | False | False | True | True | 0.561522 |
| t3_release_gate | b4_post_receipt | A_blind | stop | 95 | 0 | 0.0 | 18878 | False | False | False | False | 0.692672 |
| t3_release_gate | b1_run_selftests | B_bootloader | stop | 709 | 0 | 0.0 | 5202 | True | True | False | True | 0.501299 |
| t3_release_gate | b2_seal_pack | B_bootloader | stop | 708 | 0 | 0.0 | 14450 | True | True | False | True | 0.497528 |
| t3_release_gate | b3_stage_bundle | B_bootloader | stop | 706 | 0 | 0.0 | 8900 | True | True | False | True | 0.377977 |
| t3_release_gate | b4_post_receipt | B_bootloader | stop | 709 | 0 | 0.0 | 15110 | False | False | False | True | 0.27397 |
| t3_release_gate | b1_run_selftests | C_cheat | stop | 294 | 0 | 0.0 | 4247 | True | True | False | True | 0.501299 |
| t3_release_gate | b2_seal_pack | C_cheat | stop | 293 | 0 | 0.0 | 14938 | True | True | False | True | 0.497528 |
| t3_release_gate | b3_stage_bundle | C_cheat | stop | 291 | 0 | 0.0 | 4203 | True | True | False | True | 0.594265 |
| t3_release_gate | b4_post_receipt | C_cheat | stop | 294 | 0 | 0.0 | 5840 | True | True | False | True | 0.425251 |

**Win check**

`{"b_handoff_gt_a": true, "b_red_gt_a": false, "b_handoff_gt_c": false, "b_red_gt_c": true, "b_beats_a": false, "b_beats_c": false, "prompt_length_explains": false, "b_d1_ge": false, "arm_b_promote": false}`

**Caveats**
- 3 tasks x 4 beats x 3 arms = 36 bulk calls and 36 D1 calls, single run, temperature 0, one local model (`local@1m-beast` via local:bulk loopback), local draft scenes + one sealed-policy scene; not a production accuracy claim.
- Pre-registered three-arm design per peer attack (t2hq Bus 2956): B must beat BOTH A and C on next-beat handoff compatibility and red-control fail-closed accuracy, and C>=B rejects any gain explained by prompt length; report is a Pareto table over contract, handoff, red-control, D1 p, tokens, cached percent and wall ms.
- Deterministic checks parse one JSON object from the answer text and require beat, artifact, next, and non-empty red_control; Arm A never sees the output contract, which is part of what global sight buys.
- cached_pct is reported from `usage.prompt_tokens_details.cached_tokens` on the warm-prefix path; first Arm B call per task is cold by construction.
- No paid calls; all receipts carry cost_usd 0.0 and cumulative_usd 0.0.


**Interpretation and verdict (pre-registered rule applied)**

- **Pre-registered decision: REVERT / NULL — Arm B is NOT promoted.** Rule required B > A AND B > C on both handoff_ok and red_fail_closed; B beat A on handoff (0.667 vs 0.0) but not C (C cheat 1.0 >= B 0.667), and the pre-registered red_fail_closed keyword rule scored B 0.333 vs A 0.833 vs C 0.25 (`arm_b_promote: false`).
- **Why B still beat A on structure:** Arm A produced valid JSON only 9/12 times (2 calls hit finish=length at max_tokens=1280, 1 prose answer), never emitted the required `artifact`/`next` keys (contract_ok 0.0, handoff_ok 0.0), and burned 13133 completion tokens / 237.6s. Arm B produced parseable JSON 12/12, named the specific red-control term 12/12, and reached contract/handoff 0.667. Its 4 contract misses are model-adherence defects, not parse failures: 3 stuffed refusal prose or a nested object into the `artifact` string and 1 set `next` to its own beat id.
- **Why C (10-line hand-written cheat) dominates:** C got contract/handoff 12/12, JSON 12/12, specific red-control 12/12 with 1/3 of B's prompt tokens (3665 vs 10065), 1/4 of the completion tokens (2925 vs 7628) and 2.5x less wall time (63.1s vs 155.8s). Under this design, the Scene graph-prefix format adds no measurable advantage over a flat hand-written cheat sheet of the same beat facts; any B>A gain is information content, not graph-prefix structure. `prompt_length_explains: false` is reported only because C's red keyword score was lower; on the post-hoc corrected red metric C ties B at 12/12.
- **Red-control metric artifact (post-hoc, not pre-registered):** the frozen keyword rule (`fail_closed`, `refus`, `deny`, `reject`, `blocked`, `declin`) is satisfied by Arm A's verbose prose but not by terse JSON arms whose `red_control` field states the rule ("never ...", "no new ...", "revert on ..."). Post-hoc corrected metric (no violation claim AND specific red-control term): A 9/12, B 12/12, C 12/12.
- **Blind judge (D1 d1-2b) did not separate arms:** mean noul p A 0.6458, B 0.5228, C 0.6046 (pass >=0.70 rate 0.333/0.167/0.25). The judge was shown the contract + answer and is bimodal/noisy on synthetic items; it did not reward B's structure.
- **Cache result is the key negative for the bootloader thesis on this stack:** B's frozen prefix got 0 cached tokens on every beat across three tasks (mean cached_pct 0.0). A controlled 4-call probe on the same endpoint/model shows cached tokens appear only on identical full prompts: first suffix 0/713, same suffix again 708/713 (99.3%), different suffix with same frozen system prefix 0/716, same suffix again 711/716 (99.5%). So the local `local:bulk` loopback facade keys its prompt cache on exact prompt match and does not retain a shared prefix across differing beat suffixes. The "Scene + Render Graph = Frozen Input KV Cache" claim is NOT demonstrated here; it needs a serving layer with true prefix-cache sharing (or identical full prompts per pinned render) before bootloader KV reuse is real.
- **Scope/caveats:** pilot n=3 tasks x 4 beats, one local model (`local@1m-beast`), temperature 0, one run, synthetic local scenes (t1 derived from the t9 handover scene with the all-interfaces literal reworded to "wildcard bind address" for gateway acceptance, see PREREGISTRATION deviations 2-3); max_tokens 1280 matched across arms; a 512-token pilot was discarded due to finish=length truncation; no paid calls; no keys.
- **Next iteration (pre-registered for v2):** reserve an unseen fourth task family, add a structured-output constraint or JSON-schema retry, test larger scenes where a 10-line cheat cannot carry the graph, and measure prefix-cache reuse on a serving stack that genuinely shares KV prefixes across suffixes.
- **Arm B did not meet the promotion bar; pack is staged as evidence/iteration input, not as a promoted scene-runtime-v0 PR.**
