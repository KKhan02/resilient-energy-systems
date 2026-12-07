"""WP2 R70 residual correction: seven new regions, three LPs, annual delta AC replay."""
from __future__ import annotations
import csv, io, json, os, sys, gc
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,prepare,signed,gate,require,sha,canonical,destination,publish_exact
from wp2_retention_annual import setup,get_manifest,frame,FIELDS,GROUPS,QUARTERS,CLOCK
from wp2_retention_p_region import refine,components,selftest,key,GRID,CAP
from wp2_retention_constrained import solve_constrained
from wp2_retained_dispatch import ENERGY,EXTRA,metrics,load_existing_pypsa_model
REF="7f8d41b1b5e3941f894e7a4fc8dfe588a9f90fa5"
PARENT=BASE+"retention_annual/pipeline_3163412385/"
MAN_SHA="e17666bbdf5a03ae27992f17f5168e89c2a6e94dbded9f7c0b7cf2e92bf9261f"
CON_REF="fc1fec7fe245106d3890d8e04996139e96b7f1bc"
CON_DIR=BASE+"retention_constrained/pipeline_3163321950/"
CON_SHA="3e7d278c746c2222efd5874f50c9cac6ff57c92670aaf18a7712360d023825c6"
MODE="wp2-retention-residual"
ART=ROOT/"remote-research"/MODE
ENERGY_NAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)
NAMES=ENERGY_NAMES+("probes.csv","regions.csv","constraints.csv","delta_ac.csv","failures.csv","summary.csv","receipt.json")
REPLAY_CAP=1500
EXPECTED=["2025-03-31 20:00:00","2025-10-26 21:00:00","2025-11-16 19:00:00","2025-11-16 20:00:00","2025-11-25 20:00:00","2025-11-29 19:00:00","2025-11-30 19:00:00"]
def compare(r,w):
    require(r["status"]==w["status"]=="CONVERGED" and bool(r["ac_feasible"])==bool(w["ac_feasible"]),"Replay class")
    for n,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
        require(abs(float(r[n])-float(w[n]))<=tol,"Replay "+n)
def nominal(r):
    return r["status"]=="CONVERGED" and bool(r["ac_feasible"]) and float(r["min_v_pu"])>=.95 and float(r["max_v_pu"])<=1.05 and float(r["max_trafo_pct"])<=100 and float(r["max_line_pct"])<=100
def produce():
    pipeline=gate();selftest()
    plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    v,ii,tr,schedules,_,energy,rep,orig_sample=setup()
    require(ids==ii and trace.equals(tr),"Source parity")
    model=load_existing_pypsa_model(ROOT);hw=hws["B5"]
    require(all(h.inverter_kva==hw.inverter_kva and h.battery_power_dc_kw==hw.battery_power_dc_kw for h in hws.values()),"Shared electrical domain")
    man=get_manifest(REF,PARENT,MAN_SHA,"3163412385",13)
    cm=get_manifest(CON_REF,CON_DIR,CON_SHA,"3163321950",7)
    oldc=frame(CON_REF,CON_DIR,cm,"constraints.csv")
    parent=pd.concat([frame(REF,PARENT,man,"paired_"+q+".csv") for q in QUARTERS],ignore_index=True)
    require(len(parent)==52560 and not parent.duplicated(["group","schedule","timestamp_lst"]).any() and parent.status.eq("CONVERGED").all(),"Annual scope")
    old=parent[parent.schedule.eq("CORRECTED")]
    require(len(old)==26280,"Prior corrected")
    bad=old[~old.ac_feasible]
    require(len(bad)==19 and sorted(bad.timestamp_lst.unique())==EXPECTED and bad.night_reactive_disabled.all() and bad.inverter_ac_kw.abs().max()<1e-9,"Residual identity")
    prior={g:old[old.group.eq(g)].set_index("timestamp_lst") for g in GROUPS}
    clock=CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist()
    for g in GROUPS:
        require(prior[g].index.tolist()==clock,"Annual clock")
        require(np.max(np.abs(prior[g].dispatch_p_kw.to_numpy()-schedules[g,"CORRECTED"].inverter_ac_kw.to_numpy()))<1e-8,"Prior P identity")
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.98,float(p),hw.inverter_kva,float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];regions=[];corridors={pd.Timestamp(w.timestamp_lst):(float(w.p_min_kw),float(w.p_max_kw)) for w in oldc.itertuples()}
    require(len(corridors)==9,"Parent corridors")
    newregion=0;reg=0
    for ts in EXPECTED:
        t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
        require(all(float(schedules[g,"CORRECTED"].at[t,"pv_dc_available_kw"])<=1e-9 for g in GROUPS),"Night source")
        ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
        w=bad[bad.timestamp_lst.eq(ts)].iloc[0].to_dict();compare(solve(t,0.),w);reg+=1
        cache={}
        def ev(p,origin):
            nonlocal newregion
            p=key(p)
            require(-1e-8<=p<=ceiling+1e-6,"P bound")
            if p in cache:return
            require(len(cache)<CAP,"Probe cap")
            r=solve(t,p);newregion+=1
            if r["status"]=="CONVERGED":require(abs(float(r["q_selected_kvar"]))<1e-10,"Night Q")
            cache[p]=dict(probe_origin=origin,search_ceiling_kw=ceiling,**r)
        for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
        for p in sorted(set(parent[parent.timestamp_lst.eq(ts)].dispatch_p_kw)):ev(max(0.,p),"SOURCE_P")
        unresolved=refine(cache,ev)
        good=sorted(p for p,r in cache.items() if nominal(r))
        # If nominal witnesses are separated, use only a single tested component, not a joined span.
        runs=[];run=[]
        for p,r in sorted(cache.items()):
            if nominal(r):run.append(p)
            elif run:runs.append(run);run=[]
        if run:runs.append(run)
        selected=max(runs,key=lambda z:(z[-1]-z[0],len(z))) if runs else []
        if selected:corridors[t]=(selected[0],selected[-1])
        regions.append(dict(timestamp_lst=ts,probes=len(cache),converged=sum(r["status"]=="CONVERGED" for r in cache.values()),nominal_feasible=len(good),
            selected_lo_kw=selected[0] if selected else None,selected_hi_kw=selected[-1] if selected else None,
            sampled_components=json.dumps(components(cache),separators=(",",":")),unresolved_transitions=unresolved,
            classification="NOMINAL_WITNESS" if selected else "NO_NOMINAL_SAMPLED_WITNESS"))
        probes.extend(cache[p] for p in sorted(cache))
    require(reg==7 and newregion<=7*CAP,"Region scope")
    pd.DataFrame(probes).to_csv(ART/"probes.csv",index=False,lineterminator="\n")
    pd.DataFrame(regions).to_csv(ART/"regions.csv",index=False,lineterminator="\n")
    constraints=[];summary=[];delta=[];fail=[];replay=0;reuse=0;unchanged=0;outcomes={}
    # All prior source points are indexed by exact timestamp, no interpolation.
    archive={}
    for r in parent.to_dict("records"):
        archive.setdefault(r["timestamp_lst"],[]).append((float(r["dispatch_p_kw"]),{k:r[k] for k in FIELDS},"REUSED_ANNUAL_POINT"))
    for r in probes:
        if r["status"]=="CONVERGED":
            archive.setdefault(r["timestamp_lst"],[]).append((float(r["inverter_ac_kw"]),{k:r[k] for k in FIELDS},"REUSED_REGION_POINT"))
    for g in GROUPS:
        f=frames[g,70];hw=hws[g];b,_=metrics(f,g,.7,hw,model,"ORIGINAL",0)
        prev=schedules[g,"CORRECTED"];pm,_=metrics(prev,g,.7,hw,model,"PRIOR_CORRECTED",0,b)
        cs=dict(corridors)
        if g=="B5":
            # Preserve the three independently validated September repair points.
            for t in pd.date_range("2025-09-24 18:00:00",periods=3,freq="h"):
                p=float(prev.at[t,"inverter_ac_kw"])
                if t in cs:require(cs[t][0]-1e-6<=p<=cs[t][1]+1e-6,"Preserved repair corridor")
                cs[t]=(p,p)
        for t,(lo,hi) in sorted(cs.items()):
            constraints.append(dict(group=g,timestamp_lst=str(t),p_min_kw=lo,p_max_kw=hi,origin="PRESERVED_B5_REPAIR" if g=="B5" and t.date()==pd.Timestamp("2025-09-24").date() and t.hour in (18,19,20) else ("RESIDUAL_REGION" if str(t) in EXPECTED else "PRIOR_CORRIDOR")))
        print("WP2_RESIDUAL_LP_START "+g,flush=True)
        x,solver=solve_constrained(f,hw,model,cs)
        if x is None:
            (ART/(g+"_R70_hourly.csv")).write_bytes(("timestamp_lst,"+",".join(ENERGY+EXTRA)+"\n").encode())
            outcomes[g]="LP_INFEASIBLE_NO_TRAJECTORY"
            summary.append(dict(group=g,solver=solver,status=outcomes[g],annual_rows=0,prior_failures=int((~prior[g].ac_feasible).sum())))
            continue
        met,x=metrics(x,g,.7,hw,model,"RESIDUAL_CONSTRAINED",1,b)
        require(met["annual_import_delta_kwh"]>=-1e-4,"Constrained optimum")
        x.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        rows=[];changed=0;newg=0;reuseg=0;sameg=0
        for t in CLOCK:
            ts=str(t);w=prior[g].loc[ts].to_dict();p=float(x.at[t,"inverter_ac_kw"]);op=float(w["dispatch_p_kw"])
            require(abs(float(x.at[t,"demand_kw"])-float(trace.loc[t].sum()))<1e-6 and abs(float(x.at[t,"pv_dc_available_kw"])-float(schedules[g,"ORIGINAL"].at[t,"pv_dc_available_kw"]))<1e-8,"Matched inputs")
            if abs(p-op)<=1e-10:
                r={k:w[k] for k in FIELDS if k!="timestamp_lst"};r["timestamp_lst"]=ts;origin="UNCHANGED_PRIOR";sameg+=1;unchanged+=1
            else:
                changed+=1
                match=next((z for z in archive.get(ts,[]) if abs(z[0]-p)<=1e-10),None)
                if match:
                    _,r,origin=match;reuseg+=1;reuse+=1
                else:
                    require(replay<REPLAY_CAP,"Bounded changed-point replay cap exceeded")
                    r=solve(t,p);origin="NEW_AC";newg+=1;replay+=1
                    archive.setdefault(ts,[]).append((p,{k:r[k] for k in FIELDS},"REUSED_NEW_POINT"))
                require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"Changed P identity")
                delta.append(dict(group=g,dispatch_p_kw=p,prior_p_kw=op,prior_feasible=bool(w["ac_feasible"]),evidence_origin=origin,**r))
            good=r["status"]=="CONVERGED" and bool(r["ac_feasible"]);was=bool(w["ac_feasible"])
            rows.append((r,was,good,p,op))
            if not good:fail.append(dict(group=g,timestamp_lst=ts,dispatch_p_kw=p,prior_p_kw=op,prior_feasible=was,evidence_origin=origin,status=r["status"],min_v_pu=r["min_v_pu"],max_trafo_pct=r["max_trafo_pct"]))
        require(len(rows)==8760 and changed==newg+reuseg and changed+sameg==8760,"Replay coverage")
        conv=[r for r,_,_,_,_ in rows if r["status"]=="CONVERGED"];passing=sum(good for _,_,good,_,_ in rows)
        outcomes[g]="ANNUAL_DELTA_REPLAY_COMPLETE"
        summary.append(dict(group=g,solver=solver,status=outcomes[g],annual_rows=8760,converged=len(conv),feasible=passing,
            prior_failures=int((~prior[g].ac_feasible).sum()),rescued=sum(not was and good for _,was,good,_,_ in rows),
            new_failures=sum(was and not good for _,was,good,_,_ in rows),persistent_failures=sum(not was and not good for _,was,good,_,_ in rows),
            min_v_pu=min(float(r["min_v_pu"]) for r in conv),max_trafo_pct=max(float(r["max_trafo_pct"]) for r in conv),
            max_line_pct=max(float(r["max_line_pct"]) for r in conv),annual_loss_kwh=sum(float(r["loss_kw"]) for r in conv) if len(conv)==8760 else None,
            prior_loss_kwh=float(prior[g].loss_kw.sum()),prior_import_kwh=pm["annual_import_kwh"],corrected_import_kwh=met["annual_import_kwh"],
            prior_cost_usd=pm["annual_total_usd_historical"],corrected_cost_usd=met["annual_total_usd_historical"],
            corrected_self_sufficiency_pct=met["self_sufficiency_pct"],corrected_curtailment_kwh=met["curtailment_kwh"],
            corrected_throughput_kwh=met["store_throughput_kwh"],min_soc=met["min_soc_fraction"],max_soc=met["max_soc_fraction"],
            max_store_residual_kwh=met["max_store_residual_kwh"],changed_p_rows=changed,new_AC=newg,reused_changed=reuseg,unchanged_prior=sameg))
        print("WP2_RESIDUAL_RESULT "+json.dumps(summary[-1],sort_keys=True,allow_nan=False),flush=True)
        del x;gc.collect()
    optimal=sum(v=="ANNUAL_DELTA_REPLAY_COMPLETE" for v in outcomes.values())
    require(len(summary)==3 and len(delta)==replay+reuse and unchanged+len(delta)==8760*optimal and replay<=REPLAY_CAP,"Annual scope")
    pd.DataFrame(constraints).to_csv(ART/"constraints.csv",index=False,lineterminator="\n")
    pd.DataFrame(delta,columns=["group","dispatch_p_kw","prior_p_kw","prior_feasible","evidence_origin"]+list(FIELDS)).to_csv(ART/"delta_ac.csv",index=False,lineterminator="\n")
    pd.DataFrame(fail,columns=["group","timestamp_lst","dispatch_p_kw","prior_p_kw","prior_feasible","evidence_origin","status","min_v_pu","max_trafo_pct"]).to_csv(ART/"failures.csv",index=False,lineterminator="\n")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_RESIDUAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,
        new_regions=7,nominal_witness_regions=sum(r["classification"]=="NOMINAL_WITNESS" for r in regions),region_probe_rows=len(probes),regression_checks=7,
        new_LP=3,optimal_LP=optimal,outcomes=outcomes,annual_rows=8760*optimal,unchanged_prior=unchanged,changed_rows=len(delta),
        new_changed_AC=replay,reused_changed_AC=reuse,new_AC_case_hours=newregion+reg+replay,remaining_failures=len(fail),constraint_rows=len(constraints),
        output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_RESIDUAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_RESIDUAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["new_regions"]==7 and 0<=r["nominal_witness_regions"]<=7 and r["region_probe_rows"]<=7*CAP and r["regression_checks"]==7 and r["new_LP"]==3 and r["annual_rows"]==8760*r["optimal_LP"]==r["unchanged_prior"]+r["changed_rows"] and r["changed_rows"]==r["new_changed_AC"]+r["reused_changed_AC"] and r["new_changed_AC"]<=REPLAY_CAP and r["new_AC_case_hours"]==r["region_probe_rows"]+7+r["new_changed_AC"],"Scope")
    require(set(r["outcomes"])==set(GROUPS) and sum(v=="ANNUAL_DELTA_REPLAY_COMPLETE" for v in r["outcomes"].values())==r["optimal_LP"],"Outcomes")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["region_probe_rows"]),("regions.csv",7),("constraints.csv",r["constraint_rows"]),("delta_ac.csv",r["changed_rows"]),("failures.csv",r["remaining_failures"]),("summary.csv",3)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    for g in GROUPS:
        rows=list(csv.DictReader(io.StringIO(files[g+"_R70_hourly.csv"].decode())))
        expected=8760 if r["outcomes"][g]=="ANNUAL_DELTA_REPLAY_COMPLETE" else 0
        require(len(rows)==expected,"Energy rows")
        if expected:require([x["timestamp_lst"] for x in rows]==CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist(),"Energy chronology")
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=3,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
