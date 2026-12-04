# ARCH04 selected conclusions | 4 December 2026

[Independent audit3155283327](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3155283327), all26280 reconstructed annual records,2071 unique new AC, max reuse P error4e-10kW, max balance2.58108e-5kW, loss reconciliation2.08167e-16kW. Exact audit archive ebebde84,12052 bytes SHA367227771b8b98f6f4dd9cf6697a83f4ed82e56084c9de95d1ebb16e85f15e5e. 26,211 independent conditional event replays previously qualified. No new AC/LP for final qualification.

| Policy | Mean ENS kWh/event | Full 24h events /8737 | Failed annual hours | Overload hours | PCC imports kWh | Equipment + imports USD/a | Incremental USD/a |
|---|---:|---:|---:|---:|---:|---:|---:|
| R20 | 12.992894 | 1104 | 82 | 22 | 5231.293 | 5000.76 | 0.00 |
| R40 | 9.031896 | 1435 | 84 | 22 | 6672.580 | 5418.73 | 417.97 |
| R60 | 6.323817 | 2138 | 147 | 31 | 8773.014 | 6027.86 | 1027.10 |

R40 vs R20 mean conditional ENS −30.4859%, R60 −51.3286%; no matched outage window worsened in energy-only model. R40 adds2 annual failure hours, R60 adds65, none resolved; 151 distinct hours fail across original ARCH02, ARCH03f and the three causal policies. All three fixed reserves fail main electrical limits, so R40 is only an intermediate trade-off candidate, not an accepted feasible solution. Full-year comparisons account for actual modeled network loss, but assume full demand supplied through grid slack even at violations. No actual tariff or certified supply. No added cost monetization for conditional ENS, no outage probabilities, no actual intentional islanding proof. Battery replacement/O&M historical proxy remains fixed; different EFC do not establish actual life or cost savings. Perfect-foresight ARCH03f not causal. No automatic tuning. Next matched inverter loss screen under WP1 S06 two-hour duration, grid available, fixed surviving signed P. No DC-charging or recovery assumptions.
