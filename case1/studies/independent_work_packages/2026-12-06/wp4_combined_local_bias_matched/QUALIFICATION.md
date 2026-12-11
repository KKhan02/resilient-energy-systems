# WP4.6b.7 | Independent numerical qualification
11 December 2026. **PASS numerical qualification; negative robustness findings retained.** Pipeline [3185632574](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3185632574) 4/4. Publication pinned 21efe0809be57675768af8836822d92fa37d57ae. 18/18 manifest member SHA/size metadata match, 54,883,956 bytes; 14/14 input pin metadata checks, 29,739,480 bytes counting shared Q0 twice. No independent byte rehash claimed; producer verified exact bytes. Independent CSV readback 105,120 hours, exact 2025 clock, 4,353 nights each, zero mismatch in convergence, strict classification, thermal, sensor mask, bias, post-observation, SOC closure/continuity, charge/discharge accounting, annual imports, minimum voltage, missed UV and intervention counts. Max SOC residual 2.519e-11 kWh. Replay from empty above-floor state, both iterations, independent JS reimplementation of daytime decision and night override, same-factor signed lookup only: 570,688 queries, 2,207,520 comparisons, 0 missing and 0 discrepancies; max absolute numeric delta 4.055e-10. Exact producer query counts for all 12. Archived evidence replay, not an independent AC solve. Input load/PV taken from published annual records. Producer 3334 new AC incl 4 regressions, 0 LP.

| Policy | M1 strict hours | M2 strict hours | M3 strict hours |
|---|---:|---:|---:|
| Full neg | 1 | 1 | 0 |
| Full zero | 0 | 0 | 0 |
| Full pos | 72 | 73 | 52 |
| H01 lost neg | 71 | 70 | 51 |
| H01 lost zero | 72 | 72 | 51 |
| H01 lost pos | 72 | 73 | 52 |

All residual failures nighttime. Full negative M1 reaches physical floor; M3 avoids floor and has min V .951000314. M1 H01-lost zero/positive has 1/3 thermal hours; M3 none. Full positive M1/M3 min .949000355/.949000995; same-mask loss makes deficit much larger. No probability inference, no separation of joint PF/route effects, no commercial control approval. [Comparison table](matched_summary.csv) and [receipt](INDEPENDENT_REPLAY_RECEIPT.json). Next investigate measured-feedback feasibility, maintaining 20% physical floor, 40% optional reserve and Q0, with sensor-loss handling and no hypothetical response oracle in night controller. No new engineering settings adopted.
