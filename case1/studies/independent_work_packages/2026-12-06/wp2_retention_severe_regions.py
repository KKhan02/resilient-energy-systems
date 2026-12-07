"""WP2 R70 severe annual failure classification; static regions and local SOC headroom, no new LP."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,QUARTERS,CLOCK,REGION_REF,REGION_DIR,REGION_SHA
from wp2_retention_p_region import refine,components,selftest,key,GRID,CAP
from wp2_retained_dispatch import load_existing_pypsa_model
REF="1ba4ef1a8a2be6239e03c1319887bab9d35ab82f"
PARENT=BASE+"retention_severe/pipeline_3164268243/"
MAN_SHA="9e73d66a41f5c80ae62213e06b7b6ce6a733eabd70a88b9cdd1b2ffb22ad838e"
MODE="wp2-retention-severe-regions"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","regions.csv","failure_mapping.csv","summary.csv","receipt.json")
def nominal(r):
    return r["status"]=="CONVERGED" and bool(r["ac_feasible"]) and float(r["min_v_pu"])>=.95 and float(r["max_v_pu"])<=1.05 and float(r["max_trafo_pct"])<=100 and float(r["max_line_pct"])<=100
def produce():
    pipeline=gate();selftest()
    v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    import pandapower as pp
    from run_epm_validation import build_net
    man=get_manifest(REF,PARENT,MAN_SHA,"3164268243",10)
    r=get_manifest(REGION_REF,REGION_DIR,REGION_SHA,"3163213001",4)
    parent=pd.concat([frame(REF,PARENT,man,"paired_"+q+".csv") for q in QUARTERS],ignore_index=True)
    require(len(parent)==52560 and not parent.duplicated(["group","schedule","timestamp_lst"]).any() and parent.status.eq("CONVERGED").all() and parent.load_pf.eq(.95).all(),"Annual scope")
    bad=parent[parent.schedule.eq("CORRECTED")&~parent.ac_feasible]
    queue=sorted(bad.timestamp_lst.unique())
    require(len(bad)==295 and len(queue)==113 and bad.night_reactive_disabled.all(),"Failure scope")
    old=frame(REGION_REF,REGION_DIR,r,"probes.csv")
    old=old[(old.pf==.95)&(old.length_factor==1.6)]
    covered=set(queue)&set(old.timestamp_lst)
    require(len(covered)==20,"Region overlap")
    oldsum=frame(REGION_REF,REGION_DIR,r,"summary.csv")
    oldsum=oldsum[(oldsum.pf==.95)&(oldsum.length_factor==1.6)].set_index("timestamp_lst")
    for g in GROUPS:
        for label in ("ORIGINAL","CORRECTED"):
            a=parent[parent.group.eq(g)&parent.schedule.eq(label)]
            f=schedules[g,label]
            require(a.timestamp_lst.tolist()==CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist() and np.max(np.abs(a.dispatch_p_kw.to_numpy()-f.inverter_ac_kw.to_numpy()))<1e-8,"Signed energy identity")
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.6);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    # Same shared 8 kVA inverter and retained discharge port; all observed night demands are below the port-derived ceiling.
    # Recover the exact hardware from the signed source, rather than hard-coding the port.
    from wp2_retention_ac import reference
    hws={g:reference(g)[1] for g in GROUPS};hw=hws["B5"]
    require(all(h.inverter_kva==hw.inverter_kva==8 and h.battery_power_dc_kw==hw.battery_power_dc_kw for h in hws.values()),"Shared power domain")
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];regions=[];mapping=[];reg=0;new=0;reused=0
    for ts in queue:
        t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
        a=parent[parent.timestamp_lst.eq(ts)]
        require(len(a)==6 and a.night_reactive_disabled.all() and a.q_selected_kvar.abs().max()<1e-10,"Night identity")
        require(all(abs(float(f.at[t,"demand_kw"])-d)<1e-6 and float(f.at[t,"pv_dc_available_kw"])<=1e-9 for f in schedules.values()),"Matched demand/PV")
        ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
        def solve(p):
            return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.95,float(p),hw.inverter_kva,0.,.25,9,"pvbess",pp)
        cache={}
        if ts in covered:
            ar=old[old.timestamp_lst.eq(ts)]
            require(len(ar)>0 and abs(float(ar.search_ceiling_kw.iloc[0])-ceiling)<1e-6 and ar.status.eq("CONVERGED").all(),"Archive domain")
            for z in ar.to_dict("records"):
                require(z["night_reactive_disabled"] and abs(float(z["q_selected_kvar"]))<1e-10,"Archive Q")
                cache[key(z["inverter_ac_kw"])]=dict(z,region_origin="REUSED_SEVERE_REGION")
            reused+=len(cache);unresolved=int(oldsum.at[ts,"unresolved_transitions"])
        else:
            w=bad[bad.timestamp_lst.eq(ts)].sort_values(["min_v_pu","group"]).iloc[0]
            rr=solve(float(w.dispatch_p_kw));reg+=1
            require(rr["status"]==w.status=="CONVERGED" and bool(rr["ac_feasible"])==bool(w.ac_feasible),"Regression class")
            for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
                require(abs(float(rr[k])-float(w[k]))<=tol,"Regression "+k)
            def ev(p,origin):
                nonlocal new
                p=key(p)
                require(-1e-8<=p<=ceiling+1e-6,"Probe bound")
                if p in cache:return
                require(len(cache)<CAP,"Probe cap")
                z=solve(p);new+=1
                require(abs(float(z["inverter_ac_kw"])-p)<1e-8,"Probe P")
                if z["status"]=="CONVERGED":require(abs(float(z["q_selected_kvar"]))<1e-10,"Night Q")
                cache[p]=dict(pf=.95,length_factor=1.6,probe_origin=origin,search_ceiling_kw=ceiling,region_origin="NEW_REGION",**z)
            for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
            for p in sorted(set(a.dispatch_p_kw)):ev(max(0.,float(p)),"SOURCE_P")
            unresolved=refine(cache,ev)
        good=sorted(p for p,z in cache.items() if nominal(z))
        conv=[z for z in cache.values() if z["status"]=="CONVERGED"]
        best=max((float(z["min_v_pu"]) for z in conv),default=None)
        region="NOMINAL_WITNESS" if good else "NO_NOMINAL_SAMPLED_WITNESS"
        regions.append(dict(timestamp_lst=ts,region_origin="REUSED_SEVERE_REGION" if ts in covered else "NEW_REGION",probes=len(cache),
            converged=len(conv),nominal_feasible=len(good),search_ceiling_kw=ceiling,min_tested_feasible_kw=min(good) if good else None,
            max_tested_feasible_kw=max(good) if good else None,best_sampled_min_v_pu=best,
            sampled_components=json.dumps(components(cache),separators=(",",":")),unresolved_transitions=unresolved,classification=region))
        for w in bad[bad.timestamp_lst.eq(ts)].to_dict("records"):
            g=w["group"];f=schedules[g,"CORRECTED"];p=float(w["dispatch_p_kw"]);x=f.loc[t]
            require(abs(float(x.inverter_ac_kw)-p)<1e-8 and float(x.battery_charge_dc_kw)<=1e-9,"Night dispatch")
            cap=hws[g].battery_modules*5.12*.7
            # Additional feasible discharge within the current hour and current end-of-hour physical SOC.
            head=max(0.,float(x.physical_energy_kwh)-.2*cap)*model.ETA_INV*model.ETA_BAT
            upper=min(ceiling,p+head)
            nearest=min(good,key=lambda q:(abs(q-p),q)) if good else None
            available=[q for q in good if q<=upper+1e-8]
            classification=("NO_NOMINAL_SAMPLED_WITNESS" if not good else
                "LOCAL_SOC_WITNESS" if available else "REQUIRES_ENERGY_RESERVATION_OR_REOPTIMIZATION")
            mapping.append(dict(group=g,timestamp_lst=ts,original_p_kw=p,original_vmin_pu=float(w["min_v_pu"]),
                physical_soc_end=float(x.physical_soc_fraction),additional_ac_energy_headroom_kwh=head,local_p_upper_kw=upper,
                nearest_nominal_witness_kw=nearest,additional_ac_kwh=max(0.,nearest-p) if nearest is not None else None,
                local_witness_kw=min(available,key=lambda q:(abs(q-p),q)) if available else None,
                best_sampled_min_v_pu=best,classification=classification,region_origin=regions[-1]["region_origin"]))
        probes.extend(cache[p] for p in sorted(cache))
        if len(regions)%10==0:print("WP2_SEVERE_REGION_PROGRESS "+str((len(regions),len(queue),new,reused)),flush=True)
    require(len(regions)==113 and len(mapping)==295 and reg==93 and new<=93*CAP and len(probes)==new+reused,"Scope")
    summary=[]
    for g in GROUPS:
        z=[x for x in mapping if x["group"]==g]
        summary.append(dict(group=g,failures=len(z),local_soc_witness=sum(x["classification"]=="LOCAL_SOC_WITNESS" for x in z),
            requires_reservation=sum(x["classification"]=="REQUIRES_ENERGY_RESERVATION_OR_REOPTIMIZATION" for x in z),
            no_nominal_witness=sum(x["classification"]=="NO_NOMINAL_SAMPLED_WITNESS" for x in z)))
    for n,z in (("probes.csv",probes),("regions.csv",regions),("failure_mapping.csv",mapping),("summary.csv",summary)):
        pd.DataFrame(z).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_SEVERE_REGIONS_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,
        prior_region_commit=REGION_REF,prior_region_manifest_sha256=REGION_SHA,unique_regions=113,new_regions=93,reused_regions=20,
        original_failures=295,probe_rows=len(probes),new_probes=new,reused_probes=reused,regression_checks=93,new_AC_case_hours=new+reg,new_LP=0,
        annual_redispatch_verified=False,continuous_region_certified=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_SEVERE_REGIONS_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_SEVERE_REGIONS_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["prior_region_commit"]==REGION_REF and r["prior_region_manifest_sha256"]==REGION_SHA,"Identity")
    require(r["unique_regions"]==113 and r["new_regions"]==93 and r["reused_regions"]==20 and r["original_failures"]==295 and r["regression_checks"]==93 and r["new_probes"]<=93*CAP and r["probe_rows"]==r["new_probes"]+r["reused_probes"] and r["new_AC_case_hours"]==r["new_probes"]+93 and r["new_LP"]==0 and not r["annual_redispatch_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["probe_rows"]),("regions.csv",113),("failure_mapping.csv",295),("summary.csv",3)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,
        execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
