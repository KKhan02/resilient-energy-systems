"""R70 joint reference/severe targeted chronology, preserve no-witness conditions."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference,read_frame,signed
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_severe_regions import nominal
from wp2_retention_p_region import refine,key,GRID,CAP,selftest
from wp2_retention_constrained import solve_constrained
from wp2_retained_dispatch import ENERGY,EXTRA,metrics,load_existing_pypsa_model
from wp2_retention_cross_annual import KEYS,FACTORS,subset,strict
from wp2_retention_severe_chronology import EXPECTED as NO_WITNESS
C_REF="17c7bd4a174329b3a5a65bdcc5e622d66785adaf"
C_DIR=BASE+"retention_cross_annual/pipeline_3165236117/"
C_SHA="4c3ae98a45f575854a6a3f87c1f97f0416c8d5ccfd7b28776a39219f377a2350"
E_REF="b7a03008b385adca741319f97a7842d34f8bb8f8"
E_DIR=BASE+"retention_severe_chronology/pipeline_3165113280/"
E_SHA="bac8572cdb854e20a7e486509559ba30e74c1915d38615643cb3c3964e87c252"
F_REF="7629ebfd5e9be995bd6c37aedbda89a3db982cc5"
F_DIR=BASE+"retention_factorial/pipeline_3164703368/"
F_SHA="e41db6a7b743310ea9d8d021a42e7a44563b2f6eaf8a8cabbef9881de365269f"
G_REF="8251a77a11963c2dc1bdc5f2cc875c72b6e83ef2"
G_DIR=BASE+"retention_severe_regions/pipeline_3164582223/"
G_SHA="517ebd9138d7776e45d3ad67f422d4c419a958c1a9e182f8ad237dc1f3497a32"
NEW_TIMES=["2025-04-08 19:00:00","2025-04-22 18:00:00","2025-09-02 20:00:00","2025-09-09 19:00:00","2025-09-20 20:00:00","2025-10-28 18:00:00","2025-11-04 18:00:00","2025-11-18 19:00:00","2025-11-26 18:00:00","2025-11-26 19:00:00"]
MODE="wp2-retention-joint-correction"
ART=ROOT/"remote-research"/MODE
ENAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)
NAMES=ENAMES+("joint_probes.csv","constraints.csv","sample.csv","summary.csv","receipt.json")
CLOCK_STR=CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist()
def runs(points,passing):
    result=[];run=[]
    for p,w in sorted(points.items()):
        if passing(w):run.append(p)
        elif run:result.append(run);run=[]
    if run:result.append(run)
    return result
def regression(w,v):
    require(w["status"]==v["status"]=="CONVERGED" and bool(w["ac_feasible"])==bool(v["ac_feasible"]),"Regression flag")
    for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("q_selected_kvar",1e-5)):
        require(abs(float(w[k])-float(v[k]))<=tol,"Regression "+k)
def produce():
    pipeline=gate();selftest()
    v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    hws={g:reference(g)[1] for g in GROUPS};hw=hws["B5"]
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw.battery_power_dc_kw for h in hws.values()),"Shared hardware")
    cm=get_manifest(C_REF,C_DIR,C_SHA,"3165236117",5)
    em=get_manifest(E_REF,E_DIR,E_SHA,"3165113280",7)
    fm=get_manifest(F_REF,F_DIR,F_SHA,"3164703368",4)
    gm=get_manifest(G_REF,G_DIR,G_SHA,"3164582223",5)
    failures=frame(C_REF,C_DIR,cm,"failures.csv")
    require(len(failures)==48 and not failures.duplicated(["network","group","timestamp_lst"]).any(),"Failure scope")
    severe=failures[failures.network.eq("severe")]
    require(sorted(severe[severe.prior_strict_nominal].timestamp_lst.unique())==NEW_TIMES and sorted(severe[~severe.prior_strict_nominal].timestamp_lst.unique())==NO_WITNESS,"Failure keys")
    old_constraints=frame(E_REF,E_DIR,em,"constraints.csv")
    require(len(old_constraints)==113 and old_constraints.status.eq("PROVISIONAL_SAMPLED_CORRIDOR").sum()==108,"Parent constraints")
    require(sorted(old_constraints[old_constraints.status.eq("NO_NOMINAL_SAMPLED_WITNESS")].timestamp_lst)==NO_WITNESS,"Parent no-witness")
    times=sorted(set(old_constraints.timestamp_lst)|set(NEW_TIMES))
    require(len(times)==123 and not(set(old_constraints.timestamp_lst)&set(NEW_TIMES)),"Target union")
    energy={}
    for g in GROUPS:
        path=E_DIR+g+"_R70_hourly.csv";x=read_frame(signed(E_REF,path,em["files"][path]["sha256"]))
        prior=schedules[g,"CORRECTED"]
        require(np.max(np.abs(x.demand_kw-prior.demand_kw))<1e-8 and np.max(np.abs(x.pv_dc_available_kw-prior.pv_dc_available_kw))<1e-8,"Inputs")
        _,x=metrics(x,g,.7,hws[g],model,"PRIOR",0);energy[g]=x
        require(all(float(x.at[pd.Timestamp(t),"pv_dc_available_kw"])<=1e-9 for t in times),"Night identity")
    parents={label:frame(C_REF,C_DIR,cm,label+"_annual.csv") for label,_,_ in FACTORS}
    archives={label:{} for label,_,_ in FACTORS}
    def add(label,w,origin):
        ts=w["timestamp_lst"];p=float(w["inverter_ac_kw"])
        archives[label].setdefault(ts,[]).append((p,subset(w),origin))
    prior_rows={}
    for label,_,_ in FACTORS:
        a=parents[label]
        require(len(a)==26280 and a.status.eq("CONVERGED").all() and not a.duplicated(["group","timestamp_lst"]).any(),"Annual parent")
        for g in GROUPS:
            z=a[a.group.eq(g)]
            require(z.timestamp_lst.tolist()==CLOCK_STR and np.max(np.abs(z.dispatch_p_kw.to_numpy()-energy[g].inverter_ac_kw.to_numpy()))<1e-10,"Annual dispatch")
        for w in a[a.timestamp_lst.isin(times)].to_dict("records"):
            require(strict(w)==bool(w["strict_nominal"]),"Parent strict flag")
            prior_rows[label,w["group"],w["timestamp_lst"]]=w
            add(label,w,"REUSED_CROSS_ANNUAL")
    ref_probes=frame(F_REF,F_DIR,fm,"probes.csv")
    ref_probes=ref_probes[(ref_probes.pf==.98)&(ref_probes.length_factor==1.)]
    require(len(ref_probes)==134 and sorted(ref_probes.timestamp_lst.unique())==NO_WITNESS,"Reference witnesses")
    for w in ref_probes.to_dict("records"):add("reference",w,"REUSED_FACTORIAL_REFERENCE")
    sev_probes=frame(G_REF,G_DIR,gm,"probes.csv")
    require(len(sev_probes)==2876 and sorted(sev_probes.timestamp_lst.unique())==sorted(old_constraints.timestamp_lst),"Severe archive")
    for w in sev_probes.to_dict("records"):add("severe",w,"REUSED_SEVERE_REGION")
    import pandapower as pp
    from run_epm_validation import build_net
    nets={}
    for label,pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        nets[label]=(terr,net,meta,pf)
    def solve(label,ts,p):
        t=pd.Timestamp(ts);terr,net,meta,pf=nets[label]
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,0.,.25,9,"pvbess",pp)
        require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"AC P identity")
        if w["status"]=="CONVERGED":require(abs(float(w["q_selected_kvar"]))<1e-10,"Night Q")
        return subset(w)
    ART.mkdir(parents=True,exist_ok=False)
    regressions=0
    for label,_,_ in FACTORS:
        for ts in (NEW_TIMES[0],NEW_TIMES[3]):
            w=prior_rows[label,"B5",ts];regression(solve(label,ts,float(w["inverter_ac_kw"])),w);regressions+=1
    counts={"scan_new":0,"scan_reuse":0,"target_new":0,"target_reuse":0}
    def evaluate(label,ts,p,stage):
        match=next((x for x in archives[label].get(ts,[]) if abs(x[0]-p)<=1e-10),None)
        if match:
            _,w,origin=match;counts[stage+"_reuse"]+=1
        else:
            require(counts[stage+"_new"]<(1280 if stage=="scan" else 738),"AC cap "+stage)
            w=solve(label,ts,p);origin="NEW_AC";counts[stage+"_new"]+=1
            if w["status"]=="CONVERGED":add(label,w,"REUSED_NEW_POINT")
        require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"Witness P")
        return w,origin
    corridors={};constraints=[];joint_rows=[]
    for w in old_constraints.to_dict("records"):
        ts=w["timestamp_lst"];t=pd.Timestamp(ts)
        if w["status"]=="PROVISIONAL_SAMPLED_CORRIDOR":
            lo,hi=float(w["p_min_kw"]),float(w["p_max_kw"])
            corridors[t]=(lo,hi)
            constraints.append(dict(timestamp_lst=ts,status="PRIOR_SEVERE_CORRIDOR",p_min_kw=lo,p_max_kw=hi,severe_no_witness=False,strict_witnesses=int(w["strict_witnesses"])))
    for ts in NO_WITNESS:
        a=ref_probes[ref_probes.timestamp_lst.eq(ts)]
        points={key(w["inverter_ac_kw"]):w for w in a.to_dict("records")}
        rs=runs(points,strict)
        require(len(rs)==1 and len(rs[0])>0,"Reference-only corridor")
        lo,hi=rs[0][0],rs[0][-1];corridors[pd.Timestamp(ts)]=(lo,hi)
        constraints.append(dict(timestamp_lst=ts,status="REFERENCE_ONLY_SEVERE_NO_WITNESS",p_min_kw=lo,p_max_kw=hi,severe_no_witness=True,strict_witnesses=len(rs[0])))
    no_joint=[]
    for ts in NEW_TIMES:
        t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
        ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
        require(ceiling>0,"Night domain")
        cache={};paired={}
        def ev(p,origin):
            p=key(p)
            require(-1e-8<=p<=ceiling+1e-6,"Joint P domain")
            if p in cache:return
            require(len(cache)<CAP,"Joint pair cap")
            values={}
            for label,_,_ in FACTORS:
                w,source=evaluate(label,ts,p,"scan");values[label]=w
                joint_rows.append(dict(network=label,probe_origin=origin,evidence_origin=source,probe_p_kw=p,strict_nominal=strict(w),**w))
            paired[p]=values
            cache[p]=dict(status="CONVERGED" if all(w["status"]=="CONVERGED" for w in values.values()) else "AC_FAILURE",ac_feasible=all(strict(w) for w in values.values()))
        for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
        for g in GROUPS:
            for x in (energy[g],schedules[g,"CORRECTED"]):
                ev(max(0.,float(x.at[t,"inverter_ac_kw"])),"SOURCE_P")
        unresolved=refine(cache,ev)
        rs=runs(cache,lambda w:bool(w["ac_feasible"]))
        if rs:
            # Do not bridge disjoint sampled components.
            chosen=max(rs,key=lambda q:(q[-1]-q[0],len(q)))
            lo,hi=chosen[0],chosen[-1];corridors[t]=(lo,hi)
            constraints.append(dict(timestamp_lst=ts,status="JOINT_SAMPLED_CORRIDOR",p_min_kw=lo,p_max_kw=hi,severe_no_witness=False,strict_witnesses=len(chosen),joint_components=len(rs),unresolved_transitions=unresolved))
        else:
            no_joint.append(ts)
            constraints.append(dict(timestamp_lst=ts,status="NO_JOINT_SAMPLED_WITNESS",p_min_kw=None,p_max_kw=None,severe_no_witness=False,strict_witnesses=0,joint_components=0,unresolved_transitions=unresolved))
        print("WP2_JOINT_REGION "+str((ts,len(cache),len(rs),unresolved)),flush=True)
    require(len(constraints)==123 and len(corridors)==123-len(no_joint) and len(joint_rows)==counts["scan_new"]+counts["scan_reuse"] and len(joint_rows)<=1280,"Constraint scope")
    pd.DataFrame(sorted(constraints,key=lambda w:w["timestamp_lst"])).to_csv(ART/"constraints.csv",index=False,lineterminator="\n")
    pd.DataFrame(joint_rows).to_csv(ART/"joint_probes.csv",index=False,lineterminator="\n")
    rows=[];summary=[];optimal=0
    for g in GROUPS:
        prior=energy[g];ref=schedules[g,"ORIGINAL"];hw=hws[g]
        base,_=metrics(ref,g,.7,hw,model,"ORIGINAL",0)
        pm,_=metrics(prior,g,.7,hw,model,"PRIOR",0,base)
        print("WP2_JOINT_LP_START "+g,flush=True)
        x,solver=solve_constrained(ref,hw,model,corridors)
        if x is None:
            (ART/(g+"_R70_hourly.csv")).write_bytes(("timestamp_lst,"+",".join(ENERGY+EXTRA)+"\n").encode())
            summary.append(dict(group=g,solver=solver,status="LP_INFEASIBLE_NO_TRAJECTORY",annual_energy_hours=0,target_rows=0,annual_AC_verified=False))
            continue
        optimal+=1
        met,x=metrics(x,g,.7,hw,model,"JOINT_TARGET_CONSTRAINED",1,base)
        require(met["annual_import_delta_kwh"]>=-1e-4,"Constrained optimum")
        x.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        row=dict(group=g,solver=solver,status="OPTIMAL_TARGET_AC_SCREEN_ONLY",annual_energy_hours=8760,target_rows=246,annual_AC_verified=False,
            changed_annual_p_rows=int((x.inverter_ac_kw-prior.inverter_ac_kw).abs().gt(1e-10).sum()),prior_import_kwh=pm["annual_import_kwh"],annual_import_kwh=met["annual_import_kwh"],annual_total_usd_historical=met["annual_total_usd_historical"],self_sufficiency_pct=met["self_sufficiency_pct"],curtailment_kwh=met["curtailment_kwh"],store_throughput_kwh=met["store_throughput_kwh"],min_soc_fraction=met["min_soc_fraction"],max_soc_fraction=met["max_soc_fraction"],max_store_residual_kwh=met["max_store_residual_kwh"])
        for label,_,_ in FACTORS:
            q=[]
            for ts in times:
                t=pd.Timestamp(ts);p=float(x.at[t,"inverter_ac_kw"])
                w,origin=evaluate(label,ts,p,"target");prior_w=prior_rows[label,g,ts]
                q.append(dict(network=label,group=g,dispatch_p_kw=p,prior_dispatch_p_kw=float(prior.at[t,"inverter_ac_kw"]),prior_strict_nominal=bool(prior_w["strict_nominal"]),strict_nominal=strict(w),severe_no_witness=ts in NO_WITNESS,evidence_origin=origin,**w))
            rows.extend(q)
            row.update({label+"_converged":sum(w["status"]=="CONVERGED" for w in q),label+"_strict_pass":sum(w["strict_nominal"] for w in q),label+"_rescued":sum(not w["prior_strict_nominal"] and w["strict_nominal"] for w in q),label+"_new_fail":sum(w["prior_strict_nominal"] and not w["strict_nominal"] for w in q),label+"_persistent_fail":sum(not w["prior_strict_nominal"] and not w["strict_nominal"] for w in q)})
        summary.append(row);print("WP2_JOINT_RESULT "+json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    require(len(summary)==3 and len(rows)==246*optimal==counts["target_new"]+counts["target_reuse"] and regressions==4,"Target scope")
    pd.DataFrame(rows,columns=["network","group","dispatch_p_kw","prior_dispatch_p_kw","prior_strict_nominal","strict_nominal","severe_no_witness","evidence_origin"]+list(KEYS)).to_csv(ART/"sample.csv",index=False,lineterminator="\n")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_JOINT_CORRECTION_COMPLETE",pipeline_id=pipeline,source_commit=C_REF,source_manifest_sha256=C_SHA,LP_attempts=3,LP_optimal=optimal,target_regions=123,prior_severe_corridors=108,reference_only_corridors=5,new_joint_regions=10,no_joint_witness=no_joint,constrained_regions=len(corridors),joint_probe_rows=len(joint_rows),sample_rows=len(rows),regression_AC=regressions,new_AC_case_hours=counts["scan_new"]+counts["target_new"]+regressions,annual_AC_verified=False,continuous_region_certified=False,**counts,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_JOINT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_JOINT_CORRECTION_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==C_REF and r["source_manifest_sha256"]==C_SHA,"Identity")
    require(r["LP_attempts"]==3 and 0<=r["LP_optimal"]<=3 and r["target_regions"]==123 and r["prior_severe_corridors"]==108 and r["reference_only_corridors"]==5 and r["new_joint_regions"]==10 and r["constrained_regions"]==123-len(r["no_joint_witness"]) and r["joint_probe_rows"]==r["scan_new"]+r["scan_reuse"]<=1280 and r["sample_rows"]==246*r["LP_optimal"]==r["target_new"]+r["target_reuse"] and r["regression_AC"]==4 and r["new_AC_case_hours"]==r["scan_new"]+r["target_new"]+4<=2022 and not r["annual_AC_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    def read(n):return list(csv.DictReader(io.StringIO(files[n].decode())))
    require(len(read("constraints.csv"))==123 and len(read("joint_probes.csv"))==r["joint_probe_rows"] and len(read("sample.csv"))==r["sample_rows"] and len(read("summary.csv"))==3,"Rows")
    clocks=[[w["timestamp_lst"] for w in read(n)] for n in ENAMES]
    require(sum(len(x)>0 for x in clocks)==r["LP_optimal"] and all(not x or x==CLOCK_STR for x in clocks),"Chronology")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=3,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
