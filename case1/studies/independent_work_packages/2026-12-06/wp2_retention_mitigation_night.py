"""WP2.4c.7b: bounded night energy redistribution, three approved factor cells."""
from __future__ import annotations
import json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,read_frame,signed,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_mitigation_fixed import REF as L_REF,PARENT as L_DIR,MAN_SHA as L_SHA,F_REF,F_DIR,F_SHA,TIMES
from wp2_retention_factorial import compare,EXPECTED
from wp2_retention_cross_annual import subset,strict,KEYS
from wp2_retention_p_region import refine,key,GRID,CAP,selftest
from wp2_retention_joint_correction import runs
from wp2_retained_dispatch import metrics,load_existing_pypsa_model
REF="230c9d4be2d241d0177b39c484843448594c447c"
PARENT=BASE+"retention_mitigation_fixed/pipeline_3168105636/"
MAN_SHA="d5ce4d998b5a1ef79a6ca0f089d6260a2d0bb7c4b9eddc3b64bb097e5010eb0a"
MODE="wp2-retention-mitigation-night"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","regions.csv","windows.csv","hourly.csv","annual_energy_summary.csv","receipt.json")
FACTORS=((.95,1.),(.98,1.3),(1.,1.6))
DATES=sorted({t[:10] for t in TIMES})
def allocate(base,lo,hi):
    base=np.array(base,dtype=float);lo=np.array(lo,dtype=float);hi=np.array(hi,dtype=float)
    total=float(base.sum())
    if total<lo.sum()-1e-8 or total>hi.sum()+1e-8:return None
    p=np.clip(base,lo,hi)
    residual=total-float(p.sum())
    for i in sorted(range(len(p)),key=lambda i:(-(hi[i]-p[i] if residual>=0 else p[i]-lo[i]),i)):
        if abs(residual)<=1e-10:break
        dp=min(residual,hi[i]-p[i]) if residual>0 else -min(-residual,p[i]-lo[i])
        p[i]+=dp;residual-=dp
    require(abs(total-p.sum())<1e-8 and np.all(p>=lo-1e-8) and np.all(p<=hi+1e-8),"Window allocation")
    return p
def produce():
    pipeline=gate();selftest()
    require(np.max(np.abs(allocate([1.,2.],[1.5,0.],[2.,2.])-np.array([1.5,1.5])))<1e-9 and allocate([1.,1.],[2.,2.],[3.,3.]) is None,"Allocation selftest")
    v6,ids,trace,_,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw["B5"].battery_power_dc_kw for h in hw.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3168105636",3)
    lm=get_manifest(L_REF,L_DIR,L_SHA,"3166175018",7)
    fm=get_manifest(F_REF,F_DIR,F_SHA,"3164703368",4)
    fixed=frame(REF,PARENT,m,"sample.csv");archive=frame(F_REF,F_DIR,fm,"probes.csv")
    require(len(fixed)==162 and len(archive)==1146,"Archive scope")
    energy={}
    for g in GROUPS:
        path=L_DIR+g+"_R70_hourly.csv";x=read_frame(signed(L_REF,path,lm["files"][path]["sha256"]))
        _,x=metrics(x,g,.7,hw[g],model,"PRIOR",0);energy[g]=x
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];regions=[];windows=[];hourly=[];annual=[]
    counts=dict(new_scan=0,reuse_scan=0,new_trial=0,reuse_trial=0,regression_AC=0)
    for pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        a=archive[(archive.pf==pf)&(archive.length_factor==length)]
        f=fixed[(fixed.pf==pf)&(fixed.length_factor==length)]
        require(len(f)==18,"Fixed factor evidence")
        def solve(t,p):
            r=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,0.,.25,9,"pvbess",pp)
            require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"P identity")
            if r["status"]=="CONVERGED":require(abs(float(r["q_selected_kvar"]))<1e-10,"Night Q")
            return subset(r)
        t0=pd.Timestamp(EXPECTED[0])
        z=a[(a.timestamp_lst==str(t0))&(a.inverter_ac_kw.abs()<1e-10)]
        require(len(z)==1,"Regression source");compare(v6.solve_ac_hour(net,meta,terr,t0,trace.loc[t0],pf,0.,8.,0.,.25,9,"pvbess",pp),z.iloc[0].to_dict());counts["regression_AC"]+=1
        finals={g:x.copy() for g,x in energy.items()}
        for date in DATES:
            ts=pd.date_range(date+" 18:00:00",periods=6,freq="h")
            caches={};bounds_by_time={};previous={}
            for t in ts:
                d=float(trace.loc[t].sum())
                cap=min(d,8.,model.ETA_INV*hw["B5"].battery_power_dc_kw*model.ETA_BAT)
                for g,x in energy.items():
                    require(abs(float(x.at[t,"demand_kw"])-d)<1e-6 and abs(float(x.at[t,"pv_dc_available_kw"]))<1e-9 and abs(float(x.at[t,"pv_dc_generated_kw"]))<1e-9 and abs(float(x.at[t,"battery_charge_dc_kw"]))<1e-9,"Night only")
                    require(abs(float(x.at[t,"inverter_ac_kw"])-model.ETA_INV*float(x.at[t,"battery_discharge_dc_kw"]))<1e-8,"Night energy")
                qs=[float(x.at[t,"pcc_q_kvar_proxy"]) for x in energy.values()]
                require(max(qs)-min(qs)<1e-9 and abs(qs[0])<=5.,"Signed proxy")
                proxy=max(0.,d-np.sqrt(max(0.,25.-qs[0]**2)))
                cache={};evidence={}
                def add(p,w,origin):
                    k=key(p)
                    require(-1e-8<=k<=cap+1e-6 and abs(float(w["inverter_ac_kw"])-k)<1e-8,"Probe range")
                    if k in cache:return
                    cache[k]=dict(status=w["status"],ac_feasible=strict(w))
                    evidence[k]=(subset(w),origin)
                aa=a[a.timestamp_lst==str(t)]
                for w in aa.to_dict("records"):add(w["inverter_ac_kw"],w,"SIGNED_FACTORIAL")
                ff=f[f.timestamp_lst==str(t)]
                for w in ff.to_dict("records"):add(w["inverter_ac_kw"],w,"SIGNED_FIXED")
                def ev(p,origin):
                    k=key(p)
                    if k in cache:return
                    require(len(cache)<CAP,"Sample cap")
                    w=solve(t,k);counts["new_scan"]+=1;add(k,w,"NEW_AC_"+origin)
                if not len(aa):
                    for pp0 in np.linspace(0,cap,GRID):ev(pp0,"GRID")
                if proxy<=cap+1e-8:ev(min(proxy,cap),"PROXY_BOUND")
                for g,x in energy.items():
                    pp0=float(x.at[t,"inverter_ac_kw"]);ev(pp0,"FIXED_P")
                    w=evidence[key(pp0)][0]
                    if len(ff):
                        ww=ff[ff.group==g].iloc[0].to_dict()
                        require(strict(w)==strict(ww) and abs(float(w["min_v_pu"])-float(ww["min_v_pu"]))<1e-8,"Fixed point parity")
                    previous[g,t]=w
                unresolved=refine(cache,ev)
                rr=runs(cache,lambda w:bool(w["ac_feasible"]))
                # Do not bridge disjoint sampled components. Intersect with legacy proxy.
                rr=[(max(run[0],proxy),run[-1]) for run in rr if run[-1]>=proxy-1e-10]
                rr=[(lo,hi) for lo,hi in rr if lo<=hi]
                chosen=max(rr,key=lambda v:(v[1]-v[0],-v[0])) if rr else None
                bounds_by_time[t]=chosen;caches[t]=evidence
                for k,(w,origin) in sorted(evidence.items()):
                    counts["reuse_scan"]+=int(not origin.startswith("NEW_AC_"))
                    probes.append(dict(pf=pf,length_factor=length,evidence_origin=origin,strict_nominal=strict(w),**w))
                regions.append(dict(pf=pf,length_factor=length,timestamp_lst=str(t),sample_count=len(cache),strict_count=sum(bool(w["ac_feasible"]) for w in cache.values()),components=len(rr),proxy_min_kw=proxy,chosen_min_kw=chosen[0] if chosen else None,chosen_max_kw=chosen[1] if chosen else None,unresolved_transitions=unresolved))
            for g,x in energy.items():
                base=x.loc[ts,"inverter_ac_kw"].to_numpy().copy()
                old=[previous[g,t] for t in ts];prior_fail=sum(not strict(w) for w in old)
                opts=[bounds_by_time[t] for t in ts]
                lo=[v[0] for v in opts] if all(v is not None for v in opts) else None
                hi=[v[1] for v in opts] if lo is not None else None
                trial=base.copy();test=old;accepted=False
                status="ALREADY_PASSING" if not prior_fail else "NO_SAMPLED_CORRIDOR"
                if prior_fail and lo is not None:
                    candidate=allocate(base,lo,hi)
                    if candidate is None:status="OUTSIDE_SELECTED_ENERGY_CORRIDOR"
                    else:
                        trial=candidate;test=[]
                        for t,pp0 in zip(ts,trial):
                            match=next((w for k,(w,o) in caches[t].items() if abs(k-pp0)<=1e-10),None)
                            if match is not None:counts["reuse_trial"]+=1;w=match
                            else:counts["new_trial"]+=1;w=solve(t,float(pp0))
                            test.append(w)
                        accepted=all(strict(w) for w in test)
                        status="AC_VALIDATED_TRANSFER" if accepted else "REJECTED_EXACT_AC_TRIAL"
                final=trial if accepted else base
                final_ac=test if accepted else old
                delta=final-base
                require(abs(delta.sum())<1e-8,"Night energy neutrality")
                before_soc=float(x.at[ts[0]-pd.Timedelta(hours=1),"physical_soc_fraction"])
                after_soc=float(x.at[ts[-1],"physical_soc_fraction"])
                cap=.7*hw[g].battery_modules*5.12
                final_soc=before_soc-np.cumsum(final)/(model.ETA_INV*model.ETA_BAT*cap)
                require(min(final_soc)>=.2-1e-7 and max(final_soc)<=1.+1e-7 and abs(final_soc[-1]-after_soc)<1e-7,"Window SOC closure")
                y=finals[g]
                for i,t in enumerate(ts):
                    dp=float(delta[i])
                    y.at[t,"inverter_ac_kw"]+=dp;y.at[t,"battery_discharge_dc_kw"]+=dp/model.ETA_INV
                    y.at[t,"grid_import_kw"]-=dp;y.at[t,"pcc_p_kw"]-=dp
                    y.at[t,"pcc_kva_proxy"]=float(np.hypot(y.at[t,"pcc_p_kw"],y.at[t,"pcc_q_kvar_proxy"]))
                    y.at[t,"battery_soc_usable_kwh"]-=float(delta[:i+1].sum())/(model.ETA_INV*model.ETA_BAT)
                    hourly.append(dict(pf=pf,length_factor=length,group=g,timestamp_lst=str(t),window_status=status,prior_p_kw=base[i],trial_p_kw=trial[i],final_p_kw=final[i],prior_soc=float(x.at[t,"physical_soc_fraction"]),final_soc=final_soc[i],prior_strict=strict(old[i]),trial_strict=strict(test[i]),final_strict=strict(final_ac[i]),**{"prior_"+k:old[i][k] for k in KEYS if k not in ("timestamp_lst","inverter_ac_kw")},**{"trial_"+k:test[i][k] for k in KEYS if k not in ("timestamp_lst","inverter_ac_kw")},**{"final_"+k:final_ac[i][k] for k in KEYS if k not in ("timestamp_lst","inverter_ac_kw")}))
                windows.append(dict(pf=pf,length_factor=length,group=g,date=date,status=status,accepted=accepted,prior_failed_hours=prior_fail,final_failed_hours=sum(not strict(w) for w in final_ac),trial_failed_hours=sum(not strict(w) for w in test),energy_budget_kwh=float(base.sum()),selected_min_sum_kwh=sum(lo) if lo is not None else None,selected_max_sum_kwh=sum(hi) if hi is not None else None,shifted_kwh=float(np.maximum(delta,0).sum()),start_soc=before_soc,end_soc=after_soc))
            print("WP2_MITIGATION_NIGHT_PROGRESS "+str((pf,length,date,counts)),flush=True)
        for g,y in finals.items():
            prior,_=metrics(energy[g],g,.7,hw[g],model,"PRIOR",0)
            met,y=metrics(y,g,.7,hw[g],model,"LOCAL_NIGHT_TRANSFER",0,prior)
            for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
                require(abs(met[k]-prior[k])<1e-6,"Annual energy neutrality "+k)
            annual.append(dict(pf=pf,length_factor=length,group=g,changed_p_hours=int((abs(y.inverter_ac_kw-energy[g].inverter_ac_kw)>1e-8).sum()),annual_import_kwh=met["annual_import_kwh"],annual_total_usd_historical=met["annual_total_usd_historical"],curtailment_kwh=met["curtailment_kwh"],store_throughput_kwh=met["store_throughput_kwh"],max_store_residual_kwh=met["max_store_residual_kwh"],min_soc_fraction=met["min_soc_fraction"],max_soc_fraction=met["max_soc_fraction"]))
    require(len(regions)==72 and len(windows)==36 and len(hourly)==216 and len(annual)==9 and counts["regression_AC"]==3 and len(probes)==counts["new_scan"]+counts["reuse_scan"]<=72*CAP and counts["new_trial"]+counts["reuse_trial"]<=216,"Bounded scope")
    require(all(w["final_failed_hours"]<=w["prior_failed_hours"] for w in windows),"No deterioration")
    for n,z in (("probes.csv",probes),("regions.csv",regions),("windows.csv",windows),("hourly.csv",hourly),("annual_energy_summary.csv",annual)):
        pd.DataFrame(z).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_MITIGATION_NIGHT_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,regions=72,windows=36,hourly_rows=216,energy_summaries=9,probe_rows=len(probes),new_AC_case_hours=counts["new_scan"]+counts["new_trial"]+3,new_LP=0,annual_AC_verified=False,**counts,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_MITIGATION_NIGHT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_MITIGATION_NIGHT_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["regions"]==72 and r["windows"]==36 and r["hourly_rows"]==216 and r["energy_summaries"]==9 and r["new_LP"]==0 and r["regression_AC"]==3 and r["probe_rows"]==r["new_scan"]+r["reuse_scan"]<=4608 and r["new_trial"]+r["reuse_trial"]<=216 and r["new_AC_case_hours"]==r["new_scan"]+r["new_trial"]+3<=4827 and not r["annual_AC_verified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
