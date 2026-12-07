"""WP2 R70 fixed-schedule severe-network cross replay; no new optimization."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,prepare,signed,read_frame,gate,require,sha,canonical,destination,publish_exact
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,CLOCK
from wp2_retention_annual import GROUPS,QUARTERS,FIELDS,quarter,get_manifest,frame
REF="8d4f49fdef9aa55a3d7ab63932a7c11a6db849e2"
PARENT=BASE+"retention_residual/pipeline_3163813456/"
MAN_SHA="4a72c66a3144337f5a078b5e9896c6c00d4738120e58fe5e528700415bf4104e"
REFERENCE_ANNUAL_REF="7f8d41b1b5e3941f894e7a4fc8dfe588a9f90fa5"
SAMPLE_REF="6e998062372802b79bcddf275a4037c0c721593b"
SAMPLE=BASE+"retention_ac/pipeline_3161443286/sample.csv"
SAMPLE_SHA="a776796a5c2e81d9de5ab1f41896f77a277ef57bea6ab1a5991ec74855acc910"
REGION_REF="fae1c2a2d2b6ce8204ea95b4b5f84bfe92838f02"
REGION_DIR=BASE+"retention_night_regions/pipeline_3163213001/"
REGION_SHA="e8b482a523f6f03f89ead9d6d43777aef2c2bc29982d1ec9db6223fd8004f6e1"
MODE="wp2-retention-severe"
ART=ROOT/"remote-research"/MODE
EXTRAS=()
NAMES=tuple(n for q in QUARTERS for n in ("paired_"+q+".csv","receipt_"+q+".json"))+("annual_summary.csv","receipt.json")
def setup():
    plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    model=load_existing_pypsa_model(ROOT)
    m=get_manifest(REF,PARENT,MAN_SHA,"3163813456",10)
    r=get_manifest(REGION_REF,REGION_DIR,REGION_SHA,"3163213001",4)
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hws["B5"].battery_power_dc_kw for h in hws.values()),"Shared hardware")
    final=frame(REF,PARENT,m,"summary.csv")
    require(len(final)==3 and final.annual_rows.eq(8760).all() and final.converged.eq(8760).all() and final.feasible.eq(8760).all(),"Reference qualification")
    original=pd.read_csv(io.BytesIO(signed(SAMPLE_REF,SAMPLE,SAMPLE_SHA)),float_precision="round_trip")
    original=original[(original.pf==.95)&(original.length_factor==1.6)&(original.retention_pct==70)]
    require(len(original)==120 and original.status.eq("CONVERGED").all(),"Original severe sample")
    region=frame(REGION_REF,REGION_DIR,r,"probes.csv")
    region=region[(region.pf==.95)&(region.length_factor==1.6)]
    require(len(region)>0 and region.status.eq("CONVERGED").all() and region.night_reactive_disabled.all() and region.q_selected_kvar.abs().max()<1e-10,"Severe region archive")
    schedules={};energy=[];rep=[]
    for g in GROUPS:
        hw=hws[g];f=frames[g,70];path=PARENT+g+"_R70_hourly.csv"
        x=read_frame(signed(REF,path,m["files"][path]["sha256"]))
        require(np.max(np.abs(x.demand_kw-f.demand_kw))<1e-8 and np.max(np.abs(x.pv_dc_available_kw-f.pv_dc_available_kw))<1e-8,"Inputs")
        b,_=metrics(f,g,.7,hw,model,"ORIGINAL",0)
        c,x=metrics(x,g,.7,hw,model,"FINAL_REFERENCE_CROSS_REPLAY",0,b)
        w=final[final.group.eq(g)].iloc[0]
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(b[k]-c[k])<1e-5,"Energy neutrality "+k)
        require(abs(c["annual_import_kwh"]-float(w.corrected_import_kwh))<1e-5 and abs(c["annual_total_usd_historical"]-float(w.corrected_cost_usd))<1e-5,"Reference summary parity")
        schedules[g,"ORIGINAL"]=f;schedules[g,"CORRECTED"]=x
    archives={}
    for tab,origin in ((original,"REUSED_SEVERE_SAMPLE"),(region,"REUSED_SEVERE_REGION")):
        for a in tab.to_dict("records"):
            t=pd.Timestamp(a["timestamp_lst"]);p=float(a["inverter_ac_kw"])
            require(a["status"]=="CONVERGED" and abs(float(a["gross_demand_kw"])-float(trace.loc[t].sum()))<1e-6 and float(a["load_pf"])==.95,"Archive inputs")
            require(bool(a["night_reactive_disabled"])==(float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"])<=1e-9),"Archive day/night")
            archives.setdefault(t,[]).append((p,{k:a[k] for k in FIELDS},origin))
    return v6,ids,trace,schedules,archives,energy,rep,original
def produce(q):
    pipeline=gate();times=quarter(q)
    v6,ids,trace,schedules,archives,energy,rep,original=setup()
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.6);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.95,float(p),8.,float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
    # One independently replayed archive point per group/quarter; fallback globally if quarter has no sample.
    for g in GROUPS:
        z=original[original.group.eq(g)];a=z[z.timestamp_lst.isin([str(t) for t in times])]
        w=(a if len(a) else z).sort_values(["min_v_pu","timestamp_lst"]).iloc[0]
        r=solve(pd.Timestamp(w.timestamp_lst),float(w.inverter_ac_kw))
        require(r["status"]==w.status=="CONVERGED" and bool(r["ac_feasible"])==bool(w.ac_feasible),"Regression class")
        for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
            require(abs(float(r[k])-float(w[k]))<=tol,"Regression "+k)
    ART.mkdir(parents=True,exist_ok=False)
    rows=[];new=0;archive=0;shared=0
    for i,t in enumerate(times):
        cache=[]
        for g in GROUPS:
            for label in ("ORIGINAL","CORRECTED"):
                f=schedules[g,label];p=float(f.at[t,"inverter_ac_kw"])
                require(abs(float(f.at[t,"demand_kw"])-float(trace.loc[t].sum()))<1e-6 and abs(float(f.at[t,"pv_dc_available_kw"])-float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"]))<1e-8,"Matched inputs")
                matches=[x for x in cache if abs(x[0]-p)<=1e-10]
                if matches:
                    ap,r,source=matches[0];origin="REUSED_SHARED_POINT";shared+=1
                else:
                    matches=[x for x in archives.get(t,[]) if abs(x[0]-p)<=1e-10]
                    if matches:
                        ap,r,source=matches[0];origin=source;archive+=1
                    else:
                        ap=p;r=solve(t,p);source="NEW_AC";origin=source;new+=1
                    cache.append((ap,r,source))
                require(abs(float(r["inverter_ac_kw"])-p)<=1e-8,"Exact P evidence")
                rows.append(dict(group=g,schedule=label,dispatch_p_kw=p,evidence_origin=origin,point_source=source,**r))
        if (i+1)%250==0:print("WP2_SEVERE_PROGRESS "+str((q,i+1,len(times),new,archive,shared)),flush=True)
    require(len(rows)==6*len(times)==new+archive+shared,"Annual quarter counts")
    file="paired_"+q+".csv"
    pd.DataFrame(rows).to_csv(ART/file,index=False,lineterminator="\n")
    names=[file]
    receipt=dict(status="WP2_RETENTION_SEVERE_QUARTER_COMPLETE",pipeline_id=pipeline,quarter=q,source_commit=REF,source_manifest_sha256=MAN_SHA,reference_annual_commit=REFERENCE_ANNUAL_REF,
        hours=len(times),rows=len(rows),new_AC=new,regression_checks=3,archive_reused=archive,shared_reused=shared,new_LP=0,
        output_sha256={n:sha((ART/n).read_bytes()) for n in names})
    (ART/("receipt_"+q+".json")).write_bytes(canonical(receipt))
    print("WP2_SEVERE_QUARTER_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    expected=set(NAMES)-{"annual_summary.csv","receipt.json"}
    require(set(p.name for p in ART.iterdir())==expected,"Exact quarter output set")
    files={n:(ART/n).read_bytes() for n in expected}
    data=[];counts=dict(new_AC=0,regression_checks=0,archive_reused=0,shared_reused=0)
    for q in QUARTERS:
        r=json.loads(files["receipt_"+q+".json"])
        require(r["status"]=="WP2_RETENTION_SEVERE_QUARTER_COMPLETE" and r["pipeline_id"]==pipeline and r["quarter"]==q and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["reference_annual_commit"]==REFERENCE_ANNUAL_REF,"Quarter identity")
        require(r["hours"]==len(quarter(q)) and r["rows"]==6*r["hours"]==r["new_AC"]+r["archive_reused"]+r["shared_reused"] and r["regression_checks"]==3 and r["new_LP"]==0,"Quarter scope")
        require(set(r["output_sha256"])=={"paired_"+q+".csv"},"Quarter signed files")
        for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Quarter hash "+n)
        a=pd.read_csv(io.BytesIO(files["paired_"+q+".csv"]),float_precision="round_trip")
        require(len(a)==r["rows"] and not a.duplicated(["group","schedule","timestamp_lst"]).any(),"Quarter rows")
        for key in counts:counts[key]+=r[key]
        data.append(a)
    a=pd.concat(data,ignore_index=True);require(len(a)==52560 and not a.duplicated(["group","schedule","timestamp_lst"]).any(),"Annual rows")
    require(counts["new_AC"]+counts["archive_reused"]+counts["shared_reused"]==52560 and counts["regression_checks"]==12,"Annual counts")
    summary=[]
    for g in GROUPS:
        b=a[(a.group==g)&a.schedule.eq("ORIGINAL")].set_index("timestamp_lst")
        c=a[(a.group==g)&a.schedule.eq("CORRECTED")].set_index("timestamp_lst")
        clock=CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist()
        require(b.index.tolist()==c.index.tolist()==clock,"Annual chronology")
        bp=b.status.eq("CONVERGED")&b.ac_feasible;cp=c.status.eq("CONVERGED")&c.ac_feasible
        for label,x in (("ORIGINAL",b),("CORRECTED",c)):
            good=x[x.status.eq("CONVERGED")]
            summary.append(dict(group=g,schedule=label,hours=len(x),converged=len(good),feasible=int(good.ac_feasible.sum()),
                infeasible=int(len(good)-good.ac_feasible.sum()),nonconverged=len(x)-len(good),
                min_v_pu=good.min_v_pu.min(),max_v_pu=good.max_v_pu.max(),max_trafo_pct=good.max_trafo_pct.max(),max_line_pct=good.max_line_pct.max(),
                annual_loss_kwh=good.loss_kw.sum() if len(good)==8760 else None,
                hours_below_095=int((good.min_v_pu<.95).sum()),hours_above_105=int((good.max_v_pu>1.05).sum()),
                hours_below_097=int((good.min_v_pu<.97).sum()),hours_above_103=int((good.max_v_pu>1.03).sum()),
                trafo_overload_hours=int((good.max_trafo_pct>100).sum()),line_overload_hours=int((good.max_line_pct>100).sum()),
                rescued=int((~bp&cp).sum()) if label=="CORRECTED" else 0,new_failures=int((bp&~cp).sum()) if label=="CORRECTED" else 0,
                persistent_failures=int((~bp&~cp).sum()) if label=="CORRECTED" else int((~bp).sum()),
                changed_p_hours=int((abs(b.dispatch_p_kw-c.dispatch_p_kw)>1e-6).sum()) if label=="CORRECTED" else 0))
    files["annual_summary.csv"]=pd.DataFrame(summary).to_csv(index=False,lineterminator="\n").encode()
    receipt=dict(status="WP2_RETENTION_SEVERE_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,reference_annual_commit=REFERENCE_ANNUAL_REF,
        annual_trajectories=6,annual_rows=52560,new_LP=0,**counts,
        output_sha256={n:sha(b) for n,b in sorted(files.items())})
    files["receipt.json"]=canonical(receipt)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,
        execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=counts["new_AC"]+12,producer_LP_attempts=0,
        files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in QUARTERS+("publish",),"Command")
    publish() if sys.argv[1]=="publish" else produce(sys.argv[1])
