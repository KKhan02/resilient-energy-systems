"""Annual AC replay of authenticated schedules using unchanged Study A network and solver."""
from pathlib import Path
import hashlib,io,json,os,sys,zipfile
import numpy as np
import pandas as pd
from annual_cr03a import comparator
from course_dispatch import req
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
def main():
    second=sys.argv[1:]==["--remaining"]
    req(second or not sys.argv[1:],"Unexpected arguments")
    stage="cr04b2" if second else "cr04b1"
    plan=j(COURSE/"config"/(stage.upper()+"_PLAN.json"))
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
    prior=COURSE/"results/cr04a_pipeline_3165694939"
    r=j(prior/"receipt.json")
    req(sha((prior/"receipt.json").read_bytes())==plan["source_receipts"]["cr04a"],"Prior sampled receipt")
    for n,digest in r["output_sha256"].items():req(sha((prior/n).read_bytes())==digest,"Prior sampled file "+n)
    sample=pd.read_csv(prior/"sample_points.csv",parse_dates=["timestamp_lst"],keep_default_na=False)
    req(len(sample)==2304,"Prior sample count")
    req(len(plan["cases"])==5 and len({(x["case"],x["geometry"]) for x in plan["cases"]})==5,"Scope")
    if second:
        from publish_cr04b2 import producer_folder
        out=producer_folder(os.environ["CI_PIPELINE_ID"])
        req(stage=="cr04b2","Producer stage identity")
    else:
        out=COURSE/"results"/("cr04b1_job_"+os.environ["CI_PIPELINE_ID"])
    out.mkdir(parents=True,exist_ok=False)
    req(out.name==stage+"_job_"+os.environ["CI_PIPELINE_ID"],"Producer path identity")
    print("ANNUAL_AC_PRODUCER_FOLDER "+out.name,flush=True)
    extra=[];probe_stats={}
    if second:
        from probe_cr04b1 import probe_prior
        probe_stats=probe_prior(COURSE/"results/cr04b1_pipeline_3165724022",out,SNAP,plan,eligible,groups,mapping,profiles,v,build_net,pp)
        extra=["prior_ac_audit.csv","night_corridors.csv","corridor_samples.csv"]
    summaries=[];physical=0;prior_reused=0;policy_reused=0;archives=[]
    for item in plan["cases"]:
        selection=eligible[eligible.case.eq(item["case"])]
        req(len(selection)==1,"Selected schedule")
        s=next(selection.itertuples(index=False))
        cohort=s.cohort;a,territory=cohort.split("_");a0="A0" if a=="SHARED" else a
        geometry=item["geometry"];ids=groups[a0][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        terr=make_territory(houses,trafos,Territory,geometry,1.) if a=="SHARED" else v.new_territory(SNAP,a0,territory,ids,1.)
        net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and ";".join(ids)==s.house_ids and float(terr.trafo["kva"])==s.inverter_limit_kva,"Electrical identity")
        with zipfile.ZipFile(Path(s.archive_root)/(cohort+".zip")) as z:raw=z.read(s.hourly_member)
        req(sha(raw)==s.hourly_sha256,"Hourly member "+s.case)
        t=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        req(len(t)==8760 and t.index.equals(trace.index) and np.allclose(t.demand_kw,trace.sum(axis=1),rtol=0,atol=1e-6),"Chronology "+s.case)
        req(np.isfinite(t.to_numpy(float)).all() and (t.inverter_ac_kw+t.grid_import_kw-t.grid_export_kw-t.demand_kw).abs().max()<1e-5,"Schedule balance")
        matched=comparator(t)
        prior_rows=sample[(sample.case==s.case)&(sample.geometry==geometry)]
        req(len(prior_rows)==48 and not prior_rows.duplicated(["timestamp_lst","policy"]).any(),"Prior sample membership")
        lookup={(r["timestamp_lst"],r["policy"]):r for r in prior_rows.to_dict("records")}
        batch=[];start=physical
        print(stage.upper()+"_BEGIN "+s.case,flush=True)
        for i,ts in enumerate(t.index):
            base=None
            for policy,frame in (("SURPLUS_EXPORT",t),("MATCHED_ZERO_EXPORT",matched)):
                x=frame.iloc[i];p=max(0.,float(x.inverter_ac_kw))
                key=(ts,policy)
                if key in lookup:
                    rec=lookup[key].copy()
                    req(abs(float(rec["scheduled_inverter_kw"])-p)<1e-9 and abs(float(rec["scheduled_import_kw"])-float(x.grid_import_kw))<1e-9 and abs(float(rec["scheduled_export_kw"])-float(x.grid_export_kw))<1e-9 and abs(float(rec["gross_demand_kw"])-float(trace.iloc[i].sum()))<1e-9,"Prior point parity "+s.case)
                    req(float(rec["load_pf"])==.98 and float(rec["q_selected_kvar"])==0. and rec["status"]=="CONVERGED","Prior point scope")
                    prior_reused+=1;origin="CR04A_EXACT_POINT"
                    rec["timestamp_lst"]=str(ts)
                elif base is not None and abs(p-base["scheduled_inverter_kw"])<=1e-10:
                    rec=base.copy();policy_reused+=1;origin="IDENTICAL_MATCHED_POLICY"
                else:
                    r=v.solve_ac_hour(net,meta,terr,ts,trace.iloc[i],.98,p,float(s.inverter_limit_kva),float(x.pv_dc_available_kw),0.,9,"pvbess",pp)
                    physical+=1;origin="NEW_AC_POINT";rec=dict(r)
                    if r["status"]=="CONVERGED":
                        pcc=float(net.res_ext_grid.p_mw.sum())*1000./3.
                        qcc=float(net.res_ext_grid.q_mvar.sum())*1000./3.
                        residual=pcc-float(trace.iloc[i].sum())+p-float(r["loss_kw"])
                        req(abs(residual)<.002,"AC active balance "+s.case)
                        lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                        req(np.isfinite(lv).all(),"LV voltage")
                        rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_lv_feasible=bool(r["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6))
                    else:rec.update(all_lv_feasible=False)
                rec.update(case=s.case,cohort=cohort,geometry=geometry,policy=policy,point_origin=origin,selection_reason="FULL_YEAR",scheduled_inverter_kw=p,scheduled_import_kw=float(x.grid_import_kw),scheduled_export_kw=float(x.grid_export_kw),pv_dc_available_kw=float(x.pv_dc_available_kw),battery_soc_usable_kwh=float(x.battery_soc_usable_kwh))
                rec.pop("reused_physical_point",None)
                if policy=="SURPLUS_EXPORT":base=rec.copy()
                batch.append(rec)
            if (i+1)%1000==0:print(stage.upper()+"_PROGRESS "+s.case+" "+str(i+1)+"/8760",flush=True)
        frame=pd.DataFrame(batch)
        req(len(frame)==17520 and not frame.duplicated(["timestamp_lst","policy"]).any(),"Annual policy coverage")
        case_summaries=[]
        for policy,gg in frame.groupby("policy"):
            good=gg[gg.status.eq("CONVERGED")]
            fail=gg[~gg.all_lv_feasible.astype(bool)]
            def val(col,fn):return float(fn(pd.to_numeric(good[col]))) if len(good) else None
            def count(col):return int(pd.to_numeric(good[col]).sum()) if len(good) else 0
            rec=dict(case=s.case,cohort=cohort,geometry=geometry,policy=policy,hours=len(gg),converged=len(good),nonconverged=len(gg)-len(good),feasible_hours=int(gg.all_lv_feasible.sum()),infeasible_hours=len(fail),night_infeasible_hours=int((fail.pv_dc_available_kw<=1e-9).sum()),min_house_v=val("min_v_pu",min),min_lv_v=val("lv_min_pu",min),max_lv_v=val("lv_max_pu",max),peak_trafo_pct=val("max_trafo_pct",max),peak_line_pct=val("max_line_pct",max),voltage_below_095_hours=count("voltage_below_095"),voltage_above_105_hours=count("voltage_above_105"),trafo_over_100_hours=count("trafo_over_100"),line_over_100_hours=count("line_over_100"),converged_loss_kwh=val("loss_kw",sum),converged_ac_import_kwh=val("ac_import_kw",sum),converged_ac_export_kwh=val("ac_export_kw",sum),max_balance_residual_kw=val("balance_residual_kw",lambda a:abs(a).max()),schedule_sha256=s.hourly_sha256,prior_reused=int(gg.point_origin.eq("CR04A_EXACT_POINT").sum()),policy_reused=int(gg.point_origin.eq("IDENTICAL_MATCHED_POLICY").sum()),new_AC=int(gg.point_origin.eq("NEW_AC_POINT").sum()))
            req(rec["prior_reused"]==24 and rec["hours"]==8760,"Per policy scope")
            summaries.append(rec);case_summaries.append(rec)
        archive=s.case+"_"+geometry+".zip";archives.append(archive)
        payload=frame.to_csv(index=False).encode("utf-8")
        with zipfile.ZipFile(out/archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("ac_hourly.csv",payload)
            z.writestr("case_manifest.json",json.dumps({"case":s.case,"geometry":geometry,"source_energy_sha256":s.hourly_sha256,"ac_hourly_sha256":sha(payload),"summaries":case_summaries},indent=2,allow_nan=False)+"\n")
        pd.DataFrame(summaries).to_csv(out/"annual_ac_summary.csv",index=False)
        print(stage.upper()+"_CASE "+json.dumps(case_summaries,allow_nan=False),flush=True)
    req(len(summaries)==10 and sum(x["hours"] for x in summaries)==87600 and prior_reused==240 and physical+prior_reused+policy_reused==87600,"Annual scope")
    rec={"status":"CR04B2_ANNUAL_AC_COMPLETE" if second else "CR04B1_ANNUAL_AC_COMPLETE","geometry_cases":5,"policy_cases":10,"annual_policy_rows":87600,"prior_sample_rows_reused":prior_reused,"identical_policy_rows_reused":policy_reused,"new_AC":physical+probe_stats.get("corridor_new_AC",0),"annual_new_AC":physical,"new_LP":0,"source_files":41,"output_sha256":{n:sha((out/n).read_bytes()) for n in ["annual_ac_summary.csv"]+archives+extra},"limitation":plan["limitations"]}
    rec.update(probe_stats)
    if second:
        from verify_cr04b2_replay import compare
        rec["replay_comparison"]=compare(out,COURSE,rec,req)
        print("CR04B2_REPLAY_COMPARISON_PASS "+json.dumps(rec["replay_comparison"],sort_keys=True),flush=True)
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(stage.upper()+"_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
