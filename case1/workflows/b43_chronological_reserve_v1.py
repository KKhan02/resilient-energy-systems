"""B43 targeted chronological correction of the two isolated annual failures.
Original fixed equipment/energy model, new full-year AC only for the revised schedule.
"""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.core import ac_point as ac
from case1.core.energy_interface import EnergyModel
from run_b4_exact_cohort_pilot import GUARDS,guard,PV

ROOT=d.ROOT
q=d.q
check=d.check
sha=d.sha
TARGETS={"B43_Q0_14":(6860,0.88864012606,4.4432006303,17),
         "B43_Q0_24":(7940,2.19615517772,6.2747290792,14)}
DIAG_SHA="50c8b8f8042db3f7adeda590cbfa9b9dd2d7e8057670bedb1a95ad445f564a7b"

def probe_source(case):
    path=ROOT/d.DIR/"outputs/b43_corrective_2026-12-01/B43_CORRECTIVE_DIAGNOSTICS.zip"
    check(sha(path.read_bytes())==DIAG_SHA,"Corrective evidence ZIP")
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"Corrective evidence CRC")
        rec=json.loads(z.read("receipt.json"))
        raw=z.read("p_probes.csv")
        check(sha(raw)==rec["output_sha256"]["p_probes.csv"],"Probe hash")
    t=pd.read_csv(io.BytesIO(raw));t=t[t.case_year_id.eq(case)]
    i,lo,hi,n=TARGETS[case]
    good=t[t.all_lv_pass.eq(True)&t.converged.eq(True)]
    check(len(t)==22 and len(good)==n and t.hour_index.eq(i).all() and t.q_kvar.eq(0.).all(),"Probe identity")
    check(abs(good.test_p_kw.min()-lo)<1e-10 and abs(good.test_p_kw.max()-hi)<1e-10,"Sampled endpoints")
    return i,lo,hi

def transport(out,names,kind,case):
    path=out.parent/(case+"_"+kind+".zip")
    check(not path.exists(),"Fresh archive")
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in names:z.write(out/name,name)
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"Archive CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode("ascii")
    print("B43_RESERVE_ARCHIVE "+kind+" "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Trace transport cap; artifact retained")
    chunks=[s[j:j+4000] for j in range(0,len(s),4000)]
    for j,c in enumerate(chunks):print(f"B43_RESERVE_CHUNK {kind} {j+1}/{len(chunks)} {c}",flush=True)

def run(b1,archive,out,case):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    check(case in TARGETS,"Isolated failure only")
    for path,h in GUARDS.items():guard(path,h)
    i,lo,hi=probe_source(case)
    r,old,profiles,net,meta,signed,original,config,equip,tariff=d.prepare(b1,archive,out,case)
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    oldconfig,oldac=d.annual(case,table)
    for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
        check(oldconfig[k]==config[k],"Original identity "+k)
    check(not bool(oldac.iloc[i].all_lv_pass) and oldac.all_lv_pass.sum()==8759,"One original failure")
    idx=pd.DatetimeIndex(pd.to_datetime(old.timestamp_lst)).as_unit("ns")
    demand=pd.Series(profiles.sum(axis=1).to_numpy(float),index=idx)
    pv=pd.read_csv(PV)
    check(pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns").equals(idx),"PV clock")
    pv=pd.Series(pv.pv_dc_kw_per_kwp.to_numpy(float),index=idx)
    rec,_=q.sources()
    row=next(x for x in rec["preflight"]["plan"] if x["run_id"]==r.run_id)
    check(row["equipment_id"]==r.equipment_id and row["members"]==r.members,"Hardware/cohort")
    energy=EnergyModel(ROOT);model=energy.model
    hw=energy.fixed_module.Hardware(int(row["panels"]),int(row["battery_modules"]),float(row["battery_power_dc_kw"]),float(row["inverter_kva"]),float(row["transformer_kva"]),float(row["loading_pu"]),.98,"zero",float(row["equipment_annual_usd"]),float(row["historical_cost_usd"]))
    check(np.allclose(old.pv_dc_available_kw,hw.panels*model.PANEL_KW*pv,atol=1e-5,rtol=0),"PV source parity")
    check(np.allclose(old.demand_kw,demand,atol=1e-8,rtol=0),"Demand source parity")
    check(0<=lo<=hi<=min(hw.inverter_kva,float(demand.iloc[i]))+1e-8,"Target P bound")
    config.update(diagnostic_sha256=DIAG_SHA,original_annual_archive_sha256=str(table.loc[case,"archive"]),target_hour=i,target_timestamp=str(idx[i]),min_sampled_p_kw=lo,max_sampled_p_kw=hi,energy_planning_pf=.98,energy_source_hashes=energy.source_hashes,workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),min_physical_soc=.20)
    d.json_new(out/"configuration.json",config)
    try:
        t,s=energy.fixed(hw,demand,pv,{idx[i]:(lo,hi)},.20)
    except RuntimeError as e:
        if "Fixed hardware P corridor solve:" not in str(e) or "infeasible" not in str(e).lower():raise
        report=dict(status="FIXED_HARDWARE_LP_INFEASIBLE",case_year_id=case,reason=str(e),new_LP_attempts=1,new_AC_solves=0)
        d.json_new(out/"receipt.json",report)
        print("B43_RESERVE_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
        transport(out,["configuration.json","receipt.json"],"ENERGY",case)
        return
    t.index.name="timestamp_lst"
    energy.validate_annual(t,demand,hw,.20,case)
    check(abs(float(s["annual_equipment_usd"])-equip)<1e-5,"Equipment cost parity")
    dc=t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV
    check(dc.abs().max()<1e-4 and t.battery_charge_dc_kw.max()<=hw.battery_power_dc_kw+1e-5 and (t.battery_discharge_dc_kw/model.ETA_BAT).max()<=hw.battery_power_dc_kw+1e-5,"DC/port limits")
    check(np.allclose(t.pv_dc_available_kw,old.pv_dc_available_kw,atol=1e-5,rtol=0),"New PV parity")
    check(lo-1e-6<=float(t.inverter_ac_kw.iloc[i])<=hi+1e-6,"Target delivered")
    path=out/"redispatched_hourly.csv"
    q.write_new(path,t.to_csv(index=True,float_format="%.10f").encode())
    stored=pd.read_csv(path);energy.validate_annual(stored,demand,hw,.20,case+" persisted")
    floor=energy.fixed_module.physical_soc_floor_usable_kwh(hw.battery_modules,.20)
    def energy_metrics(x):
        return dict(import_kwh=float(x.grid_import_kw.sum()),curtailed_dc_kwh=float(x.curtailed_pv_dc_kw.sum()),charge_dc_kwh=float(x.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(x.battery_discharge_dc_kw.sum()),min_soc_usable_kwh=float(x.battery_soc_usable_kwh.min()),max_soc_usable_kwh=float(x.battery_soc_usable_kwh.max()),target_p_kw=float(x.inverter_ac_kw.iloc[i]),target_soc_before_kwh=float(x.battery_soc_usable_kwh.iloc[i-1]),target_soc_after_kwh=float(x.battery_soc_usable_kwh.iloc[i]),equivalent_full_cycles=float(x.battery_discharge_dc_kw.sum()/model.ETA_BAT/(4.096*hw.battery_modules)))
    er=dict(status="FIXED_HARDWARE_LP_OPTIMAL",case_year_id=case,new_LP_attempts=1,original=energy_metrics(old),redispatched=energy_metrics(stored),changed_p_hours=int((np.abs(stored.inverter_ac_kw-old.inverter_ac_kw)>1e-8).sum()),soc_floor_usable_kwh=floor,physical_soc_min=float((stored.battery_soc_usable_kwh.min()+hw.battery_modules*(5.12-4.325))/(hw.battery_modules*5.12)),trajectory_sha256=sha(path.read_bytes()),config_sha256=q.identity(config))
    d.json_new(out/"energy_receipt.json",er)
    print("B43_RESERVE_ENERGY "+json.dumps(er,allow_nan=False),flush=True)
    transport(out,["configuration.json","redispatched_hourly.csv","energy_receipt.json"],"ENERGY",case)
    # Regress original P at all signed sampled hours plus original failure; flat-start core.
    parity_count=0
    for j in sorted(set(signed.index)|{i}):
        a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[j],r.pf,float(old.inverter_ac_kw.iloc[j]),0.,exact_cohort=True),ac.B42,0.)
        d.compare_baseline(a,oldac.iloc[j]);parity_count+=1
    cp=out/"checkpoints";cp.mkdir();frames=[];solves=0
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for j in ids:
                v=stored.iloc[j];p=float(v.inverter_ac_kw)
                check(p>=-1e-8 and p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-6,"Annual P bounds")
                # Tiny signed numerical negatives are outside the physical AC input domain.
                p=max(0.,p)
                a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[j],r.pf,p,0.,exact_cohort=True),ac.B42,0.)
                solves+=1
                ans.append(dict(hour_index=j,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return ans
        frame,reused=q.checkpoint(cp/f"block_{start:05d}.csv",ids,config,produce)
        check(not reused,"Fresh annual validation")
        frames.append(frame)
        print(f"B43_RESERVE_PROGRESS {case} {ids[-1]+1}/8760",flush=True)
    frame=pd.concat(frames,ignore_index=True);check(solves==8760 and frame.hour_index.tolist()==list(range(8760)),"Full year AC")
    q.write_new(out/"annual_hourly.csv",frame.to_csv(index=False).encode())
    summary=q.summary(frame,stored,equip,tariff)
    original_summary=table.loc[case]
    report=dict(status="B43_REDISPATCH_ANNUAL_COMPLETE",case_year_id=case,new_LP_attempts=1,new_AC_solves=solves,original_parity_AC_solves=parity_count,target_hour_pass=bool(frame.iloc[i].all_lv_pass),original_failed_hours=int(original_summary.failed_hours),original_ac_import_kwh=float(original_summary.ac_import_kwh),original_ac_loss_kwh=float(original_summary.ac_loss_kwh),original_cost_proxy_usd=float(original_summary.ac_import_plus_der_equipment_usd),energy=er,summary=summary,output_sha256={n:sha((out/n).read_bytes()) for n in ("configuration.json","annual_hourly.csv","energy_receipt.json","redispatched_hourly.csv")},interpretation="Fixed original hardware, offline perfect-foresight chronological PyPSA, independent full-year Q0 AC; not loss-integrated dispatch, field approval or causal controller.")
    d.json_new(out/"receipt.json",report)
    print("B43_RESERVE_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    transport(out,["configuration.json","annual_hourly.csv","receipt.json"],"AC",case)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--case",choices=sorted(TARGETS),required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve(),x.case)
