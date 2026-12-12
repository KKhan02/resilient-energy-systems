# FA2.6 | San Rafael hourly PV source and historical exposure

12 December 2026. Research input revision `ccf0940e2cd6a9412e38aebe7e585e1823019975`. Course input revision `661c41b4f09cc797b47633ca47f3fbd4eed80d6f`. This is a source reproduction and readback. The resource files here are audit evidence. The research and course simulation holds remain in force.

## What generated the frozen resource

GitLab commit [84128afa](https://gitlab.com/KKhan02/resilient-energy-systems/-/commit/84128afa) introduced the [pandapower notebook](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/84128afa/Energy%20Community%20-%20San%20Rafael/SanRafael_pandapower_Grid_Check.ipynb) and the frozen CSV together. The notebook subsequently moved to [the research archive](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/ccf0940e2cd6a9412e38aebe7e585e1823019975/case1/research_archive/original_hackathon_notebooks/SanRafael_pandapower_Grid_Check.ipynb), retaining Git blob `10d5d985ef45143fa950a2ac86056bc59f5e007c`. Its configuration and preprocessing cells (5 and 9, zero-based) use NASA-supplied DNI and DHI, GHI, and solar position evaluated at the labelled hour. Its saved annual energies match the archived CSV. The project-supplied v5 notebook instead decomposes GHI with Erbs and evaluates position 30 minutes later. Both paths use the same isotropic transposition, 5° south-facing array, 5.22 kWp, NOCT 45 °C, 0.8 derating, −0.003/°C, 95% conversion and 5 kW AC limit. These remain model assumptions.

The historical course and research CSVs share Git blob `ea45053485c7c6a69d135865ffabdbddceee4b10`. Git bytes SHA-256 `276d3d782e3610196463704899c1026abc568a35cdbc32117a34367cd0c4b265`. Re-encoding line endings as CRLF gives `b03e9274d40fcc486eddc54a2cada013c1493bd5562216f27e984f4d5d5d1e08`, exactly the source signature in all 22 inspected Study A energy manifests. The course and research copies read back identically. The attached hourly NASA file (SHA-256 `37ad26763e483aa5df98435298ccadf26de47f66493d58fa7252277bc891ed1d`) and research `case1/data/NASA_POWER_SanRafael_hourly_2025.csv` are identical after CRLF to LF conversion. Both yield the same comparison CSV. The six weather columns match the frozen input at all 8,760 timestamps.

## Independent reproduction

Used pvlib 0.15.0, the version reported by the saved v5 notebook. The independent implementation and the arithmetic sections of both original notebooks produced identical hourly AC series for their respective methods in this environment. The legacy reconstruction matches the stored POA to within 8.0e-13 W/m² and stored AC to within 3.2e-15 kW. The corrected annual energy and peak agree with the displayed v5 output to its reported precision. The corrected notebook SHA-256 is `35a0dfbcbb2bd2d251c03f34a176bf9c3f5654a4cf9cab1970646dea10985652`. This establishes computational provenance. Actual on-site irradiance and energy yield remain unmeasured here.

| Quantity | Frozen | Corrected v5 |
|---|---:|---:|
| Component closure, annual reconstructed horizontal / GHI at each method's time | 0.891947 | 1.000000 |
| Annual POA / GHI | 0.893676 | 0.999652 |
| DC energy, kWh | 6,338.705211 | 7,054.003295 |
| AC energy, kWh | 6,021.769950 | 6,701.303130 |
| Peak AC, kW | 4.643552 | 3.657578 |
| Hours with inverter clipping | 0 | 0 |

The saved v5 raw-component diagnostic of 0.895200 uses raw components at the midpoint. The original generator's 0.891947 uses raw components at the hour label. For the corrected Erbs path the maximum daylight relative closure error is 2.11e-16. The project accepts annual POA/GHI in [0.98, 1.05] for this near-horizontal array.

Annual AC increases by 679.533180 kWh (11.28%) while peak AC falls by 0.985974 kW (21.23%). At a 1e-8 kW comparison threshold, 3,302 hours increase, 1,105 decrease and 4,353 are unchanged. The largest hourly gain is 0.810202 kW on 13 December at 12:00 model time. The largest loss is 1.342451 kW on 4 September at 12:00. All months gain net energy, from 39.175 kWh in January to 73.593 kWh in March. Neither annual scaling nor a prediction of how the battery or network will respond follows from these numbers.

## Which calculations consumed the frozen profile

| Family | Evidence checked | Disposition |
|---|---|---|
| A, existing EPM | All 22 `energy_manifest.json` files in the Study A v6 energy output set carry the reproduced CRLF source hash. The 22 accompanying annual trajectories each match frozen DC scaled by the documented panel count at every timestamp, within 5.1e-11 kW. The investment reader `pypsa_joint_optimization_v1/run.py` opens the frozen path and divides DC by 5.22. | Re-evaluate these resource-dependent dispatch and downstream claims after release. Audit historical investment cohorts and alternative resource branches before selecting new solves. |
| B, proposed LV groups | The complete `inputs/pv_availability_2025.csv` matches frozen DC / 5.22 within 1.7e-16 kW/kWp. Its original CRLF hash is `9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741`. B4 qualification checks each trajectory against the normalized file and B4.10 enforces hourly PV parity. | Any fixed dispatch or sizing descended from this input is exposed. Geographical grouping is resource-independent. |
| C, Site A | All four published C1a annual individual-evidence CSVs from pipeline 3158042522 and all four C1b fixed-P/Q annual CSVs from 3160388033 match frozen DC scaled to the 27-panel, 11.745 kWp parent, at all 8,760 hours each. | Reassess PV dispatch and downstream AC/ENS. Pure load-only AC cases still require the separate electrical correction. |
| Architecture | ARCH01 energy archive SHA-256 `e7ffcb8ac318da1178efe1003cc5e4888e343baef69c901effeca359d9f14f33`, energy member `8d0f8a8add65a7dbce0ba590fe206bc835888b6c2aee11d8daa895deac604932`. All 8,760 hours match frozen DC scaled to 40 panels (17.40 kWp), within 5.0e-11 kW. ARCH02 consumes this archive. ARCH03c and ARCH05a check the signed availability against the shared source. | Reassess matched comparisons, reserve, outage and lifecycle rankings from their affected parent schedules. Downstream checks here establish code dependencies, not a row-by-row certification of all ARCH outputs. |
| Course, transformer-constrained | CR03a reader opens the frozen course snapshot. All nine cohort ZIPs from pipeline 3165454978 were opened. All 33 stored annual PV trajectories (289,080 hourly records) match the frozen shape at their declared capacity within 8.9e-16 kW. Three additional B0 manifest entries have status `INFEASIBLE_ENERGY_SCREEN` and contain no hourly CSV. | Include those three historical infeasibility outcomes in the corrected energy screen. Revisit PV-only, PV+BESS, outage and finance descendants. Retain the course's five separate transformer territories and restricted comparison. |

[Study A and C trajectory checks](research_trajectory_checks.csv) and [course case checks and SHA-256 values](course_checks.csv) record the coverage. The detailed lineage of every later report, archive variant and the entire 6,840-task investment population remains open.

## Reproduction and release

From the repository root with pvlib 0.15.0, pandas 2.2.3 and NumPy 2.3.5, run the supplied script with the repository NASA file, the historical frozen CSV and a new output directory. Only the new directory is written.

```bash
python "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/foundation_audit/fa2_6_pv_resource/pv_resource_readback.py" \
  "case1/data/NASA_POWER_SanRafael_hourly_2025.csv" \
  "Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv" \
  fa26_pv_readback
```

[Hourly resource comparison, gzip CSV](hourly.csv.gz), [monthly generation](monthly.csv), [diagnostics and hashes](summary.json), [reproduction script](pv_resource_readback.py). The hourly file contains timestamp, frozen and corrected POA, DC and AC, and signed AC difference. SHA-256 of decompressed CSV `98410b8783484ca5ae45bfb1d1183a467654f4e29f030e3b85690f898ac7094a`. Energy-model consumers take DC per kWp. The 5 kW reference AC series cannot be substituted for that input.

Retain raw weather, synthetic demand, geography, original model files and outputs as provenance. Distinguish PV-dependent cases from load-only cases affected by the 120 V whole-household, winding, conductor and neutral corrections. Next resolve course-specific electrical/device inputs and build a selective rerun register linking case to resource, electrical model and downstream claim. Corrected resource adoption and new AC/LP runs require the existing project release gates. No production input, tariff, equipment or model assumption was changed in this audit.
