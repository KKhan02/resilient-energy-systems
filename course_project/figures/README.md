# Current corrected figures, 14 December

[Grid imports](FA54_corrected_imports.svg) and [electrical exceedance territory-hours](FA54_corrected_exceedances.svg) derived from qualified annual summary records. [Source table](../results/course_team_review_2026-12-14/connected_summary.json). Historical F01–F18 below retain their original evidence tiers; AC, storage and outage conclusions are legacy conditional.

# Figures
Publish only from qualified course results.

## CR08D3 | numerical walkthrough
[Verified A1_94022 result interpretation](../handover/CR08D.md#11-december--cr08d3-verified-cr08d4-prepared) and [original summary](../results/cr08d2_pipeline_3185643999/summary.csv). Comparison includes fixed-port M3/M4/M5, conditional ENS, full coverage, connected voltage limitations and import/export trade-offs. Final course figures pending portfolio completion; no figure publication claimed here.

## CR08D4 | numerical walkthrough
[Qualified A0_106039 summary](../results/cr08d2_pipeline_3186267587/summary.csv), [detailed handover](../handover/CR08D.md). M4/M5 reduce ENS 13.73/13.79% versus original; fifth-module marginal gain .02736 kWh/event, zero complete 24h starts, unchanged 14/83 failures per policy. Final figures pending portfolio completion.

## Initial course synthesis | 11 December
[F03 baseline loading](F03_baseline_loading.svg); [F05a imports](F05a_imports.svg); [F05b exports](F05b_exports.svg); [F11 optional protected reserve](F11_protected_reserve.svg). Source CR08C1 summary tables and qualified CR08D summaries. Reference STAR figures; A0 provisional and A1 hypothetical. Four standalone SVGs, remaining essential figures pending.

### Additional course synthesis figures
- [F01_site_associations.svg](F01_site_associations.svg)
- [F04_sizing_curves.svg](F04_sizing_curves.svg)
- [F06_screen_exceedances.svg](F06_screen_exceedances.svg)
- [F08_monthly_outage.svg](F08_monthly_outage.svg)
- [F09_reserve_tradeoff.svg](F09_reserve_tradeoff.svg)
- [F10_tariff_economics.svg](F10_tariff_economics.svg)
Sources: CR03A annual summary, CR08C1 annual summary, CR08C3 portfolio monthly, CR08C4 release_vs_hold, tariff sensitivity CSV, paired house assignments and transformer evidence. No new solver calls. Exact hourly margin figure and demand/resource figure pending.

### F02 source-derived input profiles
[F02 demand and resource](F02_demand_resource.svg), all 8760 aligned timestamps, 34 mapped demand columns, raw NASA GHI. [Method and source tables](../results/course_synthesis_2026-12-11/INPUTS_MARGIN_COST_READBACK.md). 11 standalone SVGs now published; F07 hourly margins pending.


## F07 | Operating margins from independent hourly readback
[F07 hourly margins](F07_hourly_margins.svg) displays strict threshold durations by BESS export trajectory; all 100 cases in [CSV](../results/course_synthesis_2026-12-11/hourly_threshold_counts.csv). All 20 original CR08B ZIPs independently authenticated and read outside runner. No new solver calls. Thresholds not standards; counts overlap. 12 standalone figures now available.


Owner review: original [A0/A1 mapped LV territories](../../case1/professor_walkthrough/12_Geographic_Assignment_and_Routing/01_A0_A1_mapped_LV_territories.png) restored as report Figure 1. [F12 historical sampled frontiers](F12_historical_joint_optimization_frontiers.svg), 6820 solved tasks, 20 infeasible retained in original table. Simplified F01 preserved, superseded in report.

[F13 connected and island modes](F13_grid_connected_gfl_gfm_island.svg), conceptual only. No new solves.

[F14 actual island event traces](F14_island_operation_witnesses.svg): selected 24h and shortened witnesses, actual SOC coordinate, AC required power, voltage and apparent power. Historical Stage 13 original AC correction charts also restored to report.

[F15 research progression (report/poster)](F15_research_progression.svg) and [F16 duration-dependent conditional energy resilience](F16_outage_duration_sweep.svg). New 4–72h energy replay is not a new AC island validation. Graphical quality review remains open.

[F17 protected-reserve cost and outage ENS](F17_protected_reserve_cost_tradeoff.svg), zero export 1062.8 COP/kWh, original reference/severe screens; partial costs only, no new solves.

[F18 extended continuous interruptions and bounded staggered recovery gaps](F18_extended_outages_and_recovery_gaps.svg): 72h to 30 days, same 72 outage-hour stagger masks, conditional energy-only. No original AC recovery qualification.
