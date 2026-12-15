"""Course FA5.7: seasonal, matched reserve and consecutive-outage energy analysis.
All annual and first-island AC states are existing qualified evidence. No new AC/LP.
"""
import io,json,math,os,sys
from pathlib import Path
import numpy as np
from fa55a import (BATCHES,inventory,resources,load_inputs,vector,independent,scalar,
                   FIELDS,N,D,K,ETA,EI,check,git_bytes,sha,HOLD_BASE,hold_inventory)
from kernel import dc_step
from grid_only import dump
HERE=Path(__file__).resolve().parent
A="course_project/results/fa55a_pipeline_3196497196/"
B="course_project/results/fa55b_pipeline_3197009209/"
MONTHS=np.arange(1,13)
def exact(path,h):
    b=git_bytes(path);check(sha(b)==h,"source hash: "+path);return b
def sources():
    r=json.loads((HERE/"FA5_7_RECEIPT.json").read_text())
    a=json.loads(exact(A+"publication_manifest.json",r["outage_sha256"]))
    b=json.loads(exact(B+"publication_manifest.json",r["island_sha256"]))
    check(a["stage"]=="FA5.5a" and a["logical_battery_events"]==489272 and a["pv_only_events"]==174740 and a["independent_scalar_events"]==419376,"energy receipt")
    check(b["stage"]=="FA5.5b" and b["events"]==84 and b["island_hours"]==2016 and b["recovery_hours"]==6048,"island receipt")
    s=json.loads(exact(A+"summary.json",a["summary_sha256"]))["rows"]
    t=json.loads(exact(B+"summary.json",b["summary_sha256"]))["rows"]
    check(len(s)==56 and len(t)==84,"summary scope")
    return r,a,b,s,t
def close(x,y,msg,tol=1e-7):
    np.testing.assert_allclose(x,y,rtol=0,atol=tol,err_msg=msg)
def metrics(v,ix):
    n=int(ix.sum());d=v["demand_kwh"][ix];e=v["ens_kwh"][ix];f=v["first_unserved_hour"][ix]
    check(n>0 and (e>=-1e-9).all() and (e<=d+1e-8).all(),"ENS bounds")
    demand=float(d.sum());ens=float(e.sum());full=int((v["full_service_hours"][ix]==D).sum())
    close(demand,math.fsum(map(float,d)),"monthly demand",1e-6)
    close(ens,math.fsum(map(float,e)),"monthly ENS",1e-6)
    check(full==int((f==D).sum()),"full-service identity")
    return dict(starts=n,demand_kwh=demand,ens_kwh=ens,served_pct=100*(1-ens/demand),mean_ens_kwh=ens/n,
                p95_ens_kwh=float(np.quantile(e,.95)),full_24h_starts=full,mean_prefix_hours=float(f.mean()),
                pv_dc_kwh=float(v["pv_dc_kwh"][ix].sum()))
def events(z,member):
    return {f:z[member+"_"+f] for f in FIELDS}
def months_for(clock):
    dt=clock.astype("datetime64[h]")
    check(np.array_equal(dt,np.arange(np.datetime64("2025-01-01T00"),np.datetime64("2026-01-01T00")-np.timedelta64(23,"h"),np.timedelta64(1,"h"))),"outage clock")
    return dt.astype("datetime64[M]").astype(int)%12+1
def monthly_rows(v,month,identity):
    rows=[dict(**identity,month=int(m),**metrics(v,month==m)) for m in MONTHS]
    check(sum(x["starts"] for x in rows)==K,"month partition")
    close(sum(x["demand_kwh"] for x in rows),v["demand_kwh"].sum(),"annual demand",1e-6)
    close(sum(x["ens_kwh"] for x in rows),v["ens_kwh"].sum(),"annual ENS",1e-6)
    check(sum(x["full_24h_starts"] for x in rows)==int((v["full_service_hours"]==24).sum()),"annual full count")
    return rows
def aggregate(vectors):
    check(len(vectors)==5,"five territories")
    # Common-clock portfolio ENS and simultaneous full service; prefix is min across sites.
    return dict(demand_kwh=sum(x["demand_kwh"] for x in vectors),ens_kwh=sum(x["ens_kwh"] for x in vectors),
                pv_dc_kwh=sum(x["pv_dc_kwh"] for x in vectors),first_unserved_hour=np.minimum.reduce([x["first_unserved_hour"] for x in vectors]),
                full_service_hours=np.where(np.logical_and.reduce([x["full_service_hours"]==24 for x in vectors]),24,0))
def repeat_check(d,g,start,kva,mods):
    a=scalar(d,g,start,kva,mods)
    # Independent per-hour physical DC update through qualified kernel, different ordering.
    s=float(start);cap=mods*5.12;floor=.2*cap;port=min(mods*2.24,5.376,3 if kva==3 else float("inf"))
    ens=0.;first=24;full=0
    for i,(w,pv) in enumerate(zip(d,g)):
        target=min(float(w),float(kva),20.8*.240)
        pv=float(pv);direct=min(pv,target/EI)
        c=min(port,max(0.,(cap-s)/ETA),max(0.,pv-direct))
        dis=min(port,max(0.,(s-floor)*ETA),max(0.,target/EI-direct))
        ac=(direct+dis)*EI;spill=max(0.,pv-direct-c)
        s=float(dc_step(kva,mods,s,pv,c,dis,ac,spill))
        lost=max(0.,float(w)-ac);ens+=lost
        if lost>1e-8:first=min(first,i)
        else:full+=1
    close([ens,s,first,full],[a[0],a[1],a[3],a[4]],"second outage independent DC")
    return a
def run():
    receipt,pa,pb,sa,sb=sources();available=resources();hi=hold_inventory()
    annual={};monthly=[];reserve=[];reserve_monthly=[];repeat=[];vectors={};pvectors={};hvec={};hashes={};scalar_events=0;reuse_events=0
    def read_inputs(e,kva,mods):
        # Cache only the small exact annual vectors, not the full complex AC arrays.
        h=e[1]["sha256"]
        if h not in annual:annual[h]=load_inputs(e,kva,mods,available)
        return annual[h]
    for batch in BATCHES:
        cond,design=inventory(batch);m0=next(x for x in pa["batches"] if x["batch"]==batch)
        m=json.loads(exact(A+batch+"/manifest.json",m0["sha256"]))
        check(len(m["archives"])==len(design),"batch inventory")
        for key,(kva,mods,pair) in design.items():
            x=next(x for x in m["archives"] if x["case"]==key)
            rec=next(x for x in pa["archives"] if x["batch"]==batch and x["archive"]==m["archives"][[v["case"] for v in m["archives"]].index(key)]["archive"])
            raw=exact(A+rec["name"],rec["sha256"]);check(len(raw)==rec["bytes"] and rec["sha256"]==x["sha256"],"outage archive")
            hashes[A+rec["name"]]=rec["sha256"]
            with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                month=months_for(z["start_timestamp"]);clock=z["start_timestamp"].copy()
                check(np.array_equal(z["start_hour"],np.arange(K)),"start index")
                if batch.endswith("fixed"):pvectors[(cond,key)]=events(z,"pvonly")
                for e in pair:
                    s=e[1];pol=s["case"].rsplit("|",1)[1]
                    sr=next(x for x in m["rows"] if x["case"]==s["case"])
                    check(sr in sa and sr["source_sha256"]==s["sha256"] and sr["modules"]==mods and sr["mode"]==s["mode"],"event source identity")
                    v=events(z,sr["member"]);identity=dict(condition=cond,design="fixed" if batch.endswith("fixed") else "candidate",case=key,policy=pol,modules=mods,mode=s["mode"],reserve=s["reserve"])
                    check(all(a.shape==(K,) and np.isfinite(a).all() for a in v.values()),"event arrays")
                    close([v["ens_kwh"].mean(),v["demand_kwh"].mean()],[sr["mean_gfm_ens_kwh"],sr["mean_gfl_ens_kwh"]],"prior summary")
                    close(100*(1-v["ens_kwh"].sum()/v["demand_kwh"].sum()),sr["energy_served_pct"],"prior served share")
                    monthly+=monthly_rows(v,month,identity)
                    vectors[(cond,identity["design"],key,pol)]=v
                    if batch.endswith("fixed") and s["mode"]=="RELEASE":
                        hb,hs,hr=hi[(cond,s["case"])]
                        check(hs["mode"]=="HOLD" and hs["modules"]==mods and hs["reserve"]==s["reserve"],"matched HOLD design")
                        hentry=(HOLD_BASE+hb+"/",hs,hr)
                        d,g,rs,re,rc=read_inputs(e,kva,mods);hd,hg,hsoc,he,hc=read_inputs(hentry,kva,mods)
                        check(np.array_equal(d,hd) and np.array_equal(g,hg) and np.array_equal(rc,hc) and np.array_equal(rc[:K].astype("datetime64[h]"),clock.astype("datetime64[h]")),"matched clock and resource")
                        if np.array_equal(rs,hsoc):
                            hv=v;err=0.;reuse_events+=K
                        else:
                            hv=vector(d,g,hsoc,kva,mods);err=independent(d,g,hsoc,kva,mods,hv);scalar_events+=K
                        hvec[(cond,key,pol)]=hv
                        delta=v["ens_kwh"]-hv["ens_kwh"]
                        row=dict(**identity,hold_sha256=hs["sha256"],release_sha256=s["sha256"],starts=K,
                            hold_mean_ens_kwh=float(hv["ens_kwh"].mean()),release_mean_ens_kwh=float(v["ens_kwh"].mean()),
                            mean_ens_change_kwh=float(delta.mean()),release_worse=int((delta>1e-8).sum()),release_better=int((delta< -1e-8).sum()),equal=int((abs(delta)<=1e-8).sum()),
                            hold_mean_start_soc_kwh=float(hsoc[:K].mean()),release_mean_start_soc_kwh=float(rs[:K].mean()),
                            hold_below_reserve_starts=int((hsoc[:K]<mods*5.12*s["reserve"]-1e-8).sum()),release_below_reserve_starts=int((rs[:K]<mods*5.12*s["reserve"]-1e-8).sum()),
                            hold_connected_exceedance_hours=hs["any_violation_hours"],release_connected_exceedance_hours=s["any_violation_hours"],scalar_max_error=err)
                        check(row["release_worse"]+row["release_better"]+row["equal"]==K,"paired classification")
                        reserve.append(row)
                        reserve_monthly += [dict(**identity,month=int(mm),hold=metrics(hv,month==mm),release=metrics(v,month==mm)) for mm in MONTHS]
                # Surplus-export witnesses only, from the independently published static island and causal recovery.
                name=batch+"/"+key.replace("|","_")+".json"
                data=json.loads(exact(B+name,pb["files"][name]));hashes[B+name]=pb["files"][name]
                e=pair[0];s=e[1];check(s["case"].endswith("SURPLUS_EXPORT") and data["annual_source_sha256"]==s["sha256"],"recovery source")
                d,g,starts,ends,clk=read_inputs(e,kva,mods)
                for event in data["events"]:
                    q=event["summary"];check(q in sb and q["case"]==s["case"] and q["condition"]==cond and q["modules"]==mods,"selected event identity")
                    check(len(event["island"])==24 and len(event["recovery"])==72,"trace length")
                    first=int(q["start_hour"])
                    for gap in (24,72):
                        j=first+24+gap
                        row=dict(condition=cond,design="fixed" if batch.endswith("fixed") else "candidate",case=key,modules=mods,selection=q["selection"],first_start=q["start_timestamp"],recovery_gap_hours=gap,first_island_ens_kwh=q["conditional_ens_kwh"])
                        if j+24>N:
                            repeat.append(dict(**row,status="CENSORED_YEAR_END"));continue
                        rec=event["recovery"][gap-1];check(rec["hour"]==j-1,"second start clock")
                        actual=float(rec["after"]);normal=float(starts[j]);close(normal,rec["normal_after"],"normal SOC counterfactual")
                        a=repeat_check(d[j:j+24],g[j:j+24],actual,kva,mods)
                        b=repeat_check(d[j:j+24],g[j:j+24],normal,kva,mods)
                        repeat.append(dict(**row,status="QUALIFIED_ENERGY_ONLY",second_start=str(clk[j]),actual_start_soc_kwh=actual,normal_start_soc_kwh=normal,second_actual_ens_kwh=a[0],second_normal_ens_kwh=b[0],second_ens_change_kwh=a[0]-b[0],second_demand_kwh=a[8],actual_full_prefix_hours=a[3],normal_full_prefix_hours=b[3],second_actual_end_soc_kwh=a[1],second_normal_end_soc_kwh=b[1]))
                print("FA57_CASE "+batch+" "+key,flush=True)
    check(len(monthly)==672 and len(reserve)==20 and len(reserve_monthly)==240 and len(repeat)==168 and scalar_events+reuse_events==174740,"campaign scope")
    # Common-clock monthly portfolios: both assignments, both routes, both policies, both conditions.
    portfolio=[]
    for cond in ("REFERENCE","SEVERE"):
        for ass in ("A0","A1"):
            for geo in ("star","mst"):
                for pol in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
                    keys=sorted(k for c,design,k,p in vectors if c==cond and design=="fixed" and p==pol and (k.startswith(ass+"|") or k.startswith("SHARED|92395|"+geo+"|")))
                    check(len(keys)==5,"portfolio inventory")
                    fixed=[vectors[(cond,"fixed",k,pol)] for k in keys]
                    candidate=[vectors.get((cond,"candidate",k,pol),v) for k,v in zip(keys,fixed)]
                    hold=[hvec.get((cond,k,pol),v) for k,v in zip(keys,fixed)]
                    solar=[pvectors[(cond,k)] for k in keys]
                    for design,vs in (("pv_only",solar),("hold",hold),("fixed",fixed),("candidate",candidate)):
                        agg=aggregate(vs)
                        portfolio+=monthly_rows(agg,month,dict(condition=cond,assignment=ass,geometry=geo,policy=pol,design=design))
    check(len(portfolio)==768,"portfolio month scope")
    check(len(hashes)==56,"source archive count")
    check(all(sum(1 for x in repeat if x["recovery_gap_hours"]==gap)==84 for gap in (24,72)),"repeat selection")
    return dict(method="Month of outage start; uniform starts, no weather-regime or probability claim. Matched HOLD/RELEASE identical hardware and reserve. Second outage energy-only after actual qualified first-island and recovery trace; same-clock uninterrupted SOC comparator; no second-island AC.",monthly=monthly,portfolio=portfolio,reserve=reserve,reserve_monthly=reserve_monthly,repeated=repeat,source_hashes=hashes,hold_scalar_events=scalar_events,hold_exact_reuse_events=reuse_events)
if __name__=="__main__":
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
    data=run();dump(out/"summary.json",data)
