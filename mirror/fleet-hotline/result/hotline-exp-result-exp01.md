# FLEET-HOTLINE-EXP-01 result — hotline-exp-001

- generated_utc: 2026-12-21T08:58:00Z
- T0: 2026-12-21T08:21:10Z | reminder: 2026-12-21T08:26:44Z
- roster_n: 8 | reach@30m: 5/8 (0.625, CI95 [0.2449, 0.9148]) | reach@10m: 1/8
- latency_s: fast-class median=464.6365 (n=2, CI95=[111.578, 817.695]) | overall median=978.199 CI95=[111.578, 1621.462] mean=1006.626 p95=1621.462
- missing: t2hr, t2h8, fleet-burn-monitor
- extra_ackers: octane/t2h8
- violations: 0
- votes: {"A": 0, "B": 0, "C": 5, "invalid": 0} valid_vote_rate=1.0
- checks: {"pass": 3, "fail": 0, "skipped": 2, "invalid": 0} | statuses: {"ok": 5, "busy": 0, "blocked": 0}
- reminder_uplift: {"before_reminder": 1, "after_reminder": 4, "uplift": 4}

## Hypotheses
- H1: FAIL — {"reach_count": 5, "roster_n": 8, "reach_rate": 0.625, "ci95_clopper_pearson": [0.2449, 0.9148], "threshold": ">=0.85 (>=7/8) by T+30m", "reach_10m": 1, "reach_rate_10m": 0.125}
- H2: FAIL — {"inconclusive": false, "fast_class_n": 2, "fast_class_median_s": 464.6365, "fast_class_ci95_bootstrap": [111.578, 817.695], "overall_median_s": 978.199, "overall_ci95_bootstrap": [111.578, 1621.462], "threshold": "fast-class median <= 300s (>=2 fast-class ACKers)"}
- H3: PASS — {"violations": 0, "threshold": "==0"}
- H4: PASS — {"valid_vote_rate": 1.0, "threshold": ">=0.90", "exploratory": true}
- H5: PASS — {"completed_step3": 3, "threshold": ">=1 completion", "exploratory": true}

## Strata (cadence)
- fast: acked=2/2 (at 10m: 1) median_s=464.6365
- medium: acked=0/2 (at 10m: 0) median_s=None
- medium_scheduled: acked=1/1 (at 10m: 0) median_s=1504.195
- slow_hourly: acked=2/2 (at 10m: 0) median_s=1299.8305
- unknown_medium: acked=0/1 (at 10m: 0) median_s=None

## Verdict: ITERATE (primary/secondary threshold not met; no safety violation)

## Caveats
- n=8 roster; wide CIs; operational pass/fail + distributions, not population inference.
- H3 compliance relies on broadcaster/observer attestation of fleet-general (one-way).
- Slow-cadence lanes may miss T+10 by design; see strata_by_cadence.

