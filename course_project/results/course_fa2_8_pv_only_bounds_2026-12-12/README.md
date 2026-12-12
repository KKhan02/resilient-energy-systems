# FA2.8 | Course PV-only analytical bounds, 12 December 2026

Pinned course source 8693d5d9ed214a1bbc560133774026b2ded5888e. Read-only JavaScript reconstruction of all nine CR03a B0 cases, 78,840 case-hours. No AC, LP, source substitution, new equipment or release. Read the original annual_cr03a.py pv_only function and FA2.6 resource reproduction before interpreting.

45/45 scalar comparisons pass: annual demand, requested imports, requested peak PCC kVA, requested maximum import kW, exact violation count. Tolerances 1e-7 kWh and 1e-8 kW/kVA. All cohort identities and exact 8760 hourly timestamps match. The checks use direct GitLab source readback; not independently recomputed input SHA hashes in this turn.

At GHI=0, the corrected Erbs decomposition yields zero DNI/DHI and isotropic POA, hence zero PV, as does the historical series at every zero-GHI hour. Under the original no-battery case, Q=D*sqrt(1/.98^2-1), permitted import=sqrt(max(0,S^2-Q^2)); the deficit D minus permitted import is a necessary local active-power bound at unchanged Q. The original code uses S=100% nameplate, not the research sweep's 90%. Every one of the 32 old violations is a zero-GHI violation, so all three B0 infeasibilities survive the PV-only change. The other six B0 cases have no such witness; corrected full annual feasibility remains untested.

| Case | Original flags | Zero GHI flags | Peak kVA | Max local kW deficit | Sum local kWh deficit |
|---|---:|---:|---:|---:|---:|
| A0_106039_B0 | 27 | 27 | 5.888069002 | 0.909536749 | 7.449163373 |
| A1_106039_B0 | 3 | 3 | 5.435384663 | 0.445070564 | 0.620783293 |
| A1_113699_B0 | 2 | 2 | 3.106426204 | 0.108677710 | 0.181957311 |

These are not actual measured overloads, not an AC calculation, and not minimum battery capacity. Corrected electrical constraints, fixed legs, current limits, reactive support and demand assumptions may change the result. Revisit all cases under a released course contract, retain these PV-only controls. No course scope expansion.

[Full results](summary.json), [all 32 witnesses](witnesses.csv), [reproduction](audit.mjs). The exact audit function executed twice in JavaScript against the pinned source; the standalone Node wrapper is provided for local reproducibility but was not separately executed. Run from repository root with `node course_project/results/course_fa2_8_pv_only_bounds_2026-12-12/audit.mjs` to print the JSON. Source paths are embedded. Neither corrected daylight trajectory nor any solver was run in FA2.8.
