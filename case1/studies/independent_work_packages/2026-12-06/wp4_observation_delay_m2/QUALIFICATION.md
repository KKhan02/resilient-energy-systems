# WP4.6b.2B | Independent observation-age qualification
10 December 2026. Pipeline 3180142361 PASS 2/2 (950 s), publication 3b3745adeefb76464027fe5924f5e415c6588f79. Source a1d77813, execution 142df5e2. **Qualified negative robustness** under the specified synthetic stale-network-state estimator, not a practical meter-only implementation.

## Independent qualification
- Recomputed ASCII raw SHA256 with independent JS implementation (standard abc vector): 8/8 signed output members, 19,512,818 bytes, and all 10 pinned source files, 15,680,687 bytes, exact digest and length. Producer receipt 2391 AC incl 2 regressions + 16 domain diagnostics + 2373 novel production points; 161126 requests incl cyclic initialization, 0 LP. Zero-age signed parity passed producer gate. All 16 domain diagnostics converged. At Jan26 18h, prior-state 3.561524 kW query with stale 2.185104 kW load predicts Vmin .986479 and hypothetical grid export 1.318184 kW, versus current-state Vmin .967617 and positive grid import .094726 kW. No physical export authorized.
- Independently replayed all 35040 final annual rows and 80565 policy/current-outcome queries (20019/20422/19986/20138), 0 missing points, 0 decision, observation-clock/provenance, SOC continuity, checked physical constraint or estimator query-count discrepancies. No interpolation: timestamp/P lookup tolerance 1e-8 kW on serialized records. Independent policy calculation max use error 1.543e-11 kWh, voltage error 5e-13 pu, cyclic SOC residual 2.538e-11 kWh. All 17 stale and 48 immediate optional guarded actions preserve 40% reserve; current physical Q and export zero in all rows. Import, losses, spill, stored throughput independently sum to published values. Historical annual cost runner-reported, not independently recomputed lifecycle cost. Native independent AC recalculation not performed.
- Original and guarded stale: 4353 aged nighttime hours each; 609 queries across 609 hours above stale demand, 600 final commands above stale demand, but physical actual demand cap always respected. Prior-state query provenance and year boundary preserved. Actual command age zero. Current sensor misses zero.

| Case | UV hours | Min V | Deficit pu h | Longest in-year run h | Hidden UV | False voltage alarms | Annual historical USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| NOMINAL_REF |0|.950000811725|0|0|0|0|4676.155640|
| GUARDED_REF |0|.950001194471|0|0|0|0|4676.011454|
| NOMINAL_STALE |27|.942991290064|.079316123981|3|27|3|4669.565099|
| GUARDED_STALE |27|.942991290064|.075282386775|3|27|3|4669.374211|

All 27 stale UV timestamps common; six voltages differ, severity reduction 5.09%, no rescued or added failure times. All 27 in each case start above physical 20% floor. Original causes 15 DIRECT_OR_RESERVE,9 MANDATORY_SUPPORT,3 ABOVE_RESERVE. Actual physical SOC may reach .2 at other times. 38 night margin exposures each, hidden at .951 24/29. Lower cost does not rescue infeasibility.

## Local override witness screen (separate retrospective)
[104 row witness evidence](../wp4_local_override_m2/retrospective_witnesses.csv), both actuation and observation delay, fixed parent-hour start SOC, minimum archived feasible sampled P >= applied P within current physical discharge upper limit, original voltage and thermal bounds, no interpolation. All 104 failed case-hours have a feasible witnessed command and current PCC/H01/H06 minimum detects all. Not minimum global P, not chronological correction or annual recoverability. Multiple policies overlap in calendar time; not 104 distinct physical hours. See next design.
