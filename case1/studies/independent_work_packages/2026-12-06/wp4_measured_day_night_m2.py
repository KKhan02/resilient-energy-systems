"""WP4.5f M2: causal replay with measured P control and two daytime Q policies.
No fresh AC or LP. A missing request stops qualification; no interpolation.
"""
from __future__ import annotations
import io, json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,raw,reference
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA,CLOCK,validate_models
from wp2_retention_cross_annual import strict,subset,CLOCK_STR
from wp2_retention_network_causal import decision,selftest
from wp4_measured_night_controller import view
MODE="wp4-measured-day-night-m2"
ART=ROOT/"remote-research"/MODE
POLICIES={"LOCAL":"local","UNITY":"q0"}
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","receipt.json")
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
def produce():
    pipeline=gate();selftest();validate_models()
    a=read("annual");o=read("night");d=read("day");q=read("q0")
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
    summaries=[]
    for label,policy in POLICIES.items():
        req=0;used=set();initial=0.
        def query(ts,p,pv):
            nonlocal req
            req+=1;p=float(p)
            require(0<=p<=8+1e-8,"P bounds")
            if pv<=1e-9:
                x=lookup(nt,ts,p)
                if x is None:
                    (ART/"missing_request.json").write_bytes(canonical(dict(policy=label,timestamp=ts,p_kw=p,night=True)))
                    raise RuntimeError("Missing signed night request "+ts)
                w=subset(x);w.update({k:float(x[k]) for k in ("v_PCC","v_H01","v_H06")})
                used.add((ts,float(x["request_p_kw"])))
            else:
                x=lookup(dt,ts,p)
                if x is None:
                    (ART/"missing_request.json").write_bytes(canonical(dict(policy=label,timestamp=ts,p_kw=p,night=False)))
                    raise RuntimeError("Missing signed daylight request "+ts)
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
            return w
        for it in range(1,6):
            s=initial;rows=[];elect=[]
            for ts,l,pv in zip(a.timestamp_lst,a.demand_kw,a.pv_dc_available_kw):
                l=float(l);pv=float(pv);isnight=pv<=1e-9
                def observe(p):
                    return view(query(ts,p,pv),SENSORS)
                direct,ch,use,observed,reason=decision(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                prev=s;dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                actual=query(ts,p,pv);obs=view(actual,SENSORS)
                require(-1e-8<=s<=window+1e-8,"SOC")
                rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,
                    observed_min_v_pu=obs["min_v_pu"],observed_pass=strict(obs),strict_nominal=strict(actual),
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
        if label=="UNITY":require(z.q_selected_kvar.eq(0.).all(),"Unity Q")
        maxdelta=max(float(np.max(np.abs(y[k].to_numpy()-a[k].to_numpy()))) for k in ENERGY+EXTRA)
        changed=int(np.sum(np.abs(y.inverter_ac_kw.to_numpy()-a.inverter_ac_kw.to_numpy())>1e-8))
        reasons=int(np.sum(z.decision.to_numpy()!=a.decision.to_numpy()))
        gap=z.observed_min_v_pu-z.min_v_pu
        r=dict(policy=label,annual_rows=len(z),strict_fail=int((~z.strict_nominal).sum()),night_fail=int((z.night&~z.strict_nominal).sum()),day_fail=int((~z.night&~z.strict_nominal).sum()),
            hidden_fail=int((~z.strict_nominal&z.observed_pass).sum()),below_097=int((z.min_v_pu<.97).sum()),min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),
            max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),
            blind_records=int((gap>1e-8).sum()),max_blind_gap_pu=float(gap.max()),changed_dispatch_hours=changed,decision_differences=reasons,max_energy_delta=maxdelta,
            cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,requests=req,unique_signed_requests=len(used),missing_requests=0,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_DAY_NIGHT "+json.dumps(r,sort_keys=True),flush=True)
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_DAY_NIGHT_COMPLETE",pipeline_id=pipeline,source_refs=[NREF,DREF,QREF],annual_rows=17520,new_AC_case_hours=0,new_LP=0,source_files_verified=4,
        requests=sum(x["requests"] for x in summaries),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_DAY_NIGHT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_DAY_NIGHT_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF] and r["annual_rows"]==17520 and r["new_AC_case_hours"]==0 and r["new_LP"]==0 and r["source_files_verified"]==4,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==2,"Summary scope")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=0,producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    produce() if sys.argv[1]=="produce" else publish()
