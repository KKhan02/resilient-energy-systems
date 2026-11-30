# Study B4.3 shared annual entry qualification v1

Scientific freeze released on 30 November 2026. Preserve original B43 and all existing results. This new workflow qualifies shared core B42 Q0 measurement against every original B4 signed sampled hour for the proposed 24 head-Q0 annual anchors. Reuses signed B43 plan, original annual archive and input qualifier, original geometry builder and exact individual profiles. No new LP, no full-year AC. Sample legacy household screen and stricter all-LV screen remain separate. Use the existing 1e-7 signed tolerance.

Checkpoint schema stores fixed scenario/source identity, exact hour list and CSV hash. Test valid readback without solving, nonconvergence with missing measurements, and rejection of changed configuration, changed hour ordering, corrupted CSV and incomplete pair. No overwrite. This qualifies local checkpoint readback, not interrupted cross-job continuation or annual orchestration. Future annual runner must add year-block persistence and independently validate complete chronology and output hashes before scientific launch. Proposed 24 case-years are an initial matched tranche, not a final design or cap.

Runner artifact includes all signed sample rows and checkpoint sidecars, source qualification and receipt. Preserve original sources and all failed outcomes.
