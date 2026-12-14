# Transformer-constrained community solar PV and battery storage in El Arenal, San Rafael

**SEEDExchange | Resilient Energy Systems | Consolidated course report for team review**
14 December 2026 | Qualified corrected numerical evidence through ec897e62 | Working edition, not final submission.

## Abstract

We investigate shared photovoltaic generation and modular batteries within five existing distribution-transformer territories for 34 modeled households. The corrected split-phase model represents 120 V line-to-neutral households, explicit neutral and winding currents, and balanced line-to-line inverter injection. Hourly 2025 demand and corrected device PV resource drive grid-only, PV-only and causal storage simulations. Under reference STAR geometry, PV reduces grid imports by 32.12% (A0) and 32.83% (A1); fixed storage with mixed HOLD/RELEASE reduces imports by 44.71% and 44.50%. Network-aware night support reduces exceedances relative to HOLD, but no evaluated annual battery design is fully electrically feasible. Four capacity increases give limited further benefits. Source voltage, household attachments and feeder voltage drops remain decisive uncertainties. Corrected outage adequacy and actual-SOC resilience remain under investigation. Economics is supporting context.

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

The historical PyPSA/pandapower methodology remains valuable as a teaching baseline, not a current electrical result. The prior 240 V equivalent applied household power incorrectly for actual LN connections. The 6,840 historical investment tasks, 6,820 energy optima, prior AC-aware redispatch and original diagrams are retained in the [11 December historical report](COURSE_REPORT_CONSOLIDATED_2026-12-11.md), sections 2–3.2. They explain research progression but do not determine the corrected optimum.

![Historical source demand and solar](../figures/F02_demand_resource.svg)

Figure uses frozen demand and raw resource; not corrected device PV yield.

## 3. Baseline electrical state and uncertainty

Ten reference geometries: 87,600 converged annual states, 11,860 exceedance case-hours and 454 half-winding overload hours. In 331 winding overload hours the primary remains within its limit. Lowest modeled household voltage 103.90 V. Terminal hypotheses yield 11,860 / 9,623 / 14,716 exceedance case-hours; source .97/1/1.03 pu gives 79,867 / 11,860 / 751. These sums include alternative geometries and are not unique outage hours. Severe lowest household voltage 91.09 V occurs for proposed MST. Decomposition at that time assigns about 27.62 V to feeder drop and 1.27 V to transformer drop. Transformer-side storage cannot by itself remove a downstream feeder constraint.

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

## 5. Battery sizing and control

400 scalar energy-screen rows examine 0–4 modules, R20/R60, both conditions and policies. A declared 95% incremental import-saving criterion generated four larger candidates; all four now have corrected annual results with unchanged RELEASE. Other six geometries retain fixed evidence.

| Territory | Module change | Ref import savings kWh/y | Severe savings kWh/y | Ref exceedances before/after | Severe before/after |
|---|---|---:|---:|---:|---:|
| A0 94022 | 2 → 3 | 44.31 | 50.21 | 1736 / 1698 | 4358 / 4334 |
| A1 106039 | 1 → 3 | 118.53 | 126.13 | 1318 / 1225 | 2401 / 2312 |
| A1 113699 | 1 → 2 | 63.12 | 42.12 | 440 / 418 | 956 / 909 |
| A1 94022 | 3 → 4 | 48.89 | 62.48 | 733 / 715 | 2778 / 2772 |

Additional modules reduce imports and exceedances marginally. A0 candidate portfolio has 14 modules (71.68 kWh), A1 15 (76.80 kWh), versus 13/11 originally. No larger design adopted pending resilience comparison. [HOLD](FA54B_FIXED_HOLD.md), [RELEASE and candidate rule](FA54C_RELEASE_AND_CANDIDATES.md), [FA5.4d publication](../results/fa54d_pipeline_3196093362/publication_manifest.json).

## 6. Resilience and outage adequacy

Upstream grid loss is the defined stressor. Grid-following without local voltage source provides no intentional island supply. A hypothetical grid-forming source may support loads subject to actual starting SOC, available PV, energy and power limits; no actual GFM hardware, transfer or protection approved. FA5.5a compares all 8,737 non-wrapping 24-hour starts from each corrected actual-SOC trajectory, fixed and larger candidates, plus PV-only. No precharge or critical-load selection. Corrected results pending; historical CR06/CR08 outage estimates in the prior report cannot be reused as corrected findings. Conditional static island AC and rejoin/recovery remain bounded separate checks. No actual outage frequency or probability inferred. [Execution plan](../studies/FA55A_OUTAGE_EXECUTION_PLAN.md).

## 7. Vulnerability, adaptation and implementation

| Exposure | Modeled consequence | Adaptive action / constraint |
|---|---|---|
| Upstream interruption | Grid dependence; actual SOC and PV timing determine conditional adequacy | Verify GFM capability, isolation, reserve policy and community arrangements |
| Peak demand and constrained windings | 454 reference half-winding overload case-hours; primary alone misses many | Verify EPM transformer data and actual attachments; battery support limited |
| Long feeders and source variation | 91.09 V severe MST; source sensitivity spans two orders of magnitude in counts | Measure source voltage/tap, routes, terminal wiring and loading |
| Resource and demand mismatch | Evening demand when PV unavailable; variable solar availability | PV-first control, measured load profiles and demand coordination as proposals |
| Reserve depletion | Night RELEASE reduces grid-connected exceedances but may consume backup energy | Compare actual-SOC outage adequacy before adopting reserve or module count |
| Social/institutional constraints | Affordability, responsibilities, actual outage history and member preferences unmeasured | Engage households and EPM; agree fair allocation, maintenance, protection and cost responsibility |

Social adaptive capacity is not quantified; no composite vulnerability score. Historical [vulnerability synthesis](COURSE_VULNERABILITY_SYNTHESIS_2026-12-11.md) retained with superseded numeric outcomes. Thirteen implementation gates remain open.

## 8. Supporting economic context

[Fixed-design tariff and export-credit comparison](FA54_FIXED_TARIFF_CREDIT.md) uses dated tariff scenarios and a partial annualized battery proxy. At reference STAR and 1,062.8 COP/kWh, zero credit, partial net storage benefit +3.46/+3.66 million COP/year (A0/A1); credit 500 gives −0.95/−0.43 million. Missing installed costs, actual bills, inverter differences, maintenance and transfer costs remain unpriced, not assumed zero. No investment recommendation or further full lifecycle optimization required for the proposed reduced technical closeout; confirm with course team.

## 9. Conclusions and remaining work

Corrected PV and batteries reduce purchased energy significantly; network-aware control improves operating-limit counts, but physical network constraints remain. Four larger candidates have small marginal connected benefits. Neither membership nor storage size is approved for implementation. Finish corrected outage/recovery and bounded DER source checks, then synthesize trade-offs, uncertainty, vulnerability, figures and group review. Do not equate converged power flow with a feasible design. Shareable for review, not final submission.

## Evidence and group review

- [Current connected result table](../results/course_team_review_2026-12-14/connected_summary.json) and qualified stage reports linked above.
- [Corrected assumptions review](appendices/CORRECTED_ASSUMPTIONS_REVIEW_2026-12-14.csv); editable reviewer columns, not model inputs.
- [Teaching sequence](../../case1/teaching/README.md).
- [Objective register](../studies/COURSE_OBJECTIVE_COMPLETION_REGISTER.md).
- [Original consolidated report](COURSE_REPORT_CONSOLIDATED_2026-12-11.md) for historical methodology, maps, figures and supporting evidence; outdated AC/outage numbers not current.
