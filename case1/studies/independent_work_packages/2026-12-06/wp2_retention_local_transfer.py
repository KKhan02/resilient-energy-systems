"""WP2.4c.6j: bounded Sep 9 local energy transfer; no annual LP."""
from __future__ import annotations
import io,json,os,sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference,read_frame,signed
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,ENERGY,EXTRA
from wp2_retention_cross_annual import FACTORS,subset,strict,CLOCK_STR
from wp2_retention_joint_correction import C_REF,C_DIR,C_SHA,regression
from wp2_retention_joint_annual import REF as J_REF,PARENT as J_DIR,MAN_SHA as J_SHA
REF="15b1c3a68f815388ab99c6dc649404a2b4de8fb2"
PARENT=BASE+"retention_joint_annual/pipeline_3165703128/"
MAN_SHA="fe575f623f0cb2098cf88cacdafdc85ad05b6407f3b2d2e8132d545c082131e1"
MODE="wp2-retention-local-transfer"
ART=ROOT/"remote-research"/MODE
ENAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)
NAMES=ENAMES+("probes.csv","delta_ac.csv","summary.csv","receipt.json")
T=pd.Timestamp("2025-09-09 18:00:00")
D=[T-pd.Timedelta(hours=1),T-pd.Timedelta(hours=2)]
def produce():
    pipeline=gate();v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw={g:reference(g)[1] for g in GROUPS}
    m=get_manifest(REF,PARENT,MAN_SHA,"3165703128",5)
    jm=get_manifest(J_REF,J_DIR,J_SHA,"3165409291",8)
    cm=get_manifest(C_REF,C_DIR,C_SHA,"3165236117",5)
    parent={n:frame(REF,PARENT,m,n+"_annual.csv") for n,_,_ in FACTORS}
    previous={n:frame(C_REF,C_DIR,cm,n+"_annual.csv") for n,_,_ in FACTORS}
    failures=frame(REF,PARENT,m,"failures.csv")
    require(len(failures)==18 and set(failures[failures.prior_strict_nominal].timestamp_lst)=={str(T)},"Failure identities")
    prior={};energy={}
    for g in GROUPS:
        path=J_DIR+g+"_R70_hourly.csv";x=read_frame(signed(J_REF,path,jm["files"][path]["sha256"]))
        _,x=metrics(x,g,.7,hw[g],model,"PRIOR",0);energy[g]=x
        require(float(x.at[T,"pv_dc_available_kw"])<=1e-9 and float(x.loc[T-pd.Timedelta(hours=3),"physical_soc_fraction"])>=1-1e-9,"Full SOC and night target")
        for n in parent:
            z=parent[n][parent[n].group.eq(g)].set_index("timestamp_lst",drop=False)
            require(z.index.tolist()==CLOCK_STR and np.max(np.abs(z.dispatch_p_kw.to_numpy()-x.inverter_ac_kw.to_numpy()))<=1e-10,"Prior chronology and P")
            prior[n,g]=z
    import pandapower as pp
    from run_epm_validation import build_net
    nets={}
    for n,pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        nets[n]=(pf,terr,net,meta)
    cache={};probes=[];new=0
    def solve(n,t,p):
        pf,terr,net,meta=nets[n]
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,float(energy["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
    for n in parent:
        w=prior[n,"B5"].loc[str(T)].to_dict()
        regression(solve(n,T,float(w["inverter_ac_kw"])),w)
    def ev(n,t,p):
        nonlocal new
        k=(n,str(t),round(float(p),10))
        if k not in cache:
            require(new<44,"New AC cap")
            r=solve(n,t,p);new+=1
            require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"P identity")
            cache[k]=subset(r);probes.append(dict(network=n,strict_nominal=strict(r),**subset(r)))
        return cache[k]
    # B5 reachability is restricted to conserving discharge at 16/17, leaving 19 onward unchanged.
    x=energy["B5"];start=float(x.at[T,"inverter_ac_kw"])
    donor_cap=sum(float(x.at[t,"battery_discharge_dc_kw"])*model.ETA_INV for t in D)
    cap=min(start+donor_cap,float(x.at[T,"demand_kw"]))
    grid=np.linspace(start,cap,17)
    pairs=[]
    for p in grid:
        rr={n:ev(n,T,float(p)) for n in parent}
        if all(strict(w) for w in rr.values()):pairs.append(float(p))
    selected={"B5":min(pairs) if pairs else None,"B6":float(previous["severe"].loc[(previous["severe"].group=="B6")&(previous["severe"].timestamp_lst==str(T)),"dispatch_p_kw"].iloc[0]),"B7":None}
    delta=[];summary=[]
    ART.mkdir(parents=True,exist_ok=False)
    for g in GROUPS:
        base=energy[g];before,_=metrics(base,g,.7,hw[g],model,"PRIOR",0)
        candidate=base.copy();targets={};accepted=False;reason="UNCHANGED_B7"
        p=selected[g]
        if g=="B5" and p is None:reason="NO_JOINT_WITNESS_IN_LOCAL_REACHABLE_SAMPLE"
        elif p is not None:
            need=p-float(base.at[T,"inverter_ac_kw"]);remaining=need
            targets[T]=p
            for t in D:
                take=min(remaining,float(base.at[t,"battery_discharge_dc_kw"])*model.ETA_INV)
                if take>1e-10:targets[t]=float(base.at[t,"inverter_ac_kw"])-take;remaining-=take
            require(remaining<=1e-8 and need>0,"Local donor energy")
            changes={t:v-float(base.at[t,"inverter_ac_kw"]) for t,v in targets.items()}
            require(abs(sum(changes.values()))<1e-8,"Net transfer")
            # Update only changed power and intermediate SOC; preserve all other hours.
            for t,dp in changes.items():
                candidate.at[t,"inverter_ac_kw"]+=dp
                candidate.at[t,"battery_discharge_dc_kw"]+=dp/model.ETA_INV
                candidate.at[t,"grid_import_kw"]-=dp
                candidate.at[t,"pcc_p_kw"]-=dp
                candidate.at[t,"pcc_kva_proxy"]=float(np.hypot(candidate.at[t,"pcc_p_kw"],candidate.at[t,"pcc_q_kvar_proxy"]))
            for t in pd.date_range(min(changes),T,freq="h"):
                candidate.at[t,"battery_soc_usable_kwh"]-=sum(dp for tt,dp in changes.items() if tt<=t)/(model.ETA_INV*model.ETA_BAT)
            met,candidate=metrics(candidate,g,.7,hw[g],model,"LOCAL_TRANSFER",0,before)
            for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
                require(abs(met[k]-before[k])<1e-6,"Energy neutrality "+k)
            trial=[]
            for n in parent:
                for t,v in sorted(targets.items()):
                    if g=="B6" and t==T:
                        w=previous[n][(previous[n].group==g)&(previous[n].timestamp_lst==str(T))].iloc[0].to_dict()
                        require(abs(float(w["inverter_ac_kw"])-v)<1e-10 and strict(w),"Exact prior witness")
                        r=subset(w);origin="REUSED_PRIOR_WITNESS"
                    else:r=ev(n,t,v);origin="LOCAL_PROBE"
                    trial.append(dict(network=n,group=g,prior_strict_nominal=strict(prior[n,g].loc[str(t)].to_dict()),strict_nominal=strict(r),evidence_origin=origin,**r))
            accepted=all(w["strict_nominal"] for w in trial)
            reason="LOCAL_TRANSFER_ACCEPTED" if accepted else "LOCAL_DONOR_OR_TARGET_FAILED"
            for w in trial:delta.append(dict(accepted=accepted,**w))
        final=candidate if accepted else base
        met,final=metrics(final,g,.7,hw[g],model,reason,0,before)
        final.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        for n in parent:
            z=prior[n,g];bad=int((~z.strict_nominal).sum());rescued=sum(w["network"]==n and w["group"]==g and w["accepted"] and not w["prior_strict_nominal"] and w["strict_nominal"] for w in delta)
            summary.append(dict(group=g,network=n,status=reason,accepted=accepted,annual_rows=8760,prior_failures=bad,rescued=rescued,new_failures=0,annual_failures=bad-rescued,changed_p_hours=len(targets) if accepted else 0,annual_import_kwh=met["annual_import_kwh"],annual_total_usd_historical=met["annual_total_usd_historical"],b5_local_reachable_ceiling_kw=cap,b5_joint_witnesses=len(pairs)))
    pd.DataFrame(probes).to_csv(ART/"probes.csv",index=False,lineterminator="\n")
    pd.DataFrame(delta,columns=["accepted","network","group","prior_strict_nominal","strict_nominal","evidence_origin"]+list(subset(prior["reference","B5"].iloc[0].to_dict()).keys())).to_csv(ART/"delta_ac.csv",index=False,lineterminator="\n")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    r=dict(status="WP2_LOCAL_TRANSFER_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,annual_rows=52560,new_AC_case_hours=new+2,regression_AC=2,new_LP=0,probe_rows=len(probes),delta_rows=len(delta),b5_sampled_joint_witnesses=len(pairs),b5_local_reachable_ceiling_kw=cap,summary=summary,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(r));print("WP2_LOCAL_TRANSFER_RECEIPT "+json.dumps(r,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_LOCAL_TRANSFER_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["annual_rows"]==52560 and r["new_LP"]==0 and r["regression_AC"]==2 and r["new_AC_case_hours"]==r["probe_rows"]+2<=46,"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n in ENAMES:require(len(read_frame(files[n]))==8760,"Clock")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
