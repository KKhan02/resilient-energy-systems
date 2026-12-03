# C1 | Site A candidate connection geometry readback
3 December 2026. **Read-only calculation; not a new electrical connection or approved route.**
Source revision 786feb5e0fcc8dc328a4f41c90e3598fd0ed7096. Reopened approved 7 November scope, Site A digitized boundary, Study A compact GIS geometry and source-connection audit; calculated local tangent-plane closest point from user-specified Site A reference (6.248376671296207, -75.00932156861505) to each of six mapped LV segments tagged node931076 in case1/studies/SEEDExchange_StudyA_Walkthrough_Stage12_13_v1/source_geometry/epm_lv_segments_compact.csv. R6378137m, cosine latitude at Site A, projection clamped to segment. Distances are geometric point-to-segment, not measured cable route or polygon-edge distance.
 
| FID | Distance (m) | Closest position |
|---|---:|---|
| 47053144 | 191.851312 | endpoint, 6.24720464,-75.00805047 |
| 47053143 | 215.809572 | interior, 6.246923677913518,-75.00803047543182 |
| 47053118 | 218.630582 | endpoint |
| 47053100 | 246.434184 | endpoint |

Nearest FID matches approved scope. FID47053144 source chord from 6.24697688,-75.00796629 to 6.24720464,-75.00805047. Unclamped projection fraction7.329733932078362, hence endpoint not new interior tap. Existing authorized route-factor sensitivities give 191.851/249.407/306.962 m for a hypothetical separate new DER service branch; actual permissible route, connection/pole and conductor not established. Do not apply route factors to mapped LV segment lengths. No geometry change encoded.
 
Study A v4 run_02 gis_graph_preflight_cases.csv: A0 94022 10 houses and A1 8 houses, each six mapped lines 288.01m, hypothetical service sums1740.96/1281.3m respectively; graph preflight only. Source audit A1 H01 H02 H26 H27 H28 H29 H34 H35, A0 additionally H03 H06. Source H01/H02/H29 assignments provisional; H27/H28 attach to FID47053144 in this prior assumption, not field-verified. A1 eight-house selected annual Study A frontier 15184kWh demand, nine distinct hardware designs, 18 reference/severe case-years, independently reconciled trace results (A1_94022_ANNUAL_FRONTIER_AND_85398_GATE_2026-11-27.md). Current annual source cases differ from old seven-house snapshots. Use exact current A1 signed cohort and head-dispatch reference first, retain A0 as separate contrast. No direct comparison with N12 architecture roster.
 
Next confirm whether candidate endpoint actually remains a node in the exact current Study A graph, whether its source feature is retained/truncated, and what the existing graph source attachment constraints are. Preserve original graph and use candidate new Site A bus and separate branch only after review. Compare identical hardware and P/Q trajectory head vs new Site A placement before introducing new site-specific generation or investment. Review all-LV voltages including new DER bus, transformer thermal, feeder and new-service currents/losses, no-export, site access and conductor/protection/permission evidence. Study C2 conditional only; no northern transformer, no unapproved LV ties. No new AC or LP submitted in this C1 readback.
