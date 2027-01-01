# Incremental economics of island-capable PV and battery operation

SEEDExchange San Rafael course project | Revision 5 | 1 January 2027

## 1. Decision and comparison boundary

The design decision is whether the additional resilience delivered by an intentional island justifies its incremental installed and lifecycle cost relative to an otherwise identical grid-connected PV and battery system. A grid-following (GFL) operating mode and local off-grid voltage-forming operation are not necessarily two different inverter products. The course model uses representative hybrid-converter constraints, not a procurement-approved product. The five transformer territories use four 5 kVA and one 3 kVA converter constraints. The reference STAR portfolios use 13 fixed battery modules in A0 and 11 in A1.

Compare identical PV, storage, transformer constraints, topology, export policy and normal-operation controller when isolating islanding value. Compare HOLD against mixed RELEASE separately, since the decision to preserve reserve changes both connected and outage outcomes. The calculations below verify the published course outage results against their exact archive and add a reliability-based economic screen. The short-duration energy-only replay is separately qualified in pipeline 3269471468. No new AC power flow, LP or dynamic electrical simulation is part of this economics revision.

| Alternative | Grid-connected operation | During interruption | Increment relative to baseline |
|---|---|---|---|
| GFL PV + BESS | Existing modeled operation | No energized island; zero supply by model definition | Reference |
| Same hybrid capable of intentional islanding | Same PV and BESS | Conditional service from a grid-forming source | Additional isolation, protection, earthing, controls, qualification and approval; zero incremental converter purchase **only if** reuse is qualified |
| Replacement/additional source | Requalify the matched connected constraints | Conditional service from a qualified alternative | Replacement price minus avoided baseline price, or full additional source cost, plus remaining implementation scope |

## 2. Device feasibility and Colombian price evidence

The manufacturer's [Deye SUN-(5–8)K-SG01LP1-US datasheet](https://www.deyeinverter.com/deyeinverter/2024/07/23/datasheet_sun-5-8kk-sg01lp1-us_240722_en.pdf) specifies 120/240 V split-phase, 2L+N+PE, a 5 kW active-power rating, 5.5 kVA maximum apparent power and off-grid overload capability. The [manufacturer product description](https://www.deyeinverter.com/product/split-phase-hybrid-inverter-1/sun5-6-7-6-8ksg01lp1us-58kw-single-phase-2-mppt-hybrid-inverter-lv-battery-supported-63.html) supports a low-voltage battery and local backup operation. This supports investigating reuse before replacement. It does not certify black start, protection and neutral current for the specific 3/5 kVA community system, whole-secondary energization, dynamic stability, or EPM approval. The modeled ideal grid-forming source is not a validated physical Deye controller.

### Hybrid alternatives (device-only market screening)

| Device | Published evidence | COP/unit | Difference versus Deye SG02 example |
|---|---|---:|---:|
| Deye SUN-5K-SG02LP2-US-AM2, 5 kW | [Solartex](https://solartex.co/tienda/producto/inversor-hibrido-on-grid-5kw-fase-dividida-sun-5k-sg02lp2-us-am2-deye), split phase, hybrid; VAT exempt as listed | 7,552,500 | Reference |
| Deye SUN-5K-SG01LP1-US, 5 kW | [Ineldec](https://ineldec.com/producto/inversor-hibrido-5-kw-48v-deye-sun-5k-sg01lp1/), split phase, 48 V; tax not stated | 7,990,000 | +437,500 |
| Deye SUN-5K-SG01LP1-US, 5 kW | [TecnoElectric](https://tecnoelectric.co/producto/inversor-hibrido-deye-sun-5k-sg01lp1-us-5-kw-de-fase-dividida/), VAT exempt as listed | 10,178,000 | +2,625,500 |
| Powest PW6K48V, 6 kW | [Solartex](https://solartex.co/tienda/producto/inversor-hibrido-fase-dividida-on-off-grid-6kw-48v-pw6k48v-powest), listed on/off grid, split phase, 48 V | 4,683,100 | −2,869,400 |
| Must PH11-6KL2-US, 6 kW | [Solartex split-phase catalogue](https://solartex.co/tienda/inversores/hibridos/inversores-hibridos-fase-dividida), 48 V, hybrid | 8,722,200 | +1,169,700 |

The alternatives show that off-grid-capable hybrid equipment need not be more expensive than the reference hybrid. They **do not** establish a GFM cost premium: the two competitor examples have different rating and potentially different per-leg limits, battery/BMS support, control, efficiency, permitted export and warranty. Retailer claims are not substitutes for primary technical certification. The [Powest PW6K48V manufacturer datasheet](https://powest.com/wp-content/uploads/2025/01/FICHA-TECNICA-INVERSOR-6KVA.pdf) identifies a split-phase device and a RETIE mark; a retailer advertises on/off-grid 120/240 V capability. The exact RETIE certificate, covered model and EPM-accepted grid-interconnection scope have not been independently established. The [MUST PH1100 US family](https://www.mustpower.com/product/ph1100-us-series-512kw/) documents 120/240 V split-phase on/off-grid capability, including 5 and 6 kW ratings, but Colombian certification is unverified. Confirm exact manufacturer datasheet, 120/240 V grid-tie certificate, per-leg capacity, current and neutral limits, black start, fault current and battery compatibility before considering substitution. No matched 3 kVA product or approved whole-secondary solution has been identified. No device is selected, and these prices must not be multiplied across all five territories. The base hardware already includes a hybrid converter concept.

### Historical retail comparison retained for audit only

The earlier PV-only Growatt MIN 5000TL-X listings ([Arte Solutions](https://artesolutions.com.co/producto/inversor-on-grid-growatt-min-5000w-tl-x-1f-a-220vac/), [NASA de Colombia](https://www.nasadecolombia.com/product/inversor-on-grid-growatt-min-5000tl-x-5-kw/), [Valle Solar](https://vallesolar.co/inversores/inversor-growatt-min-5000tl-x-doble-mppt/)) range from 3.145 to 5.146 M COP; comparison with the Deye listings produces a 2.406–7.033 M COP spread. A later Growatt MIN 5000TL-X2 listing was 1.908 M COP. The [Growatt datasheet](https://au.growatt.com/upload/file/MIN_2500_6000_TL_X.pdf) does not establish a matched 120/240 V battery-compatible island source. The price spread is **not the project's GFL-to-GFM decision**, and must not appear on the poster.

## 3. Incremental implementation cost

EPM [AGPE/GD connection guidance](https://comercializadorenergia.epm.com.co/content/dam/epm/clientes-y-usuarios/autogeneradores/autogeneradores-1/autogeneracion-pequena-escala-agpe-generacion-distribuida-gd-v3-1.pdf) and [connection/access procedures](https://www.epm.com.co/content/dam/epm/clientes-y-usuarios/documentos/procedimientos-acceso-y-cambio-prestador-energia-V4.pdf) require an approved connection and appropriate protection. Review [CREG 174/2021](https://gestornormativo.creg.gov.co/Publicac.nsf/1c09d18d2d5ffb5b05256eee00709c02/c99b2f316a59fffb052587950077d9d1/%24FILE/Creg174-2021.pdf), applicable amendments and the actual collective-energy route with EPM. An internal backup output is not permission to energize a utility-owned secondary.

The installed cost difference comprises, where incremental:
- a compatible island source, if the original hybrid cannot be reused;
- isolation/transfer, protection and earthing; island boundary, neutral and fault-current verification;
- monitoring, load prioritization, controls and coordinating restoration;
- engineering, commissioning, inspection, utility approval, maintenance and replacement.

Commercial component examples can establish price scale, but not equipment selection. The following are listed reference prices, not an engineered design or a complete or minimum bill of quantities.

| Component market example | Listed COP |
|---|---:|
| SUNEO transfer device, starting variant [Power Energy](https://pow-energy.com/tienda/transferencia-automatica-25a/) | 481,973 |
| ABB 8-module enclosure [Power Energy](https://pow-energy.com/tienda/) | 147,485 |
| Schneider Easy9 2-pole breaker [Nacional de Electricos](https://nalelectricos.com.co/producto/breaker-riel-easy9-2x63a-icu-6-ka-230-v-schneider-ez9f56263/) | 38,190 |
| Arithmetic sum of the three example prices | 667,648 |

One notional basket per five territories would total 3.338 M COP before installation, taxes where applicable, other equipment and engineering. This is neither a lower bound nor a quotation: ratings, device counts, conductor arrangement and compatibility have not been qualified; the base installation may already contain some of these items. Required protection and earthing, additional source, approval and site work remain unpriced. A matched installed-cost request must establish these costs and remove baseline overlap. The total investment scenarios in Section 6 are independent sensitivity inputs, not estimated project CAPEX. For order-of-magnitude context only, the [Massachusetts microgrid interconnection costing guide](https://www.mass.gov/doc/cceri-interconnection-costing-guidance/download) gives historical US switching and synchronization equipment budgets of roughly USD 200–500/kW, or USD 4,600–11,500 at the modeled aggregate 23 kVA (using the illustrative 23 kW basis). The [NREL US microgrid cost study](https://www.nrel.gov/docs/fy19osti/67821.pdf) reports a community microgrid average of approximately USD 2.12 million/MW covering whole installations. Different geography, date, scope, scale, taxes and design prohibit using these figures as incremental Colombian quotes or minimum costs. No purchase recommendation follows from them.

### 3.1 Literature-backed incremental islanding cost scenarios (R4)

Course scope: compare an otherwise unchanged GFL PV/BESS installation with hypothetical intentional island operation reusing the modeled hybrid converter. No procurement-grade component selection, detailed fault protection design, dynamic qualification or utility approval is part of this course investigation. Isolation, transfer, controls and associated ancillary costs enter only as economic scope. No additional device purchase is assumed in the optimistic reuse case. A separate inverter replacement is not claimed to be mandatory or priced by comparing an ordinary PV-grid-tie unit with a battery hybrid.

[NREL's grid-connected versus islandable PV/storage component comparison](https://betterbuildingssolutioncenter.energy.gov/sites/default/files/slides/DERs%20for%20Cost%20Savings%20%26%20Resilience%20-%20Slide%20Deck.pdf#page=24) identifies the incremental switching, controls and protection-related equipment class and notes scale/complexity dependence. The official Colombian [UPME PIEC 2019–2023, Table 2-7, printed p.42 and footnotes 22–23](https://docs.upme.gov.co/SIMEC/Energia%20Electrica/PIEC/2019-23/PIEC_2019-2023_VF.pdf#page=42) provides project-derived allowances: other equipment/tools/transport 22% and administration/contingencies/profit 33%, both on the direct equipment base, based on 2018–2020 Colombian funding proposals. Transfer them to the selected current Colombian component price baskets as an explicit comparative cost methodology, not a quoted installation or measured incremental turnkey multiplier.

| Component market reference (retrieved 31 Dec 2026) | Optimistic COP/unit | Alternative COP/unit | Source and scope |
|---|---:|---:|---|
| Transfer switch with control | 419,000 | 481,973 | [LEADER LA-ATS AC027 3P L-L-N, 100A, IVA included](https://www.ecozaque.com/producto/ats-sistema-de-transferencia-automatica-3p-100a-l-l-n-leader/) / [SUNEO 1F/2F 3P starting catalogue price, 25–60 A family](https://pow-energy.com/tienda/transferencia-automatica-25a/) |
| Metal enclosure | 119,810 | 281,590 | [ACDC 40×30×20 exterior](https://acdcelectric.com.co/producto/gabinete-metalico-40x30x20-ext/) / [Proelectricos IP65, IVA included](https://nalelectricos.com.co/producto/gabinete-ip65-40x30x20-cm-proelectricos-1215e00315/) |
| Representative protection-component cost allowance | 38,190 | 38,190 | [Schneider Easy9 2P 63A, IVA included](https://nalelectricos.com.co/producto/breaker-riel-easy9-2x63a-icu-6-ka-230-v-schneider-ez9f56263/) |
| Direct basket | 577,000 | 801,753 | One notional basket per modeled transformer territory |
| Other equipment/tools/transport (22%) | 126,940 | 176,385.66 | UPME direct equipment-base allowance |
| Administration/contingency/profit (33%) | 190,410 | 264,578.49 | UPME direct equipment-base allowance |
| Estimated total per territory | 894,350 | 1,242,717.15 | Indicative research proxy |
| Five territories | **4,471,750** | **6,213,585.75** | Aggregate incremental cost scenario |

The exact 120/240 V sensing capability, fit, ratings, baseline overlap, delivered taxes and all installation labor/engineering are not qualified; the low-cost estimate is therefore optimistic, not an engineering bill of materials, guaranteed minimum or fully installed quote. This does not block the course comparison.

An independent Colombian [commercial installed ATS benchmark, 2026](https://novagrid.co/blog/transferencias-automaticas-ats-colombia/) lists 1.8–3.5 M COP per 63–125 A 3P system inclusive of device, metal enclosure, connection wiring and certified installation. Five equivalent price references give 9–17.5 M COP as a broader, higher-rating installed-cost sensitivity. Do not add the UPME allowances again to this inclusive benchmark; it is not a matched quotation for these 3/5 kVA territories. The [California Energy Commission 2024 small/medium commercial microgrid study, p.11](https://www.energy.ca.gov/sites/default/files/2024-04/CEC-500-2024-031.pdf#page=11) and [PNNL controller cost assessment, §5.3.4](https://www.pnnl.gov/main/publications/external/technical_reports/PNNL-ACT-10150.pdf#page=43) illustrate the scale/scope dependence of custom switchgear, controls and engineering; their US and MW-scale costs are not directly transferred to El Arenal.

| Cost proxy across five territories | Capital (M COP) | Annualized (M COP/year, 15 y/8% real) |
|---|---:|---:|
| Optimistic local component estimate | 4.472 | 0.522 |
| Alternative local component estimate | 6.214 | 0.726 |
| Inclusive commercial low | 9.000 | 1.051 |
| Inclusive commercial high | 17.500 | 2.045 |

The reproducible [cost-source configuration](islanding_literature_cost_inputs.json) records the inputs and their scope. Compare simulated energy served per event with annualized incremental investment. To express economics in monetary terms, use commissioned research valuation sensitivity E4 and CR01–CR04 (not an El Arenal survey), and compute a break-even event count/year = annualized cost / (energy served per simulated event × valuation); this is an independent-start sensitivity axis, not an assumed outage frequency. For physical resilience no valuation is needed: report served and unserved energy, duration and full-service share directly. For the already qualified illustrative EPM-average 1/2-hour mixture the optimistic 4.472 M COP capital case annualizes to 522,433 COP; E4 gross benefits under HOLD are only 118,724/111,023 COP/year (A0/A1), versus 968,618/905,785 COP/year at CR04. Hence the lower and upper valuations lead to different economic outcomes even with the literature-derived estimate. The comparison remains capital-only; no site-specific event frequency is assumed and no investment recommendation follows.

## 4. Quantified resilience benefit at identical equipment

Reference STAR portfolios, SURPLUS_EXPORT, uniform coverage of all eligible 24-hour outage starts, mean community demand 176.811 kWh/start. Fixed and larger mixed cases use the normal operation controller and archived start SOC; the fixed HOLD case uses the matched reserve comparison. Source: FA55A pipeline 3196497196, publication f6301b29, outage portfolio summary; FA57 pipeline 3200642377, publication 664a0f58, paired reserve data. The results assume an ideal energized grid-forming source and do not establish whole-island dynamic stability.

| Configuration | A0 kWh served | A0 % | A1 kWh served | A1 % |
|---|---:|---:|---:|---:|
| GFL, no energized island source | 0 | 0.00 | 0 | 0.00 |
| Ideal island source + PV only | 57.526 | 32.54 | 58.780 | 33.24 |
| Fixed BESS, mixed RELEASE | 83.760 | 47.37 | 86.863 | 49.13 |
| Fixed BESS, HOLD | 90.284 | 51.06 | 90.357 | 51.10 |
| Larger BESS, mixed RELEASE | 84.384 | 47.73 | 90.532 | 51.20 |

PV-only service is 68.7% (A0) and 67.7% (A1) of fixed mixed-BESS service. Adding fixed BESS increases mean service by 26.234 and 28.083 kWh/event; enlarging the batteries adds 0.624 and 3.669 kWh/event, respectively. These are between-scenario increments, not an experiment on physical equipment. PV-only GFM is an energy bound; a real source needs voltage/frequency support, including suitable storage or another firm source. No portfolio serves the whole community through any 24-hour start.

Normal HOLD preserves more outage energy, but is not unconditionally preferable. Compared with mixed RELEASE, HOLD increases connected imports by 77.703 kWh/year (A0) and 91.851 kWh/year (A1), and research-screen exceedances by 585 and 924 territory-hours. At the report's illustrative unsubsidized import price of 1,062.8 COP/kWh, the import opportunity alone is 82,582 and 97,620 COP/year, before actual tariff strata and export settlement. For a GFL-to-GFM comparison with the same controller, avoid charging this difference; when also switching RELEASE to HOLD, account for it and the export-credit and connected electrical trade-offs separately.

## 5. Value of served energy and outage exposure

The [UPME national open-data rationing-cost series](https://www.datos.gov.co/w/ptj2-kj7i/dneh-mcp2?cur=kHy_tpBb45k), published 7 December 2026 for December 2026 in November 2026 pesos, reports the following costs (COP/kWh). [UPME's methodology](https://docs.upme.gov.co/Hemeroteca/Memorias/Memorias_dia_UPME_2016/Costos_de_Racionamiento.pdf) includes survey-based valuation of uninterrupted supply.

| Published indicator | COP/kWh |
|---|---:|
| Residential estrato 4 | 2,073.83 |
| CR01 | 2,687.44 |
| CR02 | 4,871.74 |
| CR03 | 8,543.89 |
| CR04 | 16,919.49 |

Use the published residential estrato 4 value as a **benchmark**, not a claim about willingness to pay or value in the community's strata 1–2. CR01 is an alternative national rationing-cost sensitivity; the higher national scarcity tiers are not residential tariffs or local VoLL. Valuation across the range is preferable to the earlier arbitrary 5,000 COP/kWh assumption. This analysis concerns avoided interruption harm, not actual cash income or bill savings.

The official [EPM 2025 investment monitoring report, Table 2.3, PDF p. 13](https://www.epm.com.co/content/dam/epm/clientes-y-usuarios/energia/plan-de-inversiones-y-expansi%C3%B3n-servicio-de-energ%C3%ADa/2025/informe-seguimiento-plan-inversiones-2025.pdf#page=13) reports SAIDI 9.14 h/user/year and SAIFI 5.68 interruptions/user/year for the operator. Their ratio is 1.609 h/interruption. These are not El Arenal circuit records. Under [CREG 015/2018, §5.2.4.2](https://gestornormativo.creg.gov.co/gestor/entorno/docs/resolucion_creg_0015_2018.htm), individual indicators DIU and FIU are relevant to the experienced interruption duration and frequency, subject to the applicable exclusions.

### 5.1 Reliability-based affordability screen

Read all 8,760 frozen hourly demand profiles, retain the 34 unique households (H08 excluded by profile identity), and cross-check annual 64,532 kWh against the qualified receipt. Mean load is 7.366667 kW; the highest mean hour of day is 19:00, with 11.214487 kW; the actual highest modeled hour is 14.792312 kW at 19:00 on 1 November 2025. The 12.85 kW peak used in an external review does not match these quantities.

For a common outage exposure of H hours per year at effective interrupted load P, perfect-service gross value is H × P × V, and the capital ceiling is H × P × V / (CRF + m), where V is the avoided interruption valuation and m is annual incremental O&M as a fraction of CAPEX. This is an upper value under the specified timing/exposure scenario. Use m = 0 for the optimistic capital-only comparison; the computed sensitivity also includes m = 2%. For uniform independent start timing, P is mean demand (expected exposure, not a timing-independent bound). The highest modeled hourly load gives a conditional upper bound for common outage exposure even under unfavorable timing. The peak mean evening hour is a separate stylized timing sensitivity.

| Common exposure assumption, H=9.14 h/year | Interrupted energy kWh/year | Annual value E4, M COP | Max CAPEX E4, M COP | Annual value CR04, M COP | Max CAPEX CR04, M COP |
|---|---:|---:|---:|---:|---:|
| Independent/uniform timing, mean load | 67.33 | 0.140 | 1.195 | 1.139 | 9.751 |
| Mean evening peak hour | 102.50 | 0.213 | 1.819 | 1.734 | 14.844 |
| Highest modeled hourly load, upper bound | 135.20 | 0.280 | 2.400 | 2.288 | 19.580 |

At mean load the capital ceilings for E4, CR01, CR02, CR03 and CR04 are 1.195, 1.549, 2.808, 4.924 and 9.751 M COP respectively (capital only). CR04 is a national 90% rationing tier, not a local household VoLL observation; a local blackout is total for affected users, but this fact does not establish equality to CR04. The sourced range is a sensitivity, not a calibrated local welfare estimate.

Noncoincident interruptions require a separate qualification: if each of the 34 households experienced exactly 9.14 hours of interruption at its own modeled peak, interrupted energy could be bounded above by 215.72 kWh/year (sum of individual peak loads, 23.602 kW), or 3.829 M COP capital at E4. Even if only the mean DIU across the 34 households is assumed to be 9.14 h and outage durations vary arbitrarily, the loose maximum individual load bound is 241.02 kWh/year, or 4.278 M COP at E4. None of these bounds imply the real community has the assumed exposure.

Hence a hypothetical 5 M COP increment cannot recover capital at E4 under those assumed average exposures even if all interrupted energy is served. At the highest national valuation proxy, the mean-load perfect-service ceiling clears 5 M COP, but this does not establish actual cost, local valuation or actual island capability. With 2% annual incremental O&M, the E4 and CR04 mean-load ceilings decrease to 1.020 and 8.326 M COP. The cost thresholds CSV gives the exposure needed to clear each 5/10/20 M COP scenario.

A HOLD-based 5 M COP break-even using 24-hour mean service and E4 takes roughly 3.12 such events per year, or 75 h/year (8.2 times EPM's operator average). At mean load with perfect service, the required exposure falls to 38.24 hours, still 4.18 times the operator average. Do not equate 24-hour event counts to actual shorter outages.

### 5.2 Decisive evidence and short-duration gate

Circuit-level interruptions and DIU/FIU are useful only if estimating real El Arenal annual exposure. The scenario response requires neither local outage records nor local monetary valuation. Do not make them completion gates for the course study. A [Spanish request to EPM](EPM_RELIABILITY_DATA_REQUEST_ES.md) specifies anonymized event times, affected transformers, duration and frequency, 2023–2026, and the relevant intentional-islanding process. It is prepared but not submitted. An institutional contact and return address are still needed.

The mean-load capital-only screen of 5 M COP is cleared only at CR04, the highest sourced national valuation. This is a hypothetical sensitivity gate, not a realistic installed-cost quotation. It warranted a conditional 1/2/4/8-hour energy-only replay (uniform eligible start times, archived SOC, ideal source and unchanged hardware) as a test of whether the upper value case remains feasible. Mixed RELEASE and HOLD are replayed separately. An illustrative 1/2-hour mixture matches both operator-average SAIDI and SAIFI mathematically; it is not EPM's measured duration distribution and assumes no repeated SOC interaction. Actual event replay would be a separate future field-data study, not a course requirement. The shorter-duration results were computed directly, not inferred by scaling 24-hour ENS. The campaign has passed; Section 6.1 reports its results.

## 6. Break-even analysis

For otherwise matched portfolios and controller, annual gross interruption benefit is the sum of modeled energy served during each representative outage multiplied by the applicable interruption value. In the simplified 24-hour sensitivity:

C_inc,annual ≤ N_24 × E_served × V_served.

N_24 is the hypothetical expected number of non-overlapping representative 24-hour interruptions each year; E_served is the corresponding mean 24-hour island energy in **kWh/event**. This assumes equivalent start-time weighting to the archived sweep, no additional event interaction, and no new service probability claim. If shorter events or dependent SOC are important, use the actual event sequence instead.

At UPME's estrato 4 benchmark:

| Fixed design | Benefit/event COP | Annual ceiling at 1 event | Annual ceiling at 5 events | Annual ceiling at 10 events |
|---|---:|---:|---:|---:|
| A0 mixed RELEASE | 173,704 | 173,704 | 868,520 | 1,737,040 |
| A1 mixed RELEASE | 180,138 | 180,138 | 900,692 | 1,801,385 |
| A0 HOLD | 187,234 | 187,234 | 936,172 | 1,872,344 |
| A1 HOLD | 187,385 | 187,385 | 936,925 | 1,873,850 |

At CR01, fixed mixed RELEASE corresponds to 225,100 and 233,438 COP/event; fixed HOLD to 242,634 and 242,829 COP/event (A0 and A1). For higher or lower interruption value, scale these calculations linearly.

### Illustrative incremental investment scenarios

Use 8% real discount rate and 15 years as **analysis assumptions**, not verified financing or component lifetime. Capital recovery factor = r/[1−(1+r)^−n] = 0.1168295. Annualize only incremental islanding CAPEX, not the original PV/BESS investment. Excluding incremental O&M, degradation, replacement and any connected-operation changes gives a simplified capital-only threshold.

| Hypothetical total incremental CAPEX, five territories | Annualized CAPEX | Required 24 h events/year, mixed RELEASE (A0 / A1) | Required 24 h events/year, HOLD (A0 / A1) |
|---|---:|---:|---:|
| 5 M COP | 584,148 | 3.36 / 3.24 | 3.12 / 3.12 |
| 10 M COP | 1,168,295 | 6.73 / 6.49 | 6.24 / 6.23 |
| 20 M COP | 2,336,591 | 13.45 / 12.97 | 12.48 / 12.47 |

Fractional counts are break-even expected annual frequencies, not observations. One representative 24-hour event/year supports at most about 1.49–1.54 M COP of incremental capital for fixed mixed RELEASE, or 1.60 M COP for fixed HOLD. At five such events, HOLD supports about 8.01–8.02 M COP (capital-only). Incremental O&M, changes in tariff/export value, financing and replacement will change these ceilings. In the illustrative EPM-average uniform-demand check from Section 5, even perfect outage coverage at the UPME benchmark would not cover annualized CAPEX of 5 M COP. This is a system-average scenario, not a finding of negative local net benefit.

The [R3 reproduction script](islanding_economics.py) and [locked source configuration](islanding_economics_inputs.json) verify the 24-hour readback against published FA55A and FA57 data, calculate reliability bounds and investment thresholds, and render large-label figures. The short-duration script is [separate](islanding_short_outage.py). [Pipeline 3269471468](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3269471468) passed and published the [qualified economics outputs](../../results/islanding_economics_pipeline_3269471468/economics/). The [local exact readback receipt](islanding_economics_R3_local/receipt.json), [reliability bounds](islanding_economics_R3_local/reliability_bounds.csv), [cost thresholds](islanding_economics_R3_local/reliability_cost_thresholds.csv), [24-hour readback](islanding_economics_R3_local/outage_24h_readback.csv), [reliability figure](islanding_economics_R3_local/islanding_economic_sensitivity.svg) and [24-hour event sensitivity](islanding_economics_R3_local/islanding_24h_sensitivity.svg) are retained as the pre-CI arithmetic readback. The qualified [reliability bounds](../../results/islanding_economics_pipeline_3269471468/economics/reliability_bounds.csv), [cost thresholds](../../results/islanding_economics_pipeline_3269471468/economics/reliability_cost_thresholds.csv) and [figure](../../results/islanding_economics_pipeline_3269471468/economics/islanding_economic_sensitivity.svg) supersede these local artifacts; the earlier appendix SVG/CSV are R2 historical sensitivity artifacts. The figures belong in the technical report and appendix, not the poster's limited space.

### 6.1 Qualified short-duration evidence and economics

[Pipeline 3269471468](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3269471468) passed all three jobs and published commit [9260a4c4](https://gitlab.com/KKhan02/resilient-energy-systems/-/commit/9260a4c4d36d8b2a17731985dcfd26b047f99658). The [publication manifest](../../results/islanding_economics_pipeline_3269471468/publication_manifest.json), [economics receipt](../../results/islanding_economics_pipeline_3269471468/economics/receipt.json) and [short-duration receipt](../../results/islanding_economics_pipeline_3269471468/short_outage/receipt.json) bind verified inputs, source commit and exact output hashes. Independent readback verified all 14 artifact hashes and sizes, 12 input blob hashes, and the three executable/configuration checkout hashes (the latter match exactly after Windows CRLF checkout conversion). All five arithmetic CSV outputs match the local readback byte for byte; plot bytes are platform-specific.

The energy-only simulation evaluated every eligible start for 1/2/4/8 h (8,760/8,759/8,757/8,753 respective starts) using reference STAR, SURPLUS_EXPORT, fixed hardware and the actual qualified annual start SOC of each controller; PV-only is the ideal-source energy bound. Nine unique territories × three energy configurations × 35,029 duration/start combinations = 945,783 logical evaluations. Of these, 805,667 have independent scalar checks and 140,116 are exact reused HOLD trajectories. Maximum scalar discrepancy is 7.11e-15 in compared model quantities. GFL zero service is derived by definition; no AC, LP or dynamic electrical simulations are claimed.

| Duration | PV-only served A0 / A1 (%) | Mixed RELEASE served A0 / A1 (%) | HOLD served A0 / A1 (%) | Full energy service under mixed RELEASE A0 / A1 (% starts) | Full energy service under HOLD A0 / A1 (% starts) |
|---|---:|---:|---:|---:|---:|
| 1 h | 32.53 / 33.24 | 64.97 / 71.86 | 89.16 / 87.27 | 24.06 / 25.67 | 42.08 / 39.77 |
| 2 h | 32.54 / 33.25 | 58.25 / 64.44 | 83.70 / 77.02 | 16.89 / 19.20 | 32.99 / 29.00 |
| 4 h | 32.54 / 33.25 | 52.82 / 57.97 | 70.14 / 66.79 | 10.87 / 12.52 | 23.18 / 19.06 |
| 8 h | 32.56 / 33.27 | 49.76 / 53.42 | 60.12 / 58.67 | 3.22 / 2.99 | 6.71 / 4.71 |

![Conditional energy service by outage duration](../../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_service.svg)

PV-only captures a nearly duration-independent one-third energy share, but complete service is scarce. HOLD yields much larger short-duration gains than the 24-hour comparison alone suggests. A1 serves more energy under mixed RELEASE throughout this sweep while A0 serves more under HOLD. Rankings depend on the controller; neither grouping is unconditionally preferable. The full-service fraction is an energy-envelope result, not a probability of actual outage service or of electrical feasibility. The [portfolio results](../../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_portfolios.csv) and [territory results](../../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_territories.csv) contain all detailed means, ENS, full-service counts and tails.

#### Conditional annual exposure and affordability

The 1/2-hour mixture uses the 60.9155% 2-hour event fraction needed to match the ratio 9.14/5.68 = 1.60915 h per event, with 39.0845% 1-hour events. Uniform eligible starts and independent events are assumed; the mixture does not reconstruct EPM's actual distribution or repeated-event SOC. Its mean annual interruption exposure is 67.332 kWh. At the 15-year, 8% capital-only screen:

| Portfolio | Annual served kWh | Annual share (%) | Annual E4 value COP | CAPEX E4 (M COP) | CAPEX CR01 | CAPEX CR02 | CAPEX CR03 | CAPEX CR04 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A0 PV-only | 21.907 | 32.54 | 45,432 | 0.389 | 0.504 | 0.914 | 1.602 | 3.173 |
| A1 PV-only | 22.385 | 33.25 | 46,423 | 0.397 | 0.515 | 0.933 | 1.637 | 3.242 |
| A0 mixed RELEASE | 40.320 | 59.88 | 83,618 | 0.716 | 0.927 | 1.681 | 2.949 | 5.839 |
| A1 mixed RELEASE | 44.603 | 66.24 | 92,500 | 0.792 | 1.026 | 1.860 | 3.262 | 6.460 |
| A0 HOLD | 57.249 | 85.02 | 118,724 | 1.016 | 1.317 | 2.387 | 4.187 | 8.291 |
| A1 HOLD | 53.535 | 79.51 | 111,023 | 0.950 | 1.231 | 2.232 | 3.915 | 7.753 |

The full-service energy share of modeled events in this mixture is only 36.54%/33.21% for HOLD and 19.69%/21.73% for mixed RELEASE. The gross-value difference is substantial at the high national scarcity proxy, but E4 ceilings remain below 1.02 M COP. At CR04 all four fixed-BESS mixture cases clear 5 M COP capital-only; none clears 10 M COP. The PV-only bound does not clear 5 M COP. With annual O&M of 2% of CAPEX, CR04 ceilings reduce to 4.986/5.515 M COP for mixed RELEASE and 7.079/6.620 M COP for HOLD. E4 HOLD ceilings reduce to 0.868/0.811 M COP. Under all-8-hour event allocation with fixed 9.14 h/year exposure, CR04 ceilings are 4.852/5.209 M COP for mixed RELEASE and 5.863/5.721 M COP for HOLD, capital-only. These are scenario results, not quotations or local willingness to pay. The [200-scenario sensitivity CSV](../../results/islanding_economics_pipeline_3269471468/short_outage/short_outage_economics.csv) covers all duration allocations, mixture, assignments, configurations and five valuation tiers.

#### Incremental reserve-control economics (partial sensitivity)

For otherwise matched hardware, HOLD adds mean annual served energy relative to mixed RELEASE of 16.928/8.932 kWh under the illustrative mixture. The published FA57 comparison reports 77.703/91.851 kWh higher connected annual imports under HOLD. Using the prior illustrative unsubsidized 1,062.8 COP/kWh import rate, incremental import cost is 82,583/97,619 COP/year. The added conditional outage value is 35,106/18,523 COP/year at E4 and 286,418/151,118 COP/year at CR04. The avoided-energy valuation needed to offset the import difference alone is 4,878/10,930 COP/kWh. This arithmetic is a readback sensitivity, not a new dispatch run or complete lifecycle economics. Actual tariff strata, export credit, degradation, installed incremental islanding cost and increased connected research-screen exceedances under HOLD remain relevant. In particular, do not subtract a HOLD import penalty from an otherwise identical HOLD GFL-to-GFM comparison; only charge it when the controller also changes.

The qualified numerical investigation establishes the service and gross-value sensitivity. It cannot determine the site's realized benefit without circuit-specific outage records, local valuation, utility acceptance and matched installed quotes.

### 6.2 Independent extended outage duration sweep

The course scope treats the imposed outage as an independent model input. The absence of actual interruption histories, local willingness-to-pay data, protection design and utility approval does not prevent this energy-response or cost-sensitivity analysis.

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

![Duration response under identical fixed hardware and matched start SOC](../../results/islanding_duration_pipeline_3269630001/duration/duration_comparison.svg)

At 672 h, the mean community demand is 4,957.87 kWh. HOLD serves 2,290.03/2,302.88 kWh and leaves 95.28/94.82 kWh/day unserved (A0/A1). Median event service is 43.94/44.09%; the 5th to 95th percentiles are 38.73–60.16% and 38.76–60.99%. The gap between HOLD and mixed RELEASE shrinks from 24.19/15.41 percentage points at 1 h to 0.13/0.07 points at 672 h. Start SOC has a finite contribution; recurrent PV and battery cycles dominate longer events. A0 ranks higher under HOLD for short durations through 12 h, while A1 ranks higher at 24 h and beyond; A1 ranks higher under mixed RELEASE throughout. No 24 h or longer start supplies all demand under these configurations. In 28-day events, HOLD service varies with start month from 38.98/39.03% in November to 58.96/59.65% in July; December has only 73 eligible starts because events cannot wrap. This is a seasonal cohort comparison, not observed outage likelihood.

[Manifest](../../results/islanding_duration_pipeline_3269630001/publication_manifest.json) | [Duration table](../../results/islanding_duration_pipeline_3269630001/duration/duration_comparison.csv) | [Portfolio tail and first-loss metrics](../../results/islanding_duration_pipeline_3269630001/duration/long_outage_portfolios.csv) | [Monthly starts](../../results/islanding_duration_pipeline_3269630001/duration/long_outage_months.csv) | [Territory results](../../results/islanding_duration_pipeline_3269630001/duration/long_outage_territories.csv).

### 6.3 Literature-backed cost and duration-dependent break-even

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

[Cost cases](../../results/islanding_duration_pipeline_3269630001/economics/literature_cost_cases.csv) | [Complete duration-dependent economic table](../../results/islanding_duration_pipeline_3269630001/economics/literature_break_even_duration.csv) | [EPM-average sensitivity](../../results/islanding_duration_pipeline_3269630001/economics/literature_cost_EPM_average_sensitivity.csv).

## 7. Decision and poster treatment

The study demonstrates the resilience gained by providing an energized island and the diminishing returns of enlarging the batteries. A qualified island-capable hybrid may avoid the need for a second converter purchase. Replacing the Deye-equivalent hardware is justified only if it cannot support the required topology or a qualified alternative offers an economic advantage under the identical project constraints. No device prices constitute a verified installed GFM premium.

Future deployment evidence (explicitly outside course scope): manufacturer confirmation of exact 3/5 kVA backup/black-start capability and per-leg/neutral limits; approved island boundary and utility conditions; comparable installed quotations for the islanding scope and any replacement inverter; actual EPM interruption records; household valuation and settlement. Full connected-and-island electrical qualification and site validation would be necessary for deployment, not for completing this modeled course comparison. At EPM-average reliability and E4, the avoided-outage benefit alone cannot justify a 5 M COP increment under the explicit exposure scenarios. Unless El Arenal experiences markedly worse reliability, has materially greater avoided interruption valuation, or the incremental implementation cost is materially smaller, the case is weak at the lower benchmark. A reliable local estimate and matched installed-price comparison are required to decide. The current evidence cannot establish a realized economic benefit or payback.

**Poster:** retain the outage step-up chart (GFL, ideal GFM PV-only, fixed mixed BESS, larger mixed BESS) and the separate HOLD/RELEASE trade-off. Label reference STAR portfolios, mean per 24-hour start and ideal grid-forming source. No inverter price table.

Suggested poster treatment: show the duration response (1 h to 28 days) alongside the 24-hour islanding/battery step-up if space allows. A short economic finding can state: "With existing hybrid hardware reused, a literature-backed switching-cost proxy of 4.47 M COP requires approximately 67 outage hours/year in representative 24-hour events at the lower E4 valuation. Higher interruption value lowers the break-even threshold. No local outage frequency is assumed." Label the estimate as a screening proxy, not a verified installation price. If space is constrained, retain the qualitative economic comparison and link the appendix. Omit retail inverter prices.

The figures explain the added service that must be valued, while the cost review quantifies the conditional ceiling rather than claiming that a retail price spread equals GFM cost.
