"""WP4.6b.2B M2 nighttime frozen-network-state estimator age.
Prior hour counterfactual AC responses; immediate actuation and current local load/SOC limits.
A hypothetical information sensitivity, not a physical meter or field latency specification.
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
MODE="wp4-observation-delay-m2"
GREF="a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f"
GDIR=BASE+"wp4_guarded_margin_m2/pipeline_3177568996/"
MREF="59d7d2b074a3d34805234bf6a2f8fed053971f87"
MDIR=BASE+"wp4_margin_m2/pipeline_3177496835/"
CAP=30000
TARGET=.951
BREF="0a693df46c81873eecc8feaa0b33f9505a6a813f"
BDIR=BASE+"wp4_measured_day_night_m2/pipeline_3174910361/"
ART=ROOT/"remote-research"/MODE
POLICIES={"NOMINAL_REF":(False,False),"GUARDED_REF":(True,False),"NOMINAL_STALE":(False,True),"GUARDED_STALE":(True,True)}
BIASREF="82146fe7d7d2eb37574e5e2fabad9600c8848ad6"
BIASDIR=BASE+"wp4_bias_m2/pipeline_3178862857/"
DELAYREF="a38953fee70ebf6dc2f5e454c24b69d9f5330460"
DELAYDIR=BASE+"wp4_actuation_delay_m2/pipeline_3179182573/"
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","new_points.csv","domain_preflight.csv","receipt.json")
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

def produce():
    pipeline=gate();selftest();age_selftest();validate_models()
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
    # Native preflight only: exercise prior-state P without changing actual dispatch.
    lv=a.demand_kw.to_numpy(float); pvvec=a.pv_dc_available_kw.to_numpy(float)
    nightvec=pvvec<=1e-9; oldlv=np.roll(lv,1)
    bpvec=baseline.inverter_ac_kw.to_numpy(float)
    upper=np.minimum(np.minimum(lv,8.),eta*eb*np.minimum(np.maximum(0.,(baseline.start_physical_soc.to_numpy(float)-.2)*cap),hw.battery_power_dc_kw))
    def peak(values,mask):
        require(bool(mask.any()),"Domain test population")
        return int(np.argmax(np.where(mask,values,-np.inf)))
    picks=(("MAX_REQUEST_EXCESS",peak(bpvec-oldlv,nightvec)),
           ("MAX_FEASIBLE_EXCESS",peak(upper-oldlv,nightvec)),
           ("MAX_INTERIOR_REQUEST_EXCESS",peak(bpvec-oldlv,nightvec&np.roll(nightvec,1))),
           ("CYCLIC_BOUNDARY",0))
    diag=[]
    require(nightvec[0] and bpvec[picks[0][1]]>oldlv[picks[0][1]]+1e-8 and upper[picks[1][1]]>oldlv[picks[1][1]]+1e-8,"Prior-state domain witnesses")
    for tag,i in picks:
        prior=observation_index(i,True,len(lv))
        for kind,k,power in (("PRIOR_ZERO",prior,0.),("PRIOR_REQUEST",prior,bpvec[i]),("PRIOR_UPPER",prior,upper[i]),("CURRENT_REFERENCE",i,bpvec[i])):
            w=solve(CLOCK_STR[k],float(power),float(pvvec[k]),"DOMAIN_PREFLIGHT")
            if kind=="CURRENT_REFERENCE":
                require(abs(float(w["min_v_pu"])-float(baseline.iloc[i].min_v_pu))<=1e-8,"Domain current-reference parity")
            diag.append(dict(witness=tag,point=kind,decision_timestamp_lst=CLOCK_STR[i],evaluated_timestamp_lst=CLOCK_STR[k],
                age_hours=int(k!=i),cyclic_wrap=bool(i==0 and k!=i),evaluated_demand_kw=float(lv[k]),current_demand_kw=float(lv[i]),
                request_p_kw=float(power),above_evaluated_demand=bool(power>lv[k]+1e-8),
                ext_grid_import_kw=float(net.res_ext_grid.p_mw.sum())*1000./3.,
                status=w["status"],min_v_pu=w["min_v_pu"],max_v_pu=w["max_v_pu"],
                max_trafo_pct=w["max_trafo_pct"],max_line_pct=w["max_line_pct"],q_selected_kvar=w["q_selected_kvar"]))
            # Diagnostic points remain independent of production signed-cache priority.
    require(len(diag)==16 and any(x["point"]=="PRIOR_REQUEST" and x["above_evaluated_demand"] for x in diag),"Native prior-domain coverage")
    pd.DataFrame(diag).to_csv(ART/"domain_preflight.csv",index=False,lineterminator="\n")
    for label,(guard,stale) in POLICIES.items():
        policy="q0";comparison=guarded if guard else baseline
        req=0;used=set();initial=0.;new_before=new;reuse_before=reused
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
        for it in range(1,11):
            s=initial;rows=[];elect=[]
            for idx,(ts,l,pv) in enumerate(zip(a.timestamp_lst,a.demand_kw,a.pv_dc_available_kw)):
                l=float(l);pv=float(pv);isnight=pv<=1e-9
                aged=bool(stale and isnight)
                obsidx=observation_index(idx,aged,len(lv))
                obsts=CLOCK_STR[obsidx];obspv=float(pvvec[obsidx]);obsload=float(lv[obsidx])
                seen=[]
                def observe(p):
                    # Only the selected exogenous state may answer counterfactual policy queries.
                    seen.append(float(p))
                    return biased_view(query(obsts,p,obspv),0.)
                args=(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                direct,ch,use,observed,reason=guarded_decision(*args) if isnight and guard else decision(*args)
                prev=s;dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                require(p<=l+1e-8 and p<=8.+1e-8 and dis<=hw.battery_power_dc_kw+1e-8,"Applied power/no-export limit")
                require(reason in MANDATORY_REASONS or use<=max(0.,prev-(RESERVE-.20)*cap)+1e-8,"Applied optional reserve limit")
                require(any(abs(q-p)<=1e-8 for q in seen),"Selected P was evaluated by estimator")
                # Current physical query occurs only AFTER the decision has completed.
                actual=query(ts,p,pv);current=biased_view(actual,0.);obs=observed
                if not aged:
                    require(strict(obs)==strict(current) and all(abs(float(obs[k])-float(current[k]))<=1e-8 for k in ("min_v_pu","max_v_pu","max_trafo_pct")),"Immediate estimator parity")
                require(-1e-8<=s<=window+1e-8,"SOC")
                rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                elect.append(dict(measurement_bias_pu=0.,decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,
                    observation_age_hours=int(aged),observation_timestamp_lst=obsts,observation_cyclic_wrap=bool(aged and idx==0),
                    estimator_demand_kw=obsload,estimator_pv_dc_available_kw=obspv,estimator_query_count=len(seen),
                    estimator_queries_above_demand=sum(q>obsload+1e-8 for q in seen),estimator_final_above_demand=bool(p>obsload+1e-8),
                    command_age_hours=0,command_timestamp_lst=ts,requested_use_kwh=use,source_use_kwh=use,applied_use_kwh=use,applied_reason=reason,clipped_use_kwh=0.,
                    requested_ac_kw=p,requested_observed_min_v_pu=obs["min_v_pu"],requested_observed_pass=strict(obs),
                    observed_min_v_pu=obs["min_v_pu"],observed_pass=strict(obs),observed_target_pass=strict(obs) and float(obs["min_v_pu"])>=(TARGET if isnight else .95),
                    observed_max_v_pu=obs["max_v_pu"],observed_max_trafo_pct=obs["max_trafo_pct"],
                    current_measured_min_v_pu=current["min_v_pu"],current_measured_pass=strict(current),strict_nominal=strict(actual),
                    **{k:v for k,v in actual.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
            if abs(s-initial)<=1e-7:break
            initial=s
        else:raise RuntimeError("Cyclic SOC closure")
        ar=np.asarray(rows,float);y=a.loc[:,list(ENERGY)].copy();y.index=CLOCK;y.index.name="timestamp_lst"
        for k,i in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=ar[:,i]
        y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
        y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
        met,y=metrics(y,"B6",.7,hw,model,label,0)
        z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
        require(len(z)==8760 and z.status.eq("CONVERGED").all(),"Annual scope")
        require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
        require(z.night.sum()==4353 and z.loc[z.night,"q_selected_kvar"].eq(0.).all(),"Night Q")
        require(z.q_selected_kvar.eq(0.).all(),"Unity Q")
        optional=z.applied_reason.str.startswith("MARGIN_ABOVE_RESERVE")&z.applied_use_kwh.gt(1e-10)
        require((y.loc[optional,"physical_soc_fraction"]>=.4-1e-10).all() if "physical_soc_fraction" in y else (np.asarray(rows)[optional.to_numpy(),0]>=low+(.4-.2)*cap-1e-10).all(),"Guard reserve")
        maxdelta=max(float(np.max(np.abs(y[k].to_numpy()-comparison[k].to_numpy()))) for k in ENERGY+EXTRA)
        changed=int(np.sum(np.abs(y.inverter_ac_kw.to_numpy()-comparison.inverter_ac_kw.to_numpy())>1e-8))
        reasons=int(np.sum(z.decision.to_numpy()!=comparison.decision.to_numpy()))
        if not stale:
            require(maxdelta<=1e-8 and changed==0 and reasons==0 and np.array_equal(z.strict_nominal.to_numpy(),comparison.strict_nominal.to_numpy()),"Zero-delay signed reference parity")
            require(z.observation_age_hours.eq(0).all(),"Zero-age estimator identity")
        else:
            require(z.observation_age_hours.eq(z.night.astype(int)).all(),"Night-only age")
        require(z.command_age_hours.eq(0).all() and z.clipped_use_kwh.eq(0.).all(),"Immediate actuation in all cases")
        expected=[CLOCK_STR[observation_index(k,bool(stale and nightvec[k]),len(lv))] for k in range(len(lv))]
        require(z.observation_timestamp_lst.tolist()==expected,"Estimator state provenance")
        require((z.source_use_kwh-z.applied_use_kwh-z.clipped_use_kwh).abs().max()<=1e-10,"Command accounting")
        gap=z.observed_min_v_pu-z.min_v_pu
        r=dict(policy=label,observation_delay_hours=int(stale),actuation_delay_hours=0,guarded=guard,annual_rows=len(z),optional_actions=int(optional.sum()),
            aged_hours=int(z.observation_age_hours.sum()),estimator_queries_above_demand=int(z.estimator_queries_above_demand.sum()),
            estimator_above_demand_hours=int(z.estimator_queries_above_demand.gt(0).sum()),estimator_final_above_demand_hours=int(z.estimator_final_above_demand.sum()),
            current_sensor_false_safe=int((z.night&z.min_v_pu.lt(.95)&z.current_measured_min_v_pu.ge(.95)).sum()),voltage_false_safe=int((z.night&z.min_v_pu.lt(.95)&z.observed_min_v_pu.ge(.95)).sum()),voltage_false_alarm=int((z.night&z.min_v_pu.ge(.95)&z.observed_min_v_pu.lt(.95)).sum()),night_below_target=int((z.night&z.min_v_pu.lt(TARGET)).sum()),night_observed_below_target=int((z.night&z.observed_min_v_pu.lt(TARGET)).sum()),night_hidden_margin_fail=int((z.night&z.min_v_pu.lt(TARGET)&z.observed_min_v_pu.ge(TARGET)).sum()),day_below_target=int((~z.night&z.min_v_pu.lt(TARGET)).sum()),strict_fail=int((~z.strict_nominal).sum()),night_fail=int((z.night&~z.strict_nominal).sum()),day_fail=int((~z.night&~z.strict_nominal).sum()),
            hidden_fail=int((~z.strict_nominal&z.observed_pass).sum()),below_097=int((z.min_v_pu<.97).sum()),min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),
            max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),
            blind_records=int((gap>1e-8).sum()),max_blind_gap_pu=float(gap.max()),changed_dispatch_hours=changed,decision_differences=reasons,max_energy_delta=maxdelta,
            cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,requests=req,unique_signed_requests=len(used),fresh_AC_case_hours=new-new_before,archived_requests=reused-reuse_before,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_OBSERVATION_DELAY "+json.dumps(r,sort_keys=True),flush=True)
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_OBSERVATION_DELAY_M2_COMPLETE",pipeline_id=pipeline,source_refs=[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF],annual_rows=35040,new_AC_case_hours=new,new_LP=0,source_files_verified=10,regression_AC=2,domain_preflight_AC=16,night_target=TARGET,
        requests=sum(x["requests"] for x in summaries),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_OBSERVATION_DELAY_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_OBSERVATION_DELAY_M2_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF] and r["annual_rows"]==35040 and 2<=r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["source_files_verified"]==10 and r["regression_AC"]==2 and r["domain_preflight_AC"]==16 and r["night_target"]==TARGET,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==4,"Summary scope")
    require(len(pd.read_csv(io.BytesIO(files["domain_preflight.csv"])))==16,"Native domain preflight scope")
    require(len(pd.read_csv(io.BytesIO(files["new_points.csv"])))==r["new_AC_case_hours"],"Fresh point count")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    if sys.argv[1]=="selftest":age_selftest();print("WP4_AGE_FIXTURES PASS")
    elif sys.argv[1]=="produce":produce()
    else:publish()
