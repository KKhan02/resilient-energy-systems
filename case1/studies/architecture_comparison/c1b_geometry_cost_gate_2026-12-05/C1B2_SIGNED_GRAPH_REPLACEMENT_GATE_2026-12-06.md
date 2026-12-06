# C1b.2 | Signed graph replacement and bounded electrical decision
6 December 2026. Parent 28f220506a2f34b1ab08d6d36311d3154379bf3f. No AC/LP, no physical or cost adoption. Read original C1.2 ZIP from GitLab, metadata SHA 8acc4bda895777a1ac542238b196e0bb255391c46f9787e763bbf83882b4c781, 6256 bytes; decoded all five members and checked local ZIP CRC/size. Original member hashes previously independently verified in [C1.2 readback](../outputs/c1_head_preflight_2026-12-05/README.md). Graphs PF98_L10/PF95_L16 each 23 nodes/22 edges; exact existing edge identities and source lengths read directly. [Original GIS](../../epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson) confirms FID47053143 NODO1=91732714 at (-75.008169519,6.24680159400003), NODO2=91732715, AAC2 29m. KML start (-75.0081695,6.2468016) coincides within millimetres. Candidate anchor N91732714, not N91732752; T_47053143_0 is a co-located numerical tap connected by existing 0.001m edge. No actual utility attachment permission implied.

## Replacement ledger
Remove only old H01 HOUSE_H01—T_47053144_0 (326.552734/522.484375m), H02 HOUSE_H02—T_47053143_0 (103.830482/166.128771m), both assumed AAC4. Retain all 14 GIS-split edges including 0.001m numerical branches and six other household service edges; retain original household IDs and demand profiles. Do not remove historical GIS features or add duplicate old services. Use seven candidate geometry edges from [C1b.1](c1b_candidate_geometry.csv) with exact upstream identity N91732714 and HOUSE_H01/H02 terminals. KML end-house coordinates rounded relative to existing house source; do not overwrite original house coordinates. No electrical conductor assignment. [Replacement ledger](c1b2_edge_replacement_ledger.csv) and [length comparisons](c1b2_length_accounting.csv). Graph connectivity/tree and eight leaf-house checks on retained plus candidate edge identities, not a pandapower build:
{
  "original": {
    "nodes": 23,
    "edges": 22,
    "houses": 8,
    "connected": true,
    "tree": true
  },
  "replacement_without_der": {
    "nodes": 27,
    "edges": 26,
    "houses": 8,
    "connected": true,
    "tree": true
  },
  "replacement_with_der": {
    "nodes": 28,
    "edges": 27,
    "houses": 8,
    "connected": true,
    "tree": true
  }
}

Combined signed H01/H02 assumed service lengths 430.383216/688.613145m. Candidate nominal household replacement 412.187m = 352.736m shared LV + 59.451m drops; DER spur 133.276m, full new network 545.463m. From anchor H01 path 382.704m, H02 108.929m, U1 402.998m. Shared path lengths not summed into quantities; old model lines not actual removable installed asset/cost credits. C1a attaches farther along original GIS (N91732752); physical comparisons need retained source length and current distribution. Nominal replacement length differs from original, no conclusion about losses from length alone. C1b may change weakest H01 voltage and upstream power flow. Existing household severe factor applied only to retained assumed services; no unreviewed route factor assigned to new geometry.

## Proposed next bounded electrical gate (not executed; physical assumptions require explicit review)
C1b.3 compare existing graph load-only against extension load-only, preserve same 8 homes, same 10 C1a stress timestamps, two existing conditions PF.98/L1 and PF.95/L1.6. C1b.4 compare identical corrected A1 27 panels/5 modules/8kVA fixed signed P/Q and reference clock at original head, C1a and U1. Reuse 5kVA transformer, night Q0, fixed schedule, no export, .95–1.05 pu and thermal screen; no new LP. C1a matched stored rows reused where exactly comparable; no new C1a AC. Proposed separate shared extension AAC2 and AAC1/0 screening options (uniform within extension), DER spur same two options crossed independently, service drops reuse assumed AAC4 as sensitivity only. Initial nominal new geometry; separately test 1.6 new-route factor if needed, not conflate with retained service factor. Do not choose actual phase/neutral, conductor construction, price or pole count. Scope: 2 conditions × 2 trunk candidates × 10 hours =40 load-only candidate AC and 2 conditions × 2 trunk × 2 spur ×10 hours =80 fixed-dispatch candidate AC; plus 20 existing load-only baselines if not stored and up to 13 exact head regressions if necessary. New route sensitivity separate gate. Include all LV node voltages, H01/H02, branch current/thermal loading, PCC import/export, losses and nonconvergence. Exact hardware and source energy unchanged. Retain failing rows. Annual validation only justified after sample results; no equipment selection or field approval. C1b geometry and construction type remain hypothetical; current costs pending; C1a.6 full originals pending no rerun. Main unchanged.