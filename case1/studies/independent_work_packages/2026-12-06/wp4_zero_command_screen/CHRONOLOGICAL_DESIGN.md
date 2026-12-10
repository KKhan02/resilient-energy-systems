# WP4.6b.4 | Chronological zero-command comparison, design gate

10 December 2026. Parent retrospective screen independently reproduced by pipeline 3180650226 (10/10 source SHA; 292/292 event-specific witnesses). WP4.6b.3 producer completed but full publication and independent qualification are still pending. Do not start a new AC campaign before that prerequisite.

## Question
Can the fixed B6 R70 M2 grid-connected system preserve voltage feasibility with no supervisory night discharge command when the local mandatory-support path remains available? Compare identical daytime policy in both arms. No claim that zero P is a vendor failsafe.

## Matched annual arms
- ZERO_COMMAND: during zero-PV hours command P=0, no local override.
- ZERO_COMMAND_LOCAL: same absent command, then apply the already approved fresh local mandatory-support comparator from WP4.6b.3. Current PCC/H01/H06 and transformer estimates only; no hidden house extrema or line loading in decisions. Same eight bisection probes, no optional .951 target or new setpoint. Retain the existing partial-support rule and its limits.
- Both use the same qualified WP4.6b.3 daytime immediate unity-Q decision, same frozen 8760-hour demand/PV, M2 PF .98 and route 1.3, same B6 70% retention, physical capacity 21.504 kWh, existing 8 kVA/8.610383666211986 kW DC power, 20% physical floor, 40% operational reserve, .95 inverter and sqrt(.95) battery factors, no export, no grid charging, no load split.
- Full chronological SOC and cyclic repeated-year initialization, exact same-hour signed P cache, native AC only on previously untested exact requests. Never use retrospective witness commands or failure dates as policy input.
- Compare 17,520 annual enabled/disabled case-hours with the four previously qualified delay trajectories; disabled night P=0 exactly. Require exact timestamp-level parity with the signed 4,353 nighttime zero-P states and 73 nominal failures including 3 coincident transformer overloads, unless explicitly resolved source discrepancy. Daytime SOC can differ from parents; do not require daytime dispatch parity. No new LP. Two native night/day regressions; use existing bounded 30,000-new-AC cap, stop and retain partials if exhausted.

## Qualification
Check source SHA, clock, cyclic SOC, discharge power and energy balance, no simultaneous charge/discharge, Q=0, no export/ENS, current-only local trigger, reserve rule, actual AC voltage and thermal outcomes, unavailable/partial/no-improvement causes, hidden and newly introduced failures, cumulative deficits, final SOC, import/loss/spill/throughput and historical costs. Separately report 0.951 and 0.97 diagnostic exposure; do not infer robustness from a nominal pass. No component-cost additions until sourced.

No fault probability, seconds-scale response, grid disconnection, hold-last command, sensor failure or actual islanding assumption. Those are subsequent distinct gates. Local counterfactual oracle remains idealized; later actual feedback controller and instrument economics are required. No runtime or source implementation claimed by this design.
