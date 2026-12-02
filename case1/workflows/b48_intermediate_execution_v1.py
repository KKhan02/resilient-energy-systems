"""B48: fixed historical hardware on new exact cohorts, matched sampled Q0 AC."""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_annual_q0_qualification_v1 as q
from case1.core import ac_point as ac
from run_b48_intermediate_preflight import preflight_inputs,Hardware,solve_fixed,validate_trajectory,PV
from fixed_hardware import load_existing_pypsa_model
ROOT=q.ROOT
SHA="8949e6bd657c115eaa3e89ccc2b7c3394cc8397ff35f909aea727a24faee1241"
COUNTS=(6,7,8,9,11,12,13,14)
check=q.check
sha=q.sha

def archive_new(dest,files,label):
    check(not dest.exists(),"Fresh archive")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in files:z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"CRC")
    raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii")
    check(len(s)<=2200000,"Transport cap; artifact retained")
    print("B48_ARCHIVE",label,sha(raw),len(raw),flush=True)
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,c in enumerate(chunks):print("B48_CHUNK",label,f"{i+1}/{len(chunks)}",c,flush=True)

def run(b1,out,n):
    check(n in COUNTS and out.is_relative_to(ROOT/"remote-research") and not out.exists(),"Fresh output")
    q.planner.digest_file(ROOT,q.planner.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    registry=q.planner.verify_registry(ROOT)
    for path,h in q.planner.PINNED.items():q.planner.digest_file(ROOT,path,h)
    source=q.STUDY/"outputs/b48_preflight_2026-12-02/B48_PREFLIGHT.zip"
    check(sha(source.read_bytes())==SHA,"Signed preflight archive")
    with zipfile.ZipFile(source) as z:
        check(z.testzip() is None,"Preflight CRC")
        rec=json.loads(z.read("receipt.json"))
        for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"Preflight member "+k)
        signed_plan=pd.read_csv(io.BytesIO(z.read("plan.csv")))
        signed_geometry=pd.read_csv(io.BytesIO(z.read("geometry.csv")))
    check(rec["status"]=="B48_GEOMETRY_HARDWARE_PREFLIGHT_ONLY" and rec["distinct_physical_dispatch_groups"]==18,"Preflight scope")
    hashes,plan,geometry=preflight_inputs(ROOT,b1)
    pd.testing.assert_frame_equal(signed_plan,pd.read_csv(io.StringIO(plan.to_csv(index=False))),check_dtype=False,rtol=0,atol=1e-10)
    pd.testing.assert_frame_equal(signed_geometry,pd.read_csv(io.StringIO(geometry.to_csv(index=False))),check_dtype=False,rtol=0,atol=1e-10)
    check(len(plan)==18 and plan.physical_dispatch_group.nunique()==18,"Distinct candidates")
    plan=plan[plan.house_count.eq(n)]
    check(len(plan)==(4 if n==8 else 2),"Batch plan coverage")
    g=q.tables(b1,q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1]))
    _,arch=q.read_archive()
    raw=pd.read_csv(ROOT/(q.BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(ROOT/(q.BASE+"fixed_house_to_profile_map.csv"))
    clock=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
    profiles=pd.DataFrame({r.house:raw[r.profile_column].to_numpy(float) for r in m.itertuples()},index=clock)
    pv=pd.read_csv(PV)
    check(clock.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and clock.equals(pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns")),"Clock")
    y=pd.Series(pv.pv_dc_kw_per_kwp.to_numpy(float),index=clock)
    model=load_existing_pypsa_model(ROOT)
    out.mkdir(parents=True)
    result=[];allpoints=[];allhours=[];attempts=0
    for r in plan.itertuples(index=False):
        members=r.members.split(";");x=profiles[members];d=x.sum(axis=1)
        check(len(members)==n and abs(float(d.sum())-1898*n)<1e-7,"Exact demand")
        hw=Hardware(r.panels,r.battery_modules,r.battery_power_dc_kw,r.inverter_kva,r.transformer_kva,r.loading_pu,.98,"zero",r.equipment_annual_usd,r.historical_cost_usd)
        attempts+=1
        try:t,s=solve_fixed(ROOT,hw,d,y,min_physical_soc=.20)
        except RuntimeError as e:
            if "Fixed hardware P corridor solve:" not in str(e) or "infeasible" not in str(e).lower():raise
            result.append(dict(run_id=r.run_id,status="LP_INFEASIBLE",reason=str(e)));continue
        t.index.name="timestamp_lst";validate_trajectory(t.reset_index(),d,hw,.20,r.run_id)
        check(np.allclose(t.pv_dc_available_kw,r.panels*model.PANEL_KW*y,atol=1e-5,rtol=0),"PV")
        dc=t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV
        check(dc.abs().max()<1e-4 and t.battery_charge_dc_kw.max()<=hw.battery_power_dc_kw+1e-5 and (t.battery_discharge_dc_kw/model.ETA_BAT).max()<=hw.battery_power_dc_kw+1e-5,"DC/port limits")
        path=out/(r.run_id+"_hourly.csv");t.to_csv(path,index=True,float_format="%.10f")
        validate_trajectory(pd.read_csv(path),d,hw,.20,r.run_id+" stored")
        summary=dict(run_id=r.run_id,status="LP_OPTIMAL",demand_kwh=float(d.sum()),imports_kwh=float(t.grid_import_kw.sum()),self_sufficiency_pct=float(s["self_sufficiency_of_demand_pct"]),annual_equipment_usd=float(s["annual_equipment_usd"]),annual_energy_equipment_usd=float(s["annual_total_usd"]),curtailed_dc_kwh=float(t.curtailed_pv_dc_kw.sum()),available_dc_kwh=float(t.pv_dc_available_kw.sum()),charge_dc_kwh=float(t.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(t.battery_discharge_dc_kw.sum()),physical_window_efc=float(t.battery_discharge_dc_kw.sum()/model.ETA_BAT/(4.096*r.battery_modules)),min_physical_soc=float((t.battery_soc_usable_kwh.min()+r.battery_modules*(5.12-4.325))/(r.battery_modules*5.12)),max_physical_soc=float((t.battery_soc_usable_kwh.max()+r.battery_modules*(5.12-4.325))/(r.battery_modules*5.12)),max_dc_residual_kw=float(dc.abs().max()),trajectory_sha256=sha(path.read_bytes()))
        result.append(summary)
        oldh=arch["b3/matched_critical_hours.csv"];hours={int(i):{"B3_CRITICAL"} for i in oldh.loc[oldh.site_id.eq(r.site_id),"hour_index"]}
        for col,mode in [("grid_import_kw","max"),("inverter_ac_kw","max"),("battery_soc_usable_kwh","min"),("curtailed_pv_dc_kw","max"),("pv_dc_available_kw","max"),("battery_discharge_dc_kw","max"),("battery_charge_dc_kw","max"),("demand_kw","min")]:
            vals=t[col].to_numpy();i=int(np.argmax(vals) if mode=="max" else np.argmin(vals));hours.setdefault(i,set()).add(col+"_"+mode)
        check(len(hours)<=40,"Sample bound")
        hrows=[dict(run_id=r.run_id,hour_index=i,timestamp=str(t.index[i]),reasons=";".join(sorted(reason))) for i,reason in sorted(hours.items())]
        points=[]
        cases=g["network_cases"];cases=cases[cases.site_id.eq(r.site_id)]
        check(len(cases)==2 and set(cases.topology)=={"STAR","MST"},"Matched topologies")
        for c in cases.itertuples():
            no=g["network_nodes"];no=no[no.case_id.eq(c.case_id)]
            en=g["network_branches"];en=en[en.case_id.eq(c.case_id)]
            for cond,pf,factor in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
                terr,lengths,_=q.make_territory(no,en,factor,"UNIFORM_AAC10",r.transformer_kva)
                net,meta=q.net_for(terr,no,"head");check(set(meta["loads"])==set(members),"Exact mapping")
                for i in sorted(hours):
                    p=float(t.inverter_ac_kw.iloc[i])
                    check(p>=-1e-8 and p<=min(float(r.inverter_kva),float(d.iloc[i]))+1e-6,"P bound")
                    ans=ac.legacy_b(ac.solve_point(net,meta,x.iloc[i],pf,max(0.,p),0.,exact_cohort=True),ac.B42,0.)
                    points.append(dict(run_id=r.run_id,site_id=r.site_id,case_id=c.case_id,topology=c.topology,condition=cond,pf=pf,route_factor=factor,layout="UNIFORM_AAC10",transformer_kva=r.transformer_kva,hour_index=i,timestamp=str(t.index[i]),gross_kw=float(d.iloc[i]),inverter_p_kw=p,**ans))
        pts=pd.DataFrame(points);check(len(pts)==4*len(hours) and not pts.duplicated(["topology","condition","hour_index"]).any(),"Sample matrix")
        allpoints.extend(points);allhours.extend(hrows)
        pointfile=out/(r.run_id+"_sampled_ac.csv");hourfile=out/(r.run_id+"_sampled_hours.csv")
        pts.to_csv(pointfile,index=False);pd.DataFrame(hrows).to_csv(hourfile,index=False)
        receipt=dict(status="B48_FIXED_DISPATCH_AND_SAMPLED_AC_ONLY",run_id=r.run_id,preflight_sha256=SHA,core_sha256=registry["core_sources"]["case1/core/ac_point.py"],configuration=r._asdict(),summary=summary,sampled_AC_solves=len(pts),converged=int(pts.converged.sum()),passed=int(pts.all_lv_pass.sum()),output_sha256={f.name:sha(f.read_bytes()) for f in (path,pointfile,hourfile)})
        rf=out/(r.run_id+"_receipt.json");rf.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        print("B48_CASE_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)
        archive_new(out/(r.run_id+".zip"),[path,pointfile,hourfile,rf],r.run_id)
    check(attempts==len(plan)==len(result),"Attempt coverage")
    report=dict(status="B48_BATCH_COMPLETE",house_count=n,LP_attempts=attempts,LP_optimal=sum(r["status"]=="LP_OPTIMAL" for r in result),sampled_AC_solves=len(allpoints),annual_AC_solves=0,results=result,preflight_sha256=SHA,interpretation="Historical hardware candidates and exact new cohorts; selected-hour Q0 AC screening, not annual AC feasibility or investment optimization.")
    (out/"batch_receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B48_BATCH_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--houses",type=int,choices=COUNTS,required=True);z=a.parse_args();run(z.b1.resolve(),z.out.resolve(),z.houses)
