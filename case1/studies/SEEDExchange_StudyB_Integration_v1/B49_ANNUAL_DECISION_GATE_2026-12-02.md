# B49 | B48 intermediate annual decision gate, 2 December 2026

B48 audit pipeline 3143630037, job 18573382030 passed. All 18 original archives, 157680 dispatch hours, 1572 stored AC points, 72 groups and 36 matched-rating comparisons qualified. No new LP/AC. Preserve exact original receipt alongside this method.

## Critical confounder
The audit's maximum numeric delta spans columns with mixed kW/kWh units; it is not an inverter-power delta. N11 0.0152827722, N12 1.2712873665, N13 3.1461478516, N14 4.7491605455. N6/7/8 variants/9 identical across ratings on audited columns. Before attributing differences to transformer nameplate, report column-specific differences and number of changed hours, especially inverter P. Same timestamp does not imply same dispatch. Native rating results compare combined dispatch and network scenarios. Use crossed dispatch/network rating to isolate transformer effect when P differs. No cross-rating replay is an operational dispatch recommendation.

## Bounded initial matrix
N12 first: replay both original native rating trajectories for STAR/MST under REFERENCE (PF .98, route 1.0) and SEVERE (PF .95, route 1.6), 8 x 8760 AC. At severe MST additionally cross each original trajectory onto the other transformer rating, 2 x 8760, only if signed inverter P differs beyond 1e-7 kW (otherwise redundant, record why). Zero new LP; maximum 87600 AC. Check own-rating signed B48 points at 1e-7, original archive/member SHA and source parity, signed B1 geometry and existing shared AC core. Use head Q0, UNIFORM_AAC10, exact original members, no new physical assumptions. Preserve nonconvergent hours. Crossed runs are counterfactual electrical tests; do not silently assume feasibility. Treat AC losses separately from original energy-only objective.

Follow-up after N12: N13 severe MST 5/10; N14 severe STAR/MST 5/10; N11 severe MST 5kVA boundary. Crossed replay only where inverter P differences materially affect comparison; retain N12 evidence before deciding further. No new reinforcement or hardware optimization unless a material decision requires it. Publish B46/B47/B48 plots and advance architecture comparison and Study C1 rather than expand B indefinitely. These are selection decisions, not newly approved physical design choices. No simulation submitted by this document.

## Outputs
Full 8760 clock and per-hour all-LV/house pass, convergence, transformer and line loading, min/max voltage, loss and PCC balance, source trajectory hash, rating, topology, signed configuration, violation timestamps and durations. Recompute case summaries from stored records; compare annual losses, failure counts/causes and matched-hour classification. Do not equate modeled violations with outages or sampled pass percentages with reliability. Preserve conditional energy cost, curtailment and usable-window EFC separately.

## WP1
Actual repository review reopened; WP1 conditional energy adequacy, not demonstrated islanding. Require baseline hourly and event-start SOC parity, battery-port reconciliation, qualified grid limits, complete vs AC-bridge failure distinction, matched durations, network costs. No separate review attachment located in current conversation/project search.
