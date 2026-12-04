# WP3 QGIS r.sun archive review | 4 December 2026

Inventory job 18636404329 (pipeline 3151848444) successfully read exact main source 91765f5ce6952dde81c66017cdaccd511acac92d, Git blob ed6a534b8840c7e6aae76ad5e302ff50dbab6e4f, SHA256 19ef7e0c9c43b0e95003ebb1900cbbeb0b318222f742b001a77a56b4a87e37fb, 51478584 bytes, 52 members, all CRC valid. No colleague code executed, no raster/GPKG semantic validation yet. Receipt retains complete inventory and previewed text.

Contains annual sunlight raster, 12 representative-day glob_rad rasters, fixed panel slope 10 and aspect 270 rasters, Copernicus30 DEM, ESA2021 land cover, QGIS project, GPKGs, site selection script and best_sites.csv. The reported candidates:

| Network | Latitude | Longitude | Annual sunlight kWh/m2 | Distance to LV m | Ground slope deg | Candidate count |
|---|---:|---:|---:|---:|---:|---:|
| 94022 | 6.247718 | -75.006048 | 2863.9 | 30.9 | 12.7 | 2 |
| 113699 | 6.243105 | -75.007675 | 2868.5 | 34.4 | 12.6 | 23 |
| 106039 | 6.241748 | -75.004149 | 2869.0 | 43.5 | 13.3 | 18 |
| 85398 | 6.237134 | -75.003878 | 2853.3 | 12.0 | 12.9 | 38 |
| 113306 | 6.247175 | -74.998183 | 2857.2 | 33.0 | 15.0 | 7 |

94022 r.sun site differs from prior Site A/U1; do not silently substitute. Reported 30.9 m distance not a verified route. README explicitly mixes existing EPM and new assumed LV lines and max 30 m service drops. Need identify nearest segment and its provenance; compare original GIS vs proposed paths, actual length and associated cost. 113306 vs frozen 92395 identity remains unresolved; 35-house membership not automatically equivalent to frozen matched 34. Only two candidate pixels for 94022: test resolution/landcover/slope/exclusion sensitivity. Annual radiation 2853-2869 kWh/m2 is not electrical yield; confirm clear-sky/all-sky, atmospheric inputs, representative day weights, slope/aspect convention, horizon/shading and units, raster CRS/nodata, comparison against independent hourly resources before translating to DC PV availability. 30m DEM is not proof of roof/tree shading or constructible land. Preserve frozen 2025 and existing C1 direct vs proposed extension separately. Next read-only raster/vector/script review; no new model geometry, no execution of submitted script, no field certification.
