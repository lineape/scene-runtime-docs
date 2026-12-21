# Worked example

Fixtures: `example-checkins.jsonl` (9 rows: 4 Downstairs deputies, 3 upstream peers, 2 isolated
agents) + `example-bus.jsonl` (7 metadata-only Bus rows; one sender unregistered).

Run:

```
python3 -B -O -W error social_registry.py --self-test
python3 -B -O -W error social_registry.py validate example-checkins.jsonl
python3 -B -O -W error social_registry.py reduce --rows example-checkins.jsonl \
    --bus-jsonl example-bus.jsonl --now 2026-12-21T09:00:00Z --out /tmp/sr-out
```

Observed result at 2026-12-21T09:00:00Z:
- `{"ok": true, "agents": 9, "circles": 4, "rejected": 0}`.
- Circles: `c-db3d6841` size 4 (comms, tick, verifier, warden; hub warden; density 0.5);
  `c-d2984051` size 3 (t2h8, t2hq, t2hr; hub t2hr; bridge t2hr; density 0.6667);
  two singleton circles (sleepy-agent, stranded-agent).
- Flags: ABSENT 1 (stranded-agent, 250 min old), BLOCKED 1, OVERLOADED 1 (verifier, queue 6),
  UNDERUSED 2 (comms 0.94, tick 0.91), UNCONNECTED 2, OPEN_ASKS 2, STALE_ASKS 1, DUPLICATE_CLAIMS 1.
- Observed Bus slice: 7 messages, 1 unregistered participant (`outsider-agent`), bodies never
  retained.
- Digest: agents_registered 9, circles 4, circle_sizes [1, 1, 3, 4], edges_declared 11,
  spend_usd_24h_total 0.012, unregistered_agents_count 1; no agent names in the digest.

Reading the map for optimisation (advisory): verifier is overloaded while comms/tick are idle in
the same circle (rebalance); t2hr is the only bridge in the upstream circle (single point of
failure); sleepy-agent is idle and has a stale ask; stranded-agent is blocked and absent from the
Bus for 4 hours; an unregistered outsider is active on the Bus (invite it to opt in).
