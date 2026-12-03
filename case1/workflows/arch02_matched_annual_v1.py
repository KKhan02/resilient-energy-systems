"""ARCH02: bounded annual fixed-dispatch placement replay. No new LP.
Eight decision-relevant cases, one fresh case per invocation.
"""
import argparse,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch01_matched_placement_v1 as a
from case1.workflows import b43_corrective_diagnostics_v1 as d
ROOT=a.ROOT; check=a.check; sha=a.sha
DATA=ROOT/"case1/studies/architecture_comparison/outputs/arch01_2026-12-03"
OPTIONS={f"{top}_{cond}_{label}":(top,cond,label) for top,cond,labels in [
 ("MST","SEVERE",("C","K","HA","HB")),("MST","REFERENCE",("C","K")),
 ("STAR","SEVERE",("C","K"))] for label in labels}
def inputs():
    rr=json.loads((DATA/"INDEPENDENT_QUALIFICATION.json").read_bytes())
    raw=(DATA/"ARCH01_INDEPENDENT.zip").read_bytes()
    check(sha(raw)=="af4b707009ad8df77fe85fddb3804b19197db01edddbd07082babe58baa01d99","Audit archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(z.testzip() is None and json.loads(z.read("receipt.json"))==rr,"Audit receipt")
        for k,h in rr["output_sha256"].items():check(sha(z.read(k))==h,"Audit member")
    check(rr["status"]=="ARCH01_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and rr["sampled_ac_rows"]==576 and rr["annual_aggregate_rows"]==8760,"Qualification gate")
    files={}
    for name,h in [("ARCH01_ENERGY","e7ffcb8ac318da1178efe1003cc5e4888e343baef69c901effeca359d9f14f33"),("ARCH01_SAMPLED","3696f4cb5202a96a0ac70b87ca9056b2d115983a443e2bba86429483e654f237")]:
        raw=(DATA/(name+".zip")).read_bytes();check(sha(raw)==h,"Original archive")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None,"CRC")
            r=json.loads(z.read("energy_receipt.json" if name.endswith("ENERGY") else "receipt.json"))
            for k,v in r["output_sha256"].items():check(sha(z.read(k))==v,"Original member")
            for k in z.namelist():
                value=z.read(k)
                if k in files:check(files[k]==value,"Shared byte parity")
                files[k]=value
    t=pd.read_csv(io.BytesIO(files["energy_hourly.csv"]))
    s=pd.read_csv(io.BytesIO(files["sampled_ac.csv"]))
    check(len(t)==8760 and len(s)==576 and not s.duplicated(["topology","condition","architecture","hour_index"]).any(),"Source coverage")
    return t,s,rr
def run(b1,out,option):
    check(option in OPTIONS,"Bounded option")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    top,cond,label=OPTIONS[option];pf,rf=(.98,1.) if cond=="REFERENCE" else (.95,1.6)
    t,s,receipt=inputs()
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1)
    check(pd.DatetimeIndex(pd.to_datetime(t.timestamp_lst)).equals(profiles.index) and np.allclose(t.demand_kw,profiles.sum(axis=1),rtol=0,atol=1e-8),"Signed cohort/clock")
    net,meta,second,sites,length=a.network(g,top,rf,a.PLACEMENTS[label])
    sample=s[s.topology.eq(top)&s.condition.eq(cond)&s.architecture.eq(label)].set_index("hour_index")
    check(len(sample)==36 and sample.index.is_unique and np.allclose(sample.route_m,length,atol=1e-8,rtol=0),"Sample identity")
    cfg=dict(option=option,topology=top,condition=cond,architecture=label,placement=a.PLACEMENTS[label],transformer_kva=5,pf=pf,route_factor=rf,route_m=length,panels=40,battery_modules=8,battery_power_dc_kw=12,inverter_kva=12,dispatch="ARCH01 exact stored proportional",energy_archive_sha256="e7ffcb8ac318da1178efe1003cc5e4888e343baef69c901effeca359d9f14f33",sample_archive_sha256="3696f4cb5202a96a0ac70b87ca9056b2d115983a443e2bba86429483e654f237",core_sources=reg["core_sources"],members=a.MEMBERS)
    d.json_new(out/"configuration.json",cfg)
    rows=[];delta=0.;regressions=0
    for i,r in enumerate(t.itertuples(index=False)):
        p=max(0.,float(r.inverter_ac_kw));v=profiles.iloc[i]
        z=a.solve(net,meta,second,sites,v,pf,p)
        if i in sample.index:
            old=sample.loc[i]
            check(bool(z["converged"])==bool(old.converged) and bool(z["all_lv_pass"])==bool(old.all_lv_pass),"Sample classification")
            if z["converged"]:
                for k in a.q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","site1_voltage_pu","feeder_loss_kw","transformer_loss_kw"]:
                    diff=abs(z[k]-float(old[k]));check(diff<1e-7,"Sample parity "+k);delta=max(delta,diff)
                if second is not None:check(abs(z["site2_voltage_pu"]-float(old.site2_voltage_pu))<1e-7,"Site2 parity")
                check(z["min_voltage_house"]==old.min_voltage_house,"Min house parity")
            regressions+=1
        rows.append(dict(hour_index=i,timestamp=r.timestamp_lst,gross_kw=float(r.demand_kw),total_p_kw=p,site1_p_kw=p if second is None else p/2,site2_p_kw=0. if second is None else p/2,**z))
        if (i+1)%1460==0:print(f"ARCH02_PROGRESS {option} {i+1}/8760",flush=True)
    f=pd.DataFrame(rows);ok=f[f.converged];check(len(f)==8760 and regressions==36,"Coverage")
    failures=int((~f.all_lv_pass).sum());complete=len(ok)==8760
    result=dict(status="ARCH02_ANNUAL_FIXED_DISPATCH_COMPLETE",option=option,configuration=cfg,hours=8760,converged_hours=len(ok),failed_hours=failures,pass_hours=8760-failures,nonconverged_hours=8760-len(ok),sample_regressions=regressions,max_sample_delta=delta,new_AC=8760,new_LP=0,
        under_voltage_hours=int((ok.min_lv_voltage_pu<.95-1e-8).sum()),over_voltage_hours=int((ok.max_lv_voltage_pu>1.05+1e-8).sum()),trafo_overload_hours=int((ok.trafo_loading_pct>100+1e-6).sum()),line_overload_hours=int((ok.line_loading_pct>100+1e-6).sum()),reverse_export_hours=int((ok.pcc_p_kw< -1e-6).sum()),optional_under_097_hours=int((ok.min_lv_voltage_pu<.97).sum()),
        min_voltage_pu=float(ok.min_lv_voltage_pu.min()) if len(ok) else None,max_voltage_pu=float(ok.max_lv_voltage_pu.max()) if len(ok) else None,peak_trafo_pct=float(ok.trafo_loading_pct.max()) if len(ok) else None,peak_line_pct=float(ok.line_loading_pct.max()) if len(ok) else None,annual_loss_kwh=float(ok.loss_kw.sum()) if complete else None,annual_feeder_loss_kwh=float(ok.feeder_loss_kw.sum()) if complete else None,annual_transformer_loss_kwh=float(ok.transformer_loss_kw.sum()) if complete else None,annual_pcc_import_kwh=float(ok.pcc_p_kw.clip(lower=0).sum()) if complete else None,energy_only_import_kwh=float(t.grid_import_kw.sum()),complete_converged_energy_accounting=complete,annual_equipment_usd=3483.681537318088,physical_site_costs_included=False)
    a.q.write_new(out/"annual_hourly.csv",f.to_csv(index=False).encode())
    result["output_sha256"]={k:sha((out/k).read_bytes()) for k in ("annual_hourly.csv","configuration.json")}
    d.json_new(out/"receipt.json",result);print("ARCH02_RECEIPT "+json.dumps(result,allow_nan=False),flush=True)
    a.transport(out,["annual_hourly.csv","configuration.json","receipt.json"],option+"_ARCH02")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--option",choices=sorted(OPTIONS),required=True);x=p.parse_args();run(x.b1.resolve(),x.out.resolve(),x.option)
