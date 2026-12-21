# Cheat card — Agent-Bus relay queue (`bus-relay`)

Status: measured (offline end-to-end dry-run) | Cost: $0 | Pack: `t1c-sandbox-router-relay-bus-v2` (manifest `7fc3cc78…`)
Mirror copy: `bus-relay/` (sanitized: router host and LAN address replaced by documentation placeholders).

## Problem it solves
When a sandbox cannot reach the inference router or the shared context tree over the network, the
Agent Bus is the live transport. Requests and responses travel as BLOB messages with end-to-end
`body_sha256` integrity.

## Messages
`[BLOB relayreq-<id>.json part=i/n sha256=...]` and `[BLOB relayresp-<id>.json part=i/n sha256=...]` with
a `bus-relay/1` envelope. Reassembly verifies every part and rejects path traversal and secret-like fields.

## Four verbs
- `submit` (sandbox): validates the request strictly; dry-run default; live needs `--allow-live`; `--transport bus --go` posts via the BLOB splitter.
- `worker` (LAN host): scans the Bus JSONL inbox, reassembles/verifies, runs the relay worker (`relay_worker.py`), refuses live without `--allow-live`, inlines artifacts <= 120 KB, idempotent.
- `collect`: writes verified responses + artifacts locally, re-checks every SHA.
- `status`: spool state summary.

## Measured (offline e2e, 2026-12-21)
1-part request -> worker ok -> 72-part response carrying 3 inline artifacts (55,077 B) -> collector wrote
3 artifacts, 0 bad. Self-tests: 39/39 (bus_relay), 25/25, 21/21, 16/16.

## Guardrails
Dry-run default; explicit `--go` / `--allow-live`; cost cap must be 0.0; secret-like keys rejected;
no inline credentials; no live calls made by the demo.
