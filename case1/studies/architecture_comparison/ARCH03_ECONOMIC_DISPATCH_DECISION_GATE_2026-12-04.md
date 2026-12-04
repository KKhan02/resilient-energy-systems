# ARCH03 economic and dispatch decision gate | 4 December 2026

Read-only analytical extension of qualified ARCH02, not a new simulation. Source exact audit ZIP SHA256 8e8fd14eb717841bfd68e9f86dac63cb176be1fc9309b6b760f295dfdb4cdde2, stored c568d130. Same 40p/8 modules/12 kW DC/12 kVA/T5 N12 fixed proportional schedule; price sensitivity 0.29 USD/kWh, not confirmed EPM tariff. Baseline centralized within each topology and condition. All site and extra infrastructure cost gaps remain.

## Economic break-even threshold

Use existing historical 25-year, 6% real discount basis. Illustrative present value of constant annual modeled savings S: PV=S*(1-(1+0.06)^(-25))/0.06 = S*12.783356158. This assumes unchanged annual savings, no differential residual value, replacement or O&M; not a new performance forecast or vendor quote. More generally incremental capital + PV(differential operating/replacement costs minus residual value) <= PV(S). Negative threshold means no positive incremental capital is justified by these modeled savings alone.

| Alternative | Annual savings USD | PV of 25 years USD | Resolved electrical hours | Both fail hours |
|---|---:|---:|---:|---:|
| MST_SEVERE_K | 41.75 | 533.70 | 34 | 81 |
| MST_SEVERE_HA | 26.43 | 337.90 | 32 | 83 |
| MST_SEVERE_HB | 15.33 | 195.94 | 2 | 113 |
| MST_REFERENCE_K | 25.38 | 324.39 | 2 | 0 |
| STAR_SEVERE_K | -27.44 | -350.72 | 0 | 0 |

Do not attach economic worth to electrical violation hours absent validated outage/impact relationship or willingness-to-pay evidence. Severe MST fixed dispatch still fails; neither cost nor avoided failures establish implementability. Reference MST K is a promising comparative case but not field-qualified. STAR K cannot justify positive incremental capital from import savings alone. Architecture-specific equipment costs, number of sites, local AC/DC BOS, connection, metering, land, protection, labor and replacements require separately evidenced prices. Do not price these at zero. Geometry length difference of STAR vs MST is not a comparison of architecture-specific connection costs within a fixed graph.

## Next bounded research choice: independent site dispatch

ARCH01/02 used identical irradiance, equal equipment splits and forced 50/50 injection. Identical local PV and battery constraints with a common lossless AC energy pool can admit the proportional solution as optimal, so simply removing the split in an otherwise lossless objective need not create measurable economic or electrical improvement. A changed objective or explicit location-dependent AC constraint is required to make the experiment informative. Propose retaining the single PCC, 5kVA stratum, N12 cohort, 20+20 panels, 4+4 modules, 6+6kW battery and 6+6kVA inverter, 20% min SOC and cyclic states, no grid charging, Q0 and common AC supply. Each DC bank connected only to its own PV/inverter, no battery-to-battery or fictitious DC transfer; do not add AC-side charging without separate engineering decision. Compare constrained site-specific active-power schedules while maintaining full annual chronological SOC, first using a small matched failure-event set and feasible two-site P region (respect aggregate P and individual inverter/battery limits). Diagnose potential redistribution benefit before authorizing a bounded chronological LP and independent annual AC validation. Preserve proportional result as control. Avoid all-year blind two-site grids; do not add new tariff, conductor, transformer or outage assumptions. Site-specific resource shading would be a separate later sensitivity after WP3 qualification. This operating-policy extension is a proposal, not encoded/approved by this entry.

## Integration priorities

Recover C1 original archive through owner-authenticated download; no repeated CI_JOB_TOKEN retry. Finish ARCH02 Python publication and WP3 qualification without new solves. Collect WP2 cost evidence, WP4 hardware capability and WP1 conditional resilience baseline. Then compare economically feasible alternative architecture with matched controls and conditional outage adequacy without equating AC screen violations with outages.
