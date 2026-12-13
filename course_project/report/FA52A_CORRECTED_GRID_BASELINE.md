# Corrected course results | grid-only network and terminal uncertainty

13 December 2026. Working report section, not a final installation recommendation. FA5.1 and FA5.2a only. The 11 December report and figures are retained as legacy conditional evidence, not corrected performance claims.

## Model boundary
34 matched synthetic households, each 1,898 kWh/year, 64,532 kWh/year in each five-territory portfolio. A0 is a provisional mapped assignment; A1 is a hypothetical nearest-transformer reassignment of three households. STAR and MST are mutually exclusive proposed geometries at 92395. No physical reconnection, cost or installed terminal assignment is verified. Full-household 120 V L-N service, explicit metallic neutral, fixed terminal hypothesis and winding current limits. Reference PF .98, source 1 pu, tap nominal. 114–126 V household and 228–252 V L-L are research screening bands, not proof of regulatory compliance. Hourly limits are not transformer thermal lifetime predictions.

## Results
87,600 original and 175,200 new annual electrical states, all converged; independent equation audit PASS for all 30 cases. No case is free of screen exceedances. Counts below are hours with at least one electrical screen exceedance, not household-hours or outage hours. The ten-case sum compares alternative geometries and memberships and is not one physical portfolio.

| Network | ID alternating | Distance alternating | Distance block |
|---|---:|---:|---:|
| A0 / 106039 / mapped | 1359 | 2356 | 2393 |
| A0 / 113699 / mapped | 26 | 26 | 27 |
| A0 / 85398 / mapped | 639 | 639 | 1009 |
| A0 / 94022 / mapped | 2596 | 1802 | 2521 |
| A1 / 106039 / mapped | 1832 | 347 | 454 |
| A1 / 113699 / mapped | 785 | 488 | 2902 |
| A1 / 85398 / mapped | 796 | 1021 | 1655 |
| A1 / 94022 / mapped | 1395 | 512 | 577 |
| SHARED / 92395 / mst | 1699 | 1699 | 2436 |
| SHARED / 92395 / star | 733 | 733 | 742 |

![Corrected terminal sensitivity](../figures/FA52A_terminal_exceedances.svg)

| Hypothesis | Exceedance case-hours | Winding overload case-hours | Minimum household V | Sum losses across alternatives (kWh) |
|---|---:|---:|---:|---:|
| ID alternating | 11860 | 454 | 103.90 | 5706.78 |
| Distance alternating | 9623 | 430 | 103.90 | 5600.83 |
| Distance block | 14716 | 818 | 103.20 | 5748.55 |

Distance alternating reduces the sum of screen exceedances, but worsens some territories. No post-hoc per-territory selection of favourable wiring is justified. Retain ID_ALTERNATE as reference and alternatives as uncertainty. The independent FA5.1 audit identified 331 winding overload hours with primary current within limit. Worst household voltages occur at 19:00 or 20:00 in all ten reference configurations. Synthetic peak coincidence, provisional membership, impedance proxies and real infrastructure limitations are competing explanations; EPM metering and actual terminal/route confirmation are needed. Battery peak support and evening availability are distinct from PV daytime self-supply. No corrected DER, outage or economic result is implied by these grid-only findings.

## Evidence and review
[FA5.1 manifest](../results/fa51_pipeline_3190604982/manifest.json), [FA5.1 independent audit](../models/corrected_v1/FA5_1_INDEPENDENT_RECEIPT.json), [FA5.2a manifest](../results/fa52a_pipeline_3191858674/manifest.json), [publication receipt](../results/fa52a_pipeline_3191858674/publication_manifest.json). The [11 December independent review](../studies/INDEPENDENT_REVIEW_2026-12-11.md) predates the corrected foundation. Its synthesis, uncertainty, margin, cost, and field-boundary recommendations remain applicable; its historical quantitative conclusions cannot be presented as corrected results. The existing report drafts and F01–F18 figures were created after the review's evidence cutoff and need corrected-number replacement where dependent. The next source-voltage campaign uses fixed reference terminals; no unapproved new parameter range. Threshold diagnostics will be recomputed from all 30 archived annual states without new baseline solves.
