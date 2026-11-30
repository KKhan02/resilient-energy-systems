"""Frozen production adapter: authenticated archived operating points only.

Plan-only is default; explicit bounded regression opt-in never authorizes science.
No new investment, dispatch, annual AC, or Study C routes.
"""
import argparse, io, json
from pathlib import Path
from unittest.mock import patch
from . import production_plan_v1 as planner

def require(ok,msg):
    if not ok: raise ValueError(msg)

def checked_plan(root,request):
    planner.digest_file(root,planner.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    return planner.plan(root,request)

def compare(new,old,keys):
    import pandas as pd
    import numpy as np
    require(set(keys)<=set(new) and set(keys)<=set(old),"Missing signed field")
    delta=0.
    for k in keys:
        x,y=new[k],old[k]
        if k in ("timestamp","timestamp_lst"):
            require(pd.Timestamp(x)==pd.Timestamp(y),"Clock mismatch");continue
        if k=="error" and x=="" and pd.isna(y):continue
        if pd.isna(x) or pd.isna(y):
            require(pd.isna(x) and pd.isna(y),"Missing mismatch "+k);continue
        if isinstance(x,(str,bool,np.bool_)):
            require(x==y,"Status mismatch "+k);continue
        d=abs(float(x)-float(y))
        require(np.isfinite(d) and d<=1e-7,"Signed mismatch "+k+" "+str(d))
        delta=max(delta,d)
    return delta

def prepare_a(root,plan,energy):
    import pandas as pd
    from case1.core.energy_interface import load_checked
    ev=plan["evidence"];s=ev["source"];cfg=ev["network"]
    manifest=planner.read_json(root,planner.STUDY_A+"input_manifest_v6_2.json")
    sm=planner.read_json(root,s["ac_summary"],planner.A_SUMMARY_HASHES[ev["case_id"]])
    em=planner.read_json(root,s["energy_manifest"],sm["energy_manifest_sha256"])
    energy.a.repo_modules(root)
    portfolio=load_checked("study_a_pvbess",root/"case1/studies/SEEDExchange_StudyA_PVBESS_v1/study_a_pvbess.py")
    from run_epm_validation import build_net
    src=root/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    _,_,mapping,profiles,groups,_=energy.a.validated_sources(root,src)
    require(mapping==manifest["mapping"] and groups==manifest["groups"],"A cohort mapping")
    ids,loads=portfolio.source_trace(manifest,mapping,profiles,ev["assignment"],ev["transformer"])
    require(ids==ev["members"],"A exact members")
    pv,pv_source=portfolio.solar_per_unit(root,loads.index)
    planner.digest_file(root,pv_source.relative_to(root).as_posix(),em["original_pv_source_sha256"])
    e=pd.read_csv(io.BytesIO(planner.digest_file(root,s["energy_csv"],s["energy_sha256"])),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
    a=pd.read_csv(io.BytesIO(planner.digest_file(root,s["ac_csv"],s["ac_sha256"])),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
    require(a.index.equals(e.index) and a.index.equals(loads.index) and a.status.eq("CONVERGED").all(),"A archived clock/convergence")
    day=e.pv_dc_available_kw.gt(1e-9);night=~day
    chosen=sorted({a.min_v_pu.idxmin(),a.max_trafo_pct.idxmax(),e.inverter_ac_kw.idxmax(),a.loc[day,"q_selected_kvar"].abs().idxmax(),e.loc[night,"demand_kw"].idxmax(),a.index[0]})
    allowed={int(e.index.get_loc(ts)) for ts in chosen}
    hours=plan["request"]["hour_indices"]
    require(set(hours)<=allowed,"A point outside integrated qualification")
    x=em["hardware"];m=em["source_model_summary"]
    h=energy.fixed_module.Hardware(int(x["pv_panels"]),int(x["battery_modules"]),float(x["battery_power_dc_kw"]),float(x["inverter_kva"]),float(x["transformer_kva_assumed_or_evidenced"]),float(m["transformer_loading_screen_pu"]),float(em["assumptions"]["PF_dispatch_screen"]),"zero",float(m["annual_equipment_usd"]),float(m["annual_total_usd"]))
    terr=energy.a.new_territory(root,ev["assignment"],ev["transformer"],ids,cfg["length_factor"])
    net,meta=build_net(terr,"head")
    return h,loads,pv,e,net,meta,terr,a

def prepare_b(root,plan,energy,b1):
    import pandas as pd
    from case1.core.energy_interface import load_checked
    require(b1 is not None,"B requires reconstructed B1 evidence directory")
    ev=plan["evidence"];s=ev["source"];cfg=ev["network"];req=plan["request"]
    energy.a.repo_modules(root)
    b=load_checked("run_b42_control",root/planner.STUDY_B/"run_b42_control.py")
    from qualify_and_plot_b4 import load
    g,_,hw,profiles,clock,pvy,r4,_=b.inputs(root,b1)
    profiles.index=clock;pv=pd.Series(pvy,index=clock)
    receipt=planner.read_json(root,planner.B42,planner.PINNED[planner.B42])
    d=load(root/s["control_archive"],s["control_archive_sha256"],receipt["report"],exclude=("q_probes.csv",))
    pl=d["plan.csv"].copy();pl["day"]=pl.pv_dc_available_kw.gt(1e-6)
    picked=pl.sort_values(list(b.KEY)).groupby(["house_count","topology","condition","day"],sort=True).head(1)
    require(len(picked)==24,"B integrated qualification subset")
    sc=req["scenario"]
    rows=picked[(picked.run_id==sc["run_id"])&(picked.case_id==sc["case_id"])&(picked.condition==sc["condition"])&(picked.layout==sc["layout"])&(picked.transformer_kva==sc["transformer_kva"])]
    require(set(req["hour_indices"])<=set(rows.hour_index),"B point outside integrated qualification")
    pr=hw.loc[ev["run_id"]]
    require(pr.members.split(";")==ev["members"],"B exact members")
    h=energy.fixed_module.Hardware(int(pr.panels),int(pr.battery_modules),float(pr.battery_power_dc_kw),float(pr.inverter_kva),float(pr.transformer_kva),float(pr.loading_pu),.98,"zero",float(pr.equipment_annual_usd),float(pr.historical_cost_usd))
    with planner.read_zip(planner.digest_file(root,s["annual_archive"],"2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef")) as z:
        raw=z.read(s["annual_member"])
    require(planner.sha(raw)==s["annual_member_sha256"],"B member identity")
    e=pd.read_csv(io.BytesIO(raw))
    nodes=g["network_nodes"];nodes=nodes[nodes.case_id.eq(sc["case_id"])]
    edges=g["network_branches"];edges=edges[edges.case_id.eq(sc["case_id"])]
    terr,_,_=b.make_territory(nodes,edges,cfg["length_factor"],sc["layout"],sc["transformer_kva"])
    net,meta=b.net_for(terr,nodes,sc["placement"])
    signed=d["control_points.csv"].set_index(list(b.KEY)+["placement","policy","q_ratio"])
    keymap={int(r.hour_index):tuple(getattr(r,k) for k in b.KEY) for r in rows.itertuples()}
    return h,profiles[ev["members"]],pv,e,net,meta,terr,signed,keymap

def execute(root,request,*,bounded_regression=False,b1=None):
    root=Path(root).resolve()
    p=checked_plan(root,request)
    if not bounded_regression:return p,None
    import pandas as pd
    from case1.core.energy_interface import EnergyModel
    from case1.workflows.integrated_replay import replay
    energy=EnergyModel(root);cfg=p["evidence"]["network"];policy=request["ac_policy"]
    if request["study"]=="A":
        h,loads,pv,e,net,meta,terr,signed=prepare_a(root,p,energy)
    else:
        h,loads,pv,e,net,meta,terr,signed,keymap=prepare_b(root,p,energy,b1)
    with patch.object(energy,"fixed",side_effect=AssertionError("No LP")),patch.object(energy,"investment",side_effect=AssertionError("No investment")),patch.object(energy,"causal",side_effect=AssertionError("No new causal dispatch")):
        result=replay(energy,h,loads,pv,net,meta,request["hour_indices"],policy=policy,pf=cfg["pf"],trajectory=e,territory=terr,q_ratio=cfg.get("q_ratio",.25),q_grid=9)
    require(result.energy_origin=="CALLER_AUTHENTICATED_ANNUAL_INPUT" and not result.annual_ac_qualified and len(result.points)==p["expected_policy_rows"],"Replay coverage")
    delta=0.
    for row in result.points.to_dict("records"):
        i=int(row["hour_index"]);ts=loads.index[i]
        require(pd.Timestamp(row["timestamp"])==ts,"Result clock")
        if request["study"]=="A":
            old=signed.loc[ts].to_dict();old["timestamp_lst"]=str(ts)
            keys=set(row)-{"hour_index","timestamp","gross_kw","inverter_p_kw","pv_dc_available_kw"}
            require(row["status"]=="CONVERGED","A convergence")
            if row["pv_dc_available_kw"]<=1e-9:require(row["q_selected_kvar"]==0 and row["night_reactive_disabled"],"Night Q")
        else:
            pol=row.get("policy","Q0");ratio=row.get("q_ratio",0.)
            old=signed.loc[(*keymap[i],cfg["placement"],pol,ratio)].to_dict()
            keys=set(row)-{"hour_index","policy","q_ratio"}
        delta=max(delta,compare(row,old,keys))
    require(not planner.safe_path(root,request["output_directory"]).exists(),"Science output must remain absent")
    receipt=dict(status="PASS_BOUNDED_REGRESSION",plan=p,policy_rows=len(result.points),max_signed_delta=delta,new_LP_solves=0,new_annual_AC_solves=0,annual_ac_qualified=False,scientific_execution_authorized=False,energy_source_hashes=energy.source_hashes)
    return receipt,result.points

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--repo-root",type=Path,default=Path("."))
    a.add_argument("--request",type=Path,required=True)
    x=a.parse_args()
    print(json.dumps(checked_plan(x.repo_root.resolve(),json.loads(x.request.read_text(encoding="utf-8"))),indent=2,allow_nan=False))
if __name__=="__main__":main()
