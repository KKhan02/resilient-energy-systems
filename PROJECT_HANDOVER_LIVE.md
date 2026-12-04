# SEEDExchange | Live research handover
Updated 4 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B selected numerical work qualified and consolidated; B4.9–B4.11 independently qualified 183,960 annual AC records across 21 configurations. B4.11 pipeline [3147962440](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3147962440) passed all 5 jobs on 3 Dec, 12:37 CET. Four crossed MST cases, 35,040 converged hours, zero new LP. Native/cross results in STUDY_B. Six earlier audit tables permanently preserved with exact original SHA matches at 2bc5c46b. **All four original B411 annual ZIPs permanently preserved and SHA/size verified (4,752,852 bytes). Independent qualification PASS: [pipeline 3149006214](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3149006214), job 18613749693. Original audit ZIP and receipt preserved at 557024ae; exact SHA/size readback.** Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. Figures 85–92 publication complete. Original pipeline3149082219, revised pipeline3149157199 success; 33/33 file hashes and 22 member CRC checks, visual review passed. [92 active figures](case1/professor_walkthrough/README.md). No more figure reruns.
2. [Selected Study B conclusions](case1/professor_walkthrough/STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md) committed; no more routine B simulations. Preserve conditional field/economic limitations.
3. ARCH02 all eight annual cases success after one fetch-only retry18636262481; 70,080 converged, 0 LP, 288 embedded regressions. All original ZIPs hash verified d45b6930. [Evidence-only pipeline3151848444](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3151848444): independent annual audit, C1 original artifact recovery, Shehan QGIS ZIP inventory; no new AC/LP. Recover verified outputs. C1 source job18413077541 artifact exists until Feb25 2027; recovery authorization not proven. [WP3 solar review](case1/studies/architecture_comparison/team_evidence/wp3_2026-12-03/WP3_SOLAR_RESOURCE_REVIEW_2026-12-04.md), main91765f5c, 87648 rows, 2022 weakest; DC/AC and DHI>GHI gate. Retain frozen source. [Prior WP3 route/cohort review](case1/studies/architecture_comparison/team_evidence/wp3_2026-12-03/WP3_KML_REVIEW_2026-12-03.md). C1a direct vs C1b proposed extension; C2 conditional.

## Topic navigation
- [Scope and standing rulings](case1/handover/SCOPE_AND_RULINGS.md) (mandatory).
- [Study A](case1/handover/STUDY_A.md) existing EPM cohorts.
- [Study B](case1/handover/STUDY_B.md) proposed LV groups, current B411.
- [Study C](case1/handover/STUDY_C.md) Site A.
- [Architecture](case1/handover/ARCHITECTURE.md) centralized, shared multi-home clusters, hybrid.
- [Execution protocol](case1/handover/EXECUTION_PROTOCOL.md) runner, validation, publication, software consolidation.
- [Team integration](case1/handover/TEAM_INTEGRATION.md) work packages and review gates.
- [Historical archive index](case1/handover/archive/2026-12-03/INDEX.md), [manifest](case1/handover/archive/2026-12-03/MANIFEST.json). All 27 chunks individually compared exactly to the original 617,902-character handover at 505042eee3e1e4657b9d2fd7e85802edb56efe8e. Original remains accessible by immutable commit. Archived pending statuses and earlier rulings may be superseded.

Keep entry concise (target <5,000 characters), topic files focused (target <20,000 characters). Move older detailed checkpoints to dated topic archives as necessary, preserving exact evidence and links. No history deletion. Latest review: re-read WP1 Andrés review; no separate new review attachment located in current file search. No new engineering choices; limit B expansion after publication. No blanket full-history read. If a detail is missing, follow the linked source or indexed historical segment.
