# FA2.7 | Historical investment decisions and course transformer evidence

12 December 2026. Research source `7dcb66c1b64800e6e48f998d2818baf8c434d7a6`. Course source `a8916b40f54640cb04d9fa64a7a6bb6881b9a4b0`. Static archive readback and energy-balance arithmetic only. Zero new solver runs. The foundation holds continue.

## All 6,840 investment tasks accounted for

The [complete investment CSV](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/case1/studies/pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv) and [resumable checkpoint](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/case1/studies/pypsa_joint_optimization_v1/outputs/full_study/checkpoint.jsonl) match on all archived result fields, allowing machine rounding for numeric fields. The checkpoint was recovered by contiguous line ranges. The reconstructed bytes match Git blob `ac56421410e3589a584e08950e8d55570bde38f9` and SHA-256 `7865c77a3d3f9c8cb4b5ec18dbbb2e373ae2bebfe6bdc88c83fff3319b9ec5fd`. The complete CSV SHA-256 is `6df9b26188aad2189a942689a904cd418ff87046a9764e71d7de7743ffb651c9`.

The 12 synthetic cohorts comprise 5 through 15 households, including two distinct eight-house sets. Each cohort has 570 tasks across five assumed ratings (5, 10, 15, 20 and 25 kVA). All 6,840 expected task keys are unique and present. The 25 kVA rating here is a historical sizing sensitivity. Both eight-house sets total 15,184 kWh/year, but H01 uses profile indices 1 through 8 and H02 uses 1 through 7 plus 9. These are historical synthetic indices, separate from the later 35-property map.

| Historical task | Total | Successful, positive PV | Successful, forced zero PV | Infeasible |
|---|---:|---:|---:|---:|
| Fixed PV, minimize cost | 4,980 | 4,917 | 53 | 10 |
| Fixed battery modules, minimize cost | 1,020 | 1,010 | 0 | 10 |
| Minimum self-sufficiency, minimize cost | 480 | 480 | 0 | 0 |
| Fixed budget, maximize self-sufficiency | 360 | 360 | 0 | 0 |
| Total | 6,840 | 6,767 | 53 | 20 |

Every one of the 6,820 successful rows records 8,760 hours and frozen CRLF source SHA-256 `b03e9274d40fcc486eddc54a2cada013c1493bd5562216f27e984f4d5d5d1e08`. [The data loader](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/case1/studies/pypsa_joint_optimization_v1/run.py) divides the source DC kW by 5.22 and independently selects household demand columns. [The campaign entry point](https://gitlab.com/KKhan02/resilient-energy-systems/-/blob/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/case1/studies/pypsa_joint_optimization_v1/full_study.py) passes those inputs to all four task families. The 20 infeasible rows record the failure reason and task key. Their exception path does not write a source hash. Their provenance is attributed through the shared loader.

**Disposition.** The 6,767 positive-PV rows are exposed to the resource correction. Before using an old optimum for sizing, cost, self-sufficiency or a frontier, evaluate the corrected problem for the relevant decision. A fixed-hardware replay can establish the performance of that candidate. It cannot certify optimality among other candidates. The 53 zero-PV optima can serve as PV-independent controls under the previous electrical, cost and demand assumptions. Their status under a corrected feeder model remains open. See the [complete task register](tasks.csv.gz) and [counts](counts.csv).

## Why all 20 recorded infeasibilities survive the PV-only change

All occurred in the assumed 5 kVA case. For each task we constructed a necessary supply bound under each hourly resource. The original model fixes load PF at 0.98, limits transformer apparent power to 90%, allows no unserved load or grid charging, and enforces cyclic battery SOC. With demand D and reactive demand Q, grid supply cannot exceed sqrt((0.9 S)² − Q²). The AC energy required from local supply is at least the hourly sum of the positive demand excess above that bound. These tests are necessary conditions. They do not establish feasibility for other cases.

* Seven zero-panel cases have positive annual excess. Cyclic storage cannot supply any net annual energy with zero PV and no other charging source.
* Seven zero-battery and three one-module cases have a PV-free interval in which the grid plus a full battery cannot cover demand. For 13 homes, one module delivers at most 4.005 kWh AC, while the 12-hour interval starting 9 September at 18:00 needs 4.723 kWh.
* Three one- or two-panel cases fail even after crediting all available PV at inverter efficiency and granting full starting charge in the largest allowed bank (16 modules, 64.075 kWh AC). With 15 homes and two panels the corrected profile leaves 97.294 kWh to cover during the identified interval. The bound falls short by 33.218 kWh.

The [40 interval or annual checks](infeasible_witnesses.csv) record both resource versions, inclusive dates and margins. The smallest shortfall is 0.007722 kWh. These are model-specific mathematical bounds. Changes to demand, transformer margins, reactive support, charging rules or electrical architecture require a fresh assessment. The three historical course CR03a infeasibilities are a separate population and remain open.

## Derived outputs and replay order

All 60 classified fixed-PV tables contain the same 4,980 task identities, statuses, source hashes and reported annual cost and self-sufficiency as the main table within serialization precision. The 25 equipment-rating/self-sufficiency envelope maxima can be regenerated from that table. They depend on the old objectives and resource. The reported upper edge of 15 homes was the search boundary.

The three [shortlisted annual dispatches](https://gitlab.com/KKhan02/resilient-energy-systems/-/tree/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/case1/studies/pypsa_joint_optimization_v1/outputs/full_study/shortlisted_hourly) reproduce frozen PV availability and their selected household demands at every one of 8,760 timestamps to within 5.1e-8 kW (CSV rounding). Their 5 kVA fixed-PV cost selections are 26 panels for seven homes, 34 for nine and 41 for twelve. These are historical winners. Re-rank before publishing corrected winners.

1. Preserve original demand, archived task keys, solver statuses, geographic evidence and historical result files. Maintain the 53 and 20 controls with their exact assumptions.
2. Keep the independent course release path. Qualify its fixed transformer territories, full 120 V household assignments, transformer winding and conductor/neutral model, and device limits. Reassess the 33 stored CR03a trajectories and three course infeasibility screens under the released course inputs.
3. For extended research, prioritize investment tasks that supply the claims being carried forward. Use the corrected hourly DC series at the model input. Compare matched hardware first, then re-optimize the relevant competing designs when the claim is optimal sizing or ranking.
4. Regenerate the classified tables, envelope, selected dispatches, economic/ENS summaries and report figures from the corrected parent decisions they actually use. The count 6,767 measures historical exposure, not a blanket authorization to submit 6,767 solves.

## Direct readback of the four archived PDFs

Each original in the [EPM source folder](https://gitlab.com/KKhan02/resilient-energy-systems/-/tree/7dcb66c1b64800e6e48f998d2818baf8c434d7a6/Energy%20Community%20-%20San%20Rafael/EPM%20Data) was downloaded, byte-hashed and text-extracted. The two tables below were also checked on rendered pages.

| File | Pages and relevant evidence | SHA-256 |
|---|---|---|
| GM-02 loss guide | 25 pages. Annex A, p. 22, Table 3. For 5 kVA the permissible maxima are 30 W no-load, 90 W load loss at 85 °C, 2.5% no-load current, 3% short-circuit voltage at 85 °C. Note 3 assigns sub-5 kVA values to agreement between purchaser and manufacturer. These are specification bounds. | `48e98e1cd5ba24dd340fcb97b7aa448d7f60332946e7c18ff64a9395fb00b4f1` |
| RA4-100 metering | 42 pages. Page 12, Table 3, gives the 7,620 V / 240–120 V single-phase class and rated secondary currents of 12.5 A at 3 kVA and 20.8 A at 5 kVA. The factor 1.2 column is for metering selection. Winding thermal overload, field leg assignment and 3 kVA loss/leakage parameters require separate evidence. | `179848700d094082be35d5ce5a4e66a88ca7827ff737ad5e0da91185eac02b32` |
| ET-TD-ME01-16 | 15 pages. Page 5 covers individually XLPE-insulated ACSR, including transformer downleads and underground secondary applications. It cannot establish the phase or messenger construction or the primitive impedance matrix of the mapped aerial AAC secondary. | `aefe0ece16ad55fdf66f0156bc9283e49067b4c0ea80a83ba24f68d6947e3616` |
| CORNARE 112-1037-2019 | 5 PDF pages. Regional environmental/forestry administrative record. No equipment rating was taken from this document. | `5d1494a213220dc4d9cd8397e68454302c129660b2e6bed044d005b588c28e0d` |

RA4-100 corroborates the *nominal current calculation* used in the working transformer contract. Installation-specific winding arrangement, service mapping, neutral return and bonding remain unresolved. No physical input was adopted from these PDFs in this audit.

## Reproduce the task register

Run [audit_investments.py](audit_investments.py) with the archived full-study directory, frozen source CSV, compressed FA2.6 hourly comparison and a new output directory. It verifies the grid and exported tables and writes the task register, counts and infeasibility bounds. It uses Python, pandas and NumPy. No optimization or power-flow solver is invoked.

```bash
python "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/foundation_audit/fa2_7_investment_audit/audit_investments.py" \
  "case1/studies/pypsa_joint_optimization_v1/outputs/full_study" \
  "Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv" \
  "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/foundation_audit/fa2_6_pv_resource/hourly.csv.gz" \
  fa27_investment_readback
```

SHA-256 of decompressed task register `bbd3c22a8b00b75c138a57fbcccf87767db4cf87727f48ae71d7a66f56f55df9`. Source lineage and archive eligibility are now resolved for this investment population. An exhaustive map of all later publications and physical qualification of the corrected model remain separate work.
