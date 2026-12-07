"""WP2 event-level energy-neutral donor-target test; original retained hardware and chronology."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,prepare,signed,gate,require,sha,canonical,destination,publish_exact
from wp2_retained_dispatch import load_existing_pypsa_model,metrics
REF="247e01d19c55bede3557a644a5316b7c1a28b0b8"
PARENT=BASE+"retention_p_region/pipeline_3163034418/"
PROBE_SHA="a698e70bc027aba0f35707dfce1fce7a238f561e078e1fe057b37702e985d9cf"
MAN_SHA="03f0fa831d245d928e04c7b0b26d18aa51267d6581aac1cc45c2152181a4a92a"
MODE="wp2-retention-donor"
ART=ROOT/"remote-research"/MODE
NAMES=("event_ac.csv","energy_changes.csv","summary.csv","receipt.json")
DONOR=pd.Timestamp("2025-09-24 18:00:00")
TARGET=pd.Timestamp("2025-09-24 20:00:00")
TIMES=pd.date_range("2025-09-24 16:00:00",periods=7,freq="h")
CANDIDATES={"NEAR_BOUNDARY":2.9198264664,"INTERIOR_WITNESS":3.2080496799}
def produce():
    pipeline=gate();plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    model=load_existing_pypsa_model(ROOT);hw=hws["B5"];f=frames["B5",70]
    man=json.loads(signed(REF,PARENT+"publication_manifest.json",MAN_SHA))
    require(man["pipeline_id"]=="3163034418" and len(man["files"])==4,"Parent manifest")
    for path,info in man["files"].items():require(len(signed(REF,path,info["sha256"]))==info["bytes"],"Parent size")
    parent=pd.read_csv(io.BytesIO(signed(REF,PARENT+"probes.csv",PROBE_SHA)),float_precision="round_trip")
    require(len(parent)==290,"Probe source")
    parent=parent[(parent.pf==.98)&(parent.length_factor==1.)]
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.98,float(p),hw.inverter_kva,float(f.at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
    def witness(t,p):
        a=parent[(parent.timestamp_lst==str(t))&(abs(parent.inverter_ac_kw-p)<=1e-8)]
        require(len(a)==1,"Exact parent point "+str(t))
        return a.iloc[0].to_dict()
    def compare(r,w):
        require(r["status"]==w["status"]=="CONVERGED" and bool(r["ac_feasible"])==bool(w["ac_feasible"]),"Replay class")
        for k,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
            require(abs(float(r[k])-float(w[k]))<=tol,"Replay "+k)
    original={t:witness(t,float(f.at[t,"inverter_ac_kw"])) for t in TIMES}
    for t in (DONOR,TARGET):compare(solve(t,float(f.at[t,"inverter_ac_kw"])),original[t])
    require(all(bool(original[t]["ac_feasible"]) for t in TIMES if t!=TARGET) and not bool(original[TARGET]["ac_feasible"]),"Original event")
    require(float(f.at[DONOR,"pv_dc_available_kw"])==float(f.at[TARGET,"pv_dc_available_kw"])==0,"Night donor/target")
    require(float(f.at[DONOR,"battery_charge_dc_kw"])==float(f.at[TARGET,"battery_charge_dc_kw"])==0,"No charge")
    base,_=metrics(f,"B5",.7,hw,model,"ORIGINAL",0)
    # metrics() expects the energy-only columns: extra retained columns are overwritten.
    ac=[];changes=[];summ=[];new=2
    for name,p in CANDIDATES.items():
        w=witness(TARGET,p);require(bool(w["ac_feasible"]) and float(w["min_v_pu"])>=.95,"Target witness")
        x=f.copy();delta=p-float(f.at[TARGET,"inverter_ac_kw"])
        require(delta>0 and delta<float(f.at[DONOR,"inverter_ac_kw"]),"Transfer domain")
        for t,dp in ((DONOR,-delta),(TARGET,delta)):
            x.at[t,"inverter_ac_kw"]+=dp;x.at[t,"battery_discharge_dc_kw"]+=dp/model.ETA_INV
            x.at[t,"grid_import_kw"]-=dp;x.at[t,"pcc_p_kw"]-=dp
            x.at[t,"pcc_kva_proxy"]=float(np.hypot(x.at[t,"pcc_p_kw"],x.at[t,"pcc_q_kvar_proxy"]))
        de=delta/(model.ETA_INV*model.ETA_BAT)
        x.loc[DONOR:TARGET-pd.Timedelta(hours=1),"battery_soc_usable_kwh"]+=de
        met,x=metrics(x,"B5",.7,hw,model,"EVENT_CORRECTION_ONLY",0,base)
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(met[k]-base[k])<1e-6,"Energy-neutral "+k)
        require(abs(float(x.at[TARGET,"battery_soc_usable_kwh"])-float(f.at[TARGET,"battery_soc_usable_kwh"]))<1e-8,"Target end SOC")
        for t in TIMES:
            a=original[t]
            if t in (DONOR,TARGET):
                r=solve(t,float(x.at[t,"inverter_ac_kw"]));new+=1
                if t==TARGET:compare(r,w)
                origin="NEW_AC"
            else:r=a.copy();origin="REUSED_EXACT_P"
            ac.append(dict(candidate=name,evidence_origin=origin,**r))
            changes.append(dict(candidate=name,timestamp_lst=str(t),original_p_kw=float(f.at[t,"inverter_ac_kw"]),corrected_p_kw=float(x.at[t,"inverter_ac_kw"]),original_import_kw=float(f.at[t,"grid_import_kw"]),corrected_import_kw=float(x.at[t,"grid_import_kw"]),original_soc=float(f.at[t,"physical_soc_fraction"]),corrected_soc=float(x.at[t,"physical_soc_fraction"]),original_store_kwh=float(f.at[t,"battery_soc_usable_kwh"]),corrected_store_kwh=float(x.at[t,"battery_soc_usable_kwh"])))
        q=ac[-7:];good=[r for r in q if r["status"]=="CONVERGED"]
        summ.append(dict(candidate=name,transfer_ac_kwh=delta,reserved_store_kwh=de,donor_p_kw=float(x.at[DONOR,"inverter_ac_kw"]),target_p_kw=float(x.at[TARGET,"inverter_ac_kw"]),converged=len(good),feasible=sum(bool(r["ac_feasible"]) for r in good),min_v_pu=min(float(r["min_v_pu"]) for r in good) if good else None,max_trafo_pct=max(float(r["max_trafo_pct"]) for r in good) if good else None,event_loss_delta_kwh=sum(float(r["loss_kw"]) for r in good)-sum(float(r["loss_kw"]) for r in original.values()) if len(good)==7 else None,annual_import_delta_kwh=met["annual_import_kwh"]-base["annual_import_kwh"],annual_throughput_delta_kwh=met["store_throughput_kwh"]-base["store_throughput_kwh"],max_store_residual_kwh=met["max_store_residual_kwh"],annual_energy_hours=8760,annual_AC_verified=False))
    require(new==6 and len(ac)==len(changes)==14 and len(summ)==2,"Scope")
    ART.mkdir(parents=True,exist_ok=False)
    for n,r in (("event_ac.csv",ac),("energy_changes.csv",changes),("summary.csv",summ)):
        pd.DataFrame(r).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_DONOR_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,source_probe_sha256=PROBE_SHA,annual_energy_hours=8760,candidates=2,event_rows=14,new_AC_case_hours=6,regression_checks=2,reused_unchanged_rows=10,new_LP=0,annual_AC_verified=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_DONOR_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_DONOR_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["source_probe_sha256"]==PROBE_SHA,"Identity")
    require(r["annual_energy_hours"]==8760 and r["candidates"]==2 and r["event_rows"]==14 and r["new_AC_case_hours"]==6 and r["regression_checks"]==2 and r["reused_unchanged_rows"]==10 and r["new_LP"]==0 and not r["annual_AC_verified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("event_ac.csv",14),("energy_changes.csv",14),("summary.csv",2)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=6,producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
