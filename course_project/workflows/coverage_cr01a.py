"""CR01A: read-only historical coverage, exact original Git objects, zero solves."""
from __future__ import annotations
import hashlib, io, json, os, subprocess
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
COURSE=ROOT/"course_project"
PIN="70d2f4504249e525d9bb898a4c8872b806b82480"
BASE="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/"
SELECTED="case1/studies/SEEDExchange_StudyA_Synthesis_2026-11-22/MIXED_PORTFOLIO_QUANTITATIVE_CANDIDATES_2026-11-27_v4.csv"
BAT="case1/studies/SEEDExchange_StudyA_Battery_Closure_2026-11-24/BATTERY_COVERAGE_42_UNIQUE_AUDIT_2026-11-25.csv"
HIST="case1/studies/pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv"
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*a):return subprocess.check_output(["git",*a],cwd=ROOT)
pins={}
def raw(path):
    b=git("show",PIN+":"+path)
    pins[path]={"sha256":sha(b),"bytes":len(b),"blob":git("rev-parse",PIN+":"+path).decode().strip()}
    return b
def table(path):return pd.read_csv(io.BytesIO(raw(path)))
def record(path):return json.loads(raw(path))
def main():
    cfg=json.loads((COURSE/"config/course.json").read_bytes())
    base=json.loads((COURSE/"results/cr00b_pipeline_3165090278/receipt.json").read_bytes())
    req(sha((COURSE/"results/cr00b_pipeline_3165090278/receipt.json").read_bytes())=="f26faa42bf2b5faabddb09cf1efed352fb60f7d26e58bdc142a1e0ee6b228cf1" and base["status"]=="CR00B_BOUNDED_LEGACY_REGRESSION_PASS","Legacy gate")
    target={t["id"]:t for t in cfg["territories"]}
    snap=COURSE/"source_snapshot/v1"
    m=json.loads((snap/(BASE+"input_manifest_v6_2.json")).read_bytes())
    selected=table(SELECTED);selected["territory"]=selected.territory.astype(str)
    req(len(selected)==53,"Selected rows")
    b=table(BAT);req(len(b)==42 and b.source_sha.nunique()==42,"Battery identity count")
    paths=[s for s in git("ls-tree","-r","--name-only",PIN,BASE+"pvbess_phase_01/").decode().splitlines() if s.endswith("/energy_manifest.json") and "/energy_" in s]
    req(len(paths)==22,"Native energy manifest count")
    native=[]
    for path in paths:
        x=record(path); t=str(x["transformer"]); a=x["scenario"];h=x["hardware"]
        policy_fields={k: x[k]["export_policy"] for k in ("assumptions","model_summary","source_model_summary") if isinstance(x.get(k),dict) and "export_policy" in x[k]}
        req(bool(policy_fields) and len(set(policy_fields.values()))==1,"Missing or inconsistent explicit export policy: "+path)
        native.append({"scenario":a,"territory":t,"case":path.split("/")[-2],"panels":h["pv_panels"],"modules":h["battery_modules"],"inverter_kva":h["inverter_kva"],"same_members":sorted(x["selected_house_ids"])==sorted(m["groups"][a][t]),"export_policy":next(iter(policy_fields.values())),"policy_fields":list(policy_fields),"path":path})
    print("CR01A_NATIVE_MANIFESTS "+json.dumps([{"case":x["case"],"policy":x["export_policy"],"fields":x["policy_fields"]} for x in native]),flush=True)
    coverage=[]
    for a in ("A0","A1"):
        for t,tc in target.items():
            s=selected[(selected.assignment==a)&(selected.territory==t)]
            n=[x for x in native if x["territory"]==t and x["scenario"]==a]
            if t=="92395" and a=="A1" and not n:
                n=[x for x in native if x["territory"]==t and x["scenario"]=="A0"]
            exact_pv=s.panels.eq(tc["panels"])
            native_pv=[x for x in n if x["same_members"] and x["panels"]==tc["panels"]]
            coverage.append({"assignment":a,"territory":t,"households":tc[a],"course_panels":tc["panels"],"course_inverter_limit_kva":tc["inverter_operating_kva"],"selected_records":len(s),"selected_min_panels":int(s.panels.min()),"selected_max_panels":int(s.panels.max()),"selected_fixed_pv_matches":int(exact_pv.sum()),"native_exact_members":sum(x["same_members"] for x in n),"native_fixed_pv_matches":len(native_pv),"existing_battery_sizes":";".join(map(str,sorted(set(s.modules.astype(int))))),"reuse_status":"NO_EXACT_FIXED_PV_RESULT_IN_AUDITED_STUDY_A_SET" if not exact_pv.any() and not native_pv else "REVIEW_MATCH"})
    gross=[]
    for a in ("A0","A1"):
        for t in ("94022","106039","113699","85398"):
            name=f"gross_{a}_{t}_annual_8760h"
            path=BASE+("" if t=="106039" else "batch_remaining_gross_v1/")+name+"/ac_summary.json"
            x=record(path);req(x["scenario"]==a and str(x["transformer"])==t,"Gross identity")
            gross.append((a,t,"mapped",path,x))
    for topo in ("star","mst"):
        path=BASE+f"92395_proposed_STAR_MST_v1/92395_proposed_{topo}_pf098_length10_annual8760/ac_summary.json"
        x=record(path);req(x["scenario"]=="A0_EQUALS_A1" and sorted(x["houses"])==sorted(m["groups"]["A0"]["92395"])==sorted(m["groups"]["A1"]["92395"]),"Proposed topology cohort")
        gross.append(("A0_EQUALS_A1","92395",topo,path,x))
    grossrows=[]
    for a,t,topo,path,x in gross:
        req(x["simulation_hours"]==8760 and x["PF"]==.98 and x["service_length_multiplier"]==1. and x["mode"]=="gross","Gross scope")
        grossrows.append({"assignment":a,"territory":t,"geometry":topo,"hours":x["simulation_hours"],"converged":x["converged_hours"],"feasible_hours":x["AC_feasible_hours"],"min_voltage_pu":x["min_voltage_pu"],"max_trafo_pct":x["max_trafo_pct"],"loss_kwh":x["total_AC_losses_kwh_simulated"],"source_summary":path,"source_ac_sha256":x["ac_hourly_sha256"],"scope":"REUSE_ORIGINAL_GROSS_AC_SUMMARY_PENDING_HOURLY_AUTHENTICATION"})
    hist=table(HIST);req(len(hist)==6840,"Historical task count")
    req(pins[HIST]["sha256"]=="6df9b26188aad2189a942689a904cd418ff87046a9764e71d7de7743ffb651c9","Historical table identity")
    # Earlier fixed-PV economic results are contextual only; profile identity, output rating,
    # transformer screen and export policy are not interchangeable with this course.
    relevant=hist[(pd.to_numeric(hist["kva"],errors="coerce")==5)&(hist["task"]=="fixed_PV_economic")&(pd.to_numeric(hist["panels"],errors="coerce")==12)].copy()
    keep=[c for c in ("case","profiles","kva","task","panels","status","battery_modules_equivalent","inverter_ac_kva_assumed_unity_pf","self_sufficiency_of_demand_pct","export_policy","transformer_loading_screen_pu") if c in relevant]
    req(len(relevant)>0,"Historical fixed PV coverage")
    relevant=relevant[keep];relevant["reuse_status"]="CONTEXT_ONLY_NOT_COURSE_COHORT_POLICY_HARDWARE_MATCH"
    out=COURSE/"results"/("cr01a_job_"+os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    tables={"coverage.csv":pd.DataFrame(coverage),"gross_baselines.csv":pd.DataFrame(grossrows),"historical_fixed_pv.csv":relevant}
    for k,v in tables.items():v.to_csv(out/k,index=False)
    r={"status":"CR01A_ARCHIVE_COVERAGE_PASS","source_commit":PIN,"selected_rows":len(selected),"selected_fixed_pv_matches":sum(x["selected_fixed_pv_matches"] for x in coverage),"native_energy_manifests":len(native),"native_fixed_pv_matches":sum(x["native_fixed_pv_matches"] for x in coverage),"unique_battery_audits":len(b),"native_policy_fields":{x["case"]:x["policy_fields"] for x in native},"historical_tasks":len(hist),"historical_fixed_12panel_5kva_rows":len(relevant),"gross_baselines":len(grossrows),"source_pins":pins,"new_AC":0,"new_LP":0,"output_sha256":{k:sha((out/k).read_bytes()) for k in tables},"limitation":"Coverage audit only. Gross summaries reused under exact reference PF/geometry, raw hourly hashes recorded but not yet independently checked here. Historical non-matches not proof of no other archived results."}
    (out/"receipt.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR01A_PASS "+json.dumps({k:v for k,v in r.items() if k!="source_pins"}),flush=True)
if __name__=="__main__":main()
