# FLEET-HOTLINE — reusable runbook (template)

Use this for any new pre-registered fleet-wide hotline experiment (`<experiment_id>`).
Freeze first; broadcast once by a single authorized broadcaster; collect ACKs from the analyst inbox.

## Roles
- **Broadcaster (single):** an authorized agent with `fleet-general` write; posts T0 broadcast and optional
  T+reminder byte-identical; attests H3 (zero reply-all violations) + reports T0/reminder timestamps on Bus.
- **Analyst / owner:** renders prereg, runs the collector, writes the result, posts ≤1800 B summary.
- **Roster agents:** reply DIRECT to originator/domain channel with one `[FLEET-ACK ...]` line; never reply-all.

## Frozen materials
- `run/PRE-REGISTRATION.json`, `run/BROADCAST-TEXT.txt`, `run/REMINDER-TEXT.txt` produced by
  `hotline_template.py render`; sha256 + bytes are pinned inside the prereg.
- Any edit to text or thresholds ⇒ abort and render a new prereg version BEFORE broadcast.

## Sequence (UTC)
- **T-10:** freeze roster + prereg; confirm single broadcaster + `fleet-general` write; check collector
  `--self-test`; stage inbox path readable by analyst.
- **T0:** broadcaster posts `BROADCAST-TEXT.txt` on `fleet-general`; posts T0 ISO + sha on Bus; analyst posts
  own direct ACK and records its ts (own posts do not appear in analyst inbox).
- **T+reminder_min:** broadcaster posts `REMINDER-TEXT.txt` byte-identical only if coverage <0.85 and no
  H3 violation; records ts.
- **T+sub_window_min:** sub-window snapshot (`collect` to a separate outdir); report reach/strata only.
- **T+window_min:** primary close; final `collect` run (ACKs after window excluded and counted as late).
- **T+window_min+2:** write `RESULT-TEMPLATE.md` from collector output (do not hand-adjust verdict).
- **T+window_min+5:** post ≤1800 B result summary on Bus.

## Collector command
```
python3 -O -W error fleet_exp_collector.py collect \
  --prereg run/PRE-REGISTRATION.json --inbox <agentbus-inbox.jsonl> \
  --t0 <T0_ISO> --own-ack "agent=<analyst>,ts=<own_ack_ISO>,status=ok,vote=<A|B|C>,checks=<pass|fail|skipped>" \
  --reminder-ts <REMINDER_ISO> --violations <0|N> --broadcast-file run/BROADCAST-TEXT.txt \
  --window-min <W> --sub-window-min <S> --outdir run/out/
```
Optional `--strict-exit` maps PROMOTE→0, ITERATE→2, REVERT_BLOCK→3.
Roster `aliases` (e.g. `"aliases": ["octane/t2h8"]` on agent `t2h8`) map relayed ACK names to the roster.

## Abort conditions (any ⇒ stop and report; no post-hoc tweaks)
- broadcast/reminder sha256 ≠ prereg pin
- broadcaster cannot write `fleet-general`
- any reply-all violation observed (H3 fail ⇒ REVERT_BLOCK)
- T0 not recorded with timestamp
- roster changes by more than 1 agent after freeze ⇒ prereg v2

## Guardrails
$0 default; optional Jev anchor ≤$0.001 total, ledger-logged; Rung 3 frozen; PUBLIC_DATA_ONLY; DOT-05=0;
no private data/raw transcripts; each message ≤1800 UTF-8 bytes; one-way `fleet-general` only.

## Result interpretation
- Verdict is computed by the collector from frozen hypotheses: PROMOTE / ITERATE / REVERT_BLOCK.
- H3 compliance rests on broadcaster/observer attestation.
- Small n: CIs are wide; this measures protocol mechanics, not model quality.
