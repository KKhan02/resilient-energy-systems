# WP4.6b.6 | Independent numerical qualification, 10 December 2026

**PASS numerical qualification; negative operational robustness.** Pipeline [3181186461](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3181186461) 2/2 success, producer source ba564e5a0413908ed1ce9bb09d82b0ea9e0420e3, execution 0d195d5190e9e39f144fa6359a039f46da491083, automatic publication f70a843c. Prior readback at f142071c: 9/9 output member metadata SHA/size, 52,560 annual rows, all chronology/mask/bias/SOC/physical outcome checks, two parent parity checks over 315,360 fields with zero differences. Producer receipt: 166 AC calls (164 new points and 2 regressions), zero LP, 286,016 queries. No new AC or LP in this independent audit.

## Source and independent replay
All 22 explicit source pins extracted from the immutable producer Python source were independently checked against GitLab repository file metadata at each pinned ref: 22/22 expected SHA-256 and size, total 51,390,771 bytes. This is independent metadata authentication, not an independent rehash of the bytes of all 22 files. The producer checked exact raw source bytes itself. [Independent JavaScript replay source](independent_controller_replay.mjs) directly reads the published six annual CSVs, nine NEW_AC point tables including current and historical points, night oracle, M2 daytime points and M2 Q0 counterfactual. Same-hour P lookup tolerance 1e-10 kW; available sensor values only, common night bias, no hidden voltage or line loading in decision, retained actual transformer loading. Daytime unchanged. Independent replay starts above-floor energy at zero; both cyclic iterations reproduced, 2/2 each; final above-floor energy 15.327993559573873 kWh for all cases. Final-year records compared against all 21 named quantities (SOC, requested/applied dispatch, charge/discharge, power/import, reason, query count, strict result, electrical extrema/loading/loss and three nodal voltages), numeric tolerances 1e-8 except loading 1e-6 percentage points; categorical and counts exact. No missing queries, no differences. Max numeric discrepancy across mixed units 4.862954483542126e-10. No independent new native AC replay; no field validation, implementation certification, or probability claim.

| Policy | Total queries | Final iteration queries | Checks | Differences |
|---|---:|---:|---:|---:|
| FULL_ZERO | 48214 | 24109 | 183960 | 0 |
| H01_LOST_ZERO | 47106 | 23555 | 183960 | 0 |
| FULL_POS | 47950 | 23977 | 183960 | 0 |
| FULL_NEG | 48516 | 24260 | 183960 | 0 |
| H01_LOST_POS | 47016 | 23510 | 183960 | 0 |
| H01_LOST_NEG | 47214 | 23609 | 183960 | 0 |
| Total | 286016 | 143020 | 1103760 | 0 |

## Engineering conclusions
| Policy | Strict fail h | Thermal fail h | Cumulative UV deficit pu h | Initial missed UV h | Local actions h | Post-action hidden UV h |
|---|---:|---:|---:|---:|---:|---:|
| FULL_NEG | 1 | 0 | .001330621257 | 0 | 91 | 0 |
| FULL_ZERO | 0 | 0 | 0 | 0 | 73 | 0 |
| FULL_POS | 73 | 0 | .062818262946 | 15 | 58 | 73 |
| H01_LOST_NEG | 70 | 0 | .262552802288 | 58 | 16 | 70 |
| H01_LOST_ZERO | 72 | 1 | .273726231011 | 63 | 10 | 72 |
| H01_LOST_POS | 73 | 1 | .281937363085 | 68 | 5 | 73 |

Positive bias hides violations despite support; loss of H01 increases severity, not just violation count. Full NEG reaches 20% physical floor; one partial-support residual and 18 initial false alarms. All cases night-only adverse; zero daytime strict violations. Annual cost range historical USD 5205.74–5225.68, no installed price claim. 0.95–1.05 pu research screen, B6 R70 (21.504 kWh retained capacity), 40% optional reserve/20% floor, Q0, fixed M2. Existing local estimator is hypothetical; grid-connected hour-resolution results are not outage survival or vendor failsafe qualification.

Next: matched physical uncertainty design using previously qualified M1/M3 network definitions, same B6 R70 controller and masks, factor-specific signed witnesses and source gates; no cross-physical AC cache reuse. Do not launch until exact inputs and factor-specific parent/parity requirements are recovered. Then practical measurement-only controller, sensor placement/redundancy and implementation cost. Preserve all failures. No changes to engineering or commercial assumptions, main or execution settings.
