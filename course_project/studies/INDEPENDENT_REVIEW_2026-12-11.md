# Independent review: SEEDExchange transformer-constrained course project

11 Dec 2026 · Reviewer: Claude (read-only, for Khuzaim) · Repo `KKhan02/resilient-energy-systems`, branch `course/transformer-constrained-2026-12-07`, reviewed at HEAD `586fb14a`, updated to `58e42107` (CR08D4 publication). Read-only review; no repository changes made during the review.

> **Evidence state:** this review reflects the branch at `58e42107` (11 Dec 2026, 15:52 CET). Later commits (FA5.x stages, 12–13 Dec) were not reviewed. Same text as `projects/seedexchange/COURSE_INDEPENDENT_REVIEW_2026-12-11.md` in the Context pool repository.

## 1. Executive summary and overall assessment

**Overall:** The computational core of the course project is careful, unusually well-provenanced and, where I could check it, numerically correct. Every annual and portfolio figure I recomputed from the published summaries reproduced to the stated precision (Section 5). The project is **not yet ready for academic submission**: there is no course report and no course figure in `course_project/report/` or `course_project/figures/`, and several framing issues would not survive examination unless they are written down explicitly.

**What the evidence supports (A0/A1 STAR, reference condition, export enabled):**

- Grid-only community imports 66,720 kWh (A0) / 66,658 kWh (A1) for 64,532 kWh demand (≈ 3.4 % network losses).
- Transformer-constrained PV alone (4 × 5.22 kWp + 1 × 3.045 kWp) cuts imports by about 31 %, to 46,339 / 45,763 kWh, exporting 7,345 / 6,829 kWh.
- Adding the frozen battery modules (13 for A0, 11 for A1) cuts imports by about 40 % against grid-only, to 39,710 / 39,782 kWh, and nearly removes export (419 / 578 kWh).
- Battery value splits sharply by households per transformer. On the lightly loaded territories (4–5 homes) a battery mainly raises self-supply. On the heavily loaded ones (8–12 homes on 5 kVA, 6 on 3 kVA) PV is almost fully absorbed by daytime load, and the battery's real job is relieving the transformer at peak demand.
- **The existing network fails the screens without any PV or battery.** Under the modelled demand, grid-only peak transformer loading reaches 123.9 % (A0_106039), 113.9 % (A1_106039), 109.1 % (A1_113699) and 102.5 % (A0_94022). That is the single most important interpretive fact in the study, and it has to be framed as a data or physical question (Finding F2), not left in a results table.
- With the frozen design, A1 passes all five territories in the reference condition and 3/5 in the severe condition. A0 passes 3/5 in both.
- 24-hour outage adequacy is **limited by energy, not by the battery**: mean community energy served is about 46–47 %, and no full-community 24 h coverage is found under either assignment. Daily PV on a 5.22 kWp territory (≈ 16.5 kWh AC) covers about 3.2 households at 1,898 kWh/year each, so adding battery modules (CR08D) can't change the headline conclusion for 8–12-home territories. The new CR08D4 result for A0_106039 confirms this: mean ENS falls only from 41.3 to 35.6 kWh, with zero full-24 h events and unchanged connected failures.
- The battery-only economics are negative even at the unsubsidised 1,062.8 COP/kWh tariff: −1.97 M COP/year (A0) and −1.47 M COP/year (A1). Since the subsidised estrato 1–2 tariffs are lower, the sign of that conclusion is robust.

**Academic assessment:** The methodology and evidence base are strong enough for a well-graded course project once the report is written. It's well above typical course depth in reproducibility; it's weaker in synthesis. The main risks are (i) **scope and effort drift**: about 90 workflow scripts and 60+ pipelines, with ongoing CR08D sensitivity runs still consuming time while no report exists; (ii) **binary feasible/infeasible labels** resting on zero-margin screening limits; and (iii) A1 and STAR being presented without saying plainly that they are proposed, uncosted reconnections. None of these needs new simulation to fix.

## 2. Reconstructed course objectives and scope boundary

**Research question (reconstructed from `config/course.json`, the live handover and `COURSE_CLOSEOUT_2026-12-09.md`):** For a grid-connected rural community at El Arenal, San Rafael (EPM circuit 221-12), what do grid-only, PV-only and PV+BESS configurations achieve when each existing distribution transformer is treated as an independent sizing unit? The inverter operating limit is fixed to that transformer's rating (5 or 3 kVA). The question covers annual energy, annual AC network feasibility, conditional 24 h upstream-outage adequacy and economics, under two household-to-transformer groupings (A0, A1) and two export policies.

**Inside the boundary (all present in the evidence):**

- 34 synthetic households (H08 on support transformer 98380 excluded), 64,532 kWh/year, 2025 NASA POWER hourly (LST) resource.
- Five independent territories: 94022, 106039, 85398, 92395 (5 kVA) and 113699 (3 kVA). Portfolio sums are bookkeeping only; STAR and MST at 92395 are mutually exclusive and never added.
- Fixed PV of 12 × 435 W at 5 kVA and 7 × 435 W at 3 kVA. Discrete 5.12 kWh modules, 20 % physical SOC floor, reserve levels R20/40/60, HOLD and RELEASE strategies, no grid charging and no battery export.
- Surplus export as the primary case, with a matched zero-export comparator.
- Reference (PF 0.98, route factor 1.0) and severe (PF 0.95, route factor 1.6) network conditions.
- One upstream-outage stressor: conditional 24 h energy adequacy from the actual pre-hour SOC, plus sampled static island AC with an ideal grid-forming source.
- Desk-level hardware, protection and cost evidence screens (CR06D/E, CR07A) with explicit open gates.

**Outside the boundary (not penalised in this review):** PV expansion, transformer reinforcement, LV network optimisation or new construction, critical or deferrable load splits, household earthing remediation, fault and protection coordination studies, dynamic/EMT stability, black-start proof, forecasting/MPC (Case Study 2), and probabilistic reliability indices.

**Two boundary questions the report must answer explicitly:**

1. *Is A1 inside scope?* Only as a hypothesis. The data label it `UNVERIFIED_GEOGRAPHIC_HYPOTHESIS`. It reconnects three households (H03 and H06 to 113699, H13 to 85398), which is a physical LV change, and that change is neither costed (`LV01` blank) nor approved. Present A1 as a sensitivity of membership, not as a recommended configuration, unless the reconnection is stated as a precondition.
2. *Is CR08D (extra modules to protect an emergency reserve) inside scope?* It sits inside the letter of the scope, since it is discrete battery sizing, but it is not needed to answer the course question. Treat it as an optional sensitivity and report it, if at all, as a short subsection.

## 3. Research-stage inventory

| Stage | Status | Evidence (pipeline / commit) | Nature of claim |
| --- | --- | --- | --- |
| CR00 / CR00B source snapshot and legacy regression | Completed | `source_snapshot/v1`, source commit `70d2f450` | Provenance and parity |
| CR01A coverage, CR02 fixtures | Completed | 3165273131, 3165405921 | Inputs and unit checks |
| CR03A/B discrete energy screen (0–4 modules) | Completed | 3165454978, 3165663178 | Perfect-foresight LP, **not AC-validated** |
| CR04 grid-connected AC correction campaign | Closed 8 Dec | 3169935208; `report/CR04_…CLOSEOUT` | Superseded in part by CR08B (see F6) |
| CR05 causal reserve controllers, CR05D all-geometry replay | Completed | 3171628219 … 3175967445 | Candidate evidence |
| CR06A–C conditional outage energy, bounded static island | Completed | 3174773386, 3174857931, 3177473642 | Conditional; ideal GFM |
| CR06D hardware / CR06E protection | Desk screens | `studies/CR06D_…`, `CR06E_…`, 13 gates OPEN | Acknowledged limitations |
| CR07A cost review / CR07B economics screen | Completed (prices OPEN) | `config/CR07A_…csv`, `results/cr07b_screen_2026-12-10` | Illustrative only |
| CR08A selection freeze | Completed | `config/CR08A_PLAN.json` (51 pins) | Feasibility-first, not an optimum |
| CR08B final annual replay, 100 trajectories | **Completed, qualified** | 3178424297 … 3180542882; B06 `087f0785` | 876,000 converged hours; 50 feasible |
| CR08C1 consolidation | Completed | `e6c2a46f` | 40 portfolio / 192 economic rows |
| CR08C2a final-SOC outage energy | Completed, qualified | 3180845929, `e8bdbe69` | 873,700 events, energy-only |
| CR08C2b sampled island AC | Completed, qualified | 3180918602, `eda88d5f` | 572 selected events, 3,541 snapshots; conditional |
| CR08C3 integration, CR08C4 reserve trade-off | Completed | stored-data joins | No new AC/LP |
| CR08D1–D3 protected reserve (A1_113699, A1_106039, A1_94022) | Completed, qualified | 3181146818, 3181573105, 3185643999 | Optional sensitivity |
| CR08D4 (A0_106039) | **Run complete; owner readback pending** | 3186267587 success; publication `58e42107` (15:52 CET) | Summary read in this review only |
| CR08D5 (A0_94022), recovery, CR08D island AC | Pending | — | Optional |
| Course figures | **Not started** (README only) | `figures/README.md` | — |
| Course report | **Not started** | `report/README.md` | — |
| Field/vendor/EPM gates (13) | Open | `config/CR06E_EVIDENCE_GATES.csv` | Outside course to resolve; must be listed |

The first CR08D4 attempt (pipeline 3186195692) failed in Git checkout, which is an infrastructure failure, not a numerical one. The retry succeeded after the fetch-retry change in `.gitlab-ci.yml` at `586fb14a`.

## 4. Detailed technical findings

### A. Objectives and scope discipline

The frozen comparison (CR08A to CR08C) answers the assignment: three configurations × two assignments × five territories × two export policies × two network conditions, with annual AC replay and conditional outage replay. A defensible conclusion is reachable now, without resolving hardware SKUs, protection or field gates, as long as those are reported as open preconditions.

The complexity is out of proportion to the deliverable. The workstream has about 90 scripts in `workflows/`, more than 30 result folders and a multi-layer qualification protocol (signed receipts, publication readback, scalar/vector parity). That gives excellent provenance, but it has used the time the report needed. CR08D (protected emergency reserve) began after CR08C had already produced a complete answer, and on 11 December it was still running site by site while `report/` and `figures/` stayed empty. **Essential:** synthesis, framing and figures. **Optional:** CR08D5, recovery runs, extra island AC.

### B. Demand, resource and network data

- **Demand is synthetic and homogeneous in annual energy.** Every territory's demand divides exactly by 1,898 kWh (for example 22,776 / 12, 11,388 / 6, 9,490 / 5), so each household has the same annual energy and diversity comes only from the hourly shape. `model_assumptions.json` labels the load "synthetic, fixed seed/profile mapping, not measured". This is acceptable for a course project but has to be stated as a limitation, because the transformer overload results depend directly on peak coincidence in these synthetic profiles.
- **Resource:** NASA POWER hourly 2025, `time_standard: LST` (metadata in `source_snapshot/v1/case1/data/…metadata.json`). Spot rows show irradiance starting at 06:00 and peaking around 11:00–12:00, which is consistent with Colombian local time (UTC−5, no DST), so there is no timezone shift. Specific yield is 1,214.3 kWh/kWp, identical for 5.22 and 3.045 kWp (a single shared normalised profile) and plausible for Antioquia.
- **Membership:** A0 and A1 are both unverified. In `data/paired_house_transformer_assignments.csv`, A0 is `PROVISIONAL_ORIGINAL` and only 3 of 34 houses (H12, H17, H30) are `user_definite`; the rest are `probable`, `possible`, `unverifiable` or `scenario_assumption`. A1 is `UNVERIFIED_GEOGRAPHIC_HYPOTHESIS` and changes exactly three houses. Calling A0 the "original" or "existing" grouping overstates the evidence; "provisional mapped" is accurate.
- **A1 isn't load balancing.** As a nearest-transformer rule it moves two homes onto the 3 kVA unit, which turns 113699 from grid-only feasible (A0, 72.4 % peak) to overloaded (A1, 109.1 %), while relieving 94022 (102.5 % to 82.9 %). The report should say this, because it explains why A1 looks better at portfolio level for reasons unrelated to geography.
- **Network data:** transformer kVA ratings and coordinates come from EPM (`transformers_evidence.csv`, 29–31 Oct 2026). Impedances (vk 3 %, vkr 1.8 %), LV routes and phase assumptions are proxies, and STAR/MST at 92395 are proposed geometries. All of this is correctly flagged in the handover and gates; it needs a single clear table in the report.

### C. Transformer-constrained sizing

- **DC/AC nameplate.** 12 × 435 W = 5.22 kWp (DC/AC 1.044) and 7 × 435 W = 3.045 kWp (1.015). This is consistent with the rule N = ceil(S_trafo / 435 W), and the report should state it as the sizing rule. It has **no numerical consequence** in the model: curtailed PV in every export-enabled PV-only and PV+BESS run is ≤ 1.5×10⁻¹⁴ kWh, so inverter clipping never binds (5.22 kWp × 0.95 = 4.96 kW < 5 kVA, and the NASA profile never reaches STC). The unapproved DC/AC distinction can therefore be recorded as a documented assumption with zero effect on results, subject to string and MPPT checks on the real inverter.
- **The transformer constraint binds on import, not on export.** Peak reverse-flow loading in PV-only export cases is 69–78 %. The binding constraint is evening demand, so the "transformer-constrained" principle effectively sets PV size by a rating that PV itself never stresses. This deserves one paragraph in the discussion.
- **The battery-sizing result exists but hasn't been synthesised.** CR03A (perfect-foresight energy screen, 0/1/2/4 modules) shows the bifurcation clearly. For A0_106039, imports go from 16,777.6 to 16,766.5 kWh across 1→4 modules (self-supply 26.3 % to 26.4 %), and B0 is infeasible because demand alone breaks the 5 kVA envelope in 27 hours. For A0_85398, self-supply rises 39.7 → 57.2 → 69.7 → 76.1 % for 0/1/2/4 modules. The frozen module counts (A0: 3/2/2/3/3, A1: 1/1/3/3/3) were then chosen lexicographically by fewest failures, then imports, then lower reserve, among historically studied 1–3 modules (CR08A). That's defensible, but it's a feasibility-first selection, not an economic optimum, and the report must say so and show the CR03A curves as the sizing evidence.
- **Controllers differ by territory.** RELEASE R60 (current-state support controller) applies at the heavily loaded sites; HOLD R20 causal PV-first applies at the lightly loaded ones. Cross-territory comparisons therefore mix controller families, so name the controller in every comparison table.
- **Independence of territories** is preserved throughout: five independent PCCs, portfolio rows are sums, and STAR/MST are never added together (verified in `portfolio_summary.csv`).

### D. Chronological dispatch and AC feasibility

- Energy conventions are sound and closed (Section 5): PV-first, charge only from PV surplus, discharge only to local deficit, no simultaneous import and export, cyclic SOC, a single DC bus with η_inv = 0.95 and η_bat = 0.9747 each way. Hourly residuals in the summaries are ≤ 2.4×10⁻⁵ kW.
- AC replay via pandapower converged in all 876,000 final hours. Losses (≈ 3.4 % of demand) and reactive losses (dominated by transformer magnetising) are plausible.
- **Zero-margin feasibility.** "Feasible" BESS cases sit at 99.98–99.999 % peak transformer loading and 0.94999930–0.95002 pu minimum voltage. One of them, A1_94022 at 0.9499993 pu, passes only because of the 10⁻⁶ numerical tolerance. This is the AC-aware support controller tracking the model's own limit: B02 alone used 19,598 controller AC calls. The final replay is computationally independent but uses the **same network model and proxies** as the controller, so it doesn't validate the model. A field controller would need a transformer-side measurement and would not know household loads or network impedances exactly.
- **The limits are screens, not physical or regulatory boundaries.** A hard 100 % hourly transformer limit is conservative: IEC 60076-7 explicitly gives guidance for loading oil-immersed transformers above nameplate. 0.95 pu is tighter than the ±10 % user supply band that CREG material states. Conversely, an 80–90 % planning loading, the convention used earlier for Case 1, would turn most "feasible" BESS cases into failures. The binary feasibility labels are therefore extremely sensitive to the chosen threshold. Report failed hours as **screen exceedances**, with a margin table.
- **Negative outcomes are reported honestly:** 3,447 failed trajectory-hours, A0_106039 and A0_94022 failing in the reference condition even with BESS (14 and 5 h), and MST severe at 0.927 pu. Good practice; keep them in the report.

### E. Outage adequacy and protected reserve (CR08B/C/D)

- **Method:** 8,737 non-wrapping 24 h starts per trajectory from the actual pre-hour SOC, no precharge, no grid charging, full household load, 20 % floor. GFL means zero service (no local source); GFM is an ideal energized proxy. This is correctly framed. One wording issue: a mean ENS taken equally over all start hours *is* an expectation under a uniform start-time assumption, so say that instead of "not probability".
- **Results:** STAR BESS mean energy served is 46.19 % (A0) and 47.19 % (A1) in the reference condition, and full community 24 h coverage is zero under both. That is consistent with the energy ceiling computed in Section 5: the shortfall is set by PV energy and household count, not by battery size.
- **HOLD vs RELEASE (CR08C4):** all 40 matched pairs show RELEASE reduces connected failures but raises outage ENS. This is a clear, physically intuitive trade-off and one of the project's best findings.
- **CR08D, extra battery energy versus power.** Fixed versus expanded port shows a negligible difference (A1_106039: ENS 37.040 vs 37.041 kWh; continuous prefix 2.32 vs 2.76 h), so the outage limit is energy, not port power. Effects of +1/+2 modules by site:
  - A1_113699 (6 homes, 3 kVA): ENS 19.79 → 17.76 kWh.
  - A1_106039 (11 homes): 39.12 → 37.04 kWh.
  - A1_94022 (8 homes): 19.30 → 14.11 / 13.30 kWh; full-coverage starts 6 → 88 / 419 of 8,737.
  - A0_106039 (12 homes, **new CR08D4**, summary at `58e42107`): 41.28 → 35.61 / 35.58 kWh, zero full-24 h events, connected failures unchanged (14 reference, 83 severe).
- **CR08D trade-off.** +1 module can *increase* grid imports, because the protected and releasable budgets squeeze the normal window: A1_94022 zero-export M4 is 9,945.6 vs 9,840.0 kWh. The handover explains this correctly. In short, extra energy helps outage adequacy only where daily PV surplus exists to recharge it, and it never fixes connected failures at the overloaded sites.
- **Island AC (CR08C2b):** 572 deliberately selected events (extremes), 20 reached full 24 h, and the first failures are mostly energy or DC port (418), then kVA (30), voltage (4) and no source (100). These are sampled conditional checks with an ideal 1 pu source; they cannot be generalised into frequencies, and the project doesn't try to. That's appropriate. No islanding, black-start, protection or restoration capability is claimed, which is correct.

### F. Economics and implementation

- The economics are an **incremental battery-only screen**: savings at import 1,062.8 COP/kWh, minus lost export at 500 COP/kWh, minus 426,951 COP/module/year. I reproduced the lifecycle figure exactly: 4.8 M COP, 6 %, 25 years, replacement in year 20, linear salvage. Excluded: BOS, installation, protection, metering, LV work, O&M. No whole-system comparison of grid-only vs PV-only vs PV+BESS exists, although the brief's storyline calls for an "economic comparison".
- **Tariff choice.** 1,062.8 COP/kWh is the unsubsidised rate. 1,898 kWh/year is 158 kWh/month per household, near the 130/173 kWh subsistence thresholds, so estrato 1–2 users would mostly pay 454–568 COP/kWh. Savings are therefore overstated about 2× for subsidised users. Because the result is already negative at the high rate, the conclusion holds; state it as a bound.
- Prices are listings and proxies (`CR07A_COMPONENT_COST_REVIEW.csv`, all OPEN), and the 3 kVA hybrid inverter and exact battery SKU are unresolved. This is correctly treated as modelled rather than installed cost.
- Implementation limits are well identified in CR06D/E: per-module 2.24 kW at 44.8 V × 50 A, a 5.376 kW device port, an inverter rated 5 kW / 5.5 kVA, a 6.5 kW PV input, a split-phase 120/240 V assumption, and 13 open EPM/vendor gates. That's adequate for the course. Earthing remediation and fault modelling are correctly excluded.

### G. Numerical verification and reproducibility

- **Strengths:** an immutable snapshot (`source_snapshot/v1`, 38 paths, pinned commit), SHA and byte manifests for every publication, scalar/vector parity fixtures (112 per CR08D run; 1,018 in C2a), and a 51-pin frozen plan.
- **Gap:** no party other than the runner has recomputed any hourly archive. Every "independent readback" checked metadata and summaries; the raw ZIPs were "not independently decompressed" (stated in each handover). This review has the same limitation. One offline recomputation of a full trajectory from its ZIP would close it cheaply.
- **Stale flags:** `config/course.json` and `model_assumptions.json` still say `scientific_runs_authorized: false`; `tests/README.md` says tests must be added before runs, but fixtures actually live inside the workflow scripts; `SOURCE_MANIFEST.json` status still reads "numerical equivalence not yet qualified". The CR08D3 and CR08D4 outputs are published under `results/cr08d2_pipeline_*`. These are minor, but an examiner will notice them.
- CI success is not taken as scientific proof in the handovers, which is good. The one CR08D4 failure was a transport problem (shallow clone EOF), correctly separated from numerical failure.

### H. Figures and report

There are no course figures and no course report. The only file in `report/` is the 8 December CR04 closeout, and it contains claims that CR08B later contradicts: "all ten reference geometry schedules hard-limit feasible", which was perfect foresight, whereas the causal final shows 19 A0 reference failures. The storyline requested in the brief can be built entirely from existing results; Section 7 lists the essential figure set.

## 5. Independent numerical spot checks

All checks were recomputed in this review from published CSVs at the stated commits, not taken from handover text.

| # | Check | Source | Result |
| --- | --- | --- | --- |
| 1 | Household totals: A0 and A1 counts per territory sum to 34; H08 excluded | `config/course.json`, assignments CSV | 10+12+4+4+4 = 8+11+6+5+4 = 34 ✓ |
| 2 | Annual demand per household | `cr08c_consolidation/annual_summary.csv` | All territories = 1,898.00 kWh/hh; 34 × 1,898 = 64,532 ✓ |
| 3 | PV specific yield | same | 6,338.705 / 5.22 = 3,697.578 / 3.045 = 1,214.31 kWh/kWp ✓ |
| 4 | DC/AC energy balance, A0_85398 REF BESS_EXPORT | same | AC from inverter 5,880.0618 kWh; predicted (PV − W/η_b + W·η_b) × 0.95 = 5,880.0618; residual 0.0000 ✓ |
| 5 | PCC loss reconciliation, same row | same | (PCC imp − exp) − (scalar imp − exp) = 315.338 vs loss 315.344 kWh (0.006 residual) ✓ |
| 6 | Failed trajectory-hours total | 100 rows | 3,447 ✓ |
| 7 | Feasible trajectories | 100 rows | 50 ✓ |
| 8 | Portfolio imports, STAR REF BESS_EXPORT | territory rows vs `portfolio_summary.csv` | A0 39,710.253; A1 39,782.266 kWh ✓ |
| 9 | Portfolio modules and failed territory-hours | same | 13 / 11; REF 19 / 0; SEV 187 / 5 ✓ |
| 10 | Lifecycle proxy | CR07B parameters | 4.8 M COP, 6 %, 25 y, replacement y20, linear salvage → 426,951.07 COP/module/yr ✓ |
| 11 | Battery-only net economics | portfolio rows | A0 −1,968,469; A1 −1,465,865 COP/yr ✓ |
| 12 | Outage ENS ↔ served-% consistency | CR08C2a means | 95.147/(1−0.46187) = 176.81 kWh/day = 64,532/365 ✓ (A1 likewise) |
| 13 | Energy ceiling for 24 h outage | derived | 5.22 kWp: 16.50 kWh/day AC average ÷ 5.20 kWh/hh/day = 3.17 households → full-day coverage impossible on average for 8–12-home territories ✓ consistent with CR08C/D |
| 14 | CR08D3 protected-floor arithmetic | `cr08d2_pipeline_3185643999/summary.csv` | M4: 4 × 0.229 + 6.144 = 7.060; normal floor 13.204; window 4.096 kWh ✓ |
| 15 | CR08D3 headline values vs handover | same | ENS 19.2975 / 14.1094 / 13.2985; imports 9,840.036 / 9,945.554 / 9,800.632; full starts 6 / 88 / 419 ✓ |
| 16 | Inverter clipping never binds | all export rows | curtailed PV ≤ 1.5×10⁻¹⁴ kWh ✓ |
| 17 | Perfect-foresight vs causal | CR03A vs CR08B | A0_106039 B0 infeasible in screen (27 h); causal final A0 REF BESS 14 failed h, documented contradiction with the CR04 closeout claim (F6) |

Not checked: hourly ZIP contents, pandapower network construction line by line, island AC fixture internals, the CR05 controller code.

## 6. Findings register

Type key: **VE** = verified error or gap; **CE** = concern requiring evidence or clearer framing; **AL** = acknowledged limitation (adequately disclosed in project records).

| ID | Severity | Type | Finding | Evidence (path, commit) |
| --- | --- | --- | --- | --- |
| F1 | **Critical** | VE | No course report and no course figures; submission not possible in current state | `course_project/report/README.md`, `figures/README.md` @ `58e42107` |
| F2 | **Major** | CE | Grid-only baseline fails the transformer screen in 4 of 10 cohort cases (up to 123.9 %); CR03A flags 3 cohorts infeasible on demand alone. Root cause undetermined: provisional membership, synthetic peak coincidence, or real overload. It reframes the battery as transformer relief | `results/cr08c_consolidation_2026-12-10/annual_summary.csv` (`e6c2a46f`); `results/cr03a_pipeline_3165454978/annual_summary.csv` |
| F3 | **Major** | CE | Binary feasibility rests on zero-margin screens (100 % hourly loading, 0.95 pu, 10⁻⁶ tolerance); results are highly threshold-sensitive and not regulatory limits | same; `config/model_assumptions.json` |
| F4 | **Major** | CE | A1 and STAR/MST are proposed, unverified, uncosted reconnections; A0 is itself provisional (3/34 definite). Any A1-favourable statement needs a stated precondition | `data/paired_house_transformer_assignments.csv`; `CR07A_COMPONENT_COST_REVIEW.csv` LV01 |
| F5 | **Major** | CE | Controller and validator share one network model; "independent AC replay" is computational, not model, independence; field realisability needs measurement | `handover/CR08B.md` (B02 19,598 controller AC calls) |
| F6 | Moderate | VE | CR04 closeout in `report/` claims all reference schedules feasible (perfect foresight); superseded by CR08B causal result (A0 REF 19 failed h) | `report/CR04_GRID_CONNECTED_CLOSEOUT_2026-12-08.md`; `cr08c4_reserve_2026-12-10/frozen_candidate_vs_final.csv` |
| F7 | Moderate | CE | Battery sizing presented as frozen selection, not as sizing evidence; mixed controllers across territories | `studies/CR08A_SELECTION_2026-12-10.md`; CR03A summary |
| F8 | Moderate | CE / AL | Economics battery-only, unsubsidised tariff, no whole-system comparison | `results/cr08c_consolidation_2026-12-10/README.md`; CR07A CSV |
| F9 | Moderate | CE | No independent recomputation of any hourly archive by a party other than the runner | every CR08 handover ("not independently decompressed") |
| F10 | Moderate | CE | Scope and effort drift: CR08D continues while synthesis is absent; CR08D cannot change headline outage conclusion (energy ceiling) | `handover/CR08D.md`; CR08D4 summary @ `58e42107` |
| F11 | Minor | CE | "Not probability" wording for uniform-start mean ENS | `studies/CR08C2A_METHOD_2026-12-10.md` |
| F12 | Minor | AL | Homogeneous annual demand (1,898 kWh/hh) | consolidation summary; `model_assumptions.json` |
| F13 | Minor | VE | Stale flags and naming: `scientific_runs_authorized:false`, tests README, SOURCE_MANIFEST status, CR08D3/D4 under `cr08d2_*` | `config/course.json`; `tests/README.md`; `SOURCE_MANIFEST.json`; `results/` |
| F14 | Info | AL | DC/AC nameplate difference unapproved but numerically inconsequential (no clipping) | export rows, curtailed PV ≈ 0 |
| F15 | Info | AL | 13 field/vendor/EPM gates open; island, black-start and protection not claimed | `config/CR06E_EVIDENCE_GATES.csv` |
| F16 | Info | — | CR08D4 first attempt failed in Git transport, not numerics; retry passed | pipelines 3186195692 (failed), 3186267587 (success) |

## 7. Corrective action plan, readiness and remaining work

### 7.1 Corrective actions (no new simulations unless stated)

| Finding | Action | Effort |
| --- | --- | --- |
| F1 | Write the report now on the frozen CR08B/C evidence; produce the figure set in 7.3 | Main remaining task |
| F2 | Add a "baseline network state" section: grid-only loading per territory, households per kVA, the CR03A envelope-violation hours, and the three explanations (membership, synthetic peaks, real overload) without choosing one. Recommend EPM metering at 106039/94022 as the deciding evidence | Text + 1 figure |
| F3 | Rename "failed hours" to "screen exceedance hours". From the existing hourly archives (post-processing, no new AC), tabulate hours above 90/95/100/110 % loading and below 0.95/0.93/0.90 pu per cohort. Cite IEC 60076-7 for overload and the applicable CREG/EPM band for voltage | Post-processing |
| F4 | Relabel A0 "provisional mapped" and A1 "hypothetical nearest-transformer reassignment (3 houses)"; state that A1 and STAR require uncosted, unapproved LV works | Text |
| F5 | One paragraph: controller-in-the-loop with the same network model; field equivalent needs transformer CT/metering and margin; list as a limitation | Text |
| F6 | Mark the CR04 closeout "superseded by CR08B for reference feasibility" or move it out of `report/` | Trivial |
| F7 | Present CR03A import/self-supply curves vs modules per territory as the sizing result; state CR08A selection rule; name the controller in all tables | 1 figure + text |
| F8 | Re-run the existing economics join at the estrato 1–2 tariffs (454.2, 567.75) alongside 1,062.8 and a zero-export-credit case; add an indicative whole-system CAPEX table with blanks kept blank | Post-processing |
| F9 | Decompress one archive offline (suggest A0_85398 REF BESS_EXPORT) and recompute the annual energy balance, PCC imports and peak loading independently of the runner | ~1 h |
| F10 | Stop CR08D after the CR08D4 readback; report CR08D1–D4 as a short sensitivity; leave CR08D5, recovery and extra island AC out of the submission | Decision |
| F11–F13 | Wording fix; one-line demand limitation; clean stale flags and folder naming in a documentation-only commit | Trivial |

### 7.2 Report and presentation readiness

**Not ready.** The evidence is ready; the narrative isn't. Every number the storyline needs already exists in `cr08c_consolidation`, `cr08c3_integrated`, `cr08c4_reserve` and `cr03a`. Estimated work is writing plus about 10 figures. Presentation readiness follows the report.

### 7.3 Essential figure set, following the requested storyline

1. Site map: five transformers, 34 houses, A0 links and the three A1 moves (coordinates are in the assignments and transformer CSVs).
2. Demand and resource: monthly PV AC vs demand per territory; typical-day profiles.
3. Baseline network state: grid-only peak loading per territory, A0/A1, with households per kVA.
4. Sizing curves: CR03A imports or self-supply vs 0/1/2/4 modules per territory, showing the bifurcation.
5. Annual energy: grid / PV / PV+BESS imports and exports, A0 vs A1, both export policies.
6. Feasibility matrix: territory × variant × condition, screen-exceedance hours (heatmap).
7. Margins: peak loading and minimum voltage per cohort against 90/100 % and 0.95/0.90 pu lines.
8. Outage adequacy: energy served by territory and start month, with the PV energy ceiling marked.
9. HOLD vs RELEASE: connected exceedances vs outage ENS (40 pairs).
10. Battery economics: savings, lost export and lifecycle cost at three tariff levels.

Optional: CR08D increments (ENS and imports vs +modules for four sites).

### 7.4 Essential work before submission

1. Verify the CR08D4 publication (`58e42107`) metadata and update the handover, then freeze evidence.
2. Post-processing for F3 and F8, plus one independent recomputation (F9).
3. Figures 1–10.
4. The report: methods with explicit assumption table, results, limitations (gates F15, synthetic demand, proxies), and conclusions stated at the strength the evidence supports.
5. Documentation hygiene (F6, F13).

### 7.5 Optional extensions to keep outside the course

CR08D5 and protected-reserve portfolio aggregation; post-outage recovery runs; further island AC; PV expansion or transformer reinforcement; costing and routing of A1/STAR LV works; critical-load or deferrable-load splits; dynamic/EMT, black-start and protection coordination; household earthing; stochastic outage frequency and reliability indices; forecasting/MPC (Case Study 2); measured-demand campaign and multi-year weather.

## 8. Final judgment

**Have the course objectives been met?** *Computationally, yes. As an academic submission, not yet.*

The agreed comparison exists in full, chronologically simulated with AC replay for every hour and stress case, alongside a conditional outage assessment, reserve-strategy trade-offs and an illustrative battery economics screen. It retains negative outcomes and is honest about field gates. Where I could check the numbers, they reproduce exactly. The central conclusions are scientifically defensible **if** they are worded as follows:

- Under the modelled demand, several existing 5 kVA and 3 kVA transformers are already at or beyond their screening limit before any PV is added. Transformer-constrained PV cuts community imports by about 31 %, and with batteries by about 40 %.
- Batteries add strong self-supply value at lightly loaded transformers and act mainly as peak relief at heavily loaded ones, where they still can't remove all screen exceedances in A0.
- A1 performs better only as a hypothetical reconnection.
- 24-hour whole-community outage coverage is not achievable within fixed, transformer-constrained PV: the limit is PV energy relative to household count, and extra battery modules change it only marginally.
- Battery-only economics are negative under all illustrative tariffs.

What stands between this and a strong submission is writing and framing (F1–F5), not more modelling. I recommend no further scientific runs after the CR08D4 readback.

### Review limitations

Read-only review via the GitLab API at `586fb14a` / `58e42107`. I did not decompress hourly ZIP archives, read the four HISTORY handover sections in full, or audit every workflow script; the dispatch adapter (`workflows/course_dispatch.py`) and summary CSVs were read in full. Literature is used only to judge the screening criteria and is separate from project evidence.

### External sources

- IEC 60076-7:2018 abstract (loading above nameplate rating): https://webstore.iec.ch/publication/34351
- CREG Resolución 153 de 2019 (user supply voltage band of 90–110 % of nominal, stated in an STR-exception context; confirm the applicable EPM LV limit): https://ambitojuridico.com/sites/default/files/BancoMedios/Archivos/res-153-19%28creg%29.pdf
- EPM November 2026 tariff publication (as cited in `CR07A_COMPONENT_COST_REVIEW.csv`).
