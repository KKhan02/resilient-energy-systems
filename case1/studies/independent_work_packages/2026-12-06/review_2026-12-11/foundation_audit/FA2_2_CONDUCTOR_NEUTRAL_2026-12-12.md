# FA2.2 conductor and neutral source reconciliation | 12 December 2026
Status: source reconciliation advanced; no physical parameter adoption, no scientific run or release. Read FA1_FA2_READBACK.md and PARAMETER_REGISTER_V1.csv. Course owner requests explicit COURSE PROJECT RELEASED only after corrected course-specific qualification; unrelated extended B/C/earthing need not block course.

## Evidence and numeric crosswalk
Official Grupo EPM ET-TD-ME01-02 rev2 (2018), table 3 p7: insulated AAC 4/2/1/0 DC R20 1.360/.856/.538 ohm/km. https://www.epm.com.co/content/dam/epm/proveedores-y-contratistas/ET-TD-ME01-02.pdf
ET-TD-ME01-08 rev2 table4 p8 bare AAC 2/1/0 .854/.537. https://www.epm.com.co/content/dam/epm/proveedores-y-contratistas/ET-TD-ME01-08.pdf
ET-TD-ME01-03 rev2 table5 p8 bare ACSR2 .8320. https://comercializadorenergia.epm.com.co/content/dam/epm/proveedores-y-contratistas/ET-TD-ME01-03.pdf
ET-TD-ME01-06 rev2 table5 pp9-10 AAAC neutral 48.69/77.47/123.3 kcmil R20 1.356/.8547/.5365 ohm/km; table6 AAC neutral 4/2/1/0 1.360/.856/.538. https://www.epm.com.co/content/dam/epm/proveedores-y-contratistas/ET-TD-ME01-06.pdf
ESSA Grupo EPM NTR03 supports AAC2/AAAC77.4 and AAC1/0/AAAC123.3 cable combinations. https://www.essa.com.co/site/Portals/proveedores/normas-tecnicas-transicion/ntr-03-redes-aereas-de-baja-tension.pdf
Nexans Colombia AAAC 6201 T81 Alton/Ames/Azusa 48.69/77.47/123.3 kcmil, 24.7/39.25/62.48 mm2, R20 1.383/.872/.547, bare conductor ampacity 143/191/256 A at ambient25C/conductor75C/wind0.61m/s/solar1kW/m2/sea level/60Hz. Not installed multiplex ampacity. https://www.nexans.co/es/products/Redes-de-Transmisi%C3%B3n-y-Distribuci%C3%B3n-de-Energ%C3%ADa/Cables-de-Aluminio-Desnudo/Cable-AAAC/AAAC-6201-T81.html
Official PDF parsed tables inspected; screenshot calls all failed, exact archived PDF bytes remain unverified. Historical revisions, not certified current applicability. Neutral numeric labels strongly support kcmil AAAC interpretation, not measured cable construction. Do not equate 77.4 with 77.47 without recording mapping. Raw AWG neutral labels do not establish material.

## GIS inventory read directly from research branch
Source case1/studies/epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson: 183 features (14 transformer,54 LV,32 MV,83 pole). Course scope from course_project/config/course.json on course branch: 94022/106039/113699/85398/92395; 5/5/3/5/5 kVA. No northern transformer.
| Territory | Phase | Neutral raw | LV voltage raw | segments | recorded m |
|---|---|---|---|---:|---:|
|94022|AAC2|77.4|110/220|4|135|
|94022|AAC1/0|123.3|110/220|2|153|
|106039|AAC2|77.4|110/220|8|349|
|106039|AAC4|48.69|110/220|7|377|
|113699|AAC4|48.69|110/220|4|358.49|
|113699|AAC2|77.4|110/220|2|71|
|85398|ACSR2|2|240/120|1|85|
|92395|unknown|unknown|unknown|0|0|
28 mapped course LV segments, 1528.49 m; 27 segments/1443.49 m with probable AAAC neutrals and 110/220 labels. 92395 zero LV lines in this particular GIS extract, not proof no physical network. Preserve separately proposed course geometry. All five transformer labels 240/120. Resolve nominal-vs-operating voltage metadata before release. Legacy epm_topology.py read directly: read_data drops CALIBRE_NEUTRO, build_territory loses phase/terminal data, conductor_params doubles R and retains X=.160 ohm/km, unknown fallback 1.65/.16/95; assumed drops AAC4. R20 crosswalk does not prove legacy resistance wrong at operating temperature; need temperature/AC/geometry basis. No arbitrary X/ampacity substitution. Explicit phase and neutral impedance matrices and per-leg current, power balance, grounded center tap and unknown assignment scenarios required. Preserve no within-house load split. 3kVA proxy authorization previous turn; CENS candidate not authenticated/adopted. No new AC/LP.

## Course release gates (all mandatory for affected course claims)
1. Course source contract: transformer rating-specific losses/uk/i0, documented proxy and uncertainty; conductor/neutral/temperature/X/ampacity, service/terminal scenarios, nominal voltage and winding/leg limits.
2. Course hardware/energy/economics: exact or explicitly approved representative compatible 120/240 inverter, AC leg and DC limits, battery/SOC/PV string constraints, demand/solar lineage, tariffs and cost assumptions; distinguish conditional modelling vs procurement. Archived 140 trajectories/1226400 hours scalar proxy checks already reported in course notice; not physical qualification.
3. Corrected versioned course implementation, unit and independent OpenDSS checks (balanced, single-leg, asymmetric, reverse export, neutral loss/current, winding loading, energy conservation); no old fallback or silent assumption.
4. Dependency-led selective corrected replay across A0/A1 territories/grid/PV/BESS and affected reserve/outage/cost claims; preserve adverse outcomes and historical artifacts; no new course scope or expansion. Publish hashes, regression tests and updated figures/report claims.
5. Explicit release in course handover with exact source/output pins and residual field limitations. Until then HOLD. Field certification and extended earthing/B/C work separate. No automation or independent work between chat turns implied.
