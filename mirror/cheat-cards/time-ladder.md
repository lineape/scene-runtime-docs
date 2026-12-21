# Cheat card — Time ladder (frame rates and what is stripped)

Status: measured (local loopback) / projected for some tiers | Basis: `time-ladder/TIERS.md`,
`time-ladder/PRAGMATIC-ORDER.md`, `time-ladder/WAYFINDER-TIME-LADDER.scene.md`, `time-pgo/TIMING-TABLE.md`.

## Tiers
| Tier | Wall budget | Frame rate | What runs | What is stripped / cached |
|---|---|---|---|---|
| micro_5s | 5 s | 12 FPM | deterministic delta fingerprint (17 signals) | no render, no model; unchanged files assumed (SHA-triggered deeper tier) |
| fast_10s | 10 s | 6 FPM | micro + optional Jev 4-question classification (~0.25 s) | no local render; compact prompt |
| std_20s | 20 s | 3 FPM | fast + <=512-token slot-fill with strict-JSON gate (2.3–4.5 s E6) | short state <=480 chars; full prose deferred |
| fast_15m | 15 min | 4/h | fast pass (`checks --fast`), beats + nudger + science + blockers | no full render unless delta/hour slot |
| deep_hourly | 1 h | 1/h | deep pass + one render (trimmed state 1536/3072 tok, 14–16 s) | full context only in deep pass (64 s prior) |

## Measured
- Micro deterministic delta: median **7.3 ms** (min 6.9, max 9.6 ms); with Jev 4q ~**0.25 s** -> fits 5 s.
- Fast scan: ~**1.24 s** (`--fast`) vs ~2.26 s standard.
- Slot-fill: 128 tok ~2.2 s, 256 tok ~4.5 s, 512 tok ~7.7 s; 128/256 often `finish=length` -> max_tokens
  floor **512** with retry-up `[512,1024,1536]` and strict JSON gate required.
- Hourly render trimmed state 1536/3072: **14.0–16.0 s**; full-context prior render 64.1 s (2628 tok @ 82.95 tok/s).
- E6 combo: **2.29 s vs 5.72 s** (n=5 paired, p=0.0625) — Jev classification $0.00004/call.
- Cache: local:bulk and octane engines are **exact-prompt only** (warm 99.1–99.7%, 0.34–0.38 s;
  varying suffix 0 cached; TTL >= 70 s). Shared-prefix KV reuse verdict: **REVERT/NULL** (one node).

## Nuance gates (when shifting down a tier)
- Deterministic frame: next-action parity >= 0.90 / >= 4-of-5, 0 gate loss, >= 20% wall saving;
  keep model prose hourly. Exact-prompt byte-stability (no dynamic suffix) needed for cache.
- Hoisting: deterministic rules precision/recall 1.0 on 16 fresh mutants; whole-scene validity stays
  deterministic (D1-2b caught 0/8 defects — do not route whole-scene validity to a 2B model).
- Fail-closed JSON gate + `finish_reason=stop` for any structured output; never accept `length`.

## Guardrails
DOT-05=0, $0.05/hour cap, STOP flag, render lease, single writer. One render per hour max; paid only on
declared cap and ledger.
