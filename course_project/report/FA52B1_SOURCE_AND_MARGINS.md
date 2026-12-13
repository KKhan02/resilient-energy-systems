# Corrected grid-only source voltage and margin results | FA5.2b1

Pipeline [3191950763](https://gitlab.com/KKhan02/resilient-energy-systems/-/pipelines/3191950763), publication fae38dfe. 175200/175200 converged, 20/20 annual audits and 20 OpenDSS witnesses passed. 20 archives / 38 binary parts / 246614193 bytes. No new LP. Margin readback of 30 prior archives, 262800 states without new baseline solves.

| Source pu | Exceedance case-hours | Winding overload case-hours | Min household V | Fully passing cases |
|---|---:|---:|---:|---:|
| .97 | 79867 | 635 | 99.62 | 0/10 |
| 1 | 11860 | 454 | 103.90 | 0/10 |
| 1.03 | 751 | 291 | 108.11 | 1/10 |

Source uncertainty is material; no adoption of favourable source voltage or tap. High source at 92395 MST gives 127.67 V household maximum. Under ID_ALTERNATE nominal source, household low-voltage counts below .95/.93/.90 pu are 11851/1950/68; corresponding DISTANCE_ALTERNATE 9579/1481/55 and DISTANCE_BLOCK 14662/2959/166. Research screen separate from wider diagnostic band, not regulatory certification. Reference winding overload counts above 90/95/100/110%: 1256/755/454/132. Alternatives remain hypothetical. Case-hour sums include mutually exclusive geometries and are not portfolio outage counts.

[Manifest](../results/fa52b1_pipeline_3191950763/manifest.json) | [Margin data](../results/fa52b1_pipeline_3191950763/baseline_margins.json) | [Review Part 2 disposition](../studies/COURSE_REVIEW_PART2_DISPOSITION_2026-12-13.md).

Prioritize corrected PV/BESS annual results over further standalone baseline sweeps.
