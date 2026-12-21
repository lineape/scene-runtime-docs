# Wayfinder Template v1 — Adapter Interface & Contracts

An instance = one directory with `config.json`, four adapter files, fixtures, and a wiki page.
Everything else (cadence, receipts, sealing, ledger, escalation, dedupe) is common contract.

## 1. The four adapters

### `sensors.json` — what to fingerprint (cheap, incremental)
Schema `wayfinder-template-sensors/1`:
```json
{"schema":"wayfinder-template-sensors/1","sensors":[
  {"name":"state_cursor","target":"<work-root>/context/t19-state.json","method":"stat_sha","ttl_sec":5},
  {"name":"bus_inbox_tail","target":"<work-root>/context/local-bus/inbox.jsonl","method":"read_tail","ttl_sec":5},
  {"name":"stage_inbox","target":"<context-root>/stage-inbox","method":"dir_listing","ttl_sec":10},
  {"name":"d1_loopback","target":"127.0.0.1:8088","method":"probe_tcp","ttl_sec":60},
  {"name":"daemon_pids","target":"pids.txt","method":"pid_alive","ttl_sec":60}
]}
```
- Allowed `method`: `stat_sha` (mtime+size or sha of a small file), `read_tail` (byte offset tail),
  `dir_listing` (name+mtime+size hash of a directory), `probe_tcp` (loopback connect), `pid_alive`
  (`os.kill(pid,0)`). Never poll deep content on every frame; TTL controls staleness.
- Targets are placeholders (`<work-root>`, `<context-root>`) in the template; no absolute host paths.
- Output per sensor: `{name, method, fingerprint, changed, age_sec}` merged into a snapshot object.

### `rules.py` — deterministic rule pack (L0/L1, pure functions, no I/O)
Required callables:
- `rule_names() -> list[str]` — the rule ids (used in receipts/PRs).
- `evaluate(snapshot: dict, delta: dict|None) -> dict` with keys:
  - `findings`: `[{"id","severity":"P0|P1|P2","msg",...}]`
  - `anomalies`: `[str]` (stable, sorted-able strings; hashed for dedupe)
  - `deterministic`: `True`
- Must be deterministic: same input -> identical output. `--self-test` recommended (exit 0).
- Target wall: < 50 ms typical; the kit enforces median < 5000 ms on the fixture, and the 5 s tier
  budget assumes tens of ms.

### `judges.json` — judge lane ladder and escalation
Schema `wayfinder-template-judges/1`, lanes L0..L4:
- `L0` deterministic in-memory (schema precheck, triage decide, fingerprints) — >10^3/s, `$0`;
- `L1` deterministic I/O cached (stat/sha, sums verify, dir fingerprint, ledger tail) — `$0`;
- `L2` local System One / local model (loopback endpoint, strictly 1 question/request) — `$0`;
- `L3` paid tiny judge / remote (endpoint family https, **`key_env_name`** or 0600 file path only,
  never inline; `cost_per_question_usd`, `cap_per_run_usd`);
- `L4` human/operator gate.
`escalation`: `unknown_band` (e.g. `[0.3, 0.7]`), `hard_families_deterministic_first`
(e.g. `homonym_rename`, `duplicate_id`), `anchors_required: true` (reverse-polarity twins + order
swap for any judge adoption).

### `actions.py` — bounded executors
Required callables:
- `available_actions() -> [{"name","kind","description"}]` where `kind` is `read_only` or `draft_only`
  (an action that performs external writes requires an explicit operator gate and is not part of the
  template default).
- `execute(name: str, params: dict|None) -> {"ok": bool, "changed": bool, ...}`; unknown action
  returns `{"ok": False, "error": "unknown_action"}`.
- One action per frame; STOP flag, single-writer and no-external-push gates from config are checked
  before any executor runs.

## 2. `config.json` dials
Schema `wayfinder-template-config/1`. Required keys: `name`, `channel`, `cadence`, `budget`,
`gates`, `tiers`.
- `cadence`: `tiers` list (all five), `cron` (e.g. `fast_15m: "7,22,37,52 * * * *"`, `deep_hourly: "7 * * * *"`),
  `render_policy`: `auto|hourly|delta|always|never`, `fast_frame_interval_sec`.
- `budget`: `hourly_cap_usd` (<= 0.05 default), `shared_cap_usd`, `max_f5_per_hour` (<= 12 per hour
  typical), `renders_per_hour` (<= 1), `paid_fallback` (false by default), `ledger` placeholder.
- `gates`: must include `dot05_zero`, `stop_flag_respected`, `no_external_push`, `single_writer`,
  `seal_contract_v4`.
- `tiers`: `{micro_5s, fast_10s, std_20s, fast_15m, deep_hourly}` each `{max_wall_sec, render}`.
- `dedupe`: `{anomaly_set_hash: true, no_dedupe_override: true}`.
- `time_pgo`: `{objective: "wall_sec", min_n: 5, promote_median_saving_pct: 20, alpha: 0.10}`.

## 3. Tier budgets and what moves up a bucket
| tier | wall budget | render | cheap default content |
|---|---:|---|---|
| `micro_5s` (12 FPM) | 5 s | none | incremental fingerprints, deterministic rules, delta line; optional 1 tiny judge call (~0.26 s) |
| `fast_10s` (6 FPM) | 10 s | none | + rotating 1 D1 item / 1 anchor per frame |
| `std_20s` (3 FPM) | 20 s | slot-fill <=128 tok | + deterministic template with short model fill (2–4 s) |
| `fast_15m` | 900 s | auto (hour slot/delta) | full cheap scan, nudger, one science slice, social beats |
| `deep_hourly` | 3600 s | one full render (20–65 s) | full render + science + cold replay sample + state refresh |

Refactors that pull nuance to faster tiers: incremental fingerprints (dir mtime/size hashes) instead
of rescans; in-process imports instead of subprocesses; changed-file-only hash verification; rotating
1-item micro-science; slot-fill small generations; exact-prompt cache reuse (local models cache exact
prompts only; shared-prefix claims require a prefix-caching engine and `cache_hit >= 90%`).

## 4. Receipt contract (17 fields)
`scene_sha, prefix_sha, gpu_node, chunk_size, cached_tokens, decode_tok_s, prefill_tok_s,
finish_reason, cost_usd, cumulative_usd, verdict, promote_or_revert, total_tokens, state,
projection, profile, queue_ms`.
- `promote_or_revert` in `PROMOTE|REVERT|ITERATE|HOLD`; `state` in `cold|warm|hot|unknown`;
  `cached_tokens <= total_tokens`; `projection: true` means synthetic/projected and requires
  `cost_usd == 0`; `finish_reason: stop` required for any PASS/PROMOTE.
- Every paid call logs to one ledger with `cumulative_usd`; `$0` calls still emit receipts.

## 5. Snapshot, delta and anomaly dedupe
- A snapshot is a flat dict of the fields the sensors/rules care about (state cursor, bus head,
  unstaged packs, pycache, anomalies, services, pids, disk/cgroup, ledger tail, nudger, science item,
  follower count, ...). The kit's `snapshot_delta(prev, cur)` returns
  `{first_run, changed, changed_fields, deltas{field: {before, after, [added, removed]}}}`.
- `anomaly_set_hash(anomalies)` = sha256 of canonical sorted anomaly strings.
  If the hash equals the previous snapshot's, the Bus/channel post is deduped (`post: false`);
  only new anomaly sets escalate; `no_dedupe: true` overrides. `--no-write` computes the delta in
  memory without touching files.

## 6. PGO gate summary (embedded reference)
- Pre-registration must contain: schema/id/claim/owner, arms (baseline + treatment + control),
  metric with `baseline_arm` and `min_delta`, guard metrics, held-out item hashes + exclusion
  ledger, budget (cap, max_call, time_limit, ledger, ledger_mode), verdict_rules (`min_n`).
- `min_n >= 5` requires a `statistics` block (test, alpha, mde, multiple-arm correction).
- Results must be `measured: true` with `total_cost_usd`, `wall_sec`, non-empty `calls`, and all arms.
  Missing cost/wall/calls, cap/time violation, guard failure, negative delta, or n below `min_n` ->
  REVERT. Delta positive but below `min_delta` -> ITERATE/HOLD. Otherwise PROMOTE.
- The authoritative scorer is `pgo_playbook.py` (`init/check/score`); this kit verifies the same gates
  offline so a template instance can be checked anywhere.

## 7. Cold-replay wrong-yes
A pack claims PASS in `RECEIPT.json` with a `SHA256SUMS`. Cold replay copies to a clean temp dir,
strips bytecode/caches, verifies SUMS, runs the self-test. Claimed PASS + cold failure (including a
1-byte post-seal tamper) = `WRONG_YES`. The kit proves both clean PASS and tampered WRONG_YES on
synthetic fixtures.

## 8. Security and hygiene
- Only run `check` on instance directories you trust: the kit imports `rules.py` and `actions.py`
  (module top-level code executes). No network calls, no paid calls, no writes outside temp dirs.
- No absolute host paths, LAN addresses, emails or token-like literals in instance files; keys are
  referenced by env var name or 0600 file path only. Placeholders: `<work-root>`, `<context-root>`.
