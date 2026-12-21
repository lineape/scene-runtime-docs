# Entrypoints — commit-pinned reading map (v6 refresh)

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
| 4 | `digests/MILESTONE-ROLLUP.md` | v4 -> v5 -> v6 milestones, numbers, shas, verdicts | measured |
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
| Fleet hotline experiment template + EXP-01 result | `fleet-hotline/README.md` | `fleet-hotline/CHEAT-CARD.md`, `fleet-hotline/RUNBOOK.md`, `fleet-hotline/LESSONS-LEARNED-EXP01.md`, `fleet-hotline/RESULT-HOTLINE-EXP-01.md`, `digests/HOTLINE-EXP-01.md` | measured (n=8, ITERATE) |

## Externalisation cadence and publication rules
- Publish sanitized digest rollups + manifest diffs on milestone/seal boundaries (or hourly when actively mutating); not per-change noise.
- Never publish secrets, credentials, private paths, LAN addresses, raw transcripts, unverified logs, speculative third-party claims, or stale commit-SHA headers.
- Keep ggml-rpc disabled/localhost-only; Rung 3 paid ladder frozen.
