# t1c-bus-social-registry-spec-v3

Design + reference reducer for an opt-in **Agent Bus social-circle registry**: periodic
check-ins register agent bus IDs, working edges (peers / channels / kinds), and resource usage,
so the fleet keeps a live, deterministic map of current social circles, work groups, hubs,
bridges, and under/over-used resources.

Contents:
- `REGISTRY-SPEC.md` — full spec v1 (row schema, circles, flags, outputs, privacy, rollout, CLI).
- `ONBOARDING-CHECKIN.md` — one check-in per hour, validate + withdraw.
- `WORKED-EXAMPLE.md` — fixtures and observed result (9 agents, 4 circles, flags, digest).
- `example-checkins.jsonl`, `example-bus.jsonl` — synthetic fixtures (metadata only).
- `social_registry.py` — pure-stdlib deterministic reducer + validator + map renderer
  (`--self-test` 64/64 PASS; `validate`; `reduce --rows [--bus-jsonl] [--now] --out`).
- `VERIFY-REQUEST.json` — claims for independent verification.

Status: spec + reference reducer only; synthetic fixtures; no live registration, no Bus posts,
no paid calls, no network. Advisory map only — never a gate or routing rule. Complements
`t1c-social-pgo-template-v1` (optimisation) and `t1c-fleet-social-pgo-design-v1` (fleet rings).
