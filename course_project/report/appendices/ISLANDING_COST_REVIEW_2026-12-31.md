# Islanding capability: equipment prices and conditional economic value

SEEDExchange San Rafael course project | Review date 2026-12-31 (Europe/Berlin)

## 1. Scope

This review separates commercially listed equipment costs from the incremental cost of implementing an intentional island across a transformer territory. It uses the project reference STAR portfolios, surplus-export policy, and mean 24-hour outage-start energy results documented at the report checkpoint ac86a72d. No new electrical, dynamic or economic simulations were performed. Retail listings are snapshots, not installed quotations.

## 2. Colombian retail equipment-price evidence

| Equipment | Electrical description | Published COP/unit | Supplier | Tax and scope |
|---|---|---:|---|---|
| Growatt MIN 5000TL-X | 5 kW, grid-connected, 208–240 V AC as listed | 3,145,000 | [Arte Solutions](https://artesolutions.com.co/producto/inversor-on-grid-growatt-min-5000w-tl-x-1f-a-220vac/) | Tax not stated |
| Growatt MIN 5000TL-X | 5 kW, grid-connected | 4,678,612 | [NASA de Colombia](https://www.nasadecolombia.com/product/inversor-on-grid-growatt-min-5000tl-x-5-kw/) | Tax and availability not confirmed |
| Growatt MIN 5000TL-X | 5 kW, grid-connected | 5,146,473 | [Valle Solar](https://vallesolar.co/inversores/inversor-growatt-min-5000tl-x-doble-mppt/) | VAT included; freight extra |
| Deye SUN-5K-SG02LP2-US-AM2 | 5 kW, split-phase hybrid | 7,552,500 | [Solartex](https://solartex.co/tienda/producto/inversor-hibrido-on-grid-5kw-fase-dividida-sun-5k-sg02lp2-us-am2-deye) | Listed VAT-exempt; shipping not included |
| Deye SUN-5K-SG01LP1-US | 5 kW, 120/240 V split phase, 48 V battery | 7,990,000 | [Ineldec](https://ineldec.com/producto/inversor-hibrido-5-kw-48v-deye-sun-5k-sg01lp1/) | Tax not stated |
| Deye SUN-5K-SG01LP1-US | 5 kW, 120/240 V split phase, 48 V battery | 10,178,000 | [TecnoElectric](https://tecnoelectric.co/producto/inversor-hibrido-deye-sun-5k-sg01lp1-us-5-kw-de-fase-dividida/) | Listed VAT-exempt; shipping separate |
| Growatt MIN 5000TL-X2 | 5 kW, grid-connected; later model | 1,907,875 | [NASA de Colombia](https://www.nasadecolombia.com/product/inversor-on-grid-growatt-min-5000tl-x2-5-kw/) | Separate model, tax not stated |

The three same-model Growatt MIN 5000TL-X retail prices span 3.145–5.146 million COP. The two Deye split-phase hybrid variants span 7.553–10.178 million COP. The observed device-price spread between these samples is 2.406–7.033 million COP per device, **not an isolated GFM premium**. The X2 listing shows additional variability. The manufacturer [Growatt datasheet](https://au.growatt.com/upload/file/MIN_2500_6000_TL_X.pdf) establishes nominal 230 V grid-connected operation; it does not establish a 120/240 V three-wire island-forming output. [Deye manufacturer specifications](https://www.deyeinverter.com/product/split-phase-hybrid-inverter-1/sun5-6-7-6-8ksg01lp1us-58kw-single-phase-2-mppt-hybrid-inverter-lv-battery-supported-63.html) establish split-phase hybrid capability, battery interface and off-grid operation, not approval of community-wide islanding.

There is no matched, installed quotation for identical 3/5 kVA hardware with and without GFM capability. A 5 kW price should not be multiplied across the project as if the 3 kVA territory uses identical hardware. The comparison also changes battery integration, output configuration, functionality, warranty and tax treatment. No procurement model is selected by this review.

## 3. Required islanding implementation costs

EPM's [AGPE/GD connection guidance](https://comercializadorenergia.epm.com.co/content/dam/epm/clientes-y-usuarios/autogeneradores/autogeneradores-1/autogeneracion-pequena-escala-agpe-generacion-distribuida-gd-v3-1.pdf) requires prevention of energizing the de-energized public network, applicable conformity documentation and tests. Its [connection/access procedures](https://www.epm.com.co/content/dam/epm/clientes-y-usuarios/documentos/procedimientos-acceso-y-cambio-prestador-energia-V4.pdf) set out earthing and protection documentation. See [CREG 174/2021](https://gestornormativo.creg.gov.co/Publicac.nsf/1c09d18d2d5ffb5b05256eee00709c02/c99b2f316a59fffb052587950077d9d1/%24FILE/Creg174-2021.pdf); check later amendments and the actual collective-energy/community connection route with EPM. An ordinary off-grid backup output is not authorization to energize an EPM-owned transformer territory.

The following incremental scope remains unpriced: GFM-rated inverter or separate grid-forming source if needed; defined island boundary and interlocked isolation/transfer; protection studies and equipment; neutral/earthing and fault-current verification; load shedding and coordination; communications/controls; commissioning and re-synchronization tests; EPM review and approval; ongoing maintenance and replacement. Some items may overlap with the base installation. An engineered bill of quantities and matched supplier quotations are needed to separate incremental costs.

## 4. Outage service value

Source: archived outage_portfolios.json, pipeline 3196497196, publication f6301b29. Mean demand: 176.811 kWh per 24-hour start; actual pre-event SOC for storage cases. Ideal energized grid-forming source; GFL supplies zero during outage by the model definition. PV-only GFM is an energy bound, not an independently demonstrated stable battery-free grid-forming implementation. No portfolio serves the whole community through any 24-hour start.

| Configuration | A0 kWh served | A0 % | A1 kWh served | A1 % |
|---|---:|---:|---:|---:|
| GFL, no energized island source | 0 | 0.00 | 0 | 0.00 |
| Ideal island source + PV only | 57.526 | 32.54 | 58.780 | 33.24 |
| Fixed BESS, mixed RELEASE | 83.760 | 47.37 | 86.863 | 49.13 |
| Larger BESS, mixed RELEASE | 84.384 | 47.73 | 90.532 | 51.20 |

PV contributes about 68.7% (A0) and 67.7% (A1) of fixed-BESS served energy. Fixed storage increases mean service by 26.234 and 28.083 kWh/event. Larger storage adds only 0.624 and 3.669 kWh/event. These are comparison increments between simulated portfolio cases, not a component-removal field experiment.

For an otherwise identical portfolio, the conditional ceiling on annualized incremental islanding cost based on avoided outage losses alone is:

C_inc,annual ≤ N_24 × E_served × V_served [COP/year]

Here N_24 denotes the expected annual number of representative, non-overlapping 24-hour outages; V_served is the economic value of a kWh of demand served during outage, not the retail energy tariff. For heterogeneous outages use a sum over modeled event classes; repeated outages can interact through SOC recovery. Both local interruption frequency and V_served are unknown. The equation is a sensitivity, not a realized benefit.

Illustrative only, at V_served = 5,000 COP/kWh:

| Hypothetical 24-hour events/year | A0 annual ceiling, COP | A1 annual ceiling, COP |
|---|---:|---:|
| 1 | 418,800 | 434,313 |
| 5 | 2,094,001 | 2,171,567 |
| 10 | 4,188,001 | 4,343,135 |

No positive net benefit or payback period can be established without the actual incremental installed cost, outage distribution, and value of served energy. Grid-connected tariff savings must be evaluated separately, accounting for strata, export credit and existing battery use. Do not equate GFM capability with the price difference between a PV-only converter and a battery-compatible hybrid.

## 5. Poster wording

"5 kW Colombian retail benchmark: grid-connected Growatt 3.15–5.15 M COP; split-phase hybrid Deye 7.55–10.18 M COP per inverter. Different functions; not a like-for-like GFM premium. Installed islanding costs remain unpriced."

"With an ideal energized island source, fixed-BESS portfolios serve 83.8–86.9 kWh per 24 h outage start. The cost ceiling depends on outage frequency and the value of avoided unserved energy. The PV-only assumption is an energy bound."

The figure should show outage service increments, not an unsupported GFM cost premium.
