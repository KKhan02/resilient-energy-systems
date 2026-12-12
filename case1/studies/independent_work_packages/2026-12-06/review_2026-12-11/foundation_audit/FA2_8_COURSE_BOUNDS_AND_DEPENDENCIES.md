# FA2.8 | Course PV-only source bounds and dependency handoff
12 December 2026. Research parent ff337174b24e530c08475fbead29a05561423251; separate course audit commit 0603a29c4d56e9ad01c608090c5b168a98e73833. [Full course source and witnesses](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/0603a29c4d56e9ad01c608090c5b168a98e73833/course_project/results/course_fa2_8_pv_only_bounds_2026-12-12/README.md). All nine CR03a B0 cases reconstructed: 78840 case-hours, 45/45 scalar parity, 32/32 legacy violation hours at zero GHI. A0_106039 (27), A1_106039 (3), A1_113699 (2) remain infeasible under original aggregate constraints with either PV resource. Distinct from the 20 research investment infeasibilities. Six other B0 cases have no zero-GHI failure witness, not a corrected pass. No new AC/LP. Course and research holds continue.

## First dependency triage (family-level, not exhaustive)
| Family | Parent input evidence | Required reassessment |
|---|---|---|
| Research investment | FA2.7 all 6840 keys | 6767 positive PV optima exposed; 53 zero-PV controls and 20 PV-only invariant infeasibilities retain historical constraints; re-evaluate competing candidates for corrected ranking |
| A | FA2.6 22 signed energy parents, Study A handover | replay corrected resource and whole-house terminal electrical contract; load-only cases skip PV correction, not electrical correction |
| B | FA2.6 normalized PV source; B1 geometry independent; 21 selected annual trajectories | preserve geometry; re-evaluate affected dispatch/AC, conductor and winding; do not extend arbitrary cohort sweep |
| C | FA2.6 four C1a/four C1b PV parents | matched corrected Site A cases; recover C1a.6 raw separately; C2 remains conditional |
| ARCH | ARCH01 parent matches frozen PV; ARCH02–05 descendants | matched fixed hardware before re-optimization; reserve, conditional ENS, losses/cost descendants |
| WP2 | causal reserve and retention descendants of legacy schedules and oracle | refresh dispatch, AC-loss-sensitive economics, SOC/ENS; pure accounting methodology retained, actual tariff still open |
| WP4 | prior balanced network oracle and controller observations | block further bias/feedback tuning until physical uncertainty contract; no reuse of old AC states as corrected oracle |
| Course | CR03a 33 stored plus 3 failures; CR03b 8 additional cases; CR08B 100 and CR08D 40 stored trajectories | course-specific electrical/device qualification, energy screens, corrected causal replay, downstream outage/economics/figures; CR03a three PV-only invariant failures retained but final electrical result open |

These counts describe distinct evidence populations, not additive unique tasks. The handover-level graph is a starting index, not complete per-file dependency certification or a replay authorization. Preserve all archives and geometric/measurement provenance. Next close explicit primitive impedance/terminal, source/tap, 3 kVA winding candidate and hardware gates; build case-keyed FA3 dependency register using actual manifests, then qualify fixtures after authorization. No broad repeat of legacy simulations.
