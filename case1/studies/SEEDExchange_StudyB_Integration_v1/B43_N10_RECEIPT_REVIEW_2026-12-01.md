# N10 annual receipt review | 1 December 2026

Pipeline 3134895703 completed successfully on 30 November at 22:59:07 UTC. All eight N10 jobs succeeded. Case 09 was previously independently authenticated; cases 10–16 have been compared against their live runner receipts and repository archive metadata (SHA-256 and size match 7/7). This review does not certify the seven internal hourly tables or ZIP CRCs.

| Case | kVA | Topology | Condition | Vmin pu | Peak transformer % | Failed hours | Loss kWh | DER + import USD/y |
|---|---:|---|---|---:|---:|---:|---:|---:|
|09|10|MST|Reference|0.97227077|47.40675|0|636.97421|4230.94575|
|10|10|MST|Severe|0.95992855|49.48074|0|709.52571|4251.98255|
|11|10|STAR|Reference|0.98307725|47.08021|0|571.25286|4211.88871|
|12|10|STAR|Severe|0.97774696|48.92220|0|596.22707|4219.13074|
|13|5|MST|Reference|0.96148673|93.99773|0|392.79554|4160.13244|
|14|5|MST|Severe|0.94748330|98.13577|1|471.56780|4182.97481|
|15|5|STAR|Reference|0.97249126|93.31425|0|326.65831|4140.95503|
|16|5|STAR|Severe|0.96567298|96.95706|0|357.33441|4149.85012|

Runner reports 70,080 converged hours, 70,079 acceptable, 168 signed sample regressions, no new LP, no reverse/overvoltage/thermal/nonconvergence events. Case14 retains one undervoltage matching signed sampled hour 6860 (13 October 2025 20:00); Q0 at night, minimum usable SOC. No assumption changes or new solver execution in this review. Costs omit infrastructure and loss-integrated optimization. Across-rating comparison is confounded by two differing P hours; see signed matching audit. STAR/MST comparison within rating uses same signed schedule. N5 and N10 different cohorts/sites/equipment: not causal household-count effect.

Next: independently check archive member CRC/hash, all 8760 timestamps, summary/extrema/failure/loss reconciliation for cases10–16; then N15 under existing signed plan. Targeted P feasibility probes and chronological SOC-aware LP/revalidation for case14, if warranted, under existing night-Q-off rules. Consider costed conductor/route alternatives. Stage26 revised figures still pending visual qualification. N6–9,11–14 and alternate hardware/placement/control roles remain in queue; C and architecture integration remain pending. No new review attachment identified in current request.
