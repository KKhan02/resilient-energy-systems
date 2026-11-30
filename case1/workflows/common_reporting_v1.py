"""Read-only normalized publication of existing signed summaries; no new science."""
import argparse,csv,hashlib,io,json,math,sys
from pathlib import Path
from . import production_plan_v1 as p

ENERGY_FIELDS=("study","case_id","scope","cohort","panels","battery_modules","battery_power_dc_kw","inverter_kva","transformer_kva","demand_kwh","grid_import_kwh","grid_export_kwh","unmet_load_kwh","self_sufficiency_pct","pv_available_dc_kwh","pv_curtailed_dc_kwh","battery_charge_dc_kwh","battery_discharge_dc_kwh","battery_efc_dc_output_basis","battery_efc_internal_withdrawal_basis","annual_equipment_usd","annual_energy_equipment_usd","cost_basis","dispatch_basis","source_summary","source_summary_sha256","trajectory_sha256")
A_FIELDS=("study","case_id","scope","cohort","pf","length_factor","q_ratio_daylight","hours","converged_hours","nonconverged_hours","ac_infeasible_hours","voltage_below_095_hours","transformer_overload_hours","min_voltage_pu","max_transformer_loading_pct","losses_kwh","acceptance_definition","source_summary","source_summary_sha256","trajectory_sha256")
B_FIELDS=("study","scope","topology","condition","placement","policy","q_ratio","points","passes","electrical_passes","converged","controller_complete","acceptance_definition","source_summary","source_summary_sha256")
COST="Source annual equipment plus energy cost; not total installed LV/site/system lifecycle cost"
DISPATCH="Optimized fixed-hardware annual energy, perfect foresight; not causal operation"
A_ACCEPT="Original A_V6 archived household voltage and thermal screen; balanced proposed network"
B_ACCEPT="Original B42 strict all-LV and reverse-export policy screen; local completion separately retained"

def require(ok,msg):
    if not ok: raise ValueError(msg)

def checked_json(root,path,pin):
    return json.loads(p.digest_file(root,path,pin))

def map_fields(row,source,pairs):
    for dst,src in pairs.items():
        row[dst]=source[src]
    return row

def a_records(root):
    energy=[];ac=[]
    for case in sorted(p.A_CASES):
        ep=p.PV_A+"energy_"+case.split("_mapped_")[0]+"/"
        ap=p.PV_A+"annual_ac_replays_v1/"+case+"/"
        sh=p.A_SUMMARY_HASHES[case];sp=ap+"ac_summary.json"
        s=checked_json(root,sp,sh)
        mh=s["energy_manifest_sha256"];mp=ep+"energy_manifest.json"
        m=checked_json(root,mp,mh)
        require(s["status"]=="ANNUAL_PVBESS_AC" and s["hours"]==8760 and s["dispatch"]=="optimized","A AC scope")
        require(m["status"]=="FULL_8760H_PYPSA_FIXED_HARDWARE_NOT_AC_VALIDATED" and m["selected_house_ids"]==s["selected_house_ids"],"A energy scope/cohort")
        require(m["assumptions"]["soc_min_physical"]==.20 and m["assumptions"]["export_policy"]=="zero","A model assumptions")
        require(len(p.records(p.digest_file(root,ep+"energy_hourly_2025.csv",m["energy_csv_sha256"])))==8760,"A energy coverage")
        require(len(p.records(p.digest_file(root,ap+"ac_hourly.csv",s["ac_hourly_sha256"])))==8760,"A AC coverage")
        cohort=";".join(m["selected_house_ids"])
        h=m["hardware"];metrics=m["metrics"];cost=m["source_model_summary"]
        r=dict(study="A",case_id=case,scope="ANNUAL_ENERGY_ONLY",cohort=cohort,cost_basis=COST,dispatch_basis=DISPATCH,source_summary=mp,source_summary_sha256=mh,trajectory_sha256=m["energy_csv_sha256"])
        map_fields(r,h,{"panels":"pv_panels","battery_modules":"battery_modules","battery_power_dc_kw":"battery_power_dc_kw","inverter_kva":"inverter_kva","transformer_kva":"transformer_kva_assumed_or_evidenced"})
        map_fields(r,metrics,{k:k for k in ("demand_kwh","grid_import_kwh","grid_export_kwh","unmet_load_kwh","self_sufficiency_pct","battery_charge_dc_kwh","battery_discharge_dc_kwh")})
        map_fields(r,metrics,{"pv_available_dc_kwh":"available_pv_dc_kwh","pv_curtailed_dc_kwh":"curtailed_pv_dc_kwh","battery_efc_dc_output_basis":"approx_equivalent_full_discharge_cycles"})
        map_fields(r,cost,{"annual_equipment_usd":"annual_equipment_usd","annual_energy_equipment_usd":"annual_total_usd"})
        energy.append(r)
        a=dict(study="A",case_id=case,scope="ARCHIVED_ANNUAL_AC_REPLAY",cohort=cohort,acceptance_definition=A_ACCEPT,source_summary=sp,source_summary_sha256=sh,trajectory_sha256=s["ac_hourly_sha256"])
        map_fields(a,s,{k:k for k in ("pf","length_factor","q_ratio_daylight","hours","converged_hours","nonconverged_hours","voltage_below_095_hours","transformer_overload_hours","min_voltage_pu","max_transformer_loading_pct")})
        map_fields(a,s,{"ac_infeasible_hours":"AC_infeasible_hours","losses_kwh":"annual_or_sample_losses_kwh"})
        require(a["converged_hours"]+a["nonconverged_hours"]==8760,"A AC denominator")
        ac.append(a)
    return energy,ac

def b_records(root):
    receipt=checked_json(root,p.B4,p.PINNED[p.B4]);report=receipt["report"]
    require(report["status"]=="COMPLETE_B4_PILOT" and report["LP_optimal"]==18 and report["annual_AC_solves"]==0,"B4 coverage")
    plan={x["run_id"]:x for x in receipt["preflight"]["plan"]}
    require(len(plan)==18,"B plan identity")
    energy=[]
    with p.read_zip(p.digest_file(root,p.ANNUAL_B,"2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef")) as z:
        for x in report["dispatch_summary"]:
            name=x["run_id"];h=plan[name];member=name+"_hourly.csv"
            raw=z.read(member)
            require(p.sha(raw)==x["trajectory_sha256"]==report["output_hashes"][member] and len(p.records(raw))==8760 and x["status"]=="LP_OPTIMAL","B annual identity")
            r=dict(study="B",case_id=name,scope="ANNUAL_ENERGY_ONLY",cohort=h["members"],cost_basis=COST,dispatch_basis=DISPATCH,source_summary=p.B4,source_summary_sha256=p.PINNED[p.B4],trajectory_sha256=x["trajectory_sha256"])
            map_fields(r,h,{k:k for k in ("panels","battery_modules","battery_power_dc_kw","inverter_kva","transformer_kva")})
            map_fields(r,x,{k:k for k in ("demand_kwh","self_sufficiency_pct","annual_equipment_usd","annual_energy_equipment_usd")})
            map_fields(r,x,{"grid_import_kwh":"imports_kwh","pv_available_dc_kwh":"available_dc_kwh","pv_curtailed_dc_kwh":"curtailed_dc_kwh","battery_charge_dc_kwh":"charge_dc_kwh","battery_discharge_dc_kwh":"discharge_dc_kwh","battery_efc_internal_withdrawal_basis":"physical_window_efc"})
            energy.append(r)
    require(len(energy)==18 and len({x["case_id"] for x in energy})==18,"B annual run uniqueness")
    receipt=checked_json(root,p.B42,p.PINNED[p.B42]);report=receipt["report"]
    require(report["status"]=="COMPLETE_B42_SAMPLED_CONTROL" and report["logical_policy_points"]==2565 and report["new_annual_AC_solves"]==0,"B42 scope")
    with p.read_zip(p.digest_file(root,p.CONTROL_B,receipt["archive"]["sha256"])) as z:
        raw=z.read("control_summary.csv")
        require(p.sha(raw)==report["output_hashes"]["control_summary.csv"],"B42 summary member identity")
        archived=p.records(raw)
    keys=("topology","condition","placement","policy","q_ratio")
    metrics=("points","passes","electrical_passes","converged","controller_complete")
    def key(x):return tuple(x[k] for k in keys[:-1])+(float(x["q_ratio"]),)
    idx={key(x):x for x in archived}
    require(len(idx)==len(archived)==len(report["summary"])==60,"B42 unique group coverage")
    sampled=[]
    for x in report["summary"]:
        a=idx[key(x)]
        require(all(int(a[k])==x[k] for k in metrics),"B42 receipt/archive discrepancy")
        require(all(0<=x[k]<=x["points"] for k in metrics[1:]),"B42 denominator")
        sampled.append(dict(study="B",scope="SAMPLED_POLICY_ROWS_NOT_ANNUAL",acceptance_definition=B_ACCEPT,source_summary=p.B42,source_summary_sha256=p.PINNED[p.B42],**{k:x[k] for k in keys+metrics}))
    require(sum(x["points"] for x in sampled)==2565 and len({key(x) for x in sampled})==60,"B42 denominator/unique keys")
    return energy,sampled

def build(root):
    root=root.resolve()
    # Protect the original planner registry and source identities.
    p.digest_file(root,p.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    ae,ac=a_records(root);be,bc=b_records(root)
    require(len(ae)==len(ac)==3 and len(be)==18 and len(bc)==60,"Report coverage")
    return {"annual_energy_evidence.csv":(ENERGY_FIELDS,ae+be),"annual_ac_evidence.csv":(A_FIELDS,ac),"sampled_control_evidence.csv":(B_FIELDS,bc)}

def publish(root,out):
    root=root.resolve();out=out.resolve()
    require(out.is_relative_to(root/"remote-research") and out!=root/"remote-research" and not out.exists(),"Choose a fresh remote-research output directory")
    tables=build(root)
    require(not any(k in sys.modules for k in ("pypsa","pandapower","linopy")),"Scientific engine imported")
    out.mkdir(parents=True)
    counts={};hashes={}
    for name,(fields,rows) in tables.items():
        with (out/name).open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
        counts[name]=len(rows);hashes[name]=hashlib.sha256((out/name).read_bytes()).hexdigest()
    receipt=dict(status="PASS_ARCHIVED_REPORTING_ONLY",counts=counts,output_sha256=hashes,annual_ac_study_B=False,new_LP_solves=0,new_AC_solves=0,scientific_execution_authorized=False,limitations=["Source metrics copied without recomputation or annualization of sampled points.","A and B EFC definitions differ and occupy separate fields; blank means unavailable in the selected source summary, not zero.","B4 energy and B42 aggregated control samples are separate scopes, not a joined annual case-level AC conclusion.","No new plots or scientific comparisons; coverage restricted to signed source subsets."])
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("REPORTING_RECEIPT "+json.dumps(receipt,separators=(",",":")),flush=True)
    return receipt

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--out",type=Path,required=True);x=a.parse_args();publish(x.repo_root,x.out)
