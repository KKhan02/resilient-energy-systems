"""Deduplicated night P-region scan for original retained-dispatch sample failures."""
from __future__ import annotations
import csv, io, json, os, sys
import pandas as pd
import numpy as np
from wp2_retention_ac import ROOT,BASE,FACTORS,prepare,signed,gate,require,sha,canonical,destination,publish_exact
from wp2_retention_p_region import refine,components,selftest,key,CAP,GRID
from wp2_retained_dispatch import load_existing_pypsa_model
REF="6e998062372802b79bcddf275a4037c0c721593b"
SAMPLE=BASE+"retention_ac/pipeline_3161443286/sample.csv"
SAMPLE_SHA="a776796a5c2e81d9de5ab1f41896f77a277ef57bea6ab1a5991ec74855acc910"
PILOT="247e01d19c55bede3557a644a5316b7c1a28b0b8"
PILOT_DIR=BASE+"retention_p_region/pipeline_3163034418/"
PILOT_SHA="03f0fa831d245d928e04c7b0b26d18aa51267d6581aac1cc45c2152181a4a92a"
MODE="wp2-retention-night-regions"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","summary.csv","failure_mapping.csv","receipt.json")
KEYS=["pf","length_factor","timestamp_lst"]
def produce():
    pipeline=gate();selftest()
    plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    model=load_existing_pypsa_model(ROOT);hw=hws["B5"]
    require(all(h.inverter_kva==hw.inverter_kva and h.battery_power_dc_kw==hw.battery_power_dc_kw for h in hws.values()),"Identical electrical power domains")
    parent=pd.read_csv(io.BytesIO(signed(REF,SAMPLE,SAMPLE_SHA)),float_precision="round_trip")
    require(len(parent)==960 and parent.status.eq("CONVERGED").all(),"Parent rows")
    fails=parent[~parent.ac_feasible]; require(len(fails)==239,"Failure count")
    man=json.loads(signed(PILOT,PILOT_DIR+"publication_manifest.json",PILOT_SHA))
    require(man["pipeline_id"]=="3163034418" and len(man["files"])==4,"Pilot manifest")
    for path,info in man["files"].items():require(len(signed(PILOT,path,info["sha256"]))==info["bytes"],"Pilot bytes")
    pp0=pd.read_csv(io.BytesIO(signed(PILOT,PILOT_DIR+"probes.csv",man["files"][PILOT_DIR+"probes.csv"]["sha256"])),float_precision="round_trip")
    require(len(pp0)==290 and pp0.status.eq("CONVERGED").all(),"Pilot probes")
    queue=sorted(set(map(tuple,fails[KEYS].itertuples(index=False,name=None))))
    covered=set(map(tuple,pp0[KEYS].itertuples(index=False,name=None))) & set(queue)
    require(len(queue)==30 and len(covered)==3,"Deduplicated queue")
    probes=[];summ=[];mapping=[];regressions=0;new=0;reused=0
    for pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        for a,b,ts in queue:
            if (a,b)!=(pf,length):continue
            t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
            prior=parent[(parent.pf==pf)&(parent.length_factor==length)&(parent.timestamp_lst==ts)]
            require(len(prior)==12 and prior.night_reactive_disabled.all() and prior.q_selected_kvar.abs().max()<1e-10,"Matched night rows")
            for (g,r),f in frames.items():
                require(abs(float(f.at[t,"demand_kw"])-d)<1e-6 and float(f.at[t,"pv_dc_available_kw"])<=1e-9,"Matched demand/PV")
                w=prior[(prior.group==g)&(prior.retention_pct==r)]
                require(len(w)==1 and abs(float(w.iloc[0].inverter_ac_kw)-float(f.at[t,"inverter_ac_kw"]))<1e-6,"Matched P")
            ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
            require(ceiling>=0,"P ceiling")
            def solve(p):
                return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),hw.inverter_kva,0.,.25,9,"pvbess",pp)
            cache={}
            if (pf,length,ts) in covered:
                w=pp0[(pp0.pf==pf)&(pp0.length_factor==length)&(pp0.timestamp_lst==ts)]
                require(len(w)>0 and abs(float(w.search_ceiling_kw.iloc[0])-ceiling)<1e-6,"Pilot domain")
                for z in w.to_dict("records"):
                    require(z["night_reactive_disabled"] and abs(float(z["q_selected_kvar"]))<1e-10,"Pilot Q")
                    cache[key(z["inverter_ac_kw"])]=dict(z,region_origin="REUSED_PILOT")
                reused+=len(cache)
                unresolved=0
                # Pilot boundaries were independently verified; no further solve for these three keys.
            else:
                worst=prior.sort_values(["min_v_pu","group","retention_pct"]).iloc[0]
                r=solve(float(worst.inverter_ac_kw));regressions+=1
                require(r["status"]==worst.status=="CONVERGED" and bool(r["ac_feasible"])==bool(worst.ac_feasible),"Source witness class")
                for n,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5)):
                    require(abs(float(r[n])-float(worst[n]))<=tol,"Source witness "+n)
                def ev(p,origin):
                    nonlocal new
                    p=key(p)
                    require(-1e-8<=p<=ceiling+1e-6 and len(cache)<=CAP,"Probe scope")
                    if p in cache:return
                    require(len(cache)<CAP,"Probe cap")
                    r=solve(p);new+=1
                    require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"Probe P")
                    if r["status"]=="CONVERGED":require(abs(float(r["q_selected_kvar"]))<1e-10,"Night Q")
                    cache[p]=dict(pf=pf,length_factor=length,probe_origin=origin,search_ceiling_kw=ceiling,region_origin="NEW_REGION",**r)
                for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
                for p in sorted(set(prior.inverter_ac_kw)):ev(max(0.,float(p)),"SOURCE_P")
                unresolved=refine(cache,ev)
            good=sorted(p for p,r in cache.items() if r["status"]=="CONVERGED" and bool(r["ac_feasible"]))
            status="SAMPLED_FEASIBLE_WITNESS" if good else "NO_FEASIBLE_SAMPLED_POINT"
            converged=[r for r in cache.values() if r["status"]=="CONVERGED"]
            summ.append(dict(pf=pf,length_factor=length,timestamp_lst=ts,region_origin="REUSED_PILOT" if (pf,length,ts) in covered else "NEW_REGION",
                probe_count=len(cache),converged=len(converged),feasible_count=len(good),search_ceiling_kw=ceiling,
                min_tested_feasible_kw=min(good) if good else None,max_tested_feasible_kw=max(good) if good else None,
                best_sampled_min_v_pu=max(float(r["min_v_pu"]) for r in converged) if converged else None,
                sampled_components=json.dumps(components(cache),separators=(",",":")),unresolved_transitions=unresolved,classification=status))
            for w in prior[~prior.ac_feasible].to_dict("records"):
                p=float(w["inverter_ac_kw"]);nearest=min(good,key=lambda q:(abs(q-p),q)) if good else None
                mapping.append(dict(group=w["group"],retention_pct=w["retention_pct"],pf=pf,length_factor=length,timestamp_lst=ts,
                    original_p_kw=p,original_vmin_pu=w["min_v_pu"],classification=status,nearest_witness_kw=nearest,
                    delta_p_kw=nearest-p if nearest is not None else None,region_origin=summ[-1]["region_origin"]))
            probes.extend(cache[p] for p in sorted(cache))
            print("WP2_NIGHT_REGION "+str((pf,length,ts,len(cache),len(good),unresolved)),flush=True)
    require(len(summ)==30 and len(mapping)==239 and regressions==27 and new<=27*CAP and len(probes)==new+reused,"Scope")
    ART.mkdir(parents=True,exist_ok=False)
    for n,r in (("probes.csv",probes),("summary.csv",summ),("failure_mapping.csv",mapping)):
        pd.DataFrame(r).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_NIGHT_REGIONS_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_sample_sha256=SAMPLE_SHA,
        pilot_commit=PILOT,pilot_manifest_sha256=PILOT_SHA,unique_regions=30,new_regions=27,reused_regions=3,original_failures=239,
        probe_rows=len(probes),new_probes=new,reused_probes=reused,regression_checks=27,new_AC_case_hours=new+regressions,new_LP=0,
        annual_AC_verified=False,continuous_region_certified=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_NIGHT_REGIONS_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_NIGHT_REGIONS_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_sample_sha256"]==SAMPLE_SHA and r["pilot_commit"]==PILOT and r["pilot_manifest_sha256"]==PILOT_SHA,"Identity")
    require(r["unique_regions"]==30 and r["new_regions"]==27 and r["reused_regions"]==3 and r["original_failures"]==239 and r["regression_checks"]==27 and r["new_probes"]<=27*CAP and r["probe_rows"]==r["new_probes"]+r["reused_probes"] and r["new_AC_case_hours"]==r["new_probes"]+27 and r["new_LP"]==0 and not r["annual_AC_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["probe_rows"]),("summary.csv",30),("failure_mapping.csv",239)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,
        execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
