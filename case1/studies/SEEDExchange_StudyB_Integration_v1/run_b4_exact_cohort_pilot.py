"""B4.0: exact-cohort fixed hardware dispatch and matched sampled AC; no investment sweep."""
from pathlib import Path
import argparse,base64,hashlib,io,json,math,sys,zipfile
import numpy as np
import pandas as pd
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged
from run_b3_load_only_pilot import HERE,ENGINE,ROOT_FACTOR,BASE,verify,tables,build_net
from run_b31_transformer_conductor_sensitivity import make_territory,read_archive,LAYOUTS,CONDS
A=HERE.parent/"ac_aware_redispatch_v1"
sys.path.insert(0,str(A))
from fixed_hardware import Hardware,solve_fixed,physical_soc_floor_usable_kwh
from validate_annual_ac import validate_trajectory
CAT=A/"outputs/campaign_reuse_index_v18_01"
PV=HERE/"inputs/pv_availability_2025.csv"
GUARDS={
 CAT/"all_distinct_equipment_candidates.csv":"70c433cd1620368945f94f070a671b837acc330f8ffe0cba2b06122885e35205",
 CAT/"archived_task_registry.csv":"c59f628bb1feec5f4856c374b42306f15c1a48776da2bb7584d78b20ee636d47",
 A/"fixed_hardware.py":"126ecaf3127814abde12ec287f280af3e653c1f22bfd096b9c39c6d48afeebd4",
 A/"validate_annual_ac.py":"03909ae1b9357d1db192cf895a12d4cf8116c4e22437dafee150eb2ed377a7f4",
 HERE.parent/"pypsa_joint_optimization_v1/model.py":"4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab",
 HERE.parent/"pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv":"6df9b26188aad2189a942689a904cd418ff87046a9764e71d7de7743ffb651c9",
 PV:"9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741",
}
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def guard(path,expected):
    b=path.read_bytes();lf=b.replace(b"\r\n",b"\n")
    check(expected in {sha(b),sha(lf),sha(lf.replace(b"\n",b"\r\n"))},"source hash "+str(path))
    return sha(b)
def write_json(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def clean(x):
    return {k:(None if pd.isna(v) else v.item() if isinstance(v,np.generic) else v) for k,v in x.items()}
def inputs(root,b1):
    verify(root)
    hashes={str(p.relative_to(root)):guard(p,h) for p,h in GUARDS.items()}
    rec=json.loads((HERE/"B1_RUN_3124217129_RECEIPT.json").read_text(encoding="utf-8"))
    g=tables(b1,rec);r3,arch=read_archive()
    r31=json.loads((HERE/"B31_RUN_3127147250_RECEIPT.json").read_text(encoding="utf-8"))
    ap=HERE/"outputs/b31_2026-11-28/B31_NUMERICAL_TABLES.zip"
    check(sha(ap.read_bytes())==r31["archive"]["sha256"],"B31 archive")
    with zipfile.ZipFile(ap) as z:
        check(json.loads(z.read("manifest.json"))==r31["report"],"B31 receipt")
        name="site_summary.csv";b=z.read(name);check(sha(b)==r31["report"]["output_hashes"][name],"B31 site hash")
        ss=pd.read_csv(io.BytesIO(b))
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    idx=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
    x=pd.DataFrame({r.house:raw[r.profile_column].to_numpy(float) for r in m.itertuples()},index=idx)
    pv=pd.read_csv(PV);pvt=pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns")
    check(idx.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and idx.equals(pvt),"clock parity")
    y=pd.Series(pv.pv_dc_kw_per_kwp.to_numpy(float),index=idx)
    check(x.shape==(8760,35) and np.isfinite(x).all().all() and (x>=0).all().all() and np.allclose(x.sum(),1898,atol=1e-7,rtol=0),"demand")
    check(np.isfinite(y).all() and y.between(0,1).all() and abs(y.sum()-1214.311343047495)<1e-7,"PV")
    cat=pd.read_csv(CAT/"all_distinct_equipment_candidates.csv")
    reg=pd.read_csv(CAT/"archived_task_registry.csv",low_memory=False)
    check(len(cat)==6339 and cat.equipment_id.is_unique and len(reg)==6840 and reg.task_key.is_unique,"catalogue")
    check(len(cat[cat.assumed_transformer_kva.eq(5)])==1255 and len(cat[cat.assumed_transformer_kva.eq(10)])==1271,"rating counts")
    cat=cat.merge(reg[["task_key","equipment_id","status","export_policy","transformer_loading_screen_pu","kva","panels_equivalent","battery_modules_equivalent","battery_power_dc_kw","inverter_ac_kva_assumed_unity_pf"]],left_on=["representative_task_key","equipment_id"],right_on=["task_key","equipment_id"],validate="one_to_one",suffixes=("","_source"))
    check(len(cat)==6339,"registry identity")
    cat=cat[cat.assumed_transformer_kva.isin([5.,10.])&cat.manufacturer_current_proxy_pass&cat.status.eq("OPTIMAL_ENERGY_SCREEN_ONLY_NO_AC_FEEDER")&cat.export_policy.eq("zero")&cat.inverter_kva.gt(0)&cat.pv_panels.gt(0)&cat.battery_modules.gt(0)].copy()
    check(np.allclose(cat.pv_panels,cat.panels_equivalent,atol=1e-5,rtol=0) and np.allclose(cat.battery_modules,cat.battery_modules_equivalent,atol=1e-5,rtol=0) and np.allclose(cat.battery_power_dc_kw,cat.battery_power_dc_kw_source,atol=1e-5,rtol=0) and np.allclose(cat.inverter_kva,cat.inverter_ac_kva_assumed_unity_pf,atol=1e-5,rtol=0),"source hardware")
    from fixed_hardware import load_existing_pypsa_model
    model=load_existing_pypsa_model(root)
    cat=cat[cat.inverter_kva.isin(model.INVERTER_CHOICES_KVA)&(cat.battery_power_dc_kw<=cat.battery_modules*2.24+1e-6)&(cat.battery_power_dc_kw<=cat.inverter_kva.map(model.INVERTER_BATTERY_PORT_KW)+1e-6)&(cat.pv_panels*model.PANEL_KW<=1.5*cat.inverter_kva+1e-6)]
    check(not cat.empty,"empty eligible pool")
    sites=arch["b3/selected_sites.csv"];hours=arch["b3/matched_critical_hours.csv"]
    plan=[]
    for n in (5,10,15):
        site=sites[(sites.house_count==n)&sites.reasons.str.contains("MEDIAN_CABLE_SAVING")].sort_values("site_id")
        check(len(site)==1,"median site "+str(n));site=site.iloc[0]
        members=sorted(g["group_roster"].loc[g["group_roster"].group_id.eq(site.group_id),"house_id"])
        check(len(members)==n and len(ss[ss.site_id.eq(site.site_id)])==32,"site identity")
        pool=cat[cat.case.eq(f"{n}_homes")].copy()
        pool=pool.sort_values(["historical_min_annual_total_usd","equipment_id"]).drop_duplicates(["pv_panels","battery_modules","battery_power_dc_kw","inverter_kva"])
        check(len(pool)>=3,"hardware pool")
        mc=pool.iloc[0]
        hi=pool[pool.equipment_id.ne(mc.equipment_id)].sort_values(["historical_max_self_sufficiency_pct","historical_min_annual_total_usd","equipment_id"],ascending=[False,True,True]).iloc[0]
        alt=pool[(~pool.equipment_id.isin([mc.equipment_id,hi.equipment_id]))&pool.battery_modules.ne(mc.battery_modules)].copy()
        check(len(alt)>0,"battery contrast")
        alt["panel_delta"]=(alt.pv_panels-mc.pv_panels).abs();alt["inv_delta"]=(alt.inverter_kva-mc.inverter_kva).abs()
        alt=alt.sort_values(["panel_delta","inv_delta","historical_min_annual_total_usd","equipment_id"]).iloc[0]
        for label,row in [("MIN_HIST_COST_PVBESS",mc),("HIGH_HIST_SS_PVBESS",hi),("BATTERY_ALTERNATIVE",alt)]:
            for rating in (5.,10.):
                plan.append(dict(run_id=f"N{n}_{label}_{int(rating)}kVA",site_id=site.site_id,group_id=site.group_id,house_count=n,members=";".join(members),role=label,equipment_id=row.equipment_id,task_key=row.representative_task_key,source_rating_kva=float(row.assumed_transformer_kva),transformer_kva=rating,panels=int(row.pv_panels),battery_modules=int(row.battery_modules),battery_power_dc_kw=float(row.battery_power_dc_kw),inverter_kva=float(row.inverter_kva),loading_pu=float(row.transformer_loading_screen_pu),historical_cost_usd=float(row.historical_min_annual_total_usd),historical_ss_pct=float(row.historical_max_self_sufficiency_pct),equipment_annual_usd=float(row.historical_equipment_annual_usd),eligible_unique_pool=len(pool)))
    check(len(plan)==18,"plan size")
    return hashes,g,arch,ss,x,y,pd.DataFrame(plan),model
def ac(net,meta,values,pf,p):
    for h,i in meta["loads"].items():
        v=float(values[h])*ROOT_FACTOR/1000;net.load.at[i,"p_mw"]=v;net.load.at[i,"q_mvar"]=v*math.tan(math.acos(pf))
    net.sgen.at[meta["inv"],"p_mw"]=p*ROOT_FACTOR/1000;net.sgen.at[meta["inv"],"q_mvar"]=0.
    try:pp.runpp(net,algorithm="bfsw",init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8)
    except LoadflowNotConverged:return dict(converged=False,screen_pass=False,reason="NONCONVERGED")
    v=net.res_bus.loc[[meta["buses"]["HOUSE_"+h] for h in meta["loads"]],"vm_pu"].astype(float)
    tr=float(net.res_trafo.at[meta["trafo"],"loading_percent"]);li=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max())
    pcc=float(net.res_ext_grid.p_mw.sum())*1000/ROOT_FACTOR
    qcc=float(net.res_ext_grid.q_mvar.sum())*1000/ROOT_FACTOR
    loss=float(net.res_line.pl_mw.sum()+net.res_trafo.pl_mw.sum())*1000/ROOT_FACTOR
    res=pcc-float(sum(values[h] for h in meta["loads"]))+p-loss
    check(np.isfinite([*v,tr,li,pcc,qcc,loss,res]).all() and abs(res)<.002,"AC balance")
    low=float(v.min());high=float(v.max());ok=low>=.95-1e-8 and high<=1.05+1e-8 and tr<=100+1e-6 and li<=100+1e-6 and pcc>=-1e-6
    return dict(converged=True,screen_pass=ok,reason="PASS" if ok else "LIMIT_VIOLATION",min_voltage_pu=low,max_voltage_pu=high,trafo_loading_pct=tr,line_loading_pct=li,pcc_p_kw=pcc,pcc_q_kvar=qcc,loss_kw=loss,balance_residual_kw=res)
def main():
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--preflight-only",action="store_true");a.add_argument("--plan",type=Path);z=a.parse_args()
    root=z.repo_root.resolve();hashes,g,arch,ss,x,y,plan,model=inputs(root,z.b1)
    if z.plan:check(plan.to_csv(index=False).replace("\r\n","\n")==z.plan.read_text(encoding="utf-8"),"preflight plan drift")
    z.out.mkdir(parents=True,exist_ok=False);plan.to_csv(z.out/"plan.csv",index=False)
    if z.preflight_only:
        print("B4_PREFLIGHT_JSON "+json.dumps(dict(status="PASS_SOURCE_AND_PLAN",planned_LP=18,sites=plan.site_id.nunique(),source_hashes=hashes,plan=plan.to_dict("records")),allow_nan=False),flush=True);return
    rows=[];acrows=[];hrows=[];attempts=0
    for r in plan.itertuples():
        h=r.members.split(";");d=x[h].sum(axis=1);check(abs(d.sum()-1898*r.house_count)<1e-7,"exact cohort")
        hw=Hardware(r.panels,r.battery_modules,r.battery_power_dc_kw,r.inverter_kva,r.transformer_kva,r.loading_pu,.98,"zero",r.equipment_annual_usd,r.historical_cost_usd)
        attempts+=1
        try:t,s=solve_fixed(root,hw,d,y,min_physical_soc=.20)
        except RuntimeError as e:
            if "Fixed hardware P corridor solve:" not in str(e) or "infeasible" not in str(e).lower():raise
            rows.append(dict(run_id=r.run_id,status="LP_INFEASIBLE",reason=str(e)));print("B4_CASE_JSON "+json.dumps(rows[-1]),flush=True);continue
        t.index.name="timestamp_lst";validate_trajectory(t.reset_index(),d,hw,.20,r.run_id)
        check(np.allclose(t.pv_dc_available_kw,r.panels*model.PANEL_KW*y,atol=1e-5,rtol=0),"PV capacity")
        dc=t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV
        check(dc.abs().max()<1e-4 and t.battery_charge_dc_kw.max()<=hw.battery_power_dc_kw+1e-5 and (t.battery_discharge_dc_kw/model.ETA_BAT).max()<=hw.battery_power_dc_kw+1e-5,"DC/port limits")
        path=z.out/(r.run_id+"_hourly.csv");t.to_csv(path,index=True,float_format="%.10f")
        validate_trajectory(pd.read_csv(path),d,hw,.20,r.run_id+" stored")
        summary=dict(run_id=r.run_id,status="LP_OPTIMAL",demand_kwh=float(d.sum()),imports_kwh=float(t.grid_import_kw.sum()),self_sufficiency_pct=float(s["self_sufficiency_of_demand_pct"]),annual_equipment_usd=float(s["annual_equipment_usd"]),annual_energy_equipment_usd=float(s["annual_total_usd"]),curtailed_dc_kwh=float(t.curtailed_pv_dc_kw.sum()),available_dc_kwh=float(t.pv_dc_available_kw.sum()),charge_dc_kwh=float(t.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(t.battery_discharge_dc_kw.sum()),physical_window_efc=float(t.battery_discharge_dc_kw.sum()/model.ETA_BAT/(4.096*r.battery_modules)),min_physical_soc=float((t.battery_soc_usable_kwh.min()+r.battery_modules*(5.12-4.325))/(r.battery_modules*5.12)),max_physical_soc=float((t.battery_soc_usable_kwh.max()+r.battery_modules*(5.12-4.325))/(r.battery_modules*5.12)),max_dc_residual_kw=float(dc.abs().max()),trajectory_sha256=sha(path.read_bytes()))
        rows.append(summary);print("B4_CASE_JSON "+json.dumps(summary,allow_nan=False),flush=True)
        oldh=arch["b3/matched_critical_hours.csv"];hours={int(i):{"B3_CRITICAL"} for i in oldh.loc[oldh.site_id.eq(r.site_id),"hour_index"]}
        for col,mode in [("grid_import_kw","max"),("inverter_ac_kw","max"),("battery_soc_usable_kwh","min"),("curtailed_pv_dc_kw","max"),("pv_dc_available_kw","max"),("battery_discharge_dc_kw","max"),("battery_charge_dc_kw","max"),("demand_kw","min")]:
            vals=t[col].to_numpy();i=int(np.argmax(vals) if mode=="max" else np.argmin(vals));hours.setdefault(i,set()).add(col+"_"+mode)
        for i,reason in sorted(hours.items()):hrows.append(dict(run_id=r.run_id,hour_index=i,timestamp=str(t.index[i]),reasons=";".join(sorted(reason))))
        cases=g["network_cases"];cases=cases[cases.site_id.eq(r.site_id)];check(len(cases)==2,"paired cases")
        for case in cases.itertuples():
            no=g["network_nodes"];no=no[no.case_id.eq(case.case_id)];en=g["network_branches"];en=en[en.case_id.eq(case.case_id)]
            for cond,pf,factor in CONDS:
                for layout in LAYOUTS:
                    if case.topology=="STAR" and layout=="SHARED_AAC10_LEAF_AAC4":continue
                    terr,lengths,_=make_territory(no,en,factor,layout,r.transformer_kva);net,meta=build_net(terr,"head")
                    check(set(meta["loads"])==set(h) and not meta["fallback_conductors"],"AC mapping")
                    for i in sorted(hours):
                        p=float(t.inverter_ac_kw.iloc[i]);ans=ac(net,meta,x.iloc[i],pf,p)
                        acrows.append(dict(run_id=r.run_id,site_id=r.site_id,case_id=case.case_id,topology=case.topology,condition=cond,pf=pf,route_factor=factor,layout=layout,transformer_kva=r.transformer_kva,hour_index=i,timestamp=str(t.index[i]),gross_kw=float(d.iloc[i]),inverter_p_kw=p,inverter_q_kvar=0.,**ans))
        pd.DataFrame(rows).to_csv(z.out/"dispatch_summary.csv",index=False);pd.DataFrame(acrows).to_csv(z.out/"sampled_ac.csv",index=False);pd.DataFrame(hrows).to_csv(z.out/"sampled_hours.csv",index=False)
    check(attempts==18 and len(rows)==18,"attempt coverage")
    pd.DataFrame(rows).to_csv(z.out/"dispatch_summary.csv",index=False);pd.DataFrame(acrows).to_csv(z.out/"sampled_ac.csv",index=False);pd.DataFrame(hrows).to_csv(z.out/"sampled_hours.csv",index=False)
    acdf=pd.DataFrame(acrows);check(not acdf.empty and not acdf.duplicated(["run_id","topology","condition","layout","hour_index"]).any(),"AC key")
    check(acdf.groupby(["run_id","hour_index"]).size().eq(14).all(),"sample matrix")
    report=dict(status="COMPLETE_B4_PILOT",source_hashes=hashes,LP_attempts=attempts,LP_optimal=sum(r["status"]=="LP_OPTIMAL" for r in rows),sampled_AC_solves=len(acdf),annual_AC_solves=0,passed=int(acdf.screen_pass.sum()),converged=int(acdf.converged.sum()),dispatch_summary=rows,output_hashes={p.name:sha(p.read_bytes()) for p in z.out.glob("*.csv")})
    write_json(z.out/"manifest.json",report);print("B4_REPORT_JSON "+json.dumps(report,allow_nan=False),flush=True)
    # Compact summary/sample archive; full trajectories retained as CI artifacts.
    with zipfile.ZipFile(z.out/"B4_COMPACT.zip","w",compression=zipfile.ZIP_DEFLATED) as zz:
        for name in ["plan.csv","dispatch_summary.csv","sampled_ac.csv","sampled_hours.csv","manifest.json"]:zz.write(z.out/name,name)
    b=(z.out/"B4_COMPACT.zip").read_bytes();print("B4_ARCHIVE_JSON "+json.dumps(dict(size=len(b),sha256=sha(b))),flush=True)
    if len(b)<=2200000:
        data=base64.b64encode(b).decode();n=(len(data)+3999)//4000
        for i in range(n):print(f"B4_SOURCE_BYTES|{i}|{n}|"+data[i*4000:(i+1)*4000],flush=True)
if __name__=="__main__":main()
