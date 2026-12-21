# Wayfinder Template v2 — adapter interface, conformance kit, minimal instance (P1 hardening)

A generic template for standing up your own **Hourly Wayfinder**: a fleet loop that fingerprints
sensors, applies deterministic rules, consults calibrated judges, takes at most one bounded action,
emits 17-field receipts, and reports a pointer + one recommendation. This pack contains the four
adapter contracts, a conformance kit, a runnable minimal instance, and a wiki page draft.

**Status:** draft template (2026-12-21). Companion instance in production: `t1c-hourly-wayfinder-protocol-v2`.
**Cost:** $0 — pure Python 3 stdlib, offline, no network, no paid calls.

## What is in this pack

| file | role |
|---|---|
| `ADAPTER-INTERFACE.md` | the four adapters (`sensors.json`, `rules.py`, `judges.json`, `actions.py`), config dials, receipt schema, tier budgets, dedupe rule |
| `wayfinder_conformance.py` | **wayfinder-conformance-v1** kit: `check <instance-dir>` + `--self-test` (17-field receipts, seal v4 verify helper, delta/anomaly dedupe, PGO prereg/score gates, cold-replay wrong-yes, per-tier wall budgets, wiki/dot05 checks) |
| `example-minimal/` | minimal complete instance: `config.json`, `sensors.json`, `rules.py`, `judges.json`, `actions.py`, fixtures, wiki page |
| `RATIFIED-TAGS.json` | operator-ratified wiki tag list used by the wiki-page check |
| `wiki-page/wayfinder-template.md` | wiki draft for this template |
| `VERIFY-REQUEST.json` | seal claims (contract v4) |

## Quickstart — build your own instance

1. **Copy the example:** `cp -r example-minimal <your-instance>` and rename `config.json` `name`.
2. **Fill four adapters** (see `ADAPTER-INTERFACE.md`):
   - `sensors.json` — cheap fingerprints (stat/sha, tail offsets, dir listings, loopback probes) with `ttl_sec`;
   - `rules.py` — pure deterministic rules: `rule_names() -> [str]`, `evaluate(snapshot, delta) -> {anomalies, findings, deterministic}`;
   - `judges.json` — lane ladder L0..L4 (L0/L1 deterministic, L2 local System One/model, L3 paid tiny judge with `key_env_name`, L4 human) and escalation thresholds;
   - `actions.py` — bounded executors: `available_actions()`, `execute(name, params)`; dry-run by default, never external writes.
3. **Set config dials** in `config.json`: cadence tiers (`micro_5s`, `fast_10s`, `std_20s`, `fast_15m`, `deep_hourly`), `cron`, `render_policy` (`auto` = one render per hour or on delta), budget (`hourly_cap_usd <= 0.05`, `max_f5_per_hour`, `renders_per_hour <= 1`, `paid_fallback: false`), and hard gates (`dot05_zero`, `stop_flag_respected`, `no_external_push`, `single_writer`, `seal_contract_v4`).
4. **Run the conformance kit:**
   ```
   python3 -O -W error wayfinder_conformance.py check <your-instance>
   python3 -O -W error wayfinder_conformance.py check <your-instance> --json
   ```
   Exit 0 = conformant; failed checks name the missing contract.
5. **Seal under contract v4** with your pack's `pack_seal_v4.py`:
   ```
   PYTHONDONTWRITEBYTECODE=1 python3 -B -O -W error pack_seal_v4.py seal <pack-dir> \
     --selftest-cmd "python3 -B -O -W error wayfinder_conformance.py --self-test" \
     --selftest-cmd "python3 -B -O -W error wayfinder_conformance.py check example-minimal"
   ```
   A v4 seal requires `VERIFY-REQUEST.json`, sanitized self-test transcript, and a final strict DOT-05 scan covering transcript; `pack_seal_v4.py verify <pack-dir>` re-checks it.
6. **Wire cadence** (example): hourly deep render `7 * * * *` (full scan + one render + science) and 15-min fast passes `7,22,37,52 * * * *` (`--launch --fast`, render only on delta/hour slot); optional 5 s micro-frames need no render and no model (fingerprint delta + rules; see `ADAPTER-INTERFACE.md` §Tiers).
7. **Pre-register your first PGO** with `pgo_playbook.py init` (claim, arms A baseline / B treatment / C control, thresholds, holdout item hashes + exclusion ledger, budget cap + ledger, statistics block when n>=5) before spending anything; promote only if pre-registered gates pass, else REVERT/ITERATE(HOLD).
8. **Publish:** fold `wiki-page/<slug>.md` into the wiki PR and stage the sealed pack; post only a pointer + sha on the channel.

## Conformance kit (`wayfinder_conformance.py`)

`check <instance-dir>` runs these checks offline (all emitted in the JSON result):

| check id | verifies |
|---|---|
| `config_dials` | schema, all five tiers present in cadence with `max_wall_sec` inside 5/10/20/900/3600, `render` stripped for 5s/10s, budget caps, gates |
| `sensors_adapter` | schema, >=1 sensor, required keys, allowed methods, positive ttl |
| `rules_adapter` | imports `rules.py`, `rule_names()`, `evaluate(snapshot)` deterministic, returns anomalies list + `deterministic: true` |
| `judges_adapter` | schema, lanes L0..L4 with `cost_per_question_usd`, no inline secret fields, `anchors_required` |
| `actions_adapter` | imports `actions.py`, non-empty `available_actions()`, `execute("noop")` ok, unknown action refused |
| `receipt_17_fields` | every row in `fixtures/receipts.jsonl` has the 17 fields, valid types/enums, `cached_tokens <= total_tokens`, no cached>0 with state cold, no projection=true with cost>0 |
| `snapshot_delta` | `snapshot_delta` on fixtures matches `fixtures/expected_delta.json` (changed fields, list added/removed); first-run and same-snapshot behaviour |
| `anomaly_dedupe` | `anomaly_set_hash` order-independent; identical set deduped (no post); changed set posts; `no_dedupe` override posts; empty previous posts |
| `fast_frame_wall` | median `rules.evaluate` wall on snapshot fixture < 5000 ms (measured, not assumed) |
| `pgo_positive_promote` / `pgo_stats_required_n5` / `pgo_stats_block_accepted` / `pgo_missing_cost_reverts` / `pgo_guard_fail_reverts` / `pgo_small_delta_iterates` | embedded PGO gate logic mirroring `pgo_playbook.py`: PROMOTE requires measured results with `total_cost_usd`/`wall_sec`/`calls`, cost+time caps, guard metrics, delta >= `min_delta`; n>=5 requires a `statistics` block; missing cost -> REVERT; guard fail -> REVERT; small positive delta below `min_delta` -> ITERATE(HOLD) |
| `cold_replay_clean_pass` / `cold_replay_1byte_tamper_wrong_yes` | cold copy verifies `SHA256SUMS` + runs selftest -> PASS; a 1-byte post-seal tamper -> `WRONG_YES` |
| `wiki_page` | if `wiki-page/*.md` exists: frontmatter present, `tags: [...]` <=6 and all in `RATIFIED-TAGS.json`, no bare `[[wikilinks]]` |
| `docs_present` | README.md + ADAPTER-INTERFACE.md |
| `dot05_instance_scan` | no absolute host-path literal, no LAN address, no token-like string, no email in instance files |

`--self-test` (33 checks) runs the bundled `example-minimal` (expects PASS) and mutated copies (bad config, bad receipt, private literal, bad delta fixture, bad wiki tags) expecting rejection, plus helper unit checks.

## Notes and boundaries

- The conformance PGO/cold-replay checks are embedded reference implementations so the kit works offline in any repo. When the real `pgo_playbook.py` or `cold_replay.py` is available, run their own self-tests too and read their reports as the authoritative scoring tools; the kit verifies the same gates.
- `example-minimal` is a fixture: synthetic snapshots/receipts; `rules.py` and `actions.py` are dry-run only. A real instance replaces the adapter implementations; the template files keep placeholders like `<work-root>` and never hold host paths or keys.
- Tier semantics: `micro_5s` (12 FPM) and `fast_10s` (6 FPM) run no render; `std_20s` (3 FPM) may use a <=128-token slot-fill; `fast_15m` runs the cheap scan and renders only on delta/hour; `deep_hourly` runs one full render + science. Render = 20-65 s locally; never put a full render in a 5 s frame.
- Keep changes in a new sealed pack version; never mutate a sealed pack.

## v2 note
Patched by wayfinder_conformance_p1.patch (158f4476): config_dials fail-closed, snapshot_delta sorting, receipt_errors finite/bool checks, pgo finite args, embedded score measured+control rules, privacy scan fail-closed; selftest 33/33; check example-minimal 20/20 PASS.
