# FA5.4b corrected fixed hardware HOLD | 14 Dec 2026

Pipeline 3192981492 6/6 PASS; publication 4e258d91. Four serial annual batches, 350400 retained states,40/40 equation audits,160 witnesses,264669 new AC calls,271966 reused electrical evaluations,52528 chronology reuse steps,0 LP. Exact publication 40 NPZ,76 parts,502260178 bytes. Reference/severe frozen CR08A module count and reserve; common PV-first HOLD, not legacy RELEASE.

| Condition | Membership | 92395 | Policy | Modules | PV import kWh | BESS import kWh | BESS export kWh | PV territory-hours | BESS territory-hours | BESS winding hours |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| REFERENCE | A0 | star | SURPLUS_EXPORT | 13 | 45733.19 | 37328.82 | 631.68 | 4591 | 4193 | 258 |
| REFERENCE | A0 | star | MATCHED_ZERO_EXPORT | 13 | 45733.19 | 37328.82 | 0.00 | 4625 | 4194 | 258 |
| REFERENCE | A0 | mst | SURPLUS_EXPORT | 13 | 45732.87 | 37328.15 | 631.81 | 5334 | 4963 | 258 |
| REFERENCE | A0 | mst | MATCHED_ZERO_EXPORT | 13 | 45732.87 | 37328.15 | 0.00 | 5436 | 4965 | 258 |
| REFERENCE | A1 | star | SURPLUS_EXPORT | 11 | 45272.65 | 37499.25 | 813.64 | 4912 | 4444 | 196 |
| REFERENCE | A1 | star | MATCHED_ZERO_EXPORT | 11 | 45272.65 | 37499.25 | 0.00 | 4945 | 4446 | 196 |
| REFERENCE | A1 | mst | SURPLUS_EXPORT | 11 | 45272.33 | 37498.57 | 813.76 | 5655 | 5214 | 196 |
| REFERENCE | A1 | mst | MATCHED_ZERO_EXPORT | 11 | 45272.33 | 37498.57 | 0.00 | 5756 | 5217 | 196 |
| SEVERE | A0 | star | SURPLUS_EXPORT | 13 | 46180.58 | 37833.68 | 598.37 | 13462 | 13526 | 375 |
| SEVERE | A0 | star | MATCHED_ZERO_EXPORT | 13 | 46180.58 | 37833.68 | 0.00 | 14049 | 13549 | 375 |
| SEVERE | A0 | mst | SURPLUS_EXPORT | 13 | 46183.60 | 37836.61 | 598.39 | 15080 | 15177 | 375 |
| SEVERE | A0 | mst | MATCHED_ZERO_EXPORT | 13 | 46183.60 | 37836.61 | 0.00 | 15668 | 15208 | 375 |
| SEVERE | A1 | star | SURPLUS_EXPORT | 11 | 45688.26 | 37982.18 | 783.70 | 13663 | 13731 | 307 |
| SEVERE | A1 | star | MATCHED_ZERO_EXPORT | 11 | 45688.26 | 37982.18 | 0.00 | 14248 | 13753 | 307 |
| SEVERE | A1 | mst | SURPLUS_EXPORT | 11 | 45691.28 | 37985.12 | 783.71 | 15281 | 15382 | 307 |
| SEVERE | A1 | mst | MATCHED_ZERO_EXPORT | 11 | 45691.28 | 37985.12 | 0.00 | 15867 | 15412 | 307 |

No annual configuration fully feasible. Reference A0 STAR imports 37328.82 kWh, A1 37499.25; storage cuts 8404.36/7773.40 additional kWh vs PV only. Severe surplus-export territory-hours slightly rise 13462→13526 and 13663→13731; adverse evidence retained, no assertion that battery improves all operating points. Membership comparisons conditional because module counts differ and terminal wiring/source uncertain. Minimum voltage and winding overload remain substantial. FA5.4c retains five frozen RELEASE cohorts, both network conditions and policies; other five cohorts stay as qualified HOLD. Do not equate HOLD and historical current-state night support. Fixed capacity results are not optimum. [Publication](../results/fa54b_pipeline_3192981492/publication_manifest.json).
