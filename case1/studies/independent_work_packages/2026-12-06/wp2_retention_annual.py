"""WP2 R70 reference annual paired replay; immutable original and corrected dispatch."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,prepare,signed,read_frame,gate,require,sha,canonical,destination,publish_exact
from wp2_retained_dispatch import ENERGY,EXTRA,metrics,load_existing_pypsa_model,CLOCK
REF="fc1fec7fe245106d3890d8e04996139e96b7f1bc"
PARENT=BASE+"retention_constrained/pipeline_3163321950/"
MAN_SHA="3e7d278c746c2222efd5874f50c9cac6ff57c92670aaf18a7712360d023825c6"
DONOR_REF="457e653bce186610bae854aca883dbf152ea01cc"
DONOR_DIR=BASE+"retention_donor/pipeline_3163126890/"
DONOR_SHA="71301f96afe9550bb5360870f1c40772fbff4c74ec9609a214025897b4faae19"
SAMPLE_REF="6e998062372802b79bcddf275a4037c0c721593b"
SAMPLE=BASE+"retention_ac/pipeline_3161443286/sample.csv"
SAMPLE_SHA="a776796a5c2e81d9de5ab1f41896f77a277ef57bea6ab1a5991ec74855acc910"
MODE="wp2-retention-annual"
ART=ROOT/"remote-research"/MODE
GROUPS=("B5","B6","B7")
QUARTERS=("Q1","Q2","Q3","Q4")
FIELDS=("timestamp_lst","gross_demand_kw","inverter_ac_kw","load_pf","night_reactive_disabled","status","ac_feasible","q_selected_kvar","q_requested_kvar","q_controller_status","ac_evaluations","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_kva","voltage_below_095","voltage_above_105","voltage_below_097","voltage_above_103","trafo_over_100","line_over_100","error")
EXTRAS=("B5_R70_repaired.csv","repair_ledger.csv","energy_summary.csv")
NAMES=tuple(n for q in QUARTERS for n in ("paired_"+q+".csv","receipt_"+q+".json"))+EXTRAS+("annual_summary.csv","receipt.json")
def get_manifest(ref,folder,digest,pipeline,count):
    m=json.loads(signed(ref,folder+"publication_manifest.json",digest))
    require(m["pipeline_id"]==pipeline and len(m["files"])==count,"Manifest identity")
    for p,s in m["files"].items():require(len(signed(ref,p,s["sha256"]))==s["bytes"],"Manifest bytes")
    return m
def frame(ref,folder,m,n):
    p=folder+n
    return pd.read_csv(io.BytesIO(signed(ref,p,m["files"][p]["sha256"])),float_precision="round_trip")
def quarter(q):
    require(q in QUARTERS,"Quarter")
    return CLOCK[(CLOCK.month-1)//3+1==int(q[1])]
def setup():
    plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    model=load_existing_pypsa_model(ROOT)
    m=get_manifest(REF,PARENT,MAN_SHA,"3163321950",7)
    d=get_manifest(DONOR_REF,DONOR_DIR,DONOR_SHA,"3163126890",4)
    constraints=frame(REF,PARENT,m,"constraints.csv")
    require(len(constraints)==9,"Corridors")
    original=pd.read_csv(io.BytesIO(signed(SAMPLE_REF,SAMPLE,SAMPLE_SHA)),float_precision="round_trip")
    original=original[(original.pf==.98)&(original.length_factor==1.)&(original.retention_pct==70)]
    sample=frame(REF,PARENT,m,"sample.csv")
    donor=frame(DONOR_REF,DONOR_DIR,d,"event_ac.csv")
    donor=donor[donor.candidate.eq("INTERIOR_WITNESS")]
    ledger=frame(DONOR_REF,DONOR_DIR,d,"energy_changes.csv")
    ledger=ledger[ledger.candidate.eq("INTERIOR_WITNESS")].set_index("timestamp_lst")
    require(len(original)==len(sample)==120 and len(donor)==len(ledger)==7 and donor.ac_feasible.all(),"Evidence scope")
    schedules={};energy=[];rep=[]
    for g in GROUPS:
        hw=hws[g];f=frames[g,70];path=PARENT+g+"_R70_hourly.csv"
        x=read_frame(signed(REF,path,m["files"][path]["sha256"]))
        require(np.max(np.abs(x.demand_kw-f.demand_kw))<1e-8 and np.max(np.abs(x.pv_dc_available_kw-f.pv_dc_available_kw))<1e-8,"Inputs")
        b,_=metrics(f,g,.7,hw,model,"ORIGINAL",0)
        c,_=metrics(x,g,.7,hw,model,"CONSTRAINED",0,b)
        if g=="B5":
            a=pd.Timestamp("2025-09-24 18:00:00");z=pd.Timestamp("2025-09-24 20:00:00")
            window=pd.date_range(a,z,freq="h")
            for t in (a-pd.Timedelta(hours=1),z):
                require(abs(float(f.at[t,"battery_soc_usable_kwh"])-float(x.at[t,"battery_soc_usable_kwh"]))<1e-8,"Repair boundary SOC")
            before=x.loc[window].copy()
            x.loc[window]=f.loc[window]
            delta=float(ledger.at[str(z),"corrected_p_kw"])-float(f.at[z,"inverter_ac_kw"])
            require(delta>0 and abs(delta-3.1774247926078)<1e-8,"Signed transfer")
            for t,dp in ((a,-delta),(z,delta)):
                require(float(f.at[t,"pv_dc_available_kw"])==float(f.at[t,"battery_charge_dc_kw"])==0,"Night repair")
                x.at[t,"inverter_ac_kw"]+=dp;x.at[t,"battery_discharge_dc_kw"]+=dp/model.ETA_INV
                x.at[t,"grid_import_kw"]-=dp;x.at[t,"pcc_p_kw"]-=dp
                x.at[t,"pcc_kva_proxy"]=float(np.hypot(x.at[t,"pcc_p_kw"],x.at[t,"pcc_q_kvar_proxy"]))
            x.loc[a:z-pd.Timedelta(hours=1),"battery_soc_usable_kwh"]+=delta/(model.ETA_INV*model.ETA_BAT)
            for t in window:
                require(abs(float(x.at[t,"inverter_ac_kw"])-float(ledger.at[str(t),"corrected_p_kw"]))<1e-9 and abs(float(x.at[t,"battery_soc_usable_kwh"])-float(ledger.at[str(t),"corrected_store_kwh"]))<1e-8,"Exact donor ledger")
                rep.append(dict(timestamp_lst=str(t),parent_p_kw=float(before.at[t,"inverter_ac_kw"]),repaired_p_kw=float(x.at[t,"inverter_ac_kw"]),
                    parent_store_kwh=float(before.at[t,"battery_soc_usable_kwh"]),repaired_store_kwh=float(x.at[t,"battery_soc_usable_kwh"]),
                    parent_import_kw=float(before.at[t,"grid_import_kw"]),repaired_import_kw=float(x.at[t,"grid_import_kw"]),source=DONOR_REF))
        met,x=metrics(x,g,.7,hw,model,"ANNUAL_REPLAY_CANDIDATE",0,b)
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(met[k]-c[k])<1e-6,"Repair neutrality "+k)
        for w in constraints.to_dict("records"):
            t=pd.Timestamp(w["timestamp_lst"]);require(float(w["p_min_kw"])-1e-6<=float(x.at[t,"inverter_ac_kw"])<=float(w["p_max_kw"])+1e-6,"Corridor")
        schedules[g,"ORIGINAL"]=f;schedules[g,"CORRECTED"]=x
        energy.append(dict(group=g,original_import_kwh=b["annual_import_kwh"],corrected_import_kwh=met["annual_import_kwh"],
            original_cost_usd=b["annual_total_usd_historical"],corrected_cost_usd=met["annual_total_usd_historical"],
            original_throughput_kwh=b["store_throughput_kwh"],corrected_throughput_kwh=met["store_throughput_kwh"],
            original_curtailment_kwh=b["curtailment_kwh"],corrected_curtailment_kwh=met["curtailment_kwh"],
            corrected_self_sufficiency_pct=met["self_sufficiency_pct"],min_soc=met["min_soc_fraction"],max_soc=met["max_soc_fraction"],
            max_store_residual_kwh=met["max_store_residual_kwh"],changed_p_hours=int((abs(x.inverter_ac_kw-f.inverter_ac_kw)>1e-6).sum())))
    require(len(rep)==3,"Repair ledger")
    # Archived points retain exact source metrics and are only reused at matched P, time, demand and controller.
    archives={}
    for tab,origin in ((original,"REUSED_ORIGINAL_SAMPLE"),(sample,"REUSED_CONSTRAINED_SAMPLE"),(donor,"REUSED_DONOR_WITNESS")):
        for r in tab.to_dict("records"):
            t=pd.Timestamp(r["timestamp_lst"]);p=float(r["inverter_ac_kw"])
            require(r["status"]=="CONVERGED" and abs(float(r["gross_demand_kw"])-float(trace.loc[t].sum()))<1e-6 and float(r["load_pf"])==.98,"Archive inputs")
            require(bool(r["night_reactive_disabled"])==(float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"])<=1e-9),"Archive day/night")
            archives.setdefault(t,[]).append((p,{k:r[k] for k in FIELDS},origin))
    return v6,ids,trace,schedules,archives,energy,rep,original
def produce(q):
    pipeline=gate();times=quarter(q)
    v6,ids,trace,schedules,archives,energy,rep,original=setup()
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.98,float(p),8.,float(schedules["B5","ORIGINAL"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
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
        if (i+1)%250==0:print("WP2_ANNUAL_PROGRESS "+str((q,i+1,len(times),new,archive,shared)),flush=True)
    require(len(rows)==6*len(times)==new+archive+shared,"Annual quarter counts")
    file="paired_"+q+".csv"
    pd.DataFrame(rows).to_csv(ART/file,index=False,lineterminator="\n")
    names=[file]
    if q=="Q1":
        schedules["B5","CORRECTED"].loc[:,list(ENERGY+EXTRA)].to_csv(ART/EXTRAS[0],index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        pd.DataFrame(rep).to_csv(ART/EXTRAS[1],index=False,lineterminator="\n")
        pd.DataFrame(energy).to_csv(ART/EXTRAS[2],index=False,lineterminator="\n")
        names.extend(EXTRAS)
    receipt=dict(status="WP2_RETENTION_ANNUAL_QUARTER_COMPLETE",pipeline_id=pipeline,quarter=q,source_commit=REF,source_manifest_sha256=MAN_SHA,donor_commit=DONOR_REF,
        hours=len(times),rows=len(rows),new_AC=new,regression_checks=3,archive_reused=archive,shared_reused=shared,new_LP=0,
        output_sha256={n:sha((ART/n).read_bytes()) for n in names})
    (ART/("receipt_"+q+".json")).write_bytes(canonical(receipt))
    print("WP2_ANNUAL_QUARTER_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    expected=set(NAMES)-{"annual_summary.csv","receipt.json"}
    require(set(p.name for p in ART.iterdir())==expected,"Exact quarter output set")
    files={n:(ART/n).read_bytes() for n in expected}
    data=[];counts=dict(new_AC=0,regression_checks=0,archive_reused=0,shared_reused=0)
    for q in QUARTERS:
        r=json.loads(files["receipt_"+q+".json"])
        require(r["status"]=="WP2_RETENTION_ANNUAL_QUARTER_COMPLETE" and r["pipeline_id"]==pipeline and r["quarter"]==q and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["donor_commit"]==DONOR_REF,"Quarter identity")
        require(r["hours"]==len(quarter(q)) and r["rows"]==6*r["hours"]==r["new_AC"]+r["archive_reused"]+r["shared_reused"] and r["regression_checks"]==3 and r["new_LP"]==0,"Quarter scope")
        require(set(r["output_sha256"])=={"paired_"+q+".csv"}|(set(EXTRAS) if q=="Q1" else set()),"Quarter signed files")
        for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Quarter hash "+n)
        a=pd.read_csv(io.BytesIO(files["paired_"+q+".csv"]),float_precision="round_trip")
        require(len(a)==r["rows"] and not a.duplicated(["group","schedule","timestamp_lst"]).any(),"Quarter rows")
        for key in counts:counts[key]+=r[key]
        data.append(a)
    a=pd.concat(data,ignore_index=True);require(len(a)==52560 and not a.duplicated(["group","schedule","timestamp_lst"]).any(),"Annual rows")
    require(counts["new_AC"]+counts["archive_reused"]+counts["shared_reused"]==52560 and counts["regression_checks"]==12,"Annual counts")
    for n,count in ((EXTRAS[0],8760),(EXTRAS[1],3),(EXTRAS[2],3)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Repair files")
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
                rescued=int((~bp&cp).sum()) if label=="CORRECTED" else 0,new_failures=int((bp&~cp).sum()) if label=="CORRECTED" else 0,
                persistent_failures=int((~bp&~cp).sum()) if label=="CORRECTED" else int((~bp).sum()),
                changed_p_hours=int((abs(b.dispatch_p_kw-c.dispatch_p_kw)>1e-6).sum()) if label=="CORRECTED" else 0))
    files["annual_summary.csv"]=pd.DataFrame(summary).to_csv(index=False,lineterminator="\n").encode()
    receipt=dict(status="WP2_RETENTION_ANNUAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,donor_commit=DONOR_REF,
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
