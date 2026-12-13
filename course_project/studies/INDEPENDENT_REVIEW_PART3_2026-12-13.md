# Independent review Part 3 | Update to 13 December 2026, evening

Follows Part 1 (`COURSE_INDEPENDENT_REVIEW_2026-12-11.md`) and Part 2 (`COURSE_INDEPENDENT_REVIEW_PART2_2026-12-13.md`). Reviewer: Claude, read-only.

**Evidence state:** course branch `e1612e75` (13 Dec, 19:10 UTC). FA5.3b, the matched severe grid-only and PV-only run (pipeline 3192803067), was running during this update and is not reviewed. Read in full: live handover, `studies/COURSE_REVIEW_PART2_DISPOSITION_2026-12-13.md`, `report/FA52B1_SOURCE_AND_MARGINS.md`, `report/FA53A_PV_ONLY_REFERENCE.md`. Not inspected: corrected kernel code, NPZ archives, OpenDSS witnesses.

## P3-1. Part 2 disposition and a further reviewer miss

The project accepted R1–R3, N1 and N4–N7, and accepted N2 in part. **N3 was already settled** in FA3.2 item 4 (owner approval `07266ce7`), which I had not read. The approved rule:

- inverter output is a grid-following L1–L2 injection at the transformer secondary, with I = conj(S/V_LL) and zero inverter neutral current;
- each conductor current is capped at 20.8 A, with total apparent power ≤ 3/5 kVA and active power ≤ 5 kW;
- half-winding and primary limits are screened separately.

This is a standard, defensible representation of a 240 V split-phase grid-following inverter. **N3 is closed.**

## P3-2. Correction to Part 2 C2/C4 (reviewer)

Part 2 said that 103.9 V also fails a ±10 % band, so "the headline holds under the looser criterion". FA5.2b1 shows this was overstated. At nominal source voltage, the household low-voltage hours are:

| Terminal hypothesis | Below 0.95 pu | Below 0.93 pu | Below 0.90 pu |
|---|---:|---:|---:|
| ID alternating (reference) | 11,851 | 1,950 | 68 |
| Distance alternating | 9,579 | 1,481 | 55 |
| Distance block | 14,662 | 2,959 | 166 |

Against a ±10 % band, the low-voltage problem shrinks to 55–166 case-hours across the ten cases. The most persistent residual problem is half-winding overload from leg imbalance: 454 reference hours above 100 % and 132 above 110 %.

**Restated F2:** under every terminal hypothesis, the modelled existing network breaches a ±5 % planning screen at evening peak in every territory. Against ±10 % it fails only for tens of hours a year. Transformer half-winding overload is the most persistent issue.

## P3-3. Source voltage is the dominant unknown

| Source voltage (pu) | Exceedance case-hours | Winding overload case-hours | Min household voltage (V) | Fully passing cases |
|---|---:|---:|---:|---:|
| 0.97 | 79,867 | 635 | 99.62 | 0/10 |
| 1.00 | 11,860 | 454 | 103.90 | 0/10 |
| 1.03 | 751 | 291 | 108.11 | 1/10 |

A ±3 % change in the unknown MV source voltage moves the exceedance count by two orders of magnitude. Every corrected feasibility statement, baseline or with DER, is therefore conditional on the source voltage and tap, and EPM holds neither value here. Not adopting the favourable source voltage is correct.

**Recommendation:** report every corrected network result at all three source levels (or as a curve against source voltage), and put EPM source voltage and tap data at the top of the field-data requests, next to metering.

## P3-4. The A0 versus A1 ranking is undetermined

Recomputed from the FA5.2a per-territory table. Grid-only exceedance territory-hours, STAR portfolio:

| Terminal hypothesis | A0 | A1 | A1 − A0 |
|---|---:|---:|---:|
| ID alternating (reference) | 5,353 | 5,541 | +188 |
| Distance alternating | 5,556 | 3,101 | −2,455 |
| Distance block | 6,692 | 6,330 | −362 |

The ranking flips with the unknown household wiring. Under the reference hypothesis the legacy A1 advantage disappears. Besides calling A1 hypothetical, the report should state that the corrected evidence supports no preference between the two memberships.

## P3-5. FA5.3a PV-only reference: checks

- **AC equals 0.95000 × DC exactly** at both sizes, and the 3.045 / 5.22 DC ratio is exact. This is one normalised device profile with no clipping. DC yield is 1,359.7 kWh/kWp.
- **AC at 5.22 kWp is 6,742.996 kWh,** 0.62 % above the FA2.6 corrected 6,701.30 kWh because a device-specific resource replaced the scalar proxy. One sentence in the report should explain the difference.
- **The portfolio totals match FA5.2a:** A0 STAR 5,353, A1 STAR 5,541 and A0 MST 6,319 exceedance territory-hours all rebuild from the per-territory table.
- **The energy balance is consistent.** Portfolio PV AC is 30,905.4 kWh. With export enabled, the import cut plus export is 31,031.0 kWh (A0), so network losses fall by 125.6 kWh. With zero export, the AC used is 21,467.1 kWh against an import cut of 21,642.9 kWh, so losses fall by 175.8 kWh. Signs and sizes are plausible.
- **Grid-only losses** are 2,844 kWh (4.41 % of demand), against 3.4 % in the legacy model. That fits 120 V service.
- **Effect of PV:** imports fall 32.1 % (A0) and 32.8 % (A1), and exports are 9,388 / 8,914 kWh. Exceedances fall only about 14 % (A0 STAR 5,353 → 4,591). Worst voltage and winding overload counts are unchanged at every site.

## P3-6. What to expect from a battery at the transformer bus (N8)

The DER is an L1–L2 source at the transformer secondary. Such a source reduces the current in both transformer half-windings. It leaves two things unchanged:

- the neutral current caused by leg imbalance;
- every feeder and service-drop current between the transformer and the houses.

A battery at that point can therefore relieve winding overload and the transformer's share of voltage drop at evening peak. It cannot remove household undervoltage caused by LV feeder and service impedance. Expect a large residual exceedance count in PV+BESS. The FA5.3a observation that winding overload and worst voltages are unchanged with PV fits this picture.

**Recommendation before the BESS stage** (post-processing of archived grid-only states, no new solves):

- Decompose the exceedances by type: primary, half-winding and household voltage.
- Split each household's voltage drop into the transformer and feeder/service shares.

That makes the BESS result explainable in advance and shows which exceedances a transformer-side battery can address. The report should then say that fixing feeder-end voltage needs network measures or household-sited DER, both outside the course scope.

## P3-7. Progress against the Part 2 chain

The chain is being followed: corrected baseline done, source sensitivity done, PV-only reference done, severe grid/PV running. Still needed:

- the fixed-battery annual runs;
- the bounded corrected energy screen;
- the 24 h outage replay;
- the economics over the full tariff × credit grid;
- replacement of report numbers and figures.

Deferring further standalone baseline sweeps is the right call.

## P3-8. Register additions

| ID | Severity | Type | Finding |
|---|---|---|---|
| N8 | **Major** | CE | A transformer-side L1–L2 battery cannot fix feeder-end undervoltage or leg-imbalance neutral current. Decompose exceedances before the BESS stage (P3-6) |
| N9 | **Major** | CE | MV source voltage is the dominant unknown (about 100× over ±3 %). Report corrected results at three source levels and make EPM source and tap data the top field request (P3-3) |
| N10 | Moderate | VE (reviewer) | Part 2 C2/C4 overstated the failure under a ±10 % band; F2 restated (P3-2) |
| N11 | Moderate | CE | The A0/A1 ranking flips with terminal hypothesis; no membership preference is supported (P3-4) |
| N12 | Minor | AL | PV AC 6,743 vs 6,701 kWh provenance note (P3-5) |
| N3 | Closed | — | Already resolved by the owner-approved FA3.2 rule; reviewer miss |

## P3-9. Judgment

There is real progress along the right path. The course objectives are still **not met**: there is no corrected BESS, outage or economic result yet. The likely defensible headline is now visible:

- Within the transformer-constrained scope, PV cuts community grid imports by about a third.
- Neither PV nor a transformer-side battery can bring the modelled LV network inside a ±5 % household voltage screen.
- Compliance depends on three unknowns: MV source voltage, household terminal wiring, and which voltage band applies.

That is an honest course conclusion if it is stated with those conditions.

The P3-3 and P3-4 tables, and the P3-5 checks, were recomputed in this update from published figures; the other numbers are quoted from project documents.
