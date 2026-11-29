# Stage 1: software consolidation audit

Audited source snapshot: 02079b9d80ccbba47433a9d047dff74d9d8c6400 (29 November 2026). 317 tracked Python files in case1; 157 non-test Python files in study directories. This is a static investigation, not a new simulation.

## Direct findings

- Preserve pypsa_joint_optimization_v1/model.py and ac_aware_redispatch_v1/fixed_hardware.py as the shared energy engine.
- Preserve epm_gis_pandapower_v1/run_epm_validation.py build_net (66–96) as the current shared network builder.
- A v6 seed_study_a_v6.py 608–688, B3 run_b3_load_only_pilot.py 84–108, B4 run_b4_exact_cohort_pilot.py 89–103, and B42 run_b42_control.py 117–148 contain repeated AC injection, solving and extraction. A portfolio and 92395 reuse A v6. B41 reuses B4; B43 reuses B42 measure.
- Historical A household voltage tolerance 1e-6 and loading tolerance 1e-4; B3/B4/B42 voltage 1e-8 and loading 1e-6. B3 has load-only and household pass; B4 adds zero-export check; B42 separates household and all-LV pass, plus arbitrary Q. B3/B4/B42 enforce AC residual <0.002 kW. Do not equate historical feasibility labels. B43 already requires signed sample classification and 1e-7 absolute numerical regression.
- Common AC point solver should return physical measurements; acceptance policy, controls, exception handling and historical schemas belong in explicit adapters. Preserve balanced-equivalent factor 3 and exact cohort/profile binding. B43 passes a full-population profile row, so cohort selection must be explicit. Preserve original guarded source hashes until a separately qualified migration.

## Audit execution

From repository root, after obtaining this documentation and code in a safe checkout, run:

    python -m unittest discover -s case1/repository_audits/code_architecture_v1 -p test_audit_code.py -v
    python case1/repository_audits/code_architecture_v1/audit_code.py --repo-root . --ref 02079b9d80ccbba47433a9d047dff74d9d8c6400 --outdir case1/repository_audits/code_architecture_2026-11-29

Reads immutable Git objects, never imports models. Writes six files: files.csv, imports.csv, functions.csv, model_calls.csv, duplicate_bodies.csv, summary.json. Three local synthetic fixture tests passed before publication. Full checkout audit pending. Exact AST body matches and filename import candidates are screening evidence, not proof of semantic equivalence. Notebook and ZIP internals excluded.

## Next gate

Review complete inventory and exact/near-duplicate candidates, then create an isolated common point-calculation interface and equivalence fixtures. Test numeric metrics and pass identities for identical geometry, profiles, P/Q and solver parameters; include nonconvergence, export, boundary tolerances, house-only vs all-LV, zero-solar Q-off and placement. Do not change any existing campaign or re-run historical optimization. Study B4.3 remains separately gated by original annual archive qualification. A/B/C research scope unchanged.
