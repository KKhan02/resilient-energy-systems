# WP4.6b.4 | Independent numerical and nighttime policy readback
10 December 2026. Pipeline 3180840257 passed 2/2; publication 511cfd7040500ef34d2205cd6450e6f849f90cb3. M2 A0 94022 head, PF .98, route factor 1.3, B6 R70, unity Q, 20% physical floor, 40% optional reserve. Grid remains connected. This is supervisory nighttime command loss, not an EPM blackout or vendor-certified failsafe.

## Evidence independently verified
Read all five original signed files and recomputed raw ASCII SHA-256 and exact sizes, plus the publication manifest itself against the publisher trace (9362069f725fbc1039d3d528d321cab738a918ae2c07ac712d20cbf4b689c77e). Six of six exact, 8,875,238 bytes. 17,520 annual rows (8,760 each), 4,353 nights each. Independent checks of ordered clock, matched demand/PV, convergence, strict voltage/thermal flags, Q0, zero export/ENS, missing supervisory command semantics, action/limiter/optional reserve, cyclic SOC and flow accounting: zero checked discrepancies. Max SOC residual 2.519e-11 kWh, AC residual 8.501e-12 kWh, PV residual 5.001e-12 kWh, discharge residual 9.486e-12 kWh (12-digit CSV precision). 856 AC points, 854 unique NEW_AC, 2 REGRESSION, zero nonconvergent or nonzero Q.

Independent final-year nighttime policy reconstruction used archived zero-Q sensor-bearing points at same timestamp and P from the new campaign, local override, guarded margin, margin, bias, actuation/observation delay and original night oracle. Reconstructed zero command, current sensor min, physical ceiling, eight bisection steps at each mandatory intervention: 4,353 night rows, 5,010 queries, 73 actions, zero missing or mismatched dispatch, max 1.024e-11 kWh difference. Producer reported 95,142 total queries across cyclic passes; this independent replay covers final-year enabled nighttime policy only, not the unchanged daytime decision logic or all cyclic iterations. No fresh native AC or LP in this readback; not all 16 source files independently byte-rehashed.

## Outcomes
| Metric | No fallback | Local fallback |
|---|---:|---:|
| Strict electrical failure hours | 73 | 0 |
| Thermal failure hours (overlap UV) | 3 | 0 |
| Min voltage pu | .934034323838 | .950000811725 |
| Peak transformer loading % | 102.749908882 | 91.7438476917 |
| Below .951 pu | 91 | 91 |
| Below .97 pu | 1546 | 1548 |
| Annual import kWh | 9639.450527 | 9585.197967 |
| DC curtailment kWh | 4323.294523 | 4263.180883 |
| Loss kWh | 562.806972 | 560.938286 |
| Min physical SOC | .400000 | .208424550709 |
| Historical annual cost USD (producer summary) | 5226.067373 | 5210.334130 |

73 interventions on 51 dates, 79.981030439 kWh stored-energy use, 10 end below optional reserve (mandatory only), five start below optional reserve. Minimum margin above .95 just 8.11725e-7 pu. Zero-command baseline 55 contiguous violation events, longest four hours. Same daytime *policy*, not identical daytime operation: 23 daytime AC injection hours changed due to carried SOC, plus 73 nighttime hours. No new equipment. No robust margin conclusion, no sensor-loss or field result. Cost not installed or independently reconstructed here.

Status: PASS independent byte, annual electrical/accounting and nighttime fallback replay gates; complete daytime/controller-wide replay and all source byte verification remain open. No new runs or assumptions. Next: sensor-loss observability screen (separate report), then qualify chronological failure scenarios under explicit missing-data policy.

## 10 December completion of final-year replay and source verification
All 16 exact input blobs independently rehashed, 33,549,666 bytes, 16/16 digest and size parity. Independent daytime replay from the same-hour archived Q0 point population: 4,407 rows each, 5,946/5,932 queries, zero missing, zero decision/dispatch differences, max 1.525e-11 kWh difference. Total independent final-year decision queries 16,888 including previous enabled-night 5,010. Disabled nighttime command identity verified previously. All published output files already rehashed. Final-year numerical and decision qualification PASS; intermediate cyclic iterations and independent native AC not replayed. Cost remains producer historical metric, not installed economics.
