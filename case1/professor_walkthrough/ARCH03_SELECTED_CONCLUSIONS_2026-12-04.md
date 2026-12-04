# ARCH03 selected conclusions | 4 December 2026

Independent final audit [pipeline3154805972](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3154805972), 35,040 matched AC rows, 17,047 unchanged-input comparisons,93 target comparisons. Maximum balance residual 2.54553e-5 kW, max target metric delta 9.83391e-10. Original audit archive 9808 bytes, exact SHA 476f10df8e0623e183bcba1433290102ab596f781ae4bc8c7841ac7846a29a64, b5af235b. No further corrective optimization.

| Case | Failed hours | Minimum voltage pu | Hours below .97 pu | Loss kWh | PCC import kWh | Equipment + imports USD/a |
|---|---:|---:|---:|---:|---:|---:|
| central | 115 | 0.926498 | 2371 | 637.244 | 5374.907 | 5042.40 |
| baseline | 81 | 0.930590 | 794 | 493.286 | 5230.943 | 5000.65 |
| prior | 12 | 0.937017 | 810 | 491.285 | 5228.943 | 5000.07 |
| final | 2 | 0.949006 | 811 | 490.678 | 5228.336 | 4999.90 |

All 93 target hours pass, two new H25 evening violations remain: 2025-04-04 20:00:00, 0.949005884pu, zero PV/P, local start reserve 0.839524kWh; 2025-05-01 20:00:00, 0.949781706pu, zero PV/P, local start reserve 1.482721kWh. Final energy-only imports4737.683kWh, curtailment1653.970kWh DC, EFC289.921, physical floor20%, unchanged within numerical precision. Electrical compliance 8758/8760, not reliability or availability. Peak transformer98.23954%, no export or line/transformer overload. No hardware increase. Equal allocation is sufficient for 93 sampled targets; flexible allocation lowers sampled required power at31 initial targets, no annual advantage established. Perfect foresight, not a practical controller; no field or outage claim.

Cost comparison on historical 0.29 USD/kWh and aggregate equipment proxy. Central to final clustered modeled savings 42.50578USD/a, 25yr/6% constant-savings PV 543.37USD. Dispatch alone vs original clustered 0.75605USD/a, PV 9.66USD. Actual capital/BOS, separate inverter count, site and control costs unpriced. Matched hardware does not prove equal installed costs; no valuation of avoided violations. Do not rank final installed economics. See Stage29 figure pairs and signed numerical sources.
