# Scene KV Bootloader Documentation — PENDING

Status: open (documentation pending)

The source directory for the scene-kv-bootloader work was inspected at build time. It contained
only runnable code and task fixtures, with no public-safe documentation file (no README or spec
Markdown), and the output directory was empty. A sanitized summary is therefore pending rather
than reconstructed here.

## What was inspected (not included)

- `scene_kv_bootloader.py` — sha256 `5fbfc2faa629263043d739a639147ccaad3280528797605fc59eed1d9f1983a5`.
  Compiles a beat-annotated Mermaid scene into a byte-pinned prefix and runs a loopback A/B harness.
- `task_specs.json` — sha256 `eeffd89daee4e6f692fc9847ecfadd956dc5d779b24cda19ba3aef305a87d42b`;
  plus three `.mmd` task fixtures. These are internal operational scenarios that mention operator
  and host details and are not public-safe as-is.

## Why not copied

The fixtures are internal operational material; publishing them would require line-level redaction
and review. The code is self-contained but out of scope for a documentation mirror.

## To close this item

Produce a short sanitized scene-kv-bootloader README (inputs, prefix/suffix contract, measurement
status) under strict DOT-05, then add it here with a source sha and a status tag.
