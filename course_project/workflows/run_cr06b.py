"""CR06B conditional 24-hour outage adequacy from authenticated actual SOC. No AC/LP."""
import io,json,os,zipfile
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,ETA_INV,ETA_BAT
from outage_cr06 import outage,selftest
from diagnose_cr05c2a import checked,sha,j,req,close,CLOCK,POLICIES
import publish_cr06b as pub
ROOT=pub.ROOT;COURSE=ROOT/"course_project"
N=8737
MODES=((20,"HOLD"),(40,"HOLD"),(40,"RELEASE"),(60,"HOLD"),(60,"RELEASE"))
PILOT={("A0_106039","REFERENCE"),("A1_94022","REFERENCE"),("A1_94022","SEVERE")}
EXT={("A1_106039","REFERENCE"),("A1_113699","REFERENCE"),("A0_94022","REFERENCE"),("A0_106039","SEVERE"),("A1_106039","SEVERE"),("A1_113699","SEVERE"),("A0_94022","SEVERE")}
def calculate(d,g,start,h):
    """Vectorized independent events, identical chronological equations to qualified scalar step."""
    s=start[:N].copy();ens=np.zeros(N);total=np.zeros(N);first=np.full(N,24,dtype=int);served_hours=np.zeros(N,dtype=int);minimum=s.copy()
    for k in range(24):
        dv=d[k:k+N];pv=g[k:k+N];direct=np.minimum(pv,np.minimum(dv,h.kva)/ETA_INV)
        charge=np.minimum(np.minimum(np.maximum(0,pv-direct),h.port),np.maximum(0,h.maximum-s)/ETA_BAT)
        w=np.minimum(np.minimum(h.port,np.maximum(0,s-h.floor)),np.maximum(0,np.minimum(dv,h.kva)-direct*ETA_INV)/(ETA_INV*ETA_BAT))
        local=direct*ETA_INV+w*ETA_INV*ETA_BAT
        lost=np.maximum(0,dv-local);s=s+charge*ETA_BAT-w
        req(np.isfinite(s).all() and s.min()>=h.floor-1e-8 and s.max()<=h.maximum+1e-8,"Outage SOC")
        minimum=np.minimum(minimum,s);ens+=lost;total+=dv
        first[(first==24)&(lost>1e-8)]=k;served_hours+=(lost<=1e-8)
    req((ens>=-1e-8).all() and (ens<=total+1e-8).all(),"ENS bounds")
    return pd.DataFrame(dict(start_hour=np.arange(N),start_soc_store_kwh=start[:N],demand_kwh=total,gfm_ens_kwh=ens,gfl_ens_kwh=total,gfm_served_kwh=total-ens,gfm_continuous_full_hours=first,gfm_full_service_hours=served_hours,gfm_end_soc_store_kwh=s,gfm_min_soc_store_kwh=minimum))
def main():
    pipeline=pub.gate();prefix="course_project/results/cr06b_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr06b_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    base=COURSE/"results/cr05b_pipeline_3171775693";pilot=COURSE/"results/cr05c2b_pipeline_3174322887";ext=COURSE/"results/cr05c2c_pipeline_3174510140";gate=COURSE/"results/cr06a_pipeline_3174773386"
    checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    checked(pilot,"ff58ea25f4df0605f722ecec48f7780beb40ece9f7a79b97637b8210b6d00cbe","be2e616ca00c59578039a310df85ad07f23eb41b9a08a2e6c329f3a90ca9cf4d")
    checked(ext,"06bcde9b1dd3a17769f66946222ac8dbd1db41c1cdf3aea103932f94fc42540c","0de9fc5437fed8163305897588cc86c917316b18b2312f4ee4de6a1be226fd04")
    q=checked(gate,"a95af85e8b092784744584ca35664ee8afb6934cd77985ae7c131c3064795b79")
    req(q["annual_rows"]==613200 and q["baseline_night_rows"]==91413 and j(gate/"fixture.json")["checks"]==1018,"CR06A gate")
    req(selftest()["checks"]==1018,"Fixture parity")
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json");territories={x["id"]:x for x in cfg["territories"]}
    readback=pd.read_csv(gate/"extension_readback.csv")
    pr=pd.read_csv(ext/"pilot_readback.csv")
    old=pd.read_csv(COURSE/"results/cr05c1_pipeline_3171856417/causal_audit.csv")
    summaries=[];names=[];scalar_checks=0;event_rows=0
    for item in plan["cases"]:
        c=item["cohort"];geo=item["geometry"];t=c.split("_")[1];h=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        members={}
        for condition in ("REFERENCE","SEVERE"):
            key=(c,condition);folder=pilot if key in PILOT else ext if key in EXT else base
            supported=folder!=base;source=folder.name
            modes=MODES if supported else ((20,"HOLD"),(40,"HOLD"),(60,"HOLD"))
            archive=folder/(c+("_"+condition if supported else "")+".zip")
            with zipfile.ZipFile(archive) as z:
                manifest=json.loads(z.read("case_manifest.json"))
                for r,mode in modes:
                    fs=[];hashes=[]
                    for pol in POLICIES:
                        name=f"R{r}_{mode}_{pol}_annual.csv" if supported else f"R{r}_{pol}.csv"
                        raw=z.read(name);digest=pub.sha(raw);req(digest==manifest["member_sha256"][name],"Member hash")
                        evidence=readback if folder==ext else pr if folder==pilot else old
                        mask=(evidence.cohort==c)&(evidence.reserve_pct==r)&(evidence.policy==pol)
                        if supported:mask=mask&(evidence.condition==condition)&(evidence["mode"]==mode)
                        req(mask.sum()==1 and evidence.loc[mask,"member_sha256"].iloc[0]==digest,"Independent source identity")
                        f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
                        req(len(f)==8760 and pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK),"Annual clock")
                        close(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),"Cyclic SOC")
                        fs.append(f);hashes.append(digest)
                    f,g0=fs
                    # Reuse matched export only if all three event input arrays match exactly as parsed.
                    d=f.demand_kw.to_numpy(float);g=f.pv_dc_available_kw.to_numpy(float);s=f.soc_start_kwh.to_numpy(float)
                    req(np.isfinite(d).all() and np.isfinite(g).all() and np.isfinite(s).all() and (d>=0).all() and (g>=0).all() and g.max()<=h.panels*.435*1.00001 and s.min()>=h.floor-1e-8 and s.max()<=h.maximum+1e-8,"Inputs")
                    identical=all(np.array_equal(f[k].to_numpy(),g0[k].to_numpy()) for k in ("demand_kw","pv_dc_available_kw","soc_start_kwh"))
                    for idx,pol in enumerate(POLICIES):
                        e=fs[idx];dv=e.demand_kw.to_numpy(float);pv=e.pv_dc_available_kw.to_numpy(float);st=e.soc_start_kwh.to_numpy(float)
                        if idx==0 or not identical:
                            result=calculate(dv,pv,st,h)
                            for k in sorted({0,1,N-1,int(np.argmin(st[:N])),int(np.argmax(st[:N])),int(result.gfm_ens_kwh.idxmax()),int(result.gfm_ens_kwh.idxmin()),*range(0,N,997)}):
                                scalar=outage(CLOCK[k:k+24],dv[k:k+24],pv[k:k+24],float(st[k]),h,"GFM")
                                row=result.iloc[k];lost=np.array([x["unserved_kw"] for x in scalar]);expected=np.flatnonzero(lost>1e-8)
                                req(abs(lost.sum()-row.gfm_ens_kwh)<1e-7 and abs(scalar[-1]["soc_end_kwh"]-row.gfm_end_soc_store_kwh)<1e-7 and int(row.gfm_continuous_full_hours)==(int(expected[0]) if len(expected) else 24) and int(row.gfm_full_service_hours)==int((lost<=1e-8).sum()),"Scalar/vector parity")
                                scalar_checks+=1
                            tag=f"{condition}_R{r}_{mode}_{pol}.csv"
                            raw_out=result.to_csv(index=False,float_format="%.12g").encode()
                            members[tag]=raw_out;event_rows+=N
                        else:tag=f"{condition}_R{r}_{mode}_SURPLUS_EXPORT.csv"
                        x=result
                        summaries.append(dict(cohort=c,geometry=geo,condition=condition,reserve_pct=r,mode=mode,policy=pol,source=source,source_member_sha256=hashes[idx],modules=h.modules,kva=h.kva,events=N,event_member=tag,event_member_sha256=pub.sha(members[tag]),matched_exact_reuse=bool(idx==1 and identical),gfl_mean_ens_kwh=float(x.gfl_ens_kwh.mean()),gfl_full_24h_events=int((x.gfl_ens_kwh<=1e-8).sum()),gfm_mean_ens_kwh=float(x.gfm_ens_kwh.mean()),gfm_p95_ens_kwh=float(x.gfm_ens_kwh.quantile(.95)),gfm_max_ens_kwh=float(x.gfm_ens_kwh.max()),gfm_energy_served_pct=float(100*x.gfm_served_kwh.sum()/x.demand_kwh.sum()),gfm_full_24h_events=int((x.gfm_full_service_hours==24).sum()),gfm_mean_continuous_full_hours=float(x.gfm_continuous_full_hours.mean()),gfm_worst_continuous_full_hours=int(x.gfm_continuous_full_hours.min()),normal_import_kwh=float(e.grid_import_kw.sum()),normal_export_kwh=float(e.grid_export_kw.sum()),normal_withdrawal_kwh=float(e.battery_store_withdrawal_kw.sum()),start_below_reserve_events=int((st[:N]<h.reserve(r/100)-1e-8).sum())))
        name=c+"_"+geo+".zip";names.append(name)
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n,b in members.items():z.writestr(n,b)
            z.writestr("case_manifest.json",pub.canonical(dict(cohort=c,geometry=geo,member_sha256={n:pub.sha(b) for n,b in members.items()})))
        print("CR06B_CASE",c,geo,"members",len(members),flush=True)
    req(len(summaries)==160 and len(names)==10,"Scope")
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False);names.append("summary.csv")
    rec=dict(status="CR06B_CONDITIONAL_ADEQUACY_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],summary_rows=len(summaries),event_rows_stored=event_rows,logical_policy_events=len(summaries)*N,scalar_parity_checks=scalar_checks,new_AC=0,new_LP=0,limitation="Conditional ideal energized GFM, no island AC, startup or protection validation. Nonprobabilistic equal-clock coverage, no household load prioritization. Geometry alternatives not additive.",output_sha256={n:sha(out/n) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec));files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr06b_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR06B_PASS",rec,flush=True)
if __name__=="__main__":main()
