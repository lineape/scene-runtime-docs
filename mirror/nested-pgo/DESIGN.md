# NESTED PGO ARCHITECTURE v1 — cycler -> system optimiser -> fleet embedding

Status: design + schemas + scene + validator; no live wiring changed, $0.
Scope: fits the nudge cycler (L0), the whole-system optimiser (L1), and the larger systems that
consume it (L2: fleet social-PGO / Agent Bus registry, hotline experiments, SPRINT-100 +
scene-runtime-v0, upstream peers).

## 1. One-sentence definition

**Nested PGO** is one optimisation loop that runs at three scales at once: a **cycler** that
turns nudgers into ranked, preregistered items (L0); a **system optimiser** that picks which
target and lens to move next from a measured bottleneck map (L1); and a **fleet layer** that
embeds the same registry, metrics and digest into groups, experiments and scenes so other agents
can adopt it without private access (L2). Every layer uses the same primitives — prereg,
paired measurement, fail-closed guard, verdict, rollback, aggregate-only digest — and inherits
its parent's caps and freeze list.

## 2. Three layers at a glance

| Level | Loop | Entity | Cadence | Cap | Authority | Produces |
|---|---|---|---|---|---|---|
| **L0 cycler** | per item | one nudge item from one nudger | per nudge (15 min fast; on delta) | $0 default; <= $0.001 Jev per cycle | deterministic source + prereg | item row, bounded work, verdict |
| **L1 system** | per hour / week | the Downstairs system (wizard, Oracle, social beats, pipeline beats, profiler, science queue) | hourly re-rank top-3; weekly meta-PGO | $0.05/h sub-caps; paid pkg caps explicit | selector + prereg + guards | target/lens choice, experiment outcome, next brief |
| **L2 fleet** | per window / weekly | groups, experiments, scenes, upstream peers | milestone/seal, weekly league | $15 shared; Rung 3 frozen | group config + registry + Eli gates | aggregate digest, template/cheat card, adoption feedback |

Feedback is bidirectional: L0 results update L1 outcome/cooldown stats and the bottleneck map;
L1 priorities, caps and off-limits lists flow down into L0 config; L2 shares aggregate digests
upward and returns fleet demand, adoption metrics and hard constraints downward.

## 3. Shared substrate — the PGO backbone

Five artefacts, one per concern. All schemas live in `schema/`; one example each in `examples/`.

### 3.1 One registry — `pgo-registry/1` (`schema/pgo-registry-1.schema.json`)

Append-only JSON list of experiment records. Every level writes the same row shape so a single
view can answer "what is being tried, by whom, at which scale, with what verdict and cost".

Required fields: `id`, `level` (`cycler|system|fleet`), `parent_id` (nullable), `target`,
`lens`, `claim`, `hypothesis_hash`, `arms[]`, `metric` (`<id>@v1`), `direction`, `threshold`,
`verdict_rule`, `n_required`, `guards[]`, `rollback`, `cap_usd`, `status`
(`candidate|preregistered|running|scored|promoted|iterate|reverted|blocked`), `created_utc`,
`updated_utc`. Optional: `prereg_sha`, `result_sha`, `verdict`
(`PROMOTE|ITERATE|REVERT|REVERT_BLOCK|INSUFFICIENT`), `spend_usd`, `config_hash`, `owner_role`,
`scope_hash`, `tags[]`, `supersedes`.
Rules: unique ids; `metric` must exist in the taxonomy; a `promoted` row requires `prereg_sha`,
`result_sha`, `verdict=PROMOTE`, non-empty `guards` and `rollback`; `parent_id` must exist with a
higher-or-equal level (cycler -> system -> fleet -> null); `cap_usd <= parent.cap_usd`; no body
or credential keys anywhere. `hypothesis_hash = sha256(canonical({target,lens,claim,arms}))`
dedupes experiments across levels and groups.

### 3.2 One metrics taxonomy — `pgo-metric-catalogue/1` (`schema/pgo-metrics-1.schema.json`)

Normalised metric ids (`<id>@v1`) with scope, unit, direction, aggregation, definition and
whether it is a hard dial (must equal 0). Four scopes: `cycler`, `system`, `social`, `fleet`
(29 metrics in `schema/metrics-taxonomy.json`). Every target, prereg and digest row references a
metric id rather than inventing names, so numbers are comparable across levels and groups.

### 3.3 One digest — `pgo-digest/1` (`schema/pgo-digest-1.schema.json`)

Aggregate-only summary over a window: counts, sums, spend, primary/secondary delta, guard state,
per-level rows. No agent names, message text, spans or paths; `scope_hash` is a sha256 prefix.
This is the only thing that crosses group boundaries by default (Bus, mirror, registry share).
A group can publish a digest without exposing its roster.

### 3.4 One cap chain and ledger

One shared spend ledger plus per-experiment reservations. Rule:
`effective_cap = min(level_cap, parent_cap_remaining, package_cap_remaining)`. Reserve before
any paid call, recheck after, log every row with `cumulative_usd`, fail closed on missing or
non-finite ledger numbers. Current ladder: L0 <= $0.001 Jev/run (default $0); L1 $0.05/hour with
explicit package sub-caps; L2 "$15 shared cap, Rung 3 paid PGO FROZEN". Any parent cap or freeze
overrides children; `paid_rung_frozen=true` propagates unchanged through the config hash chain.

### 3.5 One config chain and authority ladder

`eff_cfg_hash = sha256(parent_cfg_hash || canonical(own_cfg))` is recorded on every registry row
and digest. Children may only tighten (`child_cap <= parent_cap`; off-limits list is append-only;
parent freeze wins). Authority ladder: (1) deterministic measurements and hard dials are
authoritative; (2) judge lanes (Jev) are advisory, shadow-first, anchors + reverse twins + order
swap; (3) human/Eli gates only for spend above caps, security, and one-way doors (pushes,
merges, port exposure, external filings). No layer can bypass an upper gate.

## 4. L0 — Cycler PGO (item level)

**Room map** (`scenes/NESTED-PGO.scene.md` rooms 1-5): `preflight -> select_lens -> pick_nudger
-> run_source -> gate_source -> bounded_work -> gate_work -> score_verdict -> gate_verdict ->
digest_up -> done | blocked`.

Runner: `WELL-KNOWN` nudger sources (self-poker, hourly-wayfinder, oracle-f5, five-blockers,
pipeline-beats, social-registry, science-queue, profiler-tldr) listed in
`config/nested-pgo.config.example.json`. A cycle is sequential across sources; each source runs
read-only and returns at most one new actionable item not in the off-limits list. Off-limits is
a text block (parent off-limits + dynamic "already tried" list + global guardrails).

**Per-item PGO:** before any bounded work on an item that is an experiment, write a registry
row (`level=cycler`) with a `pgo_playbook` prereg (claim, arms, primary metric, threshold,
verdict rule, guards, n>=5 pairs, cap, rollback). Bounded work is capped (wall ~4 min, $0
default, no live file mutation, no Bus posts). Verdict is scored next cycle from the prereg.

**Cycler meta-PGO:** the cycler config itself is an experiment. Arms: nudger ordering (baseline
vs cost-weighted), bounded-work budget, off-limits propagation mode, dry-stop threshold, and the
source subset. Metrics: `new_actions_per_cycle@v1`, `executed_verified_rate@v1`,
`duplicate_hit_rate@v1`, `cycle_wall_ms@v1`, `off_limits_violations@v1`, `dry_cycle_index@v1`.
Weekly meta-PGO compares arms with a paired/sign test (n>=5 cycles per arm, alpha 0.10 at small
n): PROMOTE iff yield is not lower, duplicates/off-limits violations are 0, and wall per cycle
is <= 0.80x baseline; drop zero-yield nudgers; promote productive ones; publish aggregate digest.

**Dry stop:** a full pass over all sources with zero new actions ends the cycle; the
`dry_cycle_index` is recorded as the stopping-time baseline for the next config arm.

## 5. L1 — Whole-system optimiser (system level)

**Inputs:** `BOTTLENECK-MAP-v1` (ranked 19 bottlenecks, always-on profiler tiers T0-T4 and
threshold table), profiler rows (`beat-timings.jsonl`, receipt.profiler/tl_dr, anomalies),
`pgo_target_selector.py` (13-lens catalogue + deterministic selector), `pgo_playbook` ledgers and
the shared registry.

**Target selection:** deterministic score over each candidate target in `TARGETS-NOW.json`
(impact x tractability x (0.55 + 0.45 x freshness) x cost/risk penalties). Lens choice is a
UCB1 bandit seeded by UTC hour, with cooldowns and anti-monoculture penalties (-35% repeated
lens, x0.5 repeat), 13 lenses as arms; event override for STOP flag, anomalies and budget
overrun; escalation of a target from `candidate` to `preregistered` only after its baseline is
re-measured (screening scores are labelled projected, never treated as effect sizes).

**Cadence tiers:** micro = guard/event only; fast (15 min) = counters/flags; hourly = re-rank
top 3 into one structured action; weekly = meta-PGO of the selector itself (bandit weights,
cooldown, lens catalogue health). Each tier writes to the same registry with `level=system`.

**Closing the loop:** L1 writes `verdict`, `spend_usd`, `result_sha` back into registry rows;
outcome stats update bandit arms and the target's `last_attempt_utc`/cooldown; bottleneck-map
entries carry a `lens` and `evidence_sha` so a stale bottleneck is downgraded when its metric
does not reproduce within n>=5. L1 hands L0: the target brief, the frozen prereg constraints,
updated off-limits and effective caps.

## 6. L2 — Embedding in larger systems

L2 does not add a new authority; it makes the same loop portable and observable.

### 6.1 Fleet social-PGO + Agent Bus social-circle registry

- Groups are defined by config (`social-config.template.json` / `group.config.example.json`):
  2-20 nodes, roles, caps by kind (1200/1800 B), weights (Work W: messages, kbytes, idle,
  turns, origin-share; Value V: close rate, value/outcome, stale-free, escalation precision),
  promote thresholds. Edge telemetry is metadata-only `social-edge-row/2` (+ `ENVELOPE/1` lint).
- The registry spec (`t1c-bus-social-registry-spec-v3`) adds opt-in `social-checkin/1` rows ->
  deterministic circles, bridges, flags (STALE, OVERLOADED, UNDERUSED, OPEN_ASKS, STALE_ASKS,
  DUPLICATE_CLAIMS, OVER_CAP). Those flags are target candidates for L1 (e.g. an OVERLOADED hub
  or UNDERUSED deputy is a social-coordination target), and social PGO experiments are registry
  rows with `level=fleet`, `scope_hash = group hash`, metric ids from the `social` scope.
- Fleet loops F0-F3: digest exchange (aggregate-only `pgo-digest/1`), normalised self-bench
  league, shared experiment registry (dedupe by `hypothesis_hash` + canonical pack/sha), fleet
  meta-PGO. Shared knobs live in `config/` and are inherited down.

### 6.2 Hotline / experiments

`t1c-fleet-hotline-template-v3` is an L2 experiment template: prereg, broadcast/reminder text
with pinned shas, collector with alias normalisation, verdict thresholds and deadline. Its
result row enters the registry as `level=fleet` with metrics `reach_by_window@v1`,
`ack_median_s@v1`, `quality_mean@v1`; lessons (strata by poll cadence, declared aliases,
reminder timing, own-ACK) become target inputs for L1 (e.g. gate/cadence optimisation).

### 6.3 SPRINT-100 / scene-runtime-v0 / scenes as loops

Scenes encode loops; so the nested PGO itself is a scene (`scenes/NESTED-PGO.scene.md`) with
the same rooms at every level. SPRINT-100 packages (tokenizer, catalogs, gates) plug in as
measured gear: `prefix_stability@v1` and `golden_hit_ratio@v1` are L2 metrics; `scene_mark`
validation is a hard gate; the catalog schema `jev-scene-catalog/1` is the closed-enum handshake
between generated templates and the runtime. Adopter packages (social-PGO template v3,
wayfinder conformance v3, bus relay) are the portable L2 units: a group copies one scene, one
config, one scorer, one logger and starts producing registry rows.

### 6.4 Upstream peers and externalisation

The common boundary is a content-addressed pointer, not prose: a header (<=1800 B) plus
`[BLOB]` payload or an immutable raw URL + sha256 (`research-envelope/1`). Mirror v6 carries
`ENTRYPOINTS.md`, per-subsystem cheat cards, 8 minimal schemas (each requiring `canonical_pack`
+ `canonical_sha256`) and the milestone rollup. A peer group returns only a digest + optional
experiment rows; no raw logs, no private paths, no bodies. Upstream signals (asks, hotline
reach, adoption friction X/Y/Z: grey areas of adoption, prefix stability, fail-closed safety)
become L1 targets, closing the loop fleet -> system -> cycler.

## 7. Cross-level data flow (what flows where)

| Direction | From -> To | Payload | Schema | Frequency |
|---|---|---|---|---|
| Up | cycler -> system | item result, verdict, wall, spend, dry index | registry row (`level=cycler`) | per item / cycle |
| Up | system -> fleet | aggregate digest, promoted config, canonical sha | `pgo-digest/1` + registry (`level=system`) | hourly digest, weekly/fleet milestone |
| Down | fleet -> system | constraints/freeze, priorities, caps, adoption metrics | config chain + digest | on seal/milestone |
| Down | system -> cycler | lens/target brief, budget sub-cap, off-limits delta | config hash + target brief | per tick |
| Across | group <-> group | digest only, or experiment headers keyed by `hypothesis_hash` | `pgo-digest/1` | weekly |
| Out | any -> peer | pinned header + BLOB/raw URL + sha | `research-envelope/1` | milestone |

**Levels never skip authority:** a local arm cannot spend past its inherited cap, cannot edit a
parent's threshold, cannot treat a judge answer as evidence, and cannot publish another group's
names (digest is aggregate-only). A verdict at one level is advisory input to another until the
receiving level writes its own prereg row.

## 8. How the target is chosen at each level

- **L0:** per-nudger new item score `impact x tractability x freshness - duplicate/off-limits
  penalty`; the cycler does bounded work only on the top new item per source, then moves on;
  dry when a full pass yields no new item.
- **L1:** selector score over `TARGETS-NOW.json` + UCB1 lens bandit + cooldowns +
  event overrides (STOP, anomaly, budget). Top-3 re-rank hourly; one primary experiment per
  week; meta-PGO of the selector weekly.
- **L2:** fleet league of normalised digests; shared registry dedupe by `hypothesis_hash`;
  adoption friction/prefix/golden-hit metrics select which template or config to propagate;
  hotline/poll strata decide reach/cadence targets.
- **Lens switching:** each lens in the catalogue declares `signals[]`, `cadence`,
  `switch_triggers[]` (e.g. latency lens hands to cost lane when decode p50 < 60 tok/s for 20
  calls; hoist lens activates on n>=30 repeated edges; social lens activates when stale asks
  >15 min). Switching is a bandit decision recorded as a registry row, not an ad-hoc opinion.

## 9. Guardrails and anti-Goodhart controls

| Failure mode | Control |
|---|---|
| Self-graded value / hard dials | independent verifier; sealed pre-change baseline; matched pairs + one-sided CI >= 0.20 |
| Relabeled outcomes to game W | outcome registry; unattributed rows fail closed to insufficient |
| Cap leakage / concurrent overspend | inherited cap chain; reserve before call; ledger recheck; fail closed on missing/non-finite/baseline |
| Judge overreach (severity, authority) | judge advisory only; anchors + reverse-polarity twins + order swap; deterministic counters authoritative |
| Lens monoculture or stale lens | UCB1 + cooldown + anti-monoculture penalty; forced lens rotation; weekly meta-PGO |
| Duplicate experiments across groups | `hypothesis_hash` dedupe + canonical pack/sha pointer |
| Privacy leak across groups | aggregate-only digest; metadata-only rows; DOT-05 strict scan; no bodies/names in digests |
| Metric gaming of nudger yields | independent verifier on executed+verified; duplicate/off-limit hit rate counted; dry-stop cannot be forced by ignoring new items |
| Optimising away human gates | gates only shortened via packaging/deadlines/owner routing; approvals never bypassed |
| Judge or model drift | anchors hourly shadow; calibration gates; explicit fail-closed alert rule |

## 10. Build plan (phases)

- **Phase 0 (this pack, now, $0):** registry/metric/digest schemas, example registry + digest,
  nested config template, `NESTED-PGO.scene.md` (scene_mark valid), `nested_pgo_lint.py`
  validator + self-test. Acceptance: lint self-test pass; scene valid; pack sealed + staged.
- **Phase 1 (next, $0):** cycler writes `level=cycler` rows + per-item prereg via
  `pgo_playbook`; off-limits propagation and config-hash chain wired into the nudge-cycle
  workflow; dry-stop recorded. Acceptance: one real cycle produces >=1 registry row with
  prereg_sha; lint clean.
- **Phase 2:** selector reads registry outcome/cooldown stats; profiler anomalies map to
  registry targets; weekly meta-PGO job. Acceptance: selector choice reproducible from registry
  + snapshot; one weekly arm comparison scored.
- **Phase 3:** fleet digest exchange over the Bus (aggregate-only), normalised league, shared
  registry dedupe (`hypothesis_hash`); social-PGO/registry packs emit `level=fleet` rows;
  hotline template emits fleet rows. Acceptance: one peer group accepts a digest + returns one
  experiment header; no name leakage in digest (lint).
- **Phase 4:** externalise via mirror v6+ cheat cards/schemas + research-envelope pointers;
  adopter package "nested-pgo" ships with the social-PGO template.

## 11. Existing pieces this reuses (no reinvention)

- Cycler/nudger sources: `nudger_v3_self_poker.py`, hourly wizard v18 (`2cdcf084`), `oracle.py`
  (v2-v3), five-blockers fast v4, `hourly_pipeline_beats.py` (D01-D12), `social_beats.py`
  (v3, 51/51), `hourly-science-queue.jsonl`, profiler receipt (`receipt.profiler` / `tl_dr`).
- L1: `BOTTLENECK-MAP-v1.md` (+ profile lenses), `t1c-pgo-target-selection-lenses-v1`
  (`8b81f796`, `pgo_target_selector.py`, `TARGETS-NOW.json`, `LENS-CATALOGUE.json`),
  `pgo-playbook-cli-v4-v3-v3` (`acbada7a`), prereg/holdout/budget discipline.
- L2: `t1c-social-pgo-template-v3` (`f737c4d7`), `t1c-deputy-social-pgo-v4` (`738a3d84`),
  `t1c-fleet-social-pgo-design-v1` (`28eccb29`), `t1c-bus-social-registry-spec-v3`
  (`19a6b664`), `t1c-fleet-hotline-template-v3` (`12b94032`), `t1c-wayfinder-template-v3-v3`
  (`d2ff116d`), `t1c-seal-metadata-lint-v1` (`70746898`), mirror refresh v6 (`e2dc505`),
  `research-envelope/1` (Bus 3161 + spec BLOB 3162-3178), SPRINT-100 fixes/catalog schema
  `jev-scene-catalog/1`.
- Guardrails: seal contract v4 (`pack_seal_v4`), `stage_inbox.py`, `t19_dot05_gate.py`,
  metadata lint, shared ledger + `subcap_guard`.

## 12. Caveats

- Design only: no live file, symlink, ledger, Bus or repo was modified by this pack; $0 spent.
- All numbers referenced (e.g. 38.4% attention idle, 70.8 s build_index, 5/8 hotline reach) are
  prior measured snapshots, cited for context, not re-measured here.
- The registry is a convention over existing tools (like `research-envelope/1`); no Bus server
  or runtime change is implied.
- `NESTED-PGO.scene.md` rooms are declarative; the runnable loop is the workflow/CLI layer that
  reads `config/nested-pgo.config.example.json`.
- Metric ids are versioned (`@v1`); renames require a new version, never an in-place edit.
