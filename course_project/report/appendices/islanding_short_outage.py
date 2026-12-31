"""Duration sensitivity using qualified FA55A vectors and actual archived SOC.
Energy-only conditional ideal source. No AC/LP, no actual outage probabilities.
Scope: reference STAR, surplus export, five territories per A0/A1, 1/2/4/8 h.
Separate job, gated by conditional economic screening. 24h archive not rerun.
"""
import argparse, csv, hashlib, json, os, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
import fa55a as f
from islanding_economics import require,sha,close,write_json,write_csv

def duration_vector(d,g,s,kva,mods,h):
    old=(f.D,f.K)
    try:
        f.D=h;f.K=f.N-h+1
        v=f.vector(d,g,s,kva,mods)
    finally:f.D,f.K=old
    # The validated scalar initializes first to 24 for fully served starts;
    # normalize that sentinel to h in a shorter event.
    k=f.N-h+1
    want=np.column_stack([v[n] for n in f.FIELDS])
    x=np.asarray([f.scalar(d[j:j+h],g[j:j+h],s[j],kva,mods) for j in range(k)])
    x[:,3]=np.minimum(x[:,3],h)
    close(x,want,"independent scalar replay all starts")
    require((v["ens_kwh"]>=-1e-8).all() and (v["ens_kwh"]<=v["demand_kwh"]+1e-8).all(),"ENS bounds")
    return v,k,float(np.max(np.abs(x-want)))

def run(out,econ):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    pp=Path(econ);raw=pp.read_bytes();r=json.loads(raw)
    require(r["status"]=="PASS" and r["stage"]=="ISLANDING_ECONOMICS_R3" and r["execution_mode"]=="CI_GIT_BLOBS","qualification receipt")
    require(r["pipeline_id"]==os.environ["CI_PIPELINE_ID"] and r["source_commit"]==os.environ["CI_COMMIT_SHA"],"same pipeline and checkout")
    if not r["short_outage_gate"]["run_conditional_energy_sensitivity"]:
        write_json(out/"receipt.json",dict(status="SKIPPED_BY_ECONOMIC_GATE",pipeline_id=r["pipeline_id"],source_commit=r["source_commit"],economics_sha256=sha(raw),new_AC=0,new_LP=0,new_energy_events=0,files={}))
        return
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
    rows=[];terr=[];scalars=0;worst=0.;logical=0;reused=0;scenarios=[];nlog=0
    durations=(1,2,4,8)
    for h in durations:
        kstarts=f.N-h+1;vv={}
        for key in keys:
            kva,mods,mode=plan[key];d,g,s,hs,clock=inputs[key]
            for label,initial,m in (("PV-only",np.zeros(f.N),0),("Mixed RELEASE",s,mods),("HOLD",hs,mods)):
                reuse=label=="HOLD" and np.array_equal(s,hs)
                if reuse:
                    v=vv[(key,"Mixed RELEASE")];reused+=kstarts
                else:
                    v,n,e=duration_vector(d,g,initial,kva,m,h);scalars+=n;worst=max(worst,e)
                logical+=kstarts;vv[(key,label)]=v
                terr.append(dict(case=key,duration_h=h,configuration=label,starts=kstarts,kva=kva,modules=m,mean_demand_kWh=float(v["demand_kwh"].mean()),mean_ENS_kWh=float(v["ens_kwh"].mean()),full_starts=int((v["full_service_hours"]==h).sum()),exact_reuse=reuse))
        for a in ("A0","A1"):
            kk=[k for k in keys if k.startswith(a+"|") or k.startswith("SHARED|")]
            total=sum(vv[(k,"Mixed RELEASE")]["demand_kwh"] for k in kk)
            for label in ("GFL","PV-only","Mixed RELEASE","HOLD"):
                if label=="GFL":
                    ens=total.copy();full=np.zeros(kstarts,bool);prefix=np.zeros(kstarts)
                else:
                    vectors=[vv[(k,label)] for k in kk]
                    for k,v in zip(kk,vectors):close(v["demand_kwh"],vv[(k,"Mixed RELEASE")]["demand_kwh"],"same event demand")
                    ens=sum(v["ens_kwh"] for v in vectors);full=np.logical_and.reduce([v["full_service_hours"]==h for v in vectors]);prefix=np.minimum.reduce([v["first_unserved_hour"] for v in vectors])
                served=total-ens
                require(np.isfinite(served).all() and served.min()>=-1e-8 and (served<=total+1e-8).all(),"portfolio energy bound")
                require(np.all(ens[full]<=5e-8) and np.all(ens[~full]>1e-8),"simultaneous full-service classification")
                row=dict(assignment=a,duration_h=h,configuration=label,starts=kstarts,mean_demand_kWh=float(total.mean()),mean_served_kWh=float(served.mean()),mean_ENS_kWh=float(ens.mean()),served_pct=100*float(served.sum()/total.sum()),full_service_starts=int(full.sum()),full_service_share_pct=100*float(full.mean()),mean_continuous_full_h=float(prefix.mean()),p95_ENS_kWh=float(np.quantile(ens,.95)),worst_ENS_kWh=float(ens.max()))
                rows.append(row)
        print("SHORT_DURATION_PASS "+json.dumps(dict(hours=h,starts_per_portfolio=kstarts,independent_scalar_events=scalars,logical_events=logical)),flush=True)
    require(len(rows)==32 and len(terr)==108 and logical==scalars+reused,"scope")
    write_csv(out/"short_outage_portfolios.csv",rows);write_csv(out/"short_outage_territories.csv",terr)
    val=r["external_sources"]["values"];rel=r["reliability_sources"];crf=r["crf"];saidi=rel["saidi_hours_per_user"];saifi=rel["saifi_interruptions_per_user"]
    p2=saidi/saifi-1;require(0<p2<1,"illustrative mixture probability")
    for a in ("A0","A1"):
        for m in ("GFL","PV-only","Mixed RELEASE","HOLD"):
            by={x["duration_h"]:x for x in rows if x["assignment"]==a and x["configuration"]==m}
            for h in durations:
                x=by[h];n=saidi/h
                for tier,v in val.items():
                    value=n*x["mean_served_kWh"]*v
                    scenarios.append(dict(assignment=a,configuration=m,exposure=f"all_{h}h",assumed_event_count_per_year=n,assumed_hours_per_year=saidi,mean_annual_interrupted_kWh=n*x["mean_demand_kWh"],mean_annual_served_kWh=n*x["mean_served_kWh"],valuation=tier,COP_per_kWh=v,conditional_annual_value_COP=value,capital_ceiling_COP=value/crf))
            # Match both SAIDI and SAIFI with one possible 1h+2h mixture;
            # not a reconstructed EPM distribution, uniform start and no repeated-SOC interaction.
            d=saifi*((1-p2)*by[1]["mean_demand_kWh"]+p2*by[2]["mean_demand_kWh"])
            e=saifi*((1-p2)*by[1]["mean_served_kWh"]+p2*by[2]["mean_served_kWh"])
            for tier,v in val.items():
                scenarios.append(dict(assignment=a,configuration=m,exposure="illustrative_1h_2h_mix",assumed_event_count_per_year=saifi,assumed_hours_per_year=saidi,mean_annual_interrupted_kWh=d,mean_annual_served_kWh=e,valuation=tier,COP_per_kWh=v,conditional_annual_value_COP=e*v,capital_ceiling_COP=e*v/crf))
    write_csv(out/"short_outage_economics.csv",scenarios)
    plt.rcParams.update({"font.size":17,"axes.labelsize":18,"xtick.labelsize":16,"ytick.labelsize":16,"legend.fontsize":14,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    fig,ax=plt.subplots(figsize=(10.5,6.6),layout="constrained")
    for a,style in (("A0","-"),("A1","--")):
        for m,c in (("Mixed RELEASE","#14728c"),("HOLD","#b47a2c"),("PV-only","#79939c")):
            z=[x for x in rows if x["assignment"]==a and x["configuration"]==m]
            ax.plot([x["duration_h"] for x in z],[x["served_pct"] for x in z],style,marker="o",color=c,lw=2.8,label=a+" "+m)
    ax.set(title="Conditional energy service by outage duration",xlabel="Outage duration (hours)",ylabel="Energy served (%)",xticks=list(durations),ylim=(0,105))
    ax.legend(ncol=2,loc="lower left",frameon=True);ax.grid(axis="y",alpha=.22)
    fig.savefig(out/"short_outage_service.svg",bbox_inches="tight",facecolor="white",metadata={"Date":None});plt.close(fig)
    res=dict(status="PASS",stage="ISLANDING_SHORT_OUTAGE_ENERGY",pipeline_id=r["pipeline_id"],source_commit=r["source_commit"],economics_sha256=sha(raw),script_sha256=sha(Path(__file__).read_bytes()),annual_source_sha256=source_hashes,scope="reference STAR, surplus export, fixed hardware, actual qualified start SOC, ideal nominal 240 V unity PF source; not electrical island feasibility or actual outage probabilities",durations_h=list(durations),unique_territories=len(keys),new_energy_events=logical,independent_scalar_events=scalars,exact_HOLD_reuse_events=reused,max_scalar_abs_error=worst,new_AC=0,new_LP=0,mixture_fraction_2h=p2,rows=len(rows),scenario_rows=len(scenarios),files={p.name:{"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(out.iterdir())})
    write_json(out/"receipt.json",res)
    print("SHORT_OUTAGE_RECEIPT "+json.dumps(res,allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--economics-receipt",required=True);a=p.parse_args();run(a.output,a.economics_receipt)
