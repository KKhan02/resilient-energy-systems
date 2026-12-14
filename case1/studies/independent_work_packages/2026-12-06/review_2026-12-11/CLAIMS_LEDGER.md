# Research questions and claims ledger | 11 December 2026
Read approved scope, review response and evidence references. All claims conditional on synthetic hourly loads, NASA resource and provisional balanced feeder. No field-demonstrated claims.
| RQ | Current defensible finding | Evidence level | Decision gap |
|---|---|---|---|
| RQ1 Study A existing EPM | Selected PV/BESS designs pass the assumed .95–1.05 screen; end-of-feeder voltage and transformer constraints matter | Executed, published, numerical replay; not field-demonstrated | MV voltage, tap, actual services/phases, load peaks, field names and costs |
| RQ2 Study B 5–15 houses | Transformer rating and placement affect hosting envelope within tested STAR/MST assumptions | Selected 21 configurations /183960 rows replay-consistent | Uncertainty-bounded N envelope, real routes/conductors and nameplates |
| RQ3 Study C Site A | Selected eight annual C1b trajectories pass modeled screen; new supply remains conditional | Published/replay-consistent selected cases; C1a.6 full raw missing | EPM route, actual equipment/transformer and upstream measurements, installed costs |
| RQ4 architecture | Shared clusters can alter voltage/thermal/loss outcomes; ARCH03 historical $42.51/a saving and ARCH04a 0.14% mean ENS reduction not sufficient to establish robust ranking | Replay-consistent matched cases; no materiality threshold adopted | Real infrastructure cost, uncertainty and feasible islanding |
| Cross-cut economics | Historical USD .29 basis does not establish household affordability; fixed archive repricing changes selection materially | Direct archive arithmetic, not fresh LP | Actual bills, subsidy block, FX, lifecycle/salvage, Colombian quotes, export regime |
| Cross-cut control | Zero-margin bias response is analytical; max support can deplete SOC; lost remote sensing can hide undervoltage | Simulated replay-consistent, no physical dynamics/field validation | Absolute voltage bounds first; realistic error and command interface, margin and redundancy later |
| Cross-cut resilience | Stored-energy availability can reduce modeled conditional ENS | Energy adequacy only | Approved intentional island, isolation, grid-forming, neutral/earthing/protection, backup port |
## Field evidence requests (prepared, not sent)
1. EPM 94022/106039 verified ratings, impedances, taps/no-load LV, upstream voltage range and actual household service type/phase/neutral; source circuit identification.
2. Secondary and H01 far-end synchronized voltage logging for 2–4 weeks, timestamps, sampling method, load and relevant weather; operator/site authorization.
3. Individual quarterly household bills/interval histories, strata, altitude/subsistence blocks, appliance and occupancy information with privacy safeguards.
4. Two Colombian installed-cost quotations, PV/BESS/inverter/BOS, civil and LV works, protection, metering, replacements/O&M.
5. EPM confirmation of collective generation/export remuneration and interconnection/intentional island permissions; protection and earthing field evidence.
## Evidence language
Executed = solver ran; published = results stored; hash-verified = actual byte hash (or explicitly metadata-only); replay-consistent = reproduced decisions/accounting on same physical states; physically cross-validated = separate tool/data/physical model; field-demonstrated = measured implementation. Do not equate any lower category with higher. 0.95–1.05 research band and 0.97–1.03 sensitivity retained; 0.90–1.10 regulatory reference not certified from hourly model. Numerical precision is not physical accuracy. Historical files retained.

P2.1 N12 update: hypothetical physical sensitivities show source voltage/tap effects >.027 pu, sampled signed minimum .880 and upper1.068 pu. DER support helps lower voltage but can cause upper-band exceedance in high-source scenarios. See P2_N12_FINDINGS.md. Same solver, no field inference.

P2.2 C1b supports same MV/tap dominance; nominal corrected pass not robust. Signed sampled house .896–1.092pu, internal LV max1.113, no thermal violations; all-LV failures449/347 signed/off. Internal nodes not customer regulatory measurement. See P2_C1B_FINDINGS.md.

P2.3 N14 10kVA reinforcement retains thermal margin but sampled signed min .895pu; three-model P2.1–3 source/tap dominate. P2.4a synthetic three-wire circuit independently checked against analytical reductions, not full network or field validated. See P2_SYNTHESIS_AND_SPLIT_PHASE_ENTRY.md.

P2.4b radial synthetic verification passes sweep vs nodal Newton (shared circuit law); demonstrates hidden L-N drop despite near-nominal L-L, but no actual service assignments/neutral/transformer evidence or separate OpenDSS engine. See P2_RADIAL_SPLIT_PHASE_FINDINGS.md.

11 Dec owner correction: all old AC feasibility and linked rankings legacy-conditional; hold new science pending source-to-model audit and corrected physical contract. Course notice1a15661f. No silent defaults or actual phase assignment. [Foundation audit](foundation_audit/README.md).

12 Dec review H-01: every audited PV-dependent legacy conclusion remains conditional on superseded resource. Corrected resource v2 source-qualified, no annual corrected outcomes yet. G-04/H-02: direct 240V injection cannot cancel neutral current; indirect voltage/current effects require replay. Field request2 highest priority; all five still prepared/not sent. [Part2/3 disposition](REVIEW_RESPONSE_PART2_3.md).

13 Dec superseding corrected RQ3 finding: ER5.2 105120/105120 converged, 12/12 annual cases with undervoltage (11278 case-hours),42 half-winding overload case-hours; legacy C1b load-only pass superseded in corrected conditional model, not measured existing feeder. ER5.3b sampled 0/186 common passing fraction; ER5.3c energy-only 83.51/74.28/63.42% self-sufficiency, sample AC pass78/78/76 of186; no annual DER feasibility yet. RQ1/2/4 historical hosting/ranking claims legacy-conditional pending corrected per-leg replay. [Part4](REVIEW_RESPONSE_PART4.md). Field requests prepared/not sent.

13 Dec ER5.3d corrected annual fixed causal P, Q0, nominal source/tap:315360/315360 converged,28294 adverse, all36 trajectories adverse, no export/primary/device/conductor flags,4 R60 block half overload case-hours. DER reduces UV but introduces U1/internal OV, especially severe long-route cases; conditional model not field finding. Stronger conductor and reserve tradeoff, no design optimum. ER5.3e compares tap-only and DER on same hours, no actual phase/tap setting adopted.

13 Dec ER5.3e: tap -1 grid-only at nominal source has 22/509 reference/severe adverse case-hours vs1860/9418 neutral;3/12 pass, no introduced flags, residual half overload under block. This conditional result does not authorize an EPM setting; upstream variation and DER joint response unresolved. [Combined stress](../../../../handover/ER5_3F_COMBINED.md). No field approval or new phase assignment.

13 Dec ER5.3f combined stress:8460/8460 converge,235 hours; tap-1 nominal load-only benefit does not carry to unmodified DER, max1.162515pu high source. No fixed tap/policy passes all sample hours across three source corners. No annual robustness; active-P discrete feasibility next, field data and actual leg/tap unverified.

13 Dec Part5 K01–08 disposition: ER53g finite-grid electrical feasibility only; no regulatory compliance, no device protective thresholds inferred from window, no causal curtailment or annual robustness. ER53h reclassifies reference/strict bands, internal bounds and signed leg flow without AC. Exact SKU regional settings, field and phase approvals open.

13 Dec ER53h: nominal R20/R40 reference engineering all12 annual pass per policy; strict all-terminal screen adverse, synthetic household reference not compliance. R20 high case-hours mostly other terminals, signed secondary reverse associated in77.34% reference/73.40% severe, positive primary import all; not causation or actual field evidence. ER53i local LL comparator conditional, manual example not deployed protection or controller settings.

ER53i stress local feedback: ideal inhibit improves engineering passes but reduces delivery, no device firmware qualification or annual inference. Early V-W loses33% selected-fixture energy, no extra pass benefit. ER53j conditional continuous annual comparison only, source corners not measurements; no actual settings adopted.

ER53j conditional cyclic8-year trajectories (one year per condition), zero protected reference engineering adverse; strict remains adverse. Ideal trip model not actual capability; annual DER energy unchanged in these corners only. ER53k energy-only outage upper bounds and historical cost headroom, no outage probabilities or actual bills. ER54a conditional direct Site A and existing A1 qualification, not field certification.

ER53k conditional energy adequacy only; no probability or actual service claim. Owner requests expanded outage duration and staggered recovery. Overnight all-hour continuous, matched equal cumulative outage and six-hour start factorial, no grid charge or SOC reset; ER54b conditional A1/C1a annual fixed hardware, no field certification.

14 Dec R2 PASS14/14; 3.82M conditional outage evaluations and210240 corrected annual A1/C1a rows. No actual island/probability, C1a severe adverse and no final architecture ranking. ER54c conditional 10kVA rating-specific candidate and B hypothetical routes, no adoption or actual phase/connection evidence.

14 Dec ER54c numerical witness qualification, not annual feasibility; 10kVA rating-specific historical candidate, no asset confirmation. WP3 historical raw GHI/temp source conversion retains uncertainty and no actual measured PV/dispatch; no AC-yield substitution. ER54d annual conditional proposed B geometry, peak compact exact reuse, no actual phase assignment or service certification.
