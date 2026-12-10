# WP4.6b.5 | Independent qualification, 10 December 2026

Pipeline 3181046600, publication c712f29a6e3432022a763f9aaf552421b90ed79d. All 9 raw output SHA/size checks exact, 22,332,008 bytes, manifest SHA 26c19d43f2270f1a15be9fd0c4c30e0ecd7b3e3ba9dbbc61c9d6e45d44faf524. Producer trace verifies the seven-subset Python screen and sensor fixtures. All 19 input files were independently rehashed in prior WP4.6b.4 qualification (16 inputs + 3 output members); producer rechecked them. New output: 54 AC points, 52 unique new and 2 regression, zero nonconvergent, 0 LP.

Independent row-level audit 43,800 records, full annual clocks, same load/PV, actual strict flags, sensor mask/availability, post-observed minimum, no imputation, zero nighttime supervisory requests, physical bounds, reserve priority, SOC/energy and parent comparisons, zero checked discrepancies. Max SOC residual 2.519e-11 kWh, AC 5.001e-12, DC 9.486e-12, PV 5.001e-12. Parent all-available/all-lost parity zero differences within 1e-8 on 10 physical fields; PCC-lost same dispatch as all available across all 8760.

Independent final-year daytime and masked nighttime decision replay from archived same-hour zero-Q points: 10,942 / 10,942 / 10,388 / 10,933 / 5,946 queries (ALL_AVAILABLE/PCC_LOST/H01_LOST/H06_LOST/ALL_LOST), total 49,151, zero missing, dispatch, reason or pre-observed-min mismatches. Max difference 1.525e-11. All-lost unavailable branch independently checked without measurement query. Does not replay intermediate cyclic iterations or fresh native AC.

| Scenario | Strict violations | Thermal | Mandatory actions | Rescued | Initial missed UV | Post-action hidden UV | Cumulative UV deficit pu h |
|---|---:|---:|---:|---:|---:|---:|---:|
| All available | 0 | 0 | 73 | 73 | 0 | 0 | 0 |
| PCC lost | 0 | 0 | 73 | 73 | 0 | 0 | 0 |
| H01 lost | 72 | 1 | 10 | 1 | 63 | 72 | .273726231010 |
| H06 lost | 1 | 0 | 72 | 72 | 1 | 1 | .001321180843 |
| All lost | 73 | 3 | 0 | 0 | 73 unobservable | not applicable | .289985039110 |

H01 lost: 9 of 10 mandatory actions satisfy surviving sensors while actual voltage remains below .95, e.g. 9 Sep 20:00 LST actual .941127913438 vs observed .950014474711. H06 loss: one missed hour, no additional dispatch differences. PCC voltage loss has no effect in this exact modeled case, not a basis to remove PCC metering/protection. All 5 have 91 hours below .951. Retained 40% optional reserve and 20% physical floor. Grid connected, no actual outage or vendor-certified failsafe. PASS numerical qualification, negative robustness H01/H06/all loss, not an installed reliability claim. Historical cost metric not new installed economics. No new AC/LP in independent readback.
