"""Paired, source-matched retained-capacity AC screen; no new LP or annual AC claim."""
from __future__ import annotations
import csv, io, json, math, os, sys, tempfile, subprocess, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[4]; sys.path.insert(0,str(ROOT))
from case1.workflows.runner_publication_probe_v1 import gate,require,sha,canonical
from case1.workflows.runner_signed_publication_v1 import destination,publish_exact
from wp2_retained_dispatch import CASES,MAIN,reference,metrics,load_existing_pypsa_model,validate_models,CLOCK,TIMESTAMPS,PREFIX
BASE="case1/studies/independent_work_packages/2026-12-06/"
PUB="1f557d7536521af56a89d5a6f4e04e69691a65ea"
SRC=BASE+"retained_dispatch/pipeline_3161375179/"
V6="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py"
MAN="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/input_manifest_v6_2.json"
V4="case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/"
EPM="case1/studies/epm_gis_pandapower_v1/data/"
ARCH="StudyA_Battery_Sizing_AC_Sample_v1/"
ART=ROOT/"remote-research/wp2-retention-ac"
NAMES=("sample.csv","summary.csv","target_hours.csv","receipt.json")
FACTORS=((.98,1.),(.95,1.6))
def raw(ref,path):
    return subprocess.check_output(["git","show",ref+":"+path],cwd=ROOT)
def signed(ref,path,digest):
    b=raw(ref,path); require(sha(b)==digest,"Blob SHA "+path); return b
def original_bytes(ref,path,digest):
    b=raw(ref,path); lf=b.replace(b"\r\n",b"\n")
    for x in (b,lf,lf.replace(b"\n",b"\r\n")):
        if sha(x)==digest: return x
    raise RuntimeError("Historical signed text mismatch "+path)
def worktree(path,expected):
    require((ROOT/path).read_bytes().replace(b"\r\n",b"\n")==expected.replace(b"\r\n",b"\n"),"Worktree differs "+path)
def read_frame(b):
    f=pd.read_csv(io.BytesIO(b),float_precision="round_trip")
    require(len(f)==8760 and f.timestamp_lst.tolist()==TIMESTAMPS,"Clock")
    f=f.drop(columns="timestamp_lst"); f.index=CLOCK; f.index.name="timestamp_lst"
    return f
def select(frames):
    union=set()
    for (g,r),f in frames.items():
        if r==100: continue
        d=f.inverter_ac_kw-frames[g,100].inverter_ac_kw
        for series,high in ((f.grid_import_kw,True),(f.inverter_ac_kw,True),(f.pcc_kva_proxy,True),(d,True),(d,False)):
            order=series.sort_values(ascending=not high,kind="stable").iloc[:3]
            union.update(x.strftime("%Y-%m-%d %H:%M:%S") for x in order.index)
    return sorted(union)
def prepare():
    plan=json.loads(raw("HEAD",BASE+"wp2_retention_ac_plan.json"))
    require(plan["source_commit"]==PUB and plan["new_LP"]==0,"Approved plan")
    manifest=json.loads(signed(PUB,SRC+"publication_manifest.json",plan["manifest_sha256"]))
    require(manifest["producer_LP_attempts"]==9 and manifest["producer_AC"]==0 and len(manifest["files"])==15,"Publication scope")
    for p,s in manifest["files"].items(): require(len(signed(PUB,p,s["sha256"]))==s["bytes"],"Publication bytes")
    validate_models(); model=load_existing_pypsa_model(ROOT); frames={}; hws={}; signatures={}
    for g,(cid,n,esh,msh) in CASES.items():
        original,hw=reference(g)
        f=read_frame(signed(MAIN,PREFIX+cid+"/energy_hourly_2025.csv",esh))
        require(np.max(np.abs(f.to_numpy()-original.to_numpy()))<1e-9,"Reference parse parity")
        frames[g,100]=f; hws[g]=hw; signatures[g,100]=esh
        sr=pd.read_csv(io.BytesIO(raw(PUB,SRC+g+"/summary.csv"))).set_index("retention_fraction")
        require(len(sr)==4,"Summary rows")
        base,_=metrics(f,g,1.,hw,model,"REUSED_ORIGINAL_ENERGY_ONLY",0)
        for pct in (90,80,70):
            p=SRC+g+"/R"+str(pct)+"_hourly.csv"; b=signed(PUB,p,manifest["files"][p]["sha256"])
            x=read_frame(b); frames[g,pct]=x; signatures[g,pct]=sha(b)
            require(np.max(np.abs(x.demand_kw.to_numpy()-f.demand_kw.to_numpy()))<=1e-8 and np.max(np.abs(x.pv_dc_available_kw.to_numpy()-f.pv_dc_available_kw.to_numpy()))<=1e-8,"Inputs")
            row,_=metrics(x,g,pct/100,hw,model,"OPTIMAL_ENERGY_ONLY_NO_AC_VALIDATION",1,base)
            for k in ("annual_import_kwh","curtailment_kwh","annual_demand_kwh","store_throughput_kwh","usable_window_equivalent_cycles","annual_total_usd_historical"):
                require(abs(row[k]-float(sr.loc[pct/100,k]))<1e-5,"Summary parity "+k)
    require(select(frames)==plan["new_extreme_hours"],"Target selection differs")
    m=json.loads(signed(PUB,MAN,"cc7704e1939d4a43d06322ebe14a826f5d09812b0f1b9da35bd8ab93c71ffbf5"))
    for p,d in {V6:m["script_sha256"],**m["model_source_hashes"],EPM+"epm_network_relevant_sanitized.geojson":m["gis_geojson_sha256"],EPM+"houses_candidate_associations.csv":m["gis_house_sha256"],EPM+"transformers_evidence.csv":"ca65a576a04db1f2e352233a9420ef88311d1cfa1429abf4b7c2d95812634891"}.items():
        worktree(p,original_bytes(PUB,p,d))
    spec=importlib.util.spec_from_file_location("signed_study_a_retention",ROOT/V6)
    v6=importlib.util.module_from_spec(spec);sys.modules[spec.name]=v6;spec.loader.exec_module(v6)
    with tempfile.TemporaryDirectory(prefix="seed-retained-source-") as td:
        tmp=Path(td)
        for name,key in (("fixed_house_to_profile_map.csv","mapping_sha256"),("household_profiles_2025_excel_35.csv","profiles_sha256")):
            (tmp/name).write_bytes(original_bytes(PUB,V4+name,m[key]))
        _,_,mapping,profiles,groups,_=v6.validated_sources(ROOT,tmp,m)
    require(groups==m["groups"] and mapping==m["mapping"],"Signed membership")
    ids=groups["A0"]["94022"]; require(ids==["H01","H02","H03","H06","H26","H27","H28","H29","H34","H35"],"Exact ten-house cohort")
    trace=pd.DataFrame({h:profiles[mapping[h]].to_numpy(float) for h in ids},index=profiles.index)
    require(trace.index.strftime("%Y-%m-%d %H:%M:%S").tolist()==TIMESTAMPS,"Household chronology")
    trace.index=CLOCK
    for f in frames.values(): require(trace.index.equals(f.index) and np.max(np.abs(trace.sum(axis=1)-f.demand_kw))<1e-6,"Individual loads vs signed demand")
    am=json.loads(signed(PUB,ARCH+"RUN_MANIFEST.json","3c499138bc6f1b1857638b8e7a915d860907b53a597034bf2766749ad4008879"))
    require(am["status"]=="COMPLETE_SIZING_AC_SAMPLE_NOT_ANNUAL" and am["groups"]["constraint"]["timestamps"]==plan["archived_hours"],"Archive manifest")
    ar=pd.read_csv(io.BytesIO(original_bytes(PUB,ARCH+"SAMPLED_AC_CASE_HOURS.csv",am["outputs_sha256"]["SAMPLED_AC_CASE_HOURS.csv"])))
    old={}
    for g,(cid,_,esh,__) in CASES.items():
        q=ar[ar.case.eq(cid)]
        require(len(q)==34 and q.source_energy_sha256.eq(esh).all() and q.status.eq("CONVERGED").all(),"Archive cases")
        for r in q.to_dict("records"):
            t=pd.Timestamp(r["timestamp_lst"]); k=(g,float(r["pf"]),float(r["length_factor"]),t)
            require(k not in old and abs(float(r["inverter_ac_kw"])-frames[g,100].at[t,"inverter_ac_kw"])<1e-6 and abs(float(r["gross_demand_kw"])-trace.loc[t].sum())<1e-6,"Archive identity")
            old[k]=r
    require(len(old)==102,"Archived points")
    return plan,v6,ids,trace,frames,hws,signatures,old
def produce():
    pipeline=gate(); plan,v6,ids,trace,frames,hws,signatures,old=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    times=[pd.Timestamp(x) for x in plan["common_hours"]]; rows=[]; checks=0; new=0
    fields=("timestamp_lst","gross_demand_kw","inverter_ac_kw","load_pf","night_reactive_disabled","status","ac_feasible","q_selected_kvar","q_requested_kvar","q_controller_status","ac_evaluations","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_kva","voltage_below_095","voltage_above_105","voltage_below_097","voltage_above_103","trafo_over_100","line_over_100","error")
    for pf,length in FACTORS:
        terr=v6.new_territory(ROOT,"A0","94022",ids,length)
        require(float(terr.trafo["kva"])==5.,"Transformer")
        for g in CASES:
            net,meta=build_net(terr,"head")
            require(set(meta["loads"])==set(ids),"Network keys")
            def evaluate(f,t):
                x=f.loc[t]
                r=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(x.inverter_ac_kw),8.,float(x.pv_dc_available_kw),.25,9,"pvbess",pp)
                require(abs(r["gross_demand_kw"]-float(x.demand_kw))<1e-5 and abs(r["inverter_ac_kw"]-float(x.inverter_ac_kw))<1e-6,"AC source match")
                return r
            witness=min((k for k in old if k[:3]==(g,pf,length)),key=lambda k:(old[k]["min_v_pu"],k[-1]))
            wr=evaluate(frames[g,100],witness[-1]); prior=old[witness]
            require(wr["status"]==prior["status"]=="CONVERGED" and bool(wr["ac_feasible"])==bool(prior["ac_feasible"]),"Archived regression classification")
            for key,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
                require(abs(float(wr[key])-float(prior[key]))<=tol,"Archived regression "+key)
            checks+=1
            for pct in (100,90,80,70):
                f=frames[g,pct]
                for t in times:
                    key=(g,pf,length,t)
                    if pct==100 and key in old:
                        r={k:old[key][k] for k in fields}; origin="REUSED_ARCHIVE"
                    else:
                        r=evaluate(f,t); origin="NEW_AC"; new+=1
                    rows.append(dict(group=g,retention_pct=pct,pf=pf,length_factor=length,source_energy_sha256=signatures[g,pct],evidence_origin=origin,**r))
            print("WP2_RETENTION_AC_GROUP "+str((g,pf,length,new,checks)),flush=True)
    require(len(rows)==12*len(times)*2 and new+checks==plan["new_AC_case_hours"] and checks==6,"Scope count")
    table=pd.DataFrame(rows);table.to_csv(ART/"sample.csv",index=False,lineterminator="\n")
    summary=[]
    for keys,q in table.groupby(["group","retention_pct","pf","length_factor"],sort=True):
        good=q[q.status.eq("CONVERGED")]
        summary.append(dict(zip(("group","retention_pct","pf","length_factor"),keys),sample_hours=len(q),converged=len(good),nonconverged=len(q)-len(good),feasible=int(good.ac_feasible.eq(True).sum()),infeasible=int(good.ac_feasible.eq(False).sum()),min_v_pu=good.min_v_pu.min(),max_v_pu=good.max_v_pu.max(),max_trafo_pct=good.max_trafo_pct.max(),max_line_pct=good.max_line_pct.max()))
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    pd.DataFrame({"timestamp_lst":plan["common_hours"],"new_extreme":[x in plan["new_extreme_hours"] for x in plan["common_hours"]],"archived":[x in plan["archived_hours"] for x in plan["common_hours"]]}).to_csv(ART/"target_hours.csv",index=False,lineterminator="\n")
    receipt={"status":"WP2_RETENTION_AC_SAMPLE_COMPLETE","pipeline_id":pipeline,"source_commit":PUB,"source_manifest_sha256":plan["manifest_sha256"],"common_hours":len(times),"sample_rows":len(rows),"new_AC_case_hours":new+checks,"regression_checks":checks,"reused_baseline_rows":102,"new_LP":0,"annual_AC_verified":False,"output_sha256":{n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"}}
    (ART/"receipt.json").write_bytes(canonical(receipt));print("WP2_RETENTION_AC_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate(); prefix=destination("wp2-retention-ac",pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES}; r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_AC_SAMPLE_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==PUB and r["new_LP"]==0 and r["regression_checks"]==6 and r["reused_baseline_rows"]==102 and not r["annual_AC_verified"],"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    plan=json.loads(raw("HEAD",BASE+"wp2_retention_ac_plan.json"))
    require(r["sample_rows"]==12*len(plan["common_hours"])*2 and r["new_AC_case_hours"]==plan["new_AC_case_hours"],"Plan scope")
    for n,count in (("sample.csv",r["sample_rows"]),("summary.csv",24),("target_hours.csv",r["common_hours"])):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical({"schema":"registered_signed_publication_v1","mode":"wp2-retention-ac","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"producer_AC_case_hours":r["new_AC_case_hours"],"producer_LP_attempts":0,"files":{n:{"bytes":len(b),"sha256":sha(b)} for n,b in sorted(result.items())}})
    publish_exact("wp2-retention-ac",prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    produce() if sys.argv[1]=="produce" else publish()
