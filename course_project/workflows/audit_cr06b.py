"""Independent CR06B archive and summary readback, no new solver calls."""
import io,json,zipfile
import numpy as np
import pandas as pd
from diagnose_cr05c2a import checked,req,close,CLOCK
from causal_cr05 import Hardware
from publish_cr05d1 import ROOT,sha
COURSE=ROOT/"course_project"
def audit_events(out):
    folder=COURSE/"results/cr06b_pipeline_3174857931"
    r=checked(folder,"bb920854c74f6521454ac935ca89be1a75107319f212654e5955b74dcf0de4d3")
    req(r["summary_rows"]==160 and r["event_rows_stored"]==698960 and r["logical_policy_events"]==1397920,"Receipt")
    sums=pd.read_csv(folder/"summary.csv")
    req(len(sums)==160 and not sums.duplicated(["cohort","geometry","condition","reserve_pct","mode","policy"]).any(),"Summary identity")
    counts=0;rows=[]
    for (c,geo),group in sums.groupby(["cohort","geometry"]):
        with zipfile.ZipFile(folder/(c+"_"+geo+".zip")) as z:
            m=json.loads(z.read("case_manifest.json"))
            req(z.testzip() is None and m["cohort"]==c and m["geometry"]==geo and set(m["member_sha256"])==set(group.event_member) and set(z.namelist())==set(group.event_member)|{"case_manifest.json"},"Archive scope")
            frames={}
            for n,digest in m["member_sha256"].items():
                b=z.read(n);req(sha(b)==digest,"Inner member hash")
                f=pd.read_csv(io.BytesIO(b));req(len(f)==8737 and np.array_equal(f.start_hour.to_numpy(),np.arange(8737)) and np.isfinite(f.to_numpy(float)).all(),"Event clock")
                close(f.gfl_ens_kwh,f.demand_kwh,"GFL ENS",1e-7)
                close(f.gfm_ens_kwh+f.gfm_served_kwh,f.demand_kwh,"Event balance",1e-7)
                req((f.gfm_ens_kwh>=-1e-8).all() and (f.gfm_served_kwh>=-1e-8).all() and f.gfm_full_service_hours.between(0,24).all() and f.gfm_continuous_full_hours.between(0,24).all() and (f.gfm_continuous_full_hours<=f.gfm_full_service_hours).all(),"Event bounds")
                frames[n]=f;counts+=len(f)
            for s in group.itertuples(index=False):
                f=frames[s.event_member];h=Hardware(int(s.modules),int(s.kva))
                req(s.event_member_sha256==m["member_sha256"][s.event_member] and s.events==8737,"Summary member")
                src=COURSE/"results"/s.source/(c+("_"+s.condition if s.source.startswith("cr05c2") else "")+".zip")
                tag=f"R{s.reserve_pct}_{s.mode}_{s.policy}_annual.csv" if s.source.startswith("cr05c2") else f"R{s.reserve_pct}_{s.policy}.csv"
                with zipfile.ZipFile(src) as zz:
                    b=zz.read(tag);req(sha(b)==s.source_member_sha256,"Event input hash")
                e=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]);req(pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK),"Source clock")
                close(f.start_soc_store_kwh,e.soc_start_kwh.iloc[:8737],"Event initial SOC",1e-8)
                close(f.demand_kwh,np.convolve(e.demand_kw.to_numpy(float),np.ones(24),mode="valid"),"Event demand",1e-7)
                for k in ("start_soc_store_kwh","gfm_end_soc_store_kwh","gfm_min_soc_store_kwh"):req(f[k].between(h.floor-1e-8,h.maximum+1e-8).all(),"Event SOC limits")
                req((f.gfm_min_soc_store_kwh<=f.start_soc_store_kwh+1e-8).all() and (f.gfm_min_soc_store_kwh<=f.gfm_end_soc_store_kwh+1e-8).all(),"Minimum SOC")
                vals=dict(gfl_mean_ens_kwh=f.gfl_ens_kwh.mean(),gfl_full_24h_events=int((f.gfl_ens_kwh<=1e-8).sum()),gfm_mean_ens_kwh=f.gfm_ens_kwh.mean(),gfm_p95_ens_kwh=f.gfm_ens_kwh.quantile(.95),gfm_max_ens_kwh=f.gfm_ens_kwh.max(),gfm_energy_served_pct=100*f.gfm_served_kwh.sum()/f.demand_kwh.sum(),gfm_full_24h_events=int((f.gfm_full_service_hours==24).sum()),gfm_mean_continuous_full_hours=f.gfm_continuous_full_hours.mean(),gfm_worst_continuous_full_hours=int(f.gfm_continuous_full_hours.min()),normal_import_kwh=e.grid_import_kw.sum(),normal_export_kwh=e.grid_export_kw.sum(),normal_withdrawal_kwh=e.battery_store_withdrawal_kw.sum(),start_below_reserve_events=int((e.soc_start_kwh.iloc[:8737]<h.reserve(s.reserve_pct/100)-1e-8).sum()))
                for k,v in vals.items():req(abs(float(getattr(s,k))-float(v))<1e-6,"Summary "+k)
                rows.append(dict(cohort=c,geometry=geo,condition=s.condition,reserve_pct=s.reserve_pct,mode=s.mode,policy=s.policy,rows=len(f),member_sha256=s.event_member_sha256,status="PASS"))
    req(counts==698960 and len(rows)==160,"Readback scope")
    pd.DataFrame(rows).to_csv(out/"outage_readback.csv",index=False)
    return counts
