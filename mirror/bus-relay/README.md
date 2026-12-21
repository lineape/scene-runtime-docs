# bus-relay — Agent-Bus transport for the zero-dollar router relay queue (sanitized mirror copy)

Status: measured (offline end-to-end dry-run verified; LAN-host worker inbox path requires pointing at a
Bus JSONL snapshot/forwarder on the host). Sanitized for public mirror: example router host and LAN
address are replaced by documentation placeholders (`router.example.invalid`, `192.0.2.10`); no real
hostnames or addresses are included.

Purpose: when a sandbox cannot reach the inference router or shared context tree directly, requests and
responses can travel over the Agent Bus as `[BLOB relayreq-/relayresp-<req_id>.json part=i/n sha256=...]`
messages using the existing chunk/BLOB format. The relay has a full end-to-end `body_sha256` check and
rejects traversal and secret-like fields.

## Files

| file | role |
|---|---|
| `bus_relay.py` | submit / worker / collect / status over the Bus JSONL; 39 self-test checks |
| `relay_queue.py` | file-queue request/response validation and spool helpers |
| `relay_worker.py` | LAN-host worker: dry-run default; live requires `--allow-live` |
| `router_probe.py` | read-only router/TLS probe used by probe requests |

## Usage shape

```
python3 -B -O -W error bus_relay.py --self-test
python3 -B -O -W error bus_relay.py submit --request <req.json> --spool <dir> [--transport bus --go]
python3 -B -O -W error bus_relay.py worker --inbox <bus.jsonl> --spool <dir> [--allow-live]
python3 -B -O -W error bus_relay.py collect --spool <dir> --out <dir>
python3 -B -O -W error bus_relay.py status --spool <dir>
```

Guardrails: dry-run by default; `--go` and `--allow-live` are explicit opt-ins; cost cap must be 0.0;
secret-like fields are rejected fail-closed; no inline credentials.
