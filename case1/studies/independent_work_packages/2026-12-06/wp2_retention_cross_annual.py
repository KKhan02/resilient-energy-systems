"""Annual dual-network AC delta replay of the qualified severe-target schedules."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference,read_frame,signed
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK,QUARTERS
from wp2_retention_severe_regions import nominal
from wp2_retention_factorial import compare
from wp2_retained_dispatch import metrics,load_existing_pypsa_model
REF="b7a03008b385adca741319f97a7842d34f8bb8f8"
PARENT=BASE+"retention_severe_chronology/pipeline_3165113280/"
MAN_SHA="bac8572cdb854e20a7e486509559ba30e74c1915d38615643cb3c3964e87c252"
A_REF="7f8d41b1b5e3941f894e7a4fc8dfe588a9f90fa5"
A_DIR=BASE+"retention_annual/pipeline_3163412385/"
A_SHA="e17666bbdf5a03ae27992f17f5168e89c2a6e94dbded9f7c0b7cf2e92bf9261f"
R_REF="8d4f49fdef9aa55a3d7ab63932a7c11a6db849e2"
R_DIR=BASE+"retention_residual/pipeline_3163813456/"
R_SHA="4a72c66a3144337f5a078b5e9896c6c00d4738120e58fe5e528700415bf4104e"
S_REF="1ba4ef1a8a2be6239e03c1319887bab9d35ab82f"
S_DIR=BASE+"retention_severe/pipeline_3164268243/"
S_SHA="9e73d66a41f5c80ae62213e06b7b6ce6a733eabd70a88b9cdd1b2ffb22ad838e"
G_REF="8251a77a11963c2dc1bdc5f2cc875c72b6e83ef2"
G_DIR=BASE+"retention_severe_regions/pipeline_3164582223/"
G_SHA="517ebd9138d7776e45d3ad67f422d4c419a958c1a9e182f8ad237dc1f3497a32"
MODE="wp2-retention-cross-annual"
ART=ROOT/"remote-research"/MODE
NAMES=("reference_annual.csv","severe_annual.csv","summary.csv","failures.csv","receipt.json")
KEYS=("timestamp_lst","inverter_ac_kw","status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar")
FACTORS=(("reference",.98,1.),("severe",.95,1.6))
EXPECTED={"B5":359,"B6":190,"B7":181}
CLOCK_STR=CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist()
def subset(w):
    return {k:w[k] for k in KEYS}
def strict(w):
    return bool(nominal(w))
def produce():
    pipeline=gate();v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    hws={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hws["B5"].battery_power_dc_kw for h in hws.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3165113280",7)
    a=get_manifest(A_REF,A_DIR,A_SHA,"3163412385",13)
    r=get_manifest(R_REF,R_DIR,R_SHA,"3163813456",10)
    s=get_manifest(S_REF,S_DIR,S_SHA,"3164268243",10)
    gm=get_manifest(G_REF,G_DIR,G_SHA,"3164582223",5)
    targets=frame(REF,PARENT,m,"sample.csv")
    require(len(targets)==339 and targets.status.eq("CONVERGED").all() and not targets.duplicated(["group","timestamp_lst"]).any(),"Target scope")
    require(targets.groupby("group").strict_nominal.sum().eq(108).all(),"Target pass")
    energy={}
    for g in GROUPS:
        path=PARENT+g+"_R70_hourly.csv"
        x=read_frame(signed(REF,path,m["files"][path]["sha256"]))
        prior=schedules[g,"CORRECTED"]
        require(np.max(np.abs(x.demand_kw-prior.demand_kw))<1e-8 and np.max(np.abs(x.pv_dc_available_kw-prior.pv_dc_available_kw))<1e-8,"Source parity")
        b,_=metrics(prior,g,.7,hws[g],model,"PRIOR",0)
        c,x=metrics(x,g,.7,hws[g],model,"SEVERE_TARGET",0,b)
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(b[k]-c[k])<1e-5,"Energy neutrality "+k)
        require(int((x.inverter_ac_kw-prior.inverter_ac_kw).abs().gt(1e-10).sum())==EXPECTED[g],"Changed P source count")
        energy[g]=x
    ref_parent=pd.concat([frame(A_REF,A_DIR,a,"paired_"+q+".csv") for q in QUARTERS],ignore_index=True)
    sev_parent=pd.concat([frame(S_REF,S_DIR,s,"paired_"+q+".csv") for q in QUARTERS],ignore_index=True)
    delta=frame(R_REF,R_DIR,r,"delta_ac.csv")
    require(len(delta)==220 and not delta.duplicated(["group","timestamp_lst"]).any(),"Reference delta")
    for parent in (ref_parent,sev_parent):
        require(len(parent)==52560 and not parent.duplicated(["group","schedule","timestamp_lst"]).any() and parent.status.eq("CONVERGED").all(),"Annual parents")
    # Reconstruct the final reference schedule before any changed-hour replay.
    ref_final={}
    for g in GROUPS:
        z=ref_parent[(ref_parent.group==g)&(ref_parent.schedule=="CORRECTED")].set_index("timestamp_lst",drop=False)
        require(z.index.tolist()==CLOCK_STR,"Reference chronology")
        for w in delta[delta.group.eq(g)].to_dict("records"):
            t=w["timestamp_lst"]
            require(abs(float(z.at[t,"dispatch_p_kw"])-float(w["prior_p_kw"]))<1e-8,"Delta prior identity")
            for k in z.columns:
                if k in w:z.at[t,k]=w[k]
        require(z.ac_feasible.all() and z.status.eq("CONVERGED").all(),"Final reference gate")
        ref_final[g]=z
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    summary=[];failures=[];new=0;reuse=0;unchanged=0;reg=0
    for label,pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        parent=ref_parent if label=="reference" else sev_parent
        prior=ref_final if label=="reference" else {g:parent[(parent.group==g)&(parent.schedule=="CORRECTED")].set_index("timestamp_lst",drop=False) for g in GROUPS}
        require(all(z.index.tolist()==CLOCK_STR for z in prior.values()),"Prior chronology")
        for g,z in prior.items():
            require(np.max(np.abs(z.dispatch_p_kw.to_numpy()-schedules[g,"CORRECTED"].inverter_ac_kw.to_numpy()))<1e-8,"Prior dispatch identity")
            require(np.max(np.abs(z.inverter_ac_kw.to_numpy()-z.dispatch_p_kw.to_numpy()))<1e-8,"Prior AC P")
        def solve(t,p):
            return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,float(energy["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        # Regression against full signed baseline fields, same demand, PV and Q rules.
        for ts in ("2025-01-01 00:00:00","2025-09-24 20:00:00"):
            w=prior["B5"].loc[ts].to_dict()
            compare(solve(pd.Timestamp(ts),float(w["inverter_ac_kw"])),w);reg+=1
        archive={}
        def add(w,origin):
            ts=w["timestamp_lst"];t=pd.Timestamp(ts)
            if "load_pf" in w:require(abs(float(w["load_pf"])-pf)<1e-9,"Archive PF")
            if "gross_demand_kw" in w:require(abs(float(w["gross_demand_kw"])-float(trace.loc[t].sum()))<1e-6,"Archive demand")
            if "night_reactive_disabled" in w:require(bool(w["night_reactive_disabled"])==(float(energy["B5"].at[t,"pv_dc_available_kw"])<=1e-9),"Archive day/night")
            archive.setdefault(ts,[]).append((float(w["inverter_ac_kw"]),subset(w),origin))
        for w in parent.to_dict("records"):add(w,"REUSED_PARENT_POINT")
        if label=="reference":
            for w in delta.to_dict("records"):add(w,"REUSED_REFERENCE_DELTA")
            for w in frame(R_REF,R_DIR,r,"probes.csv").to_dict("records"):add(w,"REUSED_REFERENCE_REGION")
        else:
            for w in frame(G_REF,G_DIR,gm,"probes.csv").to_dict("records"):add(w,"REUSED_SEVERE_REGION")
            for w in targets.to_dict("records"):
                require(float(energy[w["group"]].at[pd.Timestamp(w["timestamp_lst"]),"pv_dc_available_kw"])<=1e-9 and abs(float(w["q_selected_kvar"]))<1e-10,"Target night identity")
                add(w,"REUSED_CHRONOLOGY_TARGET")
        rows=[]
        for g in GROUPS:
            x=energy[g];z=prior[g];group_rows=[];ng=rg=ug=0
            for t in CLOCK:
                ts=str(t);p=float(x.at[t,"inverter_ac_kw"]);op=float(schedules[g,"CORRECTED"].at[t,"inverter_ac_kw"])
                w=z.loc[ts].to_dict()
                if abs(p-op)<=1e-10:
                    v=subset(w);origin="UNCHANGED_PRIOR";ug+=1;unchanged+=1
                else:
                    match=next((v for v in archive.get(ts,[]) if abs(v[0]-p)<=1e-10),None)
                    if match:
                        _,v,origin=match;rg+=1;reuse+=1
                    else:
                        require(new<1460,"Changed-point AC cap")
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
            print("WP2_CROSS_ANNUAL "+json.dumps(summary[-1],sort_keys=True,allow_nan=False),flush=True)
        require(len(rows)==26280,"Network rows")
        if label=="severe":
            q=pd.DataFrame(rows).merge(targets,on=["group","timestamp_lst"],suffixes=("_annual","_target"))
            require(len(q)==339 and q.strict_nominal_annual.eq(q.strict_nominal_target).all(),"Target classification parity")
            for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5)):
                require((q[k+"_annual"]-q[k+"_target"]).abs().max()<=tol,"Target replay "+k)
        pd.DataFrame(rows).to_csv(ART/(label+"_annual.csv"),index=False,lineterminator="\n")
    require(len(summary)==6 and new+reuse==1460 and unchanged==51100 and reg==4,"Total scope")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    pd.DataFrame(failures,columns=["network","group","dispatch_p_kw","prior_dispatch_p_kw","prior_solver_feasible","prior_strict_nominal","strict_nominal","evidence_origin"]+list(KEYS)).to_csv(ART/"failures.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_CROSS_ANNUAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,annual_rows=52560,changed_rows=1460,unchanged=unchanged,new_changed_AC=new,reused_changed=reuse,regression_AC=reg,new_AC_case_hours=new+reg,new_LP=0,strict_failures=len(failures),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_CROSS_ANNUAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_CROSS_ANNUAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["annual_rows"]==52560 and r["changed_rows"]==1460==r["new_changed_AC"]+r["reused_changed"] and r["unchanged"]==51100 and r["regression_AC"]==4 and r["new_AC_case_hours"]==r["new_changed_AC"]+4 and r["new_LP"]==0,"Scope")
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
