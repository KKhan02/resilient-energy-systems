# SEEDExchange | Community energy research in San Rafael

Shared solar PV, battery storage and low-voltage network feasibility for El Arenal, San Rafael, Antioquia, Colombia.

**Scientific freeze released by the owner on 30 November 2026.** The bounded consolidation passed 13/13 technical gates. See [release and historical freeze policy](REPOSITORY_CONSOLIDATION_FREEZE.md) and [current handover](PROJECT_HANDOVER_LIVE.md). Existing scientific evidence remains preserved; annual production routes require qualification.

## Start here

| Purpose | Read or open |
|---|---|
| Understand the research question and boundaries | [Approved research scope](case1/RESEARCH_SCOPE_APPROVED_2026-11-07.md) |
| Understand PyPSA, pandapower and their integration | [Model and source navigation](case1/MODEL_ENTRY_POINTS.md), [three teaching notebooks](case1/teaching/README.md) |
| Locate the consolidated model | [Shared numerical core](case1/core/README.md), [bounded integrated replay](case1/workflows/integrated_replay.py) |
| Explain the research results to the group | [Professor walkthrough](case1/professor_walkthrough/README.md), [figure index](case1/professor_walkthrough/FIGURE_INDEX.csv) |
| Continue current research | [Canonical rolling handover](PROJECT_HANDOVER_LIVE.md) |
| Review the consolidation work | [Organization plan](case1/repository_audits/consolidation_2026-11-29/ORGANIZATION_PLAN.md), [authenticated inventory](case1/repository_audits/consolidation_2026-11-29/REPOSITORY_AUDIT.zip) |

The active research branch is `sync/seedexchange-local-2026-11-17`. The protected execution branch is for approved runner jobs; do not merge its execution configuration into the research branch. Scientific work has resumed within the approved scope and execution gates. Do not rerun historical investment sweeps.

## Scientific framework

- **Study A:** Existing EPM GIS distribution networks and alternative provisional household assignments. Annual energy schedules, AC validation, uncertainty, control and battery investigations.
- **Study B:** Proposed community LV systems for 5–15 homes. STAR versus branched MST, transformer/conductor scenarios, matched hardware, inverter siting and P/Q feasibility. The latest annual N5 campaign was canceled under the freeze; its authenticated input archive is retained.
- **Study C:** Site A central installation and connection alternatives. Subsequent research, not a completed annual study.
- **Across all studies:** Energy economics, battery utilization, curtailment, technically feasible operation and later architecture comparisons.

The PyPSA model optimizes energy-system sizing and hourly dispatch. The pandapower model independently checks voltages, thermal loading and losses on a balanced-equivalent AC network. Neither model certifies actual service wiring, phase imbalance or regulatory approval.

## Repository navigation (current, not proposed)

| Area | Role |
|---|---|
| [case1/data](case1/data/) | Original and historical model inputs |
| [case1/studies](case1/studies/) | Scientific source, experiments, evidence and tests |
| [case1/professor_walkthrough](case1/professor_walkthrough/) | Research narrative and curated figures |
| [case1/repository_audits](case1/repository_audits/) | Repository and provenance qualification |
| [case1/research_archive](case1/research_archive/) | Preserved historical packages and figures |
| [case1/legacy](case1/legacy/) | Original historical code and notebooks |
| [case1/README.md](case1/README.md) | Historical v3 model documentation |

The root-level Study A packages and ZIPs remain under dependency review. Do not infer that they are obsolete or safe to move simply from their names. The consolidation target structure is a proposal, not a description of currently existing core or workflow packages.

## Historical root README

The original 7 November transfer-package README has been preserved byte-for-byte at [README_2026-11-07.md](case1/research_archive/root_upload_notes/README_2026-11-07.md). Its commands and permissions describe that historical snapshot, not the current workflow.

## Current consolidation navigation (30 November 2026)

See the [repository navigation and retention decisions](case1/REPOSITORY_NAVIGATION.md) for the promoted production planner, bounded execution adapter, current dependency ledger and explicit dynamic-path holds. The earlier organization proposal remains historical context; these current paths are authoritative. The owner release policy now permits scientific research within scope and after relevant execution gates.
