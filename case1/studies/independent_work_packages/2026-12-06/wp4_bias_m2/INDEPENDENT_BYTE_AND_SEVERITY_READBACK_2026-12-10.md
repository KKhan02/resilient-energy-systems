# WP4.6b.1 | Independent byte and voltage-severity readback
10 December 2026. Supplement to [original qualification](QUALIFICATION.md), not a new AC/LP campaign.

Original publication 82146fe7d7d2eb37574e5e2fabad9600c8848ad6, pipeline 3178862857. Reopened each of the seven raw files listed in [publication manifest](pipeline_3178862857/publication_manifest.json). Recomputed SHA-256 independently in JS using ASCII byte values (all files ASCII; exact newline bytes retained), with the standard "abc" SHA-256 fixture passing. All seven computed byte counts and full digests equal manifest, total 12,597,685 bytes. This is a new content-level verification, not only GitLab metadata comparison.

| File | Bytes | Computed SHA-256 |
|---|---:|---|
| GUARDED_NEG_annual.csv | 3084986 | f8ff669cdc8ee2204b1ab093024d5608c0cebdb4faaebf8ec924bf260f30b404 |
| GUARDED_POS_annual.csv | 3074452 | b66abe2f73e1354ed1ebd663e3b8a75e9c256e53022ced228e33249c24422fa7 |
| NOMINAL_NEG_annual.csv | 3085054 | 37250348a73e221f016466aeab42ac38e379f2c7e6a49e6d1839fe4a46d9a01a |
| NOMINAL_POS_annual.csv | 3074594 | 8f37411f77731dc02047d39178bdd4e833982755e0e850e75cb88a5ed8630685 |
| new_points.csv | 275208 | 3aa89561dabd0386be376a23a931d263ec9fc984ea8ed70c96d4f5c944acc0e6 |
| receipt.json | 1142 | 1e8535064a08ca548dfaf3ec88aa619b6e2f33a4f952f18947c8ffa295756c5d |
| summary.csv | 2249 | b20f8a630dbfab411ebb70f10da7d92b0c6f2dd5a9ecaeac7f613fccc8dbc241 |

## Independent annual metrics
Read four actual CSVs, 8760 records and 4353 night intervals each. Strict physical undervoltage below 0.95 pu, hidden when observed minimum >=0.95 pu. Cumulative deficit = sum(max(0,0.95 - min_v_pu)*1h). Consecutive counts in stored chronological order, no cross-year wrap; matched transitions by exact timestamp, no interpolation.

| Case | UV hours | Hidden | Deficit (pu h) | Longest in-year run (h) | Minimum V (pu) |
|---|---:|---:|---:|---:|---:|
| NOMINAL_POS | 62 | 62 | .058018938154996924 | 4 | .949000132202 |
| GUARDED_POS | 26 | 26 | .022975541334998906 | 3 | .949000132202 |
| NOMINAL_NEG | 1 | 0 | .0013306212570000087 | 1 | .948669378743 |
| GUARDED_NEG | 1 | 0 | .0013306212570000087 | 1 | .948669378743 |

Positive bias nominal to guarded: 36 rescued, zero new, 26 common failures; cumulative deficit reduction 60.400789% approximately (rounded 60.4%). Negative bias: zero rescued/new, one common failure. No robustness pass. Sensor spatial coverage is separate from sensor bias; observed minimum is the instrumented measurement, not necessarily the global physical minimum plus bias. Original qualification's instrumented sensor reconstruction remains applicable.

## 29 November 2025 LST anchor (guarded policies)
| Hour | +bias discharge kW DC | -bias discharge kW DC | +bias end SOC | -bias end SOC | +bias Vmin | -bias Vmin |
|---|---:|---:|---:|---:|---:|---:|
|18|.697299992288|1.2361227136|.366731087379|.341023291263|.949054121677|.951057537182|
|19|1.21491998999|1.75499354269|.308765982783|.257290712076|.949031685936|.951037968269|
|20|1.29122575306|1.20078505552|.247160250347|.20|.949007135142|.948669378743|
|21|0|0|.247160250347|.20|.952341808199|.952341808199|

Both start 18:00 with SOC .40. Negative bias extra prior DC withdrawal 1.078896274012 kWh from serialized values; at 20:00 partial support ends at floor. Positive-bias mandatory support still fails actual physical voltage. No failure-date tuning.

## Execution and outstanding limitations
Main remains 91765f5c; protected execution 43737ab1. Delay pipeline 3179182573 waiting_for_resource, producer 18833772033 waiting, publisher 18833772034 created. Course pipeline 3179124619 occupies runner (job 18833386387 running at inspection). No duplicate submission, solver, configuration, price, hardware or scope change. Byte check covers seven bias publication outputs only; eight pinned inputs previously matched metadata but not independently byte-rehashed here. Native AC rerun not performed, historical retrospective Python verification still open. The JS readback is a postprocessing audit, not a Python-generated walkthrough figure. Current pilot semantics remain hourly actuation lag, not sensor age or seconds-scale control. Continue qualification of delay after actual publication; no stale measurement or communication outage expansion until method/gate reviewed.
