# ARCH04 | Cost evidence and break-even gate | 4 December 2026

Read-only accounting from independently qualified ARCH03 (publication f3ca3f7f), historical cost model `case1/studies/pypsa_joint_optimization_v1/model.py` and its README. No AC/LP, no new price/lifetime/field assumptions. Do not equate aggregate capacity parity with installed cost parity.

## Reconstruct the historical equipment proxy
Quote normalization = 11974.79/(3856+4770+3330). Historical component allocation, not distinct current SKU quotations. Battery cost uses 34.6 kWh model Store capacity (8 x 4.325), not 40.96 kWh nominal or 32.768 kWh physical usable window.

| Component | Quantity | Proxy acquisition USD | Annualized USD/a |
|---|---:|---:|---:|
| PV | 17.4 kWp | 12873.53358 | 1264.52496 |
| Battery | 34.6 kWh Store | 9554.99302 | 1171.61584 |
| Inverter | 12 kVA at unity PF proxy | 8004.56019 | 1047.54074 |
| Total | matched | 30433.08680 | 3483.68154 |

Historical unit costs 739.858252 USD/kWp, 276.155868 USD/kWh Store, 667.046683 USD/kVA (unity PF). Annualized basis:25yr/6%, 2% initial equipment CAPEX proxy O&M per year, battery replacement year20, inverter year15, PV25-year lifetime. Reconstructed exact aggregate annual equipment 3483.681537318088 USD/a. No differential salvage modeled. Incremental battery-power electronics unsourced; model sets separate coefficient zero, not evidence that these costs vanish. The annual equipment price already includes modeled replacements and O&M. Do not add them twice.

## Differential economic headroom

| Comparison | Savings USD/a | Constant-savings PV USD (25yr/6%) |
|---|---:|---:|
| Central to final clustered reserve | 42.505782 | 543.366547 |
| Clustered original to final reserve | 0.756050 | 9.664857 |

Actual modeled PCC imports at historical 0.29 USD/kWh, not confirmed tariff. First comparison includes placement and dispatch; second isolates changed schedule on same clustered equipment and graph. Additional implementation costs are not estimated. General viability condition: incremental capital + PV(incremental O&M + replacement costs - residual value) <= PV(modeled import savings), with component corrections to existing aggregate proxy counted only once. If a standalone positive inverter acquisition premium followed the historical 15-year replacement and 2% annual O&M assumptions, its annualized multiplier is 0.130867994538/a; spending the entire 42.505782 USD/a savings would allow at most 324.80 USD initial inverter premium for two 6 kVA units compared with one 12 kVA unit. This is a one-cost-at-a-time break-even illustration, not a quotation or allowance for all other costs to be ignored. If other incremental costs are positive, the available headroom is smaller. Avoided violations are not outage savings; no VoLL monetization.

## Evidence ledger / work-package interfaces

| Cost category | Current evidence | Needed before final economics |
|---|---|---|
| PV modules and battery | Aggregate historical proportional quote | Dated component quote, tax/currency/warranty boundary and exact SKU compatibility |
| One 12 vs two 6 kVA inverter units | Same modeled capacity-rate cost | Actual SKU-specific prices, protection/parallel capability, local DC interfaces; WP4 |
| Installation/BOS and metering | Not separately priced | Per-site BOM, labor and installation evidence |
| LV routes/conductors | Signed hypothetical geometry, not installed quantities | Exact existing/proposed routes and material/installation rates; WP3 |
| Land/access | Provisional siting evidence only | Ownership, availability, access and lease/acquisition evidence |
| Maintenance and replacement | Historical 2%,15/20yr proxies | Architecture-specific cost and replacement evidence; avoid double counting |
| Tariff/community settlement | Historical import sensitivity only | WP2 regulatory/tariff evidence; official source verification before policy claim |
| EMS/control and protection | Perfect-foresight benchmark only | Actual causal control and integration cost, islanding capability evidence |
| Resilience value | No validated field outage frequency/ENS valuation | Conditional matched-event WP1 evidence; no invented critical loads or VoLL |

Main pinned91765f5c: Francisco folder contains `CREG_101_072_2025_Summary.xlsx` (20125 bytes, SHA f7d62dbcde51a7894c02cb7401ed34fe934d64b8d3f4c28108f76eaccd09f9cb), reference release and .gitkeep. Workbook metadata inspected only; content not yet reviewed or accepted as regulatory/tariff/cost evidence. Leo folder shows only reference release and .gitkeep. No new standalone cost quotation observed in these top-level inventories; no claim to exhaustive recursive evidence search. WP3 and WP1 exact review gates remain in TEAM_INTEGRATION. Keep unknown prices explicit; source actual quotes before new investment comparison.

## Next decision
Do not launch another corrective ARCH03 LP. Prepare architecture-specific cost ledger with original source and component boundary, compare causal reserve against the signed perfect-foresight benchmark, and review existing WP1 outage model before any matched event extension. New policy parameters, outage severity/duration assumptions, valuation and field engineering choices require discussion per standing rulings. Keep Study C1 original recovery separate.
