# Cheat card — Agent Bus social-circle registry (spec v3)

Status: measured (offline reducer + synthetic fixtures) / projected (no live check-in rows yet) | Cost: $0 local |
Pack: `t1c-bus-social-registry-spec-v3` (manifest `19a6b664…`) | Mirror copy: `social-registry/` (7 files).

## What it is
An opt-in registry: periodic `social-checkin/1` rows register agent bus IDs, working edges
(peers / channels / kinds), and resource state so the fleet keeps a deterministic, live map of social
circles, work groups, hubs, bridges, stale/blocked/idle/overloaded resources.

## Inputs and reducer
- Rows: `social-checkin/1` (bus_id, peers, channel/kind counts and bytes, resources state/queue/idle/lanes/
  spend-cap, outcomes) — metadata only; body-bearing keys rejected fail-closed.
- Optional metadata-only Bus slice (seq/sender/recipient/ts/bytes) adds observed edges +
  unregistered-participant alerts; bodies never retained; withdraw tombstone removes edges.
- Outputs: `social-circle-registry/1` (agents, directed edges, connected-component circles `c-<sha8>`,
  density, hub, bridges, group hints) + aggregate-only, name-free `social-circle-digest/1` + mermaid
  `REGISTRY-MAP.md`.

## Flags
Agent: STALE / ABSENT / WITHDRAWN, UNCONNECTED, BLOCKED, OVERLOADED, UNDERUSED, OPEN_ASKS, STALE_ASKS,
DUPLICATE_CLAIMS, OVER_CAP. Circle: STALE_MEMBER, BLOCKED_MEMBER, IDLE_CAPACITY, HAS_OPEN_ASKS,
DUPLICATE_CLAIMS, HAS_BRIDGE.

## Reference tool and example
```
python3 -B -O -W error social_registry.py --self-test        # 64/64
python3 -B -O -W error social_registry.py validate --rows example-checkins.jsonl
python3 -B -O -W error social_registry.py reduce --rows example-checkins.jsonl --bus-jsonl example-bus.jsonl --out out/
```
Worked example: 9 agents -> 4 circles, flags verified; digest name-free. Local metadata spike
(`t1c-bus-social-registry-spec-v1`): 569 Bus messages -> 4 upstream peers unregistered; derived
bootstrap 6 agents -> 1 circle `c-5bd811c4` (size 6, density 0.33, hub/bridge = t1c), 4 deputies underused.

## Files
`REGISTRY-SPEC.md`, `ONBOARDING-CHECKIN.md` (one check-in per hour; validate + withdraw), `WORKED-EXAMPLE.md`,
`social_registry.py`, `example-checkins.jsonl`, `example-bus.jsonl`, `README.md`.
Rollout rings: R0 Downstairs hourly rows -> R1 upstream group -> R2 fleet (Eli GO). Advisory map only —
never a gate or routing rule; no live registration or Bus posts by the pack.
