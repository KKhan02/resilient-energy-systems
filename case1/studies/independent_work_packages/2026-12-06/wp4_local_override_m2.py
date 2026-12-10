"""WP4.6b.3 M2 fresh local mandatory-support override.
Separate actuation and observation delays; matched disabled-parent parity before override.
Hypothetical local counterfactual estimator, not a meter-only controller or field claim.
"""
from __future__ import annotations
import io, json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,raw,reference,prepare
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA,CLOCK,validate_models
from wp2_retention_cross_annual import strict,subset,CLOCK_STR
from wp2_retention_network_causal import decision,selftest,RESERVE
from wp4_measured_night_controller import view
from wp4_guarded_margin_m2 import guarded_decision, margin_decision
from wp4_actuation_delay_m2 import execute_command, delay_selftest
MODE="wp4-local-override-m2"
GREF="a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f"
GDIR=BASE+"wp4_guarded_margin_m2/pipeline_3177568996/"
MREF="59d7d2b074a3d34805234bf6a2f8fed053971f87"
MDIR=BASE+"wp4_margin_m2/pipeline_3177496835/"
CAP=30000
TARGET=.951
BREF="0a693df46c81873eecc8feaa0b33f9505a6a813f"
BDIR=BASE+"wp4_measured_day_night_m2/pipeline_3174910361/"
ART=ROOT/"remote-research"/MODE
POLICIES={"NOMINAL_ACTUATION":(False,False,True),"GUARDED_ACTUATION":(True,False,True),"NOMINAL_OBSERVATION":(False,True,False),"GUARDED_OBSERVATION":(True,True,False)}
BIASREF="82146fe7d7d2eb37574e5e2fabad9600c8848ad6"
BIASDIR=BASE+"wp4_bias_m2/pipeline_3178862857/"
DELAYREF="a38953fee70ebf6dc2f5e454c24b69d9f5330460"
DELAYDIR=BASE+"wp4_actuation_delay_m2/pipeline_3179182573/"
OBSREF="3b3745adeefb76464027fe5924f5e415c6588f79"
OBSDIR=BASE+"wp4_observation_delay_m2/pipeline_3180142361/"
PARENT_PINS={
 "NOMINAL_ACTUATION":("a38953fee70ebf6dc2f5e454c24b69d9f5330460",BASE+"wp4_actuation_delay_m2/pipeline_3179182573/NOMINAL_DELAY_annual.csv","ff178b75d87e3c26e915e2c29bde7231cd9dd99ac2746f35146f8e68d7cba080",3844633),
 "GUARDED_ACTUATION":("a38953fee70ebf6dc2f5e454c24b69d9f5330460",BASE+"wp4_actuation_delay_m2/pipeline_3179182573/GUARDED_DELAY_annual.csv","6b421190f0d7c0f158723944047cbebf3e511bf8782af0efd1d6f63f17d19cb6",3835639),
 "NOMINAL_OBSERVATION":("3b3745adeefb76464027fe5924f5e415c6588f79",BASE+"wp4_observation_delay_m2/pipeline_3180142361/NOMINAL_STALE_annual.csv","e04646fb98e595bdf7f8df84be0f3ea94e70c010e9e01afe7dfa458f61885610",4747384),
 "GUARDED_OBSERVATION":("3b3745adeefb76464027fe5924f5e415c6588f79",BASE+"wp4_observation_delay_m2/pipeline_3180142361/GUARDED_STALE_annual.csv","8db9c9efbb5c49aa6e7c5e8035bd6610f9c506e4c3a777c1fb572349478aa068",4747472),
}
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","new_points.csv","parent_parity.csv","receipt.json")
NREF="9102b15d7badc33f95b9648e45d407764b866dad"
DREF="a74967083bbc08ed6391864f795ebf9c90d398cd"
QREF="ab4435b1c547236ee826f8f15b371f4cfb94ab4b"
NDIR=BASE+"wp4_measured_night_controller/pipeline_3174055987/"
DDIR=BASE+"wp4_daylight_local_voltvar_m2/pipeline_3174748170/"
QDIR=BASE+"wp4_daylight_unity_pf/pipeline_3174568565/"
PINS={
 "annual":(NREF,NDIR+"H01_H06_annual.csv","96aff2f7f3ec91d6441e12c515fead369f7a5ef02f53ee89507e975ebb72055d",2814783),
 "night":(NREF,NDIR+"oracle.csv","9d44e41f51ba159c3d8df0f61b9be927d1f1572ce5954c093ec65e7c1b06be14",2223528),
 "day":(DREF,DDIR+"points.csv","10602283c0fa499656dc9735361e930677df4ddd9b5ab17317128e93d52deb0b",3263321),
 "q0":(QREF,QDIR+"counterfactual.csv","b95bcde19d65cf1dfe151410a772e5699d0f96651366d7d7f6013cb3c11a09fa",478969)}
FIELDS=("status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar")
SENSORS=("PCC","H01","H06")
def read(k):
    ref,path,digest,size=PINS[k]; b=raw(ref,path)
    require(len(b)==size and sha(b)==digest,"Signed source "+k)
    return pd.read_csv(io.BytesIO(b),float_precision="round_trip")
def grouped(tab,pkey):
    out={}
    require(not tab.duplicated(["timestamp_lst",pkey]).any(),"Unique source requests")
    for x in tab.to_dict("records"):
        out.setdefault(x["timestamp_lst"],[]).append((float(x[pkey]),x))
    return out
def lookup(m,ts,p):
    return next((w for q,w in m.get(ts,[]) if abs(q-p)<=1e-10),None)
def biased_view(w,bias):
    # Shift the three sensor readings only; original actual state is immutable.
    readings={k:float(w["v_"+k])+bias for k in SENSORS}
    return view(dict(w,**{"v_"+k:v for k,v in readings.items()}),SENSORS)

MANDATORY_REASONS=("MANDATORY_SUPPORT","PARTIAL_SUPPORT")
def observation_index(i, aged, n):
    require(n>0 and 0<=i<n,"Observation clock")
    return (i-1)%n if aged else i

def age_selftest():
    require(observation_index(0,True,8760)==8759,"Cyclic boundary")
    require(observation_index(18,True,8760)==17,"Night onset")
    require(observation_index(18,False,8760)==18,"Immediate observation")
    require(observation_index(6,False,8760)==6,"Daytime unchanged")
    old_load=2.; current_load=3.; current_soc=8.
    seen=[]
    def oracle(p):
        seen.append(p)
        return dict(status="CONVERGED",ac_feasible=True,min_v_pu=.96,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    d=decision(current_load,0.,current_soc,10.,10.,5.,8.,.95,.97,oracle)
    require(max(seen)>old_load and max(seen)<=current_load+1e-10,"Unclipped prior-state candidate domain")
    require(abs(.95*.97*d[2]-current_load)<1e-10,"Immediate current-domain application")

def local_override(use,l,s,cap,power,eta,eb,fresh_view,oracle):
    """Night only. Increase an already feasible physical command only for fresh undervoltage."""
    require(0<=use<=min(max(0.,s),power,l/(eta*eb),8./(eta*eb))+1e-8,"Base local command domain")
    if float(fresh_view["min_v_pu"])>=.95:return use,fresh_view,"NO_TRIGGER",0
    limit=min(max(0.,s),power,l/(eta*eb),8./(eta*eb))
    if limit<=use+1e-10:return use,fresh_view,"UNAVAILABLE",0
    top=oracle(eta*eb*limit);calls=1
    if not strict(top):
        if float(top["min_v_pu"])>float(fresh_view["min_v_pu"]) and float(top["max_v_pu"])<=1.05 and float(top["max_trafo_pct"])<=100.:
            return limit,top,"LOCAL_PARTIAL_SUPPORT",calls
        return use,fresh_view,"NOT_IMPROVED",calls
    lo=use;hi=limit;best=top
    for _ in range(8):
        mid=(lo+hi)/2.;w=oracle(eta*eb*mid);calls+=1
        if strict(w):hi=mid;best=w
        else:lo=mid
    return hi,best,"LOCAL_MANDATORY_SUPPORT",calls

def local_selftest():
    def model(p):return dict(status="CONVERGED",ac_feasible=.94+.01*p>=.95,min_v_pu=.94+.01*p,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=0.)
    eta=.95;eb=math.sqrt(.95);cap=21.504;power=8.610383666211986
    args=(4.,4.,cap,power,eta,eb)
    a=local_override(0.,*args,model(0.),model)
    require(a[0]>0 and strict(a[1]) and a[2]=="LOCAL_MANDATORY_SUPPORT" and a[3]==9,"Fresh mandatory rescue")
    b=local_override(2.,*args,model(2.*eta*eb),model)
    require(b[0]==2. and b[2]=="NO_TRIGGER" and b[3]==0,"Safe command untouched")
    c=local_override(0.,4.,0.,cap,power,eta,eb,model(0.),model)
    require(c[0]==0. and c[2]=="UNAVAILABLE","Physical floor")
    d=local_override(0.,.4,4.,cap,power,eta,eb,model(0.),model)
    require(d[0]>0 and d[2]=="LOCAL_PARTIAL_SUPPORT" and d[1]["min_v_pu"]<.95,"Partial rescue")
    def adverse(p):return dict(model(p),min_v_pu=.93,ac_feasible=False)
    e=local_override(0.,*args,model(0.),adverse)
    require(e[0]==0. and e[2]=="NOT_IMPROVED","Nonimproving request retained")

def produce():
    pipeline=gate();selftest();age_selftest();delay_selftest();local_selftest();validate_models()
    def fixture(p):
        return dict(status="CONVERGED",ac_feasible=True,min_v_pu=.9505+.002*p,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    args=(3.,0.,1.,8.,10.,5.,8.,.95,.97,fixture)
    require(margin_decision(*args,.95)==decision(*args),"Nominal decision parity")
    require(margin_decision(*args,TARGET)[2]>0.,"Margin reserve release")
    require(margin_decision(3.,0.,0.,8.,10.,5.,8.,.95,.97,fixture,TARGET)[4]=="SUPPORT_UNAVAILABLE","Unavailable support preserved")
    # Synthetic guard checks: reserve protected even if stricter margin unmet.
    def guardfixture(p):
        return dict(status="CONVERGED",ac_feasible=True,min_v_pu=.949+.002*p,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    gargs=(3.,0.,2.,8.,10.,5.,8.,.95,.97,guardfixture)
    require(guarded_decision(*gargs)==decision(*gargs),"Nominal reserve priority")
    g=guarded_decision(3.,0.,5.,8.,10.,5.,8.,.95,.97,guardfixture)
    require(g[4]=="MARGIN_ABOVE_RESERVE" and 5.-g[2]>=2.-1e-10 and strict(g[3]) and g[3]["min_v_pu"]>=TARGET,"Above-reserve margin")
    fixture_state=dict(status="CONVERGED",v_PCC=1.,v_H01=.9495,v_H06=.952,max_trafo_pct=80.)
    require(biased_view(fixture_state,0.)==view(fixture_state,SENSORS),"Unbiased identity")
    require(strict(biased_view(fixture_state,.001)) and not strict(biased_view(fixture_state,-.001)) and fixture_state["v_H01"]==.9495,"Bias direction and isolation")
    a=read("annual");o=read("night");d=read("day");q=read("q0")
    gb=raw(GREF,GDIR+"new_points.csv")
    require(len(gb)==96160 and sha(gb)=="18e9569638ab7e0b1a7a83668cbcc07eb8ec1ab22f495a7acd7d43107b0ced25","Signed guarded points")
    gp=pd.read_csv(io.BytesIO(gb),float_precision="round_trip")
    require(len(gp)==410 and int(gp.origin.eq("NEW_AC").sum())==408 and gp.status.eq("CONVERGED").all() and gp.q_selected_kvar.eq(0.).all(),"Guarded point scope")
    gt=grouped(gp[gp.origin.eq("NEW_AC")],"request_p_kw")
    gb=raw(GREF,GDIR+"GUARDED_annual.csv")
    require(len(gb)==3041185 and sha(gb)=="9444ab5d38da5e3188f603aa293e7ad080f587ff9466b06a26926c1c6dfd5f22","Signed guarded comparator")
    guarded=pd.read_csv(io.BytesIO(gb),float_precision="round_trip")
    require(guarded.timestamp_lst.tolist()==CLOCK_STR and guarded.strict_nominal.all() and guarded.q_selected_kvar.eq(0.).all() and int((guarded.night&guarded.min_v_pu.lt(TARGET)).sum())==34,"Guarded comparator identity")
    mb=raw(MREF,MDIR+"new_points.csv")
    require(len(mb)==136787 and sha(mb)=="acd32b0fc11f12af967b8ceec187ba010482f41af787eb1aa508e67f7ce38668","Signed prior pilot points")
    prior=pd.read_csv(io.BytesIO(mb),float_precision="round_trip")
    require(len(prior)==587 and int(prior.origin.eq("NEW_AC").sum())==585 and prior.status.eq("CONVERGED").all() and prior.q_selected_kvar.eq(0.).all(),"Prior pilot scope")
    pt=grouped(prior[prior.origin.eq("NEW_AC")],"request_p_kw")
    bb=raw(BIASREF,BIASDIR+"new_points.csv")
    require(len(bb)==275208 and sha(bb)=="3aa89561dabd0386be376a23a931d263ec9fc984ea8ed70c96d4f5c944acc0e6","Signed bias AC points")
    bp=pd.read_csv(io.BytesIO(bb),float_precision="round_trip")
    require(len(bp)==1174 and int(bp.origin.eq("NEW_AC").sum())==1172 and bp.status.eq("CONVERGED").all() and bp.q_selected_kvar.eq(0.).all(),"Bias AC scope")
    bt=grouped(bp[bp.origin.eq("NEW_AC")],"request_p_kw")
    ab=raw(DELAYREF,DELAYDIR+"new_points.csv")
    require(len(ab)==353747 and sha(ab)=="ba42ea35f1abd13880b480b17ed56d5f83b378dbe0cb65f2396677aa330ae003","Signed actuation-delay points")
    ap=pd.read_csv(io.BytesIO(ab),float_precision="round_trip")
    require(len(ap)==1535 and int(ap.origin.eq("NEW_AC").sum())==1533 and ap.status.eq("CONVERGED").all() and ap.q_selected_kvar.eq(0.).all(),"Delay point scope")
    at=grouped(ap[ap.origin.eq("NEW_AC")],"request_p_kw")
    ob=raw(OBSREF,OBSDIR+"new_points.csv")
    require(len(ob)==543118 and sha(ob)=="ad0770782675a68c0cc098c08d98e8d0bd18003c8a638fa14a59e8bb342e42cd","Signed observation points")
    op=pd.read_csv(io.BytesIO(ob),float_precision="round_trip")
    require(len(op)==2391 and int(op.origin.eq("NEW_AC").sum())==2373 and op.status.eq("CONVERGED").all() and op.q_selected_kvar.eq(0.).all(),"Observation point scope")
    ot=grouped(op[op.origin.eq("NEW_AC")],"request_p_kw")
    parents={}
    for label,(ref,path,digest,size) in PARENT_PINS.items():
        b=raw(ref,path);require(len(b)==size and sha(b)==digest,"Signed parent "+label)
        parent=pd.read_csv(io.BytesIO(b),float_precision="round_trip")
        require(parent.timestamp_lst.tolist()==CLOCK_STR and len(parent)==8760 and parent.q_selected_kvar.eq(0.).all(),"Parent identity")
        parents[label]=parent
    b=raw(BREF,BDIR+"UNITY_annual.csv")
    require(len(b)==2996999 and sha(b)=="6615062410381b0e0d29a556d72e950846d2aae9d6dcf6b3abc47ae6bbff6531","Signed baseline")
    baseline=pd.read_csv(io.BytesIO(b),float_precision="round_trip")
    require(baseline.timestamp_lst.tolist()==CLOCK_STR and baseline.strict_nominal.all() and baseline.q_selected_kvar.eq(0.).all(),"Baseline identity")
    ex=baseline.night&baseline.min_v_pu.lt(TARGET)
    require(int(ex.sum())==79 and int((ex&baseline.observed_min_v_pu.ge(TARGET)).sum())==0 and int((ex&baseline.start_physical_soc.lt(.4)).sum())==8 and int((~baseline.night&baseline.min_v_pu.lt(TARGET)).sum())==0,"Baseline margin classification")
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.3);net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
    require(np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Matched load")
    require(a.timestamp_lst.tolist()==CLOCK_STR and len(a)==8760 and a.strict_nominal.all(),"Annual pair source")
    require(len(o)==11329 and len(d)==5167 and len(q)==909,"Signed table scope")
    night=o[o.v_PCC.notna()].copy();q=q[q.factor.eq("M2")].copy()
    require(len(night)==6166 and len(q)==319 and d.is_final.sum()==4407 and d.factor.eq("M2").all(),"Exact daylight/night scope")
    require(d.strict_local.all() and q.strict_q0.all(),"Daylight nominal")
    require(night.q_selected_kvar.eq(0.).all() and night.status.eq("CONVERGED").all(),"Night evidence")
    require(np.max(np.abs(d.local_q_selected_kvar-d.old_q_selected_kvar))==0.,"Local Q parity")
    require(np.max(np.abs(d.local_target_residual_kvar))<=.003,"Local residual")
    nt=grouped(night,"request_p_kw");dt=grouped(d,"p_kw");qt=grouped(q,"p_kw")
    require(set(nt).isdisjoint(set(dt)) and set(nt)|set(dt)==set(CLOCK_STR),"Day/night clock")
    model=load_existing_pypsa_model(ROOT);hw=reference("B6")[1]
    eta=model.ETA_INV;eb=model.ETA_BAT;low,high,cap=bounds(hw,.7);window=high-low
    require(hw.battery_modules==6 and hw.inverter_kva==8 and abs(hw.battery_power_dc_kw-8.610383666211986)<1e-10,"Matched hardware")
    require(abs(eta-.95)<1e-12 and abs(eb-math.sqrt(.95))<1e-12 and abs(cap-21.504)<1e-10,"Matched efficiency/capacity")
    ART.mkdir(parents=True,exist_ok=False)
    summaries=[]; new_points=[]; fresh={}; new=0; reused=0
    def solve(ts,p,pv,origin):
        nonlocal new
        require(new<CAP,"New AC budget")
        new+=1;t=pd.Timestamp(ts)
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.98,p,8.,pv,0.,9,"pvbess",pp)
        if w["status"]!="CONVERGED":
            (ART/"failed_point.json").write_bytes(canonical(dict(timestamp=ts,p_kw=p,pv_kw=pv,status=w["status"],error=str(w.get("error","")))))
            raise RuntimeError("New AC failure "+ts)
        z=subset(w)
        require(abs(float(z["inverter_ac_kw"])-p)<=1e-8 and float(z["q_selected_kvar"])==0.,"New AC P/Q identity")
        z.update(v_PCC=float(net.res_bus.at[meta["inv_bus"],"vm_pu"]),**{"v_"+h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ("H01","H06")})
        require(all(math.isfinite(float(z[k])) for k in FIELDS[2:]+("v_PCC","v_H01","v_H06")),"Finite new state")
        new_points.append(dict(origin=origin,request_p_kw=p,**z))
        pd.DataFrame(new_points[-1:]).to_csv(ART/"new_points.csv",mode="a",header=new==1,index=False,lineterminator="\n")
        return z
    # Fresh native unity-Q checks against signed final night/day states, before dispatch.
    for n in (True,False):
        old=baseline[baseline.night.eq(n)].sort_values("min_v_pu",kind="stable").iloc[0]
        w=solve(old.timestamp_lst,float(old.inverter_ac_kw),float(old.pv_dc_available_kw),"REGRESSION")
        for k,tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("loss_kw",1e-7),("v_PCC",1e-8),("v_H01",1e-8),("v_H06",1e-8)):
            require(abs(float(w[k])-float(old[k]))<=tol,"Native regression "+k)
    lv=a.demand_kw.to_numpy(float);pvvec=a.pv_dc_available_kw.to_numpy(float);nightvec=pvvec<=1e-9
    parities=[]
    for label,(guard,stale,lag) in POLICIES.items():
        policy="q0";comparison=parents[label]
        req=0;used=set();new_before=new;reuse_before=reused
        def query(ts,p,pv):
            nonlocal req,reused
            req+=1;p=float(p)
            require(0<=p<=8+1e-8,"P bounds")
            cached=lookup(fresh,ts,p)
            if cached is not None:return cached
            cached=lookup(gt,ts,p)
            if cached is None:cached=lookup(pt,ts,p)
            if cached is None:cached=lookup(bt,ts,p)
            if cached is None:cached=lookup(at,ts,p)
            if cached is None:cached=lookup(ot,ts,p)
            if cached is not None:
                reused+=1
                used.add((ts,float(cached["request_p_kw"])))
                w=subset(cached);w.update({k:float(cached[k]) for k in ("v_PCC","v_H01","v_H06")})
                return w
            if pv<=1e-9:
                x=lookup(nt,ts,p)
                if x is None:
                    w=solve(ts,p,pv,"NEW_AC");fresh.setdefault(ts,[]).append((p,w));return w
                w=subset(x);w.update({k:float(x[k]) for k in ("v_PCC","v_H01","v_H06")})
                used.add((ts,float(x["request_p_kw"])))
            else:
                x=lookup(dt,ts,p)
                if x is None:
                    w=solve(ts,p,pv,"NEW_AC");fresh.setdefault(ts,[]).append((p,w));return w
                require(abs(float(x["pv_dc_available_kw"])-pv)<1e-10,"PV source parity")
                w=dict(timestamp_lst=ts,inverter_ac_kw=float(x["p_kw"]),**{k:x[policy+"_"+k] for k in FIELDS})
                if policy=="q0" and float(x["old_q_selected_kvar"])!=0.:
                    z=lookup(qt,ts,p);require(z is not None,"Missing Q0 nodal evidence")
                    require(all(abs(float(z["q0_"+k])-float(w[k]))<1e-12 for k in FIELDS[2:]),"Q0 scalar parity")
                    w.update({k:float(z[k]) for k in ("v_PCC","v_H01","v_H06")})
                else:
                    if policy=="q0":
                        require(float(x["local_q_selected_kvar"])==0. and all(abs(float(x["local_"+k])-float(w[k]))<1e-7 for k in FIELDS[2:]),"Zero Q nodal reuse parity")
                    w.update(v_PCC=float(x["local_v_pcc"]),v_H01=float(x["v_H01"]),v_H06=float(x["v_H06"]))
                used.add((ts,float(x["p_kw"])))
            require(abs(float(w["inverter_ac_kw"])-p)<=1e-8,"Signed P identity")
            require(all(math.isfinite(float(w[k])) for k in ("v_PCC","v_H01","v_H06")),"Finite measurements")
            reused+=1
            return w
        for enabled in (False,True):
            initial=0.;initial_pending=(0.,"DIRECT_OR_RESERVE",CLOCK_STR[-1])
            req_before=req;ac_before=new
            for it in range(1,11):
                s=initial;pending=initial_pending;rows=[];elect=[]
                for idx,(ts,l,pv) in enumerate(zip(a.timestamp_lst,lv,pvvec)):
                    l=float(l);pv=float(pv);isnight=pv<=1e-9
                    aged=bool(stale and isnight);delayed=bool(lag and isnight)
                    obsidx=observation_index(idx,aged,len(lv));obsts=CLOCK_STR[obsidx];obspv=float(pvvec[obsidx])
                    def observe(p):
                        return biased_view(query(obsts,p,obspv),0.)
                    args=(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                    direct,ch,requested,estimated,reason=guarded_decision(*args) if isnight and guard else decision(*args)
                    request=(requested,reason,ts);source=pending if delayed else request
                    if delayed:
                        baseuse,basereason,cmdts,clipped=execute_command(source,l,pv,direct,ch,s,cap,hw.battery_power_dc_kw,8.,eta,eb)
                    else:
                        baseuse,basereason,cmdts,clipped=requested,reason,ts,0.
                    pending=request
                    basep=eta*(direct+eb*baseuse)
                    pre=query(ts,basep,pv);preview=biased_view(pre,0.)
                    use=baseuse;localreason="DISABLED" if not enabled else "DAYTIME";calls=0
                    if enabled and isnight:
                        require(abs(direct)<=1e-9 and ch<=1e-9,"Night local discharge only")
                        use,_,localreason,calls=local_override(baseuse,l,s,cap,hw.battery_power_dc_kw,eta,eb,preview,lambda p:biased_view(query(ts,p,pv),0.))
                    appliedreason=localreason if use>baseuse+1e-10 else basereason
                    added=use-baseuse
                    require(added>=-1e-10 and (added<=1e-10 or (enabled and isnight and float(preview["min_v_pu"])<.95 and appliedreason in ("LOCAL_MANDATORY_SUPPORT","LOCAL_PARTIAL_SUPPORT"))),"Local trigger scope")
                    prev=s;dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                    require(-1e-8<=s<=window+1e-8 and p<=l+1e-8 and p<=8.+1e-8 and dis<=hw.battery_power_dc_kw+1e-8,"Physical limits")
                    require(appliedreason in MANDATORY_REASONS+("LOCAL_MANDATORY_SUPPORT","LOCAL_PARTIAL_SUPPORT") or use<=max(0.,prev-(RESERVE-.20)*cap)+1e-8,"Optional reserve")
                    actual=query(ts,p,pv);post=biased_view(actual,0.)
                    rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                    elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,
                        observation_age_hours=int(aged),observation_timestamp_lst=obsts,command_age_hours=int(delayed),command_timestamp_lst=cmdts,
                        requested_use_kwh=requested,source_use_kwh=source[0],base_use_kwh=baseuse,base_reason=basereason,clipped_use_kwh=clipped,
                        applied_use_kwh=use,applied_reason=appliedreason,override_enabled=enabled,override_reason=localreason,override_added_use_kwh=added,
                        override_timestamp_lst=ts if added>1e-10 else "",local_query_count=calls,
                        requested_ac_kw=eta*(direct+requested*eb),supervisory_predicted_min_v_pu=estimated["min_v_pu"],supervisory_predicted_pass=strict(estimated),
                        pre_local_ac_kw=basep,pre_local_observed_min_v_pu=preview["min_v_pu"],pre_local_observed_pass=strict(preview),pre_local_physical_min_v_pu=pre["min_v_pu"],
                        post_local_observed_min_v_pu=post["min_v_pu"],post_local_observed_pass=strict(post),strict_nominal=strict(actual),
                        **{k:v for k,v in actual.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
                if abs(s-initial)<=1e-7 and (not lag or (abs(pending[0]-initial_pending[0])<=1e-10 and pending[1:]==initial_pending[1:])):break
                initial=s;initial_pending=pending
            else:raise RuntimeError("Cyclic SOC/pending closure")
            ar=np.asarray(rows,float);y=a.loc[:,list(ENERGY)].copy();y.index=CLOCK;y.index.name="timestamp_lst"
            for k,idx in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=ar[:,idx]
            y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
            y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
            met,y=metrics(y,"B6",.7,hw,model,label,0)
            z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
            require(len(z)==8760 and z.status.eq("CONVERGED").all() and z.q_selected_kvar.eq(0.).all(),"Annual scope")
            require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
            require(z.night.sum()==4353 and z.command_age_hours.eq(z.night.astype(int)*int(lag)).all() and z.observation_age_hours.eq(z.night.astype(int)*int(stale)).all(),"Independent delay scopes")
            require((z.source_use_kwh-z.base_use_kwh-z.clipped_use_kwh).abs().max()<=1e-10 and (z.applied_use_kwh-z.base_use_kwh-z.override_added_use_kwh).abs().max()<=1e-10,"Command accounting")
            maxdelta=max(float(np.max(np.abs(y[k].to_numpy()-comparison[k].to_numpy()))) for k in ENERGY+EXTRA)
            changed=int(np.sum(np.abs(y.inverter_ac_kw.to_numpy()-comparison.inverter_ac_kw.to_numpy())>1e-8))
            reasons=int(np.sum(z.decision.to_numpy()!=comparison.decision.to_numpy()))
            parentfail=~comparison.strict_nominal.to_numpy(bool);fail=~z.strict_nominal.to_numpy(bool)
            if not enabled:
                fields=("start_physical_soc","requested_use_kwh","source_use_kwh","applied_use_kwh","clipped_use_kwh","requested_ac_kw","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","v_PCC","v_H01","v_H06")
                electrical_delta=max(float(np.max(np.abs(z[k].to_numpy(float)-comparison[k].to_numpy(float)))) for k in fields)
                require(maxdelta<=1e-8 and changed==0 and reasons==0 and electrical_delta<=1e-7 and np.array_equal(fail,parentfail),"Disabled signed parent parity")
                require(np.array_equal(z.applied_reason.to_numpy(),comparison.applied_reason.to_numpy()) and np.array_equal(z.command_timestamp_lst.to_numpy(),comparison.command_timestamp_lst.to_numpy()),"Disabled command provenance")
                require(np.max(np.abs(z.supervisory_predicted_min_v_pu.to_numpy()-comparison.requested_observed_min_v_pu.to_numpy()))<=1e-8,"Disabled supervisory estimate parity")
                require(z.override_added_use_kwh.eq(0.).all(),"Disabled no-op")
                parities.append(dict(policy=label,annual_rows=len(z),max_energy_delta=maxdelta,max_checked_electrical_delta=electrical_delta,changed_dispatch_hours=changed,decision_differences=reasons,strict_failure_differences=int(np.sum(fail!=parentfail)),new_AC_case_hours=new-ac_before,requests=req-req_before))
                continue
            action=z.override_added_use_kwh.gt(1e-10)
            triggered=z.night&z.pre_local_observed_min_v_pu.lt(.95)
            r=dict(policy=label,observation_delay_hours=int(stale),actuation_delay_hours=int(lag),guarded=guard,annual_rows=len(z),
                parent_failed_hours=int(parentfail.sum()),strict_fail=int(fail.sum()),rescued_parent_hours=int((parentfail&~fail).sum()),new_failed_hours=int((~parentfail&fail).sum()),common_failed_hours=int((parentfail&fail).sum()),
                override_trigger_hours=int(triggered.sum()),override_action_hours=int(action.sum()),override_mandatory_hours=int(z.override_reason.eq("LOCAL_MANDATORY_SUPPORT").sum()),override_partial_hours=int(z.override_reason.eq("LOCAL_PARTIAL_SUPPORT").sum()),override_unavailable_hours=int(z.override_reason.eq("UNAVAILABLE").sum()),override_not_improved_hours=int(z.override_reason.eq("NOT_IMPROVED").sum()),
                override_added_stored_kwh=float(z.override_added_use_kwh.sum()),override_end_below_reserve_hours=int((action&pd.Series(ar[:,0]<low+(.4-.2)*cap-1e-10,index=CLOCK)).sum()),
                current_sensor_false_safe=int((z.night&z.min_v_pu.lt(.95)&z.post_local_observed_min_v_pu.ge(.95)).sum()),
                night_below_target=int((z.night&z.min_v_pu.lt(TARGET)).sum()),min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),
                cumulative_uv_deficit_pu_h=float(np.maximum(0.,.95-z.min_v_pu.to_numpy()).sum()),annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),changed_dispatch_hours=changed,decision_differences=reasons,
                cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,initial_pending_use_kwh=initial_pending[0],final_pending_use_kwh=pending[0],requests=req-req_before,fresh_AC_case_hours=new-ac_before,
                **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
            summaries.append(r)
            pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
            print("WP4_LOCAL_OVERRIDE "+json.dumps(r,sort_keys=True),flush=True)
    require(len(parities)==4 and len(summaries)==4,"Matched comparison scope")
    pd.DataFrame(parities).to_csv(ART/"parent_parity.csv",index=False,lineterminator="\n")
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_LOCAL_OVERRIDE_M2_COMPLETE",pipeline_id=pipeline,source_refs=[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF,OBSREF],annual_rows=35040,new_AC_case_hours=new,new_LP=0,source_files_verified=15,regression_AC=2,disabled_parity_rows=35040,night_target=TARGET,
        requests=sum(x["requests"] for x in summaries+parities),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_LOCAL_OVERRIDE_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_LOCAL_OVERRIDE_M2_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF,OBSREF] and r["annual_rows"]==35040 and 2<=r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["source_files_verified"]==15 and r["regression_AC"]==2 and r["disabled_parity_rows"]==35040 and r["night_target"]==TARGET,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==4,"Summary scope")
    require(len(pd.read_csv(io.BytesIO(files["parent_parity.csv"])))==4,"Parent parity scope")
    require(len(pd.read_csv(io.BytesIO(files["new_points.csv"])))==r["new_AC_case_hours"],"Fresh point count")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    if sys.argv[1]=="selftest":age_selftest();delay_selftest();local_selftest();print("WP4_LOCAL_OVERRIDE_FIXTURES PASS")
    elif sys.argv[1]=="produce":produce()
    else:publish()
