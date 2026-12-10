# WP4.6b.4 | Retrospective zero supervisory command screen, M2

10 December 2026. A zero nighttime supervisory discharge counterfactual, with grid connected and existing local measurement path hypothetically available. Daytime operation and all physical/economic assumptions unchanged. Not an annual fallback dispatch. This screen uses event-specific **parent** start SOC, not the SOC that would result from consecutive zero-supervisory-command operation. No new AC/LP.

Direct connector numerical readback: six exact pinned point-table paths and four parent annual paths, 12,263 converged Q0 point records with voltage-sensor values (not unique points), 35,040 parent annual rows, 17,412 nighttime case-hours. All 4,353 nighttime timestamps have archived zero-P results. Ten source lengths checked; independent byte SHA and numerical reproduction pending the companion Python audit.

| Parent SOC trajectory | Zero-P failures | Archived corrective witness | Witness stored kWh total | Witness end below 40% reserve |
|---|---:|---:|---:|---:|
| NOMINAL_DELAY | 73 | 73 | 79.685475 | 22 |
| GUARDED_DELAY | 73 | 73 | 79.685475 | 24 |
| NOMINAL_STALE | 73 | 73 | 79.685475 | 29 |
| GUARDED_STALE | 73 | 73 | 79.685475 | 29 |

Common zero-P 73 undervoltage hours on 51 dates, including 3 coincident transformer overloads; 91 hours below 0.951; minimum 0.9340343238380038 pu, maximum transformer loading 102.74990888199478%; no undervoltage missed by PCC/H01/H06. All 292 event-specific witnesses satisfy existing voltage, thermal, P/no-export and SOC limits. Largest archived qualifying P 4.064744764825782 kW. The witness total is retrospective and cannot be treated as annual dispatch energy or reliability. Different parents have identical zero-P physical state and, in this screen, identical minimum available archived qualifying P.

Method: exact timestamp and same M2 physical model, select zero-P converged Q0 point, then minimum archived feasible nonnegative P bounded by current load, 8 kW inverter, existing battery DC power 8.610383666211986 kW and event-specific stored energy above 20% physical floor with existing conversion efficiencies 0.95 and sqrt(0.95). No interpolation, dates used for online tuning, or new assumptions. Independent audit additionally checks duplicate zero-point consistency and exact chronology. Retain all failures.

Next: after WP4.6b.3 publication and independent qualification, distinguish complete absence of supervisory command from missing observation. First bounded chronological zero-supervisory-night-command comparison with local mandatory override disabled/enabled, reusing current existing daytime policy, identical hardware and reserve/floor. Do not equate loss of supervisory channel with loss of local sensors, battery, grid or islanding. Do not infer permanent communications failure probabilities or real hardware implementation. A no-command baseline does not imply a hardware failsafe setting has been approved. Communication-loss policy, hold-last behavior and local sensor-loss response must be separately stated before encoding.

[Independent screen verifier](../wp4_zero_command_screen.py). Read-only audit may use a separate extended-computation resource group on the existing validated Research-Laptop runner, per owner concurrency update. No change to branch protection, runner settings, shared publication lock, or existing pipelines. No Git writes from audit job.

## Independent reproduction complete
Pipeline [3180650226](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3180650226), job 18844593401, 13:18:01–13:24:20 UTC, PASS. All ten source bytes/hashes, 35,040 clocks, 17,412 night case-hours, 12,263 archived records and 292 witnesses independently checked; exact summary parity, no AC/LP. [Trace-derived receipt](AUDIT_RECEIPT_3180650226.json); original CSV bytes remain in job artifacts, not claimed published. Concurrent course CR08b running on runner 60033802 confirmed. [Chronological design](CHRONOLOGICAL_DESIGN.md), execution waits on independent WP4.6b.3 qualification.
