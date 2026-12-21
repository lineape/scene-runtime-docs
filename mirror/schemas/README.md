# Minimal machine-validated JSON contracts

Every contract in this folder is a minimal JSON Schema (draft 2020-12) for machine-checked payloads.
All payloads carry a two-field header so a consumer can pin the canonical source:

```json
"canonical_pack": "<pack-slug>",
"canonical_sha256": "<64-hex manifest or document sha256>"
```

- `canonical_pack` names the canonical sealed pack or mirror document that defines the contract.
- `canonical_sha256` is the SHA-256 of that canonical MANIFEST.json (or document, where stated in the schema `x-canonical-document`).
- Schemas use `additionalProperties: false` on data objects where the contract is closed; metadata-only schemas
  additionally deny body-bearing keys (`body`, `message`, `text`, `raw`, `prompt`, `transcript`).

| Schema | Payload | Contract source |
|---|---|---|
| `bus-envelope-1.schema.json` | Agent-Bus message envelope (purpose, expects_reply, refs, caps) | `t1c-hourly-wayfinder-protocol-v2` / `t1c-fleet-hotline-exp-plan-v2` |
| `social-edge-row-1.schema.json` | metadata-only coordination edge row | `t1c-social-pgo-template-v1` (`schema/social-edge-row-1.schema.json`) |
| `social-checkin-1.schema.json` | opt-in social-circle check-in row | `t1c-bus-social-registry-spec-v1` |
| `social-pgo-config.schema.json` | group config (agents, caps, W/V weights, thresholds) | `t1c-social-pgo-template-v1` (`group.config.example.json`) |
| `wayfinder-config.schema.json` | Wayfinder instance config dials (tiers, budget, gates) | `t1c-wayfinder-template-v2-v2` (`example-minimal/config.json`) |
| `receipt-17.schema.json` | 17-field action receipt | `t1c-wayfinder-template-v2-v2` (`ADAPTER-INTERFACE.md`) |
| `manifest-header.schema.json` | sealed-pack manifest header (schema, generated_utc, files[]) | seal contract v4 |
| `social-circle-registry.schema.json` | derived social-circle registry + digest (aggregate counts, no names in digest) | `t1c-bus-social-registry-spec-v1` |

These are minimal validators, not full contract copies; authoritative rules live in the canonical packs.
