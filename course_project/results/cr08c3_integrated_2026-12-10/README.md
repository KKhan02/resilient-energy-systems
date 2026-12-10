# CR08C3 | Integrated vulnerability and resilience evidence

No new dispatch or power-flow runs. Source commit eda88d5f27fbd9c4301ca13fef07f863e55c4473. CR08C2b independently checked: 7/7 SHA and bytes, 3541 converged static AC snapshots, 572 events, 13728 hourly records, 100/100 trajectory summaries; first failure energy/DC port 418, kVA 30, voltage 4, no local source 100; full 24 h 20; 10 shortened vs energy-only. All static power balance identities checked; sampled events are deliberately selected, not statistical frequencies. C2a all-start results are conditional energy-only, not island AC coverage.

## Outputs
- territory_integrated.csv: 100 matched annual, conditional energy, utilization and sampled AC rows.
- portfolio_integrated.csv: 40 matched five-territory comparisons; common-clock mean ENS is sum of territory mean ENS. Full-community 24h coverage bounded by max(0, sum of marginal full counts - 4N) and min marginal full count. When bounds coincide the coverage is exact; no independence assumption. Sample counts summed over territories, not community events.
- portfolio_monthly.csv: 480 start-month comparisons. Month counts account for non-wrapping December starts. Energy-served percentage weighted by demand, not mean of percentages.
- economics_resilience.csv: 192 existing tariff/cost sensitivities joined to conditional energy results; no resilience monetization or approved prices.
- shortened_witnesses.csv: all 10 selected events whose full-service prefix shortened after AC and losses.

## Vulnerability structure
Hazard: upstream loss of supply for a candidate 24-hour duration. Exposure: all household demand in five independent transformer territories, fixed A0/A1 assignment, 2025 weather/load chronology. Sensitivity: energy deficit, continuous full-service interruption, inverter kVA, voltage, and actual pre-hour SOC. Adaptive capacity: existing PV and battery energy, release policy and reserve operating strategy; no grid charging, precharging, critical load fractions, new hardware or reinforcement. Distinguish outage energy service from continuous full-load service. No probability, field qualification or recovery dynamics inferred. Existing reserve alternatives in CR05/06 are candidate evidence only; any alternative final selection must undergo its own independent annual and outage qualification.

Reproduce stored joins with `node course_project/workflows/integrate_cr08c3.mjs . NEW_OUTPUT_DIRECTORY` (Node.js standard library; not a new runner dependency). Source SHA and byte counts checked by the script. Next: reserve trade-off from existing candidate evidence and publication-quality figures, then closeout report; no expansion of course scope.
