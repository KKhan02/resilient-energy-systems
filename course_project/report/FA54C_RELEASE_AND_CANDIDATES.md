# FA5.4c corrected fixed RELEASE | 14 Dec 2026

Pipeline 3194763244 PASS3/3; publication 0da36ada. 175200 states,20 annual equation audits,80 witnesses,126460 new AC calls,167982 reused evaluations; 20 archives,52 parts,360791335 bytes. No new LP. Five frozen RELEASE cohorts; remaining five HOLD results reused. All physical exceedances retained.

| Condition | Membership | 92395 | Policy | HOLD imports kWh | Mixed imports kWh | Mixed exports kWh | HOLD territory-hours | Mixed territory-hours | Night support territory-hours |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| REFERENCE | A0 | star | SURPLUS_EXPORT | 37328.82 | 37251.12 | 558.09 | 4193 | 3608 | 611 |
| REFERENCE | A0 | star | MATCHED_ZERO_EXPORT | 37328.82 | 37251.12 | 0.00 | 4194 | 3609 | 611 |
| REFERENCE | A0 | mst | SURPLUS_EXPORT | 37328.15 | 37250.44 | 558.21 | 4963 | 4378 | 611 |
| REFERENCE | A0 | mst | MATCHED_ZERO_EXPORT | 37328.15 | 37250.44 | 0.00 | 4965 | 4380 | 611 |
| REFERENCE | A1 | star | SURPLUS_EXPORT | 37499.25 | 37407.40 | 726.17 | 4444 | 3520 | 987 |
| REFERENCE | A1 | star | MATCHED_ZERO_EXPORT | 37499.25 | 37407.40 | 0.00 | 4446 | 3522 | 987 |
| REFERENCE | A1 | mst | SURPLUS_EXPORT | 37498.57 | 37406.72 | 726.29 | 5214 | 4290 | 987 |
| REFERENCE | A1 | mst | MATCHED_ZERO_EXPORT | 37498.57 | 37406.72 | 0.00 | 5217 | 4293 | 987 |
| SEVERE | A0 | star | SURPLUS_EXPORT | 37833.68 | 37775.11 | 542.50 | 13526 | 12969 | 619 |
| SEVERE | A0 | star | MATCHED_ZERO_EXPORT | 37833.68 | 37775.11 | 0.00 | 13549 | 12991 | 619 |
| SEVERE | A0 | mst | SURPLUS_EXPORT | 37836.61 | 37778.04 | 542.51 | 15177 | 14620 | 619 |
| SEVERE | A0 | mst | MATCHED_ZERO_EXPORT | 37836.61 | 37778.04 | 0.00 | 15208 | 14650 | 619 |
| SEVERE | A1 | star | SURPLUS_EXPORT | 37982.18 | 37866.54 | 669.39 | 13731 | 12738 | 1047 |
| SEVERE | A1 | star | MATCHED_ZERO_EXPORT | 37982.18 | 37866.54 | 0.00 | 13753 | 12761 | 1047 |
| SEVERE | A1 | mst | SURPLUS_EXPORT | 37985.12 | 37869.48 | 669.40 | 15382 | 14389 | 1047 |
| SEVERE | A1 | mst | MATCHED_ZERO_EXPORT | 37985.12 | 37869.48 | 0.00 | 15412 | 14420 | 1047 |

Reference STAR A0/A1 mixed imports 37251.12/37407.40 kWh, exceedances 3608/3520 vs HOLD4193/4444. Severe 12969/12738 vs HOLD13526/13731. No fully feasible configuration. All reference selected RELEASE sites improve exceedance count; worst household voltage unchanged vs their HOLD runs. Below-reserve support conditional on a passing current-state solution, bounded search not global feasibility guarantee. No A0/A1 ranking certainty.

## Bounded sizing candidate selection
At frozen reserve, smallest 0–4 modules capturing at least 95% of four-module incremental import savings in both reference/severe scalar HOLD screen. This is a declared screening criterion, not an economic optimum or a RELEASE performance guarantee. Four module count changes; other six configurations reused.

| Case | Frozen modules | Candidate | Reserve |
|---|---:|---:|---:|
| A0 / 106039 / mapped / ID_ALTERNATE | 3 | 3 | 60% |
| A0 / 113699 / mapped / ID_ALTERNATE | 2 | 2 | 20% |
| A0 / 85398 / mapped / ID_ALTERNATE | 3 | 3 | 20% |
| A0 / 94022 / mapped / ID_ALTERNATE | 2 | 3 | 60% |
| A1 / 106039 / mapped / ID_ALTERNATE | 1 | 3 | 60% |
| A1 / 113699 / mapped / ID_ALTERNATE | 1 | 2 | 60% |
| A1 / 85398 / mapped / ID_ALTERNATE | 3 | 3 | 20% |
| A1 / 94022 / mapped / ID_ALTERNATE | 3 | 4 | 60% |
| SHARED / 92395 / mst / ID_ALTERNATE | 3 | 3 | 20% |
| SHARED / 92395 / star / ID_ALTERNATE | 3 | 3 | 20% |

FA5.4d tests changed counts only under identical corrected RELEASE, both conditions and export policies, two independent serial batches, 16 annual configurations (140160 states), 64 witnesses. Exact grid/PV/HOLD/RELEASE states reused where identical. Compare incremental benefit and cost; no adoption before evidence. Source voltage sensitivity and outage/economics remain open.
