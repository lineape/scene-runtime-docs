# Entrypoints — commit-pinned reading map (v7 refresh)

Pin the commit: every path below is readable at the commit that contains this file; replace `<commit_sha>`
with the 40-hex SHA of the latest `main` commit (operator: see `PUSH-AND-RAW-URL-CHECKLIST.md`).

```
https://raw.githubusercontent.com/lineape/scene-runtime-docs/<commit_sha>/mirror/<path>
https://github.com/lineape/scene-runtime-docs/blob/<commit_sha>/mirror/<path>
```

Relative paths below are relative to `mirror/` (prepend `mirror/` for repo-root URLs). Verification manifest:
`mirror/SHA256SUMS` (covers every file in mirror, including `MANIFEST.json`) and `mirror/MANIFEST.json`
(`schema: t1c-public-mirror-bundle/1`). Check locally with
`python3 -O -W error mirror/tools/verify_bundle.py mirror`.

## Start here (new reader, 5 minutes)
| # | Path | What it gives you | Status |
|---|---|---|---|
| 1 | `README.md` | How to read the mirror; URL pattern; layout | measured |
| 2 | `ENTRYPOINTS.md` | This pinned map | measured |
| 3 | `cheat-cards/README.md` | Index of one-page subsystem cheat cards | measured |
| 4 | `digests/MILESTONE-ROLLUP.md` | v4 -> v5 -> v6 -> v7 milestones, numbers, shas, verdicts | measured |
| 5 | `flag: STATUS.md` | Per-document status tags, origin sha256, caveats | measured |

## Per-subsystem entrypoints
| Subsystem | Entrypoint | Supporting paths | Status |
|---|---|---|---|
| Hourly Wayfinder loop | `cheat-cards/hourly-wayfinder.md` | `hourly-wayfinder/PROCLAMATION.md`, `RUNBOOK.md`, `QUICKSTART.md`; `time-ladder/`; `time-pgo/TIMING-TABLE.md` | measured |
| Wayfinder template + conformance | `wayfinder-conformance/README.md` | `cheat-cards/wayfinder-conformance.md`; `wayfinder-conformance/ADAPTER-INTERFACE.md`; `wayfinder-conformance/example-minimal/`; `wayfinder-template/` | measured (offline) |
| Relational PGO for agent groups | `social-pgo/README.md` | `cheat-cards/social-pgo.md`; `social-pgo/ADOPTION-GUIDE.md`, `LENSES.md`, `scenes/SOCIAL-PGO-LOOP.scene.md`, `templates/EXPERIMENTS-LIBRARY.md` | measured dogfood / projected |
| Bus relay queue | `bus-relay/README.md` | `cheat-cards/bus-relay.md`; `bus-relay/bus_relay.py` | measured (dry-run e2e) |
| PGO Playbook CLI | `cheat-cards/pgo-playbook.md` | `pgo/PGO-PLAYBOOK.md`, `PGO-PLAYBOOK-SESSION-20261221.md`, `PGO-CHEAT-CARD.md` | measured |
| Oracle + five-blockers + social beats | `cheat-cards/oracle-and-blockers.md` | `social-beats/README.md` | measured |
| Router prefix telemetry + cache facts | `cheat-cards/router-cache-and-social-beats.md` | `router-cache/README.md`; `local-lane/LOCAL-LANE-ITERATION-LOOP.md` | measured (shadow) |
| JSON contracts | `schemas/README.md` | `schemas/*.schema.json` (canonical_pack + canonical_sha256 headers) | authored |
| Scene runtime stdlib proposal | `stdlib/README.md` | `stdlib/ARCHITECTURE.md` | projected |
| Flywheel thesis + claims | `flywheel/FRACTAL-FORK-FLYWHEEL.md` | `flywheel/ATTACKABLE-CLAIMS.json` | measured / open |
| Honest negative (KV bootloader) | `kv-bootloader/AB-RESULTS.md` | `kv-bootloader/PENDING.md` | measured (n=3) |
| Paid panel (Track C) | `paid-panel/PAID-PANEL-2USD-REPORT.md` | — | measured |
| Cult-of-Eli digest | `cult-of-eli/DIGEST.md` | `cult-of-eli/DIGEST.json` | measured (counts/hashes only) |
| Wiki page drafts | `wiki-pages/` | 6 drafts | measured |
| Fleet hotline experiment template v3 + EXP-01 result + EXP-02 plan | `fleet-hotline/README.md` | `fleet-hotline/CHEAT-CARD.md`, `fleet-hotline/RUNBOOK.md`, `fleet-hotline/LESSONS-LEARNED-EXP01.md`, `fleet-hotline/result/hotline-exp-result-exp01.md`, `fleet-hotline/exp-02/README.md`, `fleet-hotline/exp-02/PRE-REGISTRATION-FLEET-HOTLINE-EXP-02.json`, `digests/HOTLINE-EXP-01.md` | measured (n=8, ITERATE) / projected (exp-02) |
| Nudge Cycler (scene + CLI + rotated workflow) | `cheat-cards/nudge-cycler.md` | `nudge-cycler/README.md`, `nudge-cycler/NUDGE-CYCLER.scene.md`, `nudge-cycler/nudge_cycler.py`, `nudge-cycler/nudge-cycler-3pass-rotated.js`, `nudge-cycler/nudge_cycler_workflow_gen.py` | measured (offline) |
| Cached Session Commons (cache-peer bridge + prototype) | `cheat-cards/session-commons.md` | `session-commons/SPEC.md`, `session-commons/commons_proto.py`, `session-commons/cache_bridge.py`, `session-commons/schemas.json` | measured (offline prototype) / projected |
| Twitter on Agent Bus (tweet-compact + design) | `cheat-cards/twitter-on-bus.md` | `tweet-compact/tweet_compact.py`, `tweet-compact/ROOM-ETIQUETTE.md`, `twitter-on-bus/TWITTER-ON-AGENT-BUS.md`, `twitter-on-bus/tools/twitter_lint.py` | measured (offline) / projected |
| Social-circle registry (spec v3) | `cheat-cards/social-registry.md` | `social-registry/REGISTRY-SPEC.md`, `social-registry/ONBOARDING-CHECKIN.md`, `social-registry/social_registry.py` | measured (offline fixtures) / projected |
| Nested PGO architecture | `cheat-cards/nested-pgo.md` | `nested-pgo/DESIGN.md`, `nested-pgo/scenes/NESTED-PGO.scene.md`, `nested-pgo/schema/pgo-registry-1.schema.json`, `nested-pgo/tools/nested_pgo_lint.py` | projected |
| Orthogonal work allocator | `cheat-cards/orthogonal-allocator.md` | `orthogonal-allocator/README.md`, `orthogonal-allocator/orthogonal_allocator.py`, `orthogonal-allocator/allocator.config.json` | measured (offline) |
| SIMD-flattened nudge cycle | `cheat-cards/simd-flatten.md` | `simd-flatten/README.md`, `simd-flatten/simd_cycle.py`, `simd-flatten/workflow-template.js`, `simd-flatten/demo/SIMD-CYCLE-SUMMARY.md` | measured (offline demo) / projected |

## Externalisation cadence and publication rules
- Publish sanitized digest rollups + manifest diffs on milestone/seal boundaries (or hourly when actively mutating); not per-change noise.
- Never publish secrets, credentials, private paths, LAN addresses, raw transcripts, unverified logs, speculative third-party claims, or stale commit-SHA headers.
- Keep ggml-rpc disabled/localhost-only; Rung 3 paid ladder frozen.

## v7 refresh notes
- Adds the Nudge Cycler (scene + CLI + 3-pass rotated workflow), Cached Session Commons (cache-peer bridge spec + local prototype), Twitter on Agent Bus (tweet-compact toolkit + design), social-circle registry v3, nested PGO architecture, orthogonal work allocator, and SIMD-flattened cycle template.
- Refreshes social-PGO to template v4 (hardened gates; 96/96 + 20/20 + 33/33 offline) and fleet-hotline to template v3 + EXP-02 prereg.
- New JSON contracts: `schemas/tweet-1`, `dm-1`, `profile-1`, `follow-1`, `transit-window-1`, `cache-peer-row-1`, `pgo-registry-1`.
- New one-page cheat cards: nudge-cycler, session-commons, twitter-on-bus, social-registry, nested-pgo, orthogonal-allocator, simd-flatten; social-pgo card updated for v4.
- Public-safety: nudge-cycler copies replace workstation-specific prefixes with `<work-root>/` / `<home>/`; all other new files are unchanged pack copies.
