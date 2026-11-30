# Shared numerical core (integration candidate)

These are the canonical destinations for the qualified common AC and energy interfaces. The AC and energy source files are copied byte-for-byte from the audit candidates; the Study A adapter changes only its import to a package-relative import. Original model equations remain in the signed legacy modules. The audit versions are immutable verification snapshots, not alternative active engines. Existing study call sites remain unchanged pending the integrated gate. Do not start new scientific cases during the freeze.

- `energy_interface.py`: source-checked original PyPSA model, fixed hardware and causal/validation entry points.
- `ac_point.py`: common balanced-equivalent AC operating point and legacy policies.
- `a_adapter.py`: original Study A controller with common measurements.
- `../workflows/integrated_replay.py`: bounded fixed-dispatch replay, Study A controller or Study B Q0. B42 coordinated selection remains in its historical wrapper pending explicit integration. The caller must authenticate source data and construct the explicit network. The workflow does not claim full-year electrical feasibility or optimize AC losses.

The initial integration gate checks source identity and a deterministic short-horizon energy-to-AC replay. Archived-case qualification is carried forward from the signed audit receipts and remains limited to the tested points. No production substitutions until the next acceptance gate.
