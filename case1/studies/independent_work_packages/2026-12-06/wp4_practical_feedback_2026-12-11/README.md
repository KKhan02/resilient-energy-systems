# WP4.6c | Practical measurement feedback entry screen
11 December 2026. **Retrospective trigger screen complete; new control trajectory not simulated.** Source six zero-bias annual CSVs from qualified M1/M2/M3 pipelines 3185632574/3181186461, pinned cc459b66ee1b8cf6208f803265f4cc64c700b454. 26,118 mask-specific nighttime rows (13,059 distinct factor-hours), 36 threshold/mask/bias combinations, 156,708 trigger comparisons; no new AC/LP. Apply existing .95 and .951 research thresholds to the recorded pre-dispatch zero-P observed minimum, add registered common bias ±.001 pu. True event defined by actual minimum <.95. Thermal misses counted separately. Direct connector JS postprocessing; Python equivalent provided but not executed. No measured instrument accuracy inferred.

| Configuration | Full sensors positive bias misses at .95 -> .951 | H01 lost positive bias misses at .95 -> .951 | Full sensors negative bias non-UV triggers at .95 -> .951 |
|---|---:|---:|---:|
| M1 | 14 -> 0 | 68 -> 61 | 19 -> 46 |
| M2 | 15 -> 0 | 68 -> 63 | 18 -> 39 |
| M3 | 10 -> 0 | 49 -> 47 | 12 -> 29 |

With full coverage .951 catches all 197 zero-P UV records under +.001 bias (no false alarms in that condition), vs 158/197 at .95. With H01 lost only 26/197 detected at .951 under +.001 bias. Under -.001 bias full coverage .951 flags 114 additional non-UV records vs49 at .95. No policy recommendation based on alarm counts alone. A robust trigger cannot restore missing remote observability; premature support can consume reserve. No new threshold adopted, .951 is an existing sensitivity. Distinguish voltage trigger from thermal and protection checks.

## Next bounded comparison (design only)
1. Keep day dispatch, fixed hardware and network, loss accounting, existing PF/route factors, 20% physical floor, 40% optional reserve, Q0 and no-export/no grid charge unchanged.
2. Night: distinguish sensor-only trigger from dispatch. Compare (a) signed ideal response-oracle reference; (b) one-shot conservative measured-trigger support, using only existing physical current-hour power/energy limits; (c) measured sequential feedback with actual command/readback, not candidate voltage prediction. For (b) the upper bound is a comparator, not recommended operation. For (c) select gain/step, settling time, watchdog and command rates only after evidence and owner review; no hour-level instantaneous iterations represented as physical latency.
3. Use .95 and existing .951 sensitivity, full and H01 lost, three existing biases. Test nominal M2 first; expand only after numerical and implementation gate. Preserve adverse results. Separate thermal measurements/limits and stale/invalid sensor behavior. No all-pass target; no added battery, new sensor locations or field claims.
4. Evidence gate: actual local inverter setpoint and readback authority, phase/voltage compatibility, remote node measurement path surviving supervisory failure, BMS power limits and anti-export, response/settling behavior and protection. Need EPM/site/vendor verification. Prior sensor placement study showed H01+H06 is candidate pair, not a proven redundant system.

[Screen table](trigger_screen.csv), [Python reproduction](verify_trigger_screen.py).

### WP4.6c.1 maximum-support entry gate
[New frozen-state numerical screen and chronological gate](ONE_SHOT_ENTRY_GATE.md). Full unbiased 73 alarms request 314.14 kWh vs79.98 kWh parent; 566/581 commands match archived strict-feasible points,15 missing. No annual trajectory or new control settings.


### WP4.6c.2 approved chronological comparator
[Bounded implementation and qualification gate](CHRONOLOGICAL_COMPARATOR_GATE.md). Candidate prepared; runtime and publication pending.


[Chronological pipeline 3186355114](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3186355114) submitted; pending at readback. Results not yet qualified.


[WP4.6c.2 independent qualification](ONE_SHOT_QUALIFICATION.md): 12/12 replay pass; 0/12 complete annual electrical pass. No physical setting adopted.
