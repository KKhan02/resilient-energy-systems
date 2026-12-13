# Independent review Part 2 | Update to 13 December 2026

Follows `projects/seedexchange/COURSE_INDEPENDENT_REVIEW_2026-12-11.md` (Part 1). Reviewer: Claude, read-only.

**Evidence state:** course branch `a319319b` (13 Dec, 10:33 UTC). Pipeline 3191950763 (FA5.2b1 source-voltage sensitivity and margin readback of all 30 archives) was still running during this update and is not reviewed here. Read in full: live handover, `handover/FOUNDATION_CORRECTION_2026-12-11.md`, `handover/PROGRAMME_RELEASE_2026-12-12.md`, `studies/COURSE_REVIEW_DISPOSITION_2026-12-11.md`, `studies/COURSE_OBJECTIVE_COMPLETION_REGISTER.md`, `results/course_synthesis_2026-12-11/INDEPENDENT_HOURLY_AUDIT.md`, `report/FA52A_CORRECTED_GRID_BASELINE.md`. Not inspected: corrected kernel code, OpenDSS fixtures, FA4.x receipts in detail, NPZ archives, the consolidated report text and figures F01–F18.

## P2-1. What changed since Part 1

- **11 Dec afternoon:** the course responded to Part 1. It produced a report draft with 12 figures, hourly threshold counts (F3), an independent offline audit of the CR08B archives (F9) and a disposition table for F1–F16.
- **11 Dec 17:47, owner correction notice:** the legacy network builder modelled households as a balanced three-phase equivalent (`LV_V_KV = √3·0.240`, `ROOT_FACTOR = 3`) rather than whole-household 120 V line-to-neutral service with an explicit neutral. All AC-dependent results were suspended as *legacy conditional*.
- **12 Dec, foundation audit FA1–FA4:** the frozen PV resource fails its own POA/GHI check (0.894 against the notebook's [0.98, 1.05] criterion), and the corrected annual AC is +11.28 %. The stage also reconciled transformer, conductor and neutral sources, added an explicit split-phase kernel and OpenDSS equivalence fixtures, and released the programme under stage-by-stage qualification.
- **13 Dec, FA5.1 / FA5.2a:** corrected grid-only annual runs (10 cases, independent equation audit PASS) and a three-hypothesis household-terminal sensitivity (30 cases), written up in a corrected baseline report.

## P2-2. Corrections to Part 1 (reviewer's own errors)

**R1 — Missed network defect (major).** Part 1 listed the pandapower network build as *not checked*, yet still presented the AC-derived numbers as defensible once reworded: loading, voltage, feasibility counts, A0 versus A1, island AC and the CR08D connected failures. Under the corrected 120 V representation all of these are legacy conditional. Part 1's framing findings still stand (F1, F4, F5, F7, F10–F15). The numbers in F2 and F3, and the feasibility statements in Part 1's Section 8, do not. I should have audited the network builder before endorsing AC conclusions.

**R2 — Economics sign (moderate).** Part 1 said the battery-only economics were negative under every illustrative tariff and that the sign was robust. That held the export credit fixed at 500 COP/kWh. With zero export credit the battery shifts energy without losing export revenue. Recomputed from the same legacy portfolio rows (net COP/year = imports saved × tariff − export lost × credit − modules × 426,951):

| Tariff (COP/kWh) | Export credit | A0 net | A1 net |
|---|---|---:|---:|
| 1,062.8 | 0 | +1,494,766 | +1,659,586 |
| 1,062.8 | 500 | −1,968,469 | −1,465,865 |
| 567.75 | 0 | −1,786,841 | −1,301,048 |
| 567.75 | 500 | −5,250,076 | −4,426,498 |
| 454.2 | 0 | −2,539,545 | −1,980,130 |
| 454.2 | 500 | −6,002,781 | −5,105,581 |

The project's disposition was right. The correct statement is that the sign depends jointly on tariff and export credit: positive only at the unsubsidised tariff with no export credit, negative at estrato 1–2 tariffs under either credit. All of this rests on legacy PV and legacy AC and must be recomputed.

**R3 — Energy-ceiling wording (minor).** I accept the disposition: the ceiling is an annual-average explanatory bound, not a proof for every event. With the corrected PV it rises to 18.36 kWh/day per 5.22 kWp, enough for about 3.53 households at 1,898 kWh/year. The conclusion is unchanged for the 8–12-home territories and weaker for the 4–6-home ones.

## P2-3. Assessment of the correction

- **C1. The correction is physically justified and material.** For constant power, serving a household at 120 V doubles the current against a 240 V basis, so the per-unit drop on the same impedance rises about fourfold. An explicit neutral also adds the return-path drop that a balanced three-phase equivalent leaves out. The corrected minimum household voltage of 103.2–103.9 V (0.860–0.866 pu), against the legacy 0.926–0.97 pu, is consistent in direction and order of magnitude. The half-winding current limits (12.5 / 20.8 A at 3 / 5 kVA) are a real new constraint. The FA5.1 audit found 331 winding-overload hours while the primary current was within limit, so total-kVA screening misses leg overloads.
- **C2. The corrected grid-only baseline strengthens F2.** No configuration is free of screen exceedances; under the reference terminal hypothesis the per-case range is 26–2,596 hours. The worst voltages fall at 19:00–20:00 in all ten reference configurations, so the cause is evening demand, not PV.
- **C3. Terminal uncertainty dominates per-territory results.** A1_113699 shows 785, 488 and 2,902 exceedance hours across the three leg-assignment hypotheses, a 3.7× spread; A0_85398 ranges from 639 to 1,009. Keeping ID-alternating as the reference without choosing favourable wiring per territory after the fact is correct. Every territory comparison, A0 versus A1 included, should report ranges rather than point values.
- **C4. Screen band versus regulatory band.** The screen is 114–126 V (±5 %). A minimum of 103.9 V also fails a ±10 % band (108 V), so the headline holds under the looser criterion, but the hour counts will fall sharply. The running FA5.2b1 readback should report hours below 108 V alongside those below 114 V. The 0.97/1.03 pu source-voltage case is a legitimate sensitivity, since the MV voltage is unknown, but it must not be adopted after the fact to make cases pass.
- **C5. The PV correction makes the profile more plausible.** Annual AC rises 11.28 % (6,021.77 → 6,701.30 kWh at 5.22 kWp, i.e. 1,153.6 → 1,283.8 kWh/kWp), while peak AC falls from 4.644 to 3.658 kW. The legacy peak implied about 94 % of STC DC at hourly resolution, which was implausibly high. With the corrected profile there is more daytime surplus, battery throughput rises in the light territories, reverse flow falls, and the DC/AC nameplate question matters even less. All 33 CR03A trajectories and every CR08 result use the legacy resource.
- **C6. The independent hourly audit closes Part 1 F9 for legacy CR08B.** It covered 20 ZIPs, 100 trajectories and 876,000 rows, reproduced 3,447 failed trajectory-hours, and found 3,467 under strict thresholds. It is corroborated by a rounded fingerprint, as stated. Sound work, but it verifies a superseded model.
- **C7. Process quality.** Stage qualification, preservation of legacy evidence, explicit disposition of each review finding and honest *legacy conditional* labelling are exemplary.

## P2-4. New and updated findings

| ID | Severity | Type | Finding | Evidence |
|---|---|---|---|---|
| N1 | **Critical** | VE | No corrected DER result exists. Only grid-only is corrected; PV-only, PV+BESS, sizing, outage adequacy and economics (the course's core questions) remain legacy conditional. The consolidated report and F01–F18 describe a superseded model. The foundation is sounder, but the project is further from a valid submission than on 11 Dec | `report/FA52A_CORRECTED_GRID_BASELINE.md`; live handover |
| N2 | **Major** | CE | Drift continued. On 11 Dec, on the legacy model: a 720 h duration sweep, five staggered-recovery patterns, 5.96 M outage events, duration-frequency economics and a governance synthesis. Then a foundation programme with OpenDSS cross-checks, 40 PV I-V fixtures, six ACSR candidates and 60 service-gap estimates. The network correction is essential; much of the rest is not needed for the course question | objective register; commits `430e9367`, `56c9a0ef`, FA2.9–FA2.13 |
| N3 | **Major** | CE | The transformer-constrained premise needs restating for split-phase service. With 120 V single-leg households the binding limit is per half-winding (≈ 2.5 kVA per leg at 5 kVA), not 5 kVA in total. A split-phase inverter injects on both legs while loads sit on one, so leg imbalance at the transformer matters (Deye manual F26). The corrected DER runs need an explicit, recorded rule for splitting inverter P/Q between legs and enforcing the operating limit per leg | FOUNDATION_CORRECTION FA2.3/FA2.4; FA5.1 audit (331 h) |
| N4 | Moderate | CE | Terminal-hypothesis ranges must carry through every territory and A0/A1 comparison (C3) | FA5.2a table |
| N5 | Moderate | CE | Report screen (±5 %) and regulatory (±10 %, pending EPM/CREG confirmation) bands separately (C4) | FA5.2a report |
| R2 | Moderate | VE (reviewer) | Part 1 economics sign corrected (table above) | legacy portfolio rows |
| N6 | Minor | AL | Demand normalisation 1,898 kWh (Excel/HOMER) vs 1,891 kWh survey; 0.4 %, immaterial but document it | FOUNDATION_CORRECTION FA2.5 |
| N7 | Info | — | Part 1 F9 closed for legacy CR08B; protected-reserve raw audit also completed; both legacy | INDEPENDENT_HOURLY_AUDIT |

## P2-5. Recommended minimal corrected chain

Each item is one bounded stage on the qualified FA4/FA5 kernel, with ID-alternating terminals as the reference.

1. Finish the FA5.2b1 readback and add ±10 % counts. No further baseline sweeps.
2. **Owner decision:** record the per-leg inverter injection and limit rule (N3).
3. Corrected PV-only and PV+BESS annual runs, for the frozen CR08A module counts only. Use the corrected PV resource, both export policies, the reference condition and one stress condition.
4. A corrected discrete battery screen of 0/1/2/3/4 modules on the energy model, for the sizing figure. Run AC only for the chosen counts (that is step 3 if they are unchanged).
5. A 24 h energy-only outage replay from the corrected SOC. Island AC witnesses only if time allows.
6. Re-join the economics over the full tariff × credit grid, in the form of the R2 table.
7. Replace the numbers in the report and figures, and move the legacy results to an appendix headed *superseded model*.

**Optional or deferred:** further terminal hypotheses beyond reference plus range on the final configuration, MST, outage durations beyond 24 h, staggered recovery, protected reserve, OpenDSS work beyond the fixtures, PV I-V and string design, ACSR candidates.

**Fallback if the deadline rules out steps 3–6:** submit the corrected grid-only baseline as the main network result. Present the legacy DER results explicitly as a superseded-model sensitivity, with the 120 V defect explained. That is weaker but honest, and the choice belongs to the owner and supervisor.

## P2-6. Updated judgment

The course objectives are **not met at present on a valid model**. The existing-network finding is now stronger and better founded, but the DER sizing, outage and economic answers must be rerun on the corrected kernel. Process quality is high; how the remaining time is allocated is now the main risk.

Numbers in P2-3 are quoted from project documents. The R2 table and the PV per-kWp and household arithmetic were recomputed in this update.
