"""WP4.6a.5 matched M1/M3 guarded margin sensitivity. Reuse qualified M2 policy unchanged, factor-specific signed archives only."""
from __future__ import annotations
import io, json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,raw,reference,prepare
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA,CLOCK,validate_models
from wp2_retention_cross_annual import strict,subset,CLOCK_STR
from wp2_retention_network_causal import decision,selftest,RESERVE
from wp4_measured_night_controller import view
from wp4_guarded_margin_m2 import guarded_decision, margin_decision, TARGET
import wp4_measured_day_night_matched as matched
from wp2_retention_network_causal import FACTORS
MODE=ART=FACTOR=None
CAP=30000
POLICIES={"GUARDED":"q0"}
NAMES=("GUARDED_annual.csv","summary.csv","new_points.csv","receipt.json")
BASELINES={
 "M1":("1bafe69a6e499a01f4f21726d4d546df7d3e6665",2997061,"262a4fa96baffa710989334b0b1d859c5962c13177f454a1eaf3f64c8c53a299",78,10),
 "M3":("0404e8a50b67a978e5bb9e204ffaeee07c88c732",2994823,"0b67320ea053093409350d5cd0a50b465a4c07c6a77ed0286c070375a6c40303",55,4)}
def configure(factor):
    global MODE,ART,FACTOR,BREF,BSIZE,BSHA,EXPOSED,BELOW,BDIR,NREF,DREF,QREF,NO,NN,ND,NQ,PINS,PF,LENGTH
    require(factor in BASELINES,"Matched factor")
    FACTOR=factor
    matched.configure(factor)
    NREF,DREF,QREF,NO,NN,ND,NQ,PINS=matched.NREF,matched.DREF,matched.QREF,matched.NO,matched.NN,matched.ND,matched.NQ,matched.PINS
    BREF,BSIZE,BSHA,EXPOSED,BELOW=BASELINES[factor]
    BDIR=BASE+"wp4_measured_day_night_"+factor.lower()+"/pipeline_3176002643/"
    PF,LENGTH,_=FACTORS[factor]
    MODE="wp4-guarded-margin-"+factor.lower()
    ART=ROOT/"remote-research"/MODE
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
def produce():
    pipeline=gate();selftest();validate_models()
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
    a=read("annual");o=read("night");d=read("day");q=read("q0")
    b=raw(BREF,BDIR+"UNITY_annual.csv")
    require(len(b)==BSIZE and sha(b)==BSHA,"Signed baseline")
    baseline=pd.read_csv(io.BytesIO(b),float_precision="round_trip")
    require(baseline.timestamp_lst.tolist()==CLOCK_STR and baseline.strict_nominal.all() and baseline.q_selected_kvar.eq(0.).all(),"Baseline identity")
    ex=baseline.night&baseline.min_v_pu.lt(TARGET)
    require(int(ex.sum())==EXPOSED and int((ex&baseline.observed_min_v_pu.ge(TARGET)).sum())==0 and int((ex&baseline.start_physical_soc.lt(.4)).sum())==BELOW and int((~baseline.night&baseline.min_v_pu.lt(TARGET)).sum())==0,"Baseline margin classification")
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,LENGTH);net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
    require(np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Matched load")
    require(a.timestamp_lst.tolist()==CLOCK_STR and len(a)==8760 and a.strict_nominal.all(),"Annual pair source")
    require(len(o)==NO and len(d)==ND and len(q)==909,"Signed table scope")
    night=o[o.v_PCC.notna()].copy();q=q[q.factor.eq(FACTOR)].copy()
    require(len(night)==NN and len(q)==NQ and d.is_final.sum()==4407 and d.factor.eq(FACTOR).all(),"Exact daylight/night scope")
    require(d.strict_local.all() and q.strict_q0.all(),"Daylight nominal")
    require(night.q_selected_kvar.eq(0.).all() and night.status.eq("CONVERGED").all(),"Night evidence")
    require(np.max(np.abs(d.local_q_selected_kvar-d.old_q_selected_kvar))<=1e-10,"Local Q parity")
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
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],PF,p,8.,pv,0.,9,"pvbess",pp)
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
    for label,policy in POLICIES.items():
        req=0;used=set();initial=0.
        def query(ts,p,pv):
            nonlocal req,reused
            req+=1;p=float(p)
            require(0<=p<=8+1e-8,"P bounds")
            cached=lookup(fresh,ts,p)
            if cached is not None:return cached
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
        for it in range(1,6):
            s=initial;rows=[];elect=[]
            for ts,l,pv in zip(a.timestamp_lst,a.demand_kw,a.pv_dc_available_kw):
                l=float(l);pv=float(pv);isnight=pv<=1e-9
                def observe(p):
                    return view(query(ts,p,pv),SENSORS)
                args=(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                direct,ch,use,observed,reason=guarded_decision(*args) if isnight else decision(*args)
                prev=s;dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                actual=query(ts,p,pv);obs=view(actual,SENSORS)
                require(-1e-8<=s<=window+1e-8,"SOC")
                rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,
                    observed_min_v_pu=obs["min_v_pu"],observed_pass=strict(obs),observed_target_pass=strict(obs) and float(obs["min_v_pu"])>=(TARGET if isnight else .95),strict_nominal=strict(actual),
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
        if label=="GUARDED":require(z.q_selected_kvar.eq(0.).all(),"Unity Q")
        maxdelta=max(float(np.max(np.abs(y[k].to_numpy()-baseline[k].to_numpy()))) for k in ENERGY+EXTRA)
        changed=int(np.sum(np.abs(y.inverter_ac_kw.to_numpy()-baseline.inverter_ac_kw.to_numpy())>1e-8))
        reasons=int(np.sum(z.decision.to_numpy()!=baseline.decision.to_numpy()))
        gap=z.observed_min_v_pu-z.min_v_pu
        r=dict(policy=label,annual_rows=len(z),night_below_target=int((z.night&z.min_v_pu.lt(TARGET)).sum()),night_observed_below_target=int((z.night&z.observed_min_v_pu.lt(TARGET)).sum()),night_hidden_margin_fail=int((z.night&z.min_v_pu.lt(TARGET)&z.observed_min_v_pu.ge(TARGET)).sum()),day_below_target=int((~z.night&z.min_v_pu.lt(TARGET)).sum()),strict_fail=int((~z.strict_nominal).sum()),night_fail=int((z.night&~z.strict_nominal).sum()),day_fail=int((~z.night&~z.strict_nominal).sum()),
            hidden_fail=int((~z.strict_nominal&z.observed_pass).sum()),below_097=int((z.min_v_pu<.97).sum()),min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),
            max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),
            blind_records=int((gap>1e-8).sum()),max_blind_gap_pu=float(gap.max()),changed_dispatch_hours=changed,decision_differences=reasons,max_energy_delta=maxdelta,
            cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,requests=req,unique_signed_requests=len(used),fresh_AC_case_hours=new,archived_requests=reused,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_GUARDED_MARGIN "+json.dumps(r,sort_keys=True),flush=True)
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_GUARDED_MARGIN_MATCHED_COMPLETE",pipeline_id=pipeline,source_refs=[NREF,DREF,QREF,BREF],factor=FACTOR,annual_rows=8760,new_AC_case_hours=new,new_LP=0,source_files_verified=5,regression_AC=2,night_target=TARGET,
        requests=sum(x["requests"] for x in summaries),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_GUARDED_MARGIN_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_GUARDED_MARGIN_MATCHED_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF,BREF] and r["factor"]==FACTOR and r["annual_rows"]==8760 and 2<=r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["source_files_verified"]==5 and r["regression_AC"]==2 and r["night_target"]==TARGET,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==1,"Summary scope")
    require(len(pd.read_csv(io.BytesIO(files["new_points.csv"])))==r["new_AC_case_hours"],"Fresh point count")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ("produce","publish"),"Command")
    configure(sys.argv[2])
    produce() if sys.argv[1]=="produce" else publish()
