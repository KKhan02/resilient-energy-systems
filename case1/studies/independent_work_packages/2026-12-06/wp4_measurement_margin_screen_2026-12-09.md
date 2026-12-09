# WP4.5h qualification and WP4.6a.1 retrospective measurement/margin screen
9 December 2026. Research branch only. Fixed B6/R40/R70 hardware and matched M1/M2/M3 factors. No adopted settings or new physical/economic assumptions; no new AC/LP.

## WP4.5h recovery and qualification
Pipeline 3176002643 PASS 4/4 after targeted retry 18819235874 (original M3 failed immutable fetch before Python); original M1 retained. Publication commits 1bafe69a6e499a01f4f21726d4d546df7d3e6665 and 0404e8a50b67a978e5bb9e204ffaeee07c88c732. Ten metadata checks including publisher manifest SHA matches; eight source metadata checks against the pinned source code (shared Q0 checked twice); signed producer verifies bytes. No independent byte SHA computation. Read all six annual tables (52,560 rows incl previously qualified M2); 35,040 new M1/M3 rows matched exact timestamp and P to night/day/Q0 source. All converge, finite, strict nominal pass, no source flag mismatch, no missing, 17 energy/accounting columns and decision/start SOC/night exactly serialized equal to original measured-pair reference; M1 maximum scalar difference 4.9972470606007846e-11, M3 4.999733960175945e-11, maximum sensor delta 4.99933427988708e-13. Both M1 policies 40019 requests each, M3 39667 each; 159372 total; 0 new AC/LP. Summaries match independent earlier JS replay. M2 80074 earlier qualified requests. No field or dynamic validation.
Source paths under this directory:
- wp4_measured_day_night_m1/pipeline_3176002643/ (1bafe69a)
- wp4_measured_day_night_m2/pipeline_3174910361/ (0a693df4)
- wp4_measured_day_night_m3/pipeline_3176002643/ (0404e8a5)
- wp4_measured_night_controller_m1/pipeline_3174318060/oracle.csv (3b0c1d74)
- wp4_measured_night_controller/pipeline_3174055987/oracle.csv (9102b15d)
- wp4_measured_night_controller_m3/pipeline_3174318060/oracle.csv (efc4a2cc)
- wp4_daylight_local_voltvar_m1 and _m3 /pipeline_3175445468/points.csv (1fd22e5c,5ee4a478)
- wp4_daylight_unity_pf/pipeline_3174568565/counterfactual.csv (ab4435b1).

## WP4.6a.1 zero-inverter-P measurement diagnostic
For each factor use LOCAL final chronology to identify 4353 night timestamps, retrieve exact converged zero-P nodal witness from signed night oracle for every timestamp (13059 total; no missing). Inspect all archived converged nodal night points (6168/6166/5948). For view PCC/H01/H06 or min(PCC,H01,H06) add hypothetical common fixed signed error e pu. Count voltage-only false-safe if physical Vmin < .95 and reported V >= .95; false trigger if physical Vmin >= .95 and reported V < .95. Not simulated dispatch or measured meter accuracy. Thermal constraints are separate (5/3/0 zero-P points exceed transformer or line rating, overlap not determined). Physical zero-P undervoltages 72/73/52. Pair detects all at e=0; H01 alone misses 0/1/1; PCC misses all; H06 misses61/63/47. Maximum pair spatial gap across archived night probes .0016088253406031372/.001757065266405733/.0023232956065639687 pu. Final pair gap .001592228719/.001752665786/.002317505088 pu. Sampled gap is not a guaranteed bound on untested states.

| e pu | M1 pair miss/false trigger | M2 | M3 |
|---:|---:|---:|---:|
| -.005 | 0/177 | 0/165 | 0/107 |
| -.002 | 0/46 | 0/39 | 0/29 |
| -.001 | 0/19 | 0/18 | 0/12 |
| 0 | 0/0 | 0/0 | 0/0 |
| +.001 | 14/0 | 15/0 | 10/0 |
| +.002 | 27/0 | 26/0 | 18/0 |
| +.005 | 49/0 | 52/0 | 39/0 |

## WP4.6a.2 exact archived corrective witnesses
Fixed baseline night start SOC, zero PV, no export, same native decision convention. s=(start_physical_soc-.20)*21.504 kWh; eta=.95; eb=sqrt(.95); Pmax=eta*eb*min(max(0,s),8.610383666211986,demand/(eta*eb),8/(eta*eb)). For each final below sensitivity threshold, look up all converged archived nodal points same timestamp, P>=baseline P-1e-9 and P<=Pmax+1e-9, Vmin>=target, Vmax<=1.05, trafo/line<=100; choose smallest available P. Sum extra AC kWh only over witness-found 1h records. These are isolated counterfactuals, not an annual dispatch, global minima, cost or failure certificate. No interpolation. Missing witness does not imply infeasibility. No headroom means Pmax<=baseline P+1e-9, conditional on baseline SOC. Sensitivities are diagnostic, not new adopted setpoints.

| target | factor | exposed | witness | missing | no P headroom among missing | extra AC kWh for found | max extra kW |
|---:|---|---:|---:|---:|---:|---:|---:|
| .951 | M1 |78|72|6|0|44.8682818720|2.58498445733|
| .951 | M2 |79|72|7|0|47.0004247716|2.23382985514|
| .951 | M3 |55|52|3|0|33.3776045517|2.40621540363|
| .952 | M1 |86|71|15|0|78.7846745420|2.69771837431|
| .952 | M2 |85|72|13|0|77.2532627597|2.73376054120|
| .952 | M3 |58|52|6|0|53.7449174841|2.51102042110|
| .955 | M1 |142|70|72|0|152.8434651780|3.32260631552|
| .955 | M2 |137|69|68|0|148.8535575635|3.33699722784|
| .955 | M3 |91|51|40|0|106.3541375979|3.50167418122|
| .960 | M1 |282|56|226|0|182.1392337168|3.97123388340|
| .960 | M2 |278|55|223|0|179.7818610766|4.10214401860|
| .960 | M3 |212|40|172|0|135.3018560196|4.19218212840|
| .970 | M1 |961|0|961|119|0|0|
| .970 | M2 |953|0|953|114|0|0|
| .970 | M3 |791|3|788|72|2.87746582891|1.77648159021|

Next gate: bounded chronological margin sensitivity at .951 (existing diagnostic threshold, not adopted setting), preferably M2 pilot; compare ideal/no-margin control with same hardware, no grid charge/export/night Q, track SOC chronology, retain any nominal or margin failures, reuse exact archive and call existing pandapower only for genuinely missing states. Distinguish conservative sensor bias handling from physical supply-voltage uncertainty, test delays and fallback after margin work. No tuning to known failure dates. No new run submitted this turn; independent Python reproduction of this retrospective screen pending. No new device claim or cost selection. Main unchanged at 91765f5c.
