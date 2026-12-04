# SEEDExchange | Live research handover
Updated 4 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B selected numerical work qualified and consolidated; B4.9–B4.11 independently qualified 183,960 annual AC records across 21 configurations. B4.11 pipeline [3147962440](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3147962440) passed all 5 jobs on 3 Dec, 12:37 CET. Four crossed MST cases, 35,040 converged hours, zero new LP. Native/cross results in STUDY_B. Six earlier audit tables permanently preserved with exact original SHA matches at 2bc5c46b. **All four original B411 annual ZIPs permanently preserved and SHA/size verified (4,752,852 bytes). Independent qualification PASS: [pipeline 3149006214](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3149006214), job 18613749693. Original audit ZIP and receipt preserved at 557024ae; exact SHA/size readback.** Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. [97 active figures](case1/professor_walkthrough/README.md). Stage28 figures93–97 published 49776059, 15/15 SHA and 10/10 CRC, visually reviewed; correction pipeline3153450867 success. No repeat.
2. [Selected Study B conclusions](case1/professor_walkthrough/STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md) committed; no more routine B simulations. Preserve conditional field/economic limitations.
3. ARCH02 independent audit PASS [job18636404327](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18636404327), 70,080 rows, 288 exact regressions, 8 originals/24 members. Audit ZIP/receipt preserved c568d130; [conclusions](case1/studies/architecture_comparison/outputs/arch02_2026-12-04/SELECTED_ANNUAL_CONCLUSIONS.md). Severe MST K rescues34, no new failures,81 remain; reference K rescues2; STAR K increases losses94.623kWh. No new AC/LP. [ARCH03 gate](case1/studies/architecture_comparison/ARCH03_ECONOMIC_DISPATCH_DECISION_GATE_2026-12-04.md): ARCH03a/b/c/d independent audits PASS. d:81 resolved/12 new undervoltage (85.2% net reduction), .97 hours794→810. ARCH03e optimal93 exact targets,182 changed P hours, energy KPIs unchanged; exact archives193cf321. [ARCH03f pipeline3154756900](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3154756900) pending: independent e audit then final bounded annual AC (8760h), zero LP; [method](case1/studies/architecture_comparison/ARCH03F_FINAL_ANNUAL_AC_METHOD_2026-12-04.md). No further automatic correction.
4. C1 recovery job18636404328 blocked HTTP404 using CI_JOB_TOKEN, no retry unchanged. User-authenticated [original artifact download](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18413077541/artifacts/download) needed; verify 3 original member hashes or discuss deterministic reconstruction. No new physical assumptions. C1a vs C1b remain separate.
5. WP3 detailed inspection PASS job18646078532; [review](case1/studies/architecture_comparison/team_evidence/wp3_2026-12-03/WP3_RSUN_DETAILED_QUALIFICATION_REVIEW_2026-12-04.md). Clear-sky ranking; all 1M raster cells reproduced max .000122 kWh/m2, four nearest connections proposed extensions. Fixed status filter; no new-only distance for106039. Site A and frozen data unchanged; exact roster/line/route/cost proof pending. Main still91765f5c.

## Topic navigation
- [Scope and standing rulings](case1/handover/SCOPE_AND_RULINGS.md) (mandatory).
- [Study A](case1/handover/STUDY_A.md) existing EPM cohorts.
- [Study B](case1/handover/STUDY_B.md) proposed LV groups, current B411.
- [Study C](case1/handover/STUDY_C.md) Site A.
- [Architecture](case1/handover/ARCHITECTURE.md) centralized, shared multi-home clusters, hybrid.
- [Execution protocol](case1/handover/EXECUTION_PROTOCOL.md) runner, validation, publication, software consolidation.
- [Team integration](case1/handover/TEAM_INTEGRATION.md) work packages and review gates.
- [Historical archive index](case1/handover/archive/2026-12-03/INDEX.md), [manifest](case1/handover/archive/2026-12-03/MANIFEST.json). All 27 chunks individually compared exactly to the original 617,902-character handover at 505042eee3e1e4657b9d2fd7e85802edb56efe8e. Original remains accessible by immutable commit. Archived pending statuses and earlier rulings may be superseded.

Keep root <5k and topics <20k characters where practical; archive old details without deleting history. Follow relevant linked evidence. No new engineering choices or routine B expansion.
