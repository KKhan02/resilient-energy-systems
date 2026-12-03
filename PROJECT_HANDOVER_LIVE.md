# SEEDExchange | Live research handover
Updated 3 December 2026. **Canonical starting point.** Read this file, SCOPE_AND_RULINGS and the relevant topic only; use archived history selectively. Check live GitLab job status before acting. Update this entry and affected topic after each substantive research response, with [ci skip]. Do not append the entire history here.

## Current state
Scientific freeze released explicitly 30 November (13/13 consolidation gates passed). Research branch: `sync/seedexchange-local-2026-11-17`; isolated protected execution ref: `execution/research-94022-stress-2026-11-26`; main untouched by this migration.

Study A selected numerical comparisons complete; field validation and infrastructure economics open. Study B active; B4.9/B4.10 independently qualified 148,920 annual AC records across 17 configurations. B4.11 pipeline [3147962440](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3147962440) passed all 5 jobs on 3 Dec, 12:37 CET. Four crossed MST cases, 35,040 converged hours, zero new LP. Native/cross results in STUDY_B. Six earlier audit tables permanently preserved with exact original SHA matches at 2bc5c46b. **All four original B411 annual ZIPs permanently preserved and SHA/size verified (4,752,852 bytes). Independent numerical qualification submitted: [pipeline 3149006214](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3149006214), job 18613749693 pending at readback.** Do not rerun simulations. No new physical or economic assumptions.

## Immediate next actions
1. Inspect B411 independent audit pipeline 3149006214, preserve original audit receipt and trace ZIP on success; if failure, diagnose rather than rerun AC. No independent pass yet.
2. Publish B46–B411 walkthrough figures from authenticated results (84 active figures through earlier stage). Close bounded B analysis; do not extend reinforcement indiscriminately.
3. Advance matched shared-cluster architecture study and C1 using existing evidence, explicit assumptions and scope gates; C2 only if justified. Compare team submissions when received.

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
