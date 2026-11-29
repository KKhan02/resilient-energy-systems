# B4.1 | Matched inverter placement sensitivity

29 November 2026. B4 compact results independently qualified. Annual trajectories are not independently recovered; do not use aggregate reports as chronological input. This diagnostic uses only original signed B4 sampled active power, exact frozen house profiles, original matched geometry and conditions, fixed hardware and Q=0. No new LP, no annual AC, no new load-only campaign.

## Controlled comparison

For each of 5,432 signed HEAD baseline points (252 configurations, 18 dispatch alternatives), compare MIDDLE and END using exactly the same instantaneous P and household P/Q. MIDDLE is halfway along the topology-specific longest weighted supply-to-house path; END is the farthest house node. Coordinates come from frozen B1 geometry; midpoint coordinates interpolate an unverified straight route. These are topology-relative hypothetical connection locations, not common fixed coordinates across STAR/MST and not proof of available land or electrical connection. A branch split preserves the original branch identifier, conductor calibre, length and impedance per source branch. Check no fallback conductor, same house attachment set, tree topology. Keep head comparison at same site/hour/rating/PF/route/layout. Record all household voltages, inverter voltage and LV extrema, thermal limits, reverse export and AC balance. Preserve original household-based pass criterion for matched comparison; additional all-LV criterion separately checks midpoint/source buses.

Preflight four head regressions and eight placement solves, one per topology/condition stratum. Full job repeats one head maximum-P regression per configuration (252), then 10,864 new placement AC solves. Head regression requires metric parity within 1e-7 absolute units. No rerun of 5,432 head points. Report rescued/lost passes, nonconvergence, voltage and thermal changes; retain adverse results. Q control remains separate to isolate placement; distributed generation, common-coordinate siting, loss-aware chronology and cost are subsequent. Full annual trajectory retrieval still required before annual AC/redispatch.

Protected execution commit 5a85da2cedba497f5b009578d8138074273202a1, pipeline 3129092070, jobs [{"id":18466018970,"name":"study_b_b41_placement","status":"created"},{"id":18466018969,"name":"study_b_b41_preflight","status":"pending"}] at observation. B1 geometry and B3/B4 archives authenticated, same-pipeline preflight artifact gate, no expansion of runner permissions. Archive trace export subject to size limit; no automatic solver repeat if unavailable.




## Independently qualified B4.1, 29 November 2026

Pipeline 3129092070 and qualification pipeline 3129235856 (job 18466868319) passed. 10,864 new placement AC solves all converged; 252 head regressions passed within 1e-7 absolute units. Qualification used no new AC or LP. Maximum active power balance residual 0.0000266016223156 kW. Original head 4,223/5,432 (77.74%); middle 3,546/5,432 (65.28%, correcting earlier 64.58%); end 2,129/5,432 (39.19%). All-LV voltage check middle 3,445/5,432 (63.42%), end 2,129/5,432. Household-only criterion misses 101 middle points. Middle rescued 73 and lost 750; end rescued 2 and lost 2,096. All-LV overvoltage flags middle 1,813, end 3,178; undervoltage 1,123 and 1,158; transformer overload 15 each, no line overload or reverse export. Flags overlap. These are fixed-P, Q=0, matched diagnostic points at three exact cohorts, not annual rates, site approval, independent population samples or grounds to reject hardware. Middle and end remain candidates for controlled Q/P and annual analysis. Prioritize actual B4 hourly archive recovery and loss-aware chronological operation; no repeat of the 18 LPs merely to recover artifacts.

- Figure 68: [PNG](python_figures/68_placement_feasibility.png) · [SVG](python_figures/68_placement_feasibility.svg). Matched head, middle and end sampled household-voltage feasibility; no annual interpretation.
- Figure 69: [PNG](python_figures/revised_layout/69_placement_paired_outcomes.png) · [SVG](python_figures/revised_layout/69_placement_paired_outcomes.svg). Matched lost/rescued passes relative to head; corrected layout.
- Figure 70: [PNG](python_figures/revised_layout/70_placement_constraint_flags.png) · [SVG](python_figures/revised_layout/70_placement_constraint_flags.svg). Overlapping all-LV constraint flags; corrected common y scale.
- Figure 71: [PNG](python_figures/71_inverter_terminal_voltage.png) · [SVG](python_figures/71_inverter_terminal_voltage.svg). Inverter terminal voltage versus fixed instantaneous P; panel y scales differ.

[Original verified manifest](../STUDY_B_B41_FIGURES_68_71_VERIFIED_MANIFEST.json). [Compact numerical archive](../../studies/SEEDExchange_StudyB_Integration_v1/outputs/b41_2026-11-29/B41_COMPACT.zip). Original files retained; 69/70 corrected and verified. No new AC/LP for figure corrections.

[Active figure manifest](../STUDY_B_B41_FIGURES_68_71_ACTIVE_VERIFIED_MANIFEST.json). Synthetic annual archive recovery tests 2/2 passed; original artifact not yet recovered.
