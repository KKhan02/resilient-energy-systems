# FA5.4a stored-data decomposition and scalar battery sizing

Pipeline 3192940671 both jobs PASS; publication e0fa2ba3. Exact 60 prior archives, 525600 electrical states, 400 sizing rows, 3504000 scalar case-hours. New AC/LP zero. Readback manifest and file SHA pins in FA5_4A_RECEIPT.json.

## Voltage-drop decomposition at worst household time

| Condition | Case | Household | Voltage V | Transformer drop V | Feeder drop V | Individual service drop V |
|---|---|---|---:|---:|---:|---:|
| REFERENCE | A0 / 106039 / mapped / ID_ALTERNATE | H16 | 108.48 | 2.84 | 6.36 | 2.32 |
| REFERENCE | A0 / 113699 / mapped / ID_ALTERNATE | H04 | 112.74 | 2.30 | 4.39 | 0.57 |
| REFERENCE | A0 / 85398 / mapped / ID_ALTERNATE | H14 | 107.90 | 1.13 | 0.89 | 10.08 |
| REFERENCE | A0 / 94022 / mapped / ID_ALTERNATE | H01 | 104.02 | 2.80 | 6.08 | 7.11 |
| REFERENCE | A1 / 106039 / mapped / ID_ALTERNATE | H16 | 107.74 | 3.22 | 7.05 | 1.99 |
| REFERENCE | A1 / 113699 / mapped / ID_ALTERNATE | H03 | 108.62 | 3.31 | 6.92 | 1.14 |
| REFERENCE | A1 / 85398 / mapped / ID_ALTERNATE | H14 | 108.18 | 1.28 | 0.49 | 10.06 |
| REFERENCE | A1 / 94022 / mapped / ID_ALTERNATE | H01 | 105.69 | 2.31 | 4.79 | 7.21 |
| REFERENCE | SHARED / 92395 / mst / ID_ALTERNATE | H33 | 103.90 | 1.04 | 15.05 | 0.01 |
| REFERENCE | SHARED / 92395 / star / ID_ALTERNATE | H33 | 106.16 | 1.11 | 0.00 | 12.73 |
| SEVERE | A0 / 106039 / mapped / ID_ALTERNATE | H11 | 106.34 | 3.51 | 4.60 | 5.55 |
| SEVERE | A0 / 113699 / mapped / ID_ALTERNATE | H10 | 110.39 | 2.33 | 0.04 | 7.24 |
| SEVERE | A0 / 85398 / mapped / ID_ALTERNATE | H14 | 100.06 | 1.31 | 1.04 | 17.59 |
| SEVERE | A0 / 94022 / mapped / ID_ALTERNATE | H01 | 98.18 | 3.23 | 6.05 | 12.54 |
| SEVERE | A1 / 106039 / mapped / ID_ALTERNATE | H16 | 105.87 | 3.65 | 7.22 | 3.26 |
| SEVERE | A1 / 113699 / mapped / ID_ALTERNATE | H03 | 107.48 | 3.60 | 7.06 | 1.86 |
| SEVERE | A1 / 85398 / mapped / ID_ALTERNATE | H14 | 100.36 | 1.49 | 0.61 | 17.54 |
| SEVERE | A1 / 94022 / mapped / ID_ALTERNATE | H01 | 99.94 | 2.65 | 5.09 | 12.32 |
| SEVERE | SHARED / 92395 / mst / ID_ALTERNATE | H33 | 91.09 | 1.27 | 27.62 | 0.02 |
| SEVERE | SHARED / 92395 / star / ID_ALTERNATE | H33 | 95.85 | 1.31 | 0.00 | 22.84 |

These are exact telescoping voltage magnitude differences at the same time and household, not summed absolute phasor drops. Downstream voltage losses dominate at several sites. The maximum change in a branch neutral-current phasor between paired grid/PV archives is 0.2226 A, confirming constant-power loads can indirectly change downstream currents. No actual field compliance claim.

## Energy sizing

Illustrative HOLD scalar opportunity, zero export, reference, A0 106039, R20.

| Modules | Import kWh | Curtailment DC kWh | Charge DC kWh | Discharge DC kWh |
|---:|---:|---:|---:|---:|
| 0 | 17143.70 | 371.30 | 0.00 | 0.00 |
| 1 | 16828.59 | 22.15 | 349.15 | 331.69 |
| 2 | 16808.59 | 0.00 | 371.30 | 352.74 |
| 3 | 16808.59 | 0.00 | 371.30 | 352.74 |
| 4 | 16808.59 | 0.00 | 371.30 | 352.74 |

At this site scalar benefit saturates by two modules at R20. This does not select an optimal battery or change the frozen module/reserve inputs. Coupled fixed hardware replay must qualify actual operation and loss/voltage effects. [Full scalar screen](../results/fa54a_pipeline_3192940671/energy_screen.json) and [drop decomposition](../results/fa54a_pipeline_3192940671/voltage_decomposition.json).

## Overnight execution

Ghana native delayed handoff pattern adapted to existing course protected branch. Since predecessor already published, 1-minute delayed handoff verifies exact published predecessor files rather than guessing a completion time. Four serial scientific stages and final atomic publisher. All later stage input parameters frozen and independent of sizing results. No scheduled ChatGPT task. No weakening of publisher branch pin. Future independent campaigns should be batched in one CI pipeline before the preceding execution starts. Cross-pipeline queuing during active guarded publication would require a separately approved protected execution ref and compatible publication design, not an unprotected staging run.
