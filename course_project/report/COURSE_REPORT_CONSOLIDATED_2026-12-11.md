# Transformer-constrained community solar PV and battery storage in El Arenal, San Rafael

**SEEDexchange | Resilient Energy Systems | Working consolidated research report (OPEN)**  
11 December 2026 | Evidence cutoff: 683b40c8d0a5fe813b159ab58f89a0a7ffbd099b | Numerical comparison: CR08B/C, optional CR08D

> **FOUNDATION CORRECTION HOLD | LEGACY CONDITIONAL RESULTS ONLY (11 December 2026).** This report predates corrected modeling of whole-household 120 V line-to-neutral service. Its network-dependent voltage, loading, losses, feasibility, reserve and economic conclusions are legacy conditional, not current engineering recommendations. The actual household terminal assignments, conductor/neutral parameters, transformer data (especially 3 kVA), device ratings and corrected network model require reconciliation. See [mandatory correction notice](../handover/FOUNDATION_CORRECTION_2026-12-11.md). No new scientific runs, sizing selection or final-report claims pending corrected model validation. The figures and earlier results below are retained for comparison, not approved for final presentation.

## Abstract

This study evaluates shared photovoltaic generation and modular batteries within five existing distribution-transformer territories in El Arenal, Colombia. It compares grid-only, PV-only and PV+BESS operation for 34 modeled households using hourly 2025 demand and solar profiles, two household assignments, two network conditions and matched surplus-export and zero-export policies. The inverter operating limit is tied to each transformer rating. The reference STAR portfolio reduces grid imports by approximately 31% with PV alone and 40% with storage. Four of ten modeled geometry/cohort cases exhibit transformer loading above nameplate even without PV. The frozen A0 battery design retains 19 reference screen-exceedance territory-hours; hypothetical A1 passes all five territories under the original reference screens but has little operating margin. Conditional 24-hour upstream-outage service covers approximately 46–47% of mean reference energy demand with batteries; no complete community-wide 24-hour start is found. Storage economics depend on import tariff, export remuneration and omitted installation costs. The independent offline audit authenticates all 20 annual archives and reproduces 876,000 hourly records and 3,447 original screen exceedances. Results establish modeled performance, not field feasibility, actual outage probabilities or procurement approval.

## 1. Research question, objectives and boundaries

How much can transformer-constrained shared PV and modular storage reduce purchased electricity and improve conditional resilience while maintaining modeled network operating limits, and what trade-offs arise for investment and operation?

The study evaluates annual energy and electrical constraints, compares discrete storage choices, assesses conditional outage energy adequacy and examines economic and governance conditions. The unit of design is an existing transformer territory, not a single combined community power plant. The 34-household comparison excludes support house H08 using the authoritative H08-to-profile-25 mapping. A0 is a provisional mapped assignment; A1 is a hypothetical nearest-transformer reassignment of three households, H03 and H06 to 113699 and H13 to 85398. Only three of the 34 attachments have definite evidence. Shared 92395 has alternative STAR and MST modeled routes; these are mutually exclusive and not surveyed. The primary presentation uses STAR without adopting it as an approved construction plan.

![Figure 1. Original A0 versus A1 mapped LV territories](../../case1/professor_walkthrough/12_Geographic_Assignment_and_Routing/01_A0_A1_mapped_LV_territories.png)

Original Stage 12 map restored. Mapped EPM LV backbone is distinct from assumed service connections. Support-only infrastructure may appear as context; 34 active households remain the comparison population.

**Interpretation.** The geographic association changes household demand per kVA. A1 is not an optimization of load balance. No PV expansion, transformer reinforcement, new LV network design, critical-load fractions, measured outage probability, or dynamic protection qualification is included. The broader research programme is separate.

![Research development and reduced course scope](../figures/F15_research_progression.svg)

The progression above distinguishes historical investigation from the current course design and identifies unresolved objectives. [Live objective register](../studies/COURSE_OBJECTIVE_COMPLETION_REGISTER.md).

## 2. Inputs, assumptions and reproducible methodology

| Input or modeling assumption | Basis and limitation |
|---|---|
| Demand | 34 distinct synthetic hourly 2025 profiles; 1,898 kWh/year each, 64,532 kWh/year total. Historical seasonal profiles and stochastic diversity, not measured household traces; homogeneous annual demand. |
| Solar | NASA POWER 2025 LST, 8,760 aligned timestamps, 1,773.009 kWh/m² annual GHI. A common normalized modeled PV yield, not measured local output. |
| Transformers | Four 5 kVA and one 3 kVA existing ratings from EPM evidence; provisional attachments, impedance and balanced network representation. |
| PV | 435 W modules, 12 per 5 kVA territory and seven per 3 kVA territory. Inherited DC/AC ratios 1.044 and 1.015; exact approval and string compatibility unresolved. |
| Battery | 5.12 kWh/module, physical SOC floor 20%; reserve levels 20/40/60%, causal HOLD or RELEASE; 95% inverter efficiency and approximately 0.9747 one-way battery efficiency in proxy. |
| Power proxy | 2.24 kW per module from 44.8 V × 50 A, device-capped battery port up to 5.376 kW at 44.8 V × 120 A for candidate 5 kVA inverter. Exact SKU, phase and BMS compatibility open. |
| Dispatch | PV serves local demand first, then storage, then surplus export; matched zero export; no grid charging, battery export or nighttime inverter Q. |
| Network conditions | Reference PF 0.98 / route factor 1.0; severe PF 0.95 / factor 1.6. Balanced AC proxies, not surveyed phase allocation. |
| Electrical screens | 0.95–1.05 pu all-bus voltage; transformer and line loading ≤100%; original numerical tolerances 10⁻⁶ pu and 10⁻⁴ percentage points. Export policy tested. These are research screens. |
| Outage | 24-hour non-wrapping upstream-loss starts, actual pre-hour SOC, full household demand, no precharge; ideal energized grid-forming source as conditional proxy. Grid-following without local source supplies zero. |
| Economics | Stored Colombian price register and illustrative flat tariff/export sensitivities. No actual household billing, approved export compensation or complete installation quote. |

![Figure 2. Frozen demand and solar resource](../figures/F02_demand_resource.svg)

**Interpretation.** The mean hourly demand peaks at 19:00, outside the main solar production period. November has the highest mean daily synthetic demand and comparatively low irradiation. The seasonal mismatch matters for both imports and conditional backup.

### 2.1 Calculation sequence

CR03A/B uses a historical perfect-foresight energy-envelope screen of discrete batteries. CR08A freezes candidates by minimizing modeled exceedances, then imports, then lower reserve among the historical choices. This is a feasibility-first selection, not an economic optimum. CR08B runs causal chronological dispatch and a fresh balanced AC replay for all hours; the support controller and final AC evaluation use the same physical proxies. CR08C computes actual-SOC outage scenarios and sample static island AC checks. CR08D evaluates optional extra battery energy to protect reserve without reselection. CR04 historical perfect-foresight outcomes are retained but superseded by CR08B for final causal screen comparisons.

For each hourly interval, the stored battery energy evolves as E_next = E_start + η_bat × P_charge × Δt − P_store_withdrawal × Δt. Discharged DC power is η_bat × P_store_withdrawal. At the modeled PCC, net import minus export equals demand minus inverter AC supply plus modeled active network losses within the solver residual. Annual import reduction is (I_grid − I_case)/I_grid. Screen hours count the union of voltage, loading, export or convergence failures for each trajectory; territory-hour sums need not correspond to distinct clock hours. Conditional ENS is the sum of unserved energy over each 24-hour start; energy served percentage is total served energy divided by total demanded energy over the uniform set of starts. Full community service means all five territories can serve their demand simultaneously; a single territory with zero complete starts bounds the community result at zero.

## 3. Baseline network state and sizing

![Figure 3. Baseline peak transformer loading](../figures/F03_baseline_loading.svg)

Four cohort cases exceed the transformer nameplate screen under grid-only demand: A0_106039 (123.87%), A1_106039 (113.88%), A1_113699 (109.14%) and A0_94022 (102.55%). A1_94022 instead exhibits baseline voltage exceedances despite loading below 100%. Plausible explanations for overload include uncertain attachments, synthetic peak coincidence and actual overload. EPM metering and verified connections are needed to distinguish them. PV cannot remove evening peaks without adequate coincident storage discharge.

![Figure 4. Historical energy-envelope sizing curves](../figures/F04_sizing_curves.svg)

The historical energy screen shows diminishing storage returns in heavily loaded territories. A0_85398 self-sufficiency increases from 39.68% at B0 to 76.13% at B4; A0_106039 rises only from 26.34% at B1 to 26.39% at B4 and its B0 energy-envelope case is infeasible. These are sizing-screen results rather than final causal AC results.

### 3.1 Frozen transformer-specific hardware and controller choices

| Territory | Homes | kVA | PV kWp | Modules / kWh | Policy | Homes/kVA |
| --- | --- | --- | --- | --- | --- | --- |
| A0_106039 | 12 | 5 | 5.220 | 3 / 15.36 | RELEASE R60 | 2.40 |
| A0_113699 | 4 | 3 | 3.045 | 2 / 10.24 | HOLD R20 | 1.33 |
| A0_85398 | 4 | 5 | 5.220 | 3 / 15.36 | HOLD R20 | 0.80 |
| A0_94022 | 10 | 5 | 5.220 | 2 / 10.24 | RELEASE R60 | 2.00 |
| A1_106039 | 11 | 5 | 5.220 | 1 / 5.12 | RELEASE R60 | 2.20 |
| A1_113699 | 6 | 3 | 3.045 | 1 / 5.12 | RELEASE R60 | 2.00 |
| A1_85398 | 5 | 5 | 5.220 | 3 / 15.36 | HOLD R20 | 1.00 |
| A1_94022 | 8 | 5 | 5.220 | 3 / 15.36 | RELEASE R60 | 1.60 |
| SHARED_92395 | 4 | 5 | 5.220 | 3 / 15.36 | HOLD R20 | 0.80 |

Shared 92395 appears once here and once per portfolio. A0 and A1 each contain 34 households, 55 panels and 23.925 kWp aggregate bookkeeping capacity. A0 uses 13 modules (66.56 kWh nominal); A1 uses 11 (56.32 kWh). Nameplate capacity above the 20% physical floor is 53.248 and 45.056 kWh, respectively, before losses and normal reserve restrictions. Actual available backup energy depends on the pre-hour SOC, device power and control.

### 3.2 Historical joint investment optimization and AC-aware screening

The original 6,840-task PyPSA/Linopy study covered 12 synthetic household configurations and five hypothetical transformer ratings (5, 10, 15, 20 and 25 kVA). It chose integer PV and battery counts, inverter rating, battery power and hourly dispatch under perfect foresight. 6,820 tasks found energy-screen optima; 20 were infeasible. The original 90% algebraic PCC loading screen, fixed load PF, zero-export policy and historical USD cost basis are distinct from the final course model. These cases are the methodological starting point, not the current approved design domain.

![Historical 6,840-task sampled Pareto evidence](../figures/F12_historical_joint_optimization_frontiers.svg)

All 6,820 solved task points are included, with 1630 sampled nondominated objective records calculated separately by household configuration and assumed transformer rating. The 20 infeasible records are retained in the original table but have no objective pair to plot. The plotted frontier is sampled, not an exhaustive continuous mathematical frontier; overlapping tasks are intentional. [Full original data](../../case1/studies/pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv), [frontier data](../results/course_synthesis_2026-12-11/historical_sampled_frontier.csv), [coverage by case and rating](../results/course_synthesis_2026-12-11/historical_frontier_coverage.csv). The historic 5 kVA per-household facets and selection tiers are preserved in [frontier reuse](../../case1/studies/household_frontier_reuse_v1/README.md).

The historical AC-aware campaign merged 6,339 distinct hardware configurations and queued 1,214 mapped/hardware-screen-ready candidates, not 1,214 proven feasible designs. Only three original designs had complete dispatch trajectories saved. The next steps were manufacturer-SOC constrained fixed-hardware annual redispatch, independent nodal AC replay and SOC-consistent corrections. In the seven-house 94022 demonstration, four original 0.97–1.03 pu violations became zero after complete-year feedback; minimum voltage improved from 0.968184 to 0.970099 pu and peak transformer loading fell from 62.29% to 58.58% at unchanged modeled annual cost (USD 2,810.01 before network losses). This historical 26-panel/5-module/7.6 kVA case exceeds the current course hardware boundary and is not a course recommendation. See [AC-aware walkthrough](../../case1/professor_walkthrough/09_AC_Aware_Redispatch/README.md), [campaign screening](../../case1/professor_walkthrough/10_Campaign_Equipment_Feasibility/README.md) and [territory sizing frontiers](../../case1/professor_walkthrough/16_StudyA_Annual_Evidence_Closure/python_figures/42_territory_sizing_frontiers.png).


![Historical A1 original versus AC-aware corrected reference schedules](../../case1/professor_walkthrough/13_Annual_AC_Corrections_and_Conditional_Retrofit/01_A1_acaware_reference_comparison.png)

![Historical nine-factor A1 AC-aware sensitivity](../../case1/professor_walkthrough/13_Annual_AC_Corrections_and_Conditional_Retrofit/02_A1_nine_factor_acaware_sensitivity.png)

These earlier figures show the original-network historical schedule corrections and PF/length sensitivity, not the final CR08B hardware or causal annual results. Stage 13's 432 historical scenarios yielded 376 passing and 56 failing on the original network assumptions after validated redispatch; its separate hypothetical five-edge retrofit is excluded from the reduced course design. See [Stage 13 source boundary](../../case1/professor_walkthrough/13_Annual_AC_Corrections_and_Conditional_Retrofit/README.md).

The reduced course domain fixes PV and inverter ratings by transformer, compares discrete storage, then applies causal reserve controllers and fresh chronological AC checks (Sections 4–5). It is incorrect to call all 6,840 historical tasks AC validated or to infer a final course Pareto optimum from them. The final course economic/AC/resilience frontier across every eligible discrete choice is still an open analysis; the frozen design is feasibility-first.

## 4. Annual connected performance

### 4.1 Transformer-level comparison

Reference, export-enabled, STAR at 92395. Imports and exports in kWh/year, transformer maxima in percent of nameplate; final column gives original screen counts for reference and severe BESS operation.

| Territory | Grid import | PV import | BESS import | PV export | BESS export | Grid peak % | BESS peak % | BESS min pu | Ref / severe exceedance h |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A0_106039 | 23441 | 17570 | 17360 | 221 | 1 | 123.87 | 115.888 | 0.9444900 | 14 / 83 |
| A0_113699 | 7829 | 5160 | 4341 | 856 | 0 | 72.40 | 72.396 | 0.9694062 | 0 / 0 |
| A0_85398 | 7928 | 4803 | 2195 | 2893 | 167 | 43.53 | 61.980 | 0.9702117 | 0 / 0 |
| A0_94022 | 19605 | 14018 | 13623 | 488 | 74 | 102.55 | 100.698 | 0.9384599 | 5 / 104 |
| A1_106039 | 21464 | 15724 | 15515 | 342 | 124 | 113.88 | 99.995 | 0.9580317 | 0 / 4 |
| A1_113699 | 11749 | 8482 | 8271 | 277 | 56 | 109.14 | 99.983 | 0.9500171 | 0 / 0 |
| A1_85398 | 9858 | 6151 | 3972 | 2319 | 43 | 52.97 | 59.454 | 0.9642842 | 0 / 0 |
| A1_94022 | 15670 | 10618 | 9831 | 1002 | 179 | 82.86 | 80.300 | 0.9499993 | 0 / 1 |
| SHARED_92395 | 7917 | 4788 | 2192 | 2888 | 176 | 43.33 | 54.470 | 0.9698827 | 0 / 0 |

A0_85398 and shared 92395 gain around 2.6 MWh/year of additional import reduction from storage relative to PV alone. A0_106039 gains only about 210 kWh/year while transformer peak loading remains 115.89%. This distinguishes energy shifting on lightly loaded sites from peak support on constrained sites. A1_106039 meets the reference screen at 99.995% peak loading but retains four severe exceedance hours. A1_94022 reference voltage of approximately 0.9499993 pu passes only with the original numerical tolerance.

### 4.2 Portfolio results

| Assignment | Condition | Configuration | Import kWh | Export kWh | Curtailed DC kWh | Territories passing /5 | Exceedance territory-h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 | REFERENCE | Grid only | 66720 | 0 | 0 | 3 | 110 |
| A0 | REFERENCE | PV only, export | 46339 | 7345 | 0 | 3 | 110 |
| A0 | REFERENCE | PV only, zero export | 46652 | 0 | 8098 | 3 | 110 |
| A0 | REFERENCE | PV+BESS, export | 39710 | 419 | 0 | 3 | 19 |
| A0 | REFERENCE | PV+BESS, zero export | 39730 | 0 | 464 | 3 | 19 |
| A0 | SEVERE | Grid only | 66889 | 0 | 0 | 3 | 421 |
| A0 | SEVERE | PV only, export | 46484 | 7322 | 0 | 3 | 419 |
| A0 | SEVERE | PV only, zero export | 46819 | 0 | 8098 | 3 | 419 |
| A0 | SEVERE | PV+BESS, export | 39870 | 413 | 0 | 3 | 187 |
| A0 | SEVERE | PV+BESS, zero export | 39890 | 0 | 458 | 3 | 187 |
| A1 | REFERENCE | Grid only | 66658 | 0 | 0 | 2 | 25 |
| A1 | REFERENCE | PV only, export | 45763 | 6829 | 0 | 2 | 25 |
| A1 | REFERENCE | PV only, zero export | 46078 | 0 | 7554 | 2 | 25 |
| A1 | REFERENCE | PV+BESS, export | 39782 | 578 | 0 | 5 | 0 |
| A1 | REFERENCE | PV+BESS, zero export | 39813 | 0 | 643 | 5 | 0 |
| A1 | SEVERE | Grid only | 66817 | 0 | 0 | 1 | 86 |
| A1 | SEVERE | PV only, export | 45895 | 6804 | 0 | 1 | 86 |
| A1 | SEVERE | PV only, zero export | 46235 | 0 | 7554 | 1 | 86 |
| A1 | SEVERE | PV+BESS, export | 39936 | 576 | 0 | 3 | 5 |
| A1 | SEVERE | PV+BESS, zero export | 39969 | 0 | 643 | 3 | 5 |

![Figure 5a. Annual imports](../figures/F05a_imports.svg)

![Figure 5b. Annual exports](../figures/F05b_exports.svg)

Reference PV-only imports fall by 30.5% (A0) and 31.3% (A1) compared with grid-only; PV+BESS reduces imports by 40.5% and 40.3%, respectively. Under zero-export constraints, storage reduces curtailed PV from 8,098 to 464 kWh DC/year (A0) and 7,554 to 643 kWh DC/year (A1). Under surplus export, modeled curtailment is negligible; this does not establish that a smaller PV array would perform identically.

![Figure 6. Electrical screen exceedances](../figures/F06_screen_exceedances.svg)

Reference A0 BESS has 19 screen-exceedance territory-hours, concentrated at 106039 and 94022; A1 has zero with numerical tolerance. Severe BESS has 187 and 5, respectively. Shared 92395 MST has 138 severe BESS exceedance hours per export policy, unlike STAR. That geometry result is conditional on modeled line routes and does not approve any construction.

### 4.3 Operating margin and verification

![Figure 7. Hourly threshold sensitivity](../figures/F07_hourly_margins.svg)

The independent offline readback authenticated 20/20 annual archives and 100/100 trajectory members, reproduced 876,000 converged records, 50 trajectories meeting all original screens and 3,447 screen-exceedance trajectory-hours. Twelve rounded annual summary quantities were reconciled using a common sorted fingerprint. Strict comparison without solver tolerance yields 3,467 combined exceedances. Across the campaign there are 5,916 hours above 90% transformer loading, 1,046 above 100%, 86,994 below 0.97 pu, 2,839 below 0.95 pu and 23 below 0.93 pu. No values are below 0.90 pu or above 1.03 pu. Reference A0 and A1 export BESS portfolios have 315 and 151 territory-hours above 90%, and 2,878 and 1,998 below 0.97 pu. These are alternative research thresholds, not verified Colombian regulatory requirements. The calculation independently checks stored numerical consistency, not the physical accuracy of the underlying network or demand.

## 5. Conditional outage adequacy and reserve trade-off

Reference STAR export-enabled BESS, 8,737 equal-weighted non-wrapping 24-hour starts per territory.

| Territory | Mean served % | Mean ENS kWh | Full 24 h starts /8737 | Stored-energy cycles/year | Worst month / served % |
| --- | --- | --- | --- | --- | --- |
| A0_106039 | 33.86 | 41.28 | 0 | 16.2 | 11 / 21.6 |
| A0_113699 | 45.65 | 11.31 | 0 | 90.4 | 11 / 36.9 |
| A0_85398 | 75.11 | 5.18 | 1379 | 189.3 | 2 / 61.5 |
| A0_94022 | 38.11 | 32.18 | 0 | 45.7 | 11 / 27.7 |
| A1_106039 | 31.61 | 39.12 | 0 | 48.2 | 11 / 24.8 |
| A1_113699 | 36.58 | 19.79 | 0 | 48.5 | 11 / 29.7 |
| A1_85398 | 61.69 | 9.96 | 47 | 159.0 | 11 / 49.8 |
| A1_94022 | 53.61 | 19.30 | 6 | 59.0 | 11 / 43.6 |
| SHARED_92395 | 74.99 | 5.20 | 1393 | 188.2 | 2 / 61.2 |

Equivalent nominal discharge cycles are stored-energy withdrawals divided by nominal battery capacity, not measured degradation or manufacturer cycle life.

![Figure 8. Monthly conditional outage adequacy](../figures/F08_monthly_outage.svg)

Reference A0/A1 mean energy served is 46.19%/47.19%, corresponding to 95.15/93.37 kWh mean ENS per 24-hour community start. Severe served fractions are 44.91%/47.04%. November is worst at portfolio level for both assignments: reference mean service 34.76%/38.23%; July is best at 62.44%/62.70%. There are no complete 24-hour community starts in the frozen comparison. Individual lightly loaded territories do have complete starts, as shown above. A 5.22 kWp territory produces about 16.5 kWh AC/day on annual average, compared with about 5.20 kWh/day per household. This illustrates the energy imbalance at eight to twelve homes; it is not a universal bound on every possible weather and initial SOC.

The ideal energized GFM case assumes the local source can operate; sampled static island checks are conditional. CR08C2b covers 572 deliberately selected events and 3,541 AC snapshots, not a frequency sample. Reported first limiting mechanisms include energy/DC port (418), inverter kVA (30), voltage (4), no source (100), and 20 full events. No black-start, switching, neutral reference, protection or restoration capability is established.

![Figure 9. HOLD versus RELEASE](../figures/F09_reserve_tradeoff.svg)

All 40 matched HOLD/RELEASE comparisons reduce connected exceedances under RELEASE while increasing mean outage ENS relative to HOLD. Reserve selection therefore requires explicit coordination between peak support and backup.

![Figure 11. Optional protected-reserve sensitivity](../figures/F11_protected_reserve.svg)

CR08D compares additional modules while protecting emergency energy. Five sensitivity batches completed; no final design reselection. At A0_94022, adding a third module reduces reference mean ENS from 32.184 to 28.390 kWh yet retains five reference and 104 severe screen exceedance hours. A0_106039 gains only 0.027 kWh/event from the fifth versus fourth module. These findings do not establish that additional storage eliminates the connected or 24-hour outage constraints.

### 5.1 Grid-connected, GFL outage and conditional GFM island operation

![Grid-connected and islanded model configurations](../figures/F13_grid_connected_gfl_gfm_island.svg)

Grid-connected operation has the upstream source as voltage/frequency reference. The GFL outage comparator has no independently energized reference, so modeled local AC supply is zero, even if DC energy is present. For the conditional GFM case, CR08C2b removes upstream supply and the transformer from the island network, replaces the PQ inverter at the LV head with an ideal energized 1 pu source, and imposes actual household P/Q, line losses, voltage/thermal, inverter kVA and DC energy/port limits. It does not use a slack source to create free energy. A PV-only GFM case remains hypothetical and does not establish battery-less startup. An ideal energized GFM model is not a detailed dynamic controller or transfer validation. [Island method](../studies/CR08C2B_METHOD_2026-12-10.md), [numerical receipt](../results/cr08c2b_pipeline_3180918602/receipt.json), [protection and reconnection assessment](../studies/CR06E_PROTECTION_RECONNECTION_2026-12-09.md).

Across 572 deliberately selected event witnesses there were 418 energy/DC-port first failures, 30 inverter-kVA first failures, four voltage first failures, 100 no-source events and 20 full-service events; 10 prefixes shortened relative to the energy-only calculation. The 3,541 unique AC snapshots all converged. These counts describe the selected cases, not probability. No partial-load continuation after first full-service failure was modeled. Actual utility isolation, safe transfer, grid return and black start require the 13 unresolved gates in Appendix C.

### 5.2 Actual conditional island operating traces

![Two selected conditional island operating witnesses](../figures/F14_island_operation_witnesses.svg)

A0_85398, starting 6 July at 22:00 LST, serves the full 24 hours conditionally under the static island proxy. A1_113699, starting 1 January at midnight, has an energy-only full-service prefix of two hours, reduced to one hour when the electrical model and loss-adjusted battery energy are included. The second interval fails the energy/DC-port screen. After that failure the model does not continue partial-load dispatch or restore the source; blank records are not zero demand or a demonstrated outage duration. The plots display the stored-energy coordinate, not physical SOC percent, and the reported available AC quantity, not an independently specified inverter capacity. Both witnesses use the frozen full household demand. [Exact 48 selected hourly records](../results/course_synthesis_2026-12-11/island_operation_witnesses.csv), [source snapshot records](../results/cr08c2b_pipeline_3180918602/island_snapshots.csv).

### 5.3 Duration-dependent conditional resilience

![Conditional resilience across six interruption durations](../figures/F16_outage_duration_sweep.svg)

The original 24-hour candidate is extended to 4, 8, 12, 24, 48 and 72 hours. Reuse 100 authenticated CR08B annual trajectories and actual pre-hour SOC; for duration D there are 8760-D+1 independent nonwrapping starts. All five configurations, ten geometry/cohort cases, two conditions and both export comparators where applicable are retained. The vectorized chronological energy model independently matches scalar replay in 2,828 checks. The original 24-hour summary is reproduced for all 100 trajectories (900 scalar summary comparisons, largest absolute rounded difference 4.99e-9; all 100 source member hashes match). New results: 5,239,800 trajectory-events, 600 territory-duration summary rows and 240 portfolio-duration rows; portfolio exact common-clock full-service intersection, not an independence approximation. GFL without forming source supplies zero. The ideal energized GFM energy proxy permits energy-limited partial service and does not model actual island restart after energy failure. No new island AC or LP. No repeated-outage recovery, real failure probabilities or actual outage frequency.

| Duration (h) | Starts per territory | A0 mean ENS | A1 mean ENS | A0 served % | A1 served % | A0 complete community starts | A1 complete community starts |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 8757 | 10.53 | 10.41 | 64.28 | 64.68 | 1448 | 1208 |
| 8 | 8753 | 26.75 | 25.98 | 54.60 | 55.92 | 364 | 278 |
| 12 | 8749 | 43.55 | 42.30 | 50.73 | 52.15 | 4 | 0 |
| 24 | 8737 | 95.15 | 93.37 | 46.19 | 47.19 | 0 | 0 |
| 48 | 8713 | 198.35 | 196.26 | 43.91 | 44.50 | 0 | 0 |
| 72 | 8689 | 301.59 | 299.18 | 43.15 | 43.60 | 0 | 0 |

Reference STAR export BESS, ENS in kWh/event. A0 has more complete short-duration community starts despite A1's slightly higher average served energy. Long durations require chronological PV recharge and finite battery energy rather than extrapolating 24-hour averages. See [territory results](../results/course_duration_sweep_2026-12-11/territory_duration.csv), [portfolio results](../results/course_duration_sweep_2026-12-11/portfolio_duration.csv), [executed method](../workflows/independent_duration_sweep.py) and [parity receipt](../results/course_duration_sweep_2026-12-11/PARITY_READBACK.json). The island AC, reserve recovery and duration-sensitive cost comparisons are open.

### 5.4 Extended continuous interruptions and bounded staggered-outage pilot

![Extended outage duration and staggered recovery gaps](../figures/F18_extended_outages_and_recovery_gaps.svg)

The six additional continuous durations are 96, 120, 168, 240, 336 and 720 hours; the 72-hour checkpoint is repeated for parity. All 100 CR08B source members and 20 outer ZIP hashes match the previous authenticated audit. The 700 territory and 280 portfolio summaries contain 5,957,500 trajectory-events including the 72-hour regression; 1,100 prior 72-hour summary comparisons agree (maximum rounded absolute delta 4.71e-8). The two campaigns together pass 4,400 scalar/vector comparisons. Nonwrapping eligible start clocks and actual initial SOC are retained; the 30-day case is a hypothetical extreme, not an observed interruption. This is energy-only, not island AC or dynamic qualification.

| Duration (h) | Starts per territory | A0 mean ENS (kWh) | A1 mean ENS (kWh) | A0 served % | A1 served % |
|---:|---:|---:|---:|---:|---:|
| 72 | 8689 | 301.59 | 299.18 | 43.15 | 43.60 |
| 96 | 8665 | 404.83 | 402.10 | 42.77 | 43.15 |
| 120 | 8641 | 508.11 | 505.07 | 42.53 | 42.88 |
| 168 | 8593 | 714.69 | 711.03 | 42.27 | 42.56 |
| 240 | 8521 | 1024.70 | 1020.10 | 42.06 | 42.32 |
| 336 | 8425 | 1438.46 | 1432.59 | 41.91 | 42.15 |
| 720 | 8041 | 3105.24 | 3094.69 | 41.55 | 41.75 |

Reference STAR export BESS. No complete community-wide event for any listed duration. A0 and A1 approach approximately 42% mean energy adequacy as recurring PV availability dominates initial battery energy. The severe 30-day percentages are 41.51% and 41.75%.

**Repeated-interruption pilot.** Five masks hold total outage exposure at 72 hours: three 24-hour outages separated by 2, 6, 12 or 24 grid-connected hours, or six 12-hour outages separated by six grid-connected hours. The elapsed span differs, so outage demand and solar exposure also differ. Compare each pattern to continuous 72-hour events on the same eligible starting clocks. No SOC reset, precharging or grid charging. Restoration gaps use the qualified PV-first energy rule with the frozen reserve target held (R20 or R60); this is NOT a fresh current-state AC-aware RELEASE controller or transfer replay. The grid supplies residual demand during gaps. A matched-clock physical-floor gap comparator isolates the effect of conserving normal reserve. Across 40 BESS trajectories, 200 territory and 80 portfolio results cover 1,733,080 primary staggered trajectory-events plus the same number of analytical floor-gap comparisons. Both policies use the same gap masks; exact common-clock community intersections, no independence assumption.

| Pattern | A0 mean ENS reduction (kWh) | A1 mean ENS reduction (kWh) | A1 starts with higher ENS (%) | A1 mean net gap stored-energy gain (kWh) |
|---|---:|---:|---:|---:|
| 3 × 24 h, 2 h gaps | 0.32 | 0.65 | 43.68 | 0.68 |
| 3 × 24 h, 6 h gaps | 0.97 | 1.93 | 42.18 | 2.04 |
| 3 × 24 h, 12 h gaps | 1.93 | 3.84 | 38.85 | 4.06 |
| 3 × 24 h, 24 h gaps | 3.72 | 7.15 | 34.57 | 7.79 |
| 6 × 12 h, 6 h gaps | 2.44 | 4.71 | 44.87 | 4.91 |

For A1, three 24-hour interruptions with two 24-hour gaps improve mean energy served from 43.55% to 44.89% (1.35 percentage points) and reduce ENS by 7.15 kWh. At identical staggered clocks, retaining the normal reserve reduces mean ENS by 6.91 kWh versus the physical-floor gap comparator, but buys energy from the grid during restoration. Total mean gap grid import in this A1 case is 213.18 kWh over 48 restored hours; it is not battery charging from the grid. In 34.57% of eligible starts, staggered ENS exceeds continuous ENS because different hours are interrupted. The largest reference territory mean benefit in that pattern is A1_94022: 4.72 kWh/event and 3.79 percentage points. R20 HOLD territories show negligible average reserve-policy benefit. No pattern produces complete service across all 72 outage hours. Retain the bounded staggered pilot as informative for reserve management, rather than undertake an unrestricted mask sweep. Recovery with the original AC-aware controller, grid-connected margin during gaps, repeated event recovery and island AC remain OPEN.

[Extended territory](../results/course_extended_outages_2026-12-11/territory_extended.csv) · [extended portfolio](../results/course_extended_outages_2026-12-11/portfolio_extended.csv) · [staggered territory](../results/course_extended_outages_2026-12-11/territory_stagger.csv) · [staggered portfolio](../results/course_extended_outages_2026-12-11/portfolio_stagger.csv) · [method](../results/course_extended_outages_2026-12-11/METHOD.md) · [receipt](../results/course_extended_outages_2026-12-11/receipt.json).

## 6. Economic comparison

### 6.1 Grid energy expenditure before equipment and financing

For the matched portfolio, C_grid = import × import price − export × export credit. Savings are the difference to the corresponding grid-only case. This is an annual flat-price proxy excluding fixed charges, tax treatment, household allocation, asset financing, replacement, O&M and installation. It is not a calculated customer bill. The 120-row [operating-cost sensitivity](../results/course_synthesis_2026-12-11/whole_system_grid_energy_cost_sensitivity.csv) covers all 20 STAR portfolio outcomes and three previously studied import proxies with two export credits.

Reference, illustrative 500 COP/kWh export credit, figures in million COP/year. Column headings 454.2 and 1062.8 are import proxies in COP/kWh.

| Assignment | Configuration | Net energy cost, 454.2 | Net energy cost, 1062.8 | Saving at 1062.8 |
| --- | --- | --- | --- | --- |
| A0 | Grid only | 30.304 | 70.910 | 0.000 |
| A0 | PV only, export | 17.375 | 45.577 | 25.333 |
| A0 | PV only, zero export | 21.189 | 49.582 | 21.328 |
| A0 | PV+BESS, export | 17.827 | 41.995 | 28.915 |
| A0 | PV+BESS, zero export | 18.045 | 42.225 | 28.685 |
| A1 | Grid only | 30.276 | 70.845 | 0.000 |
| A1 | PV only, export | 17.371 | 45.222 | 25.622 |
| A1 | PV only, zero export | 20.929 | 48.972 | 21.872 |
| A1 | PV+BESS, export | 17.780 | 41.992 | 28.853 |
| A1 | PV+BESS, zero export | 18.083 | 42.313 | 28.531 |

The reduction in grid expenditure is not net profit. For example, reference A0 PV-only with export avoids about 25.33 M COP/year of modeled net grid energy expenditure at the high import proxy; storage adds only about 3.58 M COP/year before battery costs. With the lower tariff and the same export credit, adding storage can raise net grid energy expenditure by reducing export revenue.

### 6.2 Priced equipment and incremental storage economics

| Configuration | Panels | Batteries | Priced subtotal, M COP |
|---|---:|---:|---:|
| PV-only A0 or A1 | 55 | 0 | 30.969–32.152 |
| PV+BESS A0 | 55 | 13 | 112.647–113.830 |
| PV+BESS A1 | 55 | 11 | 103.047–104.230 |

The register uses comparable PV modules 332,491–354,000 COP, four 5 kW PV-only inverters at 3,170,530 COP or four 5 kW hybrid candidates at 7,990,000 COP, and batteries at a 4,800,000 COP/module proxy. Both 3 kVA inverter prices, mounting, cabling, protection, metering, installation, taxes normalization, O&M and LV work remain unresolved. These subtotals are not complete installed CAPEX or a binding quotation. A1 saves two battery modules (9.6 M COP in listed prices) but reconnection is unpriced.

![Figure 10. Incremental battery economics](../figures/F10_tariff_economics.svg)

The existing lifecycle battery-only proxy is 426,951 COP/module/year (25 years, 6%, replacement in year 20, linear salvage). At 1,062.8 COP/kWh import and 500 export credit, incremental annual battery benefits are −1.968 M COP (A0) and −1.466 M COP (A1). With zero export credit but export allowed, benefits are +1.495/+1.660 M COP; with zero export +1.806/+1.962 M COP. Eight of 36 tariff sensitivity rows are positive. All rows at the 454.2 and 567.75 import proxies are negative. The incremental battery calculation does not price the inverter upgrade or all project assets; omitted costs can change the sign. No household subsidy eligibility, profitability, installed NPV, LCOE or payback claim follows.

### 6.3 Backup-capable versus grid-following operation: conditional economic comparison

For identical frozen PV/BESS hardware and identical grid-connected dispatch, the modeled outage service difference is due to the presence of a functioning local voltage reference; no additional grid-connected savings are attributed to GFM. Reference/severe STAR, BESS export, conditional equal-start weighting:

| Assignment | Condition | GFL ENS kWh/event | Ideal GFM ENS kWh/event | Avoided ENS kWh/event |
|---|---|---:|---:|---:|
| A0 | REFERENCE | 176.81 | 95.15 | 81.66 |
| A0 | SEVERE | 176.81 | 97.40 | 79.41 |
| A1 | REFERENCE | 176.81 | 93.37 | 83.44 |
| A1 | SEVERE | 176.81 | 93.64 | 83.17 |

Let ΔC be incremental annualized backup capability cost (inverter feature difference, approved isolation, protection, metering, installation, incremental O&M and replacement), n the number of equivalent 24-hour interruption events/year, and V the economic value per kWh of avoided ENS. The illustrative break-even is V = ΔC/(n × avoided ENS per event). Because observed interruption frequency, duration mix, value of lost load and exact matched GFL/GFM hardware costs are unknown, an installed lifecycle comparison is not yet possible. The [12-row normalized sensitivity](../results/course_synthesis_2026-12-11/gfl_gfm_break_even_normalized.csv) uses one, five and ten hypothetical equivalent 24-hour events/year and reports COP/kWh per 1 million COP/year incremental cost. These are arithmetic scale examples, not adopted site frequencies or outage probabilities. Actual AC-constrained partial energy benefit is not established by the bounded full-service-prefix study. The energy-only avoided ENS is conditional and must not be treated as guaranteed backup delivery. The earlier hybrid versus PV-only listing difference is not an isolated GFM control premium because the devices differ in storage interface and functions. No invented premium, frequency, or value of lost load is assumed.

### 6.4 Actual inverter price evidence and architecture boundary

The 9 December cost register gives Livoltek GT1-5KD1 PV-only grid-following 5 kW at 3,170,530 COP (excludes IVA), Deye SUN-5K-SG01LP1-US 5 kW backup-capable hybrid candidate at 7,990,000 COP (tax unspecified), and the earlier CR01B hardware evidence gives Growatt SPH3000TL BL-US 3 kW hybrid candidate at 8,836,000 COP (tax basis unresolved). The Growatt price was re-read on the supplier page on 11 December. The 5 kW prices are preserved as historical listed-price proxies, not newly confirmed quotations; the exact product pages were inaccessible during current recheck. An indexed Valle Solar listing also identifies a 3.3 kW Livoltek GT1-3K3S1 at 2,197,910 COP; rating and split-phase compatibility are not confirmed, and it is not an approved 3 kVA device. Keep this as a separate review candidate, not an adopted price. The 3 kVA compatible solution and BMS/neutral are still open.

| 5 kW equipment comparison | Listed price COP |
|---|---:|
| PV-only GFL | 3,170,530 |
| Backup-capable hybrid candidate | 7,990,000 |
| Listed difference, before tax normalization | 4,819,470 |
| Four 5 kW sites, difference | 19,277,880 |

This is a PV-only to hybrid hardware/function difference, not a pure GFM control premium. On the *same* compatible hybrid inverter, GFL connected operation with backup disabled versus enabled may require no incremental inverter purchase, but certified transfer, protection, engineering and island permission may still cost money. A matched separate battery-capable GFL product is not yet verified. A conceptual same-device inverter price difference is zero by construction, not evidence that the whole backup system has no incremental cost. A fully comparable installed lifecycle model must include matched storage capability, replacement, taxes, labor, transfer, O&M and applicable outage costs. The current numerical comparison uses identical frozen hardware as a counterfactual and does not demonstrate separate device performance. [Price review evidence](../results/course_duration_sweep_2026-12-11/inverter_architecture_price_review.csv).

As an explicitly incomplete scale calculation using the existing 25-year/6%/15-year inverter replacement and linear salvage assumptions, the 5 kW listed equipment difference annualizes to approximately 505,044 COP/year per site, or 2,020,176 COP/year for four sites (excluding IVA normalization and O&M). Do not attribute this entire amount to GFM. The actual matched GFL/GFM incremental installed cost remains OPEN. For a duration mix, annual avoided ENS = sum over duration classes of (events/year × mean avoided ENS at that duration); multiply by value of lost load only if justified. Use existing 24-hour normalized results as one example, not the sole duration.

### 6.5 Reconstructed discrete candidate trade-off, evidence-tiered

The original reduced-scope sizing campaign contains 44 energy cases (41 optimal energy-screen, three infeasible), with 48 sampled geometry-specific cases (30 passing all 24 sampled points, 18 failing; two policies). The original candidate inventory explicitly records gaps in B0–B6; later protected-reserve and capacity-diagnosis stages are separate. A0_106039 reference analytical minimum usable window for the historical perfect-foresight correction is 11.722357 kWh: B1 and B2 are insufficient, B3 passes the certificate. This does not imply B3 meets causal or severe AC screens. [Energy inventory](../results/course_candidate_tradeoff_2026-12-11/energy_candidate_inventory.csv), [capacity certificate](../results/course_candidate_tradeoff_2026-12-11/A0_106039_capacity_certificate.csv), [coverage](../results/course_candidate_tradeoff_2026-12-11/candidate_coverage.csv).

The BESS-only trade-off matches 40 frozen, 40 protected-reserve and 160 older reserve annual trajectories, yielding 120 candidate pairs across reference/severe (40 fresh frozen/protected pairs and 80 older reserve pairs). Each pair retains exact cohort, geometry, export policy, modules, control and port. The 40 protected-reserve baseline identities reconcile to frozen source SHA, original failure counts, PCC imports and ENS. The 540 tariff/credit combinations use the existing battery lifecycle proxy and grid energy expenditure. Both conditions, mean ENS and full-service counts are retained; all eight objectives are used for conservative sampled nondominance within the same cohort, geometry, policy and price. Older reserve rows have bounded PCC expenditure and are classified separately; protected-reserve raw archives still require independent audit. No installed optimum or hardware reselection.

![Matched cost and resilience trade-offs for protected reserve candidates](../figures/F17_protected_reserve_cost_tradeoff.svg)

| Territory | Modules | Additional partial cost (COP/y) | Reference ENS (kWh/event) | Ref / severe exceedance h | Full reference starts |
|---|---:|---:|---:|---:|---:|
| A1_113699 | 1 | 0 | 19.790 | 0 / 0 | 0 |
| A1_113699 | 2 | 370692 | 17.756 | 0 / 0 | 0 |
| A1_106039 | 1 | 0 | 39.121 | 0 / 4 | 0 |
| A1_106039 | 2 | 325068 | 37.040 | 0 / 4 | 0 |
| A1_94022 | 3 | 0 | 19.298 | 0 / 1 | 6 |
| A1_94022 | 4 | 539095 | 14.109 | 0 / 1 | 88 |
| A1_94022 | 5 | 812023 | 13.298 | 0 / 1 | 419 |
| A0_106039 | 3 | 0 | 41.277 | 14 / 83 | 0 |
| A0_106039 | 4 | 437490 | 35.612 | 14 / 83 | 0 |
| A0_106039 | 5 | 852478 | 35.584 | 14 / 83 | 0 |
| A0_94022 | 2 | 0 | 32.184 | 5 / 104 | 0 |
| A0_94022 | 3 | 426951 | 28.390 | 5 / 104 | 0 |

Reference zero export at 1062.8 COP/kWh, fixed-port alternatives only in table. Positive additional cost is relative to each site's frozen BESS (not PV-only). Only A1_113699 among the five protected-reserve sites passes both reference/severe original screens, both before and after the increment. Other four retain screen failures. A0_106039 B5 offers only 0.02736 kWh/event additional mean ENS improvement over B4 at approximately 415,000 COP/year further partial cost; a duration and VOLL sensitivity is needed before judging the investment. A1_94022 B3/B4/B5 improves outage adequacy but retains severe failure. Across the 20 fresh/protected zero-export pairs, seven satisfy both original screens (includes two port alternatives at A1_113699); this is a count of cases, not sites or approved designs. The older reserve tier has 13 of 40 zero-export pairs passing the original screens, not final independently qualified outcomes.

[Matched candidate conditions](../results/course_candidate_tradeoff_2026-12-11/matched_bess_candidate_conditions.csv), [540 economic scenarios and conservative Pareto classification](../results/course_candidate_tradeoff_2026-12-11/matched_bess_cost_ac_resilience.csv), [reference zero-export comparison](../results/course_candidate_tradeoff_2026-12-11/reference_zero_export_tradeoff.csv), [method and evidence limits](../results/course_candidate_tradeoff_2026-12-11/METHOD.md). More discrete configurations require matched causal annual evidence before a complete reduced-domain frontier can be claimed.

### 6.6 Duration-frequency economic sensitivity

The six-duration frozen STAR PV+BESS energy replay supports normalized backup break-even calculations for both assignments and both conditions. The [72-row duration-frequency sensitivity](../results/course_candidate_tradeoff_2026-12-11/duration_frequency_break_even.csv) uses 1, 5 and 10 hypothetical independent isolated outages per year at each duration. No observed frequency or actual GFM installed premium is assumed. The annual avoided energy proxy is the per-event mean multiplied by hypothetical event count; repeated-event dependency and recovery are not included. Do not mix the six duration classes as if they were all observed. Actual outage value, duration distribution, installed cost and AC-constrained partial service remain open.

## 7. Integrated vulnerability and adaptive capacity

| Exposure / stressor | Sensitivity and modeled impact | Adaptation and remaining evidence |
|---|---|---|
| Upstream interruption | Full-load conditional 24-hour service is incomplete; finite local PV and SOC determine service. | Reserve policy and local storage help conditionally; verified grid-forming capability and transfer/earthing/protection are prerequisites. |
| High demand and limited transformer | Baseline overload predates PV. Heavy cohorts consume most local production during daylight and need evening support. | Verify EPM loading and attachments; agree operating margins and monitor the PCC. A1 is a hypothesis, not a reconnection decision. |
| Severe voltage/PF/route case | Reference headroom is small and severe conditions increase exceedances. | Field measurement and verified impedance/phase data, then evaluate practical control margins. |
| Seasonal resource and demand | November mean portfolio outage service is lowest. | Discuss seasonal reserve scheduling and voluntary demand coordination. These measures are proposed, not newly simulated. |
| Reserve depletion | Peak-support RELEASE reduces connected exceedances at the expense of outage adequacy. | Community and EPM agree on the service objective and reserve policy; monitor SOC and actual interruption outcomes. |
| Economic and social constraints | Costs, subsidy eligibility, contribution shares and ability to maintain common assets are unverified. | Transparent accounting, member participation, agreed costs and benefit allocation, maintenance fund and clear accountability; require community consultation. |

The historical Living Lab governance material identifies physical, social and economic boundaries, locally adapted rules and transparent consumption monitoring as relevant considerations. The earlier El Arenal pilot proposes community ownership, an agreement on representation and cost/benefit sharing, and coordinated monitoring with EPM. These are design proposals rather than established facts about current household circumstances or legal permission. We do not assign numerical social vulnerability rankings or critical-load fractions without evidence.

The practical questions for consultation are: who can participate and under what connection boundary; how should savings, reserve availability and expenses be shared; who maintains the equipment and finances replacement; who authorizes outage priorities; and how can members challenge or revise rules? Establish clear responsibilities for the community, EPM and qualified installers. Affordability and emergency needs require household-level information and consent, not inference from homogeneous modeled electricity use.

## 8. Implementation evidence and limitations

All 13 field/vendor gates remain open: PCC ownership and island permission, connection rules, fault levels, transformer winding/neutral and impedance, actual LV conductors and phases, GFM fault-current envelope, protection coordination, isolation and transfer, earthing, reconnection, black start, DC safety and witnessed commissioning. Exact hardware and Colombian connection requirements require confirmation with EPM and equipment manufacturers. Applicable voltage and loading requirements have not been independently established here; the modeled screens are not a compliance determination.

The synthetic demand and single resource year limit generalization. The controller and AC validator share physical assumptions, so numerical independence does not validate field topology. Annual and conditional outage calculations do not establish subhourly power quality, thermal aging, repeated-outage recovery, dynamic stability, safe islanding or actual interruption frequency. The exact frozen design is not an economic optimum; the slight DC/AC oversizing is an inherited assumption. Field evidence, installed costs and governance assessment remain outside this numerical freeze.

## 9. Conclusions and recommendations

1. Existing transformer limits materially constrain the design. Investigate actual 106039 and 94022 loadings and connections before committing to equipment.
2. Transformer-constrained PV reduces modeled annual grid purchases by roughly 31%. It is a useful candidate for a staged grid-connected pilot, conditional on interconnection approval and measured network margins, not an automatic installation recommendation.
3. Storage raises the import reduction to roughly 40%, with stronger energy-shifting benefit at lightly loaded sites and peak-support value at heavily loaded sites. Neither A0 nor A1 is qualified for unconditional field implementation.
4. Conditional 24-hour whole-community outage service is incomplete under the frozen input year, even with storage. Reserve protection improves some territory outcomes but cannot justify a blanket backup guarantee.
5. Economic attractiveness depends on export settlement, household tariff and full installed costs. A lower quoted component subtotal does not establish a lower installed cost, particularly where reconnection is necessary.
6. Next implementation steps are to verify EPM attachments, metering and requirements, establish community priorities and governance, obtain comparable installed quotations and qualify hardware and protection. The frozen annual and conditional outage comparison is complete, but the explicit reduced-scope cost/AC/resilience trade-off across discrete storage options and matched backup-capable versus GFL lifecycle comparison remain open. Reuse the archived cases first; additional bounded runs require a specific evidence gap and approved scope.

## Evidence and reproduction

- [Frozen course configuration](../config/course.json), [CR08A selection](../studies/CR08A_SELECTION_2026-12-10.md), [CR08B annual replay handover](../handover/CR08B.md).
- [Annual consolidation](../results/cr08c_consolidation_2026-12-10/README.md), [integrated territory and portfolio results](../results/cr08c3_integrated_2026-12-10/README.md), [reserve trade-off](../results/cr08c4_reserve_2026-12-10/README.md), [protected reserve handover](../handover/CR08D.md).
- [Independent archive audit](../results/course_synthesis_2026-12-11/INDEPENDENT_HOURLY_AUDIT.md), [executed audit script](../workflows/independent_cr08b_hourly_audit.py), [input and cost evidence](../results/course_synthesis_2026-12-11/INPUTS_MARGIN_COST_READBACK.md).
- [Component cost register](../config/CR07A_COMPONENT_COST_REVIEW.csv), [13 implementation gates](../config/CR06E_EVIDENCE_GATES.csv), [hardware evidence](../studies/CR06D_HARDWARE_EVIDENCE_2026-12-09.md), [technical vulnerability synthesis](COURSE_VULNERABILITY_SYNTHESIS_2026-12-11.md).
- Course source materials: Dr. Herena Torio, *Previous results*, pp. 3–4, 12–15, 17 (historical demand, governance and minimal grid-connected PV direction); CoGrid Consulting, *Community Energy (CE) Pilot for El Arenal*, pp. 2, 10–13 (proposed governance, ownership and implementation framework, not validation).
- [Independent review disposition](../studies/COURSE_REVIEW_DISPOSITION_2026-12-11.md). [All scientific figures](../figures/README.md).

This report consolidates existing evidence, derives sampled historical frontiers and arithmetic operating-cost and normalized backup sensitivities. No new AC/LP, no new hardware selection, no adopted new physical or tariff assumptions and no change to extended research. Course closeout remains open pending the missing comparison and group review.


## Appendices for group review

[Appendix index and reviewer instructions](appendices/README.md). These are exact review copies of the original course assumption and cost registers and frozen input contracts. Use existing reviewer columns; do not modify executable inputs without approval. Historical assumptions are distinct from current course overrides. Unknown costs stay unknown.

- Appendix A: [CR07A_MODEL_ASSUMPTIONS_REVIEW.csv](appendices/CR07A_MODEL_ASSUMPTIONS_REVIEW.csv)
- Appendix B: [CR07A_COMPONENT_COST_REVIEW.csv](appendices/CR07A_COMPONENT_COST_REVIEW.csv)
- Appendix C: [CR06E_EVIDENCE_GATES.csv](appendices/CR06E_EVIDENCE_GATES.csv)
- Appendix D: [model_assumptions.json](appendices/model_assumptions.json)
- Appendix E: [course.json](appendices/course.json)
- Appendix F: [CR08A_PLAN.json](appendices/CR08A_PLAN.json)
