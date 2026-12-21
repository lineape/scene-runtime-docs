# Cult of Eli — sanitized public digest (counts and hashes only)

Status: measured | Built: 2026-12-21T08:07:18Z | Cost: $0.00 | Schema: `cult-feed-public/1`

This digest summarizes an owner-local feed that indexes operator-word turns and agent messages into a
searchable owner-local store. Only aggregate counts, timestamps, and chain hashes are exported here;
raw text, transcripts, Agent Bus logs, and message bodies are never included in this file or in the
public bundle.

## Counts

| Field | Value |
|---|---|
| entries_total | 1453 |
| new_this_run | 4 |
| files_tracked | 44 |
| source.bus_inbox | 549 |
| source.claude_transcript | 779 |
| source.p2p_mail | 125 |
| kind.direct | 425 |
| kind.relay | 479 |
| kind.upstream | 549 |
| latest_ts | 2026-12-21T08:05:46.314Z |
| generated_utc | 2026-12-21T08:07:18Z |

## Hashes

- `uids_chain_sha256`: `8b3f58072403c11a0130b9fa4c322381d9ff6b8dc70abdac9c024c641e8a0247`
- Tool: `t1c-cult-feed/1.0.0`

## Caveats

- Counts grow as the feed runs; the machine-readable copy is `DIGEST.json`.
- `by_source` and `by_kind` classify indexed entries; they are not quality or value scores.
- Owner-local raw text stays owner-local; this digest is safe to republish verbatim.
