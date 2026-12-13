# Corrected severe grid and PV-only | FA5.3b

Pipeline 3192803067 passed both jobs; publication b614599a. 262800 annual states, 30 independent annual audits, 40 controller/OpenDSS witnesses, 57 parts, 376039403 bytes. 87600 new grid AC, 185907 PV solver calls, 87060 zero-output reused. PF .95, route factor 1.6 for assumed connections, GIS segments conserved, source/tap nominal, identical PV resource.

| STAR portfolio | Grid import kWh | PV import kWh | PV export kWh | Grid exceedance territory-hours | PV exceedance territory-hours |
|---|---:|---:|---:|---:|---:|
| A0 reference | 67376.07 | 45733.19 | 9388.12 | 5353 | 4591 |
| A0 severe | 67923.73 | 46180.58 | 9293.70 | 16056 | 13462 |
| A1 reference | 67395.50 | 45272.65 | 8913.78 | 5541 | 4912 |
| A1 severe | 67918.03 | 45688.26 | 8812.46 | 16524 | 13663 |

Export enabled. Energy savings persist but severe electrical exceedances increase. Severe worst household voltage 91.0947 V in proposed MST; no case fully passes. A0 and A1 are unverified memberships, not recommendations. Source/tap and terminal uncertainty remain. No actual network compliance claim. Source voltage and transformer-side battery limitations addressed in review Part 3 disposition. [Manifest](../results/fa53b_pipeline_3192803067/manifest.json).
