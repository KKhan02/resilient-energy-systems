# C1a.3 owner-supplied original annual archive readback
5 December 2026. Owner supplied both original job artifacts. Independent sandbox inspection; no AC or LP.

| Factor | Job | Original byte count | Full archive SHA256 |
|---|---:|---:|---|
| PF98_L10 | 18676015839 | 14670761 | 052f573d96b440aedeb70cf51bc0f464c56da7f1f98354816ef4227c5a90e053 |
| PF95_L16 | 18676015840 | 14681565 | f61b7edda333edb47213a9fd0cd8ff491a53fd2005ec475631f6973bbc66c3b3 |

Both byte counts match live GitLab job metadata. Full archive SHA measured on owner uploads, not inferred from metadata. Both receipt hashes exactly match independently recovered GitLab receipt files: reference 38ab34dd788aea02d5b01e2c4da4947e76cd0db0d48ee2c819e89e051366e25f; severe f09b72950c403de68d10c5dcf37befe66a649ad25be00db2b6932e2263a9f93b. Archive CRC and unique inventory PASS, 22/22 signed output members match. Both sets of seven full annual CSVs independently inspected; all 122640 records, complete unique 2025 clock per trajectory, all converged. Recomputed all 14 summary rows including annual sums, strict voltage sensitivity, no-export, site/house feasibility, thermal and day/night counts; exact agreement within 1e-7 native units. Actual P/Q match recorded scheduled P/Q to 8.88e-16; night Q zero, capability circle and 2kvar cap pass. Frozen demand/P/PV vectors identical across all 14; archived Q/head loss identical across seven designs within each factor. Per-house extrema and reported full-LV envelope consistency pass. Max AC balance residual reference 1.81197784132614e-5 kW, severe 1.9687536512158488e-5 kW. 140 archived regression rows and 56 extrema records matched annual keys/flags and stored extrema fields; separate exact original C1a sample numerical comparison and signed historical Study A source cross-check still pending repository audit. Raw archives are verified locally, **not yet permanently published to GitLab**; binary connector cannot transfer these sandbox files. No new calculations required to publish.

## Correction queue
893 failure case-hours at 460 distinct timestamps on 219 dates. 883 night rows/452 distinct timestamps; 10 day rows/8 distinct timestamps. All failures exclusively Site A overvoltage AAC4. Reference R13 66, R16 460; severe R13 33, R16 334. All 460 unique timestamps occur in reference R16, not four disjoint populations. 465/893 rows Sep-Nov. Night failing scheduled output 2.4973466451–3.8614246194 kW; do not use prior single-event caps globally.

| Hour LST | Failed case-hours |
|---|---:|
| 11 | 1 |
| 16 | 1 |
| 17 | 8 |
| 18 | 159 |
| 19 | 348 |
| 20 | 278 |
| 21 | 98 |

Day failure keys (all AAC4 R16, exact source data to be regenerated from authenticated raw archives):
- PF98_L10: 2025-05-05 11:00, 2025-09-25 17:00, 2025-10-01 17:00, 2025-10-26 17:00, 2025-11-01 17:00, 2025-11-06 17:00, 2025-11-18 16:00, 2025-11-18 17:00.
- PF95_L16: 2025-10-01 17:00, 2025-11-18 17:00.

Next: use existing c1a_annual_artifact_audit_v1.py on a clean research checkout with both original ZIPs, --publish, and a fresh output directory. It checks signed original Study A vectors and C1a sample fields independently against all rows; preserve both exact ZIPs and generated audit/failure table in one explicit commit. If original source comparison fails, stop and investigate, do not bypass. After verified GitLab readback, site-aware Q at 10 annual day cases, then time-dependent night P feasible regions and chronological battery redispatch. Do not select conductor or alter economics yet.
