# WP4.6b.2A | Independent actuation-delay qualification
10 December 2026. Pipeline 3179182573 PASS 2/2 (795 s), publication a38953fee70ebf6dc2f5e454c24b69d9f5330460, source d9438f1245fd1fc876b01bf83c537341605e6a43, execution 43737ab108800066ec67a13b86dfa4145418f619. [Method](README.md), [original evidence](pipeline_3179182573/). Scientific result: qualified negative robustness for both controllers. Not a realistic measured communication latency or converter dynamic claim.

## Independent readback
- All seven published files metadata SHA and byte counts exactly match manifest (15,628,985 bytes); all nine input metadata SHA and size pins match source script. Raw-byte independent SHA recalculation not done in this turn. Producer 1535 AC including two native regressions, 0 LP; 162424 requests including cyclic initialization. Nine limiter fixtures passed in producer preflight.
- Reopened all 35040 final annual rows, exact 2025 hourly chronology, no malformed field counts, no violations of checked command age/timestamp/reason, source amount, limit, reserve, no-export, no simultaneous charge/discharge, Q0, voltage/thermal flags, energy or SOC continuity. Cyclic pending-command and SOC closure exact in serialized records. Independent local limiter reconstruction (stored-energy units, cap21.504 kWh, .95 inverter and sqrt(.95) battery efficiency, 8 kVA, 8.610383666211986 kW battery bound). Max applied stored-energy delta 1.503e-11 kWh, clipping residual 1.807e-11 kWh, SOC energy residual 2.538e-11 kWh, load balance 1.001e-11 kWh. All 35 delayed applied optional margin actions preserve reserve. Reference parity exact across 16 numeric fields incl demand/PV, energy, SOC, inverter P, voltages, loading and loss, decision and strict flags.
- Independent JS translation of nominal and guarded policies using seven signed point tables (six earlier + current), exact timestamp and P match tolerance 1e-8 kW to accommodate serialized annual values, no interpolation. Final-cycle replay calls NOMINAL_REF 20019, GUARDED_REF 20422, NOMINAL_DELAY 20171, GUARDED_DELAY 20603, total 81215 (not production request count; independent check also queries applied P in each row). Zero missing points, policy or requested-observed/physical actual voltage discrepancies at 1e-8 tolerance. Max reconstructed requested stored-energy delta 1.543e-11 kWh, requested observed minimum delta 5e-13 pu. Native AC not rerun independently.
- Independent imports, curtailment, loss sums match published totals; throughput convention is mean of total stored charge and withdrawal, not their sum. Historical annual cost summary is runner-reported (not independent full lifecycle cost recomputation).

## Electrical and command results
| Case | Failed hours | Minimum physical V | Cumulative UV deficit pu h | Longest in-year run h | Requested/applied difference h | Clipped hours | Applied optional actions |
|---|---:|---:|---:|---:|---:|---:|---:|
| NOMINAL_REF | 0 | .950000811725 | 0 | 0 | 0 | 0 | 0 |
| GUARDED_REF | 0 | .950001194471 | 0 | 0 | 0 | 0 | 48 |
| NOMINAL_DELAY | 24 | .942991290064 | .074988455858 | 3 | 761 | 950 | 0 |
| GUARDED_DELAY | 26 | .942991290064 | .071734378494 | 3 | 740 | 970 | 35 |

Delay cases all failures undervoltage/night, no thermal/export failures; 24 common, 2 introduced by guard, 0 rescued. Guard deficit lower 4.34%, but violation frequency worse. All 50 failed case-hours have current requested measured counterfactual passing nominal, actual observed also detects failures (not hidden by spatial coverage). Under-delivery vs current request 677 h each; over-delivery 84/63. Clipped source amount 1146.219/1170.490 kWh stored-energy request sum, NOT ENS, actual energy lost or curtailment. Peak transformer 94.50948%, min SOC .208249176/.206552958. Historical annual cost 4672.447326/4675.468522 USD vs immediate 4676.155640/4676.011454; lower cost does not rescue infeasibility.

| Time 2025 LST | Controller | Requested kW AC | Applied kW AC | Applied reason | End SOC | Vmin |
|---|---|---:|---:|---|---:|---:|
| Oct26 21:00 | original | 1.9010708641 | 2.5510420461 | MANDATORY_SUPPORT | .38793457609 | .952519399256 |
| Oct26 21:00 | guarded | 1.9010708641 | 1.80483616086 | MARGIN_ABOVE_RESERVE | .40 | .949644307142 |
| Oct28 19:00 | original | .377917931826 | .441863798625 | MANDATORY_SUPPORT | .377808647989 | .950292026652 |
| Oct28 19:00 | guarded | .377917931826 | 0 | MARGIN_ABOVE_RESERVE | .40 | .948548727397 |

Guard's stale optional command cannot release reserve even when current interval requests mandatory support. This is a modeled command priority/age effect, not exhausted physical capacity. Local override or current-priority reauthorization is a separate potential mitigation, not implemented.

## November critical event, both delayed
| Hour 29 Nov | Requested AC kW | Applied AC kW | End SOC | Actual min V | Requested observed min V |
|---|---:|---:|---:|---:|---:|
|18|.918375785297|0|.4|.946438772847|.950057703734|
|19|1.41558542346|.918375785297|.353877189321|.948104562171|.950055775756|
|20|1.48409131701|1.41558542346|.282783439321|.949748308882|.950016564175|
|21|0|1.48409131701|.208249175744|.958129100385|.952341808199|

No new physical assumptions, solve or LP in this independent readback. [Observation-age retrospective and next method](../wp4_observation_age_screen_2026-12-10.md). No combined error/fallback or new delay campaign before explicit model semantics; current-hour counterfactual oracle must not silently remain available in a stale-measurement claim. Main 91765f5c untouched.