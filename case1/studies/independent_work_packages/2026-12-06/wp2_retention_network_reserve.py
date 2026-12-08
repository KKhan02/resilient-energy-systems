"""WP2.5c: matched M2 network-aware reserve sensitivity, R20 and R60."""
from __future__ import annotations
import json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,read_frame,signed,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_causal import REF,PARENT,MAN_SHA,L_REF,L_DIR,L_SHA
from wp2_retention_cross_annual import subset,strict,CLOCK_STR
from wp2_retention_joint_correction import regression
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA
MODE="wp2-retention-network-causal"
ART=ROOT/"remote-research"/MODE
CREF="d538ddd08a11fe7d52da54977a03010f0460b0d6"
CDIR=BASE+"retention_causal/pipeline_3169471431/"
CSHA="b763777de486ba796eeed426a11f8a31c92e7beae729fd240d6bdd65f51c21d5"
NAMES=tuple(g+"_annual.csv" for g in GROUPS)+("oracle.csv","summary.csv","receipt.json")
CAP=18000
STRATEGY="M2"
PF=.98
LENGTH=1.3
FACTORS={"M1":(.95,1.,836),"M2":(.98,1.3,836),"M3":(1.,1.6,835)}
def configure(reserve):
    global RESERVE,MODE,ART
    require(reserve in ("R20","R60"),"Approved reserve comparator")
    RESERVE=int(reserve[1:])/100.
    MODE="wp2-retention-network-causal-"+reserve.lower()
    ART=ROOT/"remote-research"/MODE
RESERVE=.40
def severity(w):
    if w["status"]!="CONVERGED":return math.inf
    return max(0.,.95-float(w["min_v_pu"]),float(w["max_v_pu"])-1.05)+max(0.,float(w["max_trafo_pct"])/100-1.,float(w["max_line_pct"])/100-1.)
def decision(l,pv,s,window,cap,power,inv,eta,eb,oracle):
    """Only current scalars and a current-hour AC oracle enter this function."""
    direct=min(pv,l/eta,inv/eta)
    ch=min(max(0.,pv-direct),power,max(0.,window-s)/eb)
    limit=min(max(0.,s),power,max(0.,l/eta-direct)/eb,max(0.,inv/eta-direct)/eb)
    if ch>1e-10:limit=0.
    p0=eta*direct
    w0=oracle(p0)
    if strict(w0):
        use=min(limit,max(0.,s-(RESERVE-.20)*cap))
        w=oracle(p0+eta*eb*use) if use>1e-10 else w0
        if not strict(w):return direct,ch,0.,w0,"DISCRETIONARY_REJECTED"
        return direct,ch,use,w,"ABOVE_RESERVE" if use>1e-10 else "DIRECT_OR_RESERVE"
    if limit<=1e-10:return direct,ch,0.,w0,"SUPPORT_UNAVAILABLE"
    wmax=oracle(p0+eta*eb*limit)
    if not strict(wmax):
        if severity(wmax)<severity(w0):return direct,ch,limit,wmax,"PARTIAL_SUPPORT"
        return direct,ch,0.,w0,"SUPPORT_NOT_IMPROVED"
    lo=0.;hi=limit;best=wmax
    for _ in range(8):
        mid=(lo+hi)/2.;w=oracle(p0+eta*eb*mid)
        if strict(w):hi=mid;best=w
        else:lo=mid
    return direct,ch,hi,best,"MANDATORY_SUPPORT"
def selftest():
    def point(p,threshold=0.):
        return dict(status="CONVERGED",ac_feasible=p>=threshold,min_v_pu=.96 if p>=threshold else .94,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    a=decision(3.,0.,1.,8.,10.,5.,8.,.95,.97,point)
    expected=max(0.,1.-(RESERVE-.20)*10.)
    require(abs(a[2]-expected)<1e-10 and a[4]==("ABOVE_RESERVE" if expected>0 else "DIRECT_OR_RESERVE"),"Reserve threshold")
    b=decision(3.,0.,1.,8.,10.,5.,8.,.95,.97,lambda p:point(p,.5))
    require(b[2]>0 and strict(b[3]) and b[4]=="MANDATORY_SUPPORT","Reserve release")
    c=decision(3.,0.,0.,8.,10.,5.,8.,.95,.97,lambda p:point(p,.5))
    require(c[2]==0 and not strict(c[3]),"Exhaustion retained")
    d=decision(1.,4.,1.,8.,10.,5.,8.,.95,.97,point)
    require(d[1]>0 and d[2]==0,"Charge without discharge")
def produce():
    selftest();pipeline=gate();v6,ids,trace,_,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);eta=model.ETA_INV;eb=model.ETA_BAT
    hw={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw["B5"].battery_power_dc_kw for h in hw.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3168525858",9)
    c=get_manifest(CREF,CDIR,CSHA,"3169471431",7)
    lm=get_manifest(L_REF,L_DIR,L_SHA,"3166175018",7)
    old=frame(REF,PARENT,m,"annual_"+STRATEGY+".csv");delta=frame(CREF,CDIR,c,"delta_ac.csv")
    delta=delta[delta.strategy.eq(STRATEGY)]
    require(len(old)==26280 and len(delta)==FACTORS[STRATEGY][2] and not old.duplicated(["group","timestamp_lst"]).any() and not delta.duplicated(["group","timestamp_lst"]).any(),"Signed archive scope")
    archived={}
    for tab in (old,delta):
        for w in tab.to_dict("records"):
            archived.setdefault(str(w["timestamp_lst"]),[]).append((float(w["dispatch_p_kw"]),subset(w)))
    rm=get_manifest("eec00b0b6b5b58b43d225518e1de409d10a7191f",BASE+"retention_network_causal/pipeline_3169666911/","e94920564cb43b0396f15e4581bd475cf99a3567b5cfd0a822c3a3aee9879c74","3169666911",6)
    rt=frame("eec00b0b6b5b58b43d225518e1de409d10a7191f",BASE+"retention_network_causal/pipeline_3169666911/",rm,"oracle.csv")
    require(len(rt)==12347,"R40 signed oracle scope")
    reserve_archive={}
    for w in rt.to_dict("records"):
        reserve_archive.setdefault(str(w["timestamp_lst"]),[]).append((float(w["inverter_ac_kw"]),subset(w)))
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,LENGTH);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    inputs={}
    for g in GROUPS:
        path=L_DIR+g+"_R70_hourly.csv";x=read_frame(signed(L_REF,path,lm["files"][path]["sha256"]))
        inputs[g]=x
        require(np.max(np.abs(x.demand_kw-inputs["B5"].demand_kw))<1e-10 and np.max(np.abs(x.pv_dc_available_kw-inputs["B5"].pv_dc_available_kw))<1e-10,"Shared frozen inputs")
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];cache={};new=0;reused=0;reused_r40=0;hits=0
    def solve(t,p):
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],PF,float(p),8.,float(inputs["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"P identity")
        return subset(w)
    for ts in ("2025-09-09 18:00:00","2025-09-09 12:00:00"):
        w=old[(old.group.eq("B5"))&(old.timestamp_lst.eq(ts))].iloc[0].to_dict()
        regression(solve(pd.Timestamp(ts),float(w["dispatch_p_kw"])),w)
    def query(t,p):
        nonlocal new,reused,reused_r40,hits
        ts=str(t);p=float(p);require(0<=p<=8+1e-8,"Oracle P bounds")
        entries=cache.setdefault(ts,[])
        match=next((w for q,w in entries if abs(q-p)<=1e-10),None)
        if match is not None:hits+=1;return match
        match=next((w for q,w in archived.get(ts,[]) if abs(q-p)<=1e-10),None)
        if match is not None:
            reused+=1;origin="SIGNED_EXACT"
        else:
            match=next((w for q,w in reserve_archive.get(ts,[]) if abs(q-p)<=1e-10),None)
            if match is None:
                require(new<CAP,"New AC budget exhausted")
                match=solve(t,p);new+=1;origin="NEW_AC"
            else:reused+=1;reused_r40+=1;origin="SIGNED_R40"
        require(abs(float(match["inverter_ac_kw"])-p)<1e-8,"Oracle point identity")
        entries.append((p,match));probes.append(dict(request_p_kw=p,origin=origin,strict_nominal=strict(match),**match))
        if new and new%500==0 and origin=="NEW_AC":print("WP2_NETWORK_CAUSAL_AC "+str(new),flush=True)
        return match
    summaries=[]
    for g in GROUPS:
        x=inputs[g];h=hw[g];low,high,cap=bounds(h,.7);window=high-low
        initial=0.
        for it in range(1,6):
            s=initial;rows=[];elect=[]
            for t,l,pv in zip(CLOCK,x.demand_kw,x.pv_dc_available_kw):
                direct,ch,w,ac,reason=decision(float(l),float(pv),s,window,cap,h.battery_power_dc_kw,h.inverter_kva,eta,eb,lambda p:query(t,p))
                prev=s;dis=w*eb;s+=eb*ch-w
                supply=eta*(direct+dis);imp=max(0.,l-supply);spill=pv-direct-ch
                require(-1e-8<=s<=window+1e-8 and abs(float(ac["inverter_ac_kw"])-supply)<1e-8,"SOC/P")
                rows.append((low+s,direct+ch,ch,dis,supply,imp,spill))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,strict_nominal=strict(ac),**{k:v for k,v in ac.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
            if abs(s-initial)<=1e-7:break
            initial=s
        else:raise RuntimeError("Periodic SOC not closed within five passes")
        a=np.asarray(rows,float);y=x.copy()
        for k,i in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=a[:,i]
        y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
        y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
        met,y=metrics(y,g,.7,h,model,"CAUSAL_NETWORK_RESERVE",0,enforce_proxy=False)
        require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
        z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
        ok=z.status.eq("CONVERGED");nom=z.strict_nominal
        loss=float(z.loss_kw.sum()) if ok.all() else None
        row=dict(group=g,strategy=STRATEGY,reserve_fraction=RESERVE,cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,annual_rows=len(z),converged=int(ok.sum()),strict_pass=int(nom.sum()),strict_fail=int((~nom).sum()),below_095=int((z.min_v_pu<.95).sum()),below_097=int((z.min_v_pu<.97).sum()),above_105=int((z.max_v_pu>1.05).sum()),overload_trafo=int((z.max_trafo_pct>100).sum()),overload_line=int((z.max_line_pct>100).sum()),min_v_pu=float(z.min_v_pu.min()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),annual_loss_kwh=loss,loss_adjusted_historical_cost_usd=met["annual_total_usd_historical"]+.29*loss if loss is not None else None,**{k:met[k] for k in ("annual_demand_kwh","annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh","max_ac_energy_residual_kw","max_dc_energy_residual_kw")})
        row["proxy_over_5kva_hours"]=int((y.pcc_kva_proxy>5.+1e-5).sum())
        for reason in ("MANDATORY_SUPPORT","PARTIAL_SUPPORT","SUPPORT_UNAVAILABLE","SUPPORT_NOT_IMPROVED","DISCRETIONARY_REJECTED","ABOVE_RESERVE","DIRECT_OR_RESERVE"):
            row[reason.lower()+"_hours"]=int(z.decision.eq(reason).sum())
        summaries.append(row)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(g+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP2_NETWORK_CAUSAL_GROUP "+json.dumps(row,sort_keys=True),flush=True)
    require(len(summaries)==3 and new<=CAP,"Bounded scope")
    pd.DataFrame(probes).to_csv(ART/"oracle.csv",index=False,lineterminator="\n")
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    r=dict(status="WP2_NETWORK_CAUSAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,causal_commit=CREF,causal_manifest_sha256=CSHA,policy="CURRENT_HOUR_NETWORK_R"+str(round(RESERVE*100))+"_"+STRATEGY,annual_rows=26280,new_AC_case_hours=new+2,regression_AC=2,unique_requests=len(probes),signed_requests=reused,signed_r40_requests=reused_r40,cache_hits=hits,new_LP=0,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    require(len(probes)==new+reused,"Oracle accounting")
    (ART/"receipt.json").write_bytes(canonical(r));print("WP2_NETWORK_CAUSAL_RECEIPT "+json.dumps(r,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_NETWORK_CAUSAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["causal_commit"]==CREF and r["policy"]=="CURRENT_HOUR_NETWORK_R"+str(round(RESERVE*100))+"_"+STRATEGY and r["annual_rows"]==26280 and r["new_AC_case_hours"]<=CAP+2 and r["new_LP"]==0,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for g in GROUPS:
        z=pd.read_csv(ART/(g+"_annual.csv"));require(len(z)==8760 and z.timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(ART/"summary.csv"))==3 and len(pd.read_csv(ART/"oracle.csv"))==r["unique_requests"],"Table scope")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    configure(sys.argv[2])
    {"produce":produce,"publish":publish,"selftest":selftest}[sys.argv[1]]()
