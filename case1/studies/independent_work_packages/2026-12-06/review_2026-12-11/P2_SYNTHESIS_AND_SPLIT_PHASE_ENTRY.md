# P2.3 N14 and P2.4a split-phase entry | 11 December 2026
N14 pipeline3186954233 passed 2/2; publication501c58a6. 56 selected hours x25 scenarios x2 modes =2800 converged points +3 tap fixtures, no LP. Baseline max delta7.1054e-15, 4/4 manifest SHA/size metadata match. Read 2800 unique points, recomputed max PCC residual2.3039514e-5 kW; not independently byte-rehashed or independent physical solver.
N14 max OAT matched minimum voltage shifts MV .0313308600, tap .0267091678, Z .0042552367, R .0044440704 pu. Signed/off min .8946628/.8852397, max house1.0549230/1.0531951, all-LV max1.0554081/1.0537133, peak trafo53.3674/74.7895%, no thermal/export violations, house<.90 17/38. Exact household combined exceedances389/388, 20 rescues/21 new; original all-LV flags420/405,20 rescues/35 new. 14/25 vs9/25 scenarios all selected hours pass all-LV. Min voltage improves1225, unchanged175, worsens0 (tol1e-8).
Three-model synthesis (selected times differ; no annual probability or architecture ranking):
| Metric | N12 | C1b | N14 |
|---|---:|---:|---:|
| Sample hours |57|50|56|
| Points |2850|2500|2800|
| Signed min household V |.879681|.896074|.894663|
| Signed max household V |1.067508|1.092378|1.054923|
| Off min household V |.843569|.885499|.885240|
| Off max household V |1.051314|1.053687|1.053195|
| Signed peak trafo % |104.173|80.736|53.367|
| Off peak trafo % |136.209|87.515|74.790|
| Signed household <.90 observations |46|5|17|
| Off household <.90 observations |121|25|38|
| MV max matched change pu |.031718|.031266|.031331|
| Tap max matched change pu |.027017|.026657|.026709|
| Z max matched change pu |.007821|.005496|.004255|
| R max matched change pu |.004582|.003350|.004444|
Total8150 operating points+9 fixtures, all converged, zero LP. Source and tap dominate all three; R and Z relative ordering differs for N14. Fixed dispatch does not guarantee voltage limits even with ample transformer headroom. Do not select a tap based on hypothetical simultaneous extremes; source measurements and actual settings required. 0.90–1.10 household reference only, no regulatory frequency claim.

## P2.4a independent conductor-domain synthetic fixture
EPRI OpenDSS technical notes: https://opendss.epri.com/ModelingSingle-phaseCenter-tappe.html and https://opendss.epri.com/ModelingMulti-WindingTransformer.html establish need for explicit three-winding centre-tap representation for mixed 120/240 V loads. Existing run_epm_validation.py uses balanced three-phase equivalent sqrt(3)*.240 kV LV and root factor3, not actual split phase. epm_topology.py returns Rloop=2*r and illustrative X=.160 ohm/km. Fixture uses reviewer 40 m AAC4 example, Rloop=.132 ohm Xloop=.0064 ohm. For this test only split both equally across three identical independent conductors (no mutual or earth paths), not a claim about actual neutral or impedance matrix. Ideal source +120/0/-120 V; no transformer leakage or grounding network yet. Constant PQ loads at L1-N,N-L2,L1-L2; generator negative P at L1-L2 in one synthetic case. Explicit complex branch currents, KCL/KVL and complex power closure. High-voltage analytical two-wire root and balanced reduction cross-checks. Leg swap symmetry. No site connection assignments. JS function executed directly in tool isolate and same function source preserved as .mjs (standalone Node entry not executed separately). 12 fixtures, 9 analytical checks; max analytic error 5.684341886080802e-14 V, power balance 9.875110217717252e-13 VA, KCL 2.220446049250313e-16 A. Results in CSV/JSON; no new pandapower AC or LP. This is a limited independent circuit formulation, not an OpenDSS cross-validation or a feeder model.
Next: explicit radial multi-node L1/N/L2 service model, qualified 3-winding leakage matrix and actual conductor impedance matrix or explicit hypothetical bounds. Use OpenDSS separate engine reference cases (120-only, balanced 120V, 240-only, mixed loads, injection); require polarity, neutral current, winding currents and losses parity. Field service voltages, leg allocation, neutral material/size, conductor spacing, grounding and transformer half-winding leakage unavailable. Do not assume values as actual. Propose deterministic service mix bounds and neutral impedance cases for owner review before applying to site. No WP4 permutations or automatic additional balanced sweeps. P3 tariff repricing remains separate. No Part2 research review present; course review separate.
