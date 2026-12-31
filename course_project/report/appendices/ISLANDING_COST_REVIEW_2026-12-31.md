# Incremental economics of island-capable PV and battery operation

SEEDExchange San Rafael course project | Revision 2 | 31 December 2026

## 1. Decision and comparison boundary

The design decision is whether the additional resilience delivered by an intentional island justifies its incremental installed and lifecycle cost relative to an otherwise identical grid-connected PV and battery system. A grid-following (GFL) operating mode and local off-grid voltage-forming operation are not necessarily two different inverter products. The course model uses representative hybrid-converter constraints, not a procurement-approved product. The five transformer territories use four 5 kVA and one 3 kVA converter constraints. The reference STAR portfolios use 13 fixed battery modules in A0 and 11 in A1.

Compare identical PV, storage, transformer constraints, topology, export policy and normal-operation controller when isolating islanding value. Compare HOLD against mixed RELEASE separately, since the decision to preserve reserve changes both connected and outage outcomes. The calculations below use the qualified course results; no new electrical or dynamic simulations were performed.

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

The alternatives show that off-grid-capable hybrid equipment need not be more expensive than the reference hybrid. They **do not** establish a GFM cost premium: the two competitor examples have different rating and potentially different per-leg limits, battery/BMS support, control, efficiency, permitted export and warranty. Retailer claims are not substitutes for primary technical certification. No matched 3 kVA product or approved whole-secondary solution has been identified. No device is selected, and these prices must not be multiplied across all five territories. The base hardware already includes a hybrid converter concept.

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

One notional basket per five territories would total 3.338 M COP before installation, taxes where applicable, other equipment and engineering. This is neither a lower bound nor a quotation: ratings, device counts, conductor arrangement and compatibility have not been qualified; the base installation may already contain some of these items. Required protection and earthing, additional source, approval and site work remain unpriced. A matched installed-cost request must establish these costs and remove baseline overlap. The total investment scenarios in Section 6 are independent sensitivity inputs, not estimated project CAPEX.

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

[EPM's 2025 regulatory investment and service quality report](https://www.epm.com.co/clientesyusuarios/energia/plan-de-inversiones-y-expansion-servicio-de-energia/) reports SAIDI 9.14 h/user/year and SAIFI 5.68 interruptions/user/year. Their ratio is about 1.61 h/interruption, a system-level indicator rather than a local duration distribution. No circuit-specific start times, durations, frequencies or affected households have been established for the project. Five 24-hour events would represent 120 outage-hours/year, not the EPM average.

A scale check, **if** every modeled household experienced EPM's mean SAIDI and interruption times were independent of demand: average community demand 64,532/8,760 = 7.367 kW; expected unserved exposure without islanding ≈67.33 kWh/year. Even perfect coverage of this illustrative exposure would have a gross interruption value of approx. 139,634 COP/year at the UPME residential proxy, or 180,949 COP/year at CR01. This is not a local resilience result, an actual outage distribution, a bound for arbitrary outage timing, or the result of a new dispatch simulation.

For a defensible circuit-specific result, obtain EPM event records for each territory or circuit and replay the corresponding short and long events (including repeated interruptions) using the existing qualified model, realistic SOC and co-occurrence. Do not extrapolate 1–8 hour service proportionally from the 24-hour results.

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

The [economic sensitivity figure](islanding_economic_sensitivity.svg), [CSV](islanding_economic_sensitivity.csv) and [reproduction script](islanding_economics.py) reproduce the above results and display how the allowable capital cost changes with interruption frequency and the value of served energy. The two A0/A1 bands are ranges, not statistical confidence intervals. The figure is for the technical report/appendix, not the poster.

## 7. Decision and poster treatment

The study demonstrates the resilience gained by providing an energized island and the diminishing returns of enlarging the batteries. A qualified island-capable hybrid may avoid the need for a second converter purchase. Replacing the Deye-equivalent hardware is justified only if it cannot support the required topology or a qualified alternative offers an economic advantage under the identical project constraints. No device prices constitute a verified installed GFM premium.

Next evidence needed: manufacturer confirmation of exact 3/5 kVA backup/black-start capability and per-leg/neutral limits; approved island boundary and utility conditions; comparable installed quotations for the islanding scope and any replacement inverter; actual EPM interruption records; household valuation and settlement. Full connected-and-island electrical qualification and site validation remain necessary. The current evidence cannot establish a realized economic benefit or payback.

**Poster:** retain the outage step-up chart (GFL, ideal GFM PV-only, fixed mixed BESS, larger mixed BESS) and the separate HOLD/RELEASE trade-off. Label reference STAR portfolios, mean per 24-hour start and ideal grid-forming source. No inverter price table.

Suggested qualitative caption: "Islanding may reuse the hybrid converter. Its additional protection, isolation, earthing and approval costs must be justified by the value of avoided outage energy."

The figures explain the added service that must be valued, while the cost review quantifies the conditional ceiling rather than claiming that a retail price spread equals GFM cost.
