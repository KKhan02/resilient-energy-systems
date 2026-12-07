# WP2.4c.6j pending | Mitigation and dispatch interaction pre-screen
7 Dec 2026, 21:04 CET checkpoint. Local transfer3166175018 still waiting_for_resource, producer18732815650 not started, publisher18732815651 created. Course3166173082 job18732799007 running on same dedicated runner60033802 at inspection. No cancellation, new job, protected ref or settings changes.

## Reused evidence
Source-pinned 7629ebfd (factorial regions.csv, 45 rows) and 15b1c3a6 (joint annual failures.csv, 18 rows), both preserved at research f474f17d. From each of five persistent severe timestamps, compare the actual B5/B6/B7 AC discharge from signed annual failures against the lowest *tested* strict feasible P in each factor cell, not a continuous boundary. Positive gap = max(0, tested minimum - actual P), one-hour samples. Sum only cells with witness; blank for no-witness. Above sampled minimum is not exact AC parity, no chronological energy or installed capacity claim. This is postprocessing, no AC/LP. Counts and summed gaps kWh (B5/B6/B7):
|PF|Route|Witnesses|Below minimum counts|Sum positive gaps|
|---|---|---|---|---|
|.95|1|5/5|5/5/4|4.113514/3.469745/2.353435|
|.95|1.3|3/5|3/3/2|5.452535/4.808766/3.678678|
|.95|1.6|0/5|n/a|n/a|
|.98|1|5/5|0/0/0|0/0/0|
|.98|1.3|5/5|5/5/4|5.302001/4.658233/3.555629|
|.98|1.6|3/5|3/3/2|6.126730/5.482961/4.371149|
|1|1|5/5|0/0/0|0/0/0|
|1|1.3|5/5|0/0/0|0/0/0|
|1|1.6|5/5|5/4/3|3.894479/3.576373/2.754994|

Even unity PF at route1.6 cannot be declared to fix all five hours with current schedules. Need distinguish network-only fixed dispatch and joint network/dispatch, not equate static witness with annual feasibility. No PF correction or physical line design adopted. Actual route impedance/phase/asset evidence and itemized costs still open. Historical R70 B6->B7 energy-only cost delta31.9354 USD/a (annual 4438.1426 to4470.0780), 25y/6% PV factor12.783356 ->408.24 USD cost-equivalent NPV, not installed upgrade budget or equal service. Severe annual loss savings2.798025 kWh; at historic .29 USD/kWh =.811427 USD/a separately, not double count if already in cost boundary. B7 retains all five persistent events, so higher battery energy alone does not demonstrate network remedy. No pricing a voltage violation as ENS or avoided outage.

Next gate: independently qualify local transfer 8 signed files, verify annual overlays and unchanged energy. Close bounded correction thereafter absent material evidence. For mitigation, first reuse exact existing sampled P when available; distinguish actual fixed schedule replay and conditional joint dispatch. Compare approved PF/route sensitivity only; any physical R/X, conductor, compensation hardware, cost or controller change requires evidence and user discussion. No new pipeline while current campaign outstanding. Independent cross-check of gap table by source-pinned arithmetic recommended before formal publication.
