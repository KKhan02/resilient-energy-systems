# SEEDExchange | Live research handover
Updated 4 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B selected numerical work qualified and consolidated; B4.9–B4.11 independently qualified 183,960 annual AC records across 21 configurations. B4.11 pipeline [3147962440](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3147962440) passed all 5 jobs on 3 Dec, 12:37 CET. Four crossed MST cases, 35,040 converged hours, zero new LP. Native/cross results in STUDY_B. Six earlier audit tables permanently preserved with exact original SHA matches at 2bc5c46b. **All four original B411 annual ZIPs permanently preserved and SHA/size verified (4,752,852 bytes). Independent qualification PASS: [pipeline 3149006214](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3149006214), job 18613749693. Original audit ZIP and receipt preserved at 557024ae; exact SHA/size readback.** Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. Figures 85–92 publication complete. Original pipeline3149082219, revised pipeline3149157199 success; 33/33 file hashes and 22 member CRC checks, visual review passed. [92 active figures](case1/professor_walkthrough/README.md). No more figure reruns.
2. [Selected Study B conclusions](case1/professor_walkthrough/STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md) committed; no more routine B simulations. Preserve conditional field/economic limitations.
3. ARCH02 independent audit PASS [job18636404327](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18636404327), 70,080 rows, 288 exact regressions, 8 originals/24 members. Preserve audit archive and trace receipt; [conclusions](case1/studies/architecture_comparison/outputs/arch02_2026-12-04/SELECTED_ANNUAL_CONCLUSIONS.md). Severe MST K rescues34, no new failures,81 remain; reference K rescues2; STAR K increases losses94.623kWh. No new AC/LP. Stage28 figures93–97 + WP3 read-only qualification [pipeline3153188621](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3153188621) running; [ARCH03 economic/dispatch gate](case1/studies/architecture_comparison/ARCH03_ECONOMIC_DISPATCH_DECISION_GATE_2026-12-04.md) prepared.
4. C1 recovery job18636404328 blocked HTTP404 using CI_JOB_TOKEN, no retry unchanged. User-authenticated [original artifact download](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18413077541/artifacts/download) needed; verify 3 original member hashes or discuss deterministic reconstruction. No new physical assumptions. C1a vs C1b remain separate.
5. WP3 QGIS inventory PASS job18636404329; [review](case1/studies/architecture_comparison/team_evidence/wp3_2026-12-03/WP3_RSUN_INVENTORY_REVIEW_2026-12-04.md). 52 members CRC, new 94022 site differs from Site A; no raster validation, route approval or executable content run. Keep frozen NASA/demand/cohorts. Detailed inspection submitted in same pipeline. Main still91765f5c. No new review attachment found; existing WP1 review reread.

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
