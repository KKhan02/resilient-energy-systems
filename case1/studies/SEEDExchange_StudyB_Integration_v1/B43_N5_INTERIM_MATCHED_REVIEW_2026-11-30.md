# Study B4.3 N5 interim matched evidence | 30 November 2026

**Partial matrix: 3/8 annual configurations authenticated.** No new solver, no final topology/rating choice. Source: case receipts [01](B43_Q0_01_ANNUAL_RECEIPT.json), [02](B43_Q0_02_ANNUAL_RECEIPT.json), [06](B43_Q0_06_ANNUAL_RECEIPT.json), exact annual trajectory SHA 63ea31041ed0879bbe78c1245bbf55ff17986c91bc7636731219ca4bd558136a in all three. All have identical cohort H11/H13/H16/H17/H18, same site and equipment, head Q0, AAC 1/0, 8760 converged and passing hours. All three archived annual result ZIPs recovered and CRC/size checked, hourly extrema and import/loss totals independently reconciled; committed archive hashes agree with runner.

| Case | Rating kVA | Condition | Vmin pu | Peak trafo % | Peak conductor % | Loss kWh/a | AC imports kWh/a | DER+AC import USD/a |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| B43_Q0_01 | 10 | REFERENCE | 0.983717294 | 24.878 | 3.856 | 554.071 | 2666.848 | 2186.64 |
| B43_Q0_02 | 10 | SEVERE | 0.975983872 | 25.950 | 4.003 | 572.374 | 2685.151 | 2191.95 |
| B43_Q0_06 | 5 | SEVERE | 0.970363468 | 50.757 | 4.012 | 315.591 | 2428.369 | 2117.48 |

## Exact matched contrasts so far

- Severe MST, 10 minus 5 kVA: Vmin +0.005620404 pu; peak loading -24.807 percentage points; network losses +256.783 kWh/a; AC imports +256.783 kWh/a; modeled DER+electricity cost +74.47 USD/a. Both pass every hour. Same exact trajectory, same PF and route factor; only transformer rating differs.
- 10 kVA MST, severe minus reference: Vmin -0.007733422 pu; losses +18.302 kWh/a; cost +5.31 USD/a. PF and length change jointly, so this is not an isolated PF or routing contrast.
- Original [network builder](../epm_gis_pandapower_v1/run_epm_validation.py#L78) sets vk=3%, vkr=1.8%, i0=2.5% and pfe_kw=.03*ROOT_FACTOR*kva/5. Per modeled equivalent scale, nominal no-load loss is 30 W at 5 kVA and 60 W at 10 kVA. Difference 30 W x8760=262.8 kWh/a nominal, close to the observed 256.783 kWh/a total-network increase. This is a plausible model-based explanation, not a component-resolved measurement, guaranteed actual iron loss, or independent vendor data. The hourly table stores combined transformer+line loss, so no exact disaggregation is available without an additional extraction. Do not silently change the original assumptions.

## Recovered geometry evidence

[Signed B31 numerical archive](outputs/b31_2026-11-28/B31_NUMERICAL_TABLES.zip), SHA e6e3eee673e0436c46916df1cfbe0384ffbb72444ed4088530c79c96f681f606; conductor_lengths.csv member independently inflated and CRC/size checked. Site B_G0033_S3, uniform AAC1/0, same geometry at both ratings. Lengths are model branch lengths, not survey or construction quantities.

| Condition | STAR m | MST m | Savings m | Savings % |
|---|---:|---:|---:|---:|
| Reference | 787.087 | 658.037 | 129.051 | 16.40 |
| Severe | 1259.339 | 1052.858 | 206.481 | 16.40 |

## Final N5 comparison gate

Wait for 03,04,05,07,08. All eight exact configurations and signed trajectories must authenticate. Match pairs by topology/rating/condition; keep PF and length as a combined scenario. Calculate full annual voltage/loading/loss/import/cost contrasts and conductor lengths, annualized network cost break-even conditional on both passing; if MST costs more in annual electricity, its permissible additional annualized cost advantage is the annual electricity difference (break-even per saved model meter only with same unit cost assumptions). Include failure hours and time distributions, no missing-to-zero conversion. Retain all signed original tables and outputs. Figure generation only after all eight are authenticated, in next stage 26 of professor_walkthrough; use Python source and output hashes and visual review. No new investment sizing or automatic topology/rating selection from this incomplete matrix. Real transformer no-load and load losses, conductor/route, phase, installation and protection/connection costs still need field evidence. Annual costs above exclude transformer/feeder CAPEX and related installation costs; no loss-integrated redispatch.

Five remaining jobs continue through pipeline 3133576397. No new pipeline submitted; do not repeat completed cases.
