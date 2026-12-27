# Independent verification of the corrected assumptions register and report

**Project:** SEEDExchange transformer-constrained course project (El Arenal, San Rafael, Antioquia)
**Evidence state:** `KKhan02/resilient-energy-systems` @ `52f4c7508f3b7cbf4c64a1a7c671941c735c1f75`
**Objects checked:** `course_project/report/appendices/CORRECTED_ASSUMPTIONS_REVIEW_2026-12-14.csv` (20 entries) and `course_project/report/COURSE_REPORT_CORRECTED_2026-12-14.md`
**Reviewer:** Claude (independent reviewer, read-only with respect to model, configuration and results). Date: 27 Dec 2026. This continues Review Parts 1–4.

## 1. Method

Each register entry was checked in up to three ways:

1. **Recomputation from raw inputs.** The NASA POWER 2025 hourly file and the 4-household monthly profile workbook were read from the Project files and recomputed independently. Register arithmetic was also recomputed.
2. **External references.** The NTC 818 transformer table, the CREG voltage regulation, the UPME subsistence-consumption rule, Deye inverter and battery datasheets, LONGi 435 W module datasheets, EPM tariffs for Oct and Nov 2026, and the altitude of the San Rafael municipal seat were checked.
3. **Dependent report statements.** The report statements that rely on each assumption were read and checked against the result.

Verdict scale:

- **VERIFIED:** matches an independent source or recomputation.
- **CONSERVATIVE:** verified, and the chosen value errs on the safe side.
- **CONSISTENT:** internally coherent and plausible, but no primary source independently confirms it.
- **UNVERIFIABLE:** needs field data or owner documents. The register already flags most of these.
- **DISCREPANCY:** the value, its source, or how it is used conflicts with the evidence.

## 2. Headline

- **No register value is numerically wrong where it can be checked.** All arithmetic reproduces exactly:
  - 34 × 1898 = 64,532 kWh;
  - 5000/240 = 20.83 A and 3000/240 = 12.5 A;
  - 13.2 kV/√3 = 7,621 V;
  - 44.8 V × 50 A = 2.24 kW and 44.8 V × 120 A = 5.376 kW;
  - 0.2 × 5.12 = 1.024 kWh;
  - √0.95 = 0.97468;
  - AC/DC = 0.950.
- **Annual GHI is reproduced exactly:** 1,773.009 kWh/m² from 8,760 complete hourly rows.
- **The 5 kVA transformer parameters match NTC 818 Table 1 exactly:** P0 30 W, Pc 90 W, Uz 3.0 %, Io 2.5 %. These are permissible maxima at 85 °C, so they are upper-bound losses.
- **Two discrepancies need action:**
  - **D1 (Major, economics):** San Rafael's municipal seat lies at 1,000 m, so the subsistence consumption is 130 kWh/month. After PV, the modelled household imports fall below 130 kWh in every month. The battery increment is therefore valued at the subsidised rate (454.2 COP/kWh for stratum 1, 567.75 for stratum 2), not at the 1,062.8 COP/kWh used in the report's §9 headline figures.
  - **D2 (Minor, documentation):** The model and contract use the Deye SUN-5K-SG01LP1-US (6.5 kW PV input). The inverter datasheet in the Project files is the SUN-5K-SG02LP2-US-AM2 (7.5 kW PV input, 20.9 A). Neither PV limit binds (5.22 kWp DC), so no result changes, but the cited device should be one model.
- **Report wording issue (R6):** The abstract says the study "combines hourly 2025 household demand". The demand is synthetic, built from survey seasonal profiles. It is not measured 2025 demand.

## 3. Register verification (20 entries)

| # | Parameter | Register value | Independent check | Verdict |
|---|---|---|---|---|
| 1 | Demand population | 34 matched; H08 excluded; 64,532 kWh/y | 34 × 1,898.0 = 64,532 exactly. The household association and the H08 exclusion cannot be checked without field attachment data. | CONSISTENT (arithmetic verified; population unverifiable) |
| 2 | Annual household demand | 1898 kWh synthetic; survey 1891 | Survey quarters sum to 1,891 kWh/a (536+461+496+398). The 4HH workbook's per-household daily energies equal the survey's 5.95/5.12/5.51/4.42 kWh/day exactly (ratio 1.000). Mapping them onto the 2025 calendar gives 1,916.6 kWh/a, so 1,898 lies within −1.0 % of that and +0.4 % of the survey. Table 13 per household: Jun 4.366 kWh/d (−1.3 % vs 4.422), Nov 5.919 (−0.6 % vs 5.952). Nov/Jun ratio 1.356 vs 1.346. Peak 0.378 kW at hour 20, matching the survey's 0.38 kW. | CONSISTENT. Note: the hourly shape rests on a short one-household measurement (survey p. 4), and all households share one annual total. |
| 3 | Clock and weather | 2025 hourly LST; NASA POWER; 8760 | 8,760 rows, 1-h steps, no −999 fill values. GHI 1,773.009 kWh/m² (4.86 kWh/m²/day). The irradiance centroid falls at 11.98 h LST (interval mid-points), which fits solar noon at 75 °W under UTC−5. Diffuse fraction 0.498; clearness vs clear-sky 0.688. | VERIFIED. Caveats: a single year, not a TMY. NASA hourly components do not close: Σ(DHI + DNI·cos z) = 0.895 Σ GHI, so raw NASA DNI must not be used for transposition. |
| 4 | Household terminals | 120 V LN, fixed ID alternating | This is a modelling hypothesis. Part 3 showed that the A0/A1 ranking flips across ID_ALT, DIST_ALT and DIST_BLOCK. | UNVERIFIABLE (register says so) |
| 5 | Inverter | 240 V LL; equal opposing currents; 3/5 kVA; 20.8 A; Q=0 | The SG01LP1-US datasheet confirms 20.8 A rated, 120 A battery current, 6.5 kW PV and 120/240 V split-phase. PF is adjustable from 0.8 leading to 0.8 lagging, so Q=0 is an operating choice, not a device limit. The Project's datasheet is a different model (SG02LP2: 7.5 kW PV, 20.9 A). | VERIFIED for SG01LP1; DISCREPANCY D2 (documentation only) |
| 6 | Transformer | 7621 V; vk 3 %; i0 2.5 %; beta 0.8 | 13.2 kV/√3 = 7,621.0 V. For 5 kVA, Uz 3.0 % and Io 2.5 % match NTC 818 Table 1. NTC 818 starts at 5 kVA, so the 3 kVA values have no standard row. Beta 0.8 matches Kersting's interlaced centre-tap approximation (0.8·X to the full winding, 0.4·X per half-winding); this is textbook knowledge, not retrieved here. The 0.4/1.2 sensitivities bracket it. | VERIFIED (5 kVA); CONSISTENT (3 kVA, beta) |
| 7 | Transformer losses | 5 kVA Pc 90 / P0 30 W; 3 kVA Pc 70 / P0 21 W | The 5 kVA values match NTC 818 maxima at 85 °C, so they are conservative. For 3 kVA, NTC 818 leaves ratings below 5 kVA to buyer–manufacturer agreement, so no standard value exists. | CONSERVATIVE (5 kVA); UNVERIFIABLE (3 kVA) |
| 8 | Source voltage and tap | 1.0 pu; tap 0; ±3 % sensitivity; ±2.5 % tap | 2.5 % HV tap steps are standard on Colombian NTC 818 pole transformers (Siemens Colombia: +1/−3 × 2.5 %). The actual source voltage is unknown. | CONSISTENT; source UNVERIFIABLE |
| 9 | Line and service | 75 °C; AAC/AAAC 75 A; ACSR 100 A; service 40 A; 0.25 m Cu stub | Service: α = 0.00393 /K (standard Cu). R20 = 2.142 Ω/km is about 4 % above solid 8 AWG Cu (2.061 Ω/km computed), as expected for stranding. 40 A fits 8 AWG at 60 °C insulation (general NEC knowledge). The overhead ampacities cannot be checked because no gauge is given. | CONSISTENT (service); UNVERIFIABLE (overhead) |
| 10 | Route and PF | Reference 1 / 0.98; severe 1.6 / 0.95 | Residential PF 0.95–0.98 is a reasonable band. The route factor is a stress multiplier with no external source. | CONSISTENT (sensitivity) |
| 11 | PV correction | POA/GHI 0.999652; 0.8 availability; strings 7 or 6+6 | Using closure-consistent components and an isotropic model, POA/GHI is 1.002 at 5° tilt and 0.9996 at 10° tilt (south-facing), so 0.999652 is plausible for a low tilt. Neither the register nor the report states the tilt or azimuth. DC→AC = 0.950 exactly. Specific AC yield is 1,292 kWh/kWp for both arrays; PR(AC/GHI) 0.729, PR(DC) 0.767 = 0.8 × 0.959. Strings with a LONGi 54-cell 435 W class module: 6 or 7 in series give Vmp 178–234 V (10–60 °C cell), inside the 150–425 V MPPT range, and Voc ≤ 288 V at 10 °C, below 500 V. Imp is 13.05–13.15 A against SG01LP1-5K's 13 A per-MPPT operating limit, so slight clipping is possible near STC. | CONSISTENT. Missing in report: tilt/azimuth and module SKU. |
| 12 | Physical SOC | 5.12 kWh/module; floor 1.024; η = √0.95 | Deye SE-G5.1 Pro: 51.2 V, 100 Ah, 5.12 kWh, recommended DoD 90 % (4.61 kWh usable). The model's 20 % floor (80 % DoD) is therefore conservative. A 95 % DC round trip is plausible for LFP; the datasheet gives no efficiency value. | VERIFIED / CONSERVATIVE |
| 13 | Battery port | min(2.24n, 5.376, 3 for 3 kVA) kW | The 50 A per module equals the datasheet's recommended current (max 100 A), which is conservative. 44.8 V is the lower voltage bound of the SE-G5.1 and SE-F5; the SE-G5.1 Pro lists 43.2 V. The 120 A inverter limit matches SG01LP1-5K. The 3 kW bound for 3 kVA is a modelling proxy. | VERIFIED / CONSERVATIVE |
| 14 | Reserve and operation | R20 HOLD / R60 RELEASE; no grid charge or export | Operating-policy choice. | Not a factual assumption: OK |
| 15 | Capacity candidates | 0–4 module screen; 95 % rule | Screening rule, correctly labelled as "not optimum". | OK |
| 16 | Voltage and loading | 114–126 V LN; 228–252 V LL | ±5 % equals ANSI C84.1 Range A (general knowledge). Colombia's regulatory limit (CREG 024/2005) is ±10 % for more than one minute, which is 108–132 V for residential supply. The screen is therefore stricter than regulation. The report reports a ±10 % diagnostic. | CONSERVATIVE. The report should name the band's origin. |
| 17 | Outage | Upstream loss; 24 h actual SOC; GFL no supply; ideal GFM proxy | Method; it reproduced in Parts 1–4. | OK (conditional) |
| 18 | Economics | Historical tariffs; partial battery proxy | 1,062.8 COP/kWh is EPM's Nov 2026 full (above-subsistence) residential rate. Stratum 1 is about 454 within subsistence. Stratum 2 at 567.75 matches Oct 533.81 × the same +6.36 % step as stratum 1 (427.04 → 454.2). The subsistence threshold is not applied (D1). | Values VERIFIED; application DISCREPANCY D1 |
| 19 | Execution | Course released subject to gates | Checked in Parts 1–4. | OK |
| 20 | Field evidence | 13 gates open | Correct. Items 1, 4, 7 (3 kVA), 8, 9 and 10 remain dependent on these gates. | OK |

## 4. Discrepancy D1: the subsistence threshold in the economics

UPME Res. 355/2004 sets subsistence consumption at 130 kWh/month at or above 1,000 m and 173 kWh/month below. It is applied by the IGAC altitude of the municipal seat. The Antioquia statistical yearbook gives San Rafael's seat at **1,000 m**, so **CS = 130 kWh/month**. EPM's tariff publication applies 0–130 kWh as the subsidised range at that altitude.

Recomputation, using community-average shares (PV −32.5 %, PV+battery −44.7 %) applied to the synthetic monthly household demand:

- Grid-only demand is 131–183 kWh/month and above CS in all 12 months.
- After PV, imports are below 130 kWh in **every** month.
- The **battery increment (≈ 232 kWh/HH/yr) is valued entirely at the subsidised rate**: 454.2 COP/kWh for stratum 1, 567.75 for stratum 2. The 1,062.8 COP/kWh rate does not apply to it.
- The PV increment has a blended value of 788 (stratum 1) to 839 (stratum 2) COP/kWh.

**Consequence.** Report §9 headlines a +3.46 M (A0) and +3.66 M (A1) COP/yr partial battery benefit at 1,062.8 COP/kWh and zero export credit. That figure applies only to unsubsidised strata (4+) or to households that stay above CS after PV. Part 4 found the subsidised-tariff rows negative even at zero credit (A0 −0.73/−1.70 M, A1 −0.23/−1.12 M). The battery increment is therefore most likely **negative** for stratum 1–2 households under the report's own cost proxy.

**Caveats.** Households are heterogeneous; the heavily loaded 106039 territory imports more. The stratum mix is unknown. This uses community-average shares rather than per-household bills.

**Fix.** In §9, state CS = 130 kWh/month and the households' strata. Lead with the tariff that applies to the battery's marginal kWh, or present all three tariffs with equal prominence (this also covers Part 4 M1).

## 5. Report findings from this check

| ID | Severity | Location | Finding | Suggested fix |
|---|---|---|---|---|
| R1 | Major | §9 economics | D1 above. | As in §4. |
| R2 | Moderate | Abstract (line 10) | "hourly 2025 household demand" implies measured 2025 demand, but it is synthetic, built from survey seasonal profiles. | "synthetic hourly household demand derived from the 2023 Living Lab survey, aligned to the 2025 weather year". |
| R3 | Minor | §3 PV (line 51) | Tilt, azimuth, module SKU and transposition model are not stated, so the POA/GHI 0.999652 cannot be reproduced from the report. | State tilt/azimuth/model and the decomposition. Mention that raw NASA DNI does not close with GHI. |
| R4 | Minor | Equipment description | Model/contract cite SG01LP1-US (6.5 kW PV) but the Project datasheet is SG02LP2-US-AM2 (7.5 kW). | Name one device. No numerical change needed. |
| R5 | Minor | §3 transformer (line 105) | The 5 kVA parameters can be cited to NTC 818 Table 1 (maxima at 85 °C); this upgrades them from "proxy" to "standard maximum". 3 kVA is outside NTC 818 scope. | Add the citation. Keep 3 kVA conditional. |
| R6 | Minor | §3 voltage screen (line 107) | 114–126 V is not a Colombian requirement. CREG 024/2005 allows ±10 % (108–132 V). The text calls the screen a "research screen", which is right, but it should name the origin. | Name the screen's origin (ANSI Range A-type ±5 %) and the CREG band. Use "exceedances" in the abstract (Part 4 M3). |
| R7 | Minor | §3 battery | The 20 % SOC floor (80 % DoD) and 50 A/module are conservative against the datasheet (90 % DoD, 100 A max). This deserves one sentence: storage benefits are lower bounds with respect to these parameters. | Add a sentence. |
| R8 | Info | PV strings | Module Imp (≈ 13.1 A) slightly exceeds the 13 A per-MPPT operating current of SG01LP1-5K, so the string-current envelope may clip near STC. The effect is likely small at this site. | Confirm the envelope uses 13 A. |
| R9 | Info | Demand basis | All 34 households share one annual total and a shape from limited measurement. The register already requests measured hourly demand. | None beyond the register. |

### 5a. Status at today's branch head (a33171a3, 27 Dec 09:42)

The owner pushed a report revision after the pinned commit ("Restore full engineering progression"; the report grew from 571 to 640 lines). A targeted re-check of that head found:

- **Fixed:** the abstract now says "research-screen exceedances" instead of "violations" (Part 4 M3).
- **Partly addressed:** §2 (line 53) now states clearly that demand is synthetic, with homogeneous annual consumption. The abstract still says "corrected hourly 2025 household demand", so R2 still applies to the abstract only.
- **Unchanged:** §9 economics still headlines the 1,062.8 COP/kWh rows with no subsistence threshold, so D1/R1 stand. The head report also still contains no mention of tilt/azimuth, the inverter model, NTC 818 or the voltage-band origin (R3–R6).

The register CSV was not re-read at head. All verdicts in §3 refer to the pinned commit.

## 6. Overall judgement

The register is accurate in its numbers, honest in its status labels, and conservative where the choice matters (transformer losses, voltage screen, battery DoD and current). The technical conclusions about transformer-constrained operation do not depend on any assumption found faulty here.

The only finding that changes a reported conclusion is D1. The headline positive battery economics in §9 do not apply to subsidised households at San Rafael's 1,000 m altitude, so the economics section should be reframed before the report is final.

## Sources

- NTC 818 (ICONTEC 1995), Table 1 and §1.2: https://blog.utp.edu.co/juandavidsanchez/files/2015/07/NTC818.pdf
- CREG concept S2025006068 (±10 %, 108–132 V residential): https://gestornormativo.creg.gov.co/gestor/entorno/docs/concepto_creg_0006068_2025.htm
- UPME Res. 355/2004 (130/173 kWh): https://gestornormativo.creg.gov.co/gestor/entorno/docs/resolucion_upme_0355_2004.htm
- Antioquia statistical yearbook 2012, municipal seat altitude: https://antioquia.gov.co/images/pdf/anuario_2012/data/generalidades/HI141.html
- EPM tariff publication Oct 2026: https://www.epm.com.co/content/dam/epm/clientes-y-usuarios/energia/tarifas-energia/Tarifas%202026/10.PublicacionTarifasOctubre162026_ANT_OM.pdf
- Nov 2026 EPM rates (secondary sources): https://friorapido.co/blog/cuanto-consume-una-nevera-congelador ; https://www.periodicoelcorreo.co/opinion/antioquia-y-medellin-hacia-la-energia-electrica-nuclear/
- Deye SUN-5/6/7.6/8K-SG01LP1-US: https://www.deyeinverter.com/product/hybrid-inverter-1/sun5-6-7-6-8ksg01lp1us-58kw-single-phase-2-mppt-hybrid-inverter-lv-battery-supported-63.html
- Deye SE-G5.1 Pro datasheet: https://cdn.shopify.com/s/files/1/0690/2313/8087/files/SE-G5.1_PRO.pdf
- LONGi LR5-54HTB/HTD 435 W datasheets: https://basic-solar.de/wp-content/uploads/2023/10/longi439fb.pdf ; https://shop.solexis.ch/documents/file/pv/longi%20solar/ft_en_longi_explorer-lr5-54htd_himo6_415-440m.pdf
- Siemens Colombia NTC 818 pole transformers (tap range): https://assets.new.siemens.com/siemens/assets/api/uuid:653e6ed2-9af4-4592-bb7c-9fe48e1cdf9a/ptf-sdt-co-1f-3kva-100kva-s-15kv.pdf
- Project files: NASA_POWER_SanRafael_hourly_2025.csv; SanRafael_4HH_Monthly_Hourly_Load_Profiles.xlsx; Living_LAb_System_results.pdf; inversor-hibrido-deye-de-5kw.pdf
