# Repository-wide consolidation freeze

**ACTIVE from 29 November 2026. User instruction.** Applies to this GitLab project and all SEEDExchange workstreams and chats, on all branches. Read this file and the root handover before any new work.

## Allowed
- Static repository inventories, dependency and duplication analysis, archive/provenance review.
- Documentation, source navigation, teaching notebooks that call existing engines.
- Isolated common-interface development and equivalence/regression tests, including bounded solver tests needed specifically for consolidation.
- Runner jobs dedicated to these activities; publication of consolidation audit results and handover updates.
- Preservation of completed research evidence and recovery of existing artifacts, without new research campaigns.

## Paused
- New scientific model changes, scenario development, sensitivity studies, annual production runs, new research plots/analysis and unrelated commits.
- Merges, relocation/deletion of active scientific files or archived evidence before dependency and provenance checks and a reviewed migration plan.
- B4.3 annual validation, Study C and subsequent research until explicit user release.

The freeze is a coordination policy, not a change to GitLab access controls or branch protection. Do not start new scientific pipelines. If a scientific job is already running, inspect status and preserve completed evidence; do not discard results. Main remains untouched. Keep execution branch isolated and dedicated to consolidation jobs. The owner explicitly authorizes use of the existing protected research runner rather than requiring manual local commands. Only the user can lift the freeze after reviewing the organization and equivalence gates.

## Checkpoint
Frozen audit source: bdf020489d8205c35f5351feea60d91ecc8d1c8a (sync).
Original B4 archive uploaded at that commit; B4.3 plan pipeline 3129362622 succeeded, annual replay not launched. No running/pending/created pipelines at initial check. Preserve all prior source hashes, numerical outputs, manifests, tests and figures.
