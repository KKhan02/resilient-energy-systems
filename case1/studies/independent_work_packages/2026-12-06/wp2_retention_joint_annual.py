"""WP2.4c.6i: annual dual-network delta replay, joint R70 schedules, no LP."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference,read_frame,signed
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retained_dispatch import metrics,load_existing_pypsa_model
from wp2_retention_cross_annual import KEYS,FACTORS,subset,strict,CLOCK_STR
from wp2_retention_joint_correction import C_REF,C_DIR,C_SHA,E_REF,E_DIR,E_SHA,regression
REF="019d3dcb89006390f384be80c329800631f90838"
PARENT=BASE+"retention_joint_correction/pipeline_3165409291/"
MAN_SHA="c525f40710162b96a67a98e8b9aaaf86baf0dca9bd853ee7310c9cc1aeb76829"
MODE="wp2-retention-joint-annual"
ART=ROOT/"remote-research"/MODE
NAMES=("reference_annual.csv","severe_annual.csv","summary.csv","failures.csv","receipt.json")
EXPECTED={"B5":35,"B6":21,"B7":20}
def produce():
    pipeline=gate();v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    hws={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hws["B5"].battery_power_dc_kw for h in hws.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3165409291",8)
    cm=get_manifest(C_REF,C_DIR,C_SHA,"3165236117",5)
    em=get_manifest(E_REF,E_DIR,E_SHA,"3165113280",7)
    targets=frame(REF,PARENT,m,"sample.csv")
    probes=frame(REF,PARENT,m,"joint_probes.csv")
    constraints=frame(REF,PARENT,m,"constraints.csv")
    sr=frame(REF,PARENT,m,"summary.csv").set_index("group")
    require(len(targets)==738 and not targets.duplicated(["network","group","timestamp_lst"]).any() and targets.status.eq("CONVERGED").all(),"Target scope")
    require(len(probes)==526 and len(constraints)==123 and not constraints.timestamp_lst.duplicated().any(),"Joint evidence scope")
    require(all(strict(w)==bool(w["strict_nominal"]) for w in targets.to_dict("records")+probes.to_dict("records")),"Strict sample classification")
    require(targets.groupby(["network","group"]).size().eq(123).all() and targets[targets.network.eq("reference")].strict_nominal.all() and targets[targets.network.eq("severe")].groupby("group").strict_nominal.sum().eq(118).all(),"Target pass")
    energy={};old_energy={}
    for g in GROUPS:
        path=PARENT+g+"_R70_hourly.csv";x=read_frame(signed(REF,path,m["files"][path]["sha256"]))
        path=E_DIR+g+"_R70_hourly.csv";prior=read_frame(signed(E_REF,path,em["files"][path]["sha256"]))
        for f in (x,prior):
            require(np.max(np.abs(f.demand_kw-schedules[g,"CORRECTED"].demand_kw))<1e-8 and np.max(np.abs(f.pv_dc_available_kw-schedules[g,"CORRECTED"].pv_dc_available_kw))<1e-8,"Source parity")
        b,_=metrics(prior,g,.7,hws[g],model,"PRIOR",0)
        c,x=metrics(x,g,.7,hws[g],model,"JOINT_TARGET",0,b)
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(float(sr.loc[g,k])-c[k])<1e-5,"Energy summary "+k)
        require(int((x.inverter_ac_kw-prior.inverter_ac_kw).abs().gt(1e-10).sum())==EXPECTED[g],"Changed P source count")
        for w in constraints.to_dict("records"):
            t=pd.Timestamp(w["timestamp_lst"]);p=float(x.at[t,"inverter_ac_kw"])
            require(float(w["p_min_kw"])-1e-8<=p<=float(w["p_max_kw"])+1e-8 and float(x.at[t,"pv_dc_available_kw"])<=1e-9,"Night corridor")
        energy[g]=x;old_energy[g]=prior
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    summary=[];failures=[];new=0;reuse=0;unchanged=0;reg=0
    for label,pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        parent=frame(C_REF,C_DIR,cm,label+"_annual.csv")
        require(len(parent)==26280 and not parent.duplicated(["group","timestamp_lst"]).any() and parent.status.eq("CONVERGED").all(),"Annual parent")
        prior={g:parent[parent.group.eq(g)].set_index("timestamp_lst",drop=False) for g in GROUPS}
        for g,z in prior.items():
            require(z.index.tolist()==CLOCK_STR,"Prior chronology")
            require(np.max(np.abs(z.dispatch_p_kw.to_numpy()-old_energy[g].inverter_ac_kw.to_numpy()))<1e-10,"Prior dispatch identity")
            require(np.max(np.abs(z.inverter_ac_kw.to_numpy()-z.dispatch_p_kw.to_numpy()))<1e-8,"Prior AC P")
        def solve(t,p):
            return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,float(energy["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        for ts in ("2025-01-01 00:00:00","2025-09-24 20:00:00"):
            w=prior["B5"].loc[ts].to_dict()
            regression(solve(pd.Timestamp(ts),float(w["inverter_ac_kw"])),w);reg+=1
        archive={}
        def add(w,origin):
            ts=w["timestamp_lst"]
            archive.setdefault(ts,[]).append((float(w["inverter_ac_kw"]),subset(w),origin))
        for w in parent.to_dict("records"):add(w,"REUSED_PARENT_POINT")
        nt=targets[targets.network.eq(label)]
        for w in nt.to_dict("records"):
            t=pd.Timestamp(w["timestamp_lst"]);g=w["group"]
            require(abs(float(w["dispatch_p_kw"])-float(energy[g].at[t,"inverter_ac_kw"]))<1e-10 and abs(float(w["prior_dispatch_p_kw"])-float(old_energy[g].at[t,"inverter_ac_kw"]))<1e-10,"Target dispatch")
            require(bool(w["prior_strict_nominal"])==strict(prior[g].loc[w["timestamp_lst"]].to_dict()),"Prior target flag")
            require(abs(float(w["q_selected_kvar"]))<1e-10 and float(energy[g].at[t,"pv_dc_available_kw"])<=1e-9,"Target night identity")
            add(w,"REUSED_JOINT_TARGET")
        for w in probes[probes.network.eq(label)].to_dict("records"):
            require(float(energy["B5"].at[pd.Timestamp(w["timestamp_lst"]),"pv_dc_available_kw"])<=1e-9 and abs(float(w["q_selected_kvar"]))<1e-10,"Probe night identity")
            add(w,"REUSED_JOINT_PROBE")
        rows=[]
        for g in GROUPS:
            x=energy[g];z=prior[g];group_rows=[];ng=rg=ug=0
            for t in CLOCK:
                ts=str(t);p=float(x.at[t,"inverter_ac_kw"]);op=float(old_energy[g].at[t,"inverter_ac_kw"])
                w=z.loc[ts].to_dict()
                if abs(p-op)<=1e-10:
                    v=subset(w);origin="UNCHANGED_PRIOR";ug+=1;unchanged+=1
                else:
                    match=next((v for v in archive.get(ts,[]) if abs(v[0]-p)<=1e-10),None)
                    if match:
                        _,v,origin=match;rg+=1;reuse+=1
                    else:
                        require(new<152,"Changed-point AC cap")
                        raw=solve(t,p);v=subset(raw);origin="NEW_AC";ng+=1;new+=1
                        if raw["status"]=="CONVERGED":add(raw,"REUSED_NEW_POINT")
                require(abs(float(v["inverter_ac_kw"])-p)<1e-8,"Replay P identity")
                good=strict(v);was=strict(w)
                row=dict(group=g,dispatch_p_kw=p,prior_dispatch_p_kw=op,prior_solver_feasible=bool(w["ac_feasible"]),prior_strict_nominal=was,strict_nominal=good,evidence_origin=origin,**v)
                group_rows.append(row)
                if not good:failures.append(dict(network=label,**row))
            require(len(group_rows)==8760 and ng+rg==EXPECTED[g] and ng+rg+ug==8760,"Replay coverage")
            rows.extend(group_rows)
            conv=[w for w in group_rows if w["status"]=="CONVERGED"]
            summary.append(dict(network=label,pf=pf,length_factor=length,group=g,annual_rows=8760,converged=len(conv),
                strict_pass=sum(w["strict_nominal"] for w in group_rows),solver_pass=sum(bool(w["ac_feasible"]) for w in group_rows),
                prior_strict_fail=sum(not w["prior_strict_nominal"] for w in group_rows),strict_rescued=sum(not w["prior_strict_nominal"] and w["strict_nominal"] for w in group_rows),
                new_strict_fail=sum(w["prior_strict_nominal"] and not w["strict_nominal"] for w in group_rows),persistent_strict_fail=sum(not w["prior_strict_nominal"] and not w["strict_nominal"] for w in group_rows),
                prior_solver_fail=sum(not w["prior_solver_feasible"] for w in group_rows),solver_rescued=sum(not w["prior_solver_feasible"] and w["ac_feasible"] for w in group_rows),
                new_solver_fail=sum(w["prior_solver_feasible"] and not w["ac_feasible"] for w in group_rows),
                tolerance_only=sum(bool(w["ac_feasible"]) and not w["strict_nominal"] for w in group_rows),
                min_v_pu=min(float(w["min_v_pu"]) for w in conv) if conv else None,max_v_pu=max(float(w["max_v_pu"]) for w in conv) if conv else None,
                below_097_hours=sum(float(w["min_v_pu"])<.97 for w in conv),above_103_hours=sum(float(w["max_v_pu"])>1.03 for w in conv),
                max_trafo_pct=max(float(w["max_trafo_pct"]) for w in conv) if conv else None,max_line_pct=max(float(w["max_line_pct"]) for w in conv) if conv else None,
                annual_loss_kwh=sum(float(w["loss_kw"]) for w in conv) if len(conv)==8760 else None,
                prior_loss_kwh=float(z.loss_kw.sum()),changed_rows=ng+rg,new_AC=ng,reused_changed=rg,unchanged=ug))
            print("WP2_JOINT_ANNUAL "+json.dumps(summary[-1],sort_keys=True,allow_nan=False),flush=True)
        require(len(rows)==26280,"Network rows")
        if True:
            q=pd.DataFrame(rows).merge(nt,on=["group","timestamp_lst"],suffixes=("_annual","_target"))
            require(len(q)==369 and q.strict_nominal_annual.eq(q.strict_nominal_target).all(),"Target classification parity")
            for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5)):
                require((q[k+"_annual"]-q[k+"_target"]).abs().max()<=tol,"Target replay "+k)
        pd.DataFrame(rows).to_csv(ART/(label+"_annual.csv"),index=False,lineterminator="\n")
    require(len(summary)==6 and new+reuse==152 and unchanged==52408 and reg==4,"Total scope")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    pd.DataFrame(failures,columns=["network","group","dispatch_p_kw","prior_dispatch_p_kw","prior_solver_feasible","prior_strict_nominal","strict_nominal","evidence_origin"]+list(KEYS)).to_csv(ART/"failures.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_JOINT_ANNUAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,annual_rows=52560,changed_rows=152,unchanged=unchanged,new_changed_AC=new,reused_changed=reuse,regression_AC=reg,new_AC_case_hours=new+reg,new_LP=0,strict_failures=len(failures),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_JOINT_ANNUAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_JOINT_ANNUAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["annual_rows"]==52560 and r["changed_rows"]==152==r["new_changed_AC"]+r["reused_changed"] and r["unchanged"]==52408 and r["regression_AC"]==4 and r["new_AC_case_hours"]==r["new_changed_AC"]+4 and r["new_LP"]==0,"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    def read(n):return list(csv.DictReader(io.StringIO(files[n].decode())))
    for label,pf,length in FACTORS:
        rows=read(label+"_annual.csv")
        require(len(rows)==26280 and all([w["timestamp_lst"] for w in rows if w["group"]==g]==CLOCK_STR for g in GROUPS),"Annual clock")
    require(len(read("summary.csv"))==6 and len(read("failures.csv"))==r["strict_failures"],"Summary rows")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
