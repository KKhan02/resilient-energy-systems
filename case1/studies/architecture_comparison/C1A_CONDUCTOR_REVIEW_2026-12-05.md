# C1a | Candidate new DER connection conductor review (proposed, not approved)
5 December 2026. C1.2 baseline archive at commit 5a35f786, original SHA256 8acc4bda895777a1ac542238b196e0bb255391c46f9787e763bbf83882b4c781. All 13 actual/stored replay rows independently checked across 10 metrics; no new model or optimization.

## Engineering question
Compare fixed equipment and corrected Study A eight-house A1 dispatch at the original 94022 head with the same equipment at Site A, connected to the existing degree-one GIS endpoint N91732752. Original six EPM features, eight distinct synthetic profiles, existing graph factors and 5 kVA transformer retained. C1b (WP3 proposed extension to H01, not original GIS) separate. C2 only after C1 technical/economic evidence.

## Source-grounded candidate conductor comparison
Reuse the already implemented screening catalogue in epm_topology.py: conductor_params returns twice one-way R, X=.16 ohm/km, and screening ampacity in kA. Existing balanced surrogate LV=sqrt(3)*240 V, threefold power scaling; no new representation of phase/neutral or certified ampacity. New DER branch must not be classified as assumed household service (builder otherwise overrides with AAC4). Candidate lengths 191.851312/249.406706/306.962099 m are geometric distance times approved sensitivity factors, not surveyed routes. They are independent of existing household service-length factors.

| candidate | loop R ohm/km | X ohm/km | screening A | R at shortest/longest (ohm) | illustrative P-only rise at 8 kW (percent, shortest/longest) |
|---|---:|---:|---:|---:|---:|
| AAC 1/0 | 1.312 | .16 | 180 | 0.2517 / 0.4027 | 3.50 / 5.59 |
| AAC 2 | 2.1 | .16 | 125 | 0.4029 / 0.6446 | 5.60 / 8.95 |
| AAC 4 | 3.3 | .16 | 95 | 0.6331 / 1.0130 | 8.79 / 14.07 |

Illustrative first-order delta Vpu approximately P*Rloop/240^2 at unity PF and nominal voltage. 8 kW is hypothetical inverter nameplate active power at Q=0, not an observed dispatch value or permitted export; full local flow can differ from PCC flow. 33.33 A at 8 kVA/240 V before voltage deviation. No AC run, no actual voltage or conductor procurement claim. Resistance sensitivity can dominate ampacity, and lower R does not guarantee upstream voltage compliance. No installed price, temperature derating, grounding, protection, easement or construction route established. No new conductor properties introduced.

## Recommended bounded C1a test, pending explicit engineering review
1. Compare all three existing illustrative AAC conductor options across all three new branch lengths, retaining both reconstructed original graph conditions (.98 x1 and .95 x1.6) as separate existing-service/PF factors. No change to source GIS or roster.
2. First preserve exact archived active P and head Q schedule at Site A (location-only comparison). Independently compare same local Q(V) controller re-evaluated at the new point, maintaining 8 kVA circle and night Q off; treat changes in control as a separate outcome. No grid charging, no permitted PCC export, preserve SOC chronology. If candidate fixed dispatch violates no-export or thermal/voltage constraints, report rather than silently clip P or change dispatch.
3. No-DER regression for the passive branch; exact zero injection must leave old graph results unchanged within declared numerical tolerance. Select a bounded common critical-hour set from both original annual traces and scheduled P/Q/demand extrema. Include Site A and household voltages, branch and upstream currents, transformer loading, source import/export, losses and signed P/Q. Preserve nonconvergent results. No annual or hardware rejection from sample alone.
4. Only after diagnosing results, select justified annual finalists; where needed develop site-specific P/Q constraints and full-year SOC-aware redispatch with independently revalidated AC. Follow with site resource/economic sensitivity and C1b extension comparison if justified. Do not start C2 automatically.

Decision needed: approval of all three illustrative catalogue conductors as **research sensitivity**, not actual EPM conductor design. No new solver run or physical change is authorized by this document. Keep costs unpriced until local evidence.
