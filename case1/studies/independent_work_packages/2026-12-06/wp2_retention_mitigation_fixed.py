"""WP2.4c.7a fixed-dispatch factorial at six residual timestamps; no LP."""
from __future__ import annotations
import json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,read_frame,signed,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_factorial import compare,EXPECTED,PFS,LENGTHS
from wp2_retention_cross_annual import subset,strict,FACTORS
from wp2_retention_local_transfer import REF as ANNUAL_REF,PARENT as ANNUAL_DIR,MAN_SHA as ANNUAL_SHA
from wp2_retention_joint_correction import regression
from wp2_retained_dispatch import metrics,load_existing_pypsa_model
REF="bc76127319c609eebf22bd37ed47d2fce56c4148"
PARENT=BASE+"retention_local_transfer/pipeline_3166175018/"
MAN_SHA="acbf1aa266616b6b03f4b3002932979d207053e12141eec67ba80224cdda3639"
F_REF="7629ebfd5e9be995bd6c37aedbda89a3db982cc5"
F_DIR=BASE+"retention_factorial/pipeline_3164703368/"
F_SHA="e41db6a7b743310ea9d8d021a42e7a44563b2f6eaf8a8cabbef9881de365269f"
MODE="wp2-retention-mitigation-fixed"
ART=ROOT/"remote-research"/MODE
NAMES=("sample.csv","summary.csv","receipt.json")
TIMES=sorted(EXPECTED+["2025-09-09 18:00:00"])
def produce():
    pipeline=gate();v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw["B5"].battery_power_dc_kw for h in hw.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3166175018",7)
    fm=get_manifest(F_REF,F_DIR,F_SHA,"3164703368",4)
    am=get_manifest(ANNUAL_REF,ANNUAL_DIR,ANNUAL_SHA,"3165703128",5)
    delta=frame(REF,PARENT,m,"delta_ac.csv")
    require(len(delta)==4 and delta.accepted.all() and delta.strict_nominal.all(),"Local delta gate")
    energy={}
    for g in GROUPS:
        path=PARENT+g+"_R70_hourly.csv"
        x=read_frame(signed(REF,path,m["files"][path]["sha256"]))
        _,x=metrics(x,g,.7,hw[g],model,"FIXED_MITIGATION",0)
        require(x.index.equals(CLOCK),"Chronology")
        energy[g]=x
    a=frame(F_REF,F_DIR,fm,"probes.csv")
    require(len(a)==1146 and a.status.eq("CONVERGED").all() and a.night_reactive_disabled.all() and a.q_selected_kvar.abs().max()<1e-10,"Factorial archive")
    parent={}
    for n,pf,length in FACTORS:
        x=frame(ANNUAL_REF,ANNUAL_DIR,am,n+"_annual.csv")
        x=x[x.timestamp_lst.isin(TIMES)]
        require(len(x)==18,"Parent target scope")
        for w in x.to_dict("records"):
            d=delta[(delta.network==n)&(delta.group==w["group"])&(delta.timestamp_lst==w["timestamp_lst"])]
            if len(d):w=d.iloc[0].to_dict()
            g=w["group"];ts=w["timestamp_lst"];t=pd.Timestamp(ts)
            require(abs(float(w["inverter_ac_kw"])-float(energy[g].at[t,"inverter_ac_kw"]))<1e-9,"Parent dispatch")
            parent[pf,length,ts,g]=w
    require(len(parent)==36,"Parent coverage")
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    rows=[];new=0;reused=0;shared=0;regs=0
    for pf in PFS:
        for length in LENGTHS:
            terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
            require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
            def solve(ts,p):
                t=pd.Timestamp(ts)
                return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,0.,.25,9,"pvbess",pp)
            reg=a[(a.pf==pf)&(a.length_factor==length)&(a.timestamp_lst==EXPECTED[0])&(a.inverter_ac_kw.abs()<1e-10)]
            require(len(reg)==1,"Zero regression source")
            compare(solve(EXPECTED[0],0.),reg.iloc[0].to_dict());regs+=1
            for ts in TIMES:
                t=pd.Timestamp(ts);demand=float(trace.loc[t].sum())
                archived=a[(a.pf==pf)&(a.length_factor==length)&(a.timestamp_lst==ts)]
                cache=[]
                for g in GROUPS:
                    x=energy[g]
                    require(abs(float(x.at[t,"demand_kw"])-demand)<1e-6 and float(x.at[t,"pv_dc_available_kw"])<=1e-9,"Night source")
                    p=float(x.at[t,"inverter_ac_kw"]);require(-1e-9<=p<=min(demand,8.)+1e-8,"Dispatch bound")
                    matches=[q for q in cache if abs(q[0]-p)<=1e-10]
                    if matches:
                        _,w,src=matches[0];origin="REUSED_SHARED";shared+=1
                    elif (pf,length,ts,g) in parent:
                        w=parent[pf,length,ts,g];src=origin="SIGNED_ANNUAL_OVERLAY";reused+=1
                    else:
                        z=archived[(archived.inverter_ac_kw-p).abs()<=1e-10]
                        if len(z):
                            w=z.iloc[0].to_dict();src=origin="SIGNED_FACTORIAL";reused+=1
                        else:
                            require(new<162,"AC cap")
                            w=solve(ts,p);src=origin="NEW_AC";new+=1
                    require(abs(float(w["inverter_ac_kw"])-p)<=1e-8,"Exact P")
                    if w["status"]=="CONVERGED":require(abs(float(w["q_selected_kvar"]))<1e-10,"Night Q")
                    if not matches:cache.append((p,w,src))
                    rows.append(dict(pf=pf,length_factor=length,group=g,dispatch_p_kw=p,evidence_origin=origin,point_source=src,strict_nominal=strict(w),**subset(w)))
    require(len(rows)==162==new+reused+shared and regs==9,"Bounded coverage")
    tab=pd.DataFrame(rows)
    require(not tab.duplicated(["pf","length_factor","group","timestamp_lst"]).any(),"Duplicate row")
    for pf,length,expect in ((.98,1.,[1,0,0]),(.95,1.6,[6,5,5])):
        for g,n in zip(GROUPS,expect):
            z=tab[(tab.pf==pf)&(tab.length_factor==length)&(tab.group==g)]
            require(int((~z.strict_nominal).sum())==n,"Annual residual anchor")
    out=[]
    for (pf,length,g),z in tab.groupby(["pf","length_factor","group"],sort=True):
        out.append(dict(pf=pf,length_factor=length,group=g,events=len(z),converged=int(z.status.eq("CONVERGED").sum()),strict_pass=int(z.strict_nominal.sum()),strict_fail=int((~z.strict_nominal).sum()),min_v_pu=z.min_v_pu.min(),max_trafo_pct=z.max_trafo_pct.max(),sample_loss_kwh=z.loss_kw.sum()))
    tab.to_csv(ART/"sample.csv",index=False,lineterminator="\n")
    pd.DataFrame(out).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_MITIGATION_FIXED_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,factorial_commit=F_REF,events=6,rows=len(rows),factor_groups=len(out),new_AC_case_hours=new+regs,new_probes=new,regression_AC=regs,reused_archive=reused,reused_shared=shared,new_LP=0,annual_claim=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_MITIGATION_FIXED_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_MITIGATION_FIXED_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["factorial_commit"]==F_REF,"Identity")
    require(r["rows"]==162 and r["events"]==6 and r["factor_groups"]==27 and r["new_LP"]==0 and r["regression_AC"]==9 and r["new_AC_case_hours"]==r["new_probes"]+9<=171 and r["new_probes"]+r["reused_archive"]+r["reused_shared"]==162 and not r["annual_claim"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
