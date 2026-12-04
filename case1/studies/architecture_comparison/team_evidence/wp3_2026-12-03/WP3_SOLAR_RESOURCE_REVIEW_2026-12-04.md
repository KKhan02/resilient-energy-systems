# WP3 solar resource review | 4 December 2026

Shehan main 91765f5ce6952dde81c66017cdaccd511acac92d. Five new commits after e59faf5b: 3f890fbb (folder marker), f03cc2a8 (source description DOCX), a566e0eb (hourly CSV), 9bee9063 (folder marker), 91765f5c (QGIS ZIP). Source paths under Research Data/Shehan/Reference_Release_v2/data/:
- pv_data/PV_data_sources_description.docx, original SHA256 f088b1dea719da687fee007e9376017731df86e77ea0f52c601decd78d5475b9,39929 bytes. Read actual document XML.
- pv_data/PV_sources_hourly_2014_2023.csv, actual full raw CSV read and processed; immutable source a566e0eb/main 91765f5c.
- PV_siting_rsun_qgis/results.zip, direct connector returned 68,638,760-byte decoded-message limit error (>64MiB). Do not claim inspection of ZIP contents. Read-only runner inventory submitted, not yet qualified. No changes to main, source files or signed input data.

## CSV checks
87,648 rows, complete UTC hourly chronology 2014-01-01 00:00 through 2023-12-31 23:00 including two leap years, 39 columns, no malformed rows, local labels exactly UTC-5, eight PV series all finite/nonnegative. Local labels span 2013-12-31 19:00 through 2023-12-31 18:00; local-calendar replay needs explicit boundary selection (not blindly relabel year or drop leap hours). Calculated annual sums grouped by UTC calendar year, kWh/kWp/year:
|Source|Mean|2022 minimum|Maximum|
|---|---:|---:|---:|
|PVGIS U1|1515.026196|1439.74350|1551.84173|
|PVGIS U2|1515.164055|1439.11443|1552.22520|
|PVGIS U3|1521.454813|1444.94776|1559.02779|
|PVGIS U4|1512.693098|1437.35173|1549.51806|
|PVGIS U5|1551.082618|1499.99609|1581.77829|
|NASA common calculated|1398.777057|1317.54234|1443.22775|
|NSRDB common calculated|1464.862469|1386.37366|1511.25226|
|NSRDB SE calculated|1447.197388|1311.81407|1531.25744|

All eight minima in 2022. U1 PVGIS versus NASA mean spread 116.249139 (8.31% of NASA). Global Solar Atlas 1451 reported by Shehan, monthly/long-term data only; source Atlas report not in current main uploads, not independently verified. Actual annual values:
year,PVGIS_U1,NSRDB,NASA
2014,1506.11243,1469.33185,1415.83811
2015,1545.68103,1485.13054,1443.22775
2016,1510.14411,1469.57827,1400.99360
2017,1520.09596,1476.91486,1394.22193
2018,1537.25477,1482.81557,1401.38833
2019,1530.18137,1440.84829,1388.62038
2020,1551.84173,1511.25226,1432.14226
2021,1489.14916,1454.73664,1386.77272
2022,1439.74350,1386.37366,1317.54234
2023,1520.05790,1471.64275,1407.02315

## Integration and source limitations
Document reports PVGIS ERA5 with horizon,10deg south,14% system loss, AC P; NSRDB 30min converted by .25/.5/.25 weighting, missing Feb29 filled from Feb28, two spatial cells, no horizon; NASA GHI/DHI kept, DNI reconstructed from closure; common Perez/Faiman/AOI/temperature model and 14% system loss. These are attributed processing descriptions, not independently reconstructed from raw sources. Calculated 3155 NASA rows DHI>GHI (threshold 1e-8 W/m²). Request explicit treatment of negative residual, clipped DNI, low sun angle and inconsistent irradiation, not silent source correction. Source model and raw per-provider inputs/scripts/metadata needed for reproducibility. PVGIS reported AC output; calculated common modeled yields include 14% losses and no battery losses. Our signed model takes DC-side availability and explicit .95 inverter conversion; need disentangle efficiencies (including clipping, component losses, module temp) before import, no arbitrary divide by .95 without model proof. No source-specific spatial precision claim beyond actual grid resolution. Document mentions XLSX, PV_scenarios folder, Atlas source files not included in latest commits; do not claim inspected. Monthly scaling of PVGIS shape cannot preserve real source-specific cloud chronology, use original hourly NSRDB for cloud-spell sensitivity only after qualification. 2022 weakest in sample, not probability or future worst-year proof. Keep frozen NASA2025 DC availability and matched demand for existing A/B/ARCH/C comparison; introduce 2014–23 separately labeled historical resource stress, local clock, leap handling, matched profiles, no assumption of observed historical household load. Do not select new base source based solely on annual yield.

## Next gate
Read-only source inventory job, pinned exact main blob, no checkout/merge of main, no executable contents run. Validate CRC and inventory first, then inspect raster CRS, DEM/source, units, r.sun parameters, day/year aggregation and siting criteria where available. Prior WP3 cohort discrepancies, U1 new LV vs existing route and infrastructure costs remain unresolved. No new AC/LP triggered by WP3 review. Ask Shehan for missing inputs and reproducible calculation scripts, raw/derived DC interface and treatment of DHI>GHI. 
