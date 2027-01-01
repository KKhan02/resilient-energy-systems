# Community energy resilience in El Arenal, San Rafael

**Transformer-constrained shared solar photovoltaics and battery storage: an integrated energy and distribution-network assessment**

SEEDExchange | Resilient Energy Systems  
1 January 2027 | Team-review edition, extended outage and economic evidence

## Abstract

El Arenal seeks greater independence from purchased electricity and improved continuity of electricity supply. At the same time, a community energy system must operate within the constraints of the existing distribution network. This study investigates these objectives jointly for 34 modeled households associated with five existing distribution transformers in San Rafael, Colombia. The investigation first used PyPSA/Linopy to explore 6,840 annual investment and dispatch tasks, then reduced duplicated hardware and introduced pandapower AC screening of provisional networks. Findings from that wider exploration led to a focused study of the five existing 3/5 kVA transformer territories. The final analysis combines corrected hourly 2025 household demand and solar resource, transformer-specific PV sizing, discrete battery capacity screening, causal energy management and explicit split-phase network calculations. Two possible household associations and alternative network routes are evaluated under reference and adverse electrical assumptions. Reference portfolios reduce annual grid imports by 32–33% with PV and approximately 45% with fixed storage, but retain voltage and transformer winding research-screen exceedances. In a bounded sensitivity experiment, a ±3% variation in upstream voltage changes the number of electrical exceedances in five battery configurations from 37,515 to 295 case-hours, with overvoltage emerging at one high-source configuration. Conditional outage replay shows that even with an ideal grid-forming source, the fixed reference portfolios under mixed RELEASE serve only 47–49% of mean 24-hour demand. Across 1-hour to 28-day outages, HOLD improves short-event service to 87–89%, but both portfolios sustain approximately 46% mean service at 28 days. A literature-backed incremental switching-cost scenario supports conditional break-even thresholds rather than an assumed local payback. Full-load island simulations and post-restoration recovery further demonstrate the importance of electrical capacity, actual state of charge and reserve replenishment. The results identify adaptation measures that improve local energy utilization and conditional resilience without establishing that any proposed design is ready for installation. Verified network data, equipment capability and collaborative governance remain decisive.

## 1. Introduction

### 1.1 Community and distribution-system perspectives

Community energy systems allow households to participate in the generation, management and use of their electricity. In El Arenal, the practical opportunity is to use local solar resources to reduce purchased electricity and improve the ability of households to withstand supply disruptions. The existing network, however, determines which power flows can be accommodated. When demand exceeds local generation, the community still relies on the distribution system. When generation exceeds consumption, surplus injection changes the direction and magnitude of network flows. Storage can reduce this mismatch, but it introduces a finite energy reserve, converter limits and a choice between using stored energy immediately and preserving it for later needs.

The study takes two complementary perspectives. For the community, the questions concern energy availability, purchased electricity, continuity of service and the operation of shared assets. For EPM, the distribution operator, the questions concern voltage quality, transformer winding loading, conductor loading, metering and coordinated connection. A reduction in imported energy is beneficial from the first perspective, but does not by itself answer the second. A technically meaningful design has to address both.

Earlier Living Lab work presented domestic electricity demand, preliminary PV potential, collaborative governance and vulnerability as connected challenges. The community-energy pilot proposal developed for El Arenal also frames shared ownership, local operation and coordination with EPM as conditions for a successful pilot. These sources motivate the investigation rather than establish the performance of any particular installation.

### 1.2 Research questions and objectives

The principal research question is: **To what extent can shared, transformer-constrained solar PV and modular battery storage improve the energy resilience of El Arenal while remaining compatible with its existing distribution network?**

This question is addressed through four linked investigations:

1. Characterize the community's electricity demand, solar resource and existing transformer territories, and determine the operating constraints in the absence of local generation.
2. Evaluate how PV, discrete battery capacities and alternative energy-management strategies affect annual grid dependence, solar utilization and electrical operating margins.
3. Examine vulnerability to uncertain network conditions and upstream grid interruption, including conditional island service and recovery after restoration.
4. Identify the technical, operational and institutional adaptive capacities that reduce adverse consequences, and determine which residual limitations must be resolved before implementation.

The broader investigation initially explored equipment sizing under assumed transformer ratings and provisional household groups. Its energy and AC analyses revealed the need to distinguish economically attractive scenarios from physically defensible configurations. The course investigation therefore focuses on adaptation through coordinated PV and storage within the existing infrastructure rather than assuming a new distribution system. It distinguishes energy-system adequacy, electrical feasibility and actual implementation readiness. This distinction is essential throughout the report.

## 2. Case study, system boundary and data

### 2.1 From the community to transformer territories

A community is not necessarily a single electrical node. The spatial arrangement of homes and existing transformers determines where power can be shared and which network constraints apply. The investigation began with a provisional sketch of 35 mapped properties and possible connections to the local transformers (Figure H1). That sketch provided candidate household groups before the exact utility network information was available. It did not establish the as-built topology.

![Figure H1. Initial provisional property and transformer grouping](../figures/H01_provisional_household_territories.png)

The subsequent EPM GIS evidence supplied transformer identifiers and mapped LV conductor sections. The established house-to-profile matching excluded support house H08, leaving 34 modeled households. Hence later A0 and A1 comparisons use an identical demand population rather than comparing communities with different energy needs. The model divides the 34 matched households among five transformer territories. Four transformers have a rating of 5 kVA and one a rating of 3 kVA. Each territory is treated as an independent electrical supply area; the aggregate community results are an accounting sum across these five areas, not a single interconnected microgrid.

Two geographical association hypotheses are examined. A0 represents the provisional mapped assignment. A1 transfers H03 and H06 to transformer 113699 and H13 to 85398 on a hypothetical nearest-transformer basis. Both represent the same household population and annual demand. Support house H08 is excluded using the established house-to-profile mapping. Only three of the 34 connections are supported by definite attachment evidence, so neither hypothesis represents an authenticated field connection plan.

![Figure 1. Household association and mapped LV territories](../figures/F01_A0_A1_mapped_LV_territories.png)

Figure 1 illustrates the spatial distinction between A0 and A1. At territory 92395, two proposed routes, STAR and minimum spanning tree (MST), connect the same four homes. STAR uses separate service paths from a central node; MST introduces shared feeder segments. These geometries allow the influence of routing to be tested without changing population or resource. Mapped EPM backbone segments and assumed service connections are distinguished in the model. The latter are a source of significant uncertainty.

### 2.2 Demand and solar resource

The earlier survey of ten households reported an annual consumption of 1,891 kWh per household, approximately 5.2 kWh/day. The model uses a separate synthetic demand basis of 1,898 kWh per household per year. The 34 distinct hourly profiles therefore represent 64,532 kWh of annual demand. Differences in daily coincidence are represented through stochastic profile generation, but annual consumption is homogeneous. The data are suitable for controlled scenario comparison, not for estimating individual household needs, income or actual interruption impacts.

The solar input is the NASA POWER hourly resource for calendar year 2025, aligned to the demand clock in local standard time. Raw annual global horizontal irradiation is 1,773.009 kWh/m². Transposition to the modeled plane, cell temperature and a device-specific DC availability calculation provide the PV input. The corrected plane-of-array to horizontal irradiation ratio is 0.999652. The available DC resource includes the modeled string voltage and current envelope and a post-envelope availability factor of 0.8. The 3.045 and 5.220 kWp arrays produce 4,140.44 and 7,097.89 kWh of available DC energy, respectively. At 95% conversion efficiency, the reference export-enabled AC energy is 3,933.41 and 6,742.996 kWh per site. The latter differs by 0.62% from the corrected scalar 6,701.303 kWh estimate because the device-specific resource replaces the scalar profile.

![Figure 2. Hourly demand and solar resource](../figures/F02_demand_resource.svg)

Figure 2 shows the timing problem that motivates storage: mean demand peaks at 19:00, outside the main period of solar production. November combines the highest mean daily synthetic demand with comparatively low irradiation. Consequently, both the annual energy result and outage performance must reflect the actual modeled timing of demand and sunlight.

### 2.3 Transformer-constrained equipment

The course PV and inverter ratings are tied to the existing transformer nameplates, rather than the much wider equipment search in Section 3.1. The module count follows the agreed illustrative sizing rule N_PV = ceil(S_transformer / 0.435 kW), using the numerical 3 or 5 kVA nameplate as the DC sizing target. The 435 W PV modules are therefore arranged as twelve modules per 5 kVA territory and seven per 3 kVA territory. This rounding rule is an assumed design boundary, not a demonstration of hosting capacity or a general kW-to-kVA conversion. The inherited DC/AC ratios are 1.044 and 1.015. The device model uses two strings of six modules or one string of seven, respectively. The assumed ratings and voltage/current envelope are representative equipment parameters, not an approved installed configuration.

| Assignment / territory | Homes | Transformer kVA | PV kWp | Fixed battery modules | Nominal capacity kWh | Normal reserve / policy |
| --- | --- | --- | --- | --- | --- | --- |
| A0 106039 | 12 | 5 | 5.220 | 3 | 15.36 | 60% / RELEASE |
| A0 113699 | 4 | 3 | 3.045 | 2 | 10.24 | 20% / HOLD |
| A0 85398 | 4 | 5 | 5.220 | 3 | 15.36 | 20% / HOLD |
| A0 94022 | 10 | 5 | 5.220 | 2 | 10.24 | 60% / RELEASE |
| A1 106039 | 11 | 5 | 5.220 | 1 | 5.12 | 60% / RELEASE |
| A1 113699 | 6 | 3 | 3.045 | 1 | 5.12 | 60% / RELEASE |
| A1 85398 | 5 | 5 | 5.220 | 3 | 15.36 | 20% / HOLD |
| A1 94022 | 8 | 5 | 5.220 | 3 | 15.36 | 60% / RELEASE |
| 92395 (shared) | 4 | 5 | 5.220 | 3 | 15.36 | 20% / HOLD |

Table 1. Frozen hardware and control comparison cases. The alternative route at 92395 has identical equipment.

Each matched community portfolio contains 55 PV modules, equivalent to 23.925 kWp. The original fixed-storage configurations contain 13 modules (66.56 kWh) for A0 and 11 modules (56.32 kWh) for A1. Energy above the 20% physical floor is 53.248 and 45.056 kWh before conversion losses, port limits or operational reserve restrictions. This is nameplate opportunity, not the energy available when an interruption starts. The actual battery state of charge (SOC) is carried forward through the entire chronological operating year.

## 3. Modelling framework

### 3.1 Development of the analytical method

The present course work grew out of a broader exploration of community energy architecture. Each step responded to a question the preceding model could not answer. The historical numerical results in this subsection explain those engineering choices. They are **not** qualified predictions from the corrected course model.

#### 3.1.1 Exploring the investment design space with PyPSA

The first quantitative question was how much demand could be served by shared PV and BESS, at what cost and with which equipment. The initial property groups and resource inputs were translated into 12 synthetic household configurations, covering five to fifteen homes with two alternative eight-home groups. Rather than assuming a single transformer or technology size, the original study considered five hypothetical transformer ratings (5, 10, 15, 20 and 25 kVA). The annual PyPSA/Linopy mixed-integer optimization varied discrete PV panels, battery modules, battery power, inverter options and operating schedules for 8,760 hours. Fixed-PV, fixed-BESS and sampled multiobjective constraints captured trade-offs among technology size, operational self-sufficiency and annualized equipment plus grid-energy cost. Each solve used perfect foresight, so these results provide a planning benchmark rather than a causal dispatch strategy.

![Figure H2. Historical sampled cost and self-sufficiency frontiers](../figures/F12_historical_joint_optimization_frontiers.svg)

Figure H2 shows the original energy-screen objective pairs and sampled nondominated points by household configuration and assumed transformer rating. Lower cost and greater self-sufficiency compete; distinct combinations can yield similar energy performance. The curve connects sampled nondominated results, not every possible Pareto-optimal configuration. The 6,840 tasks are therefore **not 6,840 Pareto-optimal designs**. They also do not demonstrate acceptable household voltage, loading, protection or real-world economics. The original annual optimization archive records 6,820 energy-screen optima and 20 infeasible tasks. These outcomes motivated a systematic reduction of repetitive designs and an electrical feasibility investigation.

#### 3.1.2 Reducing the combinations and obtaining hourly injections

Different objectives can produce identical hardware, so the task-level optimum count overstates the number of unique equipment choices. The reuse campaign retained each original task for traceability, consolidated exact hardware duplicates for computational efficiency, and identified which cases had mapped network and equipment evidence suitable for follow-up.

| Historical screening stage | Count | Interpretation |
| --- | ---: | --- |
| Annual investment/dispatch tasks | 6,840 | 12 household configurations, five hypothetical transformer ratings, sampled objectives |
| Energy-screen optima | 6,820 | 20 infeasible tasks preserved; no nodal AC qualification |
| Distinct hardware configurations | 6,339 | Exact hardware duplicates consolidated, task provenance retained |
| GIS-mapped energy-only configurations | 1,584 | Provisional geometry available |
| Mapped/hardware-screen-ready queue | 1,214 | Eligible for new SOC and AC work, not a pass count |
| Remaining distinct configurations outside ready queue | 5,125 | Unmapped or awaiting hardware review; not automatically infeasible |

Table H1. Historical task-to-hardware screening and AC follow-up register. Source: original study and campaign reuse manifests (see References).

Only three original reference designs had archived full hourly dispatch files. Other queued equipment required a separate full-year fixed-hardware redispatch to establish manufacturer-SOC-compatible power injections. This did not repeat the original investment optimization or constitute another equipment sizing optimum. The reduction from 6,339 to 1,214 was an evidence/readiness filter, not a declaration that all excluded configurations were electrically infeasible. Nor is the 1,214 count a completed annual AC validation count.

#### 3.1.3 Electrical screening: from a generic feeder to the mapped network

An energy balance can respect an aggregate transformer-import proxy while an individual home experiences unacceptable voltage. The first pandapower tests used a representative 5 kVA radial feeder and 5–15 household cases. They found undervoltage despite passing an aggregate import proxy. This established why an energy-only optimum could not serve directly as a network design. A generic feeder could demonstrate the mechanism, but its assumed routes were insufficient to identify the relevant El Arenal constraints.

![Figure H3. EPM-mapped LV topology and assumed service connections](../figures/H03_EPM_mapped_LV_topology.png)

The next pandapower model used EPM mapped transformer IDs, nodes and LV sections, with explicit provisional household services (Figure H3). The original grouping was refined into the matched A0 and nearest-transformer A1 hypotheses shown in Figure 1. Alternative STAR and MST routes at 92395 retained the same four households. The geographic analysis distinguished recorded backbone lines from modeled service paths, and examined the effects of active power, inverter location and local Volt-Var control. Sampled-hour tests showed that improving low voltage through reactive power could increase transformer apparent-power loading, losses or overvoltage elsewhere. This led to coordinated AC screening, full-year validation and SOC-consistent active-power feedback rather than a conclusion based on favorable snapshots.

A historical seven-house example at 94022 illustrates the progression. Its 26-panel, five-module BESS and 7.6 kVA inverter design achieved 8,756/8,760 annual hours within the original 0.97–1.03 pu research voltage screen after manufacturer SOC limits were applied. Full-year SOC-consistent redispatch based on AC feedback raised this to 8,760/8,760 without changing hardware. The separate twelve-house 106039 example used 41 panels, eight battery modules and a 12 kVA inverter with a hypothetical 5 kVA transformer. These numerical examples are **historical balanced-model results**, under different resource and network assumptions, not qualified final course configurations. Their significance is methodological: the energy schedule, electrical feasibility, nameplate assumptions and available equipment must be assessed jointly. A solution that was attractive under hypothetical equipment assumptions need not be suitable for the existing infrastructure.

#### 3.1.4 Defining the transformer-constrained course investigation

The course scope narrowed the design question to five existing transformer territories and the 34 matched households, without transformer expansion or assuming new larger community feeders. The existing ratings are four 5 kVA units and one 3 kVA unit. The PV and inverter sizing rule in Section 2.3 fixes 7/12 panels and 3/5 kVA converters; each A0/A1 portfolio has 55 panels (23.925 kWp). The earlier search included larger PV and inverter sizes and hypothetical transformer ratings, so this scope decision required a separate set of matched fixed-hardware and chronological simulations. It is not a direct numerical final shortlist obtained simply by removing rows from the 1,214-candidate queue.

CR08A froze comparative hardware and control cases from earlier course screening using a lexicographic criterion: minimize reference electrical failures, then severe failures across both export-policy trajectories, followed by reference zero-export imports and lower reserve. Both complete A0 and A1 assignments were retained as hypotheses, with STAR counted once in each community portfolio and MST kept as a separate routing diagnostic. This produced the fixed reference cases listed in Table 1, comprising 13 battery modules for A0 and 11 for A1. The purpose was a feasibility-first research comparison, not a proof of an economic optimum or a recommendation to construct the selected configurations.

#### 3.1.5 Correcting the physical model before drawing final conclusions

The source-to-model audit on 11 December identified a limitation in the earlier balanced electrical representation: it did not explicitly place the complete household load on an individual 120 V line-to-neutral terminal or retain the actual neutral-conductor calibre in the network model. It also prompted correction of the PV resource and device envelope. The previous network-dependent results were therefore preserved as historical evidence, rather than carried forward as verified voltage, thermal, loss or feasibility predictions. All final quantitative comparisons in Chapters 4–9 use corrected evidence unless a result is expressly identified as historical or supporting.

The corrected framework represents fixed provisional household terminal wiring, explicit split-phase conductors and neutral, half-winding current, 240 V line-to-line converter injection, corrected solar resource, and physical battery SOC. The corrected calculations received independent checks, including representative OpenDSS/nodal witnesses. With the model foundation qualified, the course work tested grid-only operation first, then PV, frozen BESS configurations, alternative causal controller operation and incremental battery sizing. The resulting operating states then became inputs to the interruption and recovery study.

**Engineering progression:** the historical optimization and pandapower development supplied the evidence for screening and scope definition. The 1,214-design queue remained a readiness register; the course scope decision was not a pass/fail reduction of that queue. Only the corrected stages after the scope transition underpin current numerical performance claims.

```mermaid
flowchart TD
    G["Provisional 35-property grouping and 2025 inputs"] --> P["PyPSA investment sweep: 6,840 tasks"]
    P --> O["6,820 energy-screen optima; 20 infeasible"]
    O --> D["6,339 distinct hardware configurations"]
    P --> A["pandapower: representative feeder, GIS, AC feedback and uncertainty"]
    D --> Q["1,214 mapped/hardware-screen-ready designs; not AC passes"]
    A --> Q
    Q --> S["Course scope decision: 34 homes, A0/A1, existing 3/5 kVA"]
    A --> S
    S --> F["Fixed PV and BESS comparison cases; physical-model correction"]
    F --> B["Corrected grid-only, PV, fixed BESS and causal controller"]
    B --> C["400 scalar capacity cases; four capacity changes revalidated"]
    C --> U["Electrical and source uncertainty; actual-SOC outage and recovery"]
    U --> R["Conditional adaptive capacity; no field design approved"]
```

![Figure 3. Sequence of the corrected integrated investigation](../figures/COURSE_story_spine.svg)

Figure 3 expands the corrected part of this sequence: resource and geography determine demand per transformer; the grid-only reference reveals pre-existing constraints; PV changes daytime flows; storage modifies chronological flows and SOC; those states establish the initial conditions for resilience analysis. In this way, the outage study uses the energy that would actually be available under normal operation, rather than an independently assumed full battery. Chapters 4–6 examine what annual grid-connected performance is possible under the existing infrastructure; Chapters 7–8 then evaluate the remaining vulnerability and adaptive capacity.

### 3.2 Energy accounting and battery control

All annual trajectories use 8,760 hourly intervals. The storage state is expressed in physical kWh. For a battery of n modules, the upper limit is 5.12n kWh and the physical minimum is 1.024n kWh. For an hourly interval of duration Δt,

E(t+1) = E(t) + η_b P_ch(t) Δt − P_dis(t) Δt / η_b,

where P_ch and P_dis are DC terminal powers, and η_b = √0.95 is the one-way battery efficiency. The inverter efficiency η_i is 0.95. At the DC bus, available PV plus battery discharge equals battery charging plus inverter AC output divided by η_i plus curtailed DC energy. The battery port is limited to the minimum of 2.24n kW, 5.376 kW and, for the 3 kVA equipment, the 3 kW proxy bound. No energy is created by a slack source, and no grid charging or battery export is permitted.

The two connected operating policies are distinguished by how they use stored energy. HOLD serves demand from PV first and permits ordinary discharge only above its normal SOC reserve. Surplus can charge the battery or be exported, subject to the applicable export policy. RELEASE uses the same daylight principle but changes nighttime behavior: it holds energy when the zero-injection electrical state passes the screens, and can release reserve when a tested active-power dispatch removes the current-state electrical exceedance. It cannot discharge below the physical minimum. The controller is causal and does not use future hourly values. Annual storage trajectories satisfy cyclic SOC closure so that the comparison does not receive free initial stored energy.

### 3.3 Electrical model and validation

The distribution network represents 120 V line-to-neutral household connections and 240 V line-to-line converter injection. Each house draws its complete complex load from a fixed leg to neutral. The model retains the three conductors, their impedance matrices and the transformer winding representation. For a 1.2 kW unity-power-factor house at 120 V the current is 10 A; the same active power injected line-to-line at 240 V corresponds to 5 A in opposing legs. The latter supplies no direct neutral injection. Individual downstream constant-power loads nevertheless respond to their changed terminal voltage, so their branch and neutral currents may change indirectly.

The transformer is represented using conditional 3 and 5 kVA impedance and loss parameters, a nominal ideal primary of 7,621 V, and fixed tap settings. The 5 kVA proxy includes 90 W load loss and 30 W no-load loss; the 3 kVA proxy uses 70 W and 21 W. The secondary model includes winding and neutral effects; the permissible half-winding current is assessed independently of total primary current. Proposed cables use conductor-specific impedance, temperature and spacing proxies. The service connections include modeled extensions and copper stubs. The exact field values require verification.

Each household consumes active and reactive power at the specified power factor. The solver enforces Kirchhoff's current and voltage laws and computes network losses, PCC import/export, household voltages and conductor and winding currents. Net PCC power satisfies P_grid = P_demand + P_loss − P_inverter. The voltage screen is 114–126 V line-to-neutral and 228–252 V line-to-line. Current screens compare individual conductor, primary and half-winding current with their modeled ratings. A converged power flow is not necessarily a passing electrical state.

Independent reconstruction of complex currents, branch voltage drops, loss accounting and SOC balances checks the stored hourly results. Representative operating points also receive an independent OpenDSS or nodal formulation check. This demonstrates numerical consistency under common model assumptions; it cannot substitute for measured field impedance, attachment or loading data.

### 3.4 Scenario design and indicators

| Scenario dimension | Values | Purpose |
| --- | --- | --- |
| Generation and storage | Grid only; PV only; PV plus fixed or larger batteries | Isolate energy and electrical effects |
| Association and route | A0/A1; STAR/MST | Quantify geography and grouping dependence |
| Network condition | Reference PF 0.98 / assumed route factor 1; severe PF 0.95 / factor 1.6 | Represent increased reactive demand and uncertain service routes |
| Terminal wiring | ID alternating; distance alternating; distance block | Test dependence on unknown fixed L1/L2 assignment |
| Export | Surplus export; matched zero export | Assess generation use and operating constraints |
| Source voltage | 0.97, 1.00, 1.03 pu; tap zero in matched sensitivity | Test upstream operating uncertainty |
| Outage | Upstream loss; 1/2/4/8/24h actual SOC; GFL no intentional supply; ideal GFM energy proxy; selected static island and 72h recovery; second energy event after 24/72h | Evaluate energy adequacy, electrical continuity, seasonality, reserve trade-offs and recovery |

Table 2. Scenario dimensions and analytical purpose.

The reference route factor applies to the assumed paths; the severe factor does not stretch mapped EPM backbone lengths. The reference terminal assignment is a fixed ID-alternating hypothesis, not a measured distribution of phases. Only bounded subsets of the alternatives are replayed at different source voltages. These comparisons distinguish the causes of vulnerability rather than imply an exhaustive combination of all possible disturbances.

The primary energy indicators are annual grid purchases, exports, curtailed PV and battery throughput. Electrical indicators are minimum/maximum household voltage, loading, and the number of hours in which at least one electrical screen is exceeded. A territory-hour is counted once even when several limits fail simultaneously; sums across five territories need not equal unique clock hours. Outage indicators are energy not supplied (ENS), demand served, continuous full-load service and time to reach normal SOC or reserve after restoration. All reported full-community outage results require simultaneous service in every territory.

## 4. Existing network: the starting point for adaptation

The grid-only annual case provides the baseline before PV or storage is introduced. This is necessary because otherwise an electrical problem already present under household demand could be incorrectly attributed to the introduction of distributed generation.

| Territory | Annual demand kWh | Grid import kWh | Network losses kWh | Min household V | Max half-winding A | Winding overload h | Any exceedance h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A0 106039 | 22,776 | 23,610 | 833.8 | 108.48 | 27.62 | 235 | 1359 |
| A0 113699 | 7,592 | 7,918 | 326.4 | 112.74 | 10.41 | 0 | 26 |
| A0 85398 | 7,592 | 8,032 | 439.9 | 107.90 | 11.08 | 0 | 639 |
| A0 94022 | 18,980 | 19,791 | 811.2 | 104.02 | 23.56 | 23 | 2596 |
| A1 106039 | 20,878 | 21,670 | 792.3 | 107.74 | 27.65 | 145 | 1832 |
| A1 113699 | 11,388 | 11,897 | 508.7 | 108.62 | 15.11 | 51 | 785 |
| A1 85398 | 9,490 | 9,999 | 508.5 | 108.18 | 14.96 | 0 | 796 |
| A1 94022 | 15,184 | 15,805 | 621.3 | 105.69 | 19.13 | 0 | 1395 |
| 92395 MST | 7,592 | 8,024 | 431.9 | 103.90 | 11.28 | 0 | 1699 |
| 92395 STAR | 7,592 | 8,025 | 432.7 | 106.16 | 11.29 | 0 | 733 |

Table 3. Nominal-source grid-only reference. A0/A1 and STAR/MST are alternative geometries and must not be added as one physical community.

There are 11,860 exceedance case-hours across the ten alternatives, of which 454 include half-winding overload. In 331 of the winding-overload hours the primary current remains within its limit. An aggregate transformer kVA assessment would therefore miss many unbalanced-secondary constraints. The lowest modeled household voltage is 103.90 V in the proposed MST geometry. For A0 94022, the minimum is 104.02 V and 2,596 hours fail at least one screen. At A0 113699, in contrast, only 26 hours fail. These differences establish that the community has heterogeneous local constraints even though its household annual consumption assumption is common.

![Figure 4. Decomposition of severe-condition household voltage drop](../figures/COURSE_voltage_drop.svg)

Figure 4 separates the worst-hour drop between transformer secondary, feeder and individual service path. In the severe MST case, the lowest 91.09 V consists of approximately 1.27 V transformer drop and 27.62 V feeder drop, with negligible final service drop. For the severe STAR alternative, the predominant drop is instead the 22.84 V individual service path. For 85398, the service extensions dominate. Storage at the transformer can alleviate upstream loading and some transformer voltage drop, but cannot bypass the impedance between the secondary and the household. This mechanism explains the residual voltage vulnerability observed in subsequent PV and battery cases.

These are modeled constraints rather than measured defects. The original association is uncertain, and the voltage limits are research screens rather than confirmed EPM compliance thresholds. Under a diagnostic ±10% band, household undervoltage counts fall to 68, 55 and 166 case-hours for the three terminal hypotheses, while the reference 454 winding-overload hours include 132 hours above 110% of modeled half-winding rating. The operator's actual voltage limits, source voltage, winding characteristics and metering data are needed to judge field significance.

## 5. Reducing grid dependence: PV, battery sizing and control

### 5.1 From grid-only to PV-only operation

PV reduces grid purchases during the daytime, but the transformer and feeder must also serve the evening peak and respond to surplus generation. The PV-only case therefore establishes both the energy benefit of solar and the limits of an adaptation that depends directly on sunlight.

![Figure 5. Annual grid imports at each territory](../figures/COURSE_site_imports.svg)

| Territory | Grid import kWh | PV import kWh | Fixed BESS import kWh | PV export kWh | Fixed BESS export kWh | Fixed BESS charge / discharge DC kWh |
| --- | --- | --- | --- | --- | --- | --- |
| A0 106039 | 23,610 | 17,144 | 16,803 | 351.9 | 0.0 | 371.3 / 352.7 |
| A0 113699 | 7,918 | 5,138 | 4,014 | 1,167.7 | 0.4 | 1,235.7 / 1,174.0 |
| A0 85398 | 8,032 | 4,860 | 1,680 | 3,561.6 | 247.0 | 3,509.1 / 3,333.6 |
| A0 94022 | 19,791 | 13,743 | 13,076 | 749.5 | 58.5 | 729.5 / 693.0 |
| A1 106039 | 21,670 | 15,394 | 14,999 | 530.8 | 122.1 | 431.4 / 409.8 |
| A1 113699 | 11,897 | 8,339 | 8,001 | 417.9 | 69.6 | 368.1 / 349.7 |
| A1 85398 | 9,999 | 6,209 | 3,445 | 2,955.0 | 75.0 | 3,047.3 / 2,894.9 |
| A1 94022 | 15,805 | 10,482 | 9,284 | 1,452.6 | 207.4 | 1,315.6 / 1,249.8 |
| 92395 MST | 8,024 | 4,848 | 1,677 | 3,557.9 | 252.2 | 3,499.7 / 3,324.7 |
| 92395 STAR | 8,025 | 4,849 | 1,678 | 3,557.4 | 252.1 | 3,499.3 / 3,324.4 |

Table 4. Annual reference territory results, surplus export.

The table reveals two different battery use cases. A0 106039 consumes nearly all available solar generation directly, with PV-only exports of roughly 352 kWh/year. Storage therefore offers little additional energy shifting, reducing grid imports by only about 341 kWh/year compared with PV alone. At A0 85398 and the 92395 STAR site, PV-only exports exceed 3,500 kWh/year and storage can absorb a much larger surplus. A0 85398 reduces purchased energy by approximately 3,180 kWh/year after storage is added. A battery of the same nominal capacity can therefore deliver very different benefits depending on the local ratio of PV output to coincident demand.

For the reference STAR portfolios, PV alone reduces imports from 67.38 to 45.73 MWh for A0 and from 67.40 to 45.27 MWh for A1. These reductions are approximately 32.12% and 32.83%. The PV-only results do not remove the lowest nighttime household voltages. This establishes that an energy benefit does not necessarily translate into an improvement at the critical electrical operating hour.

### 5.2 Storage capacity, solar utilization and adaptive dispatch

The frozen CR08A configurations in Table 1 are the starting comparison, not the result of a fresh optimization in the corrected model. The correction made revalidation necessary. The ability to store solar surplus is limited by the battery energy capacity, charge/discharge port and inverter output. Increasing battery size cannot create more surplus energy. A discrete capacity screen examines zero to four modules and reserve levels of 20% and 60% under both electrical conditions and export policies. This screen uses the existing PV-only opportunity and an archived voltage/loss proxy; it guides candidate choice but does not independently establish AC feasibility.

![Figure 6. Marginal storage benefits for a heavily loaded and lightly loaded territory](../figures/COURSE_storage_opportunity.svg)

Figure 6 compares A0 106039 and A0 85398 at a 20% normal reserve. In the heavily loaded territory, the incremental import reduction saturates by approximately two modules because little solar energy is available for charging. The lower-demand territory offers a larger shifting opportunity. The screen motivates comparing discrete batteries rather than increasing all installations indiscriminately.

The fixed configurations are then evaluated with chronological AC-coupled operation. In heavily loaded territories, the storage objective is not only to shift energy but also to support stressed nighttime operation. HOLD and RELEASE are compared using the same fixed hardware. For the reference STAR portfolios, the mixed selection of RELEASE at stressed sites and HOLD elsewhere reduces exceedances from 4,193 to 3,608 for A0 and from 4,444 to 3,520 for A1, corresponding to reductions of 13.95% and 20.79%. The annual purchased-energy difference is modest: around 78 and 92 kWh, respectively. Thus the principal added benefit of the adaptive nighttime control is electrical support rather than annual energy savings.

RELEASE supplies nighttime support during 611 and 987 territory-hours in the reference A0 and A1 STAR portfolios. These are counts of support operation, not a guarantee of outage readiness. In the more adverse network conditions, the same control reduces exceedances from 13,526 to 12,969 (A0) and 13,731 to 12,738 (A1), but cannot overcome every voltage and loading problem. The remaining minimum household voltage is governed by downstream constraints.

### 5.3 Testing whether additional battery capacity helps

The scalar opportunity analysis contains 400 annual energy-screen cases across zero to four modules, two reserves, two network conditions and both export policies. At the frozen normal reserve, the screening rule selects the smallest module count that captures at least 95% of the four-module incremental import savings in both reference and severe conditions. This produced four changes to the fixed comparison designs. Each changed design was then evaluated with the same causal RELEASE controller, rather than relying on the scalar HOLD opportunity estimate. The remaining six geometries retain the fixed design. The criterion identifies candidates with diminishing marginal energy benefit; it does not minimize investment cost or guarantee electrical feasibility.

| Territory | Module change | Ref import savings kWh/y | Severe savings kWh/y | Ref exceedances before/after | Severe before/after |
|---|---|---:|---:|---:|---:|
| A0 94022 | 2 → 3 | 44.31 | 50.21 | 1736 / 1698 | 4358 / 4334 |
| A1 106039 | 1 → 3 | 118.53 | 126.13 | 1318 / 1225 | 2401 / 2312 |
| A1 113699 | 1 → 2 | 63.12 | 42.12 | 440 / 418 | 956 / 909 |
| A1 94022 | 3 → 4 | 48.89 | 62.48 | 733 / 715 | 2778 / 2772 |

Table 5. Incremental battery-capacity comparison at unchanged controller and reserve.

Additional modules reduce imports and exceedances marginally. A0 candidate portfolio has 14 modules (71.68 kWh), A1 15 (76.80 kWh), versus 13/11 originally. Neither larger portfolio is adopted as a final field configuration; the resilience comparisons in Section 7 explain whether these increments improve outage service. Both fixed and larger designs remain comparison cases because residual electrical constraints and uncertainty prevent a defensible single optimum.

The additional 5.12 kWh in A0 and 20.48 kWh in A1 reduce annual reference grid purchases by about 44 and 231 kWh at community level. Those increments are small relative to 64,532 kWh demand. The larger designs also reduce reference screen counts only modestly, so the subsequent outage study is required to evaluate whether the additional stored energy provides meaningful resilience.

### 5.4 Community energy and electrical results

![Figure 7. Annual grid imports under alternative operating configurations](../figures/FA54_corrected_imports.svg)

| Condition | Portfolio | Grid only kWh | PV only kWh | Fixed HOLD kWh | Mixed fixed kWh | Mixed larger kWh |
| --- | --- | --- | --- | --- | --- | --- |
| REFERENCE | A0 STAR | 67,376 | 45,733 | 37,329 | 37,251 | 37,207 |
| REFERENCE | A1 STAR | 67,396 | 45,273 | 37,499 | 37,407 | 37,177 |
| SEVERE | A0 STAR | 67,924 | 46,181 | 37,834 | 37,775 | 37,725 |
| SEVERE | A1 STAR | 67,918 | 45,688 | 37,982 | 37,867 | 37,636 |

Table 6. Purchased electricity for the matched 34-household STAR portfolios.

Relative to grid-only operation, the mixed fixed batteries achieve reference import reductions of approximately 44.71% and 44.50%. The severe portfolios retain reductions of about 44.39% and 44.25%. These energy improvements coexist with substantially different electrical operating conditions.

![Figure 8. Annual electrical exceedance territory-hours](../figures/FA54_corrected_exceedances.svg)

| Condition | Portfolio | Grid only | PV only | Fixed HOLD | Mixed fixed | Mixed larger |
| --- | --- | --- | --- | --- | --- | --- |
| REFERENCE | A0 STAR | 5,353 | 4,591 | 4,193 | 3,608 | 3,570 |
| REFERENCE | A1 STAR | 5,541 | 4,912 | 4,444 | 3,520 | 3,387 |
| SEVERE | A0 STAR | 16,056 | 13,462 | 13,526 | 12,969 | 12,945 |
| SEVERE | A1 STAR | 16,524 | 13,663 | 13,731 | 12,738 | 12,596 |

Table 7. Union of electrical exceedances, territory-hours.

PV and storage both reduce imports, but every evaluated fixed reference and severe portfolio retains exceedances. In the reference A0 case the fixed BESS reduces the count by 32.6% relative to grid-only. In A1 it reduces it by 36.5%. Under severe conditions the residual count is more than three times the respective reference count. These results rule out a conclusion based only on energy performance or annual convergence.

### 5.5 Export policy and utilization of available solar energy

Under surplus export, PV-only exports are about 9.39 and 8.91 MWh/year in the reference A0 and A1 STAR portfolios. Adding storage and the mixed control reduces exports to 558 and 726 kWh/year, respectively. Under matched zero export the remaining surplus must be curtailed. The same stored energy opportunity is constrained by the converter and battery ports rather than compensated through artificial grid imports or battery export.

| Assignment | Condition | Fixed surplus export kWh | Fixed zero-export curtailed DC kWh | Fixed charge DC kWh (export policy) | Fixed discharge DC kWh (export policy) |
| --- | --- | --- | --- | --- | --- |
| A0 | REFERENCE | 558.1 | 590.1 | 9,344.9 | 8,877.7 |
| A0 | SEVERE | 542.5 | 573.6 | 9,260.7 | 8,797.7 |
| A1 | REFERENCE | 726.2 | 767.6 | 8,661.7 | 8,228.6 |
| A1 | SEVERE | 669.4 | 707.5 | 8,613.8 | 8,183.1 |

Table 8. Energy utilization and battery throughput for fixed STAR portfolios. Charge and discharge are DC terminal quantities, not household AC energy.

In the reference zero-export PV-only cases, curtailment is approximately 9,935 kWh DC for A0 and 9,429 kWh DC for A1. Storage reduces this loss of local solar opportunity substantially. Grid purchases remain essentially equal between the matched export policies for the fixed batteries, although voltage-screen exceedances can differ. The relevant adaptation is thus a coordinated export and storage policy that considers both local use and the operator's electrical limits; zero export is not itself proof of a safe voltage profile.

## 6. Uncertainty and vulnerability during normal operation

### 6.1 Household association and fixed terminal wiring

Geographical proximity does not determine the true electrical attachment or the loading of each winding. The A0/A1 comparison therefore tests a possible grouping change without assuming that reconnection is feasible or beneficial. At the nominal source, grid-only STAR exceedance counts are:

| Terminal hypothesis | A0 | A1 |
|---|---:|---:|
| ID alternating (reference) | 5,353 | 5,541 |
| Distance alternating | 5,556 | 3,101 |
| Distance block | 6,692 | 6,330 |

Table 9. Sensitivity of grid-only STAR exceedance territory-hours to terminal hypothesis.

The ranking changes with the terminal hypothesis. It is not possible to select A1 as the more resilient membership solely from a distance metric or the reference energy results. The adaptive capacity available through regrouping is consequently conditional on actual attachment, winding and service evidence. The first practical response is verification of these data rather than implementation of the hypothetical reassignment.

### 6.2 Route length and reactive demand

The severe case increases only assumed service-route lengths by a factor of 1.6 and reduces household power factor from 0.98 to 0.95. Higher impedance and current raise voltage drops and loading. This is a joint adverse-condition scenario, not an assertion that either parameter has its assumed severe value in the field.

At 92395, the reference fixed-battery MST and STAR cases retain 1,263 and 493 exceedance hours, respectively. Under severe assumptions the corresponding counts are 5125 and 3474. The lowest voltages are 92.23 V and 96.88 V. The alternative routing has a substantial electrical influence despite nearly identical grid-energy use. This result identifies network geometry as an important source of vulnerability and a potential adaptation lever. A route comparison does not replace a conductor survey, civil design or approval from the network operator.

### 6.3 Source voltage: a structural uncertainty

The final sensitivity experiment holds equipment and dispatch constant and changes upstream voltage, for five representative reference geometries. Both PV-only and PV+BESS are recalculated at 0.97 and 1.03 pu using source-specific power flows and physical battery chronology. The nominal and grid-only cases provide the matched comparator. Source 0.97/1.00/1.03 pu, tap 0, PF 0.98, surplus export; no severe-condition or alternate export-policy source replay.

![Figure 9. Source sensitivity across five alternative geometries](../figures/FA56_source_exceedances.svg)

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

Table 10. Matched grid, PV and fixed storage response at three source voltages.

Across these five alternative configurations (not an additive community portfolio), the fixed-BESS exceedance totals are 37,515 / 3,880 / 295 for source 0.97/1.00/1.03 pu respectively. None of the fifteen evaluated fixed-BESS geometry/source combinations is fully passing. The minimum low-source household voltage for storage is 100.51 V (MST); at high source the MST reaches 128.34 V, exceeding the upper 126 V research screen. Low-source HOLD storage at STAR/MST can increase exceedances relative to PV-only because charging changes the inverter injection schedule. Higher source voltage is therefore not a universal corrective action. Source and tap measurements, exact terminal assignments and the applicable voltage band remain essential before field design. No favorable source is adopted. The sample does not establish the response of untested geometries, controllers or export policies.

[Complete FA5.6 qualification](../results/fa56_overnight_pipeline_3198482993/publication_manifest.json) · [Three-level matched results](../results/course_team_review_2026-12-14/source_sensitivity.json).

## 7. Resilience to an upstream grid interruption

### 7.1 Definition of the disturbance and service objective

An upstream interruption removes the energy and voltage reference normally provided by the distribution grid. The exposure comprises all modeled households in the affected transformer territory. The service objective is to supply their entire modeled electricity demand without inventing a critical-load fraction or preferential household allocation. A community-wide event requires every one of the five territories to maintain service at the same time.

A grid-following inverter depends on an energized local reference; it does not intentionally supply an isolated system on its own. Its modeled intentional island energy is zero. A hypothetical grid-forming source provides an ideal local voltage reference for conditional assessment. This second case measures the energy and electrical opportunity if a suitable backup-capable system and an approved isolation arrangement were available. It is not an assertion that the installed or representative grid-following inverter can operate in that mode.

### 7.2 Energy availability over all 24-hour outage start times

Upstream grid loss is the defined stressor. Grid-following without a local voltage source provides no intentional island supply. A hypothetical ideal energized grid-forming source is an energy-only comparator, using actual pre-hour physical SOC, available device PV, DC port and nominal-voltage active-power limits. No precharge, selective household load shedding, network loss or reactive-power feasibility in this energy comparator. Each territory is a separate island; no common LV interconnection is assumed.

The year is replayed with each possible non-wrapping 24-hour start. The 56 logical battery trajectories and 20 PV-only cases produce 489,272 and 174,740 conditional events, respectively. All start times have equal weight for comparison, not because real interruptions are equally likely.

| Condition | Portfolio | GFL ENS kWh | Ideal GFM PV-only ENS | Fixed BESS ENS | Larger candidate ENS | Fixed energy served | Larger candidate energy served |
|---|---|---:|---:|---:|---:|---:|---:|
| REFERENCE | A0 STAR | 176.81 | 119.29 | 93.05 | 92.43 | 47.37% | 47.73% |
| REFERENCE | A1 STAR | 176.81 | 118.03 | 89.95 | 86.28 | 49.13% | 51.20% |
| SEVERE | A0 STAR | 176.81 | 119.29 | 93.25 | 92.35 | 47.26% | 47.77% |
| SEVERE | A1 STAR | 176.81 | 118.03 | 89.70 | 86.26 | 49.27% | 51.21% |

Table 11. Mean conditional 24-hour outage energy adequacy, kWh per event, and served demand share.

ENS is mean unserved energy per 24-hour start; portfolio values sum the five mutually exclusive territory records at the same clock coverage. All portfolios have zero full-community 24-hour starts, because at least one included territory has zero complete starts. A larger A1 portfolio increases conditional mean energy served from 49.13% to 51.20% in reference; A0 rises from 47.37% to 47.73%. At A1 94022, 3→4 modules increases complete 24-hour territory starts from 4 to 103 in reference, yet community full coverage remains zero. Mean end-SOC gap relative to normal operation is not restoration time. The bounded island AC and recovery investigation is qualified below; source sensitivity is discussed in Section 6.3. No backup capability, grid transfer, protection or procurement claim.

[Outage publication](../results/fa55a_pipeline_3196497196/publication_manifest.json) · [Territory results](../results/fa55a_pipeline_3196497196/summary.json) · [Portfolio summary](../results/course_team_review_2026-12-14/outage_portfolios.json).

![Figure 10. Conditional energy adequacy by territory](../figures/COURSE_territory_outage.svg)

Figure 10 explains why the aggregate result cannot be inferred from a single battery size or a typical household. The territories have different demand-to-PV ratios and different actual SOC distributions. For example, A0 106039 with three modules serves 31.65% of mean conditional demand, whereas the fixed 92395 STAR case serves 81.15%. The larger battery designs improve the aggregate result only modestly, and none of the matched portfolios covers a complete 24-hour start across every territory.

### 7.3 From available energy to electrical continuity

Energy availability is necessary but does not guarantee that the island can deliver power to every household. A second experiment selects low, median and high ENS start times for each of 28 fixed or larger design and network-condition alternatives, yielding 84 events. Each event contains 24 hours of island operation and 72 hours after restoration. The radial network and an independent nodal formulation agree within the verified numerical tolerances.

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

Table 12. Selected conditional island and recovery outcomes.

Each witness uses a hypothetical ideal three-wire secondary source with upstream transformer isolated; full-load P/Q, line losses, voltage, source and conductor limits. On first failed state, latch off for remainder of outage, no recharge while off or restart. This is a conservative conditional operating rule, not actual inverter or protection behavior. Selected low/median/high energy-only ENS starts are not a representative random outage sample; fixed/candidate event clocks can differ. Reasons overlap. Recovery assumes grid safely restored and follows original causal controller; first SOC crossing is not persistent restoration or transfer qualification. 75/84 reached normal SOC and 56/84 reserve within 72h (including already above at restoration); remaining events censored. The comparison establishes conditional recovery under the modeled operating policy, not approval of a physical island. [Qualified traces](../results/fa55b_pipeline_3197009209/publication_manifest.json) · [Summary](../results/fa55b_pipeline_3197009209/summary.json).

![Figure 11. Conditional island service and recovery witnesses](../figures/FA55B_island_recovery.svg)

### 7.4 Recovery is a separate dimension of resilience

Resilience includes the ability to return to a state that can withstand another interruption. Restored grid voltage does not mean that stored energy or the normal reserve has recovered. The selected event traces make this difference explicit by continuing the original causal controller after restoration and comparing its SOC with the uninterrupted normal trajectory. The system cannot recharge its battery from the grid under the modeled policy.

![Figure 12. Actual battery recovery compared with normal operation](../figures/COURSE_recovery_trace.svg)

Figure 12 shows two selected interruptions in the same four-module A1 94022 design. The low-ENS June event starts with 18.42 kWh, maintains full load for 24 hours, and ends with 5.94 kWh. The normal reserve is first reached after 16 hours of restoration and the corresponding normal SOC after 41 hours. The median-ENS May event starts with 14.69 kWh; after three hours it encounters voltage and energy/port limits and remains disconnected under the conservative full-load policy. At the end of the 72-hour recovery window it remains 4.29 kWh below the normal trajectory, without reaching its normal reserve. The comparison shows how identical equipment can produce different continuity and recovery outcomes because of the timing of the disturbance and normal operation.

In the high-ENS November witness for the same design, actual starting energy is only 4.84 kWh, close to the 4.096 kWh physical floor. Full-load supply is unavailable from the first hour. This is a concrete example of simultaneous resource, demand and reserve vulnerability, not an estimate of the probability of such an outage.

The broader selected-event comparison establishes that 75 of 84 events reach or exceed their uninterrupted SOC at least once within 72 hours, while only 56 reach their normal reserve. A reserve crossing is not proof of persistent recovery or safe transfer, and a second interruption before replenishment could therefore face a different starting condition. The investigation does not assert an annual repeated-outage reliability probability.

### 7.5 Calendar-month vulnerability and the demand-resource mismatch

The annual served-energy fraction conceals important differences over the year. To examine when resilience is weakest, the qualified outage events are grouped by their start month. Each month retains all valid start hours, including 721 starts in December because a 24-hour event cannot extend beyond the end of the modeled year. Energy shares use total demand and total ENS, rather than averaging monthly percentages with equal weights. The five territories are combined at the same clock, so a complete community-wide event requires simultaneous full service. The full analysis contains 672 territory-month and 768 portfolio-month records covering both electrical conditions, assignments, routes and export policies, and PV-only, HOLD, mixed fixed and candidate portfolio operation.

![Figure 13. Calendar-month variation in conditional energy adequacy](../figures/COURSE_monthly_resilience.svg)

| Month | Mean demand per 24h (kWh) | Available PV DC per 24h (kWh) | A0 fixed served (%) | A1 fixed served (%) |
| --- | --- | --- | --- | --- |
| Jan | 172.98 | 96.86 | 51.61 | 54.30 |
| Feb | 174.31 | 72.58 | 39.36 | 41.07 |
| Mar | 184.20 | 84.33 | 43.39 | 45.52 |
| Apr | 183.71 | 86.42 | 44.63 | 46.09 |
| May | 184.87 | 89.21 | 44.83 | 46.51 |
| Jun | 148.44 | 93.08 | 58.81 | 60.65 |
| Jul | 148.60 | 102.04 | 63.86 | 65.32 |
| Aug | 150.14 | 96.82 | 60.03 | 62.39 |
| Sep | 200.10 | 97.58 | 46.07 | 47.42 |
| Oct | 201.27 | 85.68 | 40.52 | 41.65 |
| Nov | 201.26 | 79.65 | 37.48 | 38.59 |
| Dec | 172.31 | 83.68 | 46.10 | 48.51 |

Table 13. Reference STAR portfolio outage energy by month of start, surplus-export operation before interruption.

July has the highest conditional served share (63.86% and 65.32% for A0 and A1), whereas November has the lowest (37.48% and 38.59%). Mean demand per event rises from 148.60 to 201.26 kWh, while available DC PV falls from 102.04 to 79.65 kWh. February also exhibits low adequacy, despite lower demand than November, because available solar energy is lower. The combination of demand timing, resource and actual storage history explains why a single annual mean is an insufficient planning indicator. These are associations within the 2025 weather and synthetic-demand year, not isolated causal climate effects or a prediction of future seasonal outage probability.

### 7.6 Adaptive reserve control: electrical support versus emergency energy

The connected results in Section 5 demonstrate that RELEASE can improve electrical operation without increasing hardware. The corresponding resilience question is whether the use of reserve energy reduces the ability to withstand an unexpected interruption. To isolate the controller effect, the five RELEASE territories are compared against their qualified HOLD counterparts at identical module count, 60% normal reserve, demand, resource, network condition, export policy and outage-start clock. Existing RELEASE energy-event arrays are reused, and all 174,740 HOLD events are evaluated by both vector and independent scalar formulations. The maximum absolute numerical difference between those formulations is 2.13e-14 in the respective stored quantities.

| Reference territory | Connected exceedance h HOLD / RELEASE | Mean starting SOC kWh HOLD / RELEASE | Mean 24h ENS kWh HOLD / RELEASE | Starts with worse ENS under RELEASE |
| --- | --- | --- | --- | --- |
| A0 106039 | 1199 / 951 | 9.40 / 4.72 | 38.33 / 42.65 | 8222 / 8737 |
| A0 94022 | 2073 / 1736 | 6.51 / 4.07 | 30.10 / 32.29 | 7687 / 8737 |
| A1 106039 | 1570 / 1318 | 3.25 / 2.14 | 37.30 / 38.28 | 7114 / 8737 |
| A1 113699 | 726 / 440 | 3.26 / 2.22 | 18.77 / 19.71 | 6590 / 8737 |
| A1 94022 | 1119 / 733 | 10.08 / 8.43 | 18.06 / 19.63 | 5745 / 8737 |

Table 14. Matched reserve-control comparison at reference conditions, surplus export.

RELEASE increases mean conditional ENS in all twenty matched comparisons. Across the logical paired starts, 141,004 (80.69%) have higher ENS, 6,744 (3.86%) have lower ENS, and 26,992 (15.45%) are unchanged within the numerical comparison tolerance. RELEASE begins below the normal reserve at 135,572 starts, whereas HOLD begins below it at none. These counts include both export policies and alternative electrical conditions; they are not independent observed outages.

![Figure 14. Connected feasibility and emergency energy trade-off](../figures/COURSE_reserve_tradeoff.svg)

| Condition | Portfolio | HOLD served (%) | Mixed fixed served (%) | Mixed larger served (%) | HOLD / mixed fixed mean ENS (kWh) |
| --- | --- | --- | --- | --- | --- |
| REFERENCE | A0 STAR | 51.06 | 47.37 | 47.73 | 86.53 / 93.05 |
| REFERENCE | A1 STAR | 51.10 | 49.13 | 51.20 | 86.45 / 89.95 |
| SEVERE | A0 STAR | 50.99 | 47.26 | 47.77 | 86.65 / 93.25 |
| SEVERE | A1 STAR | 51.04 | 49.27 | 51.21 | 86.57 / 89.70 |

Table 15. Portfolio-level reserve and capacity trade-off.

For the reference A0 portfolio, the fixed mixed controller reduces connected exceedances from 4,193 to 3,608 territory-hours, but reduces conditional outage energy served from 51.06% under HOLD to 47.37%. For A1 the corresponding values are 4,444 to 3,520 territory-hours and 51.10% to 49.13%. The larger A1 mixed design recovers the mean energy share of the fixed HOLD design, but does not provide complete community-wide coverage. The results identify a genuine conflict between two adaptation objectives. Preserving stored energy improves emergency preparedness; using it conditionally supports the connected network. Neither control policy is unconditionally preferable. The choice requires an agreed service objective, outage exposure and coordination with EPM. Varying the normal reserve percentage or implementing a forecast-based controller has not been evaluated in this matched coupled comparison.

### 7.7 Consecutive interruptions and incomplete recovery

A further interruption may occur before the battery has returned to its normal operating state. The 84 qualified first-island and recovery traces are used to initiate a second 24-hour conditional energy event after 24 or 72 hours of restored operation. The comparator starts the second event from the uninterrupted normal SOC at the exact same time. Demand, PV and equipment are identical; only the initial SOC differs. All 168 proposed events fit within the year, and the second-event energy calculations agree with an independent physical DC update.

![Figure 15. Consequences of incomplete recovery for a second interruption](../figures/COURSE_repeated_outages.svg)

| Restored-grid interval (h) | Selected second events | Higher ENS | Lower ENS | Equal ENS | Mean ENS change (kWh) | Maximum increase (kWh) |
| --- | --- | --- | --- | --- | --- | --- |
| 24 | 84 | 19 | 17 | 48 | 0.225 | 4.376 |
| 72 | 84 | 12 | 12 | 60 | 0.074 | 3.968 |

Table 16. Second-event ENS difference relative to a same-clock uninterrupted SOC.

The mean additional ENS is small across the selected events, but the distribution is not uniform. After 24 hours of restored operation, 19 events have higher ENS and 17 have lower ENS; after 72 hours these counts are 12 and 12. A first interruption can leave the battery with more energy than normal operation, particularly if full-load service is disconnected and the stored energy is conserved. This explains why not every second event is worse. The largest additional ENS after 24 hours is 4.376 kWh in the reference A1 94022 median-ENS witness, with actual starting SOC energy 8.00 kWh instead of 12.73 kWh. Even after 72 hours, a selected witness in the same design has 3.968 kWh additional ENS. Thus elapsed recovery time alone cannot guarantee readiness; actual SOC and the subsequent demand-resource conditions matter.

The first event is a static electrical full-load island experiment with latch-off, whereas the second is an ideal-source energy calculation allowing partial aggregate demand supply. The two event ENS values are not added as if they were measured under the same service definition. No second-island AC feasibility, actual interruption probability or multi-year reliability claim is made. The matched second-event comparison quantifies the energy consequence of the preceding operation and recovery history.

[Seasonal, matched control and consecutive-event numerical evidence](../results/fa57_pipeline_3200642377/summary.json) and [publication record](../results/fa57_pipeline_3200642377/publication_manifest.json).

### 7.8 Duration sensitivity from one hour to four weeks

The preceding 24-hour and sequential-event results establish the trade-off between normal operation and reserve availability. To separate initial reserve capacity from the energy that can be sustained through recurring PV generation and charging, the independent single-event sweep varies interruption duration rather than imposing a fixed blackout length.

The one-shot course pipeline 3269630001 published PASS at commit 658bdc0b. The six new durations comprise 1,383,966 logical territory-event evaluations: 1,178,934 independently computed vector events and 205,032 exact HOLD reuses. Independent scalar witnesses number 15,337, with maximum absolute discrepancy 2.274e-13 in compared model quantities. All ten published artifact sizes and SHA-256 hashes match the manifest. The earlier five durations are carried forward from qualified evidence. No new AC or LP simulations were performed.

Each window lies entirely within frozen 2025; it does not wrap across the year boundary. The reference STAR/SURPLUS_EXPORT portfolios and each controller's archived grid-connected start SOC are unchanged. The ideal-source hourly energy envelope gives the following energy served shares (ratio of mean served energy to mean demand). Counts refer to community-wide complete energy service, not qualified dynamic electrical continuity.

| Duration | Eligible starts per portfolio | PV-only A0 / A1 | Mixed RELEASE A0 / A1 | HOLD A0 / A1 | Full-service starts HOLD A0 / A1 |
|---|---:|---:|---:|---:|---:|
| 1 h | 8,760 | 32.53 / 33.24% | 64.97 / 71.86% | 89.16 / 87.27% | 3,686 / 3,484 |
| 2 h | 8,759 | 32.54 / 33.25% | 58.25 / 64.44% | 83.70 / 77.02% | 2,890 / 2,540 |
| 4 h | 8,757 | 32.54 / 33.25% | 52.82 / 57.97% | 70.14 / 66.79% | 2,030 / 1,669 |
| 8 h | 8,753 | 32.56 / 33.27% | 49.76 / 53.42% | 60.12 / 58.67% | 587 / 412 |
| 12 h | 8,749 | 32.56 / 33.27% | 48.68 / 51.59% | 56.03 / 55.50% | 11 / 0 |
| 24 h | 8,737 | 32.54 / 33.24% | 47.37 / 49.13% | 51.06 / 51.10% | 0 / 0 |
| 48 h | 8,713 | 32.54 / 33.25% | 46.75 / 47.76% | 48.60 / 48.75% | 0 / 0 |
| 72 h | 8,689 | 32.54 / 33.25% | 46.54 / 47.30% | 47.77 / 47.97% | 0 / 0 |
| 168 h | 8,593 | 32.54 / 33.25% | 46.31 / 46.78% | 46.83 / 47.07% | 0 / 0 |
| 336 h | 8,425 | 32.54 / 33.25% | 46.21 / 46.58% | 46.48 / 46.73% | 0 / 0 |
| 672 h | 8,089 | 32.50 / 33.22% | 46.06 / 46.38% | 46.19 / 46.45% | 0 / 0 |

![Duration response under identical fixed hardware and matched start SOC](../results/islanding_duration_pipeline_3269630001/duration/duration_comparison.svg)

At 672 h, the mean community demand is 4,957.87 kWh. HOLD serves 2,290.03/2,302.88 kWh and leaves 95.28/94.82 kWh/day unserved (A0/A1). Median event service is 43.94/44.09%; the 5th to 95th percentiles are 38.73–60.16% and 38.76–60.99%. The gap between HOLD and mixed RELEASE shrinks from 24.19/15.41 percentage points at 1 h to 0.13/0.07 points at 672 h. Start SOC has a finite contribution; recurrent PV and battery cycles dominate longer events. A0 ranks higher under HOLD for short durations through 12 h, while A1 ranks higher at 24 h and beyond; A1 ranks higher under mixed RELEASE throughout. No 24 h or longer start supplies all demand under these configurations. In 28-day events, HOLD service varies with start month from 38.98/39.03% in November to 58.96/59.65% in July; December has only 73 eligible starts because events cannot wrap. This is a seasonal cohort comparison, not observed outage likelihood.

[Manifest](../results/islanding_duration_pipeline_3269630001/publication_manifest.json) | [Duration table](../results/islanding_duration_pipeline_3269630001/duration/duration_comparison.csv) | [Portfolio tail and first-loss metrics](../results/islanding_duration_pipeline_3269630001/duration/long_outage_portfolios.csv) | [Monthly starts](../results/islanding_duration_pipeline_3269630001/duration/long_outage_months.csv) | [Territory results](../results/islanding_duration_pipeline_3269630001/duration/long_outage_territories.csv).

The economics of this duration response are evaluated in §9.1.3.

## 8. Integrated vulnerability and adaptive capacity

### 8.1 Assessment framework

The preceding results are brought together through a vulnerability assessment. A **stressor** is the event or condition that challenges the energy system. **Exposure** identifies the people, assets or services affected. **Sensitivity** describes the physical or organizational characteristics that make the exposure consequential. **Impact** is the observed modeled consequence. **Adaptive capacity** is the ability to respond to the disturbance, reduce the consequence or restore readiness. The residual vulnerability is what remains after the response.

The distinction prevents a common interpretive error: a battery is an adaptation resource, but the existence of a battery is not evidence that the system can supply all demand or recover within a required time. Its available energy, power, network conditions and control determine its actual contribution.

| Stressor / scenario | Exposure and sensitivity | Observed impact | Evaluated adaptation and remaining limitation |
| --- | --- | --- | --- |
| Evening peak and coincident demand | Homes sharing a small transformer, fixed unequal winding loads, low PV | 454 nominal reference winding overload case-hours; 331 with primary current passing | RELEASE reduces reference STAR exceedances 13.95%/20.79% versus HOLD; residual feeder/winding constraints remain |
| Weak voltage and uncertain routes | Long feeders, service impedance, assumed geometry, terminal wiring | Severe MST minimum 91.09 V grid-only; fixed A0 STAR exceedances 12,969 | STAR/MST comparison and route uncertainty identify network adaptation needs; actual conductor/route changes require design and approval |
| Source voltage variation | Every connected home exposed to upstream voltage; limited local voltage headroom | Five fixed BESS configurations: 37,515 / 3,880 / 295 exceedance case-hours across .97/1/1.03 pu; high-source MST 128.34 V | Source/tap verification and coordinated voltage management are high-priority structural adaptations; favorable voltage not assumed |
| Low solar and demand mismatch | Seasonal/weather resource and evening load | Reference fixed STAR served share falls from 63.86% / 65.32% in July to 37.48% / 38.59% in November | Storage and PV-first control shift available solar, but finite surplus and reserve constrain effectiveness; no separate multi-year drought experiment |
| Export constraint | Limited ability to inject surplus; PV opportunity and inverter limits | Reference zero-export PV-only curtailment about 9.94/9.43 MWh DC per A0/A1 portfolio | Storage reduces curtailment; export controls and electrical validation both required |
| Upstream 24-hour loss | All modeled loads, actual pre-event SOC, GFL dependence and potential island source | GFL zero intentional supply; ideal GFM fixed reference mean served 47.37%/49.13%; zero full-community starts | Larger storage increases served fraction to 47.73%/51.20%; source-forming and transfer capability unverified |
| Island power/voltage limit | Source legs, neutral, feeder, active/reactive demand and port limit | Only 5 of 42 selected reference and 0 of 42 severe events maintain continuous 24h full service | Conditional island evaluation demonstrates physical limits; approved prioritization, restart and actual GFM design require additional evidence |
| Recovery and reserve depletion | Battery may be depleted after outage or nighttime grid support | 9 of 84 selected events do not reach normal SOC; 28 do not reach normal reserve within 72h | Matched HOLD preserves reserve at all evaluated starts; RELEASE increases mean ENS in all matched cases; second-event energy penalty up to 4.376 kWh after 24h and 3.968 kWh after 72h. Actual second-island AC and probability unresolved |
| Economic, social and institutional constraints | Shared assets, member participation, access, affordability, operation and EPM interface | No measured household affordability, disruption impacts, governance effectiveness or willingness to share | Transparent accounting, participatory decisions, maintenance arrangements, agreed reserve and service priorities; consultation needed |

Table 17. Vulnerability and adaptive-capacity assessment. The numerical impacts are conditional on the study inputs and the stated comparison domain. Proposed actions that were not simulated or field-tested are identified as such.

### 8.2 Quantified adaptive capacity and trade-offs

Three forms of technical adaptation have been compared directly. First, the addition of PV changes energy dependence, reducing reference annual purchases by approximately one third. This reduces exposure to purchased energy but does not provide intentional island supply from a grid-following converter. Second, storage shifts surplus energy and improves the ability to withstand a loss of upstream supply if an appropriate grid-forming source exists. Fixed batteries reduce purchased energy by roughly 45%, and the ideal-source conditional energy served rises by about 15–16 percentage points relative to PV alone in the reference STAR portfolios. Third, causal RELEASE modifies battery dispatch to respond to electrical stress. It reduces exceedance counts without changing hardware, but actual SOC at a subsequent interruption can be low.

The matched reserve-control experiment in Section 7.6 quantifies this conflict: HOLD retains a higher mean emergency energy share for both fixed reference portfolios, although RELEASE reduces connected exceedances. Seasonal and consecutive-event analyses establish that the strength of the adaptation also changes with time of year and preceding SOC history. The larger battery comparison demonstrates diminishing returns. A1 adds four modules, increasing nameplate storage from 56.32 to 76.80 kWh; mean 24-hour conditional served energy rises from 49.13% to 51.20%. The remaining deficiency is not resolved by added energy capacity alone. The conditional island study shows that converter and network limits can interrupt full service before the battery reaches its physical minimum. A reserve rule is also not a guarantee that the reserve will be present at every interruption.

The results therefore support adaptation through both structural and operational measures. Structural measures concern verified wiring, service geometry, source/tap conditions, transformer loading and suitable island equipment. Operational measures concern export management, PV-first charging, reserve-aware discharge and coordination with EPM. Proposed flexible demand and prioritized services could change the outage outcome, but their magnitude has not been evaluated because household needs and agreed load priorities are not available. The analysis does not infer a quantitative critical-load benefit from full-household service results.

### 8.3 Social and institutional adaptive capacity

Electricity supports lighting, refrigeration, communications and other household activities. The earlier household survey identifies appliances and consumption patterns, but does not measure the social consequences of a particular interruption or the capacity of households to cope. The modeled unserved energy therefore cannot be translated into quantified health, food-security, livelihood or income impacts. These consequences are plausible consultation topics, not measured outcomes.

The Living Lab material treats energy as a common resource and emphasizes rules, collaborative processes and the context in which stakeholders act. The El Arenal pilot proposal similarly describes collective representation, asset ownership, contributions, decisions, benefit sharing and operation and maintenance. These considerations define a further adaptive capacity beyond the physical hardware: a community may respond more effectively to disruption when it has agreed procedures, clear responsibilities, access to information and resources for maintenance and replacement.

For an actual pilot, the community and operator would need to agree on which households are electrically associated with each asset, how energy and savings are allocated, how a normal reserve is established, who determines any emergency service priorities, and who maintains equipment and coordinates grid isolation or reconnection. Affordability requires household-specific information and transparent financing rather than inference from the homogeneous modeled annual energy demand. These institutional and social capabilities have been identified qualitatively; their existence and effectiveness must be established through engagement with the community and EPM.

## 9. Economic implications and implementation conditions

The connected performance shows that storage reduces purchased energy and exports, but the two changes have different economic meanings. The value of avoiding imports depends on the applicable tariff; the opportunity cost of using solar energy locally rather than exporting it depends on export settlement. A battery's capital, replacement, converter, installation and maintenance costs also matter.

A partial incremental sensitivity uses an annualized storage-module cost proxy of 426,951 COP per module per year and illustrative import tariffs and export credits. For the reference STAR portfolio at a tariff of 1,062.8 COP/kWh and zero export credit, the partial annual incremental benefit is +3.46 million COP for A0 and +3.66 million COP for A1. With export credit of 500 COP/kWh the corresponding values are −0.95 and −0.43 million COP. This reversal illustrates why lower grid imports alone do not establish economic attractiveness. Complete installed costs and actual settlement arrangements are not available. The quoted sensitivity is not a tariff-stratum-specific estimate: at subsidized import rates the partial battery value can be negative under the same module-cost proxy. Household-level monthly consumption, applicable subsidy thresholds and export settlement are needed. No lifecycle-optimal design or procurement recommendation is asserted.

### 9.1 Incremental economics of intentional islanding

The economically appropriate comparison is the same PV, battery, transformer and network configuration operating grid-connected without island service versus with a qualified island capability. The hybrid-converter concept already includes a battery interface. Deye's representative split-phase hybrid family supports local off-grid operation; this warrants investigating reuse before purchasing a separate inverter. It does not qualify the modeled converter for energizing an EPM-owned transformer secondary. The incremental installed cost is the necessary isolation, protection, neutral/earthing, control, commissioning and approval scope, plus a replacement or additional source only if required. Retail prices for PV-only grid-tie and hybrid inverters do not measure that incremental cost.

At reference STAR conditions and surplus export, the fixed mixed RELEASE portfolios serve 83.760 and 86.863 kWh per representative 24-hour outage start (A0 and A1); fixed HOLD serves 90.284 and 90.357 kWh respectively. Grid-following operation with no energized island supplies zero during the event by definition. Under the ideal grid-forming source assumption, the corresponding conditional gross value per start at the December 2026 [UPME residential estrato 4 rationing-cost benchmark](https://www.datos.gov.co/w/ptj2-kj7i/dneh-mcp2?cur=kHy_tpBb45k) of 2,073.83 COP/kWh is 0.174/0.180 M COP (mixed RELEASE) or 0.187/0.187 M COP (HOLD). This benchmark is not the local value of lost load or household tariff. HOLD reduces outage ENS while consuming more grid energy and increasing connected research-screen exceedances relative to mixed RELEASE; these impacts must be priced separately if the controller also changes.

The [revised islanding cost appendix](appendices/ISLANDING_COST_REVIEW_2026-12-31.md) reports matched-hardware costs, official interruption valuation and reliability-based affordability bounds. The [UPME December 2026 national rationing-cost series](https://www.datos.gov.co/w/ptj2-kj7i/dneh-mcp2?cur=kHy_tpBb45k) ranges from 2,073.83 COP/kWh (residential estrato 4) to 16,919.49 COP/kWh (CR04, deepest national rationing tier). Neither endpoint is a measurement of El Arenal's willingness to pay. EPM's [2025 investment monitoring report, table 2.3, p. 13](https://www.epm.com.co/content/dam/epm/clientes-y-usuarios/energia/plan-de-inversiones-y-expansi%C3%B3n-servicio-de-energ%C3%ADa/2025/informe-seguimiento-plan-inversiones-2025.pdf#page=13) reports system-wide SAIDI 9.14 h/user/year and SAIFI 5.68 interruptions/user/year. This gives a 1.61-hour ratio, not a local outage distribution.

The frozen 34-household demand has mean load 7.367 kW, a mean peak hour of 11.214 kW at 19:00 and an annual modeled hourly maximum of 14.792 kW. Assuming common interruptions total 9.14 hours/year and all disrupted load is served, the resulting capital-only affordability limits are as follows (15 years, real discount 8%, no incremental O&M).

| Assumed outage timing | Annual interrupted energy (kWh) | CAPEX ceiling at E4 (M COP) | CAPEX ceiling at CR04 (M COP) |
|---|---:|---:|---:|
| Uniform independent timing, mean load | 67.33 | 1.20 | 9.75 |
| Mean evening peak hour | 102.50 | 1.82 | 14.84 |
| Highest modeled hourly load, common exposure upper bound | 135.20 | 2.40 | 19.58 |

If outages are noncoincident and every household has 9.14 h of SAIDI at its own peak, the upper limit at E4 is 3.83 M COP; if only the community-mean DIU is 9.14 h, a looser heterogeneous-duration bound is 4.28 M COP at E4. These are conditional modeled bounds, not local outage evidence. Thus even perfect backup cannot support a hypothetical 5 M COP increment at E4 under any of these average-exposure cases. A HOLD portfolio would need about 3.12 representative 24-hour events annually (75 outage-hours/year, 8.2 times EPM's average) to break even at that benchmark. At the higher valuation, the 5 M COP scenario can clear the optimistic bound but remains sensitive to actual service, interruptions and costs. The short-duration replay was separately gated by that conditional upper-value sensitivity, not an installed quotation. [Pipeline 3269471468](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3269471468) qualified the 24-hour readback and the new 1/2/4/8-hour energy-only events, and published the [exact receipt and manifest](../results/islanding_economics_pipeline_3269471468/publication_manifest.json). No device prices constitute a verified installed GFM premium.

#### 9.1.1 Duration sensitivity and the reserve trade-off

Use the reference STAR portfolios, SURPLUS_EXPORT, the fixed hardware, each controller's qualified annual start SOC, and the same ideal nominal 240 V unity-PF island-source energy envelope. GFL without an energized island serves zero by definition. Every eligible 2025 hourly start is evaluated (8,760/8,759/8,757/8,753 for 1/2/4/8 h). Nine unique transformer territories and three energy configurations (PV-only, mixed RELEASE, HOLD) give 945,783 logical territory-event evaluations: 805,667 independently cross-checked scalar events and 140,116 exact HOLD reuses. Maximum scalar discrepancy is 7.11e-15 in the model's compared quantities. This is an energy replay, not an AC-island or dynamic feasibility study.

| Outage duration | PV-only energy served A0 / A1 | Mixed RELEASE A0 / A1 | HOLD A0 / A1 | Full-service starts under HOLD A0 / A1 |
|---|---:|---:|---:|---:|
| 1 h | 32.53 / 33.24% | 64.97 / 71.86% | 89.16 / 87.27% | 42.08 / 39.77% |
| 2 h | 32.54 / 33.25% | 58.25 / 64.44% | 83.70 / 77.02% | 32.99 / 29.00% |
| 4 h | 32.54 / 33.25% | 52.82 / 57.97% | 70.14 / 66.79% | 23.18 / 19.06% |
| 8 h | 32.56 / 33.27% | 49.76 / 53.42% | 60.12 / 58.67% | 6.71 / 4.71% |

The [duration sensitivity figure](../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_service.svg) shows the sharp decline in service as interruption duration increases, despite almost unchanged PV-only average share. A1 ranks above A0 under mixed RELEASE for every duration; A0 ranks above A1 under HOLD for these short durations. The controller thus changes the ranking. The energy served percentage is not the fraction of complete outages served: even for 1-hour events, HOLD leaves some demand unserved in most modeled starts. Full-service counts here refer only to the simplified energy envelope, not electrically feasible uninterrupted service.

#### 9.1.2 Economic sensitivity after short-duration replay

An illustrative independent 1/2-hour mixture has 39.08% 1-hour and 60.92% 2-hour events, giving 5.68 events and 9.14 hours/year in expectation. This matches the operator averages algebraically; it is not EPM's observed local duration distribution, and does not model interacting interruptions or repeated-event SOC. Uniform eligible starts give approximately 67.33 kWh/year interrupted. Model-derived annual energy and gross capital-only ceilings (15 years, 8% real) are:

| Fixed design | Annual energy served A0 / A1 (kWh) | Capital ceiling E4 A0 / A1 (M COP) | Capital ceiling CR04 A0 / A1 (M COP) |
|---|---:|---:|---:|
| GFL without island | 0 / 0 | 0 / 0 | 0 / 0 |
| Ideal GFM PV-only | 21.91 / 22.39 | 0.39 / 0.40 | 3.17 / 3.24 |
| Fixed BESS, mixed RELEASE | 40.32 / 44.60 | 0.72 / 0.79 | 5.84 / 6.46 |
| Fixed BESS, HOLD | 57.25 / 53.54 | 1.02 / 0.95 | 8.29 / 7.75 |

At E4 even HOLD supports approximately 1 M COP total incremental capital across the five territories, less than the perfect-service 1.20 M COP bound. At CR04, modeled HOLD and mixed RELEASE can clear the illustrative 5 M COP capital-only scenario, but not the 10 M COP scenario. At 2% annual incremental O&M, HOLD ceilings reduce to 7.08/6.62 M COP at CR04 and mixed RELEASE to 4.99/5.52 M COP; E4 HOLD reduces to 0.87/0.81 M COP. The [full sensitivity CSV](../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_economics.csv) also tests all-1/2/4/8-hour duration scenarios with constant 9.14 h annual exposure and all five valuation tiers.

Changing the reserve strategy is a separate choice from enabling an island. In the illustrative mixture, HOLD serves 16.93/8.93 kWh/year more than mixed RELEASE. At E4 the added gross interruption value is ~35,106/18,523 COP/year, versus the existing matched connected-import penalty of ~82,583/97,619 COP/year at the illustrative unsubsidized 1,062.8 COP/kWh tariff. At CR04 the added gross value is ~286,418/151,118 COP/year. This partial trade-off omits export-credit changes, tariff strata, demand dynamics, wear, and the increased connected research-screen exceedances under HOLD. It demonstrates that a reserve policy cannot be selected by outage energy alone, and does not imply a financially or electrically validated recommendation.

##### 9.1.3 Research-level implementation cost and independent duration extension

The course comparison does not require the local interruption history, monetary value survey, equipment certification, protection design or utility approval. An imposed outage is an independent model input. The [R4 literature cost assessment](appendices/ISLANDING_COST_REVIEW_2026-12-31.md#31-literature-backed-incremental-islanding-cost-scenarios-r4) uses current Colombian transfer-component prices and the [UPME PIEC Table 2-7](https://docs.upme.gov.co/SIMEC/Energia%20Electrica/PIEC/2019-23/PIEC_2019-2023_VF.pdf#page=42) direct equipment allowances of 22% for additional equipment/tools/transport and 33% for administration/contingencies/profit. For the otherwise identical hybrid PV/BESS hardware, one cost basket per five transformer territories gives an optimistic 4.472 M COP, alternative 6.214 M COP and an independent 9–17.5 M COP inclusive commercial ATS benchmark sensitivity (higher rating and different scope). Annualized at 8%/15 years, the optimistic case is 0.522 M COP/year. It is not a site-specific turnkey quotation or protection design. In the already qualified illustrative EPM-average 1/2-hour exposure, HOLD yields 0.119/0.111 M COP/year at E4 and 0.969/0.906 M COP/year at CR04. Local actual annual benefit is not a claim of this study.

The complete imposed-duration sweep is now qualified (§7.8). No actual interruption record, field valuation, utility approval or detailed protection design is needed for this course scenario analysis.

The complete duration-dependent economic screen combines modeled gross served energy with the five UPME valuation sensitivities and the four sourced cost cases. The incremental infrastructure proxy uses one switching basket per modeled territory while reusing the existing hybrid converter; an additional converter purchase is not assumed. This is a cost-screening quantity, not a component selection or an installed quotation. At 15 years and 8% real discount (capital-only annuity), the optimistic local basket is 4.472 M COP upfront and 0.522 M COP/year. The alternative local basket costs 6.214 M COP (0.726 M/year); the independently priced higher-rating commercial installed ATS benchmark is 9–17.5 M COP (1.051–2.045 M/year). The last two values are scope sensitivities, not equivalent site quotes.

For each duration, required representative events per year equal annualized capital divided by simulated mean energy served per event and the valuation per kWh. The following thresholds are for the optimistic basket, fixed HOLD portfolio and E4 (2,073.83 COP/kWh) versus UPME CR04 (16,919.49 COP/kWh).

| Duration | E4 required events/year A0 / A1 | CR04 required events/year A0 / A1 | E4 equivalent outage hours/year A0 / A1 |
|---|---:|---:|---:|
| 1 h | 38.36 / 39.19 | 4.701 / 4.803 | 38.36 / 39.19 |
| 8 h | 7.110 / 7.286 | 0.872 / 0.893 | 56.88 / 58.29 |
| 24 h | 2.790 / 2.788 | 0.342 / 0.342 | 66.97 / 66.91 |
| 72 h | 0.994 / 0.990 | 0.122 / 0.121 | 71.57 / 71.29 |
| 168 h | 0.435 / 0.432 | 0.0533 / 0.0530 | 73.00 / 72.64 |
| 336 h | 0.219 / 0.218 | 0.0268 / 0.0267 | 73.54 / 73.15 |
| 672 h | 0.110 / 0.109 | 0.0135 / 0.0134 | 73.92 / 73.51 |

At E4, a single 72-hour outage per year nearly covers the annualized optimistic basket; by contrast the 24-hour case requires about 2.79 representative events a year. Although longer interruptions serve more absolute kWh, their lower served fraction raises the equivalent break-even outage hours. Fractional events represent conditional annualized exposure; no actual frequency is asserted. The calculation treats representative starts independently, so it does not model interacting outages, event mixtures with SOC carryover, or exposure that violates the year's duration budget. O&M and other incremental benefits are excluded here.

As a contextual comparison only, the illustrative EPM system-average mixture (9.14 h / 5.68 events per year, not local outage history) values HOLD at 0.119/0.111 M COP/year under E4. It falls short of every sourced case. At CR04 the value rises to 0.969/0.906 M COP/year, clearing the two local baskets but not the commercial 9 M COP benchmark. The optimistic basket requires approximately 9,126/9,759 COP/kWh to break even at that exposure. These results identify the range in which enabling island operation could be economically beneficial without assuming site-specific outage frequency or assigning a single local interruption price.

[Cost cases](../results/islanding_duration_pipeline_3269630001/economics/literature_cost_cases.csv) | [All 880 break-even rows](../results/islanding_duration_pipeline_3269630001/economics/literature_break_even_duration.csv) | [EPM-average contextual sensitivity](../results/islanding_duration_pipeline_3269630001/economics/literature_cost_EPM_average_sensitivity.csv).

If a subsequent implementation study needs real annual benefits, the [EPM data request](appendices/EPM_RELIABILITY_DATA_REQUEST_ES.md) identifies suitable future circuit data. Those records are not a prerequisite for the present scenario evaluation. Retail inverter tables remain off the poster.

Physical implementation outside this course would have further prerequisites. A grid-connected inverter may not provide the required grid-forming, neutral-current, black-start or fault-current capability. Static island calculations cannot demonstrate dynamic stability, safe separation or reconnection. A qualified designer must verify actual equipment, DC safety, earthing, protection coordination and the applicable connection requirements with EPM. The open evidence gates in Appendix B identify the information needed to move from the present numerical assessment to a deployable design.

## 10. Discussion and conclusions

The investigation began with the objective of increasing local energy autonomy within the existing distribution system. The wider PyPSA cost/self-sufficiency exploration identified candidate equipment combinations, and pandapower screening established why energy-optimal hardware is insufficient without electrical validation. Restricting the course study to the existing 3/5 kVA transformers and correcting the model turned this methodology into a matched comparison of practical design bounds. The corrected energy results show that transformer-constrained PV reduces reference grid purchases by about one third and storage increases the reduction to approximately 45%, about 12 percentage points beyond PV alone. However, the grid-only reference identifies substantial existing modeled constraints, and the coupled electrical model demonstrates that reducing energy purchases does not automatically remove them.

The effect of storage is heterogeneous. Where daytime PV surplus is abundant, a battery provides substantial energy shifting. Where local demand absorbs almost all PV, marginal storage benefit is small and the more important use is conditional peak support. The RELEASE strategy reduces connected electrical exceedances but cannot remove the underlying downstream voltage drops, and additional modules make only small improvements in annual purchases. The uncertain terminal wiring changes the relative A0/A1 ranking. The source-voltage experiment shows that even small upstream changes can alter the electrical results by orders of magnitude, with higher voltage introducing overvoltage at the proposed MST case. A design selection therefore cannot rely on one favorable reference condition.

Resilience also depends on the state of the energy system when the interruption occurs. The ideal-source energy comparison indicates that reference fixed-storage portfolios can serve approximately half the mean 24-hour demand, but no start provides complete community-wide service. The explicit island model further shows that energy availability does not guarantee full-load electrical supply. Selected 72-hour restoration traces demonstrate that the time to recover reserve and normal SOC varies widely. The monthly assessment identifies November as the weakest modeled period and July as the strongest. The matched reserve comparison demonstrates that better connected electrical performance can come at the expense of outage energy. The second-event analysis reveals residual energy vulnerability even after 72 hours of restored operation for selected witnesses. The qualified duration sensitivity extends this finding: fixed HOLD can cover roughly 87–89% of mean 1-hour energy but only 59–60% of mean 8-hour energy, and approximately 46% of demand over 28 days. No 24-hour or longer event provides full energy service; start SOC matters progressively less for longer events. When modeled annual exposure matches EPM's system-average indicators, the lower valuation supports only about 1 M COP of incremental capital even under HOLD, below the literature-backed optimistic switching estimate of 4.472 M COP. The upper national scarcity sensitivity clears the two local proxy cases, but not the higher-rating commercial installed benchmark. No local annual outage frequency or interruption valuation is assumed. These findings support distinguishing ordinary energy self-sufficiency, conditional outage adequacy, full-load electrical continuity, recovery readiness and economic value.

The main adaptive capacities identified are local generation, coordinated storage and reserve management, verified and appropriately designed network infrastructure, and collaborative operation with EPM. Their effectiveness is not uniform across the community. The most useful next implementation step is to obtain source voltage and tap records, measured demand and actual wiring, transformer and conductor information, followed by verification of suitable backup hardware and connection arrangements. Participatory decisions on operation, equitable access, emergency needs, maintenance and affordability are equally necessary to establish the social and institutional capacity to use shared assets effectively.

The bounded numerical objectives of the study have been evaluated. The evidence supports a conditional assessment of the benefits and limitations of PV and storage, rather than a blanket recommendation to adopt a larger battery or change household membership. The single resource year, synthetic demand, provisional network topology and bounded disturbance set limit extrapolation. Independent numerical checks verify the calculations under the stated assumptions; they do not establish field feasibility, actual outage probabilities or a complete social vulnerability assessment. The completed monthly, matched HOLD/RELEASE, selected consecutive-outage and 1/2/4/8/12/24/48/72/168/336/672-hour energy replay analyses address the bounded numerical resilience questions. Multi-year climate effects, independently varied weather and demand stressors, alternative reserve percentages, second-island electrical continuity, actual interruption probabilities and full installed-cost/benefit assessment remain outside the demonstrated evidence.

## References and reproducibility

**Case-study sources.** Herena Torio, *Building upon previous results*, Living Lab presentation, domestic electricity demand and first PV potential (pp. 3–4), collaborative governance (pp. 20–21 and subsequent governance slides). CoGrid Consulting, *El Arenal Community Energy Pilot*, community and EPM objectives (p. 2), shared ownership and coordination (pp. 4–6). NASA POWER hourly solar and meteorological resource, calendar year 2025. EPM mapped transformer and LV network evidence and the frozen synthetic household inputs form the modeled spatial and demand basis.

The following records provide the current reproducible model and quantitative evidence. They are supporting analysis records, not competing consolidated reports.

| Evidence | Record |
|---|---|
| Historical engineering development | [Original household grouping](../../case1/professor_walkthrough/01_Community_and_Inputs/), [joint sizing](../../case1/professor_walkthrough/02_Joint_PV_BESS_Sizing/), [original study manifest](../../case1/studies/pypsa_joint_optimization_v1/outputs/full_study/study_manifest.json), [reuse index](../../case1/studies/ac_aware_redispatch_v1/outputs/campaign_reuse_index_v18_01/campaign_reuse_manifest.json) |
| Historical pandapower analysis | [Representative feeder](../../case1/professor_walkthrough/04_Representative_Feeder_AC_Screen/), [EPM GIS](../../case1/professor_walkthrough/05_Geographic_EPM_Feeder_Evidence/), [inverter siting and Volt-Var](../../case1/professor_walkthrough/06_Inverter_Siting_and_VoltVar/), [annual AC and uncertainty](../../case1/professor_walkthrough/08_Annual_AC_and_Uncertainty/), [AC feedback](../../case1/professor_walkthrough/09_AC_Aware_Redispatch/), [mapped assignments](../../case1/professor_walkthrough/12_Geographic_Assignment_and_Routing/) |
| Course scope and corrected basis | [CR08A selection](../studies/CR08A_SELECTION_2026-12-10.md), [foundation correction](../handover/FOUNDATION_CORRECTION_2026-12-11.md) |
| Physical model, data and assumptions | [Corrected model](../models/corrected_v1/), [implementation contract](../results/course_fa3_dependency_2026-12-12/IMPLEMENTATION_CONTRACT.md) |
| Baseline and terminal/source sensitivity | [Grid baseline](FA52A_CORRECTED_GRID_BASELINE.md), [source and margins](FA52B1_SOURCE_AND_MARGINS.md) |
| PV and severe conditions | [Reference PV](FA53A_PV_ONLY_REFERENCE.md), [severe grid and PV](FA53B_SEVERE_GRID_PV.md) |
| Voltage decomposition and scalar capacity | [Decomposition and sizing](FA54A_DECOMPOSITION_SIZING.md), [scalar screen](../results/fa54a_pipeline_3192940671/energy_screen.json) |
| Fixed and larger batteries | [Fixed HOLD](FA54B_FIXED_HOLD.md), [RELEASE and candidates](FA54C_RELEASE_AND_CANDIDATES.md), [candidate annual qualification](../results/fa54d_pipeline_3196093362/publication_manifest.json) |
| Matched portfolios and source sensitivity | [Connected results](../results/course_team_review_2026-12-14/connected_summary.json), [three-level source comparison](../results/course_team_review_2026-12-14/source_sensitivity.json), [source annual qualification](../results/fa56_overnight_pipeline_3198482993/publication_manifest.json) |
| Resilience and recovery | [Actual-SOC outage results](../results/fa55a_pipeline_3196497196/summary.json), [outage portfolios](../results/course_team_review_2026-12-14/outage_portfolios.json), [selected AC/recovery results](../results/fa55b_pipeline_3197009209/summary.json) |
| Seasonal vulnerability, matched control and repeated interruptions | [Focused resilience evidence](../results/fa57_pipeline_3200642377/summary.json) |
| Supporting economic comparison | [Tariff and export credit](FA54_FIXED_TARIFF_CREDIT.md), [component cost evidence](../config/CR07A_COMPONENT_COST_REVIEW.csv), [incremental islanding economics](appendices/ISLANDING_COST_REVIEW_2026-12-31.md), [qualified short-outage and economic publication](../results/islanding_economics_pipeline_3269471468/publication_manifest.json) |
| Review and teaching | [Review disposition](../studies/COURSE_REVIEW_CLOSEOUT_2026-12-15.md), [current teaching sequence](../../case1/teaching/README.md) |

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
| Reserve and operation | Fixed R20 HOLD or R60 RELEASE; no charge from grid or battery export; cyclic | QUALIFIED_BOUNDED_SENSITIVITY | `results/fa57_pipeline_3200642377/publication_manifest.json` | Matched HOLD/RELEASE at R60 qualified; agree reserve and service objective, no policy adoption |
| Capacity candidates | 0–4 scalar screen; four changed module counts qualified | SCREENING_RULE | `models/corrected_v1/FA5_4D_CANDIDATES.json` | 95% scalar benefit rule not optimum; no adoption |
| Voltage and loading | 114–126 V LN; 228–252 V LL; half-winding/primary/conductor caps | RESEARCH_SCREEN | `models/corrected_v1/grid_only.py` | Applicable EPM service rules unresolved |
| Outage | Upstream loss; 1/2/4/8/24h actual SOC; GFL no intentional supply; ideal GFM energy proxy; selected static island and 72h recovery; second energy event after 24/72h | QUALIFIED_CONDITIONAL | `results/islanding_economics_pipeline_3269471468/publication_manifest.json`; FA57 | Monthly, matched reserve, second-event and short-duration energy qualified; outage sequence, actual transfer, protection and second-island AC open |
| Economics | Historical tariffs and partial battery proxy; UPME E4/CR01–04; EPM-average SAIDI 9.14 h/SAIFI 5.68; duration-specific replay and illustrative 1/2h mixture; 15 y/8% real and 0/2% O&M capital scenarios | QUALIFIED_CONDITIONAL_SCREEN | [Islanding cost review](appendices/ISLANDING_COST_REVIEW_2026-12-31.md) | Literature cost proxy, not actual installed cost; local outage/valuation and approval outside scenario scope |
| Execution | Course released subject to technical gates; course-science | VERIFIED_EXECUTION | `models/corrected_v1/COURSE_RELEASE.json` | Legacy course.json execution block not live authority |
| Field evidence | Actual wiring, source/tap, meter, service, exact hardware, isolation, governance | OPEN | `config/CR06E_EVIDENCE_GATES.csv` | 13 implementation gates unresolved |


## Appendix B. Implementation evidence requirements

All thirteen evidence requirements remain open for a future deployment; none is a gate for completing the research-level course scenario comparison. The table is separate from the model assumptions because these are implementation requirements, not additional modeled parameters.

| Requirement | Evidence needed | Responsible stakeholder |
|---|---|---|
| PCC and ownership | Actual single-line diagram, asset boundary and written island permission | EPM and community |
| Connection rules | Applicable connection classification, requirements and approved settings | EPM |
| Grid fault level | Maximum/minimum fault levels and upstream protection curves | EPM |
| Transformer | Nameplate, impedance, winding and neutral configuration | EPM |
| LV geometry | Actual conductor, impedance, route and household leg assignment | EPM and field survey |
| GFM fault capability | Current-time envelope by fault type and leg | Manufacturer |
| Protection coordination | Device curves, interrupting rating, selectivity and thermal withstand | Qualified designer |
| Isolation and transfer | Approved interlocking, isolation feedback and transfer ratings | EPM and manufacturer |
| Earthing | Actual neutral reference, earthing arrangement, fault-return path and touch-voltage assessment | Qualified designer and field survey |
| Reconnection | Grid-return permissives and certified transfer method | EPM and manufacturer |
| Black start | Exact equipment and battery compatibility, documented restart tests | Manufacturer and integrator |
| DC safety | DC fault protection, isolation, surge, enclosure and BMS requirements | Qualified designer and manufacturer |
| Commissioning | Approved witnessed tests and conformity documentation | EPM and qualified installer |

[Editable assumptions register](appendices/CORRECTED_ASSUMPTIONS_REVIEW_2026-12-14.csv) and [implementation gates source register](../config/CR06E_EVIDENCE_GATES.csv). The report is for team review; the numerical study does not authorize implementation.
