# ARCH05 | Selected equipment redundancy conclusions
4 December 2026. Independent stored audit passed [pipeline 3155468351](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3155468351), job 18664735108. Original numerical audit archive SHA-256 2bc56c5a8623d8b203852473546bea9a61b24200bbee296c806ec5e4f55b597e. ARCH05 closed for the selected fixed-AC-injection hypothesis; no further automatic contingency campaign.

## Matched outcomes
All 128 two-hour starts (210 unique hours), 1,680 hourly records and 1,024 scenario windows reconstructed. No new AC or LP in audit. Maximum balance residual 0.00002887383475769223 kW; reuse deviation 8.881784197001252e-16; full-loss placement parity exact.

| Condition | Loss | Any violation /128 | At least one new failed hour /128 | Initially passing to failed / initially passing | Min V pu | Peak transformer % | Mean lost injection kWh | Mean extra PCC import kWh |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Reference | Central |23|21|20/125|.944181|121.168|2.256537|2.296020|
| Reference | H04 |5|5|5/128|.947609|102.410|1.128269|1.150136|
| Reference | H28 |3|3|3/128|.950610|102.274|1.128269|1.145949|
| Reference | Both |23|23|23/128|.944181|121.168|2.256537|2.313176|
| Severe | Central |107|23|18/39|.921670|127.033|2.256537|2.297715|
| Severe | H04 |100|20|16/44|.925054|107.737|1.128269|1.157943|
| Severe | H28 |89|8|5/44|.929703|107.514|1.128269|1.150732|
| Severe | Both |107|27|23/44|.921670|127.033|2.256537|2.326273|

Reference pair both pass123, only H04 loss fails2, only H28 loss fails0, both fail3; severe26/13/2/87. H04 survival is more effective on this sample, but not universally. Full loss yields identical electrical results on the matched graph; incremental imports differ because original operating losses differ. H25 is the minimum-voltage house during 106/113 unique severe full-loss failed hours; H29 in7. These counts do not measure all affected houses or imply undervoltage on every thermally failed hour. Grid remains available. No energy-not-served, actual failure rates, recovery, protection, islanding, DC behavior or deployment claims. Stress windows overlap and are not annual probabilities. No installed-cost parity assumed.

## Decision
Integrate qualified results into vulnerability register and team WP5, retain field, device, economics and regulatory evidence gates. Return priority to C1 original archive recovery, then distinct Site A geometry and conductor approval; C2 conditional. No new physical assumptions.

[Original numerical audit](../studies/architecture_comparison/outputs/arch05b_2026-12-04/ARCH05B_INDEPENDENT_AUDIT.zip) | [Stage31](31_Equipment_Redundancy/) | [Verified figure manifest](ARCH05_FIGURES_108_111_VERIFIED_MANIFEST.json).
