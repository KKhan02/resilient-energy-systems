# Repository navigation and dependency review checkpoint

30 November 2026. Scientific freeze released by explicit owner authorization. This is a navigation and retention decision, not a new scientific result.

## Use the consolidated interface

- [Research scope](RESEARCH_SCOPE_APPROVED_2026-11-07.md), [freeze](../REPOSITORY_CONSOLIDATION_FREEZE.md), [live handover](../PROJECT_HANDOVER_LIVE.md).
- [Model reading guide](MODEL_ENTRY_POINTS.md), [core](core/README.md), [teaching](teaching/README.md).
- [Production planner](workflows/production_plan_v1.py) and [bounded execution adapter](workflows/production_execution_v1.py). Default remains plan-only. Archived numerical regression only; full-year production not qualified.
- [Production migration plan](repository_audits/consolidation_2026-11-29/PRODUCTION_MIGRATION_PLAN.md) and [execution qualification](repository_audits/consolidation_2026-11-29/PRODUCTION_EXECUTION_V1_RECEIPT.json).

## Locate existing research

| Purpose | Existing location |
|---|---|
| Original inputs and solar/load evidence | [case1/data](data/), [Energy Community - San Rafael](../Energy%20Community%20-%20San%20Rafael/) |
| Historical joint investment archive and engine | [PyPSA study](studies/pypsa_joint_optimization_v1/) |
| AC feasibility and original controllers | [EPM GIS](studies/epm_gis_pandapower_v1/) |
| SOC-constrained fixed-hardware and feedback | [AC-aware redispatch](studies/ac_aware_redispatch_v1/) |
| Study A cohort and portfolio | [Study A local runner](studies/SEEDExchange_StudyA_v6_LocalRunner/), [PV+BESS](studies/SEEDExchange_StudyA_PVBESS_v1/), [synthesis](studies/SEEDExchange_StudyA_Synthesis_2026-11-22/), [battery closure](studies/SEEDExchange_StudyA_Battery_Closure_2026-11-24/) |
| Study B | [Integration](studies/SEEDExchange_StudyB_Integration_v1/), [B4.3 plan](studies/SEEDExchange_StudyB_Integration_v1/B43_ANNUAL_VALIDATION_ENTRY_PLAN.md) |
| Study C precursor only | [Site A solar resource](studies/site_a_solar/) |
| Figures and narrative | [Professor walkthrough](professor_walkthrough/README.md) |
| Historical packages already relocated | [Research archive](research_archive/), [relocation index](research_archive/RELOCATION_INDEX.csv) |

## Current root retention ledger

[Recovered dependency ledger ZIP](repository_audits/consolidation_2026-11-29/DEPENDENCY_LEDGER.zip) and [qualification receipt](repository_audits/consolidation_2026-11-29/DEPENDENCY_LEDGER_V1_RECEIPT.json) refer to candidate ba39fba3bdce0e89dc27c840a4eb1bfdc4bf92aa. The ZIP includes all 105 root items and all 264 study scripts with candidate roles. 98 root items remain held; 66 have recognized external source/config candidates, 96 have some external recognized text references. 135 recognized text files were skipped. These are conservative candidate counts, not runtime resolution or deletion approval.

### Specific decisions after manual source review

| Path | Decision and reason |
|---|---|
| [Energy Community - San Rafael](../Energy%20Community%20-%20San%20Rafael/) | KEEP_ACTIVE_SOURCE. Contains signed resource inputs used by the A integration and planning routes. |
| [StudyA_94022_Nov_DonorTarget_AC_Shift_v1](../StudyA_94022_Nov_DonorTarget_AC_Shift_v1/) and [v2](../StudyA_94022_Nov_DonorTarget_AC_Shift_v2/) | HOLD_DYNAMIC_VERSION_NAMESPACE. All five relative files are Git-blob identical, both copies originated in d08b8f6d8118b48dca862988ba43739084a8312d, but the [original experiment](studies/SEEDExchange_StudyA_Synthesis_2026-11-22/matched16_94022_nov_soc_shift_ac.py) builds OUT_PREFIX at line 30 and picks the first absent version at lines 336–338. Removing v2 would reopen its name to a future run. Do not move or deduplicate until the version allocation contract has an independently reviewed replacement; leave v1 and v2 unchanged. |
| [StudyA_94022_Physical_AnnualReference_v1](../StudyA_94022_Physical_AnnualReference_v1/) | HOLD_UNIQUE_NUMERICAL_EVIDENCE. No exact external recognized text reference in the capped scan, but its original manifest identifies six completed case/factors, 52,560 AC case-hours, 36 endpoint and 402 annual-to-sample regressions. Source accepts caller-provided fresh output paths. No inference of unused data, no move. Historical manifest retains annual_verified=false and field_verified=false. |
| Other root Study A output directories, ZIPs, repair records and scripts | HOLD_FOR_REVIEW. Do not change path identity based on names or exact-reference absence. Prefer navigation over relocations that create compatibility code without scientific benefit. |

## Closure criterion

A clean navigable repository does not require relocating every root folder. Every retained package should have a documented owner/purpose and disposition, and any actual move must preserve blob identity, manifests, references and output version semantics. The next acceptance review should distinguish intentional retention from unresolved review. Existing numerical files, historical code and manifests remain unchanged.

## Qualified reporting and preservation checkpoint

[Common reporting interface](workflows/COMMON_REPORTING_V1.md), [authenticated reporting tables](repository_audits/consolidation_2026-11-29/COMMON_REPORTING_V1.zip), [reporting receipt](repository_audits/consolidation_2026-11-29/COMMON_REPORTING_V1_RECEIPT.json). The three tables preserve energy, A annual AC and B sampled control as distinct evidence populations. [Frozen-tree preservation receipt](repository_audits/consolidation_2026-11-29/FROZEN_TREE_PRESERVATION_V1_RECEIPT.json) records the exact 16 relocations and eight reviewed updates; all 5,343 original tracked files are accounted for. This is not a final acceptance decision.

## Final bounded consolidation checkpoint (30 November 2026)

[Release review](repository_audits/consolidation_2026-11-29/CONSOLIDATION_RELEASE_REVIEW_2026-11-30.md), [final acceptance receipt](repository_audits/consolidation_2026-11-29/FINAL_ACCEPTANCE_V1_RECEIPT.json), [root retention ledger](repository_audits/consolidation_2026-11-29/FINAL_ACCEPTANCE_V1.zip), [complete prior B production receipt](repository_audits/consolidation_2026-11-29/PRODUCTION_B_FULL_SUBSET_V1_RECEIPT.json). All 13 technical gates passed within their defined boundaries. All 105 root items have an intentional retention disposition for this release; the earlier HOLD_FOR_REVIEW statuses remain relevant to any future migration. Owner acceptance and explicit freeze release are pending. Full-year production routes remain unqualified.

## Owner release

The owner accepted the bounded consolidation and authorized lifting the scientific freeze on 30 November 2026. See [current policy](../REPOSITORY_CONSOLIDATION_FREEZE.md). Earlier pending-release wording above is historical. Annual production qualification remains mandatory.
