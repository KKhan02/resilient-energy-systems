# WP3 detailed QGIS evidence readback | 4 December 2026

Original pinned submission 91765f5ce6952dde81c66017cdaccd511acac92d, ZIP SHA 19ef7e0c9c43b0e95003ebb1900cbbeb0b318222f742b001a77a56b4a87e37fb. Job [18646078532](https://gitlab.com/KKhan02/resilient-energy-systems/-/jobs/18646078532) passed. Receipt is exact parsed job trace (not byte-identical receipt artifact); original colleague code was not executed. Script hash 6843c7272e484e8030645918eafa820231a60d01e98ecca005a0b31e6e12482b. No AC/LP.

## Raster and method
All 12 daily rasters and annual raster share 1000x1000, EPSG32618, 30m grid. Independent sum of daily Wh/m2 times 2025 calendar-month days /1000 reproduced annual raster at 1,000,000 cells, max abs difference 0.0001220703 kWh/m2, RMSE 0.0000704394. All five reported sites read back within 0.038 kWh/m2. Raster units metadata absent; method and arithmetic establish intended units, not external irradiance accuracy. Source script explicitly states r.sun clear sky for ranking, PVGIS for real yield; constant 10deg panel slope, GRASS aspect270=south (not PVGIS azimuth), Linke3.5, albedo0.2. Land cover ESA2021 at 10m, DEM 30m, 20m house buffer and slope <15deg. No validation of atmospheric assumptions or subpixel obstruction/land ownership. Reported 15.0deg may be rounded from below15; inspect unrounded candidate before claiming violation. Do not mix clear-sky POA with electrical yield or frozen hourly NASA DC input.

## Distances to LV
Independent projection/distance readback using Shapely/PyProj, source GPKG labels. No field or authoritative EPM GIS verification.

| Network | Reported m | Recomputed nearest m | Status | Nearest existing-labeled m |
|---|---:|---:|---|---:|
| 94022 | 30.9 | 30.861 | new (assumed) | 100.769 |
| 113699 | 34.4 | 34.376 | new (assumed) | 60.752 |
| 106039 | 43.5 | 43.428 | existing | 43.428 |
| 85398 | 12 | 12.011 | new (assumed) | 134.527 |
| 113306 | 33 | 32.935 | new (assumed) | 265.311 |

Four nearest paths are to proposed extensions. Existing-labeled nearest segments are not necessarily physically connectable endpoints, and route length is not perpendicular distance. For C1 do not replace original Site A or original 94022 endpoint; new 94022 candidate remains separate. Source has 55 LV features (29 existing,26 new (assumed)), 35 drops, other context 107 features with 26 assumed. Existing/new features may overlap other context, not counted as additional construction. GPKG house counts 94022=8,113699=7,106039=10,85398=6,113306=4; frozen A1 eligible counts 8/6/11/5/4 under 92395 plus separate 98380 one. Do not infer identity changes without exact house ID crosswalk and EPM source. Prior KML review preserved.

Audit defect: new-only filter looked for literal "new", whereas source status is "new (assumed)". Accordingly all new_selected_network fields were null; not evidence of no proposed lines. Four nearest overall are independently labeled new (assumed), so their distances also equal the nearest proposed distance. For 106039 nearest existing is independently verified; distance to proposed-only line is not established by this receipt. Corrected filter in audit source for future use, no rerun of already qualified raster results. No site or resource inputs replaced.

## Disposition
Accept clear-sky annual-raster reconstruction and site coordinate readback, source-labeled nearest-distance comparisons. Use as provisional independent spatial ranking, not final buildability or real yield. Required before physical integration: exact roster and existing-line provenance, proposed extension length/cost, access/land/protection, weather-dependent PV boundary and separate source sensitivity. Keep baseline 2025 unchanged.
