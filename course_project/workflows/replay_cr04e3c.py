"""Annual AC replay of authenticated schedules using unchanged Study A network and solver."""
from pathlib import Path
import hashlib,io,json,os,sys,zipfile
import numpy as np
import pandas as pd
from annual_cr03a import comparator,pv_only
from course_dispatch import req
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
from pv_only_cr04d import read_zip,read_energy,read_ac,audit_energy
import publish_cr04e3c as pub
def main():
    pipeline=pub.gate()
    plan=j(COURSE/"config/CR04E2_PLAN.json")
    events=j(COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json")
    req(events["pf"]==.95 and events["length_factor"]==1.6 and len(events["cases"])==6,"Event scope")
    out=COURSE/"results"/("cr04e3c_job_"+pipeline)
    out.mkdir(parents=True,exist_ok=False)
    pub.validate_members("course_project/results/cr04e3c_pipeline_"+pipeline+"/",{n:b"" for n in pub.NAMES},pipeline,relative=True)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"]
    req(len(records)==41,"Source count")
    for x in records:req(sha((SNAP/x["source"]).read_bytes())==x["sha256"],"Source "+x["source"])
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json");groups=hist["groups"]
    req(mapping==hist["mapping"],"House mapping")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_92395_star_mst import make_territory
    from run_epm_validation import build_net
    import pandapower as pp
    tables=[]
    for source_stage,num in (("cr03a","3165454978"),("cr03b","3165663178")):
        folder=COURSE/"results"/(source_stage+"_pipeline_"+num);r=j(folder/"receipt.json")
        req(sha((folder/"receipt.json").read_bytes())==plan["source_receipts"][source_stage],"Source receipt "+source_stage)
        for name,expected in r["output_sha256"].items():req(sha((folder/name).read_bytes())==expected,"Archive file "+name)
        s=pd.read_csv(folder/"annual_summary.csv");s["archive_root"]=str(folder);tables.append(s)
    summary=pd.concat(tables,ignore_index=True);req(len(summary)==44 and summary.case.is_unique,"Annual cases")
    eligible=summary[summary.status.eq("OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED")]
    req(len(eligible)==41,"Eligible cases")
    folders={s:COURSE/"results"/(s+"_pipeline_"+n) for s,n in (("cr04a","3165694939"),("cr04b1","3165724022"),("cr04b2","3166358024"),("cr04c1","3168097395"),("cr04c2","3168151795"),("cr04d","3168216553"),("cr04e1","3168376406"))}
    for st,folder in folders.items():
        req(sha((folder/"receipt.json").read_bytes())==plan["source_receipts"][st],"Prior receipt "+st)
        for name,digest in j(folder/"receipt.json")["output_sha256"].items():req(sha((folder/name).read_bytes())==digest,"Prior file "+name)

    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(profiles.index),"Solar clock")
    devices={x["operating_kva"]:x for x in j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")["candidates"]}
    baseline=j(COURSE/"data/CR04E3C_SEVERE_BASELINE_INDEX.json")
    original=j(COURSE/"data/CR04E2_ORIGINAL_TRACE_RECEIPT.json")
    req(baseline["outer_sha256"]==events["archive_sha256"] and baseline["pf"]==.95 and baseline["length_factor"]==1.6,"Severe provenance")
    req(set(baseline["cases"])=={"A1_106039","A1_113699","A1_94022","A1_85398"},"Candidate cohort scope")
    for cohort,b in baseline["cases"].items():
        req(b["outer_member_sha256"]==original["trace_receipt"]["output_sha256"][cohort+"_mapped_sensitivity.zip"],"Original outer member identity")
        req(b["inner_sha256"]==events["cases"][cohort+"_mapped"]["inner_sha256"] and b["failed_hours"]==events["cases"][cohort+"_mapped"]["hours"],"Original failed-clock identity")
        for clocks in (b["failed_hours"],b["headroom_failed_hours"],b["near_hard_limit_feasible_hours"]):
            req(clocks==sorted(set(clocks)) and all(0<=i<8760 for i in clocks),"Baseline clock set")
        req(set(b["failed_hours"]).issubset(b["headroom_failed_hours"]),"Headroom inclusion")
        for summary0 in original["trace_surplus_export_summaries"]:
            if summary0["cohort"]==cohort and summary0["geometry"]=="mapped":
                req(summary0["failed_points"]==len(b["failed_hours"]) and summary0["headroom_failed_points"]==len(b["headroom_failed_hours"]) and summary0["converged"]==8760,"Trace count parity")
    prior=COURSE/"results/cr04e3b_pipeline_3169815985"
    r=j(prior/"receipt.json")
    req(sha((prior/"receipt.json").read_bytes())=="9ca075fd128b5c5749131a1f9a49c50860fead52cab23648f7a8393edd971ae3","Candidate receipt")
    req(sha((prior/"publication_manifest.json").read_bytes())=="2fc3ddb621d0ba5cff7343b491c1265caebfc1a366da08165d514abea978b8d7","Candidate manifest")
    for n,digest in r["output_sha256"].items():req(sha((prior/n).read_bytes())==digest,"Prior member "+n)
    prior_summary=pd.read_csv(prior/"summary.csv").set_index("cohort")
    req(len(prior_summary)==6 and set(prior_summary[prior_summary.status.eq("OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED")].index)==set(baseline["cases"]),"Candidate selection")
    with zipfile.ZipFile(prior/"candidate_schedules.zip") as z:
        req(z.testzip() is None,"Candidate archive CRC")
        cm0=json.loads(z.read("case_manifest.json"))
        req(set(z.namelist())=={"case_manifest.json",*cm0["member_sha256"]},"Candidate archive scope")
        req(cm0["pf"]==.95 and cm0["length_factor"]==1.6,"Candidate conditions")
        members={n:z.read(n) for n in cm0["member_sha256"]}
    req(all(sha(b)==cm0["member_sha256"][n] for n,b in members.items()),"Candidate member hashes")
    records=[];summaries=[];physical=matched=prior_reuse=0
    def load_frame(name):
        return pd.read_csv(io.BytesIO(members[name]),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
    def hard_ok(r):
        return bool(r["status"]=="CONVERGED" and r["min_v_pu"]>=.95-1e-6 and r["max_v_pu"]<=1.05+1e-6 and r["lv_min_pu"]>=.95-1e-6 and r["lv_max_pu"]<=1.05+1e-6 and r["max_trafo_pct"]<=100+1e-4 and r["max_line_pct"]<=100+1e-4)
    def head_ok(r):
        return bool(r["status"]=="CONVERGED" and r["lv_min_pu"]>=.951 and r["lv_max_pu"]<=1.049 and r["max_trafo_pct"]<=99. and r["max_line_pct"]<=99.)
    for item in plan["cases"]:
        cohort=item["cohort"];geo=item["geometry"]
        if cohort not in baseline["cases"]:continue
        a,territory=cohort.split("_");b=baseline["cases"][cohort]
        s=next(eligible[eligible.case.eq(item["source_case"])].itertuples(index=False))
        ids=groups[a][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        demand=trace.sum(axis=1)
        req(s.cohort==cohort and ";".join(ids)==s.house_ids,"Membership")
        kva=float(s.inverter_limit_kva);modules=int(item["modules"]);panels=int(s.panels)
        t0=read_energy(s)
        corrected=item["stage"] in ("cr04c1","cr04c2")
        cm,raw,energy=read_zip(folders[item["stage"]]/item["archive"],corrected)
        req(cm["case"]==item["source_case"] and sha(raw)==b["reference_ac_sha256"],"Exact reference AC identity")
        if corrected:
            req(cm["original_schedule_sha256"]==s.hourly_sha256,"Corrected origin")
            t=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        else:
            req(cm["source_energy_sha256"]==s.hourly_sha256 and cm["geometry"]==geo,"Original schedule identity")
            t=t0
        port=min(2.24*modules,float(devices[kva]["battery_continuous_kw"]))
        audit_energy(t,trace,pv,panels,modules,kva,port)
        qualified=read_ac(raw,t,trace,cohort,geo)
        req(all(f.all_lv_feasible.all() for f in qualified.values()),"Reference qualification")
        candidate=load_frame(cohort+"_energy.csv")
        zero=load_frame(cohort+"_matched_zero_export.csv")
        bounds=load_frame(cohort+"_bounds.csv")
        for cand in (candidate,zero):
            audit_energy(cand,trace,pv,panels,modules,kva,port)
            req(np.allclose(cand.pcc_q_kvar_proxy,demand*np.sqrt(1/.95**2-1),rtol=0,atol=1e-5) and cand.pcc_kva_proxy.max()<=kva+1e-3,"PF95 envelope")
            req(bounds.index.equals(cand.index) and (cand.inverter_ac_kw>=bounds.p_min_kw-1e-5).all() and (cand.inverter_ac_kw<=bounds.p_max_kw+1e-5).all(),"Corridor compliance")
        req(np.allclose(zero.to_numpy(float),comparator(candidate)[zero.columns].to_numpy(float),rtol=0,atol=1e-8),"Matched policy energy parity")
        req(abs(float(candidate.grid_import_kw.sum())-prior_summary.loc[cohort,"candidate_imports_kwh"])<1e-6,"Candidate summary parity")
        frames={"SURPLUS_EXPORT":(t,candidate),"MATCHED_ZERO_EXPORT":(comparator(t),zero)}
        for label,pf,length in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
            terr=v.new_territory(SNAP,a,territory,ids,length)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==kva,"Electrical identity")
            masks={};state={};cache={}
            for pol,(old,new) in frames.items():
                changed=(new.inverter_ac_kw-old.inverter_ac_kw).abs().to_numpy()>1e-10
                req(np.allclose(new.demand_kw,old.demand_kw,rtol=0,atol=1e-9) and np.allclose(new.pv_dc_available_kw,old.pv_dc_available_kw,rtol=0,atol=1e-9),"Operating input parity")
                if label=="SEVERE":
                    fail=np.zeros(8760,dtype=bool);fail[b["failed_hours"]]=True
                    head=np.zeros(8760,dtype=bool);head[b["headroom_failed_hours"]]=True
                    near=np.zeros(8760,dtype=bool);near[b["near_hard_limit_feasible_hours"]]=True
                else:
                    f=qualified[pol]
                    fail=~f.all_lv_feasible.to_numpy(bool)
                    head=~((f.lv_min_pu>=.951)&(f.lv_max_pu<=1.049)&(f.max_trafo_pct<=99.)&(f.max_line_pct<=99.)).to_numpy(bool)
                    near=(~fail)&((f[["min_v_pu","lv_min_pu"]].min(axis=1)<=.95001)|(f[["max_v_pu","lv_max_pu"]].max(axis=1)>=1.04999)|(f.max_trafo_pct>=99.999)|(f.max_line_pct>=99.999)).to_numpy(bool)
                mask=changed|fail|near
                masks[pol]=mask
                state[pol]={"changed":changed,"base_fail":fail.copy(),"fail":fail.copy(),"head":head.copy(),"converged":np.ones(8760,dtype=bool),"near":near,"new_AC":0,"matched_reuse":0}
            for i in np.flatnonzero(masks["SURPLUS_EXPORT"]|masks["MATCHED_ZERO_EXPORT"]):
                ts=t.index[i];loads=trace.iloc[i];gross=float(loads.sum())
                for pol,(old,new) in frames.items():
                    if not masks[pol][i]:continue
                    power=max(0.,float(new.inverter_ac_kw.iloc[i]))
                    available=float(new.pv_dc_available_kw.iloc[i])
                    key=(int(i),power,available)
                    if key in cache:
                        rec=cache[key].copy();origin="MATCHED_NEW_POINT";matched+=1;state[pol]["matched_reuse"]+=1
                    else:
                        rec=v.solve_ac_hour(net,meta,terr,ts,loads,pf,power,kva,available,0.,9,"pvbess",pp)
                        physical+=1;state[pol]["new_AC"]+=1;origin="NEW_AC"
                        if rec["status"]=="CONVERGED":
                            pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                            qcc=float(net.res_ext_grid.q_mvar.sum())*1000/3
                            residual=pcc-gross+power-float(rec["loss_kw"])
                            lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                            req(abs(residual)<.002 and np.isfinite(lv).all() and rec["q_selected_kvar"]==0.,"AC balance/Q")
                            rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()))
                        rec["all_lv_feasible"]=hard_ok(rec);rec["headroom_pass"]=head_ok(rec)
                        cache[key]=rec.copy()
                    st=state[pol];st["fail"][i]=not rec["all_lv_feasible"];st["head"][i]=not rec["headroom_pass"];st["converged"][i]=rec["status"]=="CONVERGED"
                    rec.update(cohort=cohort,geometry=geo,modules=modules,condition=label,pf=pf,length_factor=length,policy=pol,timestamp_lst=str(ts),hour_index=int(i),point_origin=origin,old_inverter_kw=float(old.inverter_ac_kw.iloc[i]),scheduled_inverter_kw=power,pv_dc_available_kw=available,gross_demand_kw=gross,original_failed=bool(st["base_fail"][i]),changed_injection=bool(st["changed"][i]),near_original_hard_limit=bool(st["near"][i]))
                    records.append(rec)
            for pol,(old,new) in frames.items():
                st=state[pol];mask=masks[pol];prior_reuse+=int((~mask).sum())
                req(not (st["base_fail"]&~mask).any() and not (st["changed"]&~mask).any(),"Replay coverage")
                result={"cohort":cohort,"condition":label,"policy":pol,"modules":modules,"annual_hours":8760,"converged":int(st["converged"].sum()),"changed_injection_hours":int(st["changed"].sum()),"rechecked_hours":int(mask.sum()),"unchanged_baseline_reuse":int((~mask).sum()),"new_AC":st["new_AC"],"matched_new_reuse":st["matched_reuse"],"original_failed_hours":int(st["base_fail"].sum()),"resolved_original_hours":int((st["base_fail"]&~st["fail"]).sum()),"new_failed_hours":int((~st["base_fail"]&st["fail"]).sum()),"failed_hours":int(st["fail"].sum()),"headroom_failed_hours":int(st["head"].sum()),"failed_hour_indices":";".join(map(str,np.flatnonzero(st["fail"]))),"baseline_evidence":"GIT_REFERENCE_ARCHIVE" if label=="REFERENCE" else "OWNER_ARCHIVE_HASH_PINNED_CLASSIFICATION_INDEX"}
                req(result["rechecked_hours"]==result["new_AC"]+result["matched_new_reuse"],"Rechecked count")
                summaries.append(result);print("CR04E3C_CASE "+json.dumps(result,allow_nan=False),flush=True)
    req(len(summaries)==16 and physical+matched==len(records) and physical+matched+prior_reuse==140160,"Annual classification coverage")
    pd.DataFrame(records).to_csv(out/"delta_points.csv",index=False)
    pd.DataFrame(summaries).to_csv(out/"annual_classification.csv",index=False)
    names=("delta_points.csv","annual_classification.csv")
    rec={"status":"CR04E3C_DELTA_REPLAY_COMPLETE","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"prior_receipt_sha256":sha((prior/"receipt.json").read_bytes()),"severe_index_sha256":sha((COURSE/"data/CR04E3C_SEVERE_BASELINE_INDEX.json").read_bytes()),"original_artifact_sha256":baseline["outer_sha256"],"policy_condition_years":16,"annual_classification_rows":140160,"new_AC":physical,"matched_new_reuse":matched,"unchanged_baseline_reuse":prior_reuse,"new_LP":0,"full_year_AC_runs":0,"limitation":"Annual classification reconstructed by matched unchanged operating-point reuse, exact source and reference archive identity, all changed/failed/near-limit points evaluated. Severe unchanged classifications derived from independently audited owner archive index; original binary not yet in Git. Not a new complete annual numerical trajectory or field qualification. No A0 or MST correction claims.","output_sha256":{n:sha((out/n).read_bytes()) for n in names}}
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    dest="course_project/results/cr04e3c_pipeline_"+pipeline+"/"
    files={dest+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[dest+"publication_manifest.json"]=pub.canonical({"schema":"cr04e3c_publication_v1","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"files":{k:{"sha256":sha(v),"bytes":len(v)} for k,v in files.items()}})
    (out/"publication_manifest.json").write_bytes(files[dest+"publication_manifest.json"])
    pub.publish_exact(dest,files,pipeline)
    print("CR04E3C_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
