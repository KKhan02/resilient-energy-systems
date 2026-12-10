# SEEDExchange | Live research handover
Updated 10 December 2026. Read scope, execution and active topic before proceeding. Update after substantive work with [ci skip]; no edits during publisher push.

## Research objective
Economical, electrically defensible shared grid-connected PV/BESS for El Arenal/San Rafael, 5–15 homes. Existing EPM territories (A), proposed LV groups (B), Site A integration (C), centralized/shared-cluster/hybrid comparison. Freeze released 30 November (13/13 gates). Research branch sync/seedexchange-local-2026-11-17; isolated protected execution ref execution/research-94022-stress-2026-11-26. Main91765f5c unchanged. No unapproved engineering/economic assumptions. Preserve field/installed-cost and conditional outage limitations.

## Active gates
- WP4.5c/5h and 4.6a.3–5 qualified; matched guarded nominal0 across 26280h, margin exposures212->90,129 reserve-safe actions. Earlier fixed .951 controller failed at SOC floor. Detailed [WP4 history](case1/handover/WP4_HARDWARE.md).
- WP4.6b.1 qualified negative robustness3178862857:35040h,1174 AC incl2 regressions,80943 replay calls zero differences; +bias62/26 hidden violations, -bias1/1. Independent raw SHA7/7 exact (12597685 B), +bias36 rescued/0 new/26 common. [Bias audit](case1/studies/independent_work_packages/2026-12-06/wp4_bias_m2/INDEPENDENT_BYTE_AND_SEVERITY_READBACK_2026-12-10.md).
- WP4.6b.2A negative robustness [3179182573](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3179182573): a38953fe,35040h,1535AC,81215 replay checks zero differences; 7/7 raw SHA (15628985 B),9/9 source metadata. Immediate both0; lag24/26 UV,2 additional stale-priority failures. [Qualification](case1/studies/independent_work_packages/2026-12-06/wp4_actuation_delay_m2/QUALIFICATION.md).
- WP4.6b.2B [3180142361](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3180142361) qualified negative robustness: 3b3745ad,35040h,2391AC,80565 independent queries zero discrepancies,8/8 output+10/10 source raw SHA exact. Stale both27 hidden UV,27 common, deficit .079316/.075282 pu h. [Qualification](case1/studies/independent_work_packages/2026-12-06/wp4_observation_delay_m2/QUALIFICATION.md).
- WP4.6b.3 [local override](case1/studies/independent_work_packages/2026-12-06/wp4_local_override_m2/README.md): 104/104 retrospective feasible witnesses across separate delay parents, not annual recoverability. Four matched disabled parent parity then fresh local mandatory-support override. Prepared, runtime pending.
- WP4.4/5a Python reproduction pending; WP4.5b pair detects197/197 mandatory points. M2 WP4.5c qualified3174055987,26280 rows/171423 requests. [WP4 hardware](case1/handover/WP4_HARDWARE.md). [Daylight preflight](case1/studies/independent_work_packages/2026-12-06/wp4_daylight_control_preflight/README.md).
- WP2.5c R20/R40/R60 M2 comparison independently qualified pipeline3171450930: 52560 rows,99706 policy requests zero discrepancies; failures55/1/0 across B5/6/7; B6 R40 lowest historical cost nominal pass; field/price/robust-margin gates open. R40 matched M1/M2/M3 78840 rows,3 violations in B5 only, B6/B7 6/6 nominal pass. No automatic R60 extension. [WP2 finance](case1/handover/WP2_FINANCE.md).
- A selected comparisons complete; field validation and infrastructure economics open. B4.9–B4.11 independently qualified183960 annual records across21 configurations. ARCH02–05 selected comparisons qualified, ARCH05 closed. C1b.8 selected 8/8 annual trajectories pass (8760 closure, 8758+2 exact witness rows), C1a.6 full raw remains open, installed cost and field validation open; C2 conditional only. 115 active figures. Independent WP1–4 authorized, separate from team. Cross-source weather 78888 hours, 27/3281 seven-day windows jointly low, adverse common window28May–3Jun2020. No new prices or physical assumptions.

- Owner 9 Dec: earthing adequacy/remediation is extended research only; course excludes separate household remediation and fault/earthing modelling. [WP4 earthing extension](case1/studies/independent_work_packages/2026-12-06/wp4_earthing_remediation_scope_2026-12-09.md), planned evidence-first, no new model assumptions/runs. Full household demand; no critical-load split.

## Read next
- [Scope and standing rulings](case1/handover/SCOPE_AND_RULINGS.md) mandatory.
- [Execution and evidence protocol](case1/handover/EXECUTION_PROTOCOL.md) mandatory before runs.
- [Study A](case1/handover/STUDY_A.md) | [Study B](case1/handover/STUDY_B.md) | [Study C](case1/handover/STUDY_C.md)
- [Architecture](case1/handover/ARCHITECTURE.md) | [Team integration](case1/handover/TEAM_INTEGRATION.md)
- [Independent WP checkpoint](case1/studies/independent_work_packages/2026-12-06/README.md) | [WP2](case1/handover/WP2_FINANCE.md) | [WP4](case1/handover/WP4_HARDWARE.md)
- [115 figures and walkthrough](case1/professor_walkthrough/README.md)
- [Dated archive](case1/handover/archive/2026-12-09/INDEX.md) | [10 Dec WP4 history](case1/handover/archive/2026-12-10/WP4_HARDWARE_2026-12-10.md) | [Older archive](case1/handover/archive/2026-12-03/INDEX.md). Current active gate supersedes historical status.
