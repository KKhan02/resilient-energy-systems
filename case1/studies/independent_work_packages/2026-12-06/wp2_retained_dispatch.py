"""Approved WP2 94022 retained capacity campaign; reuse 100% baseline, 9 LP attempts."""
from __future__ import annotations
import argparse, csv, gc, io, json, math, os, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from case1.workflows.runner_signed_publication_v1 import publish_exact, destination
from case1.workflows.runner_publication_probe_v1 import gate, require, sha, canonical
from case1.studies.ac_aware_redispatch_v1.fixed_hardware import Hardware, fixed_settings, load_existing_pypsa_model, physical_soc_floor_usable_kwh
MAIN="91765f5ce6952dde81c66017cdaccd511acac92d"
PREFIX="Research Data/Francisco/Reference_Release_v2/data/reference_cases/"
CASES={
"B5":("A1_94022_min_cost_to_A0",5,"66b3af49a0ec2a00b81872140c42e19a592e694c2bd66053228b45c38ea8056b","534fd1a6b1b82a7d687034bc47e20d7c79092a4fef239e6d7ea06b53efa77984"),
"B6":("94022_B6",6,"92491dcff0043e962943ff3160dda42257322c0cdc542d07574d2c71f1a4662a","8da7565b59151c07ad556c3b54c1698470ebdae940368c56ac1abac7a21fb0c6"),
"B7":("94022_B7",7,"fdb19c57bc3e36863f7c20fcaa6d0e5ee6ce77e86132bd570c6da64bb2b640e4","3c85132e397b5a12d0a515a30b5db2c7ad33f119e21492227ba104f0fa186256")}
MODEL_PINS={"case1/studies/pypsa_joint_optimization_v1/model.py":"4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab","case1/studies/ac_aware_redispatch_v1/fixed_hardware.py":"126ecaf3127814abde12ec287f280af3e653c1f22bfd096b9c39c6d48afeebd4"}
CLOCK=pd.date_range("2025-01-01",periods=8760,freq="h")
if hasattr(CLOCK,"as_unit"): CLOCK=CLOCK.as_unit("ns")
TIMESTAMPS=CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist()
RET=(90,80,70)
ART=ROOT/"remote-research"/"wp2-retained-dispatch"
ENERGY=("demand_kw","pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","grid_import_kw","grid_export_kw","unserved_kw","curtailed_pv_dc_kw","pcc_q_kvar_proxy","pcc_p_kw","pcc_kva_proxy")
EXTRA=("physical_energy_kwh","physical_soc_fraction","retention_fraction")
SUMMARY=("case_id","group","retention_fraction","status","trajectory_hours","new_LP","modules","panels","inverter_kva","battery_power_dc_kw","transformer_kva","usable_window_kwh","annual_demand_kwh","annual_import_kwh","annual_import_delta_kwh","self_sufficiency_pct","pv_available_kwh","curtailment_kwh","curtailment_delta_kwh","charge_input_kwh","discharge_output_kwh","store_throughput_kwh","usable_window_equivalent_cycles","mean_soc_fraction","min_soc_fraction","max_soc_fraction","max_pcc_kva_proxy","simultaneous_charge_discharge_hours","max_store_residual_kwh","max_ac_energy_residual_kw","max_dc_energy_residual_kw","annual_equipment_usd","annual_grid_cost_usd_historical","annual_total_usd_historical","annual_import_cost_delta_usd_historical")
NAMES=tuple("R"+str(x)+"_hourly.csv" for x in RET)+("summary.csv","receipt.json")
def head(): return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT).decode().strip()
def blob(ref,path,digest):
    raw=subprocess.check_output(["git","show",ref+":"+path],cwd=ROOT)
    require(sha(raw)==digest,"Pinned blob "+path)
    return raw
def validate_models():
    for path,digest in MODEL_PINS.items():
        raw=blob("HEAD",path,digest)
        require((ROOT/path).read_bytes().replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n"),"Imported worktree differs "+path)
def reference(group):
    case,n,energy_sha,meta_sha=CASES[group]; pre=PREFIX+case+"/"
    m=json.loads(blob(MAIN,pre+"case_metadata.json",meta_sha)); h=m["hardware"]; s=m["model_summary"]
    require(m["case_id"]==case and m["source_energy_sha256"]==energy_sha,"Reference metadata")
    require(h["pv_panels"]==27 and h["battery_modules"]==n and h["inverter_kva"]==8 and h["transformer_kva_assumed_or_evidenced"]==5 and abs(h["battery_power_dc_kw"]-8.610383666211986)<1e-10,"Reference equipment")
    require(s["transformer_loading_screen_pu"]==1 and s["export_policy"]=="zero" and s["objective"]=="economic" and s["unserved_kwh"]==0 and s["grid_export_kwh"]==0,"Reference settings")
    f=pd.read_csv(io.BytesIO(blob(MAIN,pre+"energy_hourly_2025.csv",energy_sha)))
    require(tuple(f.columns)==("timestamp_lst",)+ENERGY,"Source fields")
    require(len(f)==8760 and f.timestamp_lst.tolist()==TIMESTAMPS,"Exact 2025 clock")
    f=f.drop(columns="timestamp_lst"); f.index=CLOCK; f.index.name="timestamp_lst"
    require(np.isfinite(f.to_numpy()).all() and (f.demand_kw>=0).all() and (f.pv_dc_available_kw>=0).all(),"Source domain")
    require(np.max(np.abs(f.pcc_q_kvar_proxy-f.demand_kw*math.sqrt(1/.98**2-1)))<1e-8,"Reference PF")
    require(abs(f.grid_import_kw.sum()-s["grid_import_kwh"])<1e-5,"Reference import")
    hw=Hardware(27,n,h["battery_power_dc_kw"],8.,5.,1.,.98,"zero",float(s["annual_equipment_usd"]),float(s["annual_total_usd"]))
    return f,hw
def bounds(hw,R):
    floor=physical_soc_floor_usable_kwh(hw.battery_modules,.20)
    cap=hw.battery_modules*5.12*R
    return floor,floor+.8*cap,cap
def metrics(frame,group,R,hw,model,status,new_lp,baseline=None,*,enforce_proxy=True):
    f=frame.copy(); low,high,cap=bounds(hw,R)
    e=f.battery_soc_usable_kwh.to_numpy(); ch=f.battery_charge_dc_kw.to_numpy(); dis=f.battery_discharge_dc_kw.to_numpy()
    eta=model.ETA_BAT; phy=e-low+.2*cap; soc=phy/cap
    store=e-np.roll(e,1)-eta*ch+dis/eta
    ac=f.inverter_ac_kw+f.grid_import_kw+f.unserved_kw-f.grid_export_kw-f.demand_kw
    dc=f.pv_dc_generated_kw+f.battery_discharge_dc_kw-f.battery_charge_dc_kw-f.inverter_ac_kw/model.ETA_INV
    require(len(f)==8760 and f.index.equals(CLOCK) and np.isfinite(f.to_numpy()).all(),"Output shape/clock/finite")
    require(min(e)>=low-1e-5 and max(e)<=high+1e-5,"Retained SOC window")
    require(max(abs(store))<=1e-5 and float(ac.abs().max())<=1e-5 and float(dc.abs().max())<=1e-5,"Energy closure")
    require(float(f.grid_export_kw.abs().max())<=1e-6 and float(f.unserved_kw.abs().max())<=1e-6,"No export/ENS")
    for col in ("pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","grid_import_kw","curtailed_pv_dc_kw"): require(float(f[col].min())>=-1e-6,"Nonnegative "+col)
    require(float((f.pv_dc_generated_kw-f.pv_dc_available_kw).max())<=1e-5,"PV availability")
    require(float((f.pv_dc_available_kw-f.pv_dc_generated_kw-f.curtailed_pv_dc_kw).abs().max())<=1e-5,"Curtailment closure")
    require(float(f.inverter_ac_kw.max())<=hw.inverter_kva+1e-5 and max(ch)<=hw.battery_power_dc_kw+1e-5 and max(dis)<=hw.battery_power_dc_kw*eta+1e-5,"Fixed power bounds")
    if enforce_proxy: require(float(f.pcc_kva_proxy.max())<=5.+1e-5,"Transformer proxy")
    imports=float(f.grid_import_kw.sum()); demand=float(f.demand_kw.sum()); spill=float(f.curtailed_pv_dc_kw.sum())
    throughput=float((eta*ch.sum()+dis.sum()/eta)/2)
    delta=0. if baseline is None else imports-baseline["annual_import_kwh"]
    row=dict(case_id=CASES[group][0],group=group,retention_fraction=R,status=status,trajectory_hours=8760,new_LP=new_lp,modules=hw.battery_modules,panels=hw.panels,inverter_kva=hw.inverter_kva,battery_power_dc_kw=hw.battery_power_dc_kw,transformer_kva=hw.transformer_kva,usable_window_kwh=.8*cap,annual_demand_kwh=demand,annual_import_kwh=imports,annual_import_delta_kwh=delta,self_sufficiency_pct=100*(1-imports/demand),pv_available_kwh=float(f.pv_dc_available_kw.sum()),curtailment_kwh=spill,curtailment_delta_kwh=0. if baseline is None else spill-baseline["curtailment_kwh"],charge_input_kwh=float(ch.sum()),discharge_output_kwh=float(dis.sum()),store_throughput_kwh=throughput,usable_window_equivalent_cycles=throughput/(.8*cap),mean_soc_fraction=float(soc.mean()),min_soc_fraction=float(soc.min()),max_soc_fraction=float(soc.max()),max_pcc_kva_proxy=float(f.pcc_kva_proxy.max()),simultaneous_charge_discharge_hours=int(np.sum((ch>1e-6)&(dis>1e-6))),max_store_residual_kwh=float(max(abs(store))),max_ac_energy_residual_kw=float(ac.abs().max()),max_dc_energy_residual_kw=float(dc.abs().max()),annual_equipment_usd=hw.annual_equipment_usd,annual_grid_cost_usd_historical=imports*model.IMPORT_USD_KWH,annual_total_usd_historical=hw.annual_equipment_usd+imports*model.IMPORT_USD_KWH,annual_import_cost_delta_usd_historical=delta*model.IMPORT_USD_KWH)
    f["physical_energy_kwh"]=phy; f["physical_soc_fraction"]=soc; f["retention_fraction"]=R
    return row,f
def solve_one(ref,hw,R,model):
    demand=ref.demand_kw.copy(); pv=(ref.pv_dc_available_kw/(hw.panels*model.PANEL_KW)).clip(0,1)
    require(np.max(np.abs(pv*hw.panels*model.PANEL_KW-ref.pv_dc_available_kw))<1e-7,"PV source rounding")
    settings=fixed_settings(model,hw)
    require(hw.battery_power_dc_kw<=hw.battery_modules*2.24+1e-6,"Legacy bank current screen")
    n=model.make_network(demand,pv,settings)
    n.optimize.create_model(); model.add_investment_constraints(n,settings)
    lp=n.model
    lp.add_constraints(model.ETA_INV*lp.variables["Link-p_nom"].sel(name="PV_INVERTER")==hw.inverter_kva,name="fixed_reference_inverter_kva")
    lp.add_constraints(lp.variables["Link-p_nom"].sel(name="BAT_DISCHARGE")==hw.battery_power_dc_kw,name="fixed_reference_battery_dc_kw")
    low,high,_=bounds(hw,R); e=lp.variables["Store-e"].sel(name="BATTERY")
    lp.add_constraints(e>=low,name="retained_SOC_floor"); lp.add_constraints(e<=high,name="retained_SOC_ceiling")
    status,condition=n.optimize.solve_model(solver_name=settings.solver_name)
    if condition=="infeasible": return None,str(status)+"/"+str(condition)
    require(status=="ok" and condition=="optimal","Solver returned "+str(status)+"/"+str(condition))
    require(bool(n.stores.at["BATTERY","e_cyclic"]),"Cyclic Store")
    require(abs(float(n.stores.at["BATTERY","e_nom_opt"])-hw.battery_modules*model.BATTERY_USABLE_KWH)<1e-6,"Installed battery nameplate changed")
    f=model.extract(n,settings,demand); s=model.summarize(n,f,settings,"WP2_RETAINED_CAPACITY")
    require(abs(float(s["annual_equipment_usd"])-hw.annual_equipment_usd)<1e-5,"Equipment cost changed")
    require(float((f.demand_kw-ref.demand_kw).abs().max())<=1e-8 and float((f.pv_dc_available_kw-ref.pv_dc_available_kw).abs().max())<=1e-7,"Changed source")
    return f,str(status)+"/"+str(condition)
def produce(group):
    pipeline=gate(); validate_models(); model=load_existing_pypsa_model(ROOT)
    refs={g:reference(g) for g in CASES}; ref,hw=refs[group]
    for g,(other,_) in refs.items():
        for col in ("demand_kw","pv_dc_available_kw"): require(float((ref[col]-other[col]).abs().max())<1e-8,"Unmatched input "+g+" "+col)
    out=ART/group; out.mkdir(parents=True,exist_ok=False)
    baseline,_=metrics(ref,group,1.,hw,model,"REUSED_ORIGINAL_ENERGY_ONLY",0); rows=[baseline]; outcomes={}
    for pct in RET:
        R=pct/100; name="R"+str(pct)+"_hourly.csv"
        print("WP2_SOLVE_START "+group+" R"+str(pct),flush=True)
        f,solver=solve_one(ref,hw,R,model)
        if f is None:
            row=dict.fromkeys(SUMMARY,"")
            row.update(case_id=CASES[group][0],group=group,retention_fraction=R,status="LP_INFEASIBLE_NO_TRAJECTORY",trajectory_hours=0,new_LP=1,modules=hw.battery_modules,panels=hw.panels,inverter_kva=hw.inverter_kva,battery_power_dc_kw=hw.battery_power_dc_kw,transformer_kva=hw.transformer_kva,usable_window_kwh=.8*R*hw.battery_modules*5.12,annual_equipment_usd=hw.annual_equipment_usd)
            (out/name).write_text(",".join(("timestamp_lst",)+ENERGY+EXTRA)+"\n",encoding="utf-8")
        else:
            row,frame=metrics(f,group,R,hw,model,"OPTIMAL_ENERGY_ONLY_NO_AC_VALIDATION",1,baseline)
            frame.loc[:,list(ENERGY+EXTRA)].to_csv(out/name,index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        rows.append(row); outcomes[str(pct)]={"solver":solver,"status":row["status"],"trajectory_hours":row["trajectory_hours"]}
        print("WP2_SOLVE_RESULT "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
        del f; gc.collect()
    with (out/"summary.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=SUMMARY,lineterminator="\n"); writer.writeheader(); writer.writerows(rows)
    receipt={"status":"WP2_RETAINED_DISPATCH_COMPLETE","pipeline_id":pipeline,"group":group,"source_commit":head(),"original_ref":MAIN,"source_case":CASES[group][0],"original_energy_sha256":CASES[group][2],"metadata_sha256":CASES[group][3],"model_pins":MODEL_PINS,"new_LP":3,"new_AC":0,"baseline_reused":1,"outcomes":outcomes,"output_sha256":{n:sha((out/n).read_bytes()) for n in NAMES if n!="receipt.json"}}
    (out/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_RETAINED_DISPATCH_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate(); prefix=destination("wp2-retained-dispatch",pipeline); result={}
    for group in CASES:
        folder=ART/group; require(set(p.name for p in folder.iterdir())==set(NAMES),"Exact producer file set")
        files={n:(folder/n).read_bytes() for n in NAMES}; r=json.loads(files["receipt.json"])
        require(r["status"]=="WP2_RETAINED_DISPATCH_COMPLETE" and r["pipeline_id"]==pipeline and r["group"]==group and r["new_LP"]==3 and r["new_AC"]==0 and r["baseline_reused"]==1,"Producer scope")
        require(r["source_commit"]==head() and r["original_ref"]==MAIN and r["original_energy_sha256"]==CASES[group][2] and r["metadata_sha256"]==CASES[group][3] and r["model_pins"]==MODEL_PINS,"Producer source")
        require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Producer hash coverage")
        for n,d in r["output_sha256"].items(): require(sha(files[n])==d,"Signed output "+n)
        sr=list(csv.DictReader(io.StringIO(files["summary.csv"].decode(),newline="")))
        require(len(sr)==4 and [float(x["retention_fraction"]) for x in sr]==[1.,.9,.8,.7] and [int(x["new_LP"]) for x in sr]==[0,1,1,1],"Summary population")
        require(sr[0]["status"]=="REUSED_ORIGINAL_ENERGY_ONLY","Baseline reuse")
        for i,pct in enumerate(RET,1):
            o=r["outcomes"][str(pct)]; s=sr[i]
            rows=list(csv.DictReader(io.StringIO(files["R"+str(pct)+"_hourly.csv"].decode(),newline="")))
            require(s["status"]==o["status"] and len(rows)==int(s["trajectory_hours"])==o["trajectory_hours"],"Outcome row count")
            if s["status"]=="OPTIMAL_ENERGY_ONLY_NO_AC_VALIDATION": require([x["timestamp_lst"] for x in rows]==TIMESTAMPS,"Output chronology")
            else: require(s["status"]=="LP_INFEASIBLE_NO_TRAJECTORY" and len(rows)==0,"Explicit infeasible outcome")
        result.update({prefix+group+"/"+n:b for n,b in files.items()})
    result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":"wp2-retained-dispatch","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"producer_LP_attempts":9,"producer_AC":0,"baseline_reused":3,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
    publish_exact("wp2-retained-dispatch",prefix,result,pipeline)
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("command",choices=("produce","publish")); parser.add_argument("--group",choices=tuple(CASES))
    args=parser.parse_args(); require((args.command=="produce")==bool(args.group),"Command/group")
    if args.command=="produce": produce(args.group)
    else: publish()
if __name__=="__main__": main()
