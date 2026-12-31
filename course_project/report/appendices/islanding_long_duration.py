"""Independent duration campaign: no outage-record, valuation or cost gate.
Qualified FA55A annual inputs; all eligible non-wrapping starts, vector recurrence;
independent deterministic scalar witnesses; no new AC/LP.
"""
import argparse,json,os,subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
import sys
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
import fa55a as f
from islanding_economics import require,sha,close,write_json,write_csv,csv_rows
PRIOR="course_project/results/islanding_economics_pipeline_3269471468/"
PRIOR_SHA="685124dd44ca9188b8f0fba20aa8ed832baa8052660a9e642e66266ab884f16d"
DURATIONS=(12,48,72,168,336,672)
def prior():
    def read(name):return subprocess.check_output(["git","show","HEAD:"+PRIOR+name],cwd=ROOT)
    raw=read("publication_manifest.json");require(sha(raw)==PRIOR_SHA,"prior publication")
    pm=json.loads(raw);require(pm["status"]=="PASS" and pm["pipeline_id"]=="3269471468","prior identity")
    def get(n):
        b=read(n);m=pm["files"][n];require(len(b)==m["bytes"] and sha(b)==m["sha256"],"prior file "+n);return b
    return json.loads(get("economics/receipt.json")),json.loads(get("short_outage/receipt.json")),get
def scalar_long(d,g,start,kva,mods):
    # Independently chronological, first-service sentinel is actual duration.
    cap=mods*5.12;floor=.2*cap;port=min(mods*50*44.8/1000,120*44.8/1000,3 if kva==3 else float("inf"))
    limit=min(float(kva),20.8*.240);s=float(start);low=s
    ens=charge=discharge=spill=total=solar=0.;first=len(d);full=0
    for hour,(demand,pv) in enumerate(zip(d,g)):
        direct_ac=min(float(demand),limit,.95*float(pv))
        surplus=max(0.,float(pv)-direct_ac/.95)
        c=min(surplus,port,max(0.,cap-s)/f.ETA)
        b=min(port,max(0.,s-floor)*f.ETA,max(0.,min(float(demand),limit)-direct_ac)/.95)
        lost=max(0.,float(demand)-direct_ac-.95*b)
        s+=c*f.ETA-b/f.ETA;low=min(low,s)
        ens+=lost;charge+=c;discharge+=b;spill+=surplus-c;total+=float(demand);solar+=float(pv)
        if lost>1e-8:first=min(first,hour)
        else:full+=1
    return (ens,s,low,first,full,charge,discharge,spill,total,solar)
def duration_vector(d,g,s,kva,mods,h):
    old=(f.D,f.K);k=f.N-h+1
    try:
        f.D=h;f.K=k;v=f.vector(d,g,s,kva,mods)
    finally:f.D,f.K=old
    # Vector invariants apply to all starts. Independent scalar witnesses:
    # 97 uniformly spaced starts, plus extremes of every result field and start SOC.
    witness=set(np.linspace(0,k-1,97,dtype=int))
    for arr in [s[:k],*(v[n] for n in f.FIELDS)]:
        witness.update((int(np.argmin(arr)),int(np.argmax(arr))))
    ii=np.array(sorted(witness))
    x=np.asarray([scalar_long(d[j:j+h],g[j:j+h],s[j],kva,mods) for j in ii])
    want=np.column_stack([v[n][ii] for n in f.FIELDS])
    close(x,want,"independent long-duration scalar witnesses",1e-7)
    require((v["ens_kwh"]>=-1e-8).all() and (v["ens_kwh"]<=v["demand_kwh"]+1e-8).all(),"ENS bounds")
    return v,k,len(ii),float(np.max(np.abs(x-want)))
def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    r,prev,get=prior()
    cond,design=f.inventory("reference_fixed");require(cond=="REFERENCE","condition")
    available=f.resources();hi=f.hold_inventory();plan={};inputs={};source_hashes={}
    keys=sorted(k for k in design if not k.startswith("SHARED|92395|mst|"))
    require(len(keys)==9 and "SHARED|92395|star|ID_ALTERNATE" in keys,"reference STAR nine unique territories")
    for key in keys:
        kva,mods,pair=design[key];entry=pair[0];s=entry[1]
        require(s["case"]==key+"|SURPLUS_EXPORT" and s["condition"]=="REFERENCE","surplus export identity")
        d,g,soc,end,clock=f.load_inputs(entry,kva,mods,available)
        source_hashes[key+"|mixed"]=s["sha256"]
        if s["mode"]=="RELEASE":
            hb,hs,hr=hi[(cond,s["case"])]
            require(hs["mode"]=="HOLD" and hs["modules"]==mods and hs["reserve"]==s["reserve"],"matched HOLD source")
            hd,hg,hsoc,he,hc=f.load_inputs((f.HOLD_BASE+hb+"/",hs,hr),kva,mods,available)
            require(np.array_equal(d,hd) and np.array_equal(g,hg) and np.array_equal(clock,hc),"HOLD exact demand/resource/clock")
            source_hashes[key+"|hold"]=hs["sha256"]
        else:
            require(s["mode"]=="HOLD","normal mode");hsoc=soc;source_hashes[key+"|hold"]=s["sha256"]
        plan[key]=(kva,mods,s["mode"]);inputs[key]=(d,g,soc,hsoc,clock)
    for a in ("A0","A1"):
        kk=[k for k in keys if k.startswith(a+"|") or k.startswith("SHARED|")]
        require(len(kk)==5 and sum(plan[k][0] for k in kk)==23,"five territory portfolio")
        d=sum(inputs[k][0] for k in kk);close(d.sum(),r["annual_community_kWh"],"annual portfolio load",1e-6);close(d.max(),r["annual_peak_kW"],"peak load")

    require(source_hashes==prev["annual_source_sha256"],"exact qualified short-outage input identity")
    rows=[];terr=[];months=[];witnesses=0;worst=0.;logical=0;reused=0;vector_events=0
    for h in DURATIONS:
        kstarts=f.N-h+1;vv={}
        for key in keys:
            kva,mods,mode=plan[key];d,g,s,hs,clock=inputs[key]
            for label,initial,m in (("PV-only",np.zeros(f.N),0),("Mixed RELEASE",s,mods),("HOLD",hs,mods)):
                reuse=label=="HOLD" and np.array_equal(s,hs)
                if reuse:
                    v=vv[(key,"Mixed RELEASE")];reused+=kstarts
                else:
                    v,n,nw,e=duration_vector(d,g,initial,kva,m,h)
                    witnesses+=nw;vector_events+=n;worst=max(worst,e)
                logical+=kstarts;vv[(key,label)]=v
                terr.append(dict(case=key,duration_h=h,configuration=label,starts=kstarts,kva=kva,modules=m,mean_demand_kWh=float(v["demand_kwh"].mean()),mean_ENS_kWh=float(v["ens_kwh"].mean()),mean_start_SOC_kWh=float(initial[:kstarts].mean()),mean_end_SOC_kWh=float(v["end_soc_kwh"].mean()),mean_min_SOC_kWh=float(v["min_soc_kwh"].mean()),mean_spilled_PV_DC_kWh=float(v["spill_dc_kwh"].mean()),full_starts=int((v["full_service_hours"]==h).sum()),exact_reuse=reuse))
        for a in ("A0","A1"):
            kk=[k for k in keys if k.startswith(a+"|") or k.startswith("SHARED|")]
            total=sum(vv[(k,"Mixed RELEASE")]["demand_kwh"] for k in kk)
            month=inputs[kk[0]][4][:kstarts].astype("datetime64[M]")
            for label in ("GFL","PV-only","Mixed RELEASE","HOLD"):
                if label=="GFL":
                    ens=total.copy();full=np.zeros(kstarts,bool);prefix=np.zeros(kstarts)
                else:
                    vectors=[vv[(k,label)] for k in kk]
                    for k,v in zip(kk,vectors):close(v["demand_kwh"],vv[(k,"Mixed RELEASE")]["demand_kwh"],"same demand")
                    ens=sum(v["ens_kwh"] for v in vectors);full=np.logical_and.reduce([v["full_service_hours"]==h for v in vectors]);prefix=np.minimum.reduce([v["first_unserved_hour"] for v in vectors])
                served=total-ens
                require(np.isfinite(served).all() and served.min()>=-1e-8 and (served<=total+1e-8).all() and (total>0).all(),"portfolio energy bound")
                require(np.all(ens[full]<=5e-8) and np.all(ens[~full]>1e-8),"full service classification")
                pct=100*served/total
                rows.append(dict(assignment=a,duration_h=h,configuration=label,starts=kstarts,mean_demand_kWh=float(total.mean()),mean_served_kWh=float(served.mean()),mean_ENS_kWh=float(ens.mean()),served_pct=100*float(served.sum()/total.sum()),full_service_starts=int(full.sum()),full_service_share_pct=100*float(full.mean()),mean_continuous_full_h=float(prefix.mean()),p95_ENS_kWh=float(np.quantile(ens,.95)),worst_ENS_kWh=float(ens.max()),p05_served_event_pct=float(np.quantile(pct,.05)),median_served_event_pct=float(np.median(pct)),p95_served_event_pct=float(np.quantile(pct,.95)),mean_ENS_kWh_per_day=float(ens.mean()*24/h)))
                for m in np.unique(month):
                    sel=month==m;months.append(dict(assignment=a,duration_h=h,configuration=label,start_month=str(m),starts=int(sel.sum()),mean_served_kWh=float(served[sel].mean()),mean_ENS_kWh=float(ens[sel].mean()),served_pct=100*float(served[sel].sum()/total[sel].sum()),full_service_share_pct=100*float(full[sel].mean())))
        print("LONG_DURATION_PASS "+json.dumps(dict(hours=h,starts_per_portfolio=kstarts,logical_events=logical,independent_scalar_witnesses=witnesses)),flush=True)
    require(len(rows)==len(DURATIONS)*8 and len(terr)==len(DURATIONS)*27 and logical==vector_events+reused,"scope")
    write_csv(out/"long_outage_portfolios.csv",rows);write_csv(out/"long_outage_territories.csv",terr);write_csv(out/"long_outage_months.csv",months)
    combined=[]
    for z in csv_rows(get("short_outage/short_outage_portfolios.csv")):
        combined.append(dict(assignment=z["assignment"],duration_h=int(z["duration_h"]),configuration=z["configuration"],starts=int(z["starts"]),mean_demand_kWh=float(z["mean_demand_kWh"]),mean_served_kWh=float(z["mean_served_kWh"]),served_pct=float(z["served_pct"]),full_service_share_pct=float(z["full_service_share_pct"]),evidence="R3 short replay"))
    for z in csv_rows(get("economics/outage_24h_readback.csv")):
        if z["configuration"]=="Larger mixed":continue
        combined.append(dict(assignment=z["assignment"],duration_h=24,configuration=z["configuration"],starts=8737,mean_demand_kWh=float(z["mean_demand_kWh"]),mean_served_kWh=float(z["mean_served_kWh_per_24h_start"]),served_pct=float(z["served_pct"]),full_service_share_pct=0.0,evidence="R3 exact qualified 24h readback"))
    for z in rows:
        combined.append(dict(assignment=z["assignment"],duration_h=z["duration_h"],configuration=z["configuration"],starts=z["starts"],mean_demand_kWh=z["mean_demand_kWh"],mean_served_kWh=z["mean_served_kWh"],served_pct=z["served_pct"],full_service_share_pct=z["full_service_share_pct"],evidence="new duration energy replay"))
    combined.sort(key=lambda z:(z["duration_h"],z["assignment"],z["configuration"]))
    require(len(combined)==88,"combined 11 durations")
    write_csv(out/"duration_comparison.csv",combined)
    plt.rcParams.update({"font.size":17,"axes.labelsize":18,"xtick.labelsize":14,"ytick.labelsize":16,"legend.fontsize":13,"svg.fonttype":"none"})
    fig,ax=plt.subplots(2,1,figsize=(10,10),sharex=True,layout="constrained")
    for a,style in (("A0","-"),("A1","--")):
        for mode,c in (("Mixed RELEASE","#14728c"),("HOLD","#b47a2c"),("PV-only","#79939c")):
            z=[q for q in combined if q["assignment"]==a and q["configuration"]==mode]
            for axis,key in zip(ax,("served_pct","full_service_share_pct")):
                axis.plot([q["duration_h"] for q in z],[q[key] for q in z],style,marker="o",color=c,lw=2.4,label=a+" "+mode)
    for axis,label in zip(ax,("Mean energy served (%)","Fully served starts (%)")):
        axis.set(xscale="log",ylabel=label,ylim=(-1,101));axis.grid(axis="y",alpha=.22)
    ax[0].legend(ncol=2);ax[1].set(xlabel="Outage duration (hours; logarithmic scale)",xticks=[1,2,4,8,12,24,48,72,168,336,672],xticklabels=["1","2","4","8","12","24","48","72","168","336","672"])
    fig.savefig(out/"duration_comparison.svg",facecolor="white",metadata={"Date":None});plt.close(fig)
    res=dict(status="PASS",stage="ISLANDING_DURATION_ENERGY",pipeline_id=os.environ["CI_PIPELINE_ID"],source_commit=os.environ["CI_COMMIT_SHA"],prior_manifest_sha256=PRIOR_SHA,annual_source_sha256=source_hashes,script_sha256=sha(Path(__file__).read_bytes()),new_duration_h=list(DURATIONS),logical_energy_events=logical,independent_vector_events=vector_events,exact_HOLD_reuse_events=reused,independent_scalar_witnesses=witnesses,max_scalar_abs_error=worst,new_AC=0,new_LP=0,no_outage_records_required=True,scope="single imposed outage; hourly energy envelope, fixed reference STAR/SURPLUS_EXPORT, actual historical start SOC, all windows wholly within frozen 2025; no assumed actual outage frequency or device protection feasibility",files={p.name:{"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(out.iterdir())})
    write_json(out/"receipt.json",res);print("DURATION_RECEIPT "+json.dumps(res,allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);run(p.parse_args().output)
