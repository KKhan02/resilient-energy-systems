# ARCH04a | Qualified conditional outage adequacy conclusions

4 December 2026. Independent audit pipeline3155008335/job18661104720 PASS; 8737 matched 24h starts, 26211 conditional events and8737 no-islanding reference events. 204 independent scalar replays, max discrepancy4.976463686e-11. Original audit archive SHA1429356c273782a6cdad62ef99dee6d73cdddfc049876019edd039b735044482, 1724 bytes, exact GitLab ada641fe. No new AC/LP.

| Schedule | Mean ENS kWh/event | P95 ENS kWh | Maximum ENS kWh | Mean NENS % | Fully served events |
|---|---:|---:|---:|---:|---:|
| original | 12.984658 | 32.149742 | 45.802503 | 19.825960 | 1105 |
| first_reserve | 12.970663 | 32.002861 | 44.443652 | 19.806007 | 1105 |
| final_reserve | 12.966007 | 32.002861 | 44.443652 | 19.799077 | 1105 |

Final vs original:167 improved,41 worse,8529 unchanged. Mean ENS decrease0.0186512623 kWh/event (0.14364% relative); max event-level increase3.242273 kWh, decrease3.770485 kWh. Max ENS drops2.9668%; worst normalized event unchanged at65.171293% (11 February2025 07:00 LST). All schedules have1105 fully served events and7632 with ENS. Normal-operation electrical failures fall81→2, a97.53% reduction; this is a distinct metric and not an outage frequency. Reserve timing aimed at electrical constraints does not materially improve average backup energy availability. Equal aggregate energy under the ideal common AC pool does not demonstrate a topology-dependent outage benefit.

Conditional full-load backup only, same equipment, no grid import, no event-specific precharge, physical minimum SOC20%, actual normal signed start states (perfect foresight), causal event dispatcher, no actual islanding, protection, frequency, restoration or outage probability verified. No monetized ENS or expected annual interruption cost. Retain all negative cases. Next compare WP1 physical20/40/60% matched causal reserve policies and quantify energy-cost vs conditional adequacy; screen normal import proxy excursions separately, then select AC checks if warranted. No new engineering choices, no ARCH03 reopening.
