# Shared numerical core (integration candidate)

These are the canonical destinations for the qualified common AC and energy interfaces. The AC and energy source files are copied byte-for-byte from the audit candidates; the Study A adapter changes only its import to a package-relative import. Original model equations remain in the signed legacy modules. The audit versions are immutable verification snapshots, not alternative active engines. Existing study call sites remain unchanged pending the integrated gate. Do not start new scientific cases during the freeze.

- `energy_interface.py`: source-checked original PyPSA model, fixed hardware and causal/validation entry points.
- `ac_point.py`: common balanced-equivalent AC operating point and legacy policies.
- `a_adapter.py`: original Study A controller with common measurements.
- `b_adapter.py`: historical B42 local and coordinated Q search, using common measurements. Selected archived integration passed 360/360 policy rows.
- `../workflows/integrated_replay.py`: bounded fixed-dispatch replay, Study A controller, Study B Q0, or B42_CONTROL (sampled archived integration passed). The caller must authenticate source data and construct the explicit network. The workflow does not claim full-year electrical feasibility or optimize AC losses.

The initial integration gate passed all 48 synthetic hourly comparisons and three source identity checks. See [receipt](../repository_audits/consolidation_2026-11-29/INTEGRATION_RECEIPT.json). The archived Study B controller integration gate passed 360/360 selected policy comparisons. See [receipt](../repository_audits/consolidation_2026-11-29/INTEGRATED_ARCHIVED_RECEIPT.json). See [teaching notebooks](../teaching/README.md) for the beginner-facing workflow. Archived-case qualification is carried forward from the signed audit receipts and remains limited to the tested points. No production substitutions until the next acceptance gate.

Archived Study A end-to-end fixed-hardware replay passed 14/14 selected operating hours in three original annual cases. See [receipt](../repository_audits/consolidation_2026-11-29/INTEGRATED_A_RECEIPT.json). The [production migration acceptance plan](../repository_audits/consolidation_2026-11-29/PRODUCTION_MIGRATION_PLAN.md) defines the next gates; the bounded interface is not an annual production runner.
