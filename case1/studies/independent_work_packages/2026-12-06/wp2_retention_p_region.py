"""WP2 retained-capacity event P region pilot; static AC witnesses, no new dispatch."""
from __future__ import annotations
import csv, io, json, math, os, sys
from pathlib import Path
import pandas as pd
import numpy as np
from wp2_retention_ac import (ROOT, BASE, FACTORS, prepare, signed, gate, require, sha,
                              canonical, destination, publish_exact)
from wp2_retained_dispatch import load_existing_pypsa_model
REF="6e998062372802b79bcddf275a4037c0c721593b"
SAMPLE=BASE+"retention_ac/pipeline_3161443286/sample.csv"
SAMPLE_SHA="a776796a5c2e81d9de5ab1f41896f77a277ef57bea6ab1a5991ec74855acc910"
MODE="wp2-retention-p-region"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","summary.csv","chronology.csv","receipt.json")
TIMES=pd.date_range("2025-09-24 16:00:00",periods=7,freq="h")
GRID=17
TOL=.001
CAP=64
def key(p): return round(float(p),10)
def refine(cache, evaluate):
    # Preserve all tested points; do not assume globally monotonic feasibility.
    while True:
        pts=sorted(cache)
        brackets=[(a,b) for a,b in zip(pts,pts[1:]) if b-a>TOL
                  and cache[a]["status"]==cache[b]["status"]=="CONVERGED"
                  and bool(cache[a]["ac_feasible"])!=bool(cache[b]["ac_feasible"])]
        if not brackets or len(cache)>=CAP: break
        a,b=max(brackets,key=lambda ab:ab[1]-ab[0])
        evaluate((a+b)/2,"REFINEMENT")
    pts=sorted(cache)
    unresolved=sum(b-a>TOL and cache[a]["status"]==cache[b]["status"]=="CONVERGED"
        and bool(cache[a]["ac_feasible"])!=bool(cache[b]["ac_feasible"]) for a,b in zip(pts,pts[1:]))
    return unresolved
def components(cache):
    runs=[]; run=[]
    for p,r in sorted(cache.items()):
        if r["status"]=="CONVERGED" and bool(r["ac_feasible"]): run.append(p)
        elif run: runs.append((run[0],run[-1]));run=[]
    if run:runs.append((run[0],run[-1]))
    return runs
def selftest():
    c={}
    def ev(p,origin): c[key(p)]={"status":"CONVERGED","ac_feasible":.2<=p<=.4 or .7<=p<=.9}
    for p in np.linspace(0,1,17):ev(p,"GRID")
    require(refine(c,ev)==0 and len(c)<=CAP and len(components(c))==2,"Synthetic separated components")
    require(components({0:{"status":"AC_FAILURE","ac_feasible":False}})==[],"Nonconvergence")
def produce():
    pipeline=gate();selftest()
    plan,v6,ids,trace,frames,hws,signatures,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    model=load_existing_pypsa_model(ROOT);hw=hws["B5"]
    require(hw.inverter_kva==8 and hw.battery_power_dc_kw>0,"Signed hardware")
    parent=pd.read_csv(io.BytesIO(signed(REF,SAMPLE,SAMPLE_SHA)),float_precision="round_trip")
    require(len(parent)==960 and not parent.duplicated(["group","retention_pct","pf","length_factor","timestamp_lst"]).any(),"Parent keys")
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];summ=[];chron=[];regressions=0;new=0
    f=frames["B5",70]
    for t in TIMES:
        x=f.loc[t];pr=f.loc[t-pd.Timedelta(hours=1)]
        chron.append({"timestamp_lst":str(t),"demand_kw":float(x.demand_kw),"pv_dc_available_kw":float(x.pv_dc_available_kw),
          "original_inverter_kw":float(x.inverter_ac_kw),"charge_dc_kw":float(x.battery_charge_dc_kw),
          "discharge_dc_kw":float(x.battery_discharge_dc_kw),"start_physical_soc":float(pr.physical_soc_fraction),
          "end_physical_soc":float(x.physical_soc_fraction),"start_physical_energy_kwh":float(pr.physical_energy_kwh),
          "end_physical_energy_kwh":float(x.physical_energy_kwh),"grid_import_kw":float(x.grid_import_kw)})
    for pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length)
        net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        for t in TIMES:
            x=f.loc[t];d=float(trace.loc[t].sum());pv=float(x.pv_dc_available_kw)
            # Original energy-side zero-export convention, original battery discharge link and efficiency.
            ceiling=min(d,hw.inverter_kva,model.ETA_INV*(pv+hw.battery_power_dc_kw*model.ETA_BAT))
            require(ceiling>=0 and abs(d-float(x.demand_kw))<1e-6,"Source demand")
            def solve(p):
                return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),hw.inverter_kva,pv,.25,9,"pvbess",pp)
            prior=parent[(parent.group=="B5")&(parent.pf==pf)&(parent.length_factor==length)&(parent.timestamp_lst==str(t))]
            if len(prior):
                require(len(prior)==4,"Parent witnesses")
                w=prior[prior.retention_pct==70].iloc[0];rr=solve(float(w.inverter_ac_kw));regressions+=1
                require(rr["status"]==w.status=="CONVERGED" and bool(rr["ac_feasible"])==bool(w.ac_feasible),"Witness class")
                for name,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
                    require(abs(float(rr[name])-float(w[name]))<=tol,"Witness "+name)
            cache={}
            def ev(p,origin):
                nonlocal new
                p=key(p)
                require(-1e-8<=p<=ceiling+1e-6,"P bound")
                if p in cache:return
                require(len(cache)<CAP,"Probe cap")
                r=solve(p);new+=1
                require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"Probe P")
                cache[p]=dict(pf=pf,length_factor=length,probe_origin=origin,search_ceiling_kw=ceiling,**r)
            # 17 equally spaced values plus exact archived dispatch levels. Regression calls separate.
            for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
            for pct in (100,90,80,70):
                p=float(frames["B5",pct].at[t,"inverter_ac_kw"])
                require(-1e-7<=p<=ceiling+1e-6,"Original P outside domain")
                ev(max(0.,p),"SOURCE_R"+str(pct))
            unresolved=refine(cache,ev);runs=components(cache)
            good=[p for p,r in cache.items() if r["status"]=="CONVERGED" and bool(r["ac_feasible"])]
            origin=key(max(0.,float(x.inverter_ac_kw)));old=cache[origin]
            nearest=min(good,key=lambda p:(abs(p-origin),p)) if good else None
            summ.append(dict(pf=pf,length_factor=length,timestamp_lst=str(t),probe_count=len(cache),
                converged=sum(r["status"]=="CONVERGED" for r in cache.values()),feasible_count=len(good),
                search_ceiling_kw=ceiling,source_r70_p_kw=origin,source_r70_feasible=bool(old["ac_feasible"]),
                min_tested_feasible_kw=min(good) if good else None,max_tested_feasible_kw=max(good) if good else None,
                nearest_feasible_witness_kw=nearest,delta_to_witness_kw=nearest-origin if nearest is not None else None,
                sampled_components=json.dumps(runs,separators=(",",":")),unresolved_transitions=unresolved,
                classification="SAMPLED_FEASIBLE_WITNESS" if good else "NO_FEASIBLE_SAMPLED_POINT"))
            probes.extend(cache[p] for p in sorted(cache))
            print("WP2_P_REGION "+str((pf,length,str(t),len(cache),len(good),unresolved)),flush=True)
    require(len(summ)==14 and len(chron)==7 and len(probes)==new and regressions==4 and new<=14*CAP,"Campaign counts")
    for n,rows in (("probes.csv",probes),("summary.csv",summ),("chronology.csv",chron)):
        pd.DataFrame(rows).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_P_REGION_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_sample_sha256=SAMPLE_SHA,
        event_hours=7,factor_cases=14,probe_rows=new,regression_checks=regressions,new_AC_case_hours=new+regressions,
        new_LP=0,annual_AC_verified=False,continuous_region_certified=False,
        output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_P_REGION_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_P_REGION_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_sample_sha256"]==SAMPLE_SHA,"Receipt identity")
    require(r["event_hours"]==7 and r["factor_cases"]==14 and r["regression_checks"]==4 and r["new_AC_case_hours"]==r["probe_rows"]+4 and r["probe_rows"]<=14*CAP and r["new_LP"]==0 and not r["annual_AC_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["probe_rows"]),("summary.csv",14),("chronology.csv",7)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,
        execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,
        files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    {"produce":produce,"publish":publish,"selftest":selftest}[sys.argv[1]]()
