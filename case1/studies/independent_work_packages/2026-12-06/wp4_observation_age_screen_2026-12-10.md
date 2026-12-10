# WP4.6b.2B | Observation-age retrospective and next model gate
10 December 2026. Separate observation age from WP4.6b.2A actuation lag. No new solve, LP, physical parameter or price. This is a retrospective conditional screen, not an annual causal stale-meter controller or field latency specification.

## Fixed-command temporal screen
Source: immutable commit 9102b15d7badc33f95b9648e45d407764b866dad, wp4_measured_night_controller/pipeline_3174055987/oracle.csv (2223528 bytes, SHA256 9d44e41f51ba159c3d8df0f61b9be927d1f1572ce5954c093ec65e7c1b06be14, exact metadata already checked). Reopened complete oracle; select 4353 unique timestamp rows with request P=0, measured PCC/H01/H06 available, actual inverter P=0, Q=0 and CONVERGED. Join each row to exact previous clock hour only if both zero-support nighttime points exist; no cyclic wrap, no interpolation. 3987 pairs, 366 excluded first hour or night-onset. Use physical minimum of current hour as truth; instrumented minimum across three sensors in current or preceding hour as classifier. Strict threshold below V*, voltage-only, not a thermal or actual dispatch metric. JS direct readback.

| Threshold | Pairs | Physical low | Current low | Stale low | Current missed | Stale missed | Current false alarm | Stale false alarm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| .950 |3987|64|64|73|0|46|0|55|
| .951 |3987|80|80|91|0|55|0|66|

At .95 stale detection 18/64, misses 71.875%; .951 stale detection 25/80, misses 68.75%. All stale misses newly introduced relative to current classifier in this matched subset. No statement about excluded transitions or real measurement latency. No control dispatch or SOC changed.

## Conditional crosscheck on delayed execution trajectories
Use actual signed NOMINAL_DELAY/GUARDED_DELAY annual outputs (a38953fee70ebf6dc2f5e454c24b69d9f5330460). Exact preceding actual observed sensor minimum, current physical minimum, current hour night, no cyclic wrap; 4352 pairs each, 365 prior-daytime transitions. At .95: original 24 physical lows, stale misses19, false alarms19; guarded26 lows, stale misses20, false alarms20. Current measurement misses/false alarms zero in both. This is conditional on existing delayed-actuation trajectory, NOT an independent stale-only or combined chronological experiment.

## Next model gate
Aged actual sensor values alone do not provide the current counterfactual voltage response to candidate P. The existing policy calls a current-hour oracle many times. Relabeling those current queries as stale observations would leak current network state.

Recommended bounded next experiment: explicit one-hour frozen-network-state supervisory oracle, with immediate actuation and current physical SOC/energy/power/no-export limits. At night evaluate each candidate P against previous-hour exogenous network state and sensor response, including prior daytime state at night onset if supported; current-hour actual AC only for independent outcome assessment, never to choose P. Daytime unchanged. Compare two zero-age references and two aged cases on the same M2 B6 R70, same thresholds. Treat prior-state trial points as counterfactual model predictions, not stored real measurements; the stale-only result is conditional on such an estimator. Before coding production, inspect native AC model acceptance of candidate P outside prior-hour demand, choose explicitly whether to restrict stale oracle domain or evaluate hypothetical injection, and test day/night and cyclic boundary. Do not silently clamp the requested P or assume a physical meter can query unexecuted states. A genuinely meter-only policy would need separate approved estimation/feedback law and a matched immediate comparator. No seconds-scale claims. Local mandatory override, missing communications/fallback, independent errors and combined cases remain separate future gates. No submission yet, method review precedes implementation.
