"""CR00B: verify permanent snapshot, archived energy and selected AC operating points.
One bounded 24-hour legacy LP smoke, no new course science or annual solver repeat.
"""
from __future__ import annotations
import csv, hashlib, importlib, json, math, os, sys, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
COURSE=ROOT/"course_project"
SNAP=COURSE/"source_snapshot/v1"
BASE=COURSE/"results/cr00_pipeline_3164664688"
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def verify_file(path,expected):
    rel=path.relative_to(ROOT).as_posix()
    blob=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
    actual=path.read_bytes()
    req(sha(blob)==expected,"Repository blob mismatch "+rel)
    req(actual==blob,"Checkout byte mismatch "+rel+" expected="+expected+" actual="+sha(actual))
    return actual

def authenticated():
    extension=load(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json")
    receipt=json.loads(verify_file(BASE/"receipt.json",extension["base_receipt_sha256"]))
    verify_file(BASE/"publication_manifest.json",extension["base_publication_manifest_sha256"])
    req(receipt["source_commit"]==extension["source_commit"],"Source revision")
    records=receipt["copies"]+extension["added_import_dependencies"]
    expected={r["source"] for r in records}
    req(len(expected)==len(records)==41,"Source coverage")
    for r in records:
        raw=verify_file(SNAP/r["source"],r["sha256"])
        req(len(raw)==r["bytes"],"Snapshot byte count "+r["source"])
    print("CR00B_AUTHENTICATION_PASS "+str(len(records))+" source files and 2 original receipts",flush=True)
    return extension,records
def module(name,rel):
    path=SNAP/rel
    sys.path.insert(0,str(path.parent))
    existing=sys.modules.get(name)
    if existing is not None: req(Path(existing.__file__).resolve()==path.resolve(),"Conflicting import "+name)
    m=importlib.import_module(name)
    req(Path(m.__file__).resolve()==path.resolve(),"Wrong import "+name)
    return m
def close(a,b,atol,label):
    req(math.isclose(float(a),float(b),rel_tol=0,abs_tol=atol),f"{label}: {a} versus {b}")
def main():
    extension,records=authenticated()
    vbase="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/"
    acbase="case1/studies/ac_aware_redispatch_v1/"
    epm="case1/studies/epm_gis_pandapower_v1/"
    v=module("seed_study_a_v6",vbase+"seed_study_a_v6.py")
    m=module("model","case1/studies/pypsa_joint_optimization_v1/model.py")
    f=module("fixed_hardware",acbase+"fixed_hardware.py")
    e=module("epm_topology",epm+"epm_topology.py")
    n=module("run_epm_validation",epm+"run_epm_validation.py")
    val=module("validate_annual_ac",acbase+"validate_annual_ac.py")
    import pandapower as pp
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    historical=load(SNAP/(vbase+"outputs/run_01/input_manifest_v6_2.json"))
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv")
    profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    groups,allocations=v.all_memberships(SNAP,mapping)
    req(groups==historical["groups"] and mapping==historical["mapping"],"GIS membership parity")
    ids=groups["A0"]["106039"]
    trace=pd.DataFrame({h:profiles[mapping[h]].to_numpy(float) for h in ids},index=profiles.index)
    paths=load(COURSE/"SOURCE_MANIFEST.json")["regression_fixtures"]
    em=load(SNAP/paths[0]); gm=load(SNAP/paths[2])
    req(em["selected_house_ids"]==ids and em["scenario"]==gm["scenario"]=="A0" and em["transformer"]==gm["transformer"]=="106039","Fixture identity")
    energy=pd.read_csv(SNAP/paths[1])
    gross=pd.read_csv(SNAP/paths[3])
    req(pd.DatetimeIndex(pd.to_datetime(gross.timestamp_lst)).equals(trace.index),"Gross fixture chronology")
    h=em["hardware"]
    hw=f.Hardware(h["pv_panels"],h["battery_modules"],h["battery_power_dc_kw"],h["inverter_kva"],h["transformer_kva_assumed_or_evidenced"],1.,.98,"zero",float("nan"),float("nan"))
    val.validate_trajectory(energy,trace.sum(axis=1),hw,.20,"archived signed reference")
    metrics=v.metrics_for_dispatch(energy,hw.battery_modules)
    metric_names=[k for k,x in metrics.items() if isinstance(x,(int,float))]
    for k in metric_names:close(metrics[k],em["metrics"][k],.002,"energy "+k)
    req(len(gross)==8760 and gross.status.eq("CONVERGED").all(),"Gross convergence")
    req(int(gross.ac_feasible.sum())==gm["AC_feasible_hours"],"Gross feasibility")
    for k,actual in {"min_voltage_pu":gross.min_v_pu.min(),"max_voltage_pu":gross.max_v_pu.max(),"max_trafo_pct":gross.max_trafo_pct.max(),"max_line_pct":gross.max_line_pct.max(),"total_AC_losses_kwh_simulated":gross.loss_kw.sum()}.items():close(actual,gm[k],1e-5,"gross "+k)
    # Deterministic reference points include historical failures, extrema, and seasonally spaced hours.
    candidates=[int(gross.min_v_pu.idxmin()),int(gross.max_trafo_pct.idxmax()),int(gross.max_v_pu.idxmax()),int(gross.max_line_pct.idxmax()),int(gross.loss_kw.idxmax()),0,8759,730,2190,3650,5110,6570,8030,100,200,300]
    chosen=list(dict.fromkeys(candidates))[:12]
    req(len(chosen)==12,"AC sample coverage")
    territory=v.new_territory(SNAP,"A0","106039",ids,1.)
    net,meta=n.build_net(territory,"head")
    comparisons=[]
    tolerances={"min_v_pu":1e-5,"max_v_pu":1e-5,"max_trafo_pct":.001,"max_line_pct":.001,"loss_kw":.0001,"pcc_kva":.0001}
    for i in chosen:
        got=v.solve_ac_hour(net,meta,territory,trace.index[i],trace.iloc[i],.98,0.,0.,0.,.25,9,"gross",pp)
        old=gross.iloc[i]
        req(got["status"]==old.status=="CONVERGED" and bool(got["ac_feasible"])==bool(old.ac_feasible),"AC classification "+str(i))
        for k,tol in tolerances.items():
            close(got[k],old[k],tol,"AC "+str(i)+" "+k)
            comparisons.append({"hour":i,"timestamp":str(trace.index[i]),"metric":k,"archived":float(old[k]),"replayed":float(got[k]),"abs_delta":abs(float(got[k])-float(old[k])),"tolerance":tol,"feasible":bool(got["ac_feasible"])})
    req(any(not c["feasible"] for c in comparisons),"Historical violation sample required")
    # Bounded legacy LP smoke uses historical hardware, original clock and first day.
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(trace.index),"LP source chronology")
    demand=trace.sum(axis=1).iloc[:24]
    hourly,summary=f.solve_fixed(SNAP,hw,demand,pv.iloc[:24],min_physical_soc=.20)
    req(len(hourly)==24 and hourly.index.equals(demand.index),"LP smoke chronology")
    close(hourly.demand_kw.sum(),demand.sum(),1e-6,"LP demand")
    req(float(hourly.unserved_kw.abs().max())<=1e-6 and float(hourly.grid_export_kw.abs().max())<=1e-6,"LP ENS/export")
    balance=hourly.inverter_ac_kw+hourly.grid_import_kw-hourly.demand_kw
    req(float(balance.abs().max())<1e-5,"LP AC balance")
    # Confirm the active dependencies actually came from the snapshot, not mutable research paths.
    names=("model","fixed_hardware","seed_study_a_v6","epm_topology","run_epm_validation","validate_annual_ac","corridors","run_pilot","scenario_membership","transformer_q_guard","hil_voltvar","coordinated_q_control")
    imports={k:str(Path(sys.modules[k].__file__).resolve().relative_to(SNAP)).replace(os.sep,"/") for k in names}
    out=COURSE/"results"/("cr00b_job_"+os.environ["CI_PIPELINE_ID"])
    out.mkdir(parents=True,exist_ok=False)
    pd.DataFrame(comparisons).to_csv(out/"ac_comparison.csv",index=False)
    rec={"status":"CR00B_BOUNDED_LEGACY_REGRESSION_PASS","source_files":len(records),"base_publication_commit":extension["base_publication_commit"],"archived_energy_hours":8760,"archived_gross_hours":8760,"energy_metrics":len(metric_names),"sampled_AC_points":len(chosen),"AC_metric_comparisons":len(comparisons),"sampled_AC_infeasible_points":len({c["hour"] for c in comparisons if not c["feasible"]}),"new_LP":1,"LP_smoke_hours":24,"new_AC_points":12,"full_year_new_solves":0,"imports":imports,"LP_status":summary["status"],"output_sha256":{"ac_comparison.csv":sha((out/"ac_comparison.csv").read_bytes())},"limitation":"Archived annual accounting plus 12 historical gross AC points and one 24h fixed LP; not course hardware qualification, full annual re-solve or ARCH04 import closure."}
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR00B_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
