# P2.2 C1b physical uncertainty findings | 11 December 2026
Pipeline3186888864 passed 2/2; publication b80328b0. 50 selected timestamps x25 scenarios x2 modes =2500 converged points +3 tap fixtures, 0 LP. Exact producer baseline regression delta0. All four file SHA/size metadata match publication manifest; direct point readback 2500 unique records, recomputed PCC residual max2.021053e-5 kW. No separate byte rehash or independent solver.
Maximum matched OAT minimum household voltage changes: source .0312660864, tap .0266573925, impedance .0054955609, line R .0033504127 pu. Same ranking as N12.
| Metric | Signed P/Q | DER off (same spur) |
|---|---:|---:|
| Base min house V | .961386 | .953099 |
| Base max house V | 1.031347 | .996030 |
| Across all sampled scenarios min house V | .896074 | .885499 |
| Across all sampled scenarios max house V | 1.092378 | 1.053687 |
| Across all sampled scenarios max all-LV V | 1.112736 | 1.054162 |
| Peak transformer % | 80.736 | 87.515 |
| Peak line % | 9.344 | 10.129 |
| Household V<.90 | 5 | 25 |
| All-LV V>1.10 | 26 | 0 |
| Household exact combined screen exceedances | 379 | 339 |
| All-LV combined screen exceedances (original solver flags) | 449 | 347 |
| Scenarios all sampled hours pass household exact screen | 12 | 9 |
| Scenarios all sampled hours pass all-LV original screen | 7 | 9 |
No household voltage >1.10, no transformer/line thermal exceedance or reverse export. 1250 matched pairs: min household voltage improved775, unchanged475 (tol1e-8), worse0. Exact household screen 49 rescues,89 new; original all-LV flags40 rescues,142 new. Thus PV/BESS lowers undervoltage and transformer loading but increases upper-voltage exposure; internal LV nodes are not household supply measurement points. Do not equate modeled internal node above1.10 with regulatory customer noncompliance. Counts are scenario-hour observations, not probabilities or annual counts. Nominal base pass does not imply robustness. Prior WP4 freeze remains.
## P2.3 method
Use qualified N14 B411 D5/T10 severe MST with unchanged D5 dispatch, 10kVA electrical transformer, head placement, PF.95, route1.6, AAC1/0, Q0. Original annual all8760 pass, min .959521, peak transformer51.275%. This choice tests whether prior apparent thermal reinforcement success survives source and tap uncertainty; 5kVA archived reference retained, not a second new matrix. Parent archive SHA 6b95b7d964854679fe46a9300d184b661100caf157061f83d9a6cca3674d121f. Same 25 variants and 2 modes, six extrema/month starts, <=74 hours, <=3703 AC including tap fixtures, zero LP. Preserve original graph, frozen load/dispatch, exact baseline regression and tap ratio fixture. C1b/N12 differ in topology, cohort and ratings; compare sensitivity direction, not architecture dominance. After N14 compare all three and plan explicit split-phase representation; no broad additional parameter permutations. No new field assumption. No Part2 research review present in context/master inventory as of this turn; separate course review remains separate.
