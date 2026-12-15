# Transformer-constrained community solar PV and battery storage in El Arenal, San Rafael

**SEEDExchange | Resilient Energy Systems | Consolidated course report for team review**
15 December 2026 | Qualified corrected numerical evidence through 3abba655 | TECHNICAL INVESTIGATION COMPLETE FOR BOUNDED SCOPE; TEAM REVIEW DRAFT, NOT FINAL SUBMISSION.

## Abstract

We investigate shared photovoltaic generation and modular batteries within five existing distribution-transformer territories for 34 modeled households. The corrected split-phase model represents 120 V line-to-neutral households, explicit neutral and winding currents, and balanced line-to-line inverter injection. Hourly 2025 demand and corrected device PV resource drive grid-only, PV-only and causal storage simulations. Under reference STAR geometry, PV reduces grid imports by 32.12% (A0) and 32.83% (A1); fixed storage with mixed HOLD/RELEASE reduces imports by 44.71% and 44.50%. Network-aware night support reduces exceedances relative to HOLD, but no evaluated annual battery design is fully electrically feasible. Four capacity increases give limited further benefits. Source voltage, household attachments and feeder voltage drops remain decisive uncertainties. The corrected 24-hour energy assessment finds limited improvement from larger batteries and no full-community 24-hour coverage. Bounded island electrical feasibility, recovery and DER source sensitivity are now qualified. Across five selected fixed-battery configurations, electrical exceedance counts range from 295 at 1.03 pu to 37,515 at 0.97 pu. Economics is supporting context.

## 1. Research question and boundaries

How can El Arenal increase local solar utilization while respecting existing transformer and network constraints and improving resilience? The main course objectives are matched household comparison, electrical feasibility, storage sizing and control, uncertainty, resilience and vulnerability. The 9 December closeout included economics; original university requirement not independently established. Detailed investment optimization is deferred. No expansion into Studies B/C, transformer reinforcement, new LV network design, critical-load fractions or dynamic/protection certification.

![A0 and A1 mapped LV territories](../../case1/professor_walkthrough/12_Geographic_Assignment_and_Routing/01_A0_A1_mapped_LV_territories.png)

A0 is provisional mapped assignment; A1 is hypothetical nearest-transformer reassignment of H03/H06 to 113699 and H13 to 85398. H08 excluded. Only three attachments have definite evidence. Shared 92395 STAR/MST are mutually exclusive proposed routes. Each portfolio sums five separate territories, 34 homes, 55 PV panels (23.925 kWp), 64,532 kWh annual household demand. No approved construction or community-wide electrical interconnection implied.

## 2. Inputs and reproducible methodology

| Input | Corrected treatment |
|---|---|
| Demand | 35 original distinct synthetic profiles, 34 matched, 1,898 kWh/home/year; survey 1,891 kWh separate, not measured hourly consumption |
| Solar | 2025 NASA POWER hourly; corrected POA/GHI 0.999652 versus legacy 0.893676; device resource with 7 or 6+6 strings; available DC 4,140.44 / 7,097.89 kWh per 3/5 kVA site |
| Electrical | 60 Hz split-phase, 120 V LN, 240 V LL, explicit neutral, 7,621 V ideal primary; 3/5 kVA conditional winding/impedance models |
| Terminals | Fixed ID-alternating reference, distance-alternating/block sensitivities; no hourly rebalance; actual wiring unknown |
| Conductors | AAC/AAAC or ACSR proxies, temperature 75 C, explicit mutual impedance, service conductor and copper stub |
| Network condition | PF .98 and route factor 1 reference; .95 and 1.6 severe, factor only on assumed service route; GIS mapped length unchanged |
| Source/tap | 1 pu/tap 0 reference, .97/1.03 source sensitivity, actual EPM source and tap unknown |
| DER | 3.045/5.220 kWp; 3/5 kVA and 20.8 A LL inverter bound, 5.12 kWh/module, physical floor 20%, normal R20/R60 frozen; DC port min(2.24n,5.376,3 for 3 kVA) kW |
| Dispatch | PV-first causal HOLD; RELEASE only at adverse nighttime states when a tested passing dispatch exists; no grid charge/battery export; cyclic physical SOC; no inverter Q |
| Screens | 114–126 V LN, 228–252 V LL, half-winding/primary/conductor limits; not certified regulatory bands |

Battery energy: E_next = E_start + eta_bat × P_charge × dt − P_discharge × dt / eta_bat. eta_bat = sqrt(.95), eta_inv = .95. DC balance: PV + discharge = charge + AC/.95 + curtailment. PCC power equals household demand plus network losses minus inverter injection. Transformer LL injection does not directly inject neutral current; constant-power loads still change branch currents indirectly. The independent audit reconstructs complex currents, KCL/KVL, winding, losses and chronological energy from stored states.

The energy optimization method determines power and SOC subject to energy balance, while the corrected split-phase AC model checks individual household voltage, neutral and winding constraints. A scalar kVA constraint cannot establish electrical feasibility. The current report uses only corrected numerical findings. The earlier optimization campaign is research provenance, not a current sizing recommendation.

![Frozen source demand and solar](../figures/F02_demand_resource.svg)

Figure uses frozen demand and raw resource; not corrected device PV yield. The 5.220 kWp corrected device-specific AC annual yield of 6,742.996 kWh is 0.62% above the corrected scalar comparator of 6,701.303 kWh because the device resource replaces the scalar profile; these are distinct methods.

## 3. Baseline electrical state and uncertainty

Ten reference geometries: 87,600 converged annual states, 11,860 exceedance case-hours and 454 half-winding overload hours. In 331 winding overload hours the primary remains within its limit. Lowest modeled household voltage 103.90 V. Terminal hypotheses yield 11,860 / 9,623 / 14,716 exceedance case-hours. Under a diagnostic ±10% voltage band the corresponding household undervoltage counts are only 68 / 55 / 166; 454 reference half-winding overload hours, including 132 above 110% loading, remain distinct concerns. These alternative voltage screens are not confirmed EPM limits. A0/A1 STAR ranking flips across terminal hypotheses (5,353/5,541 ID alternating; 5,556/3,101 distance alternating; 6,692/6,330 distance block), so no membership preference is supported. Source .97/1/1.03 pu gives 79,867 / 11,860 / 751. These sums include alternative geometries and are not unique outage hours. Severe lowest household voltage 91.09 V occurs for proposed MST. Decomposition at that time assigns about 27.62 V to feeder drop and 1.27 V to transformer drop. Transformer-side storage cannot by itself remove a downstream feeder constraint.

[Grid baseline](FA52A_CORRECTED_GRID_BASELINE.md) · [Source and margins](FA52B1_SOURCE_AND_MARGINS.md) · [Severe cases](FA53B_SEVERE_GRID_PV.md) · [Voltage decomposition](FA54A_DECOMPOSITION_SIZING.md).

## 4. Connected annual performance

PV improves imported energy but does not remove nighttime winding overload. Fixed hardware remains the frozen historical comparison, not a corrected optimum. HOLD prioritizes self-consumption above normal reserve. RELEASE preserves energy at safe nighttime states and may use reserve down to the physical floor only for a tested passing point. The bounded search does not guarantee discovery of every feasible point.

![Corrected import comparison](../figures/FA54_corrected_imports.svg)

| Condition | Portfolio | Grid import kWh | PV only | HOLD | Mixed fixed | Mixed larger candidate |
|---|---|---:|---:|---:|---:|---:|
| REFERENCE | A0 STAR | 67376.07 | 45733.19 | 37328.82 | 37251.12 | 37206.81 |
| REFERENCE | A1 STAR | 67395.50 | 45272.65 | 37499.25 | 37407.40 | 37176.86 |
| SEVERE | A0 STAR | 67923.73 | 46180.58 | 37833.68 | 37775.11 | 37724.90 |
| SEVERE | A1 STAR | 67918.03 | 45688.26 | 37982.18 | 37866.54 | 37635.82 |

![Corrected screen exceedance comparison](../figures/FA54_corrected_exceedances.svg)

| Condition | Portfolio | Grid | PV | HOLD | Mixed fixed | Mixed candidate |
|---|---|---:|---:|---:|---:|---:|
| REFERENCE | A0 STAR | 5353 | 4591 | 4193 | 3608 | 3570 |
| REFERENCE | A1 STAR | 5541 | 4912 | 4444 | 3520 | 3387 |
| SEVERE | A0 STAR | 16056 | 13462 | 13526 | 12969 | 12945 |
| SEVERE | A1 STAR | 16524 | 13663 | 13731 | 12738 | 12596 |

All counts are territory-hours, not unique outage hours. None of the evaluated fixed or larger annual battery configurations achieves full electrical feasibility. Severe HOLD can increase exceedances; RELEASE improves the counts but retains substantial failures. Source uncertainty precludes ranking A0/A1 as actual field configurations. Both policies and route geometries: [complete portfolio table](../results/course_team_review_2026-12-14/connected_summary.json).

### 4.1 Source-voltage sensitivity with PV and storage

FA5.6 qualified 20 annual trajectories, 175,200 states and 20 independent annual audits for five fixed reference geometries at non-nominal source conditions. Four completed cases from the original timed-out job were recovered exactly, and sixteen completed in pipeline 3198482993. Grid-only and nominal results are reused from their qualified archives. Source 0.97/1.00/1.03 pu, tap 0, PF 0.98, surplus export; no severe-condition or alternate export-policy source replay.

![Source sensitivity across five alternative geometries](../figures/FA56_source_exceedances.svg)

| Geometry | Source pu | Grid-only exceedance h | PV-only h | Fixed BESS h | BESS min/max household V | BESS import kWh/y |
|---|---:|---:|---:|---:|---:|---:|
| A0 106039 | 0.97 | 8615 | 8385 | 8103 | 104.44 / 117.83 | 16,823.61 |
| A0 106039 | 1.00 | 1359 | 1202 | 951 | 108.48 / 121.40 | 16,802.89 |
| A0 106039 | 1.03 | 161 | 161 | 56 | 112.48 / 124.94 | 16,793.19 |
| A1 113699 | 0.97 | 8362 | 7385 | 6937 | 104.59 / 117.36 | 7,961.59 |
| A1 113699 | 1.00 | 785 | 729 | 440 | 108.62 / 120.99 | 8,001.45 |
| A1 113699 | 1.03 | 38 | 38 | 1 | 112.63 / 125.03 | 8,021.03 |
| A1 94022 | 0.97 | 8388 | 7861 | 7413 | 101.52 / 117.22 | 9,282.86 |
| A1 94022 | 1.00 | 1395 | 1191 | 733 | 105.69 / 120.80 | 9,284.23 |
| A1 94022 | 1.03 | 67 | 67 | 13 | 109.82 / 124.38 | 9,338.25 |
| SHARED 92395 mst | 0.97 | 8081 | 7609 | 7782 | 100.51 / 121.53 | 1,673.39 |
| SHARED 92395 mst | 1.00 | 1699 | 1414 | 1263 | 104.74 / 124.93 | 1,677.11 |
| SHARED 92395 mst | 1.03 | 154 | 281 | 219 | 108.92 / 128.34 | 1,682.07 |
| SHARED 92395 star | 0.97 | 7822 | 6949 | 7280 | 102.95 / 117.46 | 1,673.89 |
| SHARED 92395 star | 1.00 | 733 | 671 | 493 | 107.06 / 121.03 | 1,677.78 |
| SHARED 92395 star | 1.03 | 16 | 16 | 6 | 111.14 / 124.60 | 1,682.88 |

Across these five alternative configurations (not an additive community portfolio), the fixed-BESS exceedance totals are 37,515 / 3,880 / 295 for source 0.97/1.00/1.03 pu respectively. None of the fifteen evaluated fixed-BESS geometry/source combinations is fully passing. The minimum low-source household voltage for storage is 100.51 V (MST); at high source the MST reaches 128.34 V, exceeding the upper 126 V research screen. Low-source HOLD storage at STAR/MST can increase exceedances relative to PV-only because charging changes the inverter injection schedule. Higher source voltage is therefore not a universal corrective action. Source and tap measurements, exact terminal assignments and the applicable voltage band remain essential before field design. No favorable source is adopted. This bounded sample addresses reviewer N9 in part; untested geometries and policies are not asserted to share the same response.

[Complete FA5.6 qualification](../results/fa56_overnight_pipeline_3198482993/publication_manifest.json) · [Three-level matched results](../results/course_team_review_2026-12-14/source_sensitivity.json).

## 5. Battery sizing and control

400 scalar energy-screen rows examine 0–4 modules, R20/R60, both conditions and policies. A declared 95% incremental import-saving criterion generated four larger candidates; all four now have corrected annual results with unchanged RELEASE. Other six geometries retain fixed evidence.

| Territory | Module change | Ref import savings kWh/y | Severe savings kWh/y | Ref exceedances before/after | Severe before/after |
|---|---|---:|---:|---:|---:|
| A0 94022 | 2 → 3 | 44.31 | 50.21 | 1736 / 1698 | 4358 / 4334 |
| A1 106039 | 1 → 3 | 118.53 | 126.13 | 1318 / 1225 | 2401 / 2312 |
| A1 113699 | 1 → 2 | 63.12 | 42.12 | 440 / 418 | 956 / 909 |
| A1 94022 | 3 → 4 | 48.89 | 62.48 | 733 / 715 | 2778 / 2772 |

Additional modules reduce imports and exceedances marginally. A0 candidate portfolio has 14 modules (71.68 kWh), A1 15 (76.80 kWh), versus 13/11 originally. No larger design adopted; corrected resilience comparisons are in Section 6. [HOLD](FA54B_FIXED_HOLD.md), [RELEASE and candidate rule](FA54C_RELEASE_AND_CANDIDATES.md), [FA5.4d publication](../results/fa54d_pipeline_3196093362/publication_manifest.json).

## 6. Resilience and outage adequacy

Upstream grid loss is the defined stressor. Grid-following without a local voltage source provides no intentional island supply. A hypothetical ideal energized grid-forming source is an energy-only comparator, using actual pre-hour physical SOC, available device PV, DC port and nominal-voltage active-power limits. No precharge, selective household load shedding, network loss or reactive-power feasibility in this energy comparator. Each territory is a separate island; no common LV interconnection is assumed.

FA5.5a pipeline 3196497196 qualified 489,272 logical battery outage events (56 annual trajectories × 8,737 non-wrapping 24-hour starts), 174,740 PV-only events and 419,376 independent scalar event audits. No additional annual AC/LP. All results are conditional on the frozen 2025 resource and demand, not measured outage probability.

| Condition | Portfolio | GFL ENS kWh | Ideal GFM PV-only ENS | Fixed BESS ENS | Larger candidate ENS | Fixed energy served | Larger candidate energy served |
|---|---|---:|---:|---:|---:|---:|---:|
| REFERENCE | A0 STAR | 176.81 | 119.29 | 93.05 | 92.43 | 47.37% | 47.73% |
| REFERENCE | A1 STAR | 176.81 | 118.03 | 89.95 | 86.28 | 49.13% | 51.20% |
| SEVERE | A0 STAR | 176.81 | 119.29 | 93.25 | 92.35 | 47.26% | 47.77% |
| SEVERE | A1 STAR | 176.81 | 118.03 | 89.70 | 86.26 | 49.27% | 51.21% |

ENS is mean unserved energy per 24-hour start; portfolio values sum the five mutually exclusive territory records at the same clock coverage. All portfolios have zero full-community 24-hour starts, because at least one included territory has zero complete starts. A larger A1 portfolio increases conditional mean energy served from 49.13% to 51.20% in reference; A0 rises from 47.37% to 47.73%. At A1 94022, 3→4 modules increases complete 24-hour territory starts from 4 to 103 in reference, yet community full coverage remains zero. Mean end-SOC gap relative to normal operation is not restoration time. The bounded island AC and recovery investigation is qualified below; source sensitivity is qualified in Section 4.1. No backup capability, grid transfer, protection or procurement claim.

[Outage publication](../results/fa55a_pipeline_3196497196/publication_manifest.json) · [Territory results](../results/fa55a_pipeline_3196497196/summary.json) · [Portfolio summary](../results/course_team_review_2026-12-14/outage_portfolios.json).

### 6.1 Conditional island electrical feasibility and 72-hour recovery

FA5.5b R1 pipeline 3197009209 passed all five jobs and published 84 selected outage witnesses (2,016 island hours and 6,048 recovery hours) at 845d24c6. The original nodal absolute-voltage iteration failed before any event completed; the corrected increment formulation converged and passed independent nodal/radial agreement, KCL and complex balance. Physical thresholds and event selection unchanged.

| Metric | Reference | Severe |
|---|---:|---:|
| Selected events | 42 | 42 |
| Full 24h continuous full-load service | 5 | 0 |
| No full-load service at initial hour | 23 | 27 |
| Mean full-load prefix (h) | 4.76 | 2.33 |
| Mean ENS per selected event (kWh) | 33.97 | 37.09 |
| Energy or port first-limit count | 35 | 34 |
| Voltage first-limit count | 6 | 11 |
| Source-leg first-limit count | 1 | 0 |
| Normal SOC not reached by 72h | 6 | 3 |
| Reserve not reached by 72h | 15 | 13 |

Each witness uses a hypothetical ideal three-wire secondary source with upstream transformer isolated; full-load P/Q, line losses, voltage, source and conductor limits. On first failed state, latch off for remainder of outage, no recharge while off or restart. This is a conservative conditional operating rule, not actual inverter or protection behavior. Selected low/median/high energy-only ENS starts are not a representative random outage sample; fixed/candidate event clocks can differ. Reasons overlap. Recovery assumes grid safely restored and follows original causal controller; first SOC crossing is not persistent restoration or transfer qualification. 75/84 reached normal SOC and 56/84 reserve within 72h (including already above at restoration); remaining events censored. Exact annual state reuse for 3,569 recovery hours. No field islanding approval. [Qualified traces](../results/fa55b_pipeline_3197009209/publication_manifest.json) · [Summary](../results/fa55b_pipeline_3197009209/summary.json).

![Conditional island service and recovery witnesses](../figures/FA55B_island_recovery.svg)

## 7. Vulnerability, adaptation and implementation

| Exposure | Modeled consequence | Adaptive action / constraint |
|---|---|---|
| Upstream interruption | Grid dependence; actual SOC and PV timing determine conditional adequacy | Verify GFM capability, isolation, reserve policy and community arrangements |
| Peak demand and constrained windings | 454 reference half-winding overload case-hours; primary alone misses many | Verify EPM transformer data and actual attachments; battery support limited |
| Long feeders and source variation | 91.09 V severe MST; source sensitivity spans two orders of magnitude in counts | Measure source voltage/tap, routes, terminal wiring and loading |
| Resource and demand mismatch | Evening demand when PV unavailable; variable solar availability | PV-first control, measured load profiles and demand coordination as proposals |
| Reserve depletion | Night RELEASE reduces grid-connected exceedances but may consume backup energy | Actual-SOC outage comparison shows modest gains; bounded recovery also reveals reserve shortfalls; no adoption |
| Social/institutional constraints | Affordability, responsibilities, actual outage history and member preferences unmeasured | Engage households and EPM; agree fair allocation, maintenance, protection and cost responsibility |

Social adaptive capacity is not quantified; no composite vulnerability score. Thirteen implementation gates remain open.

## 8. Supporting economic context

[Fixed-design tariff and export-credit comparison](FA54_FIXED_TARIFF_CREDIT.md) uses dated tariff scenarios and a partial annualized battery proxy. At reference STAR and 1,062.8 COP/kWh, zero credit, partial net storage benefit +3.46/+3.66 million COP/year (A0/A1); credit 500 gives −0.95/−0.43 million. Missing installed costs, actual bills, inverter differences, maintenance and transfer costs remain unpriced, not assumed zero. No investment recommendation or further full lifecycle optimization required for the proposed reduced technical closeout; confirm with course team.

## 9. Conclusions and remaining work

Corrected PV and batteries reduce purchased energy significantly; network-aware control improves operating-limit counts, but physical network constraints remain. Four larger candidates have small marginal connected benefits. Neither membership nor storage size is approved for implementation. The bounded connected, source sensitivity, 24-hour outage and selected recovery campaigns are complete. Maintain the fixed designs as comparison cases; do not adopt larger modules on small import savings alone. Request EPM source/tap and metering data first, then wiring and network geometry, exact equipment and transfer/protection documentation. Social adaptive capacity and governance require team and community evidence. The report is ready for technical team review; final course submission remains subject to team comments, presentation/poster and final teaching qualification. Do not equate converged power flow with a feasible design.

## Evidence and group review

- [Current connected result table](../results/course_team_review_2026-12-14/connected_summary.json) and qualified stage reports linked above.
- Appendix A contains the complete current assumptions register; [editable CSV](appendices/CORRECTED_ASSUMPTIONS_REVIEW_2026-12-14.csv) for team review.
- [Teaching sequence](../../case1/teaching/README.md).
- [Objective register](../studies/COURSE_OBJECTIVE_COMPLETION_REGISTER.md).

## Appendix A. Current assumptions register

This appendix reproduces all 20 current review entries. The editable CSV has identical parameter, value, status, source and verification columns plus reviewer value/source/notes. Values classified as conditional or sensitivity are not verified field data. Source paths are relative to the course_project directory. No executable parameter is changed by a review comment.

| Parameter | Current value / method | Evidence status | Source | Verification required |
|---|---|---|---|---|
| Demand population | 34 matched; H08 excluded; 64,532 kWh/y | FROZEN_SOURCE | `config/CR08A_PLAN.json` | Verify actual attachments and survey population |
| Annual household demand | 1898 kWh synthetic; survey 1891 separate | FROZEN_SOURCE | `results/course_fa3_dependency_2026-12-12/IMPLEMENTATION_CONTRACT.md` | Request measured hourly demand |
| Clock and weather | 2025 hourly LST; NASA POWER; 8760 | FROZEN_SOURCE | `models/corrected_v1/FA5_3A_RECEIPT.json` | Not local metered irradiance |
| Household terminals | 120 V LN, fixed ID alternating; distance alternating/block sensitivities | APPROVED_CONDITIONAL | `models/corrected_v1/OWNER_APPROVAL.md` | EPM actual terminal assignment |
| Inverter | 240 V LL equal opposing currents; 3/5 kVA, 20.8 A, Q=0 | APPROVED_CONDITIONAL | `models/corrected_v1/config.json` | Exact split-phase device and BMS, no island claim |
| Transformer | 7621 V primary; 3/5 kVA; vk 3%; i0 2.5%; beta .8 | APPROVED_CONDITIONAL | `results/course_fa3_dependency_2026-12-12/IMPLEMENTATION_CONTRACT.md` | Authenticated losses, impedances, half winding data |
| Transformer losses | 5 kVA Pc90/P0 30 W; 3 kVA Pc70/P0 21 W proxy | APPROVED_CONDITIONAL | `results/course_fa3_dependency_2026-12-12/IMPLEMENTATION_CONTRACT.md` | 3 kVA authenticated source unresolved |
| Source voltage and tap | 1.0 pu, tap0; .97/1.03 source sensitivity; ±2.5% tap conditional | QUALIFIED_BOUNDED_SENSITIVITY | `results/fa56_overnight_pipeline_3198482993/publication_manifest.json` | Measure EPM source/tap; five reference geometries with PV/BESS tested, not all configurations |
| Line and service | 75 C; AAC/AAAC 75 A; ACSR 100 A; service 40 A; 0.25 m Cu stub | APPROVED_CONDITIONAL | `models/corrected_v1/config.json` | Actual gauge, material, spacing, neutral and capacity |
| Route and PF | Reference 1/.98; severe 1.6/.95; mapped length unchanged | SENSITIVITY | `models/corrected_v1/geometry_severe.py` | Verify service routes and PF |
| PV correction | POA/GHI .999652; 0.8 post-envelope availability; 7 or 6+6 strings | APPROVED_CONDITIONAL | `models/corrected_v1/FA5_3A_RECEIPT.json` | Exact SKU, roof geometry, measured resource |
| Physical SOC | 5.12 kWh/module; floor 1.024 kWh/module; cap 5.12; eta_bat sqrt(.95) | APPROVED_CONDITIONAL | `models/corrected_v1/config.json` | Supersedes historical shifted SOC coordinate |
| Battery port | min(2.24*n,5.376,3 for 3kVA) kW | APPROVED_CONDITIONAL | `models/corrected_v1/kernel.py` | Actual battery voltage/current and BMS limits |
| Reserve and operation | Fixed R20 HOLD or R60 RELEASE; no charge from grid or battery export; cyclic | APPROVED_CONDITIONAL | `report/FA54C_RELEASE_AND_CANDIDATES.md` | Compare connected and qualified conditional outage/recovery results; no reserve adoption |
| Capacity candidates | 0–4 scalar screen; four changed module counts qualified | SCREENING_RULE | `models/corrected_v1/FA5_4D_CANDIDATES.json` | 95% scalar benefit rule not optimum; no adoption |
| Voltage and loading | 114–126 V LN; 228–252 V LL; half-winding/primary/conductor caps | RESEARCH_SCREEN | `models/corrected_v1/grid_only.py` | Applicable EPM service rules unresolved |
| Outage | Upstream loss; 24h actual SOC; GFL no intentional supply; ideal GFM energy proxy | QUALIFIED_CONDITIONAL | `results/fa55b_pipeline_3197009209/publication_manifest.json` | Conditional energy and bounded static island/recovery qualified; actual transfer and protection open |
| Economics | Historical tariffs and partial battery proxy, supplementary | SUPPORTING_ONLY | `report/FA54_FIXED_TARIFF_CREDIT.md` | No actual tariff, complete installation price, optimum |
| Execution | Course released subject to technical gates; course-science | VERIFIED_EXECUTION | `models/corrected_v1/COURSE_RELEASE.json` | Legacy course.json execution block not live authority |
| Field evidence | Actual wiring, source/tap, meter, service, exact hardware, isolation, governance | OPEN | `config/CR06E_EVIDENCE_GATES.csv` | 13 implementation gates unresolved |
