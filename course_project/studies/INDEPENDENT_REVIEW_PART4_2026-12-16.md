# Independent review Part 4 | Corrected report review, 16 December 2026

Follows Parts 1–3 in this folder. Reviewer: Claude, read-only. Same text as `projects/seedexchange/COURSE_INDEPENDENT_REVIEW_PART4_2026-12-16.md` in the Context pool repository.

**Evidence state:** course branch `52f4c750` (15 Dec, 08:28 UTC). No course pipeline was running at review time; the last run was FA5.7 teaching integration, pipeline 3200765245, which passed. Read in full: live handover, `report/COURSE_REPORT_CORRECTED_2026-12-14.md` (all 571 lines), `report/FA54A_DECOMPOSITION_SIZING.md`, `report/FA54_FIXED_TARIFF_CREDIT.md`, `studies/COURSE_REVIEW_CLOSEOUT_2026-12-15.md`. Not inspected: figure files, NPZ archives, kernel code, teaching notebooks.

## P4-1. What changed since Part 3

The corrected chain recommended in Parts 2 and 3 has been completed on the corrected kernel:

- severe grid and PV runs (FA5.3b);
- voltage-drop decomposition and a scalar battery-sizing screen (FA5.4a);
- fixed HOLD, RELEASE and four candidate battery designs (FA5.4b–d);
- actual-SOC 24 h outage replay (FA5.5a);
- selected island AC runs with 72 h recovery (FA5.5b);
- source sensitivity with PV and batteries (FA5.6);
- seasonal, matched-reserve and consecutive-outage evidence (FA5.7).

A single corrected report replaces the legacy drafts: 10 chapters, 17 tables, 15 figures and two appendices. The teaching sequence was rebuilt on current evidence.

## P4-2. Part 3 disposition

All Part 3 items have defensible dispositions:

- **N8:** the voltage-drop decomposition was done. The project also corrected me on one point, and I accept it: L1–L2 injection adds no neutral current directly, but constant-power loads can change downstream currents indirectly (at most 0.22 A observed).
- **N9:** source sensitivity was run for five geometries rather than every configuration, and the bounded coverage is disclosed. That is adequate for a course study.
- **N10, N11, N12:** all carried into the report text.

## P4-3. Independent spot checks on the report

| # | Check | Result |
|---|---|---|
| 1 | Table 6 import reductions | PV 32.12 % (A0) / 32.83 % (A1); mixed fixed battery 44.71 % / 44.50 %; battery increment over PV 12.6 / 11.7 percentage points of grid-only imports ✓ |
| 2 | Table 11 served share vs ENS | 47.37 %, 49.13 % and 51.20 % reproduce exactly from ENS over 176.81 kWh/day mean demand; PV-only ideal-source shares are 32.5 % / 33.2 %, so the "+15–16 pp" claim in §8.2 holds (14.8 / 15.9) ✓ |
| 3 | Table 4 battery energy closure | discharge/charge = 0.950 = η_b² at every site tested (cyclic); AC discharge 3,166.9 / 335.1 / 1,187.3 kWh against import reductions of 3,180 / 341 / 1,198 kWh (A0_85398, A0_106039, A1_94022). The small surplus is plausible loss reduction ✓ |
| 4 | §9 and FA5.4 economics | all 12 tariff × credit rows reproduce within 18 COP/year (rounding of exports) ✓ |
| 5 | Grid-only portfolio totals and terminal table | match FA5.2a and Part 3 recomputation ✓ |
| 6 | Source sensitivity totals | 37,515 / 3,880 / 295 fixed-BESS case-hours, consistent with Table 10 rows ✓ |

## P4-4. Report against the requested storyline and scope

The storyline requested in the brief runs: community context → demand and resource → transformer territories → A0/A1 → sizing and operation → annual electrical feasibility → reserve and outage adequacy → economics → recommendation and limitations. The report covers each in that order (§1–§10).

**Particular strengths:**

- grid-only established as the baseline before any DER, so pre-existing constraints aren't blamed on PV;
- explicit transformer, feeder and service voltage-drop decomposition, which explains why batteries at the transformer can't fix downstream drops;
- heterogeneous battery value by territory;
- terminal and membership uncertainty reported without picking a winner;
- source voltage shown as a structural uncertainty;
- the HOLD versus RELEASE trade-off quantified on matched starts;
- calendar-month vulnerability and consecutive-outage effects;
- an assumptions register (20 entries) and 13 implementation gates.

Limitations are stated at the right strength throughout. The scope boundary is respected: no PV expansion, no transformer reinforcement, no critical-load fraction and no field claim.

## P4-5. Remaining findings

| ID | Severity | Type | Finding | Fix |
|---|---|---|---|---|
| M1 | Moderate | CE | §9 quotes only the unsubsidised 1,062.8 COP/kWh rows (+3.46 / +3.66 M COP/year at zero credit). The full grid in `FA54_FIXED_TARIFF_CREDIT.md` is negative at the estrato 1–2 tariffs even with zero export credit: A0 −0.73 / −1.70 M, A1 −0.23 / −1.12 M COP/year at 567.75 / 454.2. Modelled household use (158 kWh/month) sits near the 130/173 kWh subsistence thresholds, so the subsidised rows are at least as relevant. Quoting one positive case in the main text reads as selective | Put the 12-row table (or a compact 2 × 3 × 2 version) into §9 and state the sign at subsidised tariffs |
| M2 | Moderate | CE | Economics remains an incremental battery-only proxy. The brief lists economic assessment in scope, and §9 has no whole-system indicative capex (PV + inverter + battery) using the CR07A prices that are known, with unknowns left blank. The owner deferred an expanded investment study, which is reasonable, but an examiner may ask for the basic capex scale | Add one short table from CR07A (module, inverter, battery listing prices × quantities, with installation and BOS as explicit unknowns). No new runs |
| M3 | Minor | CE | The abstract says "violations"; the body correctly says research-screen "exceedances". Keep one term | Wording |
| M4 | Minor | CE | The abstract's "approximately 45 % with fixed storage" is correct against grid-only, but the battery's own contribution is about 12 percentage points on top of PV's 32 % | Add "(about 12 percentage points beyond PV alone)" |
| M5 | Minor | VE | Figure 1 points to `../../case1/professor_walkthrough/…`, outside `course_project/`. A course submission should be self-contained | Copy into `course_project/figures/` |
| M6 | Minor | CE | The PV sizing rule behind 12 / 7 modules (N = ceil(S_trafo / 435 W)) is not stated; §2.3 only says the counts are inherited | One sentence |
| M7 | Minor | CE | The ±10 % diagnostic band is reported only for grid-only (§4). One line for the fixed-battery reference portfolios would complete the comparison | Post-processing of existing archives, optional |
| M8 | Info | — | Length: about 79 KB, 17 tables, 15 figures. Check the course's page or word limit; Tables 12, 14 and 16 could move to an appendix, with a one-page executive summary added | Editorial |
| M9 | Info | — | Still pending: teaching requalification, team review, poster or presentation, and any submission template. These are deliverables, not science | Schedule |

## P4-6. Final judgment against the brief

1. **Executive assessment:** a scientifically careful, well-provenanced course investigation. Its main conclusions follow from the corrected evidence and are stated with appropriate conditions.
2. **Objectives and scope:** met within the agreed boundary. Transformer-constrained PV, discrete battery sizing, A0/A1, five independent territories, both export policies, reserve strategies, annual AC feasibility, one outage stressor with conditional 24 h adequacy, economics (partial) and implementation limitations are all present.
3. **Stage inventory:** all planned course stages are qualified. Only presentation deliverables remain.
4. **Technical defensibility:** the corrected split-phase network model fixed a real defect. Numerical closure holds wherever I could test it.
5. **Numerical spot checks:** all reproduce (P4-3, plus Parts 1–3).
6. **Open findings:** only moderate and minor ones (M1–M9). No critical or major finding remains open.
7. **Corrective actions:** editorial fixes M1–M6, about half a day of work; no new simulations.
8. **Readiness:** ready for team review now, and ready for submission after M1–M5 and the team review.
9. **Essential remaining work:** the M1–M5 edits, team review, poster or presentation, and teaching requalification.
10. **Optional extensions to keep out:** full investment optimisation, multi-year weather, measured-demand campaign, reserve-percentage sweep, forecast-based control, second-island AC, actual outage probabilities, any field design.
11. **Have the course objectives been met?** **Yes, within the agreed scope, subject to the editorial corrections above.** The defensible headline, as the report states it:
   - Transformer-constrained PV cuts community grid purchases by about a third, and fixed storage raises that to about 45 %.
   - Neither removes the modelled LV screen exceedances, which are set by evening demand, downstream impedance, unknown source voltage and household wiring.
   - Under an ideal grid-forming source, the fixed portfolios serve about half of mean 24 h demand, with no full-community coverage.
   - Battery reserve use trades connected support against emergency energy.

I recommend no further scientific runs for the course.

The P4-3 checks were recomputed in this update from figures published in the report; all other numbers are quoted from project documents.
