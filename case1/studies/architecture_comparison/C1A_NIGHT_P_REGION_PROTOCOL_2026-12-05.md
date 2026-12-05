# C1a.5 | Nighttime active-power operating-region protocol (prepared, not executed)

5 December 2026. C1a.4 retry pipeline 3157629085 pending at last readback; do not dispatch C1a.5 before original daytime evidence is recovered and independently qualified. No new AC or LP in this preparation.

## Exact source and scope

Read the qualified C1a.3 failure queue `outputs/c1a_annual_fixed_dispatch_2026-12-05/raw_audit/failure_events.csv` (SHA256 62cd901b1c80ea886b4be062b8b4a885aaf360d1487ff42bfcdb92c0dedf5955; allow only previously qualified newline normalization). Preserve both exact original annual job archives, the authenticated original Study A archive, C1.2 graph fingerprints, C1a.1/.2 signed outputs and 12 source pins. Reuse the qualified C1a network construction, including initializing secure_context before importing legacy modules. No source or physical geometry changes.

Read-only queue enumeration: 893 failures, 883 with pv_available_kw <= 1e-9, 452 unique nighttime timestamps on 219 dates. All 883 archived Q = 0. No repeated configuration/timestamp keys.

| Existing-network condition | New AAC4 route factor | Night failures | Archived P range kW | Maximum site voltage pu |
|---|---:|---:|---:|---:|
| PF98_L10 | 1.3 | 66 | 3.058430–3.861425 | 1.058954 |
| PF98_L10 | 1.6 | 452 | 2.497347–3.861425 | 1.069853 |
| PF95_L16 | 1.3 | 33 | 3.189875–3.861425 | 1.056351 |
| PF95_L16 | 1.6 | 332 | 2.631116–3.861425 | 1.067272 |

All nighttime failures occur during 18:00–21:00 local source time. PF and existing route factor change together between the two conditions; do not attribute observed differences to PF alone. The 883 cases are not 883 distinct timestamps or measured outages.

## Numerical experiment proposed within existing approved constraints

- Exactly four affected physical configurations and 883 unique case-hour keys; no re-solving of the 10 passing annual configurations. Replay the signed failing P/Q point, all voltage/thermal/PCC and power metrics, prior to scanning. Compare against annual records with the same tolerance as C1a.3.
- Freeze source demand per household, network topology and PF. Q = 0, PV availability = 0. Existing 8 kVA inverter and the exact fixed-hardware battery DC discharge port and conversion efficiency determine the nonnegative AC P search ceiling, read and verified from signed Study A hardware/solver context, not inferred from observed maximum dispatch. Do not silently use archived SOC as a new instantaneous bound; electrical region and chronological energy availability are separate constraints.
- Proposed implementation resolution: 17 equally spaced P probes over the verified physical power domain, including both endpoints and the exact archived P point. Cache duplicate points. Retain all nonconvergence and flag violations separately. Classify using full LV voltage 0.95–1.05 pu, transformer/line thermal limits, PCC no-export and capability guards already in the model. Record all household voltages, site voltage, PCC P/Q, loading and loss.
- Refine adjacent tested feasible/infeasible transitions to a 0.001 kW bracket using bisection only where convergence permits. Search for both lower and upper boundaries, preserving disjoint sampled feasible components, not forcing one interval. Proposed hard cap 64 distinct P evaluations per event including original replay (56,512 aggregate maximum); if exhausted, unresolved transitions remain explicit. Two serialized factor jobs may be used, with exact source SHA and independent artifact audit. These are implementation choices; no global continuous feasibility proof, monotonicity assumption, or forced all-pass result.
- Report for each event: original failure, zero-output feasibility, sampled feasible components and adjacent brackets, selected feasible witness(es), limiting constraint(s), minimum P adjustment and loss tradeoff. Report no-feasible-sampled and unresolved cases separately. Recompute summary from raw probes, check unique keys, archived replays, capability, full-LV flag and no-export; preserve exact signed originals and failed probes. No changed dispatch, SOC, or LP in C1a.5.

## C1a.6 chronological gate

A failed-hour region is not a full-year operating envelope. Corrected dispatch can create violations at previously passing hours or shift battery energy into other hours. Use certified sampled witnesses or explicitly provisional interpolated bounds with nonlinear replay, not an unconditional continuous interval claim. Reuse existing chronological energy accounting/optimizer, fixed hardware and no-grid-charging, 20% physical SOC floor, exact DC/AC efficiency and power limits, cyclic SOC. Compare energy-only and PCC imports/losses, curtailment, battery throughput/utilization, self-sufficiency, and annual voltage/thermal/export limits. Audit all 8760 hours for each changed configuration and add constraints only for demonstrated new violations. Treat infeasible schedules honestly; do not silently relax constraints. Daytime Q correction remains separately qualified before combination. No hardware resizing, cost, field or causal control claim in this diagnostic.

C1a.7 compares operational penalty and installed connection cost of controlled AAC4 against already feasible AAC2 and AAC1/0 alternatives. Actual route, conductor prices and installation costs remain unverified. C1b distinct and C2 conditional.
