# Stage 28 | Matched annual architecture comparison

Figures 93–97 active. Original exact PNG/SVG pairs and ZIPs preserved; 15/15 SHA readbacks and 10/10 ZIP member CRC checks, five PNGs visually inspected. [Verified manifest](../ARCH02_FIGURES_93_97_VERIFIED_MANIFEST.json).

- [Figure 93](original_runner/2026-12-04/93_architecture_voltage_lower_tail.png): Annual lower-tail voltage ranking; 400 lowest of 8760 per case. [SVG](original_runner/2026-12-04/93_architecture_voltage_lower_tail.svg)
- [Figure 94](original_runner/2026-12-04/94_architecture_electrical_limits.png): Annual electrical screen failures and peak transformer loading. [SVG](original_runner/2026-12-04/94_architecture_electrical_limits.svg)
- [Figure 95](original_runner/2026-12-04/95_architecture_loss_components.png): Annual solved feeder and transformer loss components. [SVG](original_runner/2026-12-04/95_architecture_loss_components.svg)
- [Figure 96](original_runner/2026-12-04/96_architecture_matched_event_chronology.png): Matched event chronology; electrical violations not outages. [SVG](original_runner/2026-12-04/96_architecture_matched_event_chronology.svg)
- [Figure 97](original_runner/2026-12-04/97_architecture_operating_cost_contrasts.png): Annual modeled equipment plus import savings; infrastructure excluded. [SVG](original_runner/2026-12-04/97_architecture_operating_cost_contrasts.svg)

Fixed proportional dispatch, 40 panels/8 modules/12 kW DC/12 kVA inverter, 5 kVA transformer; reference PF .98 route factor 1, severe .95/1.6. No new AC/LP. Electrical violations are not outage events. Dense event marks may overlap; use exact matched event tables for counts. STAR voltage curves nearly coincide. No field or installation economics certification.

[Original failure job](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18646078531) retained; corrected generation job18648080432 passed after exact schema correction and preflight. Historical evidence unchanged.
