"""Annual AC replay of authenticated schedules using unchanged Study A network and solver."""
from pathlib import Path
import hashlib,io,json,os,sys,zipfile
import numpy as np
import pandas as pd
from annual_cr03a import comparator
from course_dispatch import req,solve_course
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
from publish_cr04c2 import producer_folder
from capacity_cr04c2 import diagnose
def main():
    plan=j(COURSE/"config/CR04C2_PLAN.json")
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
    req(plan["cases"]==["A0_106039_B1"],"Fixed correction scope")
    prior=COURSE/"results/cr04b1_pipeline_3165724022"
    replay=COURSE/"results/cr04b2_pipeline_3166358024"
    for stage,folder in (("cr04b1",prior),("cr04b2",replay)):
        req(sha((folder/"receipt.json").read_bytes())==plan["source_receipts"][stage],"AC receipt "+stage)
        for name,digest in j(folder/"receipt.json")["output_sha256"].items():
            req(sha((folder/name).read_bytes())==digest,"AC file "+name)
    previous=COURSE/"results/cr04c1_pipeline_3168097395"
    req(sha((previous/"receipt.json").read_bytes())==plan["source_receipts"]["cr04c1"],"C1 receipt")
    previous_receipt=j(previous/"receipt.json")
    for name,digest in previous_receipt["output_sha256"].items():req(sha((previous/name).read_bytes())==digest,"C1 file "+name)
    req(previous_receipt["optimal_LP_cases"]==4 and previous_receipt["infeasible_LP_cases"]==1,"C1 result")
    c1_summary=pd.read_csv(previous/"correction_summary.csv")
    req(len(c1_summary)==10 and c1_summary[c1_summary.case.eq("A0_106039_B1")].status.eq("INFEASIBLE_CORRECTIVE_LP").all(),"C1 failed cohort")
    corridors=pd.read_csv(replay/"night_corridors.csv",parse_dates=["timestamp_lst"])
    req(len(corridors)==135 and corridors.status.eq("SAMPLED_BAND_AVAILABLE").all() and not corridors.duplicated(["case","timestamp_lst"]).any(),"Corridor coverage")
    samples=pd.read_csv(replay/"corridor_samples.csv",parse_dates=["timestamp_lst"])
    req(len(samples)==2327,"Sample count")
    for x in corridors.itertuples(index=False):
        for endpoint in (x.candidate_min_p_kw,x.candidate_max_p_kw):
            g=samples[(samples.case==x.case)&(samples.timestamp_lst==x.timestamp_lst)&(np.abs(samples.p_kw-endpoint)<=1e-9)]
            req(len(g)==1 and bool(g.iloc[0].feasible),"Endpoint evidence")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(profiles.index),"Solar clock")
    out=producer_folder(os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    print("CR04C2_PRODUCER_FOLDER "+out.name,flush=True)
    stats=[];archives=[];physical=0;reuse_prior=0;reuse_policy=0;lp_calls=0;optimal=0
    for case in plan["cases"]:
        s=next(eligible[eligible.case.eq(case)].itertuples(index=False))
        a,territory=s.cohort.split("_");ids=groups[a][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        demand=trace.sum(axis=1)
        with zipfile.ZipFile(Path(s.archive_root)/(s.cohort+".zip")) as z:raw=z.read(s.hourly_member)
        req(sha(raw)==s.hourly_sha256,"Original energy hash")
        t0=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        req(t0.index.equals(demand.index) and np.allclose(t0.demand_kw,demand,rtol=0,atol=1e-6),"Original schedule clock")
        with zipfile.ZipFile(prior/(case+"_mapped.zip")) as z:
            req(z.testzip() is None,"Original AC ZIP")
            cm=json.loads(z.read("case_manifest.json"));raw_ac=z.read("ac_hourly.csv")
        req(cm["source_energy_sha256"]==s.hourly_sha256 and sha(raw_ac)==cm["ac_hourly_sha256"],"Original AC provenance")
        ac=pd.read_csv(io.BytesIO(raw_ac),parse_dates=["timestamp_lst"])
        req(len(ac)==17520 and ac.status.eq("CONVERGED").all() and not ac.duplicated(["timestamp_lst","policy"]).any(),"Original AC scope")
        old={pol:ac[ac.policy.eq(pol)].set_index("timestamp_lst") for pol in plan_policies()}
        for pol,base in old.items():
            expected=t0.inverter_ac_kw if pol=="SURPLUS_EXPORT" else t0.inverter_ac_kw-t0.grid_export_kw
            req(base.index.equals(demand.index) and np.allclose(base.scheduled_inverter_kw,expected,rtol=0,atol=1e-8) and np.allclose(base.gross_demand_kw,demand,rtol=0,atol=1e-6) and (base.q_selected_kvar==0).all(),"Original AC operating identity")
        c=corridors[corridors.case.eq(case)].set_index("timestamp_lst")
        req(c.index.sort_values().equals(old["SURPLUS_EXPORT"].index[~old["SURPLUS_EXPORT"].all_lv_feasible].sort_values()),"Exact failure timestamps")
        req((pv.loc[c.index]<=1e-9).all(),"Night scope")
        bounds=pd.DataFrame({"p_min_kw":0.,"p_max_kw":float(s.inverter_limit_kva)},index=demand.index)
        bounds.loc[c.index,"p_min_kw"]=np.minimum(c.candidate_min_p_kw+plan["minimum_margin_kw"],c.candidate_max_p_kw)
        bounds.loc[c.index,"p_max_kw"]=c.candidate_max_p_kw
        req(np.allclose(t0.loc[c.index,"inverter_ac_kw"],c.original_p_kw,rtol=0,atol=1e-8),"Original bound point")
        devices=j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")["candidates"]
        dev=next(x for x in devices if x["operating_kva"]==s.inverter_limit_kva)
        port=float(dev["battery_continuous_kw"])
        diag=diagnose(demand,pv,int(s.panels),float(s.inverter_limit_kva),bounds,port)
        req(not bool(diag.iloc[0].analytically_feasible),"Analytical B1 diagnosis disagrees with known LP")
        diag.to_csv(out/"capacity_diagnosis.csv",index=False)
        candidates=diag[diag.analytically_feasible]
        selected=int(candidates.iloc[0].modules) if len(candidates) else None
        print("CR04C2_DIAG "+diag.to_json(orient="records"),flush=True)
        if selected is None:
            t=None;r={"status":"NO_FEASIBLE_CAPACITY_IN_FIXED_POLICY_RANGE","solver_calls":0}
        else:
            req(2<=selected<=16,"Selected capacity scope")
            print("CR04C2_SOLVE "+case+" B"+str(selected),flush=True)
            t,r=solve_course(SNAP,demand,pv,int(s.panels),selected,float(s.inverter_limit_kva),port,True,night_bounds=bounds)
        lp_calls+=r["solver_calls"]
        name="A0_106039_capacity_recovery.zip";archives.append(name);records=[]
        members={"night_bounds.csv":bounds.loc[c.index].to_csv(index=True).encode("utf-8")}
        if t is None:
            for pol in plan_policies():records.append({"case":case,"policy":pol,"status":r["status"],"original_failed_hours":len(c),"hours":0,"new_AC":0,"prior_reused":0,"policy_reused":0,"solver_calls":r["solver_calls"]})
        else:
            optimal+=1
            members["corrected_energy.csv"]=t.to_csv(index=True).encode("utf-8")
            terr=v.new_territory(SNAP,a,territory,ids,1.);net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==s.inverter_limit_kva,"Electrical identity")
            frames={"SURPLUS_EXPORT":t,"MATCHED_ZERO_EXPORT":comparator(t)}
            rows=[]
            for i,ts in enumerate(t.index):
                previous=None
                for pol in plan_policies():
                    x=frames[pol].iloc[i];power=max(0.,float(x.inverter_ac_kw))
                    priorrow=old[pol].iloc[i]
                    if abs(power-float(priorrow.scheduled_inverter_kw))<=1e-10:
                        rec=priorrow.to_dict();origin="ORIGINAL_AC";reuse_prior+=1
                    elif previous is not None and abs(power-previous["scheduled_inverter_kw"])<=1e-10:
                        rec=previous.copy();origin="MATCHED_POLICY";reuse_policy+=1
                    else:
                        rec=v.solve_ac_hour(net,meta,terr,ts,trace.iloc[i],.98,power,float(s.inverter_limit_kva),float(x.pv_dc_available_kw),0.,9,"pvbess",pp)
                        physical+=1;origin="NEW_AC"
                        if rec["status"]=="CONVERGED":
                            pcc=float(net.res_ext_grid.p_mw.sum())*1000./3.
                            qcc=float(net.res_ext_grid.q_mvar.sum())*1000./3.
                            residual=pcc-float(demand.iloc[i])+power-float(rec["loss_kw"])
                            req(abs(residual)<.002,"Corrected AC balance")
                            lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                            req(np.isfinite(lv).all(),"LV voltage")
                            rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_lv_feasible=bool(rec["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6))
                        else:rec.update(all_lv_feasible=False)
                    rec.update(timestamp_lst=str(ts),case=case,cohort=s.cohort,geometry="mapped",policy=pol,point_origin=origin,selection_reason="CORRECTED_FULL_YEAR",scheduled_inverter_kw=power,scheduled_import_kw=float(x.grid_import_kw),scheduled_export_kw=float(x.grid_export_kw),pv_dc_available_kw=float(x.pv_dc_available_kw),battery_soc_usable_kwh=float(x.battery_soc_usable_kwh))
                    if pol=="SURPLUS_EXPORT":previous=rec.copy()
                    rows.append(rec)
                if (i+1)%2000==0:print("CR04C2_PROGRESS "+case+" "+str(i+1),flush=True)
            f=pd.DataFrame(rows)
            req(len(f)==17520 and not f.duplicated(["timestamp_lst","policy"]).any(),"Corrected AC scope")
            members["corrected_ac.csv"]=f.to_csv(index=False).encode("utf-8")
            for pol in plan_policies():
                ff=f[f.policy.eq(pol)].copy();ff.index=pd.DatetimeIndex(ff.timestamp_lst)
                good=ff[ff.status.eq("CONVERGED")];bad=ff[~ff.all_lv_feasible.astype(bool)]
                remaining=int(bad.index.isin(c.index).sum())
                req(len(ff)==8760,"Corrected hours")
                def metric(col,fn):return float(fn(pd.to_numeric(good[col]))) if len(good) else None
                records.append({"case":case,"policy":pol,"status":"AC_FEASIBLE" if len(bad)==0 else "AC_VIOLATIONS_REMAIN","hours":8760,"converged":len(good),"original_failed_hours":len(c),"original_failures_remaining":remaining,"new_failure_hours":len(bad)-remaining,"infeasible_hours":len(bad),"min_lv_v":metric("lv_min_pu",min),"peak_trafo_pct":metric("max_trafo_pct",max),"peak_line_pct":metric("max_line_pct",max),"old_energy_import_kwh":float(t0.grid_import_kw.sum()),"corrected_energy_import_kwh":float(t.grid_import_kw.sum()),"old_energy_ss_pct":float(100*(1-t0.grid_import_kw.sum()/demand.sum())),"corrected_energy_ss_pct":r["self_sufficiency_pct"],"corrected_ac_import_kwh":metric("ac_import_kw",sum),"corrected_ac_export_kwh":metric("ac_export_kw",sum),"corrected_loss_kwh":metric("loss_kw",sum),"solver_calls":r["solver_calls"],"new_AC":int(ff.point_origin.eq("NEW_AC").sum()),"prior_reused":int(ff.point_origin.eq("ORIGINAL_AC").sum()),"policy_reused":int(ff.point_origin.eq("MATCHED_POLICY").sum())})
        for rr in records:
            rr.update(original_modules=1,selected_modules=selected,selected_nominal_kwh=5.12*selected if selected is not None else None)
        members["case_manifest.json"]=(json.dumps({"case":case,"original_schedule_sha256":s.hourly_sha256,"original_ac_sha256":sha(raw_ac),"energy_result":r,"summaries":records,"member_sha256":{n:sha(b) for n,b in members.items()}},indent=2,allow_nan=False)+"\n").encode()
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n,b in members.items():z.writestr(n,b)
        stats.extend(records);pd.DataFrame(stats).to_csv(out/"correction_summary.csv",index=False)
        print("CR04C2_CASE "+json.dumps(records,allow_nan=False),flush=True)
    req(len(stats)==2 and physical+reuse_prior+reuse_policy==17520*optimal,"Correction scope")
    rec={"status":"CR04C2_CAPACITY_DIAGNOSIS_COMPLETE","cases":1,"optimal_LP_cases":optimal,"selected_modules":selected,"diagnostic_candidates":16,"target_hours":72,"annual_policy_rows":17520*optimal,"new_AC":physical,"prior_AC_reuse":reuse_prior,"matched_policy_reuse":reuse_policy,"new_LP":lp_calls,"source_files":41,"output_sha256":{n:sha((out/n).read_bytes()) for n in ["correction_summary.csv","capacity_diagnosis.csv"]+archives},"limitation":plan["limits"]}
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR04C2_PASS "+json.dumps(rec),flush=True)
def plan_policies():return ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT")
if __name__=="__main__":main()
