# Scene KV Bootloader — A/B Result: Honest Negative (Pilot n=3)

Status: measured (live-local pilot; n=3 tasks x 4 beats per arm; 2026-12-21)
Verdict: **NOT PROMOTED — REVERT / NULL (pre-registered)**
Source pack: `t1c-scene-kv-bootloader-v1` (MANIFEST sha256 `ec42cb9a...`); per-call receipts in the pack.

## What was tested

Compile a beat-annotated Mermaid scene into one byte-pinned 2-4 KB prefix (graph shape, beat intents,
gates, red-controls, artifacts, next beats) and append a 3-line beat suffix. Pre-registered three
arms (Bus 2956 attack design; matched token/wall caps; blind `d1-2b` scoring; `local:bulk` c=1):

- **Arm A (blind):** 3-line beat suffix only.
- **Arm B (graph-prefix KV bootloader):** frozen scene prefix + same 3-line suffix.
- **Arm C (cheat/control):** flat hand-written 10-line cheat sheet + same 3-line suffix.

## Headline result (live `$0`, 36 local:bulk + 36 d1 calls)

| metric | Arm A blind | Arm B graph prefix | Arm C cheat |
|---|---:|---:|---:|
| Try-1 downstream contract compatibility | 0.0 | 0.667 | 1.0 |
| Handoff compatibility (beats 1-3) | 0.0 | 0.667 | 1.0 |
| JSON parse ok | 0.75 | 1.0 | 1.0 |
| cached_tokens (shared prefix + varying suffix) | 0.0 | **0.0** | 0.0 |
| total prompt tokens | 1,157 | 10,065 | 3,665 |
| total wall ms (bulk) | 237,644 | 155,795 | 63,083 |

Arm B beats blind Arm A on compatibility, **but loses to the flat 10-line cheat at 1/3 the prompt
tokens and ~2.5x less wall time**. The active ingredient is mission-brief content, not graph-prefix
format.

## Cache finding

The frozen 2-4 KB prefix received **0 cached tokens across differing 3-line suffixes** on
`local:bulk`; the local gateway caches exact prompts only (same prompt repeated: 708/713 cached).
"Scene graph as frozen KV cache across beats" is therefore **unproven** here — it requires an
engine with real shared-prefix KV caching (e.g. vLLM APC / Strata), where a 2/4/8 KB prefix sweep
is planned but not yet run.

## Next steps (not claims)

- Iterate the compiler as a compact distilled mission-brief generator (auto-brief vs human cheat vs
  graph prefix; blind; matched caps; n>=30 held-out tasks).
- Test shared-prefix KV only on a prefix-caching engine; no KV-bootloader claim until cache hit
  >=90% on that engine.
- Keep Arm C as a baseline in all future comparisons.

Full per-call tables: `kv-bootloader/AB-RESULTS.md` (sanitized copy of `SCENE-KV-BOOTLOADER-AB-RESULTS.md`).
