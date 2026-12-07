"""R70 fixed-hardware severe-network chronology; sampled-target AC gate only."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_severe_regions import nominal
from wp2_retention_constrained import solve_constrained
from wp2_retained_dispatch import ENERGY,EXTRA,metrics,load_existing_pypsa_model
from wp2_retention_factorial import compare
REF="8251a77a11963c2dc1bdc5f2cc875c72b6e83ef2"
PARENT=BASE+"retention_severe_regions/pipeline_3164582223/"
MAN_SHA="517ebd9138d7776e45d3ad67f422d4c419a958c1a9e182f8ad237dc1f3497a32"
MODE="wp2-retention-severe-chronology"
ART=ROOT/"remote-research"/MODE
EXPECTED=["2025-09-24 19:00:00","2025-09-24 20:00:00","2025-09-29 20:00:00","2025-10-26 20:00:00","2025-10-26 21:00:00"]
ENERGY_NAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)
NAMES=ENERGY_NAMES+("constraints.csv","sample.csv","summary.csv","receipt.json")
def produce():
    pipeline=gate()
    v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    hws={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hws["B5"].battery_power_dc_kw for h in hws.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3164582223",5)
    probes=frame(REF,PARENT,m,"probes.csv")
    regions=frame(REF,PARENT,m,"regions.csv")
    mapping=frame(REF,PARENT,m,"failure_mapping.csv")
    require(len(probes)==2876 and len(regions)==113 and len(mapping)==295 and not mapping.duplicated(["group","timestamp_lst"]).any(),"Parent scope")
    require(probes.status.eq("CONVERGED").all() and probes.night_reactive_disabled.all() and probes.q_selected_kvar.abs().max()<1e-10,"Night archive")
    require(set(regions.timestamp_lst)==set(probes.timestamp_lst)==set(mapping.timestamp_lst),"Parent keys")
    corridors={};constraints=[];archives={};no=[]
    for ts,a in probes.groupby("timestamp_lst",sort=True):
        t=pd.Timestamp(ts);a=a.sort_values("inverter_ac_kw")
        require(not a.inverter_ac_kw.duplicated().any(),"Duplicate P")
        rows=a.to_dict("records");archives[t]=rows
        runs=[];run=[]
        for w in rows:
            require(abs(float(w["gross_demand_kw"])-float(trace.loc[t].sum()))<1e-6 and float(w["load_pf"])==.95,"Archived input")
            if nominal(w):run.append(w)
            elif run:runs.append(run);run=[]
        if run:runs.append(run)
        w=regions[regions.timestamp_lst.eq(ts)].iloc[0]
        require(sum(map(len,runs))==int(w.nominal_feasible),"Strict parent witness count")
        if not runs:
            no.append(ts)
            constraints.append(dict(timestamp_lst=ts,status="NO_NOMINAL_SAMPLED_WITNESS",p_min_kw=None,p_max_kw=None,strict_witnesses=0))
            continue
        require(len(runs)==1,"Multiple sampled components require review")
        lo,hi=runs[0][0],runs[0][-1]
        corridors[t]=(float(lo["inverter_ac_kw"]),float(hi["inverter_ac_kw"]))
        constraints.append(dict(timestamp_lst=ts,status="PROVISIONAL_SAMPLED_CORRIDOR",p_min_kw=corridors[t][0],p_max_kw=corridors[t][1],strict_witnesses=len(runs[0]),low_v_pu=lo["min_v_pu"],high_v_pu=hi["min_v_pu"]))
    require(len(corridors)==108 and no==EXPECTED and abs(sum(lo for lo,hi in corridors.values())-136.739164516)<1e-7,"Independent constraint readback")
    require(mapping.classification.eq("NO_NOMINAL_SAMPLED_WITNESS").sum()==15,"Unresolved rows")
    require(all(float(f.at[t,"pv_dc_available_kw"])<=1e-9 for f in schedules.values() for t in archives),"Night source identity")
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.6);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.95,float(p),8.,0.,.25,9,"pvbess",pp)
    ART.mkdir(parents=True,exist_ok=False)
    pd.DataFrame(constraints).to_csv(ART/"constraints.csv",index=False,lineterminator="\n")
    # Three deterministic original archived zero-P regression points, one per selected date.
    for ts in (EXPECTED[0],EXPECTED[2],EXPECTED[3]):
        t=pd.Timestamp(ts);w=min(archives[t],key=lambda q:abs(float(q["inverter_ac_kw"])))
        require(abs(float(w["inverter_ac_kw"]))<1e-9,"Archived zero")
        compare(solve(t,0.),w)
    rows=[];summary=[];new=0;reused=0;optimal=0
    for g in GROUPS:
        hw=hws[g];f=schedules[g,"ORIGINAL"];prior=schedules[g,"CORRECTED"]
        base,_=metrics(f,g,.7,hw,model,"ORIGINAL",0)
        pm,_=metrics(prior,g,.7,hw,model,"REFERENCE_CORRECTED",0,base)
        fail=mapping[mapping.group.eq(g)]
        require(len(fail)=={"B5":108,"B6":96,"B7":91}[g],"Prior failures")
        print("WP2_SEVERE_CHRONOLOGY_LP_START "+g,flush=True)
        x,solver=solve_constrained(f,hw,model,corridors)
        if x is None:
            (ART/(g+"_R70_hourly.csv")).write_bytes(("timestamp_lst,"+",".join(ENERGY+EXTRA)+"\n").encode())
            summary.append(dict(group=g,solver=solver,status="LP_INFEASIBLE_NO_TRAJECTORY",annual_energy_hours=0,target_rows=0,prior_severe_failures=len(fail),annual_AC_verified=False))
            continue
        optimal+=1
        met,x=metrics(x,g,.7,hw,model,"SEVERE_TARGET_CONSTRAINED",1,base)
        require(met["annual_import_delta_kwh"]>=-1e-4,"Constrained optimum")
        x.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        group_rows=[];failure_set=set(fail.timestamp_lst)
        for t,archive in sorted(archives.items()):
            ts=str(t);p=float(x.at[t,"inverter_ac_kw"]);op=float(prior.at[t,"inverter_ac_kw"])
            match=next((w for w in archive if abs(float(w["inverter_ac_kw"])-p)<=1e-10),None)
            if match is None:
                require(new<339,"New target AC cap")
                w=solve(t,p);new+=1;origin="NEW_AC"
            else:
                w=match;reused+=1;origin="REUSED_EXACT_P"
            require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"Target P identity")
            # Never upgrade tolerance-only flags to strict nominal witnesses.
            row=dict(group=g,prior_failed=ts in failure_set,eligible=t in corridors,prior_p_kw=op,dispatch_p_kw=p,evidence_origin=origin,strict_nominal=nominal(w),**{k:w[k] for k in ("timestamp_lst","status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar","inverter_ac_kw")})
            group_rows.append(row)
        require(len(group_rows)==113,"Target coverage")
        rows.extend(group_rows)
        summary.append(dict(group=g,solver=solver,status="OPTIMAL_TARGET_AC_SCREEN_ONLY",annual_energy_hours=8760,target_rows=113,prior_severe_failures=len(fail),annual_AC_verified=False,
            targets_converged=sum(w["status"]=="CONVERGED" for w in group_rows),strict_eligible_passes=sum(w["eligible"] and w["strict_nominal"] for w in group_rows),
            strict_no_witness_passes=sum(not w["eligible"] and w["strict_nominal"] for w in group_rows),
            prior_failed_rescued_strict=sum(w["prior_failed"] and w["strict_nominal"] for w in group_rows),
            prior_passing_now_failed_strict=sum(not w["prior_failed"] and not w["strict_nominal"] for w in group_rows),
            changed_annual_p_rows=int((x.inverter_ac_kw-prior.inverter_ac_kw).abs().gt(1e-10).sum()),prior_import_kwh=pm["annual_import_kwh"],
            annual_import_kwh=met["annual_import_kwh"],annual_total_usd_historical=met["annual_total_usd_historical"],self_sufficiency_pct=met["self_sufficiency_pct"],
            curtailment_kwh=met["curtailment_kwh"],store_throughput_kwh=met["store_throughput_kwh"],min_soc_fraction=met["min_soc_fraction"],max_soc_fraction=met["max_soc_fraction"],
            max_store_residual_kwh=met["max_store_residual_kwh"],max_ac_energy_residual_kw=met["max_ac_energy_residual_kw"],max_dc_energy_residual_kw=met["max_dc_energy_residual_kw"]))
        print("WP2_SEVERE_CHRONOLOGY_RESULT "+json.dumps(summary[-1],sort_keys=True,allow_nan=False),flush=True)
    require(len(summary)==3 and len(rows)==113*optimal==new+reused and new<=339,"Execution scope")
    columns=["group","prior_failed","eligible","prior_p_kw","dispatch_p_kw","evidence_origin","strict_nominal","timestamp_lst","status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar","inverter_ac_kw"]
    pd.DataFrame(rows,columns=columns).to_csv(ART/"sample.csv",index=False,lineterminator="\n")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_SEVERE_CHRONOLOGY_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,LP_attempts=3,LP_optimal=optimal,
        target_regions=113,constrained_regions=108,no_witness_regions=5,sample_rows=len(rows),new_target_AC=new,reused_target_AC=reused,regression_AC=3,new_AC_case_hours=new+3,
        annual_AC_verified=False,continuous_region_certified=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_SEVERE_CHRONOLOGY_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_SEVERE_CHRONOLOGY_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["LP_attempts"]==3 and 0<=r["LP_optimal"]<=3 and r["target_regions"]==113 and r["constrained_regions"]==108 and r["no_witness_regions"]==5 and r["sample_rows"]==113*r["LP_optimal"]==r["new_target_AC"]+r["reused_target_AC"] and r["new_target_AC"]<=339 and r["regression_AC"]==3 and r["new_AC_case_hours"]==r["new_target_AC"]+3 and not r["annual_AC_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    def read(n):return list(csv.DictReader(io.StringIO(files[n].decode())))
    require(len(read("constraints.csv"))==113 and len(read("sample.csv"))==r["sample_rows"] and len(read("summary.csv"))==3,"Rows")
    clocks=[[w["timestamp_lst"] for w in read(n)] for n in ENERGY_NAMES]
    require(sum(len(x)>0 for x in clocks)==r["LP_optimal"] and all(not x or x==CLOCK.strftime("%Y-%m-%d %H:%M:%S").tolist() for x in clocks),"Chronology")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=3,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
