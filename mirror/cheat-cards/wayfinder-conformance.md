# Cheat card — Wayfinder template + conformance kit

Status: measured (offline, $0) | Pack: `t1c-wayfinder-template-v2-v2` (staged, manifest `02436cee…`)
Mirror copy: `wayfinder-conformance/` (13 files) + `wayfinder-template/`.

## What it gives you
A generic template for standing up your own Hourly Wayfinder: four adapters (`sensors.json`, `rules.py`,
`judges.json`, `actions.py`), config dials, a runnable minimal instance (`example-minimal/`), and the
`wayfinder_conformance.py` kit that validates all of it offline.

## Four adapters (see `ADAPTER-INTERFACE.md`)
1. `sensors.json` — cheap fingerprints (stat/sha, tail offsets, dir listings, loopback probes) with `ttl_sec`.
2. `rules.py` — pure deterministic rules: `rule_names()`, `evaluate(snapshot, delta) -> {anomalies, findings, deterministic}`.
3. `judges.json` — lane ladder L0..L4 (deterministic -> local model -> paid tiny judge -> human) with `cost_per_question_usd`, `anchors_required`, no inline secrets.
4. `actions.py` — bounded executors `available_actions()`, `execute(name, params)`; dry-run default, no external writes.

## Config dials (`config.json`)
Cadence tiers `micro_5s`, `fast_10s`, `std_20s`, `fast_15m`, `deep_hourly`; budget `hourly_cap_usd <= 0.05`,
`shared_cap_usd`, `max_f5_per_hour`, `renders_per_hour <= 1`, `paid_fallback: false`; gates `dot05_zero`,
`stop_flag_respected`, `no_external_push`, `single_writer`, `seal_contract_v4`.

## Conformance checks (`wayfinder_conformance.py check <instance>`)
`config_dials`, `sensors_adapter`, `rules_adapter`, `judges_adapter`, `actions_adapter`, `receipt_17_fields`,
`snapshot_delta`, `anomaly_dedupe`, `fast_frame_wall`, PGO gate checks (`pgo_positive_promote`,
`pgo_stats_required_n5`, `pgo_stats_block_accepted`, `pgo_missing_cost_reverts`, `pgo_guard_fail_reverts`,
`pgo_small_delta_iterates`), `cold_replay_clean_pass` / `cold_replay_1byte_tamper_wrong_yes`, `wiki_page`,
`docs_present`, `dot05_instance_scan`. Self-test: **33/33**; `example-minimal` check: **20/20 PASS**.

## Quick start
```
python3 -B -O -W error wayfinder_conformance.py --self-test
python3 -B -O -W error wayfinder_conformance.py check example-minimal --json
cp -r example-minimal <your-instance>    # then fill the four adapters and config dials
```
Conformant = exit code 0; failures name the missing contract. Seal your own pack under contract v4
(pack_seal_v4) and fold `wiki-page/<slug>.md` into your wiki PR.
