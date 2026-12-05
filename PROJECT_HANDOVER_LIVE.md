# SEEDExchange | Live research handover
Updated 5 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B selected numerical work qualified and consolidated: B4.9–B4.11 independently qualified 183,960 annual AC records across 21 configurations. B411 original annual ZIPs and audit exact, 557024ae; see STUDY_B for complete source and pipeline navigation. Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. [111 active figures](case1/professor_walkthrough/README.md). Stage31 figures108–111 qualified and visually/hash verified; 12 SHA/8 CRC. ARCH05 closed. No more routine ARCH03–05 or fixed reserve solves.
2. [Selected Study B conclusions](case1/professor_walkthrough/STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md) committed; no more routine B simulations. Preserve conditional field/economic limitations.
3. ARCH02 qualified70080 rows/288 regressions. ARCH03 closed audit b5af235b, final93 targets pass/2 new H25 undervoltage. ARCH04a–d qualified; fixed reserve comparison closed, [selected conclusions](case1/professor_walkthrough/ARCH04_SELECTED_CONCLUSIONS_2026-12-04.md), [cost gate](case1/studies/architecture_comparison/ARCH04_COST_EVIDENCE_AND_BREAK_EVEN_GATE_2026-12-04.md). ARCH05b qualified, 128 starts/1024 windows, figures108–111 published. [Vulnerability register](case1/studies/architecture_comparison/INTEGRATED_VULNERABILITY_EVIDENCE_REGISTER_2026-12-04.md) v2. Detailed metrics retained in ARCHITECTURE and [previous handover](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/8636cff0/PROJECT_HANDOVER_LIVE.md). C1 and installed economics priority. WP2 [regulatory gate](case1/studies/architecture_comparison/team_evidence/wp2_2026-12-04/WP2_REGULATORY_REVIEW_2026-12-04.md); no tariff adoption.
4. C1 Site A→94022: original source0baacd6e, C1.2 qualified5a35f786, C1a.1 qualified1e6bc16d, C1a.2 qualified6319ad1a. C1a.3 14 annual trajectories/122640 converged,10 pass, 893 failures (883 night/10 day), raw archive718b385 and independent audit closed. C1a.4 qualified fad401d2: 230 probes,10/10 daytime rescued by both controllers, loss3.012675→1.912800 kWh and |Q|18.79629→4.2 kvarh. C1a.5 [pipeline3157669855](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3157669855) PASS two jobs; 24015 reported converged probes,883/883 feasible sampled events,46 zero-output infeasible, no unresolved sampled brackets. [Compact audit](case1/studies/architecture_comparison/outputs/c1a_night_p_region_2026-12-05/compact_audit.json) 40026aed verified 45 chunks/8 CRC/6 signed members/883 event+component keys. [Raw gate](case1/studies/architecture_comparison/outputs/c1a_night_p_region_2026-12-05/README.md) audit script8d3cfba9; owner-authenticated originals needed (jobs18677784588/589), zero new AC/LP. Full raw audit/publication before C1a.6. No continuous interval or annual claim. C1b distinct. Review attachment unavailable. See STUDY_C.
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
