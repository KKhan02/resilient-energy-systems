"""WP4.6c.2 M2 chronological maximum-support night comparator.
Derived from qualified WP4.6b.6. Daytime policy unchanged; at night only an
available voltage alarm and current physical limits select the applied command.
No hypothetical candidate response queries at night; actual AC is evaluated
for evidence after the command. Not device dynamics or a vendor failsafe.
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
MODE="wp4-practical-one-shot-m2"
SREF="c712f29a6e3432022a763f9aaf552421b90ed79d"
SDIR=BASE+"wp4_sensor_loss_m2/pipeline_3181046600/"
ZREF="511cfd7040500ef34d2205cd6450e6f849f90cb3"
ZDIR=BASE+"wp4_zero_command_chronological_m2/pipeline_3180840257/"
LREF="997c3fa31f1ad23541eeda736cbd4ead28307ba0"
LDIR=BASE+"wp4_local_override_m2/pipeline_3180393418/"
GREF="a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f"
GDIR=BASE+"wp4_guarded_margin_m2/pipeline_3177568996/"
MREF="59d7d2b074a3d34805234bf6a2f8fed053971f87"
MDIR=BASE+"wp4_margin_m2/pipeline_3177496835/"
CAP=30000
TARGET=.951
BREF="0a693df46c81873eecc8feaa0b33f9505a6a813f"
BDIR=BASE+"wp4_measured_day_night_m2/pipeline_3174910361/"
ART=ROOT/"remote-research"/MODE
POLICIES={"FULL_ZERO":(("PCC","H01","H06"),0.),"H01_LOST_ZERO":(("PCC","H06"),0.),"FULL_POS":(("PCC","H01","H06"),.001),"FULL_NEG":(("PCC","H01","H06"),-.001),"H01_LOST_POS":(("PCC","H06"),.001),"H01_LOST_NEG":(("PCC","H06"),-.001)}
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
CREF="f70a843cbd19b640f8077aa1eed1e64fb56d663e"
CDIR=BASE+"wp4_combined_local_bias_m2/pipeline_3181186461/"
A_POLICIES=POLICIES
POLICIES={label+"_T"+str(int(round(threshold*1000))):(available,bias,threshold)
          for threshold in (.95,.951) for label,(available,bias) in A_POLICIES.items()}
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","new_points.csv","receipt.json")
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

def masked_view(w,sensors,bias=0.):
    if not sensors:
        return dict(status="UNAVAILABLE",min_v_pu=float("nan"),max_v_pu=float("nan"),max_trafo_pct=float(w["max_trafo_pct"]),max_line_pct=0.,ac_feasible=False)
    require(bias in (-.001,0.,.001),"Registered measurement bias")
    return view(dict(w,**{"v_"+k:float(w["v_"+k])+bias for k in sensors}),sensors)

def local_override(use,l,s,cap,power,eta,eb,fresh_view,oracle):
    """Night only. Increase an already feasible physical command only for fresh undervoltage."""
    require(0<=use<=min(max(0.,s),power,l/(eta*eb),8./(eta*eb))+1e-8,"Base local command domain")
    if fresh_view["status"]=="UNAVAILABLE":return use,fresh_view,"LOCAL_MEASUREMENT_UNAVAILABLE",0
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

def sensor_selftest():
    w=dict(status="CONVERGED",v_PCC=.99,v_H01=.94,v_H06=.96,max_trafo_pct=80.)
    require(masked_view(w,("PCC","H06"))["min_v_pu"]==.96,"Lost H01 excluded")
    require(masked_view(w,("H01","H06"))["min_v_pu"]==.94,"Lost PCC excluded")
    require(masked_view(w,())["status"]=="UNAVAILABLE","Empty measurement not safe")
    require(abs(masked_view(w,("PCC","H06"),.001)["min_v_pu"]-.961)<1e-12 and abs(masked_view(w,("PCC","H06"),-.001)["min_v_pu"]-.959)<1e-12 and w["v_H06"]==.96,"Bias direction and isolation")
    def forbidden(p):raise RuntimeError("No hypothetical measurement query with all sensors absent")
    a=local_override(0.,3.,5.,21.504,8.610383666211986,.95,math.sqrt(.95),masked_view(w,()),forbidden)
    require(a[0]==0. and a[2]=="LOCAL_MEASUREMENT_UNAVAILABLE" and a[3]==0,"Empty sensor fail-closed dispatch")

def maximum_support(l,s,power,eta,eb,fresh_view,threshold):
    """Stored-energy withdrawal over the one-hour interval; no candidate oracle."""
    require(threshold in (.95,.951),"Registered trigger")
    require(all(math.isfinite(x) for x in (l,s,power,eta,eb)) and l>=0 and s>=-1e-8 and power>=0 and eta>0 and eb>0,"Physical inputs")
    if fresh_view["status"]=="UNAVAILABLE":
        return 0.,"LOCAL_MEASUREMENT_UNAVAILABLE",0
    v=float(fresh_view["min_v_pu"])
    require(math.isfinite(v),"Finite available measurement")
    if v>=threshold:return 0.,"NO_TRIGGER",0
    limit=min(max(0.,s),power,l/(eta*eb),8./(eta*eb))
    if limit<=1e-10:return 0.,"UNAVAILABLE",0
    return limit,"LOCAL_MAX_SUPPORT",0

def maximum_selftest():
    e=.95; eb=math.sqrt(.95)
    def v(x):return dict(status="CONVERGED",min_v_pu=x)
    require(maximum_support(3.,5.,8.,e,eb,v(.95),.95)==(0.,"NO_TRIGGER",0),"Exact threshold no trigger")
    require(abs(maximum_support(3.,5.,8.,e,eb,v(.95),.951)[0]-3/(e*eb))<1e-12,"Registered margin alarm and load cap")
    require(maximum_support(10.,.5,8.,e,eb,v(.94),.95)==(.5,"LOCAL_MAX_SUPPORT",0),"Energy cap")
    require(maximum_support(10.,12.,2.,e,eb,v(.94),.95)==(2.,"LOCAL_MAX_SUPPORT",0),"Battery power cap")
    require(abs(maximum_support(20.,20.,20.,e,eb,v(.94),.95)[0]-8/(e*eb))<1e-12,"Inverter cap")
    require(maximum_support(3.,0.,8.,e,eb,v(.94),.95)==(0.,"UNAVAILABLE",0),"Physical floor")
    require(maximum_support(3.,5.,8.,e,eb,dict(status="UNAVAILABLE"),.95)==(0.,"LOCAL_MEASUREMENT_UNAVAILABLE",0),"No imputed observation")
    require(maximum_support(0.,5.,8.,e,eb,v(.94),.95)==(0.,"UNAVAILABLE",0),"No export")
    require(len(POLICIES)==12,"Registered campaign")

def longest_run(flags):
    best=0;run=0
    for flag in flags:
        run=run+1 if flag else 0
        best=max(best,run)
    return best

def produce():
    pipeline=gate();selftest();age_selftest();delay_selftest();local_selftest();sensor_selftest();maximum_selftest();validate_models()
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
    lb=raw(LREF,LDIR+"new_points.csv")
    require(len(lb)==150733 and sha(lb)=="13218761869a1314879a3c307ec485587c73c2c237b8315a0901bfea6c499374","Signed qualified local override points")
    lp=pd.read_csv(io.BytesIO(lb),float_precision="round_trip")
    require(len(lp)==642 and int(lp.origin.eq("NEW_AC").sum())==640 and lp.status.eq("CONVERGED").all() and lp.q_selected_kvar.eq(0.).all(),"Local override point scope")
    lt=grouped(lp[lp.origin.eq("NEW_AC")],"request_p_kw")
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
    zb=raw(ZREF,ZDIR+"new_points.csv");require(len(zb)==194943 and sha(zb)=="ba62e424098be4fe15f812026fce1f1166ee4135cdd8401cd5c9dd6413af3eb0","Signed zero-command points")
    zp=pd.read_csv(io.BytesIO(zb),float_precision="round_trip")
    require(len(zp)==856 and int(zp.origin.eq("NEW_AC").sum())==854 and zp.status.eq("CONVERGED").all() and zp.q_selected_kvar.eq(0.).all(),"Zero-command point scope")
    zt=grouped(zp[zp.origin.eq("NEW_AC")],"request_p_kw")
    parity={}
    for key,name,digest,size in (("ALL_AVAILABLE","ZERO_COMMAND_LOCAL_annual.csv","0dc2d6967caa5cec1793c7f8ca075c5e811f10b553de05330e52175e180d598e",4340547),("ALL_LOST","ZERO_COMMAND_annual.csv","436078fab4e2d2ef7ae4c5b4268a3f28c28a88e49e427cd5e474a340ff4c3b69",4335514)):
        buf=raw(ZREF,ZDIR+name);require(len(buf)==size and sha(buf)==digest,"Signed parity "+key)
        parity[key]=pd.read_csv(io.BytesIO(buf),float_precision="round_trip")
        require(parity[key].timestamp_lst.tolist()==CLOCK_STR,"Parity clock")
    sb=raw(SREF,SDIR+"new_points.csv");require(len(sb)==12804 and sha(sb)=="22165aafaad9ac2a57a8360c62c21e5518ce65e6c281c84ac92ae3b44a7f7fe3","Signed sensor-loss points")
    sp=pd.read_csv(io.BytesIO(sb),float_precision="round_trip")
    require(len(sp)==54 and int(sp.origin.eq("NEW_AC").sum())==52 and sp.status.eq("CONVERGED").all() and sp.q_selected_kvar.eq(0.).all(),"Sensor-loss point scope")
    st=grouped(sp[sp.origin.eq("NEW_AC")],"request_p_kw")
    for key,name,digest,size in (("FULL_ZERO","ALL_AVAILABLE_annual.csv","719631c68aa4374f232453301907e89c9e3341c64a91863bcd8e902819dab746",4489523),("H01_LOST_ZERO","H01_LOST_annual.csv","6e85abdf410c623807edbc921723156af2c27cd9fff84f752ca88d55f8b0e6c3",4467774)):
        buf=raw(SREF,SDIR+name);require(len(buf)==size and sha(buf)==digest,"Signed combined parity "+key)
        parity[key]=pd.read_csv(io.BytesIO(buf),float_precision="round_trip")
        require(parity[key].timestamp_lst.tolist()==CLOCK_STR,"Combined parity clock")
    # Retain exact parent A trajectories as immutable comparison, not policy input.
    controller_a={}; apins={
        "FULL_NEG_annual.csv":(4530454,"545dbcd58d6fe952dda0aa8b2216bc763652dd1058d1194c827ca39f4235e45c"),
        "FULL_POS_annual.csv":(4523120,"f113fc301f10cfb2f4923f462a34fa95668873d5b123b05af04323043d2af250"),
        "FULL_ZERO_annual.csv":(4507065,"199f23d1ff6ae28131203485ac811b20a07ab3e894f7eca321dfbdc3cab1a431"),
        "H01_LOST_NEG_annual.csv":(4507508,"5922335b071198eb8a22b026b8451c6512b6a611dfbd195f82d5c2e708a7b352"),
        "H01_LOST_POS_annual.csv":(4502308,"92e3e7b3fa3bcda14df2b750a7511d49dee3cc4b56d3edd107bf182451e5297f"),
        "H01_LOST_ZERO_annual.csv":(4485316,"42e0184395d354a18bbc24d9a61f4f5065ec261838ce0acb517626b1732150b4"),
        "new_points.csv":(38982,"1705a072f07f30a984fce55095d650bb6d9b9b4acecbce3d853b01f60d6b1a0e"),
        "summary.csv":(3522,"1a88cec48e0f05c38ceb96449185f9fac6f09358c7e316aa148a02cffaf82a4e"),
    }
    def read_a(name):
        buf=raw(CREF,CDIR+name);size,digest=apins[name]
        require(len(buf)==size and sha(buf)==digest,"Signed controller A "+name)
        return pd.read_csv(io.BytesIO(buf),float_precision="round_trip")
    for label in A_POLICIES:
        parent=read_a(label+"_annual.csv")
        require(parent.timestamp_lst.tolist()==CLOCK_STR and len(parent)==8760 and parent.status.eq("CONVERGED").all() and parent.q_selected_kvar.eq(0.).all() and parent.grid_export_kw.eq(0.).all(),"Controller A identity "+label)
        require(np.max(np.abs(parent.demand_kw.to_numpy(float)-a.demand_kw.to_numpy(float)))<1e-8 and np.max(np.abs(parent.pv_dc_available_kw.to_numpy(float)-a.pv_dc_available_kw.to_numpy(float)))<1e-8,"Controller A inputs "+label)
        controller_a[label]=parent
    a_summary=read_a("summary.csv").set_index("policy")
    require(set(a_summary.index)==set(A_POLICIES) and len(a_summary)==6,"Controller A summary scope")
    for label,parent in controller_a.items():
        require(int((~parent.strict_nominal).sum())==int(a_summary.loc[label,"strict_fail"]),"Controller A failure parity "+label)
    cp=read_a("new_points.csv")
    require(len(cp)==166 and int(cp.origin.eq("NEW_AC").sum())==164 and cp.status.eq("CONVERGED").all() and cp.q_selected_kvar.eq(0.).all(),"Controller A point scope")
    ct=grouped(cp[cp.origin.eq("NEW_AC")],"request_p_kw")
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
    for label,(available,bias,threshold) in POLICIES.items():
        enabled=True
        policy="q0"
        req=0;used=set();new_before=new;reuse_before=reused
        def query(ts,p,pv):
            nonlocal req,reused
            req+=1;p=float(p)
            require(0<=p<=8+1e-8,"P bounds")
            cached=lookup(fresh,ts,p)
            if cached is not None:return cached
            cached=lookup(ct,ts,p)
            if cached is None:cached=lookup(st,ts,p)
            if cached is None:cached=lookup(zt,ts,p)
            if cached is None:cached=lookup(lt,ts,p)
            if cached is None:cached=lookup(gt,ts,p)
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
        initial=0.
        for it in range(1,11):
            s=initial;rows=[];elect=[]
            for idx,(ts,l,pv) in enumerate(zip(a.timestamp_lst,lv,pvvec)):
                l=float(l);pv=float(pv);isnight=pv<=1e-9;prev=s
                def observe(p):
                    return masked_view(query(ts,p,pv),available if isnight else SENSORS,bias if isnight else 0.)
                if isnight:
                    # No supervisory request, no hold-last state, no night charging.
                    direct=ch=requested=0.;reason="SUPERVISORY_COMMAND_ABSENT"
                    basep=0.;pre=query(ts,basep,pv);preview=masked_view(pre,available,bias)
                    z=lookup(nt,ts,0.)
                    require(z is not None,"Signed zero-P witness missing")
                    for k,tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("loss_kw",1e-7),("v_PCC",1e-8),("v_H01",1e-8),("v_H06",1e-8)):
                        require(abs(float(pre[k])-float(z[k]))<=tol,"Zero-P state parity "+k)
                    require(strict(pre)==strict(z),"Zero-P classification parity")
                    use=0.;localreason="DISABLED";calls=0
                    if enabled:
                        use,localreason,calls=maximum_support(l,s,hw.battery_power_dc_kw,eta,eb,preview,threshold)
                    appliedreason=localreason if use>1e-10 else reason
                    estimated=preview
                else:
                    # Same immediate unity-Q daytime controller as WP4.6b.3.
                    direct,ch,requested,estimated,reason=decision(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                    use=requested;basep=eta*(direct+eb*use)
                    pre=query(ts,basep,pv);preview=biased_view(pre,0.)
                    localreason="DAYTIME";calls=0;appliedreason=reason
                added=use-requested
                require(added>=-1e-10 and (added<=1e-10 or (enabled and isnight and preview["min_v_pu"]<threshold and appliedreason=="LOCAL_MAX_SUPPORT")),"Local action scope")
                dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                require(-1e-8<=s<=window+1e-8 and p<=l+1e-8 and p<=8.+1e-8 and 0<=use<=hw.battery_power_dc_kw+1e-8,"Physical limits")
                require(appliedreason in MANDATORY_REASONS+("LOCAL_MAX_SUPPORT",) or use<=max(0.,prev-(RESERVE-.20)*cap)+1e-8,"Optional reserve")
                actual=query(ts,p,pv);post=masked_view(actual,available if isnight else SENSORS,bias if isnight else 0.)
                require(not isnight or (requested==0. and ch==0. and (enabled or p==0.)),"Absent command semantics")
                rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,supervisory_available=not isnight,
                    requested_use_kwh=requested,applied_use_kwh=use,applied_reason=appliedreason,
                    override_enabled=enabled,override_reason=localreason,override_added_use_kwh=added,
                    local_voltage_bias_pu=bias if isnight else 0.,available_voltage_sensors="+".join(available if isnight else SENSORS),voltage_measurement_available=bool(available if isnight else SENSORS),
                    local_query_count=calls,night_trigger_pu=threshold if isnight else float("nan"),pre_local_ac_kw=basep,
                    pre_local_observed_min_v_pu=preview["min_v_pu"],pre_local_observed_pass=strict(preview),
                    pre_local_physical_min_v_pu=pre["min_v_pu"],pre_local_physical_pass=strict(pre),
                    pre_local_trafo_pct=pre["max_trafo_pct"],pre_local_line_pct=pre["max_line_pct"],
                    post_local_observed_min_v_pu=post["min_v_pu"],post_local_observed_pass=strict(post),
                    supervisory_predicted_min_v_pu=estimated["min_v_pu"] if not isnight else float("nan"),
                    strict_nominal=strict(actual),**{k:v for k,v in actual.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
            if abs(s-initial)<=1e-7:break
            initial=s
        else:raise RuntimeError("Cyclic SOC closure")
        ar=np.asarray(rows,float);y=a.loc[:,list(ENERGY)].copy();y.index=CLOCK;y.index.name="timestamp_lst"
        for k,idx in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=ar[:,idx]
        y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
        y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
        # Keep infeasible AC and proxy-loading outcomes, do not stop at negative scientific results.
        met,y=metrics(y,"B6",.7,hw,model,label,0,enforce_proxy=False)
        z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
        require(len(z)==8760 and z.status.eq("CONVERGED").all() and z.q_selected_kvar.eq(0.).all(),"Annual scope")
        require(z.night.sum()==4353 and z.supervisory_available.eq(~z.night).all(),"Night scope")
        require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
        require(z.loc[z.night,"requested_use_kwh"].eq(0.).all(),"No night supervisory request")
        zero_fail=z.night&~z.pre_local_physical_pass
        zero_uv=z.night&z.pre_local_physical_min_v_pu.lt(.95)
        zero_thermal=z.night&(z.pre_local_trafo_pct.gt(100.)|z.pre_local_line_pct.gt(100.))
        require(int(zero_fail.sum())==int(zero_uv.sum())==73 and int(zero_thermal.sum())==3 and int((zero_thermal&~zero_uv).sum())==0,"Qualified zero-command witness parity")
        require(int((z.night&z.pre_local_physical_min_v_pu.lt(TARGET)).sum())==91 and abs(float(z.loc[z.night,"pre_local_physical_min_v_pu"].min())-.9340343238380038)<1e-8,"Zero-command margin parity")
        action=z.override_added_use_kwh.gt(1e-10);fail=~z.strict_nominal
        if not available:
            require(int(action.sum())==0 and y.loc[z.night,"inverter_ac_kw"].eq(0.).all() and int((z.night&fail).sum())==73,"All-lost zero-command parity")
            require(z.loc[z.night,"pre_local_observed_min_v_pu"].isna().all() and z.loc[z.night,"override_reason"].eq("LOCAL_MEASUREMENT_UNAVAILABLE").all(),"No imputation or implied safety")
        require(z.local_query_count.eq(0).all(),"No hypothetical night queries")
        base_label=label.rsplit("_T",1)[0]
        old=controller_a[base_label]
        oldfail=~old.strict_nominal.to_numpy(bool); nowfail=fail.to_numpy(bool)
        a_row=a_summary.loc[base_label]
        r=dict(policy=label,estimator_policy=base_label,bias_pu=bias,threshold_pu=threshold,annual_rows=len(z),night_rows=int(z.night.sum()),strict_fail=int(fail.sum()),
            estimator_strict_fail=int(oldfail.sum()),rescued_vs_estimator=int((oldfail&~nowfail).sum()),new_vs_estimator=int((~oldfail&nowfail).sum()),common_vs_estimator=int((oldfail&nowfail).sum()),
            longest_consecutive_failure_hours=longest_run(nowfail),night_hypothetical_queries=int(z.local_query_count.sum()),
            hours_below_optional_reserve=int((y.physical_soc_fraction<RESERVE-1e-10).sum()),
            estimator_override_stored_kwh=float(a_row["override_added_stored_kwh"]),
            estimator_annual_import_kwh=float(a_row["annual_import_kwh"]),
            estimator_store_throughput_kwh=float(a_row["store_throughput_kwh"]),
            estimator_annual_total_usd_historical=float(a_row["annual_total_usd_historical"]),
            false_alarm_zero_command=int((z.night&~zero_uv&z.pre_local_observed_min_v_pu.lt(threshold)).sum()),
            night_fail=int((z.night&fail).sum()),day_fail=int((~z.night&fail).sum()),
            zero_night_fail=int(zero_fail.sum()),zero_night_uv=int(zero_uv.sum()),zero_night_thermal=int(zero_thermal.sum()),
            rescued_zero_night=int((zero_fail&~fail).sum()),new_night_fail=int((z.night&~zero_fail&fail).sum()),
            override_trigger_hours=int((z.night&z.pre_local_observed_min_v_pu.lt(threshold)).sum()) if enabled else 0,
            override_action_hours=int(action.sum()),override_maximum_support_hours=int(z.override_reason.eq("LOCAL_MAX_SUPPORT").sum()),override_unavailable_hours=int(z.override_reason.eq("UNAVAILABLE").sum()),
            override_added_stored_kwh=float(z.override_added_use_kwh.sum()),
            override_end_below_reserve_hours=int((action&pd.Series(ar[:,0]<low+(.4-.2)*cap-1e-10,index=CLOCK)).sum()),
            missing_voltage_hours=int((z.night&~z.voltage_measurement_available).sum()),
            zero_command_missed_uv=int((zero_uv&z.voltage_measurement_available&z.pre_local_observed_min_v_pu.ge(threshold)).sum()),
            zero_command_unobservable_uv=int((zero_uv&~z.voltage_measurement_available).sum()),
            current_sensor_false_safe=int((z.night&z.min_v_pu.lt(.95)&z.post_local_observed_min_v_pu.ge(.95)).sum()),
            below_0951=int(z.min_v_pu.lt(.951).sum()),below_097=int(z.min_v_pu.lt(.97).sum()),night_below_0951=int((z.night&z.min_v_pu.lt(.951)).sum()),
            min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),
            thermal_hours=int((z.max_trafo_pct.gt(100.)|z.max_line_pct.gt(100.)).sum()),cumulative_uv_deficit_pu_h=float(np.maximum(0.,.95-z.min_v_pu.to_numpy()).sum()),
            annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),
            cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,requests=req,fresh_AC_case_hours=new-new_before,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_PRACTICAL_ONE_SHOT "+json.dumps(r,sort_keys=True),flush=True)
    require(len(summaries)==12,"Matched scenario scope")
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_PRACTICAL_ONE_SHOT_COMPLETE",pipeline_id=pipeline,
        source_refs=[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF,OBSREF,LREF,ZREF,SREF,CREF],
        annual_rows=105120,new_AC_case_hours=new,new_LP=0,source_files_verified=30,regression_AC=2,night_thresholds=[.95,.951],screen_margin=TARGET,
        requests=sum(x["requests"] for x in summaries),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_PRACTICAL_ONE_SHOT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)

def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_PRACTICAL_ONE_SHOT_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF,BREF,MREF,GREF,BIASREF,DELAYREF,OBSREF,LREF,ZREF,SREF,CREF] and r["annual_rows"]==105120 and 2<=r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["source_files_verified"]==30 and r["regression_AC"]==2 and r["night_thresholds"]==[.95,.951] and r["screen_margin"]==TARGET,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==12,"Summary scope")
    require(len(pd.read_csv(io.BytesIO(files["new_points.csv"])))==r["new_AC_case_hours"],"Fresh point count")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)

if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    if sys.argv[1]=="selftest":age_selftest();delay_selftest();local_selftest();sensor_selftest();maximum_selftest();print("WP4_PRACTICAL_ONE_SHOT_FIXTURES PASS")
    elif sys.argv[1]=="produce":produce()
    else:publish()
