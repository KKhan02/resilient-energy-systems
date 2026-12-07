"""WP2 five severe no-witness hours: approved PF/route factorial sensitivity only."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,REGION_REF,REGION_DIR,REGION_SHA
from wp2_retention_severe_regions import nominal
from wp2_retention_p_region import refine,components,selftest,key,GRID,CAP
from wp2_retained_dispatch import load_existing_pypsa_model
REF="8251a77a11963c2dc1bdc5f2cc875c72b6e83ef2"
PARENT=BASE+"retention_severe_regions/pipeline_3164582223/"
MAN_SHA="517ebd9138d7776e45d3ad67f422d4c419a958c1a9e182f8ad237dc1f3497a32"
PILOT_REF="247e01d19c55bede3557a644a5316b7c1a28b0b8"
PILOT_DIR=BASE+"retention_p_region/pipeline_3163034418/"
PILOT_SHA="03f0fa831d245d928e04c7b0b26d18aa51267d6581aac1cc45c2152181a4a92a"
RES_REF="8d4f49fdef9aa55a3d7ab63932a7c11a6db849e2"
RES_DIR=BASE+"retention_residual/pipeline_3163813456/"
RES_SHA="4a72c66a3144337f5a078b5e9896c6c00d4738120e58fe5e528700415bf4104e"
MODE="wp2-retention-factorial"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","regions.csv","factor_summary.csv","receipt.json")
PFS=(.95,.98,1.)
LENGTHS=(1.,1.3,1.6)
EXPECTED=["2025-09-24 19:00:00","2025-09-24 20:00:00","2025-09-29 20:00:00","2025-10-26 20:00:00","2025-10-26 21:00:00"]
def compare(r,w):
    require(r["status"]==w["status"]=="CONVERGED" and bool(r["ac_feasible"])==bool(w["ac_feasible"]),"Replay class")
    for n,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
        require(abs(float(r[n])-float(w[n]))<=tol,"Replay "+n)
def produce():
    pipeline=gate();selftest()
    v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw=reference("B5")[1]
    require(all(reference(g)[1].inverter_kva==hw.inverter_kva==8 and reference(g)[1].battery_power_dc_kw==hw.battery_power_dc_kw for g in GROUPS),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3164582223",5)
    reg=frame(REF,PARENT,m,"regions.csv");bad=reg[reg.classification.eq("NO_NOMINAL_SAMPLED_WITNESS")]
    require(len(reg)==113 and sorted(bad.timestamp_lst)==EXPECTED,"Five severe hours")
    sev=frame(REF,PARENT,m,"probes.csv")
    nm=get_manifest(REGION_REF,REGION_DIR,REGION_SHA,"3163213001",4)
    night=frame(REGION_REF,REGION_DIR,nm,"probes.csv")
    pm=get_manifest(PILOT_REF,PILOT_DIR,PILOT_SHA,"3163034418",4)
    pilot=frame(PILOT_REF,PILOT_DIR,pm,"probes.csv")
    rm=get_manifest(RES_REF,RES_DIR,RES_SHA,"3163813456",10)
    residual=frame(RES_REF,RES_DIR,rm,"probes.csv").assign(pf=.98,length_factor=1.)
    # One complete signed region per physical key. Prefer the latest audited archive.
    sources={}
    for ts in EXPECTED:
        sources[(.95,1.6,ts)]=(sev[sev.timestamp_lst.eq(ts)],"SEVERE_CLASSIFICATION")
        for a,label in ((night,"NIGHT_REGIONS"),(pilot,"P_REGION_PILOT"),(residual,"REFERENCE_RESIDUAL")):
            z=a[(a.pf==.98)&(a.length_factor==1.)&a.timestamp_lst.eq(ts)]
            if len(z):
                sources[(.98,1.,ts)]=(z,label);break
    require(len(sources)==10 and all(len(z)>0 for z,_ in sources.values()),"Archived region coverage")
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];regions=[];regressions=0;new=0;reused=0
    for pf in PFS:
        for length in LENGTHS:
            terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
            require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
            for ts in EXPECTED:
                t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
                require(all(abs(float(f.at[t,"demand_kw"])-d)<1e-6 and float(f.at[t,"pv_dc_available_kw"])<=1e-9 for f in schedules.values()),"Night inputs")
                ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
                def solve(p):
                    return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),hw.inverter_kva,0.,.25,9,"pvbess",pp)
                cache={};src=sources.get((pf,length,ts))
                if src:
                    a,label=src
                    require(a.status.eq("CONVERGED").all() and a.night_reactive_disabled.all() and a.q_selected_kvar.abs().max()<1e-10 and abs(float(a.search_ceiling_kw.iloc[0])-ceiling)<1e-6,"Archived scope")
                    w=a.loc[a.inverter_ac_kw.abs().idxmin()].to_dict()
                    require(abs(float(w["inverter_ac_kw"]))<1e-9,"Archived zero")
                    compare(solve(0.),w);regressions+=1
                    for z in a.to_dict("records"):
                        # Keep only common output fields; old archive metadata differs by stage.
                        cache[key(z["inverter_ac_kw"])]=dict(pf=pf,length_factor=length,region_origin="REUSED_"+label,probe_origin=z["probe_origin"],search_ceiling_kw=ceiling,**{k:z[k] for k in FIELDS})
                    reused+=len(cache)
                    pts=sorted(cache)
                    unresolved=sum(b-a>.001 and bool(cache[a]["ac_feasible"])!=bool(cache[b]["ac_feasible"]) for a,b in zip(pts,pts[1:]))
                else:
                    def ev(p,origin):
                        nonlocal new
                        p=key(p)
                        require(-1e-8<=p<=ceiling+1e-6,"P bound")
                        if p in cache:return
                        require(len(cache)<CAP,"Probe cap")
                        z=solve(p);new+=1
                        require(abs(float(z["inverter_ac_kw"])-p)<1e-8,"Probe P")
                        if z["status"]=="CONVERGED":require(abs(float(z["q_selected_kvar"]))<1e-10,"Night Q")
                        cache[p]=dict(pf=pf,length_factor=length,region_origin="NEW_REGION",probe_origin=origin,search_ceiling_kw=ceiling,**z)
                    for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
                    for p in sorted(set(float(f.at[t,"inverter_ac_kw"]) for f in schedules.values())):ev(max(0.,p),"SOURCE_P")
                    unresolved=refine(cache,ev)
                good=sorted(p for p,r in cache.items() if nominal(r))
                conv=[(p,r) for p,r in cache.items() if r["status"]=="CONVERGED"]
                best=max(conv,key=lambda z:(float(z[1]["min_v_pu"]),-z[0])) if conv else None
                zero=cache[key(0.)];full=cache[key(ceiling)]
                regions.append(dict(pf=pf,length_factor=length,timestamp_lst=ts,region_origin=cache[key(0.)]["region_origin"],probes=len(cache),
                    converged=len(conv),nominal_feasible=len(good),search_ceiling_kw=ceiling,min_tested_feasible_kw=min(good) if good else None,
                    max_tested_feasible_kw=max(good) if good else None,zero_p_min_v_pu=zero["min_v_pu"],full_p_min_v_pu=full["min_v_pu"],
                    best_sampled_min_v_pu=best[1]["min_v_pu"] if best else None,best_voltage_p_kw=best[0] if best else None,
                    full_p_trafo_pct=full["max_trafo_pct"],sampled_components=json.dumps(components(cache),separators=(",",":")),unresolved_transitions=unresolved,
                    classification="NOMINAL_WITNESS" if good else "NO_NOMINAL_SAMPLED_WITNESS"))
                probes.extend(cache[p] for p in sorted(cache))
            print("WP2_FACTORIAL_PROGRESS "+str((pf,length,len(regions),new,reused)),flush=True)
    require(len(regions)==45 and regressions==10 and new<=35*CAP and len(probes)==new+reused,"Scope")
    summary=[]
    for pf in PFS:
        for length in LENGTHS:
            z=[r for r in regions if r["pf"]==pf and r["length_factor"]==length]
            require(len(z)==5,"Factor scope")
            summary.append(dict(pf=pf,length_factor=length,events=5,witness_events=sum(r["classification"]=="NOMINAL_WITNESS" for r in z),
                no_witness_events=sum(r["classification"]=="NO_NOMINAL_SAMPLED_WITNESS" for r in z),
                worst_best_sampled_v_pu=min(r["best_sampled_min_v_pu"] for r in z) if all(r["best_sampled_min_v_pu"] is not None for r in z) else None,
                worst_full_p_v_pu=min(r["full_p_min_v_pu"] for r in z) if all(r["full_p_min_v_pu"] is not None for r in z) else None))
    for n,z in (("probes.csv",probes),("regions.csv",regions),("factor_summary.csv",summary)):
        pd.DataFrame(z).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_FACTORIAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,
        unique_regions=45,new_regions=35,reused_regions=10,events=5,probe_rows=len(probes),new_probes=new,reused_probes=reused,regression_checks=10,
        new_AC_case_hours=new+regressions,new_LP=0,annual_redispatch_verified=False,continuous_region_certified=False,
        output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_FACTORIAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_FACTORIAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["unique_regions"]==45 and r["new_regions"]==35 and r["reused_regions"]==10 and r["events"]==5 and r["regression_checks"]==10 and r["new_probes"]<=35*CAP and r["probe_rows"]==r["new_probes"]+r["reused_probes"] and r["new_AC_case_hours"]==r["new_probes"]+10 and r["new_LP"]==0 and not r["annual_redispatch_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["probe_rows"]),("regions.csv",45),("factor_summary.csv",9)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
from wp2_retention_annual import FIELDS
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
