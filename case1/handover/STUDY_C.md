# Study C | Site A integration index
Updated 6 December 2026. Read [scope](SCOPE_AND_RULINGS.md) and [execution](EXECUTION_PROTOCOL.md).

C1a and C1b compare Site A connection to existing 94022 for eight A1 homes H01 H02 H26 H27 H28 H29 H34 H35, 15184 kWh frozen 2025 load. C1a uses direct proposed DER spur, C1b uses proposed H01/H02 extension replacement and U1 spur. C2 new supply only if justified. No northern 25 kVA, new physical assumptions, actual route or tariff claims.

- [C1a history and open raw gate](STUDY_C_C1A.md): 14 original annual trajectories, ten passes; AAC1/0 and AAC2 passing alternatives; C1a.6 chronological corrections introduce new failures, full originals still pending.
- [C1b history](STUDY_C_C1B.md): signed graph, nominal/stress samples, selected annual. Pipeline3160388033 PASS 3/3, original publication10afcace, 70080 converged/70078 pass, seven of eight trajectories pass. All load-only pass. Two nighttime U1 highs PF98_L10 R1.6.
- [Annual readback](../studies/architecture_comparison/outputs/c1b_selected_annual_2026-12-06/pipeline_3160388033/C1B_ANNUAL_INDEPENDENT_READBACK.md).
- [C1b.7 diagnostic](STUDY_C_C1B7.md): [pipeline3160529907](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160529907) PASS; 58/58 converged, two feasible witnesses, no dispatch change.

Next: [C1b.8 minimal-change chronological closure](STUDY_C_C1B8.md) [pipeline3160554848](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160554848) PASS; 8760/8760, exact 8758+2 rows, zero new AC/LP. [Final comparison and cost gate](../studies/architecture_comparison/c1_selected_cost_gate_2026-12-06/README.md). Selected C1b numerical campaign closed; next figures and installed evidence. Installed costs, field evidence and earlier C1a.6 raw recovery open. No routine annual reruns or automatic C2 expansion.
Original full pre-split document preserved at [33c288de](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/33c288de/case1/handover/STUDY_C.md).

6 Dec: [Stage32 walkthrough](../professor_walkthrough/32_StudyC_SiteA_Integration/README.md) and four Python figure specifications 112–115 prepared, source-pinned matched comparison/route ledger/change ledger/summary. Generation, exact publication and independent visual review pending. Active index remains111. Zero new AC/LP; no new engineering assumptions.

6 Dec: Stage32 pipeline3160595258 PASS2/2; publication fa0ca7e4, 9/9 file SHA/size metadata match. Four PNGs inspected: 114/115 visually pass; 112/113 legend overlaps plotted data, preserve original, layout-only repair pending. Index stays111 until review. Independent WP4 C1 8760 device screening finds candidate split-phase SUN8K published 10.4kW PV max vs11.745kWp array; one generated hour above10.4 and one charge hour above worst-voltage190A*44.8V. Candidate not adopted; signed model unchanged. See [independent WP checkpoint](../studies/independent_work_packages/2026-12-06/README.md).

Layout-only v2 generator prepared: 112/113 legends above axes, original data and source checks unchanged, 114/115 not regenerated. Combined with independent WP table reproduction. Fresh registered publication destination and exact file set, zero new AC/LP. Runtime and visual review pending.

6 Dec: [pipeline3160618744](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160618744) submitted; source ee11558929c1ffd76296226fcc5e2053ca85bd8b, execution9fc93440d154e7a572b94f0382018debd1a6705e. Jobs [{"id":18693571955,"name":"c1_layout_publish","status":"created"},{"id":18693571954,"name":"c1_layout_and_wp_audit","status":"pending"}]. Only 112/113 layout and Python verification of 129 rows/6 tables/5 pinned source hashes; 114/115 unchanged. Zero AC/LP. On success check original and revised signed metadata, visual readback, WP audit receipt and activate 115 figures. On failure inspect trace and preserve partial evidence, no blind retry. Main91765f5c untouched. No new assumptions. No edits while publisher pushing.

12 Dec programme release supersedes blanket hold. [ER5.1 corrected C1b](ER5_1_CORRECTED_C1B.md) is next: signed graph, common components, corrected grid-only, then U1-specific DER gates. Prior results remain legacy-conditional. No further programme approval; stage-specific qualification only.

12 Dec ER5.1: corrected model candidate e4470c7d, protected23a62323, pipeline3190616668, 24 geometries/72 synthetic witnesses; annual grid-only follows qualification. [Method](../models/corrected_c1b_v1/README.md).

13 Dec ER53j corrected C1b annual conditional control complete; [ER54a](ER5_4A_C1A_A1_WITNESSES.md) direct C1a and original A1 eight-household witness qualification, same frozen roster and corrected split-phase components, no C2. No legacy annual repeats or field claims.

ER54a PASS60 corrected witnesses. ER54b nominal annual matched C1a/A1 in overnight pipeline, fixed R20, all3 conductors and fixed hypotheses, no C2. [Campaign](WP1_OVERNIGHT_2026-12-13.md).

14 Dec ER54b PASS24 annual trajectories/210240 records. Severe C1a household-engineering adverse all9 (10/1/1 per phase hypothesis); C1b R20 reference-engineering passes nominal; AAC1/0 C1a lower losses, no installed cost rank. [Matched readback](ER_NEXT_2026-12-14.md) no-solve transitions and loss headroom, next B entry, no broad C1a tuning.
