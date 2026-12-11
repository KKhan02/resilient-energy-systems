# SEEDExchange | Research walkthrough

> **11 December independent review interpretation update:** [Claims ledger](../studies/independent_work_packages/2026-12-06/review_2026-12-11/CLAIMS_LEDGER.md) and [response](../studies/independent_work_packages/2026-12-06/review_2026-12-11/REVIEW_RESPONSE.md) govern current interpretation. Historical figures retained. Numerical replay is not physical validation. Voltage failures in historical plots denote research-screen exceedances unless explicitly stated; hourly model cannot establish regulatory compliance. Cost and ENS rankings conditional on assumptions; no proven material difference without uncertainty bounds.

**WP4 extended research, 10 December 2026:** [Combined uncertainty qualification](../studies/independent_work_packages/2026-12-06/wp4_combined_local_bias_m2/QUALIFICATION.md). 22/22 source metadata, 52,560 annual records, 286,016 full cyclic controller queries, 1,103,760 comparisons, zero discrepancies. Full sensor −/0/+ bias strict failures 1/0/73; H01-lost 70/72/73; positive bias deficit .062818 vs .281937 pu h. Negative robustness confirmed. [Matched physical entry screen](../studies/independent_work_packages/2026-12-06/wp4_combined_local_bias_matched/README.md): M1/M3 zero-P72/52 failures, H01 loss hides61/47 at zero bias,124/124 parent-SOC corrective witnesses. Chronological extension pending; hypothetical estimator remains unverified hardware. 115 active course figures unchanged; [extended figure WP4-01](33_Extended_Control_Robustness/) and Python source published separately.

**WP4 extended research, 10 December 2026:** [Sensor-loss qualification](../studies/independent_work_packages/2026-12-06/wp4_sensor_loss_m2/QUALIFICATION.md), 43,800 annual rows, 49,151 independent queries, no decision discrepancies; all/PCC/H01/H06/all-lost voltage failure hours 0/0/72/1/73. Nine H01-lost interventions satisfy surviving sensors but leave hidden undervoltage. [Combined bias design](../studies/independent_work_packages/2026-12-06/wp4_combined_local_bias_m2/README.md). 115 authenticated figures unchanged.

**Extended research checkpoint: 10 December 2026.** WP4 control robustness and communication-loss investigations are documented separately from the completed course figures. [WP4 research history](../handover/WP4_HARDWARE.md). [Complete nighttime supervisory command loss and autonomous fallback](../studies/independent_work_packages/2026-12-06/wp4_zero_command_chronological_m2/INDEPENDENT_READBACK.md): independent annual checks and enabled nighttime decision replay verified, 73 strict violation hours eliminated at unchanged hardware; daytime replay and all 16 input source hashes subsequently verified. [Sensor-loss observability screen](../studies/independent_work_packages/2026-12-06/wp4_zero_command_chronological_m2/SENSOR_LOSS_SCREEN.md): H01 loss misses 63/73 initial UV hours, H06 loss 1/73, PCC loss 0/73; not closed-loop results. No new figures activated; 115 remain. No field certification or robust margin claim.

**Latest checkpoint: 6 December 2026. 115 active figures.** [Stage 32](32_StudyC_SiteA_Integration/) figures112–115: two layout revisions visually verified, all signed publication metadata matched; originals retained. C1 selected comparison numerically qualified, installed-cost and field gates open. [Revised signed manifest](32_StudyC_SiteA_Integration/layout_v2/pipeline_3160618744/publication_manifest.json).

**Latest checkpoint: 4 December 2026. 111 active figures.** [Stage 31](31_Equipment_Redundancy/) publishes independently qualified ARCH05, figures 108–111. [Verified manifest](ARCH05_FIGURES_108_111_VERIFIED_MANIFEST.json). [Selected conclusions](ARCH05_SELECTED_CONCLUSIONS_2026-12-04.md). ARCH05 closed; C1 recovery and installed economics remain priorities.

**Previous checkpoint: 4 December 2026. 107 active figures.** [Stage 30](30_Causal_Reserve_and_Resilience/) publishes independently qualified ARCH04, figures 103–107. [Verified manifest](ARCH04_FIGURES_103_107_VERIFIED_MANIFEST.json). [Selected conclusions](ARCH04_SELECTED_CONCLUSIONS_2026-12-04.md).

**Previous checkpoint: 4 December 2026. 102 active figures.** [Stage 29](29_Chronological_Reserve/) publishes independently qualified ARCH03, figures 98–102. [Verified manifest](ARCH03_FIGURES_98_102_VERIFIED_MANIFEST.json). [Selected conclusions](ARCH03_SELECTED_CONCLUSIONS_2026-12-04.md).

**Previous checkpoint: 4 December 2026. 97 active figures.** [Stage 28](28_Architecture_Annual_Comparison/) publishes the qualified ARCH02 architecture comparison, figures 93–97. [Verified manifest](ARCH02_FIGURES_93_97_VERIFIED_MANIFEST.json).

**Previous checkpoint: 3 December 2026. 92 active figures.** [Stage 27](27_StudyB_Closure/) completes the selected Study B numerical publication. [Verified manifest](STUDY_B_FIGURES_85_92_VERIFIED_MANIFEST.json). [Selected conclusions](STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md). [Stage 26](26_StudyB_Annual_Validation/) includes annual validation and corrective diagnostics. [Verified manifest](STUDY_B_FIGURES_76_84_VERIFIED_MANIFEST.json). Historical checkpoints follow.

**Current checkpoint: 28 November 2026. Study B B3 qualification complete; B3.1 submitted.** Study A contains 49 figures across stages 01–18; the current index includes five additional verified Study B figures. Nine new Python-only figures (41–49) were rendered on the Research-Laptop, independently byte-verified and visually inspected. See the [verified manifest](STUDY_A_FIGURES_41_49_VERIFIED_MANIFEST.json).


## Current Study B checkpoint, 28 November 2026

B3 paired qualification completed successfully in [pipeline 3124486343](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124486343). All four original table hashes matched exactly on the bounded replay, and the five qualification tables passed identity, limit, power-balance and matched-factor checks. The archived 1,724,842-byte numerical ZIP and eight figure files have independently verified SHA256 and repository readback hashes. The ZIP is now a permanent source, eliminating the need to repeat the B3 baseline.

Among 2,964 matched STAR/MST site-hour-condition-conductor pairs: both pass 1,042; STAR alone 561; MST alone zero; neither 1,361. Of 3,283 failed points, 441 voltage only, 1,263 thermal only, 1,418 both limits, 161 nonconvergent. Maximum power-balance residual 0.0000337846064 kW. Uniform AAC1/0 versus AAC4 recovers 261 points and loses none, with MST 79/143 reference/severe and STAR 11/28. All sampled-hour site-pass counts (of 43) are STAR AAC1/0 22/20, STAR AAC4 21/18, MST AAC1/0 19/16, MST AAC4 14/7. These describe selected critical hours, not annual failure rates.

[Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/) now records the qualified evidence. Figures 55–58 were rendered and all eight PNG/SVG bytes authenticated. Visual review found clipped left heatmap labels in 55 and clipped lower axis title in 58. Preserve originals; layout-only revisions are submitted and must pass independent readback and visual review before the active index increases from 54 to 58. Figures 56/57 are readable. The [original verified figure manifest](STUDY_B_B3_FIGURES_55_58_ORIGINAL_VERIFIED_MANIFEST.json) records the exact source.

[Stage 22](22_StudyB_Transformer_and_Conductor_Sensitivity/) adds a controlled physical sensitivity before matched PV/BESS hardware. B3.1 retains all 43 sites and 741 selected site-hours, 2 topologies, 2 joint PF/route conditions; tests 5 and 10 kVA and four conductor layouts. 23,712 logical points = 5,928 archived baseline + 2,964 exact STAR layout aliases + 14,820 new AC solves; 12 preflight solves are separate, including two archived baseline regression checks. 10 kVA and shared/leaf allocation are conditional hypotheses, not equipment approvals. No 15 kVA unless needed by the results. No annual AC, LP or physical pricing. [Pipeline 3127147250](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3127147250) submitted, not completed.


## Study B continuation, 27 November 2026

Study B B1 geometry and gross annual load screening have passed exact replay qualification. The new research chapters below extend Study A without changing its published figures. The active index now contains 58 verified figures across stages 01–21. Study B figures 50–54 are independently hash-verified and visually reviewed. See [verified B1 figure manifest](STUDY_B_B1_FIGURES_50_54_VERIFIED_MANIFEST.json).

| Stage | Verified figures | Research question |
|---|---|---|
| [19](19_StudyB_Spatial_Groups_and_Siting/) | 50–51 | How can 35 candidate households form geographically plausible 5–15-home groups and supply sites? |
| [20](20_StudyB_Geometry_and_Loading_Tradeoffs/) | 52–54 | How do paired STAR/MST geometry, branch demand and gross transformer capacity trade off? |

The verified median cable reduction of 36.43% comes with a 43.44% median longest-path increase and 1.82 kW median peak-branch increase. At PF .98, all sampled groups of 11–15 houses exceed the gross 5 kVA demand proxy at least once; this does not establish AC overload or exclude DER solutions. The [B1 source receipt](../studies/SEEDExchange_StudyB_Integration_v1/B1_QUALIFICATION_3124248027_RECEIPT.json) and [Python figure plan](STUDY_B_FIGURE_PLAN_2026-11-27.json) underpin the next figures. The [B3 sampled AC pilot](../studies/SEEDExchange_StudyB_Integration_v1/B3_LOAD_ONLY_PILOT.md) is submitted in [pipeline 3124290063](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124290063). Figures 50–54 are verified; B3 CSVs were written but the original JSON manifest failed serialization. The identical replay completed in pipeline 3124340971; its report is available. See the updated Stage 21 section below.


## Stage 21: completed diagnostic load-only AC campaign

The initial report failed only at final JSON serialization; scoped retrieval of that failed-job archive was denied. The identical bounded replay completed successfully in [pipeline 3124340971](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124340971), producing a report and four signed tables. The [completed receipt](../studies/SEEDExchange_StudyB_Integration_v1/B3_COMPLETE_3124340971_RECEIPT.json) records 43 matched sites, 741 selected site-hours and 5,928 AC points across two topologies, two conductor proxies and reference/severe factors. 5,767 converge; 2,645 pass; 3,283 fail including 161 nonconvergent points, all in MST AAC4. These counts describe the selected critical hours only.

| Topology | Conductor | Condition | Pass / 741 | Minimum converged voltage (pu) | Peak transformer (%) |
|---|---|---|---:|---:|---:|
| STAR | AAC 1/0 | Reference | 427 | .95546 | 148.10 |
| STAR | AAC 4 | Reference | 416 | .91780 | 148.83 |
| STAR | AAC 1/0 | Severe | 394 | .93980 | 154.01 |
| STAR | AAC 4 | Severe | 366 | .86751 | 155.24 |
| MST | AAC 1/0 | Reference | 337 | .81533 | 155.84 |
| MST | AAC 4 | Reference | 258 | .46579 | 198.89 |
| MST | AAC 1/0 | Severe | 295 | .66209 | 182.00 |
| MST | AAC 4 | Severe | 152 | .55566 | 171.27 |

Minimum voltages and peak transformer loadings are extrema among converged points, not necessarily coincident. The seemingly higher severe MST AAC4 minimum is not evidence of improvement: only 608 of 741 points converge compared with 713 at reference, so the sets differ.

The point-level paired qualification, source archive export and Python figures 55–58 completed in [pipeline 3124486343](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124486343). Figure index remains 54 until layout revisions 55/58 are verified. [Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/) and [B3-to-B4 decision gate](../studies/SEEDExchange_StudyB_Integration_v1/B3_TO_B4_DECISION_GATE.md) explain the implications. No annual pass, installed-cost or field feasibility assertion.

## Start here: the research argument

1. **Foundation, stages 01–05.** Establish the community, 35 synthetic candidate household profiles, annual PV resource, investment model and provisional EPM-backed geometry.
2. **Model development, stages 06–11.** Show why independent AC validation, inverter placement, Q capability and manufacturer-compatible SOC chronology matter. Stage 11 is the historical decision gate, not the current endpoint.
3. **Study A assignment and refinement, stages 12–15.** Compare A0 original and A1 geographic assignment on the same 34 households; preserve source-matched equipment controls, conditional physical options and sampled versus annual evidence.
4. **Study A conclusions, stages 16–18.** Connect annual evidence closure to loss-inclusive mixed portfolio selection, then identify the limiting electrical margins and motivate Studies B and C.

| Chapter | Stage | Purpose |
|---|---|---|
| Annual closure | [16](16_StudyA_Annual_Evidence_Closure/) | 94022 dispatch/physical alternatives, targeted sizing and reciprocal 113699 annual outcomes |
| System-level decisions | [17](17_StudyA_Mixed_Portfolio_Decisions/) | Matched-hardware controls, 3,312 mixed portfolios, Pareto analysis, investment and battery trade-offs |
| Vulnerability and next study | [18](18_StudyA_Vulnerability_and_StudyB_Transition/) | Electrical headroom, structural constraints and Study B research specification |

Read [Study A conclusions and Study B gate](STUDY_A_CONCLUSIONS_AND_STUDY_B_GATE.md), [figure plan](STUDY_A_FIGURE_PLAN_2026-11-27.json), [active figure index](FIGURE_INDEX.csv) and [full quantitative review](../studies/SEEDExchange_StudyA_Synthesis_2026-11-22/MIXED_PORTFOLIO_COMPLETE_QUANTITATIVE_REVIEW_2026-11-27.md).

## Figure policy

Every new figure must be Python/Matplotlib output from actual signed numerical source tables. No illustrative values, manually drawn charts, inferred time series or image generation. Preserve PNG and SVG, executable generator, source commit, source SHA-256, output SHA-256 and captions. Place active outputs inside their numbered stage. Old originals and references stay intact. Figures 41–49 are generated by `generate_study_a_conclusion_figures.py` from the exact source plan; no new AC or energy calculations. Use `python case1/professor_walkthrough/generate_study_a_conclusion_figures.py --repo-root . --out new_walkthrough_figures --preflight-only` and then rerun without preflight into a new output directory. Only publish index entries when output bytes have been retrieved and verified.

## Historical walkthrough (25 November snapshot)

The following preserves the previous stage-by-stage account, including historical status statements that have since been superseded by stages 16–18.

# SEEDExchange: professor research walkthrough

**Status: research storyline updated 25 November 2026.** The figure index contains **40 curated figures** across 15 numbered stages, including eight newly regenerated Python figures. Additional Stage 14 local PNGs retain their own manifest. It is not a field-certification report or final poster. All figure copies retain links to original data and code; no original simulation outputs are moved or rewritten.

## Research storyline

The study begins with 35 provisional candidate properties, 2025 NASA POWER resource and synthetic household demand, and an EPM GIS-backed low-voltage skeleton with assumed service connections. A full 6,840-task PyPSA/Linopy campaign then optimizes integer PV/BESS/inverter choices and chronological 8,760-hour dispatch under **perfect foresight**.

Independent pandapower tests show why aggregate energy/PCC feasibility does not establish household voltage or thermal feasibility. We examine inverter siting, local Volt-Var, transformer safeguards, coordinated reactive power and their effects on voltage and losses.

**New since the original 3 November walkthrough:** a manufacturer's 20% minimum battery-SOC restriction, successful **SOC-consistent 7-house active-power feedback** under the stricter original voltage research band, and a **12-house reference full-year 0.95–1.05 pu AC pass** with nighttime Q disabled. Full-year stress screening also demonstrates how the original 0.97 pu threshold can classify hours differently from a 0.95 pu engineering target. A reuse-first AC-validation campaign is assessing previously optimized equipment choices; no complete network-feasible economic frontier is claimed yet.

For the historical connected narrative see [RESEARCH_NARRATIVE.md](RESEARCH_NARRATIVE.md). For the explicit continuation of the research story after Stage 11, see [RESEARCH_STORY_AFTER_STAGE11.md](RESEARCH_STORY_AFTER_STAGE11.md). For original source paths see [FIGURE_INDEX.csv](FIGURE_INDEX.csv).

## Presentation order

| Stage | Topic | Key purpose |
|---|---|---|
| 01 | [Community and inputs](01_Community_and_Inputs/) | Geography, 35 provisional houses, EPM GIS and resource evidence |
| 02 | [Joint PV/BESS sizing](02_Joint_PV_BESS_Sizing/) | Reuse the 6,840-task investment campaign and price/self-sufficiency trade-offs |
| 03 | [Annual battery operation](03_Chronological_Battery_Dispatch/) | Optimized chronological battery charge/discharge and SOC |
| 04 | [Representative feeder AC](04_Representative_Feeder_AC_Screen/) | Why economic screening is not household AC feasibility |
| 05 | [EPM GIS network evidence](05_Geographic_EPM_Feeder_Evidence/) | Infrastructure-backed conductor graph and uncertain service attachments |
| 06 | [Inverter siting and local Volt-Var](06_Inverter_Siting_and_VoltVar/) | Lower/upper voltage, thermal loading, guard behavior and feeder loss |
| 07 | [Coordinated Q and capability](07_Coordinated_AC_Q_Optimization/) | Q-ratio feasibility versus voltage and transformer-loading trade-offs |
| 08 | [Full-year AC and uncertainty](08_Annual_AC_and_Uncertainty/) | Revised voltage bands, 7- and 12-house annual AC and sensitivity limits |
| 09 | [SOC-consistent AC-aware redispatch](09_AC_Aware_Redispatch/) | Four strict-screen 94022 failures resolved by changing annual active-power timing |
| 10 | [Full-campaign equipment feasibility](10_Campaign_Equipment_Feasibility/) | Historical investment reuse, manufacturer SOC and annual AC queue, still in progress |
| 11 | [Next research decisions](11_Next_Research_Decisions/) | Field evidence, loss-aware sizing, resilience and forecasting gaps |
| 12 | [Geographic assignment and routing](12_Geographic_Assignment_and_Routing/) | A0/A1 spatial evidence, 92395 proposed STAR/MST electrical trade-off |
| 13 | [Annual AC corrections and conditional retrofit](13_Annual_AC_Corrections_and_Conditional_Retrofit/) | Original versus corrected 432-case results; strictly hypothetical A0 five-edge network sensitivity |
| 14 | [PV/BESS sizing and utilization](14_PVBESS_Sizing_and_Utilization/) | 34-house annual cost-import-curtailment diagram, marginal storage value, later six-design AC evidence and PV-first timing diagnostic and two-territory sizing comparison |
| 15 | [Matched hardware and AC robustness](15_Matched_Hardware_and_AC_Robustness/) | Same-hardware 34-house assignment controls and 113699 PF/length undervoltage vulnerability |

**As of 22 November 2026:** the original-network corrected portfolio remains 376/432 AC feasible, while 408/432 is a conditional total only if the hypothetical five-edge 94022 retrofit is substituted. A later six-design A1 106039 model comparison now has 27/27 source-stitched annual factor cases passing after SOC-aware correction, with narrow assumed transformer margins. The selected A1-origin SS90 matched-hardware portfolio now has conditional reference PF0.98 annual AC and loss-cost evidence in both assignments (common hypothetical 92395 STAR); other matched portfolios remain partially AC-verified. The 113699 PF/length uncertainty result is a 25-hour sampled AC screen, not an annual nine-factor pass. Hydropower is excluded.

## Interpretation requirements

- **Voltage bands are separate:** 0.97–1.03 pu is the old strict model sensitivity; 0.95–1.05 pu is the proposed engineering magnitude target. Reference to Colombia's national 0.90–1.10 pu or historical EPM 0.90–1.05 pu does **not** make hourly balanced-proxy simulations regulatory certification.
- **AC and energy models are distinct:** PyPSA optimizes fixed-hardware operation with SOC; pandapower independently replays AC voltage and currents. Active-power feedback for **one seven-house reference** was completed, not yet generalized to the archived campaign.
- **Old Q-control plots differ:** earlier sampled coordinated-Q studies used different nighttime Q and SOC assumptions. Preserve them as historic controller comparisons, not direct manufacturer-supported annual dispatch.
- **Costs and grid data are conditional:** demand is synthetic, conductor/service data and some transformer nameplates are provisional or hypothetical, and pandapower losses are not integrated into equipment-cost optimization. Do not claim commercially verified designs.
- **No duplication or invalid completion claims:** the campaign uses the archived 6,840 optimized energy tasks; unvalidated or partial annual-AC output folders remain pending.

## Original studies

- [Current numerical AC and campaign work](../studies/ac_aware_redispatch_v1/)
- [Original PyPSA full study](../studies/pypsa_joint_optimization_v1/)
- [EPM GIS and coordinated Q](../studies/epm_gis_pandapower_v1/)
- [Research status audit](../RESEARCH_STATUS_AND_AUDIT.md) (older document; later progress appears here)
- [Figure provenance index](FIGURE_INDEX.csv)

## Python-only figure reproducibility (25 November 2026)

User instruction: all research figures must be generated by Python from actual numerical data, with executable plotting source and provenance. Existing SVGs 30–35 are retained as historical files; they are not accepted as Python-reproduced merely because they have source tables. Use `generate_figures_30_36.py` to regenerate six figures and produce new Figure 36 (eight-design annual reference portfolio). The script checks the eight source CSVs against GitLab content SHA-256 (only uniform LF/CRLF conversion allowed), validates row counts and key identities, and writes PNG, SVG and a source/output manifest into a new folder. No numerical simulations. The new files are **pending local execution and visual review**, and should replace the active index paths only after verification. Figures 1–29 and supplemental historical files still need an inventory-level plotting-code provenance audit; no claim of complete Python reproduction yet.

From repository root (Miniforge):

```bat
set "WALK=case1\professor_walkthrough"
python "%WALK%\generate_figures_30_36.py" --repo-root . --out "%WALK%\python_figures_30_36_v1" --preflight-only
python "%WALK%\generate_figures_30_36.py" --repo-root . --out "%WALK%\python_figures_30_36_v1"
```

## 25 November: completed Python figure upload and sizing robustness

Seven PNGs (30–36) now match the uploaded Python manifest byte-for-byte according to GitLab content metadata. Active figure index uses these PNGs; original SVGs preserved. The seven uploaded regenerated SVG metadata hashes differ from the local receipt; newline conversion is plausible, not independently established. Figure 36 visually inspected. [Python outputs](python_figures_30_36_v1/). Figure 37 (sample-only eight-design nine-factor matrix) is prepared by `plot_sizing_nine_factor.py`, pending generation/upload. Study A is intentionally the reusable modelling foundation for B and C; do not transfer territory-specific feasibility or hardware directly.

## Active stage-local Python figures

[Stage 14: Figures 32–36](14_PVBESS_Sizing_and_Utilization/python_figures/) and [Stage 15: Figures 30, 31, 37](15_Matched_Hardware_and_AC_Robustness/python_figures/). Active index paths are relative to each stage. These are copies of original Python outputs, not new plots. Original generator folders and receipts remain unchanged; future figures should be generated within the relevant stage.


## 28 November: verified layout publication

Figures 55–58 are active. Corrected 55/58 are layout-only revisions from the same signed numerical archive, with no new AC calculations. All four corrected files pass independent trace SHA-256/size and GitLab readback; both PNGs pass visual inspection. Original versions remain preserved. See [active manifest](STUDY_B_B3_FIGURES_55_58_ACTIVE_VERIFIED_MANIFEST.json) and [Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/). B3.1 preflight passed (12 diagnostic solves including two archived regressions); sensitivity job 18454771719 running at last observation.


## Study B3.1 qualified and published, 28 November 2026

[Stage 22](22_StudyB_Transformer_and_Conductor_Sensitivity/) closes the diagnostic physical sensitivity with 23,712 logical points, 14,554 passing, 376 nonconvergent and 3,450 matched STAR-only versus zero MST-only passes. At 10 kVA voltage dominates residual failures; a broad 15 kVA sweep is deferred. 63 active verified figures through Stage 22; [figure manifest](STUDY_B_B31_FIGURES_59_63_VERIFIED_MANIFEST.json). Next matched PV/BESS hardware on exact cohorts, without load-only rejection or any annual claim.


## B4 entry, 28 November 2026

[Stage 23](23_StudyB_Exact_Cohort_PVBESS/) adds the exact-cohort matched hardware pilot, following qualified B3.1 and publication of figures 59–63. Initial N=5/10/15 median cable-saving diagnostic sites; 18 annual fixed-equipment LP attempts and matched sampled AC, no annual AC or new investment sweep. [Pipeline 3127281806](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3127281806) submitted, not yet numerically qualified. See the [method](../studies/SEEDExchange_StudyB_Integration_v1/B4_EXACT_COHORT_PILOT_METHOD.md).


## B4 initial DER integration qualified, 29 November 2026

[Stage 23](23_StudyB_Exact_Cohort_PVBESS/) now includes figures 64–67 and independent compact qualification: 780 recovered matched points, no lost passes; 1,194 voltage-only and 15 combined failures. 67 active figures. [Verified manifest](STUDY_B_B4_FIGURES_64_67_VERIFIED_MANIFEST.json). Original annual trajectories remain in job 18455507142 artifacts and must be independently recovered before annual AC/chronological reuse. Next: same-instantaneous-P placement/control sensitivity on signed samples, retaining physical site limitations; no general transformer uprating.


## Stage 24 | Inverter placement sensitivity

[Stage 24](24_StudyB_Inverter_Placement/) compares HEAD, MIDDLE and END at fixed signed sampled inverter power; [pipeline 3129092070](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3129092070) completed and independently qualified. No new dispatch or annual AC.

[Figures 68–71](24_StudyB_Inverter_Placement/python_figures/) original Python files authenticated and visually inspected. 71 indexed figures; 69/70 layout corrections verified. Head 77.74%, middle 65.28%, end 39.19% sampled household-screen pass. [Verified manifest](STUDY_B_B41_FIGURES_68_71_VERIFIED_MANIFEST.json).

[Active B4.1 manifest](STUDY_B_B41_FIGURES_68_71_ACTIVE_VERIFIED_MANIFEST.json). Pipeline 3129261986 passed, all four revised figure bytes independently verified and read back; synthetic recovery tests 2/2 passed.

## Stage 25 | Reactive-power control

[Stage 25](25_StudyB_Reactive_Power_Control/) is compact-qualified; 75 active figures. B4.2 compact-only qualification passed: 171 selected configuration-hours, 513 Q0 regressions, 2565 matched policy points; max balance residual 0.000010125155226609062 kW and max settled local residual 0.0012294391330334165 kVAr. Q0/local .25/local .48/coordinated .25/coordinated .48 passes 420/430/427/432/432 of 513; all preserve original sampled passes. Coordinated ratio overlap both430, only .25=2, only .48=2, neither79. Positive solar: Q0 267/297 and both coordinated 279/297. Zero solar: all policies153/216; 63 of 81 residual failed points (77.78%) for either coordinated policy. Zero-solar Q0 flags 33 under and 54 overvoltage, overlapping, no thermal or reverse export flags. These sampled failures require bidirectional P constraints (lower and upper) and chronological SOC-aware operation, not indiscriminate additional discharge. Local .25 settles296/297 positive-solar, .48 settles285/297; 216 zero-solar Q-off points are not controller settlement tests. Coordinated .48 two incomplete searches; selected feasible results remain finite-probe diagnostics, not continuous feasibility proof. Raw 9944 probe rows are reported but not independently accessed. No new AC/LP.
[Verified figure manifest](STUDY_B_B42_FIGURES_72_75_VERIFIED_MANIFEST.json).
