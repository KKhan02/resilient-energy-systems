# SEEDExchange | Live research handover
Updated 4 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B selected numerical work qualified and consolidated; B4.9–B4.11 independently qualified 183,960 annual AC records across 21 configurations. B4.11 pipeline [3147962440](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3147962440) passed all 5 jobs on 3 Dec, 12:37 CET. Four crossed MST cases, 35,040 converged hours, zero new LP. Native/cross results in STUDY_B. Six earlier audit tables permanently preserved with exact original SHA matches at 2bc5c46b. **All four original B411 annual ZIPs permanently preserved and SHA/size verified (4,752,852 bytes). Independent qualification PASS: [pipeline 3149006214](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3149006214), job 18613749693. Original audit ZIP and receipt preserved at 557024ae; exact SHA/size readback.** Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. [102 active figures](case1/professor_walkthrough/README.md). Stage29 figures98–102 qualified and visually/hash verified; 15 SHA/10 CRC. No more ARCH03 solves.
2. [Selected Study B conclusions](case1/professor_walkthrough/STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md) committed; no more routine B simulations. Preserve conditional field/economic limitations.
3. ARCH02 qualified70,080 rows,288 regressions, c568d130; severe MST K rescues34,81 remain; reference K rescues2; STAR K increases losses94.623kWh. ARCH03a–f independent audits PASS, final 2 new H25 undervoltage, 93 targets pass, 97.5% fewer vs K; [conclusions](case1/professor_walkthrough/ARCH03_SELECTED_CONCLUSIONS_2026-12-04.md). Final audit b5af235b. ARCH03 closed. [ARCH04 cost gate](case1/studies/architecture_comparison/ARCH04_COST_EVIDENCE_AND_BREAK_EVEN_GATE_2026-12-04.md): incremental prices open. ARCH04a independently qualified26,211 events/8737 starts/204 replays, mean ENS12.985→12.966kWh, same1105 full events; audit ada641fe. [ARCH04b pipeline3155025243](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3155025243) pending: matched WP1 causal20/40/60% reserve and conditional24h adequacy, zero AC/LP. WP2 workbook review complete, [regulatory gate](case1/studies/architecture_comparison/team_evidence/wp2_2026-12-04/WP2_REGULATORY_REVIEW_2026-12-04.md); no tariff adoption.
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
