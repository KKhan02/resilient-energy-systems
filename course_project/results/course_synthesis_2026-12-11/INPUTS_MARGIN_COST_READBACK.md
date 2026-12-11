# Frozen-data synthesis | F02, annual extrema and indicative equipment cost

Source ref 3a017701. No new AC/LP. Demand: `course_project/source_snapshot/v1/case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/household_profiles_2025_excel_35.csv`; weather: `course_project/source_snapshot/v1/case1/data/NASA_POWER_SanRafael_hourly_2025.csv`; profile mapping: `course_project/data/fixed_house_to_profile_map.csv`; annual extrema and module counts: `course_project/results/cr08c_consolidation_2026-12-10/annual_summary.csv`. Exact ordered 8760 hourly timestamps match; 34 unique mapped columns; H08 maps to house_25_kw and is excluded. Each selected profile sums to 1898 kWh, aggregate 64532.000000 kWh; GHI 1773.009350 kWh/m² (Wh/m² summed/1000); peak coincident aggregate 14.792 kW (not a common PCC). Monthly daily means use actual calendar days; each hourly mean uses 365 observations. GHI is not PV yield.

## Indicative listed equipment subtotals
CR07A frozen evidence register: PV01 332491–354000 COP/module, comparable panels; INV03 3170530 COP PV-only inverter excludes IVA; INV01 7990000 COP hybrid candidate tax unspecified; BAT01 4800000 COP battery proxy includes IVA. Four 5 kVA devices plus one unresolved 3 kVA device, 55 panels (23.925 kWp). Shared STAR 92395 included once per portfolio; MST excluded. Frozen reference BESS export module totals. No new prices or selected equipment. Arithmetic subtotals only, mixed tax basis, not installed prices or bounds on actual procurement. Grid-only zero means no incremental listed DER, not zero network cost. Excludes exact SKUs, 3 kVA inverter, BOS, mounting, protection, transfer, metering, installation, transport, tax normalization, O&M and LV/reconnection costs. INV03 chosen as listed candidate only.

| Assignment | Configuration | Modules | Listed subtotal (million COP) |
|---|---|---:|---:|
| A0 | GRID_ONLY | 0 | 0.000–0.000 |
| A0 | PV_ONLY | 0 | 30.969–32.152 |
| A0 | PV_BESS | 13 | 112.647–113.830 |
| A1 | GRID_ONLY | 0 | 0.000–0.000 |
| A1 | PV_ONLY | 0 | 30.969–32.152 |
| A1 | PV_BESS | 11 | 103.047–104.230 |

Annual operating bills and incremental lifecycle comparison remain separate; full installed NPV cannot be computed without missing prices.

## Annual extrema margins
100 rows derived from CR08C1, signed margins to 0.95/1.05 pu and 100% loading. Failed-hour counts preserve original study tolerance; extrema do not determine exact alternative-threshold counts. Raw-hourly recomputation and F07 remain open.
