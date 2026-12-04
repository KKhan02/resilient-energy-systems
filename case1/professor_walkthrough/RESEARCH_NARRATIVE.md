# Latest continuation (3 December 2026)

[Stage 27](27_StudyB_Closure/) publishes figures 85–92, verified original and revised output bytes and visually reviewed. [Study B selected numerical conclusions](STUDY_B_SELECTED_CONCLUSIONS_2026-12-03.md). B49–B411 independently qualified 183,960 records in 21 annual cases. N13/14 crossed tests isolate rating from dispatch; larger transformer improves selected severe MST cases, residual N13 voltage limits remain. N6–9 sampled only. No universal hosting capacity or cost optimum. Advance matched architecture comparison and C1; no further routine B expansion.

# Current continuation (28 November 2026)

## Current Study B checkpoint, 28 November 2026

B3 paired qualification completed successfully in [pipeline 3124486343](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124486343). All four original table hashes matched exactly on the bounded replay, and the five qualification tables passed identity, limit, power-balance and matched-factor checks. The archived 1,724,842-byte numerical ZIP and eight figure files have independently verified SHA256 and repository readback hashes. The ZIP is now a permanent source, eliminating the need to repeat the B3 baseline.

Among 2,964 matched STAR/MST site-hour-condition-conductor pairs: both pass 1,042; STAR alone 561; MST alone zero; neither 1,361. Of 3,283 failed points, 441 voltage only, 1,263 thermal only, 1,418 both limits, 161 nonconvergent. Maximum power-balance residual 0.0000337846064 kW. Uniform AAC1/0 versus AAC4 recovers 261 points and loses none, with MST 79/143 reference/severe and STAR 11/28. All sampled-hour site-pass counts (of 43) are STAR AAC1/0 22/20, STAR AAC4 21/18, MST AAC1/0 19/16, MST AAC4 14/7. These describe selected critical hours, not annual failure rates.

[Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/) now records the qualified evidence. Figures 55–58 were rendered and all eight PNG/SVG bytes authenticated. Visual review found clipped left heatmap labels in 55 and clipped lower axis title in 58. Preserve originals; layout-only revisions are submitted and must pass independent readback and visual review before the active index increases from 54 to 58. Figures 56/57 are readable. The [original verified figure manifest](STUDY_B_B3_FIGURES_55_58_ORIGINAL_VERIFIED_MANIFEST.json) records the exact source.

[Stage 22](22_StudyB_Transformer_and_Conductor_Sensitivity/) adds a controlled physical sensitivity before matched PV/BESS hardware. B3.1 retains all 43 sites and 741 selected site-hours, 2 topologies, 2 joint PF/route conditions; tests 5 and 10 kVA and four conductor layouts. 23,712 logical points = 5,928 archived baseline + 2,964 exact STAR layout aliases + 14,820 new AC solves; 12 preflight solves are separate, including two archived baseline regression checks. 10 kVA and shared/leaf allocation are conditional hypotheses, not equipment approvals. No 15 kVA unless needed by the results. No annual AC, LP or physical pricing. [Pipeline 3127147250](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3127147250) submitted, not completed.


# Current continuation (27 November 2026)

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

The complete point-level paired qualification, source archive export and Python figures 55–58 are submitted in [pipeline 3124486343](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124486343). Figure index remains 54 until actual output verification. [Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/) and [B3-to-B4 decision gate](../studies/SEEDExchange_StudyB_Integration_v1/B3_TO_B4_DECISION_GATE.md) explain the implications. No annual pass, installed-cost or field feasibility assertion.

### Stage 21: first paired electrical evidence

[Stage 21](21_StudyB_Load_Only_Electrical_Feasibility/) now records the two completed five-household preflight calculations and explains why voltage, rather than transformer nameplate, can be the limiting constraint. Both converged but failed the main voltage screen (STAR 0.917796 pu, MST 0.899280 pu); these are only two reference sampled points. The original B3 CSVs were retained after a report serialization failure; the later replay completed, with paired table qualification submitted. See the newest checkpoint above. Proposed figures 55–58 will use qualified actual sampled AC tables, not these two points as an annual proxy. The earlier pooled N=5–9 gross-screen denominator is 250 unique groups, not 255; the zero exceedance result is unchanged.


## Study B continuation, 27 November 2026

Study B B1 geometry and gross annual load screening have passed exact replay qualification. The new research chapters below extend Study A without changing its published figures. The active index now contains 58 verified figures, including figures 50–58.

| Stage | Verified figures | Research question |
|---|---|---|
| [19](19_StudyB_Spatial_Groups_and_Siting/) | 50–51 | How can 35 candidate households form geographically plausible 5–15-home groups and supply sites? |
| [20](20_StudyB_Geometry_and_Loading_Tradeoffs/) | 52–54 | How do paired STAR/MST geometry, branch demand and gross transformer capacity trade off? |

The verified median cable reduction of 36.43% comes with a 43.44% median longest-path increase and 1.82 kW median peak-branch increase. At PF .98, all sampled groups of 11–15 houses exceed the gross 5 kVA demand proxy at least once; this does not establish AC overload or exclude DER solutions. The [B1 source receipt](../studies/SEEDExchange_StudyB_Integration_v1/B1_QUALIFICATION_3124248027_RECEIPT.json) and [Python figure plan](STUDY_B_FIGURE_PLAN_2026-11-27.json) underpin the next figures. The [B3 sampled AC pilot](../studies/SEEDExchange_StudyB_Integration_v1/B3_LOAD_ONLY_PILOT.md) is submitted in [pipeline 3124290063](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3124290063). Figures 50–54 are verified. The original B3 report failed serialization; the subsequent identical bounded replay completed successfully. See the newest checkpoint above.



Read [Study A conclusions and Study B gate](STUDY_A_CONCLUSIONS_AND_STUDY_B_GATE.md) and stages 16–18 after the historical narrative below. Earlier pending statements refer to their original dated checkpoint.

# SEEDExchange Case 1: research progress narrative

**El Arenal, Antioquia, Colombia | Updated for professor review, 6 November 2026**

This is a staged research discussion, not a finished design or EPM compliance study. Open the [11 ordered sections](README.md) and their 24 curated original figures in parallel. Every numerical result below is conditional on documented demand and feeder assumptions.

## 01. Community, energy resource and provisional network evidence

Thirty-five candidate properties were mapped near El Arenal. NASA POWER/pvlib-derived 2025 PV availability and independently seeded synthetic household profiles provide the annual reference. The profiles were normalized from prior work; **there are no verified individual household meters**. EPM GIS records support transformer and conductor-node topology, but physical house-service assignments, cable specifications, phases and some transformer nameplates remain unconfirmed. We distinguish provisional geographical layouts from EPM-mapped LV backbone geometry. [01](01_Community_and_Inputs/) and [05](05_Geographic_EPM_Feeder_Evidence/) show these evidence levels.

## 02. Already completed joint capacity-and-energy optimization

The initial investment research jointly optimized integer PV panel counts, battery module counts, battery power and inverter ratings with **all 8,760 consecutive hourly operation decisions**. PyPSA/Linopy used a DC-coupled PV/BESS system with cyclic storage SOC, inverter and battery efficiencies, import costs and an aggregate PCC kVA proxy. The preserved **6,840-task MILP** produced 6,820 energy-screen optimal and 20 infeasible results across 12 household configurations and five assumed transformer ratings. Original results remain read-only.

Annualized costs are based on historical equipment quotes, assumed grid import prices and a 25-year accounting model. Connection, site works and real-network losses are not fully costed. The original model's horizon has **perfect foresight**, so its SOC schedule is a planning benchmark, not an online implemented controller. [02](02_Joint_PV_BESS_Sizing/) shows investment trade-offs and [03](03_Chronological_Battery_Dispatch/) shows operation.

## 03. Independent AC tests reveal missing network constraints

An aggregate energy/PCC screening constraint cannot establish household voltage, transformer loading, line current or distribution losses. We therefore replayed the existing active-power trajectories through pandapower: first on representative radial feeders, then on geographically assumed routes, and finally on the GIS-backed LV backbone with provisional service drops. The results depend on conductor resistance, phase proxy and actual household connection data, so 'AC feasible' always means **conditional under this model**. See [04](04_Representative_Feeder_AC_Screen/) and [05](05_Geographic_EPM_Feeder_Evidence/).

## 04. Local voltage control and inverter location

Inverter connection at the transformer head, midpoint or remote feeder end changes voltage and thermal margins. The original local HIL Volt-Var and transformer Q-guard tests found that reactive support can relieve low voltage or reduce overvoltage while also increasing transformer currents and feeder losses. A thermal guard can remove an overload yet allow unwanted voltage rise. Additional **copies of the original maximum-voltage and sampled-loss plots** now appear in [06](06_Inverter_Siting_and_VoltVar/); original numerical studies remain untouched.

## 05. Coordinated Q selection and Q-ratio trade-offs

The coordinated controller searches feasible Q at each selected AC operating point and checks voltage and transformer/line loading simultaneously. In the historical **40-critical-hour** reference, 106039 required at least the *tested* Q ratio 0.25 at the head or 0.20 at the midpoint to pass all 40, under the then-current 0.97–1.03 pu screen. The 94022 midpoint reached at most 38/40. The new supplementary trade-off plot shows that raising Q beyond a useful level can increase apparent-power loading and losses without improving feasibility. [07](07_Coordinated_AC_Q_Optimization/) separates this sampled Q-search evidence from annual AC tests.

Historical Q-sweep settings are not identical to the subsequent manufacturer-SOC scenarios. Nighttime inverter reactive operation in older studies is **not manufacturer-verified**. The new annual cases disable nighttime Q. A 40-hour controller comparison cannot certify 8,760-hour feasibility.

## 06. Manufacturer battery-SOC correction

The original investment sweep used historical modelled usable battery energy. A subsequent fixed-hardware study instead enforces the Deye SE-G5.1 **20% physical minimum SOC**, retaining full-year state-of-charge chronology and the same equipment. For the selected seven-house 94022 design (26 panels, five modules, 7.6 kVA inverter), annualized energy-model cost changed from about **USD 2,772.94 to USD 2,810.01**. The approximately USD 37.07/year increment is due to the SOC operating restriction, not the later AC correction.

The corresponding twelve-house 106039 design has 41 panels, eight modules and a 12 kVA inverter. Its historical energy-only annual estimate of about **USD 4,767.83** becomes **USD 4,820.76** with the manufacturer SOC floor. The 5 kVA transformer is a **hypothetical sensitivity** for this territory, not a confirmed utility nameplate. See [08](08_Annual_AC_and_Uncertainty/) and [09](09_AC_Aware_Redispatch/).

## 07. Re-evaluating voltage criteria and completing annual AC replay

The original **0.97–1.03 pu** limit was a **strict research choice**, not an established EPM regulatory voltage band. The corrected workflow reports the **proposed 0.95–1.05 pu engineering magnitude target** separately from the national and historical EPM reference bands. Hourly balanced-proxy simulations cannot demonstrate legal compliance with measurement durations or actual phases.

At the seven-house 94022 reference, the manufacturer-SOC annual AC replay passed **8,756/8,760** hours against 0.97 pu, with minimum voltage **0.968184 pu**. However, it already passed all hours at the proposed 0.95 pu minimum. After annual feedback redispatch, the same fixed hardware passed **8,760/8,760** under the original strict band, minimum **0.970099 pu**.

The 12-house, 106039 manufacturer-SOC configuration passed **8,760/8,760** hours under the proposed **0.95–1.05 pu** band, minimum **0.955651 pu** and peak transformer loading **94.44%**. That small thermal margin requires separate robustness investigation.

In a full-year seven-house stress replay with unchanged dispatch, PF **0.90** and service multiplier **1.6**, all 8,760 hours still passed 0.95–1.05 pu. **111** hours failed the original stricter 0.97 pu floor, a consequence of the stricter research screen. The new annual voltage-duration and threshold-comparison figures are in [08](08_Annual_AC_and_Uncertainty/).

The 12-house, nine-scenario PF/service sensitivity so far covers only **96 critical hours per scenario**. The worst sampled case, PF 0.90 and factor 1.6, reached **0.94411 pu** minimum voltage and **106.86%** transformer loading. The selected hours are nighttime, so this is not complete annual uncertainty evidence.

## 08. SOC-consistent AC-aware active-power feedback

The seven-house 94022 manufacturer's schedule had four late-November hours below the strict 0.97 pu line. AC power sampling identified provisional feasible inverter P corridors at these operating points. The existing annual PyPSA model then **reoptimized all 8,760 battery charging, discharging and SOC hours with the same hardware**, not just the failing snapshots. Independent pandapower replay confirmed **8,760/8,760** strict-screen passes; the recorded modelled annual cost remained **USD 2,810.01**, with no AC-feedback incremental cost.

This demonstrates an actionable difference between static reactive compensation and **chronological active-power coordination**, but the real-grid connection and annual loss-aware economic effects still need verification. [09](09_AC_Aware_Redispatch/) links the precise manifest and original hourly trajectories.

## 09. Reusing all existing equipment investment results

The preserved 6,840-task annual investment campaign is **not being rerun**. The reuse index maps all original tasks to **6,339 distinct hardware configurations**, retaining the original objectives and failed cases. It places **1,214** into the current mapped/hardware-screen-ready annual SOC and AC queue. For hardware lacking a saved hourly trace, the fixed-hardware energy model reconstructs an 8,760-hour manufacturer-compatible operation trajectory, after which pandapower performs annual AC replay at specified PF and service-length combinations. That fixed-hardware operational solve is **new evidence**, not a new capacity-investment sweep.

The network-feasible cost/self-sufficiency frontier is **not yet complete**. Partial campaign output folders must not be counted as fully validated. The evidence-led approach and open questions are recorded in [10](10_Campaign_Equipment_Feasibility/) and [11](11_Next_Research_Decisions/).

## Remaining work

Complete the annual campaign and corrective SOC-aware feedback for failed hardware, verify battery current ratings and inverter nighttime Q support, include AC/inverter losses in economics, obtain utility transformer and service connection records, and then test outage resilience, forecast-based operation and new-household hosting. Until those are complete, all results are conditional research design evidence.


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


## Independently qualified B4.1, 29 November 2026

Pipeline 3129092070 and qualification pipeline 3129235856 (job 18466868319) passed. 10,864 new placement AC solves all converged; 252 head regressions passed within 1e-7 absolute units. Qualification used no new AC or LP. Maximum active power balance residual 0.0000266016223156 kW. Original head 4,223/5,432 (77.74%); middle 3,546/5,432 (65.28%, correcting earlier 64.58%); end 2,129/5,432 (39.19%). All-LV voltage check middle 3,445/5,432 (63.42%), end 2,129/5,432. Household-only criterion misses 101 middle points. Middle rescued 73 and lost 750; end rescued 2 and lost 2,096. All-LV overvoltage flags middle 1,813, end 3,178; undervoltage 1,123 and 1,158; transformer overload 15 each, no line overload or reverse export. Flags overlap. These are fixed-P, Q=0, matched diagnostic points at three exact cohorts, not annual rates, site approval, independent population samples or grounds to reject hardware. Middle and end remain candidates for controlled Q/P and annual analysis. Prioritize actual B4 hourly archive recovery and loss-aware chronological operation; no repeat of the 18 LPs merely to recover artifacts.

## Stage 25 | Reactive-power control

B4.2 compact-only qualification passed: 171 selected configuration-hours, 513 Q0 regressions, 2565 matched policy points; max balance residual 0.000010125155226609062 kW and max settled local residual 0.0012294391330334165 kVAr. Q0/local .25/local .48/coordinated .25/coordinated .48 passes 420/430/427/432/432 of 513; all preserve original sampled passes. Coordinated ratio overlap both430, only .25=2, only .48=2, neither79. Positive solar: Q0 267/297 and both coordinated 279/297. Zero solar: all policies153/216; 63 of 81 residual failed points (77.78%) for either coordinated policy. Zero-solar Q0 flags 33 under and 54 overvoltage, overlapping, no thermal or reverse export flags. These sampled failures require bidirectional P constraints (lower and upper) and chronological SOC-aware operation, not indiscriminate additional discharge. Local .25 settles296/297 positive-solar, .48 settles285/297; 216 zero-solar Q-off points are not controller settlement tests. Coordinated .48 two incomplete searches; selected feasible results remain finite-probe diagnostics, not continuous feasibility proof. Raw 9944 probe rows are reported but not independently accessed. No new AC/LP.
[Stage 25](25_StudyB_Reactive_Power_Control/). Annual trajectory recovery remains blocked.


## Stage 28 | Annual matched architecture comparison

ARCH02 qualified 70,080 converged annual AC records across eight selected configurations and 288 exact sampled regressions. Same N12 cohort, 40 panels, 8 battery modules, 12 kW DC/12 kVA inverter, T5, fixed proportional schedule and Q0. Severe MST centralized/clustered/Hybrid A/Hybrid B fail 115/81/83/113 hours; clustered rescues34 without new failures, reduces losses143.958kWh (143.646 feeder). Reference MST clustered rescues2; both severe STAR cases pass, clustering increases losses94.623kWh. Annual savings at historical 0.29 USD/kWh do not include added site/BOS/cable/protection costs. No islanding claim. Figures93–97 exact original Python outputs, 15 hashes and 10 ZIP member CRC checks, visually inspected; event overlap at annual scale, counts from signed tables. [Stage 28](28_Architecture_Annual_Comparison/). No new AC/LP during figure generation.


## Stage 29 | Chronological reserve

Matched severe MST N12 T5 40p/8 modules/12kW DC/12kVA. Fixed-total redistribution could not resolve any residual within frozen SOC; nighttime reserve probes found passing equal allocation for all81 individually. Exact-target annual LPs preserve energy KPIs; annual AC violations 115 centralized→81 clustered→12 first reserve→2 final reserve. Independent audit35,040 rows,17,047 unchanged and93 target regressions. H25 two remaining evening undervoltages, minimum .949006pu, tighter .97 hours794→811 vs original clustered. No forced all-pass, no causal or outage claims. Figures98–102 exact runner outputs, 15 SHA/10 CRC, five visually reviewed. [Stage29](29_Chronological_Reserve/). [Conclusions](ARCH03_SELECTED_CONCLUSIONS_2026-12-04.md).


## Stage 30 | Causal reserve and resilience

WP1-aligned fixed causal SOC reserve20/40/60%, matched N12 severe MST. Independently qualified 26,280 normal policy rows,26,211 conditional 24h event replays and26,280 reconstructed AC rows (2071 unique new solves +6 regressions;92.12% annual duplicate solves avoided). Conditional mean ENS12.993/9.032/6.324kWh; annual violations82/84/147, overload22/22/31, added PCC cost0/417.97/1027.10 USD/a. No feasible fixed policy, no actual outage probability, islanding or tariff claim. Figures103–107 exact15 SHA/10 CRC, visual pass; 107 active. [Stage30](30_Causal_Reserve_and_Resilience/). [Conclusions](ARCH04_SELECTED_CONCLUSIONS_2026-12-04.md).
