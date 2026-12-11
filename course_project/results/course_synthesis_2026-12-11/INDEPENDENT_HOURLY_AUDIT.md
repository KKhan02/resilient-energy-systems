# Independent CR08B hourly archive audit, 11 December 2026

Offline extraction and arithmetic in a separate container, not the research runner. Source ref af8c34ee40aed8bf7a7c0894d459d02f6ce0ecf1. All 20 publication archive hashes matched the published manifests; all 100 inner CSV hashes matched case manifests; CRC, unique keys, 8,760 ordered 2025 LST hours, original hard flags, cyclic SOC, DC/AC proxy energy, PCC P/Q balance, exclusive charge/discharge and import/export, no grid charging, and no battery export in stored dispatch verified. Independent annual arithmetic for 12 quantities reconciled through a matching sorted rounded fingerprint (energy 0.001 kWh, voltage 1e-7 pu, loading 0.0001 percentage points; integer counts exact). This checksum is corroboration rather than exact floating-point or cryptographic comparison. Maximum P and Q residuals 2.898e-5 kW and 2.660e-5 kvar. 876,000 converged records, 50/100 original screen-feasible trajectories, 3,447 original failed trajectory-hours. Strict union without the original voltage 1e-6 and thermal 1e-4 tolerances: 3,467. Strict transformer thresholds 80/90/95/100/110%: 16553, 5916, 3003, 1046, 162 hours. Strict minimum voltage 0.90/0.93/0.95/0.97 pu: 0, 23, 2839, 86994 hours. No maximum voltage above 1.03 pu. Count each trajectory separately; threshold columns overlap; not unique community hours. Neither alternative planning thresholds nor original study screens are regulatory limits. No new AC/LP, no changes to scientific inputs or design. CR08D optional archives and independent field/model validation excluded. [Threshold data](hourly_threshold_counts.csv), [full independent numerical audit](independent_hourly_audit.csv), [receipt](independent_hourly_audit_receipt.json), [F07](../../figures/F07_hourly_margins.svg).

| Export BESS, STAR | A0 ref | A1 ref | A0 severe | A1 severe |
|---|---:|---:|---:|---:|
| Transformer >90% |315|151|441|248|
| Transformer >95% |171|57|237|105|
| Transformer >100% |16|0|71|4|
| Transformer >110% |4|0|14|0|
| Vmin <0.97 pu |2878|1998|4747|3908|
| Vmin <0.95 pu |6|1|175|1|
| Vmin <0.93 pu |0|0|2|0|
| Vmin <0.90 pu |0|0|0|0|

STAR 92395 counted once per portfolio. A1 reference has one strict voltage exceedance, but zero under original numerical tolerance. This does not support robust headroom.

Reproduction: [executed offline Python source](../../workflows/independent_cr08b_hourly_audit.py). Run with the directory containing the 20 pinned original ZIPs as the first argument and an empty output directory as the second argument. Requires pandas and NumPy; no solver dependencies. SHA-256 of executed source: f97b28aeaedb83fc8fe67b149433045dadbd53aa7c4d8cdc27a382e5c1911847.
