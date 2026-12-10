# WP4.6b.2B | Prior-state estimator domain and chronological test
10 December 2026. Previous campaign 3179182573 verified 2/2; main91765f5c untouched. Direct ASCII raw-content SHA256 recomputation (independent JS, standard abc test vector passed), all seven published members at a38953fe exactly match original manifest, 15,628,985 bytes. Native independent AC rerun of 2A not claimed.
 
## Read-only domain screen
Use all four signed annual tables from a38953fe, 8760 rows each. For current nighttime, previous clock hour wraps across the periodic year boundary. Current AC upper bound = min(current demand,8 kW,0.95*sqrt(0.95)*min(max(0,(start physical SOC-.20)*21.504 kWh),8.610383666211986 kW)). Strict excess tolerance 1e-8 kW. Previous-state demand comparison, not a stale-policy run.
 
| Case | Night hours | Upper > old load | Request > old load | Applied > old load | Request excess at night onset |
|---|---:|---:|---:|---:|---:|
| NOMINAL_REF |4353|1996|581|581|305|
| GUARDED_REF |4353|1996|582|582|305|
| NOMINAL_DELAY |4353|1987|619|0|305|
| GUARDED_DELAY |4353|1994|620|0|305|
 
All four: current load > previous load 2006 nights; 365 night onsets; 344 onset upper-domain excesses. Max upper excess 1.822201383625 kW, max request excess 1.3764207185 kW. 26 Jan 18:00 previous demand 2.1851035077, current 3.5615242262, request 3.5615242262 kW. Prior-state clipping would confound observation age with a different dispatch domain.
 
## Conditional model, no physical export or new setting
Source review: seed_study_a_v6.py solve_ac_hour independently sets exogenous household loads and generator P; validates inverter rating, not gross demand; Q ratio 0. Existing policy bounds P by current demand, SOC, inverter and battery. view() uses PCC/H01/H06 and transformer loading only; age ALL these observations together, not current transformer loading. Permit counterfactual P up to the **current** physical command domain even when it exceeds stale demand. This is hypothetical estimator injection, not physical operation or permission to export; log stale gross demand and domain crossing. Prior PV flag uses prior source. Current load, PV and SOC remain available to energy/power constraints (idealized local load information); only supervisory network observations age. Current physical AC query after decision only. Not a stale-all-telemetry or meter-only study. Daytime uses current-state decision law, but SOC history may alter dispatch. First year-hour uses preceding Dec31 state, periodic boundary; not real-time initialization claim. 
 
Native domain gate: two existing signed native regressions plus sixteen diagnostic solves on max reference request-excess, max feasible-excess, max interior excess and cyclic boundary. Previous zero/request/upper and current reference P, no clipping. Record network state time, P, demand, PCC exchange, voltage/thermal and current regression. Fail closed on nonconvergence or source mismatch. No controller parameter tuning to these witnesses. On gate pass, four annual trajectories (two zero-age references, two one-hour stale night cases), 35040 final hours, <=30000 new AC incl 18 gates, 0 LP. Exact previous-time/P archive reuse including 1533 new 2A points; ten signed source files. Preserve actual sensor minimum, estimator predictions, observation time/age, crossing counts, current load/SOC/no-export, immediate actuation, cyclic SOC, all failures. Separate current-observation references and independently replay all decisions from signed point ledgers. No field latency or accuracy recommendation; local override/fallback/combined error remain later. Producer and registered publication runtime unverified at preparation.
