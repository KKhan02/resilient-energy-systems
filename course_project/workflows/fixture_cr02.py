"""Bounded CR02 fixture, no full-year or installation claim."""
import hashlib,json,os
from pathlib import Path
import numpy as np
import pandas as pd
from course_dispatch import solve_course,req
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    old=COURSE/"results/cr01a_pipeline_3165273131/receipt.json"
    req(sha(old)=="d97cac4a0ea80c6ade199511022a8464e870578c810d505b9a3736ccd292b61d","Coverage gate")
    ext=json.loads((COURSE/"data/SNAPSHOT_V1_ADDENDUM.json").read_bytes())
    original=json.loads((COURSE/"results/cr00_pipeline_3164664688/receipt.json").read_bytes())
    records=original["copies"]+ext["added_import_dependencies"]
    req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Source identity "+x["source"])
    hw=json.loads((COURSE/"data/CR01B_HARDWARE_CANDIDATES.json").read_bytes())
    req(hw["status"]=="CONDITIONAL_ENGINEERING_CANDIDATES_NOT_SELECTED_OR_APPROVED","No SKU adoption")
    ix=pd.date_range("2025-01-01",periods=48,freq="h")
    hour=ix.hour.to_numpy()
    pv=pd.Series(np.maximum(0,np.sin(np.pi*(hour-6)/12))*(hour>=6)*(hour<=18)*.9,index=ix)
    demand=pd.Series(np.where((hour>=7)&(hour<=17),.7,1.2),index=ix)
    rows=[];trajectories=[]
    for c in hw["candidates"]:
        kva=c["operating_kva"];panels=7 if kva==3 else 12
        for b in (0,2):
            for export in (False,True):
                t,r=solve_course(SNAP,demand,pv,panels,b,kva,c["battery_continuous_kw"],export)
                req(t is not None,"Fixture feasibility")
                case=c["id"]+"_B"+str(b)+("_EXPORT" if export else "_ZERO")
                rows.append(dict(case=case,device=c["id"],modules=b,panels=panels,export_enabled=export,**r))
                trajectories.append(t.reset_index().assign(case=case))
    frame=pd.DataFrame(rows)
    for c in hw["candidates"]:
        f=frame[frame.device.eq(c["id"])]
        for b in (0,2):
            z=f[(f.modules==b)&~f.export_enabled].iloc[0];x=f[(f.modules==b)&f.export_enabled].iloc[0]
            req(abs(z.imports_kwh-x.imports_kwh)<1e-4,"Export changes optimum local supply")
            req(z.exports_kwh<1e-6 and x.exports_kwh>1e-3,"Positive surplus export fixture")
        for ex in (False,True):
            z=f[(f.modules==0)&f.export_enabled.eq(ex)].iloc[0];x=f[(f.modules==2)&f.export_enabled.eq(ex)].iloc[0]
            req(x.imports_kwh<z.imports_kwh-1e-3,"Storage reduces imports")
    # Explicit infeasibility: no generation, 4 kW demand on 3 kVA transformer, no ENS.
    t,r=solve_course(SNAP,pd.Series(4.,index=ix),pd.Series(0.,index=ix),7,0,3,3.,False)
    req(t is None and r["status"]=="INFEASIBLE_ENERGY_SCREEN","Retain infeasibility")
    out=COURSE/"results"/("cr02_fixture_job_"+os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    frame.to_csv(out/"fixture_summary.csv",index=False)
    pd.concat(trajectories,ignore_index=True).to_csv(out/"fixture_hourly.csv",index=False)
    names=("fixture_summary.csv","fixture_hourly.csv")
    rec={"status":"CR02_BOUNDED_DISPATCH_FIXTURE_PASS","source_files":41,"optimal_cases":8,"infeasible_cases":1,"fixture_hours":48,"hourly_rows":384,"new_LP":int(frame.solver_calls.sum())+r["solver_calls"],"new_AC":0,"full_year_runs":0,"selected_sku":None,"output_sha256":{n:sha(out/n) for n in names},"limitation":"Synthetic 48h test only; no annual performance, AC or GFM qualification. Device candidates conditional."}
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR02_FIXTURE_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
