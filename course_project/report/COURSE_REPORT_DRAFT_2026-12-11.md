# Transformer-constrained community PV and battery storage in El Arenal

Draft research synthesis | 11 December 2026 | Evidence freeze cf1834cac1cc497daa5c25bd46e7055858833c7b

## Research question and boundary
For El Arenal, San Rafael, assess whether shared PV and modular storage behind each existing transformer can reduce imports, maintain modeled network limits and provide conditional upstream-outage service at reasonable cost. Compare grid-only, PV-only and PV+BESS, not PV expansion or transformer reinforcement. Five independent territories; portfolio sums are bookkeeping, not a common electrical island. A0 is a provisional mapped assignment; A1 is a hypothetical nearest-transformer reassignment of three households, not a verified or approved connection. STAR and MST at 92395 are mutually exclusive proposed routes, not surveyed assets. Only three of 34 household attachments are definite per existing evidence. Reconnection work is unpriced, not free.

![Provisional geographic associations](../figures/F01_site_associations.svg)

## Data and method
34 distinct synthetic hourly demand profiles, each normalized to 1,898 kWh/year (64,532 kWh total); H08 excluded. Hourly diversity is modeled, annual consumption heterogeneity is not. NASA POWER 2025 LST solar resource is modeled rather than measured on site. Existing transformer ratings/coordinates originate from EPM evidence; line routes, impedance and balanced phases are provisional. Reference PF .98 and route factor 1; severe PF .95 and route factor 1.6. Existing modeled PV: 12 × 435 W = 5.22 kWp per 5 kVA transformer, seven × 435 W = 3.045 kWp per 3 kVA transformer. Slight DC/AC oversizing is an inherited assumption, not new approval. In the export-enabled modeled trajectories curtailment/clipping was negligible; this does not prove that reducing PV nameplate would have no effect. 5.12 kWh battery modules; 20% physical SOC floor; R20/40/60, HOLD and RELEASE; causal PV-first, no grid charge or battery export, night Q disabled. Module power proxy 44.8 V × 50 A = 2.24 kW; 5 kVA inverter candidate battery current 120 A implies 5.376 kW at 44.8 V. Parallel current addition and constant low voltage are simplifying assumptions; real BMS, charge limits and exact three-phase vs split-phase equipment unresolved. See [hardware evidence](../studies/CR06D_HARDWARE_EVIDENCE_2026-12-09.md). The CR03A perfect-foresight energy screen is sizing evidence, not final AC qualification. CR08A selected historical candidates lexicographically by fewest exceedances, imports, then lower reserve; not a cost optimum. Different territories use HOLD R20 or RELEASE R60; report controller per candidate. Final CR08B uses causal dispatch and fresh balanced AC replay for all hours; controller and replay share the network assumptions. The 100% transformer and 0.95–1.05 pu voltage bands are research screens, not regulatory certification. No thermal aging, unbalanced field validation or dynamics.

![Frozen demand and NASA resource](../figures/F02_demand_resource.svg)

All 8760 timestamps match; 34 profiles sum to 64532 kWh and NASA GHI to 1773.0 kWh/m². November combines highest mean daily synthetic demand with comparatively low irradiation; mean hourly demand peaks at 19:00. [Source tables](../results/course_synthesis_2026-12-11/INPUTS_MARGIN_COST_READBACK.md).

## Baseline network state
![Peak transformer loading](../figures/F03_baseline_loading.svg)

Before renewable generation, four cohort cases exceed the 100% nameplate loading screen: A0 106039 (123.87%), A1 106039 (113.88%), A1 113699 (109.14%), A0 94022 (102.55%). A1 shifts demand toward the 3 kVA transformer; it is not a load-balancing algorithm. Possible causes: provisional memberships, synthetic peak coincidence, genuine overload. Actual EPM loading and household connections are needed to distinguish them. Battery discharge serves both energy shifting and peak relief; it cannot be blamed for pre-existing loading. A1 94022 also has baseline voltage exceedances despite loading below 100%.

## Battery sizing evidence
![Sizing curves](../figures/F04_sizing_curves.svg)

CR03A illustrates sharply diminishing returns in heavily loaded territories and strong storage benefit at lightly loaded ones. In A0_85398 self-sufficiency grows from 39.68% (B0) to 76.13% (B4), whereas A0_106039 changes only from 26.34% (B1) to 26.39% (B4); its B0 energy-envelope case is infeasible. These are historic energy-screen curves, not a causal economic optimum.

## Annual energy and electrical comparison
Reference, STAR; PCC energy in kWh/year. Last columns are territories meeting both modeled screens (not field feasibility).

| Configuration | A0 import | A1 import | A0 export | A1 export | A0 screen | A1 screen |
|---|---:|---:|---:|---:|---:|---:|
| Grid only | 66720 | 66658 | 0 | 0 | 3/5 | 2/5 |
| PV only, export | 46339 | 45763 | 7345 | 6829 | 3/5 | 2/5 |
| PV + battery, export | 39710 | 39782 | 419 | 578 | 3/5 | 5/5 |
| PV only, zero export | 46652 | 46078 | 0 | 0 | 3/5 | 2/5 |
| PV + battery, zero export | 39730 | 39813 | 0 | 0 | 3/5 | 5/5 |

![Annual imports](../figures/F05a_imports.svg)

![Annual exports](../figures/F05b_exports.svg)

PV-only lowers imports by 30.5% (A0) and 31.3% (A1); BESS by 40.5% and 40.3%. 876,000 AC hours converge across 100 trajectories; 50 meet all screens and 3,447 trajectory-hours exceed at least one screen. A1 reference BESS has essentially zero design margin, including 0.9499993 pu within numerical tolerance. No field feasibility claim. A0 reference BESS has 19 territory-hours of exceedances; severe A0/A1 have 187/5. These are counts summed over territories, not unique outage hours. CR04 historical perfect-foresight closeout is superseded by CR08B for final causal feasibility. Threshold sensitivity from hourly archives remains pending.

![Annual exceedance matrix](../figures/F06_screen_exceedances.svg)

## Conditional upstream outage vulnerability
CR08C2a uses 8,737 non-wrapping 24h starts from actual pre-hour SOC, full household demand, no precharge or grid supply; mean ENS is an expectation under a uniform start-time weighting, not a prediction using observed outage probabilities. Ideal energized grid-forming source is conditional; grid-following only provides no island supply. STAR BESS mean energy served reference A0 46.19%, A1 47.19%; severe 44.915% and 47.039%. No full-community 24h starts in the frozen 2025 evaluation. Average 5.22 kWp PV AC energy is about 16.5 kWh/day, versus 5.20 kWh/day per household. This explains the energy deficit for large cohorts on average, not a proof of impossibility for every weather/SOC history. All 40 matched HOLD/RELEASE pairs show reduced connected exceedances but higher outage ENS with release. Conditional island checks are sampled, static, ideal-source only; no black-start/reconnection or real reliability proof.

![Monthly outage adequacy](../figures/F08_monthly_outage.svg)

![Reserve trade-off](../figures/F09_reserve_tradeoff.svg)

![Protected-reserve battery increments](../figures/F11_protected_reserve.svg)

Optional CR08D sensitivity is closed at five completed territories without selecting a new final design. A0 94022 third module reduces mean ENS 32.184 to 28.390 kWh, but retains five reference and 104 severe screen exceedance hours per trajectory. Expanding port from 4.480 to 5.376 kW changes neither annual import nor mean ENS; no complete 24h starts. Additional battery alone does not remove all modeled constraints. Post-outage recovery, repeated outages and extra island AC are optional extensions, not new runs for this submission draft.

## Economics
Incremental battery versus matched PV-only, gross PCC imports and lost export credit, lifecycle module proxy 426,951 COP/year. See [tariff sensitivity](../results/course_synthesis_2026-12-11/tariff_sensitivity.csv): illustrative flat 454.2, 567.75 and 1062.8 COP/kWh, export 0/500 COP/kWh; not household subsidy eligibility or an adopted tariff. Comparison is not installed whole-system NPV; unknown LV works, BOS, protection, metering and O&M stay unknown. Mixed marginal/tiered tariff and actual procurement unresolved. No outage valuation. Screen-failing options are diagnostic, not candidates for implementation.

![Economic sensitivity](../figures/F10_tariff_economics.svg)

At import 1062.8 COP/kWh, export compensation 500 gives reference A0/A1 annual incremental battery benefit −1.968/−1.466 million COP. With no export credit but surplus export permitted, benefits are +1.495/+1.660 million; with zero export they are +1.806/+1.962 million. All cases with import proxy 454.2 or 567.75 have negative battery benefit even at zero export credit. The review's negative-economics conclusion is therefore conditional on tariff and export valuation, not universal. Eight of the 36 sensitivity rows are positive; reference A0 remains electrically screen-failing, and omitted costs can change signs. Installed CAPEX remains unqualified. Indicative listed component subtotals (mixed taxes; excludes unresolved 3 kVA inverter and other unpriced items) are 30.969–32.152 M COP for PV-only, 112.647–113.830 M COP for A0 PV+BESS and 103.047–104.230 M COP for A1 PV+BESS. [Cost boundary and margin tables](../results/course_synthesis_2026-12-11/INPUTS_MARGIN_COST_READBACK.md).

## Discussion and limitations
The key vulnerability is dependence on upstream supply and existing transformer/voltage stress. Exposure: conditional upstream interruptions and high-load/route/PF stresses. Sensitivity: household count per kVA, solar variability and SOC before interruption; consequences quantified by connected exceedances, conditional ENS and service fraction. Adaptive capacity: PV, reserve policies, storage, and potential coordinated demand response (not simulated). Governance and field checks are needed to determine affordability, priority service and approved sharing. Thirteen field/vendor gates remain open. No new physical or economic choices adopted. Main scientific comparison is complete, report/figure work in progress. Remaining: exact hourly threshold sensitivity and margin figure, independent full archive audit, installed-cost field evidence, final vulnerability synthesis and review. Resource/demand figure and indicative priced-equipment comparison now published. Site association, sizing, exceedance matrix, monthly outage, reserve trade-off and economics figures are now included. Figures here are first publication, not final report.

Sources: [CR08C annual tables](../results/cr08c_consolidation_2026-12-10/README.md), [CR08C3](../results/cr08c3_integrated_2026-12-10/README.md), [CR08C4](../results/cr08c4_reserve_2026-12-10/README.md), [CR08D](../handover/CR08D.md), [review](https://gitlab.com/KKhan02/context/-/blob/master/projects/seedexchange/COURSE_INDEPENDENT_REVIEW_2026-12-11.md).


## Independent hourly verification and operating margin sensitivity
The frozen CR08B records were independently decompressed outside the research runner: 20/20 original archives, 100/100 trajectories, 876,000 hours, 3,447 original screen exceedances and 50 trajectories passing all original study screens. Strict raw comparisons without the original numerical tolerances yield 3,467 combined exceedances. Across all cases there are 5,916 hours above 90% transformer loading and 1,046 above 100%; 86,994 hours below 0.97 pu, 2,839 below 0.95 pu and 23 below 0.93 pu. No values below 0.90 pu or above 1.03 pu. These are trajectory-hours, not community outage frequency or regulatory thresholds. Reference A0/A1 export-enabled BESS STAR portfolios have 315/151 territory-hours above 90% and 2,878/1,998 below 0.97 pu. A1 has one strict voltage exceedance at 0.95 pu, despite zero original screen exceedances with tolerance. Severe conditions increase margins-related exposure. [Audit method and results](../results/course_synthesis_2026-12-11/INDEPENDENT_HOURLY_AUDIT.md).

![F07 operating margin sensitivity](../figures/F07_hourly_margins.svg)

The independent arithmetic supports numerical consistency, not physical accuracy or field approval. This addresses the frozen CR08B archive audit; optional CR08D raw archives were not re-audited. No new solver calls.

## Integrated vulnerability and adaptive capacity
See [evidence-linked vulnerability synthesis](COURSE_VULNERABILITY_SYNTHESIS_2026-12-11.md). The principal constraints are conditional upstream outage adequacy, peak transformer loading, voltage headroom, reserve depletion and unpriced implementation costs. A1 is a sensitivity rather than an implementation decision. Field data, technical approvals, reserve allocation and community maintenance and affordability arrangements are prerequisites; no composite vulnerability score or unverified social ranking is assigned.
