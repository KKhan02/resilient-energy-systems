"""Registered signed-result publication, preserving exact repository blob bytes.
Archive mode qualifies realistic full-year files without new power-flow or LP solves.
C1a.6 mode accepts same-pipeline producer files only; not a legacy artifact downloader.
"""
from __future__ import annotations
import argparse, base64, csv, datetime as dt, io, json, os, re, subprocess, tempfile, zipfile
from pathlib import Path
from case1.workflows.runner_publication_probe_v1 import ROOT, PROJECT, RUNNER, EXECUTION, DESTINATION, URL, MAX_FILE_BYTES, MAX_BATCH_BYTES, require, sha, canonical, gate
LABELS = ("PF98_L10", "PF95_L16")
BASE = "case1/studies/architecture_comparison/outputs/"
ANNUAL = BASE + "c1a_annual_fixed_dispatch_2026-12-05/"
ARCHIVES = {
    "PF98_L10": (18676015839, "052f573d96b440aedeb70cf51bc0f464c56da7f1f98354816ef4227c5a90e053"),
    "PF95_L16": (18676015840, "f61b7edda333edb47213a9fd0cd8ff491a53fd2005ec475631f6973bbc66c3b3"),
}
SELECTED = ("AAC_1_0_R16_8760.csv", "AAC_2_R16_8760.csv")
C1A6_NAMES = tuple(sorted(("summary.csv", "summary.json", "source_signatures.json") + tuple(
    "AAC_4_R" + r + "_" + suffix + ".csv"
    for r in ("13", "16") for suffix in ("energy", "ac", "targets", "failures"))))
C1B_NAMES = ("hourly.csv","lines.csv","nodes.csv","head_regressions.csv","configurations.csv","summary.csv","source_signatures.json","receipt.json")
C1B_ROUTE_NAMES = tuple(n for n in C1B_NAMES if n!="head_regressions.csv")
C1B_ANNUAL_CSVS = tuple(mode+"_R"+r+"_8760.csv" for mode in ("FIXED_PQ","LOAD_ONLY") for r in ("10","16"))
C1B_ANNUAL_NAMES = C1B_ANNUAL_CSVS+("summary.csv","source_signatures.json","receipt.json")
C1_FIGURE_NAMES = ("112_matched_voltage_envelopes.png","112_matched_voltage_envelopes.svg","113_matched_energy_impacts.png","113_matched_energy_impacts.svg","114_chronological_correction.png","114_chronological_correction.svg","115_infrastructure_cost_boundaries.png","115_infrastructure_cost_boundaries.svg")
CLOCK = [(dt.datetime(2025,1,1) + dt.timedelta(hours=i)).isoformat(sep=" ") for i in range(8760)]

def destination(mode, pipeline):
    if re.fullmatch(r"er56b-(P18_B4|P27_B5)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er56b_campaign/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er56a-(audit|stress)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er56a_campaign/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er55e-(recover-(p27-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)|outage-audit-P27_B5-R60)|annual-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK))",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er55e_campaign/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er55d-((annual-audit|p27)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)|outage-audit-P(18_B4|27_B5)-R(20|40|60)|gap-audit)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er55d_campaign/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er55b-(audit-(PF98_L10|PF95_L16)|gap-MST|outage-P(18_B4|27_B5)-R(20|40|60)|finance)|er55c-annual-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er55bc_campaign/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er55a-placement-(PF98_L10|PF95_L16)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er55a_matched_placement/pipeline_"+pipeline+"/"+mode.removeprefix("er55a-placement-")+"/"
    if mode=="er54k-overnight-audit" or re.fullmatch(r"er54k-b-refine-(N12|N14)-(PF98_L10|PF95_L16)",mode) or re.fullmatch(r"er54k-adaptive-(1_0|2)-(LOW|HIGH)",mode):
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"er54k_refinement/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"overnight-b-(N12|N14)-(PF98_L10|PF95_L16)",mode) or re.fullmatch(r"overnight-corner-(1_0|2)-(LOW|HIGH)",mode) or mode=="overnight-hold-first-outages":
        require(re.fullmatch(r"[1-9][0-9]*",pipeline) is not None,"Pipeline ID")
        return BASE+"overnight_2026_12_14/pipeline_"+pipeline+"/"+mode+"/"
    if re.fullmatch(r"er54j-annual-(PF98_L10|PF95_L16)-(2|1_0)",mode):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er54j_annual_hold_first/pipeline_" + pipeline + "/" + mode.removeprefix("er54j-annual-") + "/"
    if mode == "er54h-release-outages":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er54h_release_outages/pipeline_" + pipeline + "/"
    if re.fullmatch(r"er54g-annual-(PF98_L10|PF95_L16)-(2|1_0)",mode):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er54g_annual_release/pipeline_" + pipeline + "/" + mode.removeprefix("er54g-annual-") + "/"
    if mode in ("wp1-history-audit","er54e-release-pilot","er54f-engineering-release","er54i-hold-first"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + mode.replace("-","_") + "/pipeline_" + pipeline + "/"
    if re.fullmatch(r"wp1-history-(NASA|NSRDB)-R(20|40|60)",mode):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "wp1_historical_outages/pipeline_" + pipeline + "/" + mode.removeprefix("wp1-history-") + "/"
    if re.fullmatch(r"er54d-(N12|N14)-(PF98_L10|PF95_L16)-(STAR|MST)",mode):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er54d_studyb_annual/pipeline_" + pipeline + "/" + mode.removeprefix("er54d-") + "/"
    if re.fullmatch(r"wp3-history-(NASA|NSRDB)-(2014|2017|2020)",mode):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "wp3_historical_dc/pipeline_" + pipeline + "/" + mode.removeprefix("wp3-history-") + "/"
    if mode in ("wp1-audit-continuous","wp1-audit-matched","wp1-audit-recurring","er54b-readback","er54c-studyb"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        if mode.startswith("wp1-audit-"):
            return BASE + "wp1_overnight_readback/pipeline_" + pipeline + "/" + mode.removeprefix("wp1-audit-") + "/"
        folder={"er54b-readback":"er54b_matched_readback","er54c-studyb":"er54c_studyb_witnesses"}[mode]
        return BASE + folder + "/pipeline_" + pipeline + "/"
    if mode.startswith("wp1-night-") and mode.removeprefix("wp1-night-") in ("continuous-pv","continuous-no-pv","matched-24","matched-48","matched-72","factorial-1","factorial-2","factorial-4","factorial-6","factorial-8","factorial-12","factorial-24"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "wp1_overnight_outages/pipeline_" + pipeline + "/" + mode.removeprefix("wp1-night-") + "/"
    if mode in ("er54b-annual-PF98_L10","er54b-annual-PF95_L16"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er54b_c1a_a1_annual/pipeline_" + pipeline + "/" + mode.removeprefix("er54b-annual-") + "/"
    if mode in ("er53k-resilience-cost","er54a-c1a-witness"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        folder={"er53k-resilience-cost":"er53k_resilience_cost","er54a-c1a-witness":"er54a_c1a_witnesses"}[mode]
        return BASE + folder + "/pipeline_" + pipeline + "/"
    if mode in ("er53j-annual-2","er53j-annual-1_0"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53j_annual_inhibit/pipeline_" + pipeline + "/" + mode.removeprefix("er53j-annual-") + "/"
    if mode == "er53i-local-voltage":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53i_local_voltage_pilot/pipeline_" + pipeline + "/"
    if mode == "er53h-reclass":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53h_no_solve_reclassification/pipeline_" + pipeline + "/"
    if mode == "er53g-oracle":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53g_active_power_oracle/pipeline_" + pipeline + "/"
    if mode == "er53f-combined":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53f_combined_stress/pipeline_" + pipeline + "/"
    if mode in ("er53e-tap-PF98_L10","er53e-tap-PF95_L16"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53e_tap_mitigation/pipeline_" + pipeline + "/" + mode.removeprefix("er53e-tap-") + "/"
    if mode in ("er53d-annual-PF98_L10","er53d-annual-PF95_L16"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53d_annual_nominal/pipeline_" + pipeline + "/" + mode.removeprefix("er53d-annual-") + "/"
    if mode == "er53c-chronology":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53c_chronology/pipeline_" + pipeline + "/"
    if mode == "er53b-source-tap":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53b_source_tap/pipeline_" + pipeline + "/"
    if mode == "er53a-candidate-screen":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er53a_candidate_screen/pipeline_" + pipeline + "/"
    if mode in ("er52-grid-PF98_L10", "er52-grid-PF95_L16"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return BASE + "er52_corrected_c1b_grid/pipeline_" + pipeline + "/" + mode.removeprefix("er52-grid-") + "/"
    if mode == "foundation-source-audit":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/foundation_audit/source_extraction/pipeline_" + pipeline + "/"
    if mode == "p2-dss-install":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/dss_install/pipeline_" + pipeline + "/"
    if mode == "p2-physical-n14-screen":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/p2_physical_n14/pipeline_" + pipeline + "/"
    if mode == "p2-physical-c1b-screen":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/p2_physical_c1b/pipeline_" + pipeline + "/"
    if mode == "p2-physical-n12-screen":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/p2_physical_n12/pipeline_" + pipeline + "/"
    if mode == "wp4-practical-one-shot-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_practical_feedback_2026-12-11/pipeline_" + pipeline + "/"
    if mode in ("wp4-daylight-local-voltvar-m1","wp4-daylight-local-voltvar-m3"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_daylight_local_voltvar_"+mode[-2:]+"/pipeline_" + pipeline + "/"
    if mode in ("wp4-measured-day-night-m1","wp4-measured-day-night-m3"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_measured_day_night_"+mode[-2:]+"/pipeline_" + pipeline + "/"
    if mode in ("wp4-guarded-margin-m1","wp4-guarded-margin-m3"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_guarded_margin_"+mode[-2:]+"/pipeline_" + pipeline + "/"
    if mode in ("wp4-combined-local-bias-m1","wp4-combined-local-bias-m3"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_combined_local_bias_" + mode[-2:] + "/pipeline_" + pipeline + "/"
    if mode == "wp4-combined-local-bias-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_combined_local_bias_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-sensor-loss-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_sensor_loss_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-zero-command-chronological-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_zero_command_chronological_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-local-override-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_local_override_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-observation-delay-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_observation_delay_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-actuation-delay-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_actuation_delay_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-bias-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_bias_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-guarded-margin-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_guarded_margin_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-margin-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_margin_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-measured-day-night-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_measured_day_night_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-daylight-local-voltvar-m2":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_daylight_local_voltvar_m2/pipeline_" + pipeline + "/"
    if mode == "wp4-daylight-unity-pf":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_daylight_unity_pf/pipeline_" + pipeline + "/"
    if mode in ("wp4-measured-night-controller-m1","wp4-measured-night-controller-m3"):
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_measured_night_controller_"+mode[-2:]+"/pipeline_" + pipeline + "/"
    if mode == "wp4-measured-night-controller":
        require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
        return "case1/studies/independent_work_packages/2026-12-06/wp4_measured_night_controller/pipeline_" + pipeline + "/"
    require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID")
    if mode == "wp4-voltage-sensor-placement":
        return "case1/studies/independent_work_packages/2026-12-06/wp4_voltage_sensor_placement_2026-12-08/pipeline_" + pipeline + "/"
    if mode in ("wp2-retention-network-causal-r20","wp2-retention-network-causal-r60"):
        return "case1/studies/independent_work_packages/2026-12-06/retention_network_causal_"+mode[-3:]+"/pipeline_" + pipeline + "/"
    if mode in ("wp2-retention-network-causal-m1","wp2-retention-network-causal-m3"):
        return "case1/studies/independent_work_packages/2026-12-06/retention_network_causal_"+mode[-2:]+"/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-network-causal":
        return "case1/studies/independent_work_packages/2026-12-06/retention_network_causal/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-causal":
        return "case1/studies/independent_work_packages/2026-12-06/retention_causal/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-mitigation-annual":
        return "case1/studies/independent_work_packages/2026-12-06/retention_mitigation_annual/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-mitigation-night":
        return "case1/studies/independent_work_packages/2026-12-06/retention_mitigation_night/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-mitigation-fixed":
        return "case1/studies/independent_work_packages/2026-12-06/retention_mitigation_fixed/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-local-transfer":
        return "case1/studies/independent_work_packages/2026-12-06/retention_local_transfer/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-joint-correction":
        return "case1/studies/independent_work_packages/2026-12-06/retention_joint_correction/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-joint-annual":
        return "case1/studies/independent_work_packages/2026-12-06/retention_joint_annual/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-cross-annual":
        return "case1/studies/independent_work_packages/2026-12-06/retention_cross_annual/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-severe-chronology":
        return "case1/studies/independent_work_packages/2026-12-06/retention_severe_chronology/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-network-factors":
        return "case1/studies/independent_work_packages/2026-12-06/retention_network_factors/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-severe-regions":
        return "case1/studies/independent_work_packages/2026-12-06/retention_severe_regions/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-severe":
        return "case1/studies/independent_work_packages/2026-12-06/retention_severe/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-residual":
        return "case1/studies/independent_work_packages/2026-12-06/retention_residual/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-annual":
        return "case1/studies/independent_work_packages/2026-12-06/retention_annual/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-constrained":
        return "case1/studies/independent_work_packages/2026-12-06/retention_constrained/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-night-regions":
        return "case1/studies/independent_work_packages/2026-12-06/retention_night_regions/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-donor":
        return "case1/studies/independent_work_packages/2026-12-06/retention_donor/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-p-region":
        return "case1/studies/independent_work_packages/2026-12-06/retention_p_region/pipeline_" + pipeline + "/"
    if mode == "wp2-retention-ac":
        return "case1/studies/independent_work_packages/2026-12-06/retention_ac/pipeline_" + pipeline + "/"
    if mode == "wp2-retained-dispatch":
        return "case1/studies/independent_work_packages/2026-12-06/retained_dispatch/pipeline_" + pipeline + "/"
    if mode == "c1-layout":
        return "case1/professor_walkthrough/32_StudyC_SiteA_Integration/layout_v2/pipeline_" + pipeline + "/"
    if mode == "c1-figures":
        return "case1/professor_walkthrough/32_StudyC_SiteA_Integration/original_runner/pipeline_" + pipeline + "/"
    if mode == "archive":
        return ANNUAL + "individual_annual_evidence/pipeline_" + pipeline + "/"
    if mode == "c1b":
        return BASE + "c1b_matched_screen_2026-12-06/pipeline_" + pipeline + "/"
    if mode == "c1b-route":
        return BASE + "c1b_route_stress_2026-12-06/pipeline_" + pipeline + "/"
    if mode == "c1b-chronology":
        return BASE + "c1b_chronology_2026-12-06/pipeline_" + pipeline + "/"
    if mode == "c1b-night-p":
        return BASE + "c1b_night_p_2026-12-06/pipeline_" + pipeline + "/"
    if mode == "c1b-annual":
        return BASE + "c1b_selected_annual_2026-12-06/pipeline_" + pipeline + "/"
    require(mode == "c1a6", "Unknown publication mode")
    return BASE + "c1a_chronological_redispatch_2026-12-05/individual_results/pipeline_" + pipeline + "/"

def folder_for(mode, label):
    require(label in LABELS, "Unknown label")
    if mode == "archive":
        return ROOT / "remote-research" / "publication-annual-archive" / label
    require(mode == "c1a6", "Unknown mode")
    return ROOT / "remote-research" / ("c1a-redispatch-" + label)

def allowed_paths(mode, prefix):
    if re.fullmatch(r"er56b-(P18_B4|P27_B5)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        return {prefix+n for n in ('summary.csv','points.csv','witnesses.csv','receipt.json','publication_manifest.json')}
    if re.fullmatch(r"er56a-(audit|stress)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        names=("summary.csv","receipt.json","publication_manifest.json")
        if mode.startswith("er56a-stress-"):names+=("selected_hours.csv","new_states.npz","points.csv","robustness.csv","comparison.csv","witnesses.csv")
        return {prefix+n for n in names}
    if re.fullmatch(r"er55e-(recover-(p27-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)|outage-audit-P27_B5-R60)|annual-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK))",mode):
        names=("summary.csv","receipt.json","publication_manifest.json")
        if mode.startswith("er55e-recover-"):
            names+=("producer_receipt.json",)
            if mode.startswith("er55e-recover-p27-"):names+=("points.csv","new_states.npz","witnesses.csv")
        else:names+=("pilot_audit.csv","CENTRAL_TWO_BANKS.npz","CLUSTER_H04_H28.npz","HYBRID_H04.npz","HYBRID_H28.npz","witnesses.csv")
        return {prefix+n for n in names}
    if re.fullmatch(r"er55d-((annual-audit|p27)-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)|outage-audit-P(18_B4|27_B5)-R(20|40|60)|gap-audit)",mode):
        names=("summary.csv","receipt.json","publication_manifest.json")
        if mode=="er55d-gap-audit":names+=("points.csv",)
        elif mode.startswith("er55d-p27-"):names+=("points.csv","new_states.npz","witnesses.csv")
        return {prefix+n for n in names}
    if re.fullmatch(r"er55b-(audit-(PF98_L10|PF95_L16)|gap-MST|outage-P(18_B4|27_B5)-R(20|40|60)|finance)|er55c-annual-(PF98_L10|PF95_L16)-(STAR|MST|H3)-(ID_ALTERNATE|DISTANCE_ALTERNATE|DISTANCE_BLOCK)",mode):
        names=("summary.csv","receipt.json","publication_manifest.json")
        if mode.startswith("er55b-outage-"):names+=("events.npz",)
        elif mode=="er55b-gap-MST":names+=("ID_ALTERNATE.npz","DISTANCE_ALTERNATE.npz","DISTANCE_BLOCK.npz","witnesses.csv")
        elif mode.startswith("er55c-annual-"):names+=("CENTRAL_TWO_BANKS.npz","CLUSTER_H04_H28.npz","HYBRID_H04.npz","HYBRID_H28.npz","witnesses.csv")
        return {prefix+n for n in names}
    if re.fullmatch(r"er55a-placement-(PF98_L10|PF95_L16)",mode):
        names=tuple(t+"_"+h+".npz" for t in ("STAR","MST","H3") for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK"))
        return {prefix+n for n in names+("points.csv","summary.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if mode=="er54k-overnight-audit":
        return {prefix+n for n in ("annual_readback.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"er54k-b-refine-(N12|N14)-(PF98_L10|PF95_L16)",mode):
        names=tuple(h+"_H"+str(n)+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for n in (5,7))
        return {prefix+n for n in names+("summary.csv","witnesses.csv","ranking.csv","comparison.csv","geometry.json","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"er54k-adaptive-(1_0|2)-(LOW|HIGH)",mode):
        return {prefix+n for n in ("R20.npz","R40.npz","R60.npz","probes_1.npz","probes_2.npz","summary.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"overnight-b-(N12|N14)-(PF98_L10|PF95_L16)",mode):
        names=tuple(h+"_H"+str(n)+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for n in (1,3))
        return {prefix+n for n in names+("summary.csv","witnesses.csv","ranking.csv","comparison.csv","geometry.json","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"overnight-corner-(1_0|2)-(LOW|HIGH)",mode):
        return {prefix+n for n in ("R20.npz","R40.npz","R60.npz","probes.npz","summary.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if mode=="overnight-hold-first-outages":
        return {prefix+n for n in tuple(m+"_"+str(k)+".npz" for m in ("PV","NO_PV") for k in (24,72,168,336))+("annual.csv","soc_mapping.csv","soc_vectors.npz","outage_summary.csv","tradeoff.csv","all_policy_tradeoff.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"er54j-annual-(PF98_L10|PF95_L16)-(2|1_0)",mode):
        names=tuple("HOLD_FIRST_R"+r+".npz" for r in ("20","40","60"))
        return {prefix+n for n in names+("probes_1.npz","probes_2.npz","summary.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "er54h-release-outages":
        return {prefix+n for n in tuple(m+"_"+str(k)+".npz" for m in ("PV","NO_PV") for k in (24,72,168,336))+("annual.csv","soc_mapping.csv","soc_vectors.npz","outage_summary.csv","tradeoff.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"er54g-annual-(PF98_L10|PF95_L16)-(2|1_0)",mode):
        names=tuple(p+"_R"+r+".npz" for p in ("STRICT_RELEASE","ENGINEERING_RELEASE") for r in ("20","40","60"))
        return {prefix+n for n in names+("probes_1.npz","probes_2.npz","summary.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "wp1-history-audit":
        return {prefix+n for n in ("annual.csv","outage_summary.csv","reserve_tradeoff.csv","receipt.json","publication_manifest.json")}
    if mode in ("er54e-release-pilot","er54f-engineering-release","er54i-hold-first"):
        return {prefix+n for n in ("decisions.csv","summary.csv","new_points.csv","witnesses.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"wp1-history-(NASA|NSRDB)-R(20|40|60)",mode):
        return {prefix+n for n in ("chronology.npz","events_24.npz","events_72.npz","events_168.npz","events_336.npz","annual.csv","outage_summary.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"er54d-(N12|N14)-(PF98_L10|PF95_L16)-(STAR|MST)",mode):
        names=tuple(h+"_T"+r+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for r in ("5","10"))
        return {prefix+n for n in names+("summary.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if re.fullmatch(r"wp3-history-(NASA|NSRDB)-(2014|2017|2020)",mode):
        first=int(mode.rsplit("-",1)[1]);names=tuple("hourly_"+str(y)+".csv.gz" for y in range(first,first+3))
        return {prefix+n for n in names+("summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp1-audit-continuous","wp1-audit-matched","wp1-audit-recurring"):
        return {prefix+n for n in ("summary.csv","calendar.csv","worst_month.csv","reserve_break_even.csv","receipt.json","publication_manifest.json")}
    if mode == "er54b-readback":
        return {prefix+n for n in ("annual_readback.csv","matched_transitions.csv","monthly_c1a_c1b.csv","receipt.json","publication_manifest.json")}
    if mode == "er54c-studyb":
        return {prefix+n for n in ("witnesses.csv","geometry.json","transformer_parameters.csv","b1_replay_hashes.json","receipt.json","publication_manifest.json")}
    if mode.startswith("wp1-night-") and mode.removeprefix("wp1-night-") in ("continuous-pv","continuous-no-pv","matched-24","matched-48","matched-72","factorial-1","factorial-2","factorial-4","factorial-6","factorial-8","factorial-12","factorial-24"):
        common=("summary.csv","receipt.json","publication_manifest.json")
        if mode.startswith("wp1-night-continuous-"):
            names=("NOMINAL_R20.npz","NOMINAL_R40.npz","NOMINAL_R60.npz","J_2_S97_Tm1.npz","J_2_S103_T0.npz","J_1_0_S97_Tm1.npz","J_1_0_S103_T0.npz")
        else:
            names=tuple("R"+r+"_"+m+".npz" for r in ("20","40","60") for m in ("PV","NO_PV"))+("schedule_catalog.json",)
        return {prefix+n for n in names+common}
    if mode in ("er54b-annual-PF98_L10","er54b-annual-PF95_L16"):
        names=tuple(h+"_AAC"+t+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for t in ("NONE","4","2","1_0"))
        return {prefix+n for n in names+("summary.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "er53k-resilience-cost":
        return {prefix+n for n in ("annual_readback.csv","daily_protected.csv","outage_summary.csv","outage_events.csv.gz","conductor_cost_headroom.csv","reserve_cost_comparison.csv","reserve_break_even.csv","receipt.json","publication_manifest.json")}
    if mode == "er54a-c1a-witness":
        return {prefix+n for n in ("witnesses.csv","geometry.json","receipt.json","publication_manifest.json")}
    if mode in ("er53j-annual-2","er53j-annual-1_0"):
        names=tuple("sp"+s+"_tap"+t+"_"+p+".npz" for s,t in (("97","m1"),("103","0")) for p in ("UNCONTROLLED","WINDOW_ONLY"))
        return {prefix+n for n in names+("summary.csv","warmup.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "er53i-local-voltage":
        return {prefix+n for n in ("steps.csv.gz","fixtures.csv","summary.csv","dss_witnesses.csv","coverage.csv","control_parameters.json","receipt.json","publication_manifest.json")}
    if mode == "er53h-reclass":
        return {prefix+n for n in ("annual_summary.csv","house_terminal_summary.csv","high_voltage_leg_flow.csv","fixed_stress_flags.csv","oracle_stress_flags.csv","fixed_tap_reference.csv","corner_oracle_reference.csv","fixed_tap_oracle_reference.csv","receipt.json","publication_manifest.json")}
    if mode == "er53g-oracle":
        return {prefix+n for n in ("points.csv","corner_oracle.csv","fixed_tap_oracle.csv","corner_summary.csv","fixed_tap_summary.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "er53f-combined":
        return {prefix+n for n in ("points.csv","selected_hours.csv","corner_summary.csv","fixed_tap_robustness.csv","tap_readback.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if mode in ("er53e-tap-PF98_L10","er53e-tap-PF95_L16"):
        names = tuple(h+"_AAC"+t+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for t in ("2","1_0"))
        return {prefix+n for n in names+("mitigation_summary.csv","tap_adverse.csv","er53d_readback.csv","conductor_value_proxy.csv","witnesses.json","counts.json","receipt.json","publication_manifest.json")}
    if mode in ("er53d-annual-PF98_L10","er53d-annual-PF95_L16"):
        names = tuple(h+"_AAC"+t+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for t in ("2","1_0"))
        return {prefix+n for n in names+("summary.csv","adverse.csv","energy_replay.json","witnesses.json","counts.json","receipt.json","publication_manifest.json")}
    if mode == "er53c-chronology":
        return {prefix+n for n in ("energy_hourly.csv","energy_summary.csv","coupled_samples.csv","coupled_summary.csv","dss_witnesses.csv","receipt.json","publication_manifest.json")}
    if mode == "er53b-source-tap":
        return {prefix+n for n in ("points.csv","selected_hours.csv","source_tap_summary.csv","common_fraction_screen.csv","dss_witnesses.csv","demand_diagnostics.csv","loss_value_proxy.csv","receipt.json","publication_manifest.json")}
    if mode == "er53a-candidate-screen":
        return {prefix+n for n in ("er52_readback.csv","pv_candidate_hourly.csv","pv_candidate_summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("er52-grid-PF98_L10", "er52-grid-PF95_L16"):
        names = tuple(h+"_AAC"+t+".npz" for h in ("ID_ALTERNATE","DISTANCE_ALTERNATE","DISTANCE_BLOCK") for t in ("2","1_0"))
        return {prefix+n for n in names+("preflight.json","summary.csv","adverse.csv","geometry.json","receipt.json","publication_manifest.json")}
    if mode == "foundation-source-audit":
        return {prefix+n for n in ("source_inventory.csv","workbook_cells.csv","parameter_candidates.csv","code_inventory.csv","pdf_extraction.json","receipt.json","publication_manifest.json")}
    if mode == "p2-dss-install":
        return {prefix+n for n in ("receipt.json","publication_manifest.json")}
    if mode == "p2-physical-n14-screen":
        return {prefix+n for n in ("points.csv","summary.csv","selected_hours.csv","receipt.json","publication_manifest.json")}
    if mode == "p2-physical-c1b-screen":
        return {prefix+n for n in ("points.csv","summary.csv","selected_hours.csv","receipt.json","publication_manifest.json")}
    if mode == "p2-physical-n12-screen":
        return {prefix+n for n in ("points.csv","summary.csv","selected_hours.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-practical-one-shot-m2":
        labels=("FULL_ZERO","H01_LOST_ZERO","FULL_POS","FULL_NEG","H01_LOST_POS","H01_LOST_NEG")
        names=tuple(label+"_T"+threshold+"_annual.csv" for threshold in ("950","951") for label in labels)
        return {prefix+n for n in names+("summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp4-daylight-local-voltvar-m1","wp4-daylight-local-voltvar-m3"):
        return {prefix+n for n in ("points.csv","regressions.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp4-guarded-margin-m1","wp4-guarded-margin-m3"):
        return {prefix+n for n in ("GUARDED_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp4-combined-local-bias-m1","wp4-combined-local-bias-m2","wp4-combined-local-bias-m3"):
        return {prefix+n for n in ("FULL_ZERO_annual.csv","H01_LOST_ZERO_annual.csv","FULL_POS_annual.csv","FULL_NEG_annual.csv","H01_LOST_POS_annual.csv","H01_LOST_NEG_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-sensor-loss-m2":
        return {prefix+n for n in ("ALL_AVAILABLE_annual.csv","PCC_LOST_annual.csv","H01_LOST_annual.csv","H06_LOST_annual.csv","ALL_LOST_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-zero-command-chronological-m2":
        return {prefix+n for n in ("ZERO_COMMAND_annual.csv","ZERO_COMMAND_LOCAL_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-local-override-m2":
        return {prefix+n for n in ("NOMINAL_ACTUATION_annual.csv","GUARDED_ACTUATION_annual.csv","NOMINAL_OBSERVATION_annual.csv","GUARDED_OBSERVATION_annual.csv", "summary.csv","new_points.csv","parent_parity.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-observation-delay-m2":
        return {prefix+n for n in ("NOMINAL_REF_annual.csv","GUARDED_REF_annual.csv","NOMINAL_STALE_annual.csv","GUARDED_STALE_annual.csv","summary.csv","new_points.csv","domain_preflight.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-actuation-delay-m2":
        return {prefix+n for n in ("NOMINAL_REF_annual.csv","GUARDED_REF_annual.csv","NOMINAL_DELAY_annual.csv","GUARDED_DELAY_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-bias-m2":
        return {prefix+n for n in ("NOMINAL_POS_annual.csv","GUARDED_POS_annual.csv","NOMINAL_NEG_annual.csv","GUARDED_NEG_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-guarded-margin-m2":
        return {prefix+n for n in ("GUARDED_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-margin-m2":
        return {prefix+n for n in ("MARGIN_annual.csv","summary.csv","new_points.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp4-measured-day-night-m1","wp4-measured-day-night-m2","wp4-measured-day-night-m3"):
        return {prefix+n for n in ("LOCAL_annual.csv","UNITY_annual.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-daylight-local-voltvar-m2":
        return {prefix+n for n in ("points.csv","regressions.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-daylight-unity-pf":
        return {prefix+n for n in ("counterfactual.csv","regressions.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp4-measured-night-controller-m1","wp4-measured-night-controller-m3"):
        return {prefix+n for n in ("PCC_annual.csv","H01_annual.csv","H01_H06_annual.csv","summary.csv","oracle.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-measured-night-controller":
        return {prefix+n for n in ("PCC_annual.csv","H01_annual.csv","H01_H06_annual.csv","summary.csv","oracle.csv","receipt.json","publication_manifest.json")}
    if mode == "wp4-voltage-sensor-placement":
        return {prefix+n for n in ("points.csv","subset_coverage.csv","node_summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp2-retention-network-causal","wp2-retention-network-causal-m1","wp2-retention-network-causal-m3","wp2-retention-network-causal-r20","wp2-retention-network-causal-r60"):
        return {prefix+n for n in ("B5_annual.csv","B6_annual.csv","B7_annual.csv","oracle.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-causal":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","delta_ac.csv","summary.csv","energy_summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-mitigation-annual":
        return {prefix+n for n in ("annual_M1.csv","annual_M2.csv","annual_M3.csv","receipt_M1.json","receipt_M2.json","receipt_M3.json","summary.csv","failures.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-mitigation-night":
        return {prefix+n for n in ("probes.csv","regions.csv","windows.csv","hourly.csv","annual_energy_summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-mitigation-fixed":
        return {prefix+n for n in ("sample.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-local-transfer":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","probes.csv","delta_ac.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-joint-correction":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","joint_probes.csv","constraints.csv","sample.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode in ("wp2-retention-cross-annual","wp2-retention-joint-annual"):
        return {prefix+n for n in ("reference_annual.csv","severe_annual.csv","summary.csv","failures.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-severe-chronology":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","constraints.csv","sample.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-network-factors":
        return {prefix+n for n in ("probes.csv","regions.csv","factor_summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-severe-regions":
        return {prefix+n for n in ("probes.csv","regions.csv","failure_mapping.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-severe":
        return {prefix+n for n in tuple(n for q in ("Q1","Q2","Q3","Q4") for n in ("paired_"+q+".csv","receipt_"+q+".json"))+("annual_summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-residual":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","probes.csv","regions.csv","constraints.csv","delta_ac.csv","failures.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-annual":
        return {prefix+n for n in tuple(n for q in ("Q1","Q2","Q3","Q4") for n in ("paired_"+q+".csv","receipt_"+q+".json"))+("B5_R70_repaired.csv","repair_ledger.csv","energy_summary.csv","annual_summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-constrained":
        return {prefix+n for n in ("B5_R70_hourly.csv","B6_R70_hourly.csv","B7_R70_hourly.csv","sample.csv","constraints.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-night-regions":
        return {prefix+n for n in ("probes.csv","summary.csv","failure_mapping.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-donor":
        return {prefix+n for n in ("event_ac.csv","energy_changes.csv","summary.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-p-region":
        return {prefix+n for n in ("probes.csv","summary.csv","chronology.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retention-ac":
        return {prefix+n for n in ("sample.csv","summary.csv","target_hours.csv","receipt.json","publication_manifest.json")}
    if mode == "wp2-retained-dispatch":
        return {prefix+g+"/"+n for g in ("B5","B6","B7") for n in ("R90_hourly.csv","R80_hourly.csv","R70_hourly.csv","summary.csv","receipt.json")} | {prefix+"publication_manifest.json"}
    if mode == "c1-layout":
        return {prefix+n for n in C1_FIGURE_NAMES[:4]+("figure_manifest.json","wp_reproduction_receipt.json","publication_manifest.json")}
    if mode == "c1-figures":
        return {prefix+n for n in C1_FIGURE_NAMES+("figure_manifest.json","publication_manifest.json")}
    if mode == "c1b-chronology":
        return {prefix+n for n in ("energy_8760.csv","ac_8760.csv","change_ledger.csv","summary.json","receipt.json")+("publication_manifest.json",)}
    if mode == "c1b-night-p":
        return {prefix+n for n in ("probes.csv","summary.csv","source_signatures.json","receipt.json")+("publication_manifest.json",)}
    if mode == "c1b-annual":
        return {prefix+label+"/"+n for label in LABELS for n in C1B_ANNUAL_NAMES}|{prefix+"publication_manifest.json"}
    if mode == "c1b-route":
        return {prefix+n for n in C1B_ROUTE_NAMES+("publication_manifest.json",)}
    if mode == "c1b":
        return {prefix+n for n in C1B_NAMES+("publication_manifest.json",)}
    names = SELECTED + ("receipt.json", "extraction_manifest.json") if mode == "archive" else C1A6_NAMES + ("receipt.json",)
    return {prefix + label + "/" + name for label in LABELS for name in names} | {prefix + "publication_manifest.json"}

def git_blob(path):
    return subprocess.check_output(["git", "show", "HEAD:" + path], cwd=ROOT, stderr=subprocess.DEVNULL)

def exact_year(data, field):
    rr = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    require(rr.fieldnames is not None and field in rr.fieldnames, "Chronology field")
    require([r[field] for r in rr] == CLOCK, "Annual chronology")

def read_archive(label):
    job, digest = ARCHIVES[label]
    path = ANNUAL + label + "/ORIGINAL_JOB_" + str(job) + "_ARTIFACTS.zip"
    data = git_blob(path)
    require(sha(data) == digest, "Historical archive SHA")
    pre = "remote-research/c1a-annual-" + label + "/"
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [k for k in z.namelist() if not k.endswith("/")]
        require(len(names) == len(set(names)) and z.testzip() is None, "Original archive CRC/members")
        rb = z.read(pre + "receipt.json")
        rec = json.loads(rb)
        require(rec["label"] == label and rec["annual_case_hours"] == rec["converged"] == 61320, "Historical receipt")
        require(set(names) == {pre + n for n in set(rec["output_sha256"]) | {"receipt.json"}}, "Signed archive membership")
        for name, digest0 in rec["output_sha256"].items():
            require(sha(z.read(pre + name)) == digest0, "Historical signed member " + name)
        files = {name: z.read(pre + name) for name in SELECTED}
        for data0 in files.values():
            exact_year(data0, "timestamp")
        files["receipt.json"] = rb
    files["extraction_manifest.json"] = canonical({
        "schema": "signed_archive_extraction_v1", "source_job_id": job, "source_archive_sha256": digest,
        "source_archive_path": path, "label": label, "pipeline_id": gate(),
        "files": {name: {"bytes": len(data0), "sha256": sha(data0)} for name,data0 in sorted(files.items())},
        "new_AC": 0, "new_LP": 0})
    return files

def produce_archive(label):
    files = read_archive(label)
    folder = folder_for("archive", label)
    folder.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    print("ANNUAL_EXTRACTION_PASS " + label + " " + json.dumps({n:{"bytes":len(b),"sha256":sha(b)} for n,b in files.items()}),flush=True)

def read_folder(folder, names):
    require(folder.is_dir() and not folder.is_symlink(), "Invalid producer folder")
    require({p.name for p in folder.iterdir()} == set(names), "Exact producer membership")
    files = {}
    for name in sorted(names):
        p = folder / name
        require(p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_FILE_BYTES, "Invalid producer path/size")
        files[name] = p.read_bytes()
    return files

def collect(mode, pipeline):
    prefix = destination(mode,pipeline)
    result = {}
    if mode == "c1-layout":
        files=read_folder(ROOT/"remote-research/c1-layout",C1_FIGURE_NAMES[:4]+("figure_manifest.json","wp_reproduction_receipt.json"))
        rec=json.loads(files["figure_manifest.json"])
        require(rec["status"]=="C1_LAYOUT_GENERATED_PENDING_VISUAL_REVIEW" and rec["new_AC"]==rec["new_LP"]==0,"Layout scope")
        require(set(rec["output_sha256"])==set(C1_FIGURE_NAMES[:4]),"Layout coverage")
        for n,d in rec["output_sha256"].items():require(sha(files[n])==d,"Layout hash "+n)
        require(rec["script_sha256"]==sha((ROOT/"case1/professor_walkthrough/32_StudyC_SiteA_Integration/generate_layout_v2.py").read_bytes()),"Layout script SHA")
        for n,d in rec["source_sha256"].items():require(sha(git_blob(n))==d,"Source SHA "+n)
        require(len(rec["source_sha256"])==4,"Layout source coverage")
        w=json.loads(files["wp_reproduction_receipt.json"]); wbase="case1/studies/independent_work_packages/2026-12-06/"
        require(w["status"]=="INDEPENDENT_WP_REPRODUCTION_PASS" and w["new_AC"]==w["new_LP"]==0,"WP audit status")
        require(w["rows"]=={"wp1_reserve_tradeoffs.csv":3,"wp2_tariff_sensitivity.csv":80,"wp2_marginal_battery.csv":2,"wp3_annual_yield.csv":27,"wp3_rolling_yield.csv":12,"wp4_c1_device_envelope.csv":5},"WP coverage")
        require(set(w["table_sha256"])=={wbase+n for n in w["rows"]},"WP table scope")
        for n,d in w["table_sha256"].items():require(sha(git_blob(n))==d,"WP table SHA "+n)
        require(w["source_sha256"]=={k:p["sha"] for k,p in json.loads(git_blob(wbase+"source_manifest.json"))["source_pins"].items()},"WP source pins")
        require(w["script_sha256"]==sha((ROOT/wbase/"reproduce.py").read_bytes()),"WP script SHA")
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1-figures":
        files=read_folder(ROOT/"remote-research/c1-figures",C1_FIGURE_NAMES+("figure_manifest.json",))
        rec=json.loads(files["figure_manifest.json"])
        require(rec["status"]=="C1_FIGURES_GENERATED_PENDING_VISUAL_REVIEW" and rec["new_AC"]==rec["new_LP"]==0,"Figure scope")
        require(set(rec["output_sha256"])==set(C1_FIGURE_NAMES),"Figure coverage")
        for n,d in rec["output_sha256"].items():require(sha(files[n])==d,"Figure hash "+n)
        require(rec["script_sha256"]==sha((ROOT/"case1/professor_walkthrough/32_StudyC_SiteA_Integration/generate_figures.py").read_bytes()),"Plot script SHA")
        for n,d in rec["source_sha256"].items():require(sha(git_blob(n))==d,"Source SHA "+n)
        require(len(rec["source_sha256"])==4,"Source coverage")
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1b-chronology":
        files=read_folder(ROOT/"remote-research/c1b-chronology",("energy_8760.csv","ac_8760.csv","change_ledger.csv","summary.json","receipt.json"))
        rec=json.loads(files["receipt.json"])
        require(rec["status"]=="C1B8_CHRONOLOGY_COMPLETE" and rec["annual_hours"]==8760 and rec["reused_annual"]==8758 and rec["reused_witness"]==2 and rec["new_AC"]==rec["new_LP"]==0,"Chronology scope")
        require(rec["parent_manifest_sha256"]=="707100c6d0d86cfbb9317c22c9b55696b691bb7db06b560e49b1dc08adf5bf97" and rec["diagnostic_manifest_sha256"]=="d918f73b0973dc086b31866c034cd54b00a495a50dad07e03a6df05fb4bf956d","Parent pins")
        require(set(rec["output_sha256"])==set(files)-{"receipt.json"},"Chronology signed coverage")
        for n,d in rec["output_sha256"].items():require(sha(files[n])==d,"Chronology signed member "+n)
        exact_year(files["energy_8760.csv"],"timestamp_lst")
        exact_year(files["ac_8760.csv"],"timestamp")
        rr=list(csv.DictReader(io.StringIO(files["ac_8760.csv"].decode("utf-8-sig"),newline="")))
        require(sum(x["evidence_kind"]=="SIGNED_C1B6_ANNUAL" for x in rr)==8758 and sum(x["evidence_kind"]=="SIGNED_C1B7_WITNESS" for x in rr)==2 and all(x["full_lv_feasible"]=="True" and x["status"]=="CONVERGED" for x in rr),"Exact reuse and feasibility")
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1b-night-p":
        files=read_folder(ROOT/"remote-research/c1b-night-p",("probes.csv","summary.csv","source_signatures.json","receipt.json"))
        rec=json.loads(files["receipt.json"])
        require(rec["status"]=="C1B7_DIAGNOSTIC_COMPLETE" and rec["events"]==2 and 42<=rec["new_AC"]<=66 and rec["new_LP"]==0,"Bounded diagnostic scope")
        require(rec["parent_manifest_sha256"]=="707100c6d0d86cfbb9317c22c9b55696b691bb7db06b560e49b1dc08adf5bf97","Parent manifest pin")
        require(set(rec["output_sha256"])==set(files)-{"receipt.json"},"Diagnostic signed coverage")
        for n,d in rec["output_sha256"].items():require(sha(files[n])==d,"Diagnostic signed member "+n)
        for n,k in (("probes.csv",rec["new_AC"]),("summary.csv",2)):
            require(len(list(csv.DictReader(io.StringIO(files[n].decode("utf-8-sig"),newline=""))))==k,"Diagnostic row count "+n)
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1b-annual":
        for label in LABELS:
            files=read_folder(ROOT/"remote-research"/("c1b-annual-"+label), C1B_ANNUAL_NAMES)
            rec=json.loads(files["receipt.json"])
            require(rec["status"]=="C1B_SELECTED_ANNUAL_COMPLETE" and rec["label"]==label and rec["configurations"]==4 and rec["annual_case_hours"]==35040 and rec["new_AC"]==35000 and rec["reused_sample_rows"]==40 and rec["new_LP"]==0,"C1b annual scope")
            require(rec["screens"]=={"1.0":"5968f2da1242440838a314214e02aac39df068c074a21e0e9f6b73309cf55f40","1.6":"03b42eeac7f50673ec710f27e5618bcbb5486af4847c183ca18085b66bd7779a"},"Sample pins")
            require(set(rec["output_sha256"])==set(C1B_ANNUAL_NAMES)-{"receipt.json"},"Annual signed coverage")
            for n,d in rec["output_sha256"].items():require(sha(files[n])==d,"Annual signed member "+n)
            for n in C1B_ANNUAL_CSVS:
                exact_year(files[n],"timestamp")
                rr=list(csv.DictReader(io.StringIO(files[n].decode("utf-8-sig"),newline="")))
                require(sum(x["source_kind"]=="SIGNED_SAMPLE" for x in rr)==10 and sum(x["source_kind"]=="NEW_AC" for x in rr)==8750,"Exact sample reuse")
            require(len(list(csv.DictReader(io.StringIO(files["summary.csv"].decode("utf-8-sig"),newline=""))))==4,"Summary rows")
            result.update({prefix+label+"/"+n:b for n,b in files.items()})
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1b-route":
        files = read_folder(ROOT/"remote-research/c1b-route-stress", C1B_ROUTE_NAMES)
        rec = json.loads(files["receipt.json"])
        require(rec["status"]=="C1B_ROUTE_STRESS_COMPLETE" and rec["new_AC"]==120 and rec["new_LP"]==0 and rec["new_route_factor"]==1.6 and rec["head_regressions"]==rec["original_load_only"]==0,"C1b route scope")
        require(rec["nominal_manifest_sha256"]=="5968f2da1242440838a314214e02aac39df068c074a21e0e9f6b73309cf55f40","Nominal evidence pin")
        require(set(rec["output_sha256"])==set(C1B_ROUTE_NAMES)-{"receipt.json"},"Route receipt coverage")
        for n,d in rec["output_sha256"].items():
            require(sha(files[n])==d,"Route signed member "+n)
        for n,k in (("hourly.csv",120),("configurations.csv",12),("summary.csv",12)):
            require(len(list(csv.DictReader(io.StringIO(files[n].decode("utf-8-sig"),newline=""))))==k,"Route row count "+n)
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    if mode == "c1b":
        files = read_folder(ROOT/"remote-research/c1b-matched-screen", C1B_NAMES)
        rec = json.loads(files["receipt.json"])
        require(rec["status"]=="C1B_MATCHED_SCREEN_COMPLETE" and rec["new_AC"]==153 and rec["new_LP"]==0,"C1b scope")
        require(set(rec["output_sha256"])==set(C1B_NAMES)-{"receipt.json"},"C1b receipt coverage")
        for n,d in rec["output_sha256"].items():
            require(sha(files[n])==d,"C1b signed member "+n)
        for n,k in (("hourly.csv",140),("head_regressions.csv",13),("configurations.csv",12),("summary.csv",14)):
            require(len(list(csv.DictReader(io.StringIO(files[n].decode("utf-8-sig"),newline=""))))==k,"C1b row count "+n)
        result={prefix+n:b for n,b in files.items()}
        result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":mode,"pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
        return prefix,result
    for label in LABELS:
        if mode == "archive":
            expected = read_archive(label)
            files = read_folder(folder_for(mode,label),expected)
            require(files == expected, "Artifact transfer byte mismatch")
        else:
            files = read_folder(folder_for(mode,label),C1A6_NAMES+("receipt.json",))
            rec = json.loads(files["receipt.json"])
            require(rec["label"] == label and rec["status"] == "C1A6_CHRONOLOGICAL_COMPLETE" and rec["configurations"] == 2, "Producer receipt")
            require(set(rec["output_sha256"]) == set(C1A6_NAMES), "Signed member coverage")
            for n,d in rec["output_sha256"].items():
                require(sha(files[n]) == d, "Signed output " + n)
            for n in C1A6_NAMES:
                if n.endswith("_energy.csv"):
                    exact_year(files[n],"timestamp_lst")
                if n.endswith("_ac.csv"):
                    exact_year(files[n],"timestamp")
            require(rec["new_AC"] == 17520 and rec["new_LP"] == 2, "Expected producer scope")
            # Electrical failures are retained, not used as a publication rejection criterion.
        result.update({prefix + label + "/" + name:data for name,data in files.items()})
    result[prefix+"publication_manifest.json"] = canonical({
        "schema":"registered_signed_publication_v1", "mode":mode, "pipeline_id":pipeline,
        "execution_commit":os.environ["CI_COMMIT_SHA"], "destination":DESTINATION,
        "new_AC":0,"new_LP":0,
        "files":{name:{"bytes":len(data),"sha256":sha(data)} for name,data in sorted(result.items())}})
    return prefix,result

def publish_exact(mode, prefix, files, pipeline):
    require(pipeline == gate(), "Pipeline identity")
    expected = destination(mode, pipeline)
    require(prefix == expected, "Unapproved publication root")
    require(set(files) == allowed_paths(mode, prefix), "Exact registered file set")
    for name, data in files.items():
        require(name.startswith(prefix) and re.fullmatch(r"[A-Za-z0-9_./-]+", name) is not None
                and all(part not in ("", ".", "..") for part in name.split("/")), "Unsafe path")
        require(len(data) <= MAX_FILE_BYTES, "File size limit")
    require(sum(map(len, files.values())) <= MAX_BATCH_BYTES, "Batch size limit")
    token = os.environ.get("CI_JOB_TOKEN", "")
    require(bool(token), "CI_JOB_TOKEN unavailable")
    auth = base64.b64encode(("gitlab-ci-token:" + token).encode()).decode("ascii")
    env = os.environ.copy()
    # Do not expose authentication on a command line, in a remote URL, or in a trace.
    for key in list(env):
        if key.startswith(("GIT_TRACE", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) or key in (
            "GIT_CURL_VERBOSE", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_INDEX_FILE",
            "GIT_ASKPASS", "SSH_ASKPASS"):
            env.pop(key, None)
    env.update({"GIT_CONFIG_COUNT": "4",
                "GIT_CONFIG_KEY_0": "http.https://gitlab.com/.extraHeader",
                "GIT_CONFIG_VALUE_0": "Authorization: Basic " + auth,
                "GIT_CONFIG_KEY_1": "credential.helper", "GIT_CONFIG_VALUE_1": "",
                "GIT_CONFIG_KEY_2": "http.followRedirects", "GIT_CONFIG_VALUE_2": "false",
                "GIT_CONFIG_KEY_3": "core.longpaths", "GIT_CONFIG_VALUE_3": "true",
                "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never",
                "GIT_AUTHOR_NAME": "SEEDExchange Research Runner",
                "GIT_AUTHOR_EMAIL": "research-runner@users.noreply.gitlab.com",
                "GIT_COMMITTER_NAME": "SEEDExchange Research Runner",
                "GIT_COMMITTER_EMAIL": "research-runner@users.noreply.gitlab.com"})
    def git(args, data=None, index=None, acceptable=(0,)):
        current = env.copy()
        if index is not None:
            current["GIT_INDEX_FILE"] = str(index)
        p = subprocess.run(["git", *args], cwd=ROOT, env=current, input=data,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if p.returncode not in acceptable:
            # Do not print raw Git stderr; even exceptional credential messages stay private.
            print("GIT_OPERATION_FAILED " + args[0] + " exit=" + str(p.returncode), flush=True)
            raise RuntimeError("Git operation failed: " + args[0])
        return p.stdout, p.returncode

    # Only the read-only fetch is retried; never retry a push blindly.
    import time
    for attempt in range(3):
        try:
            git(["fetch", "--no-tags", "--depth=1", URL, DESTINATION])
            break
        except RuntimeError:
            if attempt==2:raise
            print("PUBLICATION_FETCH_RETRY "+str(attempt+1),flush=True)
            time.sleep(5*(attempt+1))
    parent = git(["rev-parse", "FETCH_HEAD"])[0].decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40,64}", parent) is not None, "Invalid destination commit")
    # The target branch must already exist and must be unchanged at push time.
    require(git(["ls-remote", "--refs", URL, DESTINATION])[0].decode().strip().split("\t") == [parent, DESTINATION],
            "Destination changed during fetch")
    with tempfile.TemporaryDirectory(prefix="seed-publish-") as td:
        index = Path(td) / "index"
        git(["read-tree", parent], index=index)
        for path, data in sorted(files.items()):
            # Never overwrite previously published evidence, even if a rerun is attempted.
            require(git(["ls-tree", "-z", parent, "--", path])[0] == b"", "Destination already exists: " + path)
            oid = git(["hash-object", "-w", "--stdin", "--no-filters"], data=data)[0].decode().strip()
            require(re.fullmatch(r"[0-9a-f]{40,64}", oid) is not None, "Invalid blob ID")
            git(["update-index", "--add", "--cacheinfo", "100644," + oid + "," + path], index=index)
            require(git(["show", ":" + path], index=index)[0] == data, "Staged byte mismatch")
        tree = git(["write-tree"], index=index)[0].decode().strip()
        commit = git(["commit-tree", tree, "-p", parent, "-m",
                      "[ci skip] Publish signed " + mode + " pipeline " + pipeline])[0].decode().strip()
        changed = git(["diff-tree", "--no-commit-id", "--name-only", "-r", "-z", parent, commit])[0]
        require(set(changed.decode().rstrip("\0").split("\0")) == set(files), "Commit path scope")
        for path, data in files.items():
            require(git(["show", commit + ":" + path])[0] == data, "Commit blob mismatch")
        git(["push", URL, commit + ":" + DESTINATION])
        actual = git(["ls-remote", "--refs", URL, DESTINATION])[0].decode().strip().split("\t")
        require(actual == [commit, DESTINATION], "Remote commit readback mismatch")
    print("PUBLICATION_PASS " + json.dumps({"pipeline_id": pipeline, "parent": parent,
          "commit": commit, "destination": DESTINATION, "files": len(files),
          "bytes": sum(map(len, files.values())), "manifest_sha256": sha(files[prefix + "publication_manifest.json"]),
          "new_AC": 0, "new_LP": 0}, sort_keys=True), flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["extract","publish-archive","publish-c1a6","publish-c1b","publish-c1b-route","publish-c1b-annual","publish-c1b-night-p","publish-c1b-chronology","publish-c1-figures","publish-c1-layout"])
    parser.add_argument("--label",choices=LABELS)
    args=parser.parse_args()
    pipeline=gate()
    if args.command=="extract":
        require(args.label in LABELS,"Extraction label")
        produce_archive(args.label)
    else:
        require(args.label is None,"Unexpected label")
        mode={"publish-archive":"archive","publish-c1a6":"c1a6","publish-c1b":"c1b","publish-c1b-route":"c1b-route","publish-c1b-annual":"c1b-annual","publish-c1b-night-p":"c1b-night-p","publish-c1b-chronology":"c1b-chronology","publish-c1-figures":"c1-figures","publish-c1-layout":"c1-layout"}[args.command]
        prefix,files=collect(mode,pipeline)
        publish_exact(mode,prefix,files,pipeline)
if __name__=="__main__":
    main()
