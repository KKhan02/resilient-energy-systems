"""WP4.5c matched M1/M3 extension of qualified M2 night comparator."""
import csv, io, json, math, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,prepare,raw,reference
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA,CLOCK
from wp2_retention_cross_annual import strict,subset,CLOCK_STR
from wp2_retention_network_causal import decision,selftest
from wp4_voltage_sensor_placement import inputs,compare
MODE="wp4-measured-night-controller"
ART=ROOT/"remote-research"/MODE
PARENT="f014587cf1e693997ee39ff6e976b5b6b77f4b0b"
SAMPLE=BASE+"wp4_voltage_sensor_placement_2026-12-08/pipeline_3171877764/points.csv"
SAMPLE_SHA="e7e2a1d3973e5bfc55b21bdc30b127c3c1d90a85dba5b1aa41daee4ccf31255e"
SOURCE="0d37821f7077b4b8f272b032947acdfeb3a543e4"
DIR=""
FACTOR=""
PF=0.
LENGTH=0.
SAMPLE_ROWS=0
FACTORS={"M1":("retention_network_causal_m1/pipeline_3169926652/",.95,1.,405),"M3":("retention_network_causal_m3/pipeline_3169926652/",1.,1.6,385)}
def configure(factor):
    global FACTOR,PF,LENGTH,SAMPLE_ROWS,DIR,MODE,ART
    require(factor in FACTORS,"Matched factor")
    FACTOR=factor
    folder,PF,LENGTH,SAMPLE_ROWS=FACTORS[factor]
    DIR=BASE+folder
    MODE="wp4-measured-night-controller-"+factor.lower()
    ART=ROOT/"remote-research"/MODE
POLICIES={"PCC":("PCC",),"H01":("PCC","H01"),"H01_H06":("PCC","H01","H06")}
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","oracle.csv","receipt.json")
CAP=30000
def view(w,sensors):
    # No true household extrema, line loading or hidden feasibility enter night decision.
    require(w["status"]=="CONVERGED","Unavailable measurement")
    vs=[float(w["v_"+k]) for k in sensors]
    tr=float(w["max_trafo_pct"])
    return dict(status="CONVERGED",min_v_pu=min(vs),max_v_pu=max(vs),max_trafo_pct=tr,max_line_pct=0.,
                ac_feasible=min(vs)>=.95 and max(vs)<=1.05 and tr<=100.)
def produce():
    pipeline=gate();selftest()
    inputs() # verifies all six signed R40 source files
    pins=json.loads(raw("HEAD",BASE+"wp4_controller_implementation_2026-12-08/source_manifest.json"))["files"]
    def read(n):
        b=raw(SOURCE,DIR+n);p=pins[DIR+n]
        require(len(b)==p["bytes"] and sha(b)==p["sha256"],"Source "+n)
        return pd.read_csv(io.BytesIO(b),float_precision="round_trip")
    a=read("B6_annual.csv");o=read("oracle.csv")
    require(a.timestamp_lst.tolist()==CLOCK_STR and a.strict_nominal.all(),"C0 annual")
    signed_sample=raw(PARENT,SAMPLE);require(sha(signed_sample)==SAMPLE_SHA,"Sensor sample SHA")
    sample=pd.read_csv(io.BytesIO(signed_sample),float_precision="round_trip")
    sample=sample[sample.factor.eq(FACTOR)]
    require(len(sample)==SAMPLE_ROWS,"Matched nodal sample")
    _,v6,ids,trace,_,_,_,_=prepare()
    model=load_existing_pypsa_model(ROOT);hw=reference("B6")[1]
    eta=model.ETA_INV;eb=model.ETA_BAT;low,high,cap=bounds(hw,.7);window=high-low
    require(hw.inverter_kva==8 and len(ids)==10 and np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Matched inputs")
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,LENGTH);net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network")
    x=a.set_index("timestamp_lst"); archive={}; samples={}
    for w in o.to_dict("records"):
        archive.setdefault(w["timestamp_lst"],[]).append((float(w["request_p_kw"]),w))
    for w in sample.to_dict("records"):
        samples.setdefault(w["timestamp_lst"],[]).append((float(w["p_kw"]),w))
    cache={};probes=[];new=0;reuse=0;hits=0
    ART.mkdir(parents=True,exist_ok=False)
    def lookup(entries,p):
        return next((w for q,w in entries if abs(q-p)<=1e-10),None)
    def solve(ts,p):
        nonlocal new
        require(new<CAP,"New AC budget")
        new+=1;t=pd.Timestamp(ts);pv=float(x.at[ts,"pv_dc_available_kw"])
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],PF,p,8.,pv,.25,9,"pvbess",pp)
        require(w["status"]=="CONVERGED","AC failure "+ts)
        z=subset(w)
        if pv<=1e-9:
            z.update(v_PCC=float(net.res_bus.at[meta["inv_bus"],"vm_pu"]),
                     **{"v_"+h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ("H01","H06")})
        return z
    # Regress both the missed and supported point and one daylight point.
    for ts in ("2025-09-22 20:00:00","2025-09-09 12:00:00"):
        p=float(x.at[ts,"inverter_ac_kw"]);old=lookup(archive[ts],p)
        require(old is not None,"Regression witness")
        w=solve(ts,float(old["request_p_kw"]));compare(w,old)
        sn=lookup(samples.get(ts,[]),p)
        if sn is not None:
            for k in ("v_PCC","v_H01","v_H06"):require(abs(w[k]-float(sn[k]))<=1e-8,"Sensor regression")
    def query(ts,p):
        nonlocal reuse,hits
        p=float(p);require(0<=p<=8+1e-8,"P bounds")
        entries=cache.setdefault(ts,[]);w=lookup(entries,p)
        if w is not None:hits+=1;return w
        old=lookup(archive.get(ts,[]),p);sn=lookup(samples.get(ts,[]),p)
        night=float(x.at[ts,"pv_dc_available_kw"])<=1e-9
        if old is not None and (not night or sn is not None):
            w=subset(old)
            if night:w.update({k:float(sn[k]) for k in ("v_PCC","v_H01","v_H06")})
            origin="SIGNED_NODAL" if night else "SIGNED_DAY"
            reuse+=1
        else:
            w=solve(ts,p);origin="NEW_AC"
            if old is not None:compare(w,old)
        require(abs(float(w["inverter_ac_kw"])-p)<=1e-8,"P identity")
        entries.append((p,w));probes.append(dict(request_p_kw=p,origin=origin,**w))
        return w
    summaries=[]
    for label,sensors in POLICIES.items():
        initial=0.
        for it in range(1,6):
            s=initial;rows=[];elect=[]
            for ts,l,pv in zip(a.timestamp_lst,a.demand_kw,a.pv_dc_available_kw):
                l=float(l);pv=float(pv);night=pv<=1e-9
                def observe(p):
                    w=query(ts,p)
                    return view(w,sensors) if night else w
                d,ch,use,observed,reason=decision(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                prev=s;dis=use*eb;s+=eb*ch-use;p=eta*(d+dis)
                actual=query(ts,p);obs=observe(p)
                require(-1e-8<=s<=window+1e-8 and abs(float(actual["inverter_ac_kw"])-p)<1e-8,"SOC/P")
                rows.append((low+s,d+ch,ch,dis,p,max(0.,l-p),pv-d-ch))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=night,
                    observed_min_v_pu=obs["min_v_pu"],observed_pass=strict(obs),strict_nominal=strict(actual),
                    **{k:v for k,v in actual.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
            if abs(s-initial)<=1e-7:break
            initial=s
        else:raise RuntimeError("Cyclic SOC closure")
        ar=np.array(rows);y=a.loc[:,list(ENERGY)].copy();y.index=CLOCK;y.index.name="timestamp_lst"
        for k,i in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=ar[:,i]
        y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
        y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
        met,y=metrics(y,"B6",.7,hw,model,label,0)
        z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
        require(len(z)==8760 and z.status.eq("CONVERGED").all(),"Annual scope")
        require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
        r=dict(factor=FACTOR,policy=label,annual_rows=len(z),strict_fail=int((~z.strict_nominal).sum()),night_fail=int((z.night&~z.strict_nominal).sum()),day_fail=int((~z.night&~z.strict_nominal).sum()),
            hidden_night_fail=int((z.night&~z.strict_nominal&z.observed_pass).sum()),below_095=int((z.min_v_pu<.95).sum()),below_097=int((z.min_v_pu<.97).sum()),
            min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),
            annual_loss_kwh=float(z.loss_kw.sum()),cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_NIGHT_POLICY "+json.dumps(r,sort_keys=True),flush=True)
    require(len(probes)==new-2+reuse,"Oracle count")
    pd.DataFrame(probes).to_csv(ART/"oracle.csv",index=False,lineterminator="\n")
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    r=dict(status="WP4_NIGHT_CONTROLLER_COMPLETE",factor=FACTOR,pipeline_id=pipeline,source_commit=SOURCE,sensor_commit=PARENT,annual_rows=26280,new_AC_case_hours=new,regression_AC=2,unique_requests=len(probes),signed_requests=reuse,cache_hits=hits,new_LP=0,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(r));print("WP4_NIGHT_RECEIPT "+json.dumps(r,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_NIGHT_CONTROLLER_COMPLETE" and r["factor"]==FACTOR and r["pipeline_id"]==pipeline and r["source_commit"]==SOURCE and r["sensor_commit"]==PARENT and r["annual_rows"]==26280 and r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["regression_AC"]==2,"Receipt")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for label in POLICIES:
        z=pd.read_csv(io.BytesIO(files[label+"_annual.csv"]));require(z.timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==3 and len(pd.read_csv(io.BytesIO(files["oracle.csv"])))==r["unique_requests"],"Table scope")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ("produce","publish"),"Command")
    configure(sys.argv[2])
    produce() if sys.argv[1]=="produce" else publish()
