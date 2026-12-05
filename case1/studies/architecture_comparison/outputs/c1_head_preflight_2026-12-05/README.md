# C1.2 original-head preflight | independent archive readback

Pipeline 3157225622, job 18675761102; exact source revision 26cf4c89b79ee8fad8499093bea31ea254739fb2. Runner passed. Recovered three ordered trace chunks, independently computed SHA256 8acc4bda895777a1ac542238b196e0bb255391c46f9787e763bbf83882b4c781, 6256 bytes, five ZIP member CRCs passed. All 13 replay rows independently compared across 10 actual/stored numerical fields; maxima reference 8.881784197001252e-16, severe 3.552713678800501e-15, tolerance 1e-7. Both graph payload hashes match receipt, each 23 nodes/22 edges, exact eight household roster, six original GIS features, root N90943730 and degree-one endpoint N91732752. Signature table has 12 entries; runner attested checks. No independent re-solving, no new branch or LP. This verifies original-head reproduction only. Conductor review remains a prerequisite to C1a. Original archive retained byte-identical.

## Members
- baseline_replay.csv: 5436 bytes, SHA256 a63ad628bbf4cb3e9af0ac0eb07a14c10ba11d6a891a3eed287649f1839c40c0
- graph_PF95_L16.json: 7039 bytes, SHA256 74a8927c2b442c4a378b84dfbb3e7ee2d8544521688d009fec814511fdf063dc
- graph_PF98_L10.json: 7038 bytes, SHA256 0cd3e3f720f89b9cbe33a9444796492f9ce40a8fb16f492f56865b9f9a003443
- receipt.json: 1044 bytes, SHA256 ecd46b2cb3c1d4fc85f4a56759c290b55aec3cc3d4ca7e9f122d845cfd66921e
- source_signatures.json: 4032 bytes, SHA256 cdd2f934d6d4c57909b63502eafecf8ace2887642d85de9c8726857acb7c1e34

## Replay results
{
  "PF98_L10": {
    "rows": 6,
    "max": 8.881784197001252e-16,
    "times": [
      "2025-01-01 00:00:00",
      "2025-01-01 06:00:00",
      "2025-08-16 08:00:00",
      "2025-09-24 20:00:00",
      "2025-10-08 19:00:00",
      "2025-11-27 17:00:00"
    ],
    "vmin": 0.9582660694828022,
    "vmax": 0.9988275119511802
  },
  "PF95_L16": {
    "rows": 7,
    "max": 3.552713678800501e-15,
    "times": [
      "2025-01-01 00:00:00",
      "2025-01-01 06:00:00",
      "2025-08-16 08:00:00",
      "2025-09-24 20:00:00",
      "2025-10-08 19:00:00",
      "2025-11-16 20:00:00",
      "2025-11-27 17:00:00"
    ],
    "vmin": 0.9500391617675761,
    "vmax": 0.9983166843761608
  }
}
