# Fixed-design corrected tariff × export credit sensitivity | 14 Dec 2026

Stored qualified FA5.1/5.3/5.4b/5.4c summaries only; no new AC or LP. Mixed controller fixed portfolio replaces five historical RELEASE cohorts with corrected RELEASE; remaining five retain HOLD. A0 and A1 alternatives, STAR/MST alternatives, no summing alternatives.

Incremental battery proxy net benefit relative to PV only = avoided import kWh × tariff − foregone export kWh × credit − annualized battery proxy. Use historical 426951.07229 COP/module/year from course_candidate_tradeoff_2026-12-11/METHOD.md (replacement/salvage scenario), not an authenticated installed price. Tariff proxies 454.2/567.75/1062.8 COP/kWh, credit 0/500 sensitivity, zero export once per tariff. 72 rows, two conditions, two assignments, two geometries, both policies. No actual household bill claim. PV-only and BESS inverter price differential, exact installation, protection, LV costs, maintenance, actual tariff/billing and avoided outage cost not included. Thus incremental partial proxy, not whole-system NPV, not final candidate choice. No missing costs assumed zero.

| Reference STAR assignment | Tariff COP/kWh | Export credit COP/kWh | Incremental net benefit COP/year |
|---|---:|---:|---:|
| A0 | 454.2 | 0 | -1,697,810 |
| A0 | 454.2 | 500 | -6,112,825 |
| A0 | 567.75 | 0 | -734,671 |
| A0 | 567.75 | 500 | -5,149,686 |
| A0 | 1062.8 | 0 | 3,464,375 |
| A0 | 1062.8 | 500 | -950,640 |
| A1 | 454.2 | 0 | -1,124,065 |
| A1 | 454.2 | 500 | -5,217,873 |
| A1 | 567.75 | 0 | -230,966 |
| A1 | 567.75 | 500 | -4,324,774 |
| A1 | 1062.8 | 0 | 3,662,726 |
| A1 | 1062.8 | 500 | -431,082 |

Net benefit changes sign with tariff and export credit. All fixed cases retain electrical exceedances; positive proxy economics is not proof of implementation viability. Candidate-size comparison and conditional outage value must be added after FA5.4d qualification. Evidence: [prior economic method](../results/course_candidate_tradeoff_2026-12-11/METHOD.md), [price register](../config/CR07A_COMPONENT_COST_REVIEW.csv), [fixed HOLD](FA54B_FIXED_HOLD.md), [fixed RELEASE](FA54C_RELEASE_AND_CANDIDATES.md).
