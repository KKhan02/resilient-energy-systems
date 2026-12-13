# Corrected PV-only reference | FA5.3a

13 December 2026. Pipeline 3192101972 passed both jobs; publication e7ba79f9. 175200 annual states, 20/20 independent equation audits, 40/40 controller/OpenDSS witnesses. New annual solver calls 186918; zero-output states reused 87060; shared policy hours 23432. Exact archive publication 20 NPZ, 38 parts, 248425617 bytes. All legacy DER figures remain conditional.

## Reference results

Whole-house 120 V LN, fixed ID_ALTERNATE terminals, PF .98, nominal source/tap, original route. GFL LL injection and actual conductor-current cap as approved. No battery; no curtailment to force network screens. 5.220 kWp: 7097.891 kWh available DC, 6742.996 kWh export-enabled AC; 3.045 kWp: 4140.436 DC, 3933.414 AC. Both resource histories have 4353 zero-DC hours. Conditional device envelope, not field yield.

| Membership | 92395 geometry | Policy | Grid-only import kWh | PV import kWh | PV export kWh | Grid-only exceedance territory-hours | PV exceedance territory-hours | DC curtailment kWh |
|---|---|---|---:|---:|---:|---:|---:|---:|
| A0 | star | SURPLUS_EXPORT | 67376.07 | 45733.19 | 9388.12 | 5353 | 4591 | 0.00 |
| A0 | star | MATCHED_ZERO_EXPORT | 67376.07 | 45733.19 | 0.00 | 5353 | 4625 | 9935.08 |
| A0 | mst | SURPLUS_EXPORT | 67375.27 | 45732.87 | 9388.60 | 6319 | 5334 | 0.00 |
| A0 | mst | MATCHED_ZERO_EXPORT | 67375.27 | 45732.87 | 0.00 | 6319 | 5436 | 9935.59 |
| A1 | star | SURPLUS_EXPORT | 67395.50 | 45272.65 | 8913.78 | 5541 | 4912 | 0.00 |
| A1 | star | MATCHED_ZERO_EXPORT | 67395.50 | 45272.65 | 0.00 | 5541 | 4945 | 9429.32 |
| A1 | mst | SURPLUS_EXPORT | 67394.70 | 45272.33 | 8914.26 | 6507 | 5655 | 0.00 |
| A1 | mst | MATCHED_ZERO_EXPORT | 67394.70 | 45272.33 | 0.00 | 6507 | 5756 | 9429.82 |

No PV case fully passes. Worst household voltage and winding overload counts remain unchanged at every reference site. PV offsets daytime energy and some voltage exceedances; evening demand and asymmetric transformer loading remain. Grid-only and PV case-hours are territory-hours, not community outage hours. STAR/MST and A0/A1 mutually exclusive alternatives. Zero-export curtailment is DC energy, not AC export. No economically optimal hardware claim.

Next: matched severe PF .95 and route x1.6 grid-only and PV-only, reuse exact qualified PV resource, original GIS segment lengths unchanged, assumed mapped gaps and proposed STAR/MST lengths scaled by original builders, Cu numerical stub fixed at .25 m. Severe reference baseline solved once and zero-output states reused. No additional standalone baseline sensitivity. Then fixed battery hardware causal operation and bounded corrected energy sizing.

[Manifest](../results/fa53a_pipeline_3192101972/manifest.json) | [Publication](../results/fa53a_pipeline_3192101972/publication_manifest.json) | [Review Part 2 disposition](../studies/COURSE_REVIEW_PART2_DISPOSITION_2026-12-13.md).
