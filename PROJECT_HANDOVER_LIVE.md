# SEEDExchange | Live research handover
Updated 6 December 2026. Canonical entry point. Read scope, execution and active topic, not all history. Check live pipeline and branch before acting. Update this index and relevant topic after substantive work ([ci skip]). Keep root <5k characters, topics <20k; split history by stage as needed.

## Current research
Goal: economically and electrically defensible shared grid-connected PV/BESS for El Arenal/San Rafael, 5–15 homes. Existing EPM territories (A), proposed LV groups (B), Site A integration (C), centralized/shared-cluster/hybrid comparison. Freeze released 30 November (13/13 gates). Research branch `sync/seedexchange-local-2026-11-17`; isolated protected execution ref `execution/research-94022-stress-2026-11-26`. Main91765f5c unchanged. No new engineering or economic assumptions without agreement.

## Active gates
- C1b.6 [pipeline3160388033](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160388033) PASS 3/3, publication10afcace, 70080 converged,70078 pass,7/8 annual trajectories pass. All load-only pass; two PF98_L10 R1.6 U1 night highs. [C1b.7](case1/handover/STUDY_C_C1B7.md) [pipeline3160529907](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160529907) PASS 58/58, both recovered, exact witnesses, publication4f51a1eb. [C1b.8](case1/handover/STUDY_C_C1B8.md) minimal-change SOC closure [pipeline3160554848](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3160554848) PASS 8760/8760, publication a3b27ffb, 8758 annual+2 exact witness rows, zero new AC/LP. Selected C1b 8/8 trajectories pass. [C1 final comparison and installed-cost gate](case1/studies/architecture_comparison/c1_selected_cost_gate_2026-12-06/README.md): full vs DER-only cost boundary, current installed prices/field evidence open; Stage32 figures112–115 source prepared; generation/publication/visual review pending; no routine solves. C2 conditional.
- C1a: ten original passing annual alternatives; C1a.6 four corrected LP/35040 AC, 893 original failures rescued,33 new violations. Full original raw gate remains open; no repeat. Installed route/BOM economics and field data pending. [Study C](case1/handover/STUDY_C.md).
- A selected numerical comparisons complete; field validation and infrastructure economics open. B4.9–B4.11 independently qualified 183960 annual records across21 configurations. B411 original annual ZIPs and audit exact557024ae. No routine B simulations.
- ARCH02–05 selected comparisons qualified; fixed reserve comparison and ARCH05 closed. 111 active figures, Stage31 figures108–111 qualified; Stage32 pending. [Architecture](case1/handover/ARCHITECTURE.md); [vulnerability register](case1/studies/architecture_comparison/INTEGRATED_VULNERABILITY_EVIDENCE_REGISTER_2026-12-04.md). No routine ARCH expansion.
- WP2 regulatory evidence gate, no tariff adoption; WP3 clear-sky ranking independent inspection PASS, provisional connections and field data pending. [Team integration](case1/handover/TEAM_INTEGRATION.md). Prior review attachment unavailable.
- Runner exact-byte job-token publication qualified; no manual gates for registered modes. No settings/protection changes. No edits while publisher pushing; check active pipelines.

## Read next
- [Scope and standing rulings](case1/handover/SCOPE_AND_RULINGS.md) mandatory.
- [Execution and evidence protocol](case1/handover/EXECUTION_PROTOCOL.md) mandatory before runs.
- [Study A](case1/handover/STUDY_A.md) | [Study B](case1/handover/STUDY_B.md) | [Study C index](case1/handover/STUDY_C.md)
- [Architecture](case1/handover/ARCHITECTURE.md) | [Team integration](case1/handover/TEAM_INTEGRATION.md)
- [111 figures and walkthrough](case1/professor_walkthrough/README.md)
- [Previous detailed root](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/33c288de/PROJECT_HANDOVER_LIVE.md), [historical archive index](case1/handover/archive/2026-12-03/INDEX.md) and [manifest](case1/handover/archive/2026-12-03/MANIFEST.json). All 27 old chunks previously compared exactly to 617902-character original at505042ee. Old pending statuses superseded by current topic.
