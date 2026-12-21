# ADOPTION GUIDE — run a relational PGO on your own agent group

Time: ~30 minutes to stand up; first verdict after one week or >=5 outcomes per active edge.
Cost: $0 for instrumentation and scoring; optional soft-judge lane capped inside your own budget.

## Step 0 — pick the boundary
Name the group (e.g. `fleet-lane`, `docs-team`, `lab-ops`), the nodes (agent roles), the single
writer for shared files, the hub/lead prefixes, and the draft owner prefixes. Keep it small: 3–6
nodes, 4–12 directed edges. Write them into `group.config.json` (copy `group.config.example.json`).

## Step 1 — freeze the config
```
python3 -B -O -W error tools/social_pgo.py --write-config group.config.json
python3 -B -O -W error tools/social_pgo.py --self-test
python3 -B -O -W error tools/edge_logger.py --self-test
sha256sum group.config.json
```
Edit `group` / `origin_agents` / `draft_owner_agents` / caps first, then freeze. Changing weights
or thresholds later requires a new prereg version, not an edit.

## Step 2 — instrument edges (metadata only)
Append one row per exchange with `tools/edge_logger.py append` (or your own adapter writing the
same schema). Group rows of one unit of work with `--outcome`. Never log bodies, prompts or
transcripts; the logger rejects keys named body/message/text/content/raw/prompt/transcript.
```
python3 -B -O -W error tools/edge_logger.py append --log edges.jsonl \
  --from lead --to verifier --kind request --bytes 420 --outcome o-001 --window baseline --turns 1
python3 -B -O -W error tools/edge_logger.py validate --log edges.jsonl --config group.config.json
```

## Step 3 — baseline window
Collect >=5 outcomes per active edge in `window=baseline`. The scorer reports per-window dials,
Work Index W, Value V, per-edge counts and `insufficient: true` until enough outcomes exist.

## Step 4 — pre-register one experiment
Copy `templates/PREREG.template.json` + `templates/PREREG.template.md`, pick ONE pattern from
`templates/EXPERIMENTS-LIBRARY.md` (E1–E8), freeze its sha. Open `window=treatment` and change
exactly one knob (role-card wording, cap, routing, batch size, cadence, deterministic hoist).

## Step 5 — score and verdict
```
python3 -B -O -W error tools/social_pgo.py --edges edges.jsonl \
  --config group.config.json --out score.json
```
Read `verdict` and `verdict_reason`:
- PROMOTE: W_treat <= work_factor*W_base, V within slack, >=min_outcomes, hard dials 0.
- ITERATE: thresholds missed; keep or adjust the arm for another window.
- INSUFFICIENT: not enough outcomes yet.
- REVERT_BLOCK: a hard dial (single writer violation or hard gate miss) is nonzero — roll back now.
Apply a PROMOTE to the role cards; retire the losing arm; record the experiment in your scoreboard
and pick next week's target with `LENSES.md`.

## Step 6 — optional soft-judge lane
Only after deterministic dials are stable. Use a tiny typed-question judge (per-question billing)
for actionability / clarity / grounding annotations; anchors + reverse-polarity twins + order
swap are mandatory; shadow first; deterministic fields remain authoritative; hard-cap questions
per hour and per week; never ask severity or authority questions.

## Integration checklist
- [ ] `group.config.json` frozen with sha recorded in the prereg header.
- [ ] `edges.jsonl` rows pass `edge_logger.py validate`.
- [ ] >=5 outcomes per active edge per window.
- [ ] Exactly one primary experiment per week; thresholds untouched post-hoc.
- [ ] Scorer `--self-test` passes; scene `scene_mark check` ok and `lint` 0 warnings.
- [ ] Rollback written down before treatment starts.

## Do not
- Do not log message bodies or transcripts; metadata only.
- Do not let a soft judge change decisions or replace deterministic counters.
- Do not compare post-hoc windows that were not preregistered.
- Do not add a second writer to shared files during a window.
