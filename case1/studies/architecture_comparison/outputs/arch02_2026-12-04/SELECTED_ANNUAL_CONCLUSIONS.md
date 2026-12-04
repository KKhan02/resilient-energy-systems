# ARCH02 selected annual conclusions | 4 December 2026

Independent stored evidence audit PASS, pipeline 3151848444, job 18636404327. Eight source ZIPs, 24 members, 70,080 converged annual rows, 288 exact sampled regressions, max balance residual 2.7233820981686918e-05 kW; zero new AC/LP. Original audit archive SHA256 8e8fd14eb717841bfd68e9f86dac63cb176be1fc9309b6b760f295dfdb4cdde2, 9549 bytes, four trace chunks. The standalone JSON is the parsed trace receipt; exact original receipt and CSVs inside ZIP.

Matched N12 B_G0329/S1, 40 panels, 8 modules, 12 kW DC battery, 12 kVA inverter, 5 kVA transformer, identical aggregate dispatch, Q0, fixed equal split for two sites. Reference PF .98 route factor 1; severe .95/1.6. Source annual summary:

| Option | Failed h | Vmin pu | Transformer peak % | Loss kWh | Equipment + actual PCC import USD/a |
|---|---:|---:|---:|---:|---:|
| MST_SEVERE_C | 115 | 0.92650 | 100.639 | 637.24 | 5042.40 |
| MST_SEVERE_K | 81 | 0.93059 | 100.015 | 493.29 | 5000.65 |
| MST_SEVERE_HA | 83 | 0.93057 | 100.154 | 546.11 | 5015.97 |
| MST_SEVERE_HB | 113 | 0.92653 | 100.500 | 584.40 | 5027.08 |
| MST_REFERENCE_C | 2 | 0.94903 | 94.919 | 491.11 | 5000.03 |
| MST_REFERENCE_K | 0 | 0.95147 | 94.540 | 403.61 | 4974.65 |
| STAR_SEVERE_C | 0 | 0.96542 | 98.219 | 390.67 | 4970.90 |
| STAR_SEVERE_K | 0 | 0.96542 | 98.152 | 485.29 | 4998.33 |

Severe MST K rescues 34 hours, introduces zero, leaves 81 common failures; HA rescues 32, HB 2. K saves 143.958 kWh/a total losses, of which 143.646 feeder and 0.312 transformer. Reference K rescues both failures without new failures; STAR K saves no failures and increases losses 94.623 kWh/a. Severe MST K reduces modeled equipment+import cost by $41.75/a; STAR K increases $27.44/a at historical $0.29/kWh. These are operating-cost contrasts, not installed lifecycle economics: site/BOS/cable/protection/metering costs unpriced. Fixed proportional dispatch is not independently optimized multi-site operation. Conditional balanced AC proxy, no islanding or field certification. No more routine annual replays of these cases. Next Python-only figures from signed audit tables and hourly data, then architecture-specific economic/dispatch decision gate; C1 remains separate.
