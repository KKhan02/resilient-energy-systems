# Stage 23 | Study B: exact-cohort PV/BESS integration

# B4.0 | Exact-cohort matched PV/BESS pilot

Submitted 28 November 2026. No numerical results are claimed until execution and independent qualification.

## Controlled comparison

Select the B3 median cable-saving diagnostic site at each of N=5,10,15; these are representative initial hypotheses, not a population-wide optimum. Preserve 454 groups and 1,573 sites for subsequent expansion. All selected groups use their exact individual frozen 2025 load traces and identical signed PV availability. The candidate catalogue holds 6,339 records across ratings; 1,255 at 5 kVA and 1,271 at 10 kVA. Pool these two ratings, retain source task identity and manufacturer current, device-port and PV/inverter proxy bounds, deduplicate identical equipment tuples. Do not apply Study A's old GIS eligibility restriction. Select lowest historical cost among eligible positive-PV/positive-BESS designs, a distinct highest historical self-sufficiency design, and a distinct battery-count alternative nearest the first design in PV count and inverter rating. These are selection proxies, not current-cohort Pareto results or a pure battery-only controlled contrast. No-BESS and further intermediate household-count and battery-only comparisons remain subsequent, not excluded.

Each of nine group/hardware selections is evaluated at 5 and 10 kVA: 18 planned full-year fixed-equipment LP attempts. Use original PyPSA model and fixed_hardware.solve_fixed, 20% physical SOC, original annual cyclic boundary, no grid charging, zero export, zero ENS, original planning loading margin for each source task, reference PF .98, exact battery port and DC power limit checks. Retain explicit LP infeasibility, without silently resizing or weakening limits. Verify chronological AC-bus and DC energy balance, battery SOC and same-day stored trajectory validation. Economics use the existing equipment+import cost assumptions, not complete installed cost. Full 8,760-hour results preserved as job artifacts with each file hash.

## Electrical pilot

Replay each optimal trajectory against both STAR and MST at head placement, unity power factor inverter Q=0 (all hours), four conductor layouts including exact STAR mixed/AAC4 equivalence; omit redundant STAR mixed solves. Reference PF .98 route x1; severe PF .95 route x1.6 using the same reference schedule, not separately optimized dispatch. Same B3 critical hours plus DER/charging/discharging/SOC/import/curtailment/low-demand extrema, deduplicated per run; 14 AC solves per selected hour across 7 distinct topology/layout combinations and two conditions. Check exact household loads, voltage, transformer and conductor thermal constraints, reverse power, AC balance and loss. No annual AC pass or resilience claim. Head-connected DER changes net transformer load but does not directly reduce downstream household branch flows; middle/end/satellite placement and Q/P control are subsequent controlled experiments. Full annual AC and architecture-specific cost/curtailment frontier follow qualified results.

## Execution

Pipeline 3127281806, protected execution commit ad37d1bc7f2b5b20b8ee5060d60e84849882c795. Source-only preflight recreates B1 geometry with exact seven hashes, verifies B3/B31 archives, frozen load/PV clock, equipment catalogue and engine fingerprints; creates deterministic 18-row plan. Pilot must receive same-pipeline plan/geometry artifacts and reproduce plan exactly. No historical investment rerun. Compact archive trace export up to 2.2 MB; full trajectories remain in original job artifacts with hashes, not yet permanently committed. No change to main or runner settings.

[Adapter](../../studies/SEEDExchange_StudyB_Integration_v1/run_b4_exact_cohort_pilot.py). Figures 64 onward provisional until signed results are independently qualified.

## Qualified compact evidence, 29 November 2026

18 optimal annual LP attempts; 5,432 converged sampled AC points, 4,223 passed; 1,194 voltage-only and 15 combined voltage/thermal failures. 170/252 configurations pass all their selected hours. In 4,284 matched load-only/DER comparisons, 2,421 both pass, 780 recovered, 1,083 neither, zero lost. Repeated hardware alternatives are not independent population samples. 2,604/2,674 common rating points have equal instantaneous inverter P within 1e-9 kW; do not infer controlled transformer effects from the 70 remaining comparisons. Four of nine rating pairs have byte-identical trajectories according to original receipt; full annual trajectories not independently read. No annual AC claims. All figures below are Python output from qualified compact tables.

- Figure 64: [PNG](python_figures/64_initial_energy_cost_tradeoff.png) · [SVG](python_figures/64_initial_energy_cost_tradeoff.svg). Initial exact-cohort energy-only cost and self-sufficiency alternatives; no full network cost.
- Figure 65: [PNG](python_figures/65_battery_use_and_curtailment.png) · [SVG](python_figures/65_battery_use_and_curtailment.svg). Annual DC curtailment and physical-window equivalent full cycles.
- Figure 66: [PNG](python_figures/66_sampled_der_feasibility.png) · [SVG](python_figures/66_sampled_der_feasibility.svg). Sampled DER-enabled feasibility by rating, conductor and network; schedules may differ.
- Figure 67: [PNG](python_figures/67_matched_gross_der_outcomes.png) · [SVG](python_figures/67_matched_gross_der_outcomes.svg). Paired load-only and DER-enabled feasibility at identical site/hour/network factors.

[Active figure manifest](../STUDY_B_B4_FIGURES_64_67_VERIFIED_MANIFEST.json). [Compact numerical archive](../../studies/SEEDExchange_StudyB_Integration_v1/outputs/b4_2026-11-28/B4_COMPACT.zip).
