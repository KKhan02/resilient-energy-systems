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
from publish_cr04e2 import producer_folder
def select_points(t,trace,qualified):
    selected={}
    def add(ts,reason):
        selected.setdefault(ts,reason)
    for pol,f in qualified.items():
        for col,ascending in (("lv_min_pu",True),("lv_max_pu",False),("max_trafo_pct",False),("max_line_pct",False)):
            for ts in f[col].sort_values(ascending=ascending,kind="stable").index[:4]:
                add(ts,pol+"_"+col)
    for hid in trace:
        add(trace[hid].idxmax(),"HOUSE_PEAK_"+hid)
    for col,ascending in (("demand_kw",False),("demand_kw",True),("inverter_ac_kw",False),("pv_dc_available_kw",False),("grid_import_kw",False),("grid_export_kw",False),("battery_soc_usable_kwh",True),("battery_soc_usable_kwh",False)):
        if t[col].max()-t[col].min()>1e-10:add(t[col].sort_values(ascending=ascending,kind="stable").index[0],col)
    for i in [0,12,2190,2202,4380,4392,6570,6582,8759]:add(t.index[i],"SEASONAL")
    req(len(selected)<=64,"Selection exceeds budget")
    for i in np.linspace(0,8759,128,dtype=int):
        if len(selected)>=64:break
        add(t.index[i],"CALENDAR_FILL")
    req(len(selected)==64,"Selection scope")
    return sorted(selected.items())
def longest_run(mask):
    best=cur=0
    for v in mask:
        cur=cur+1 if v else 0
        best=max(best,cur)
    return int(best)
def main():
    plan=j(COURSE/"config/CR04E2_PLAN.json")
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
    sample=pd.read_csv(folders["cr04a"]/"sample_points.csv",parse_dates=["timestamp_lst"])
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(profiles.index),"Solar clock")
    devices={x["operating_kva"]:x for x in j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")["candidates"]}
    req(len(plan["cases"])==10 and len({(x["cohort"],x["geometry"]) for x in plan["cases"]})==10,"Plan scope")
    out=producer_folder(os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    req(plan["pf"]==[.95] and plan["length"]==[1.6] and plan["points"]==8760,"Factor scope")
    prior_summary=pd.read_csv(folders["cr04e1"]/"sensitivity_summary.csv")
    req(len(prior_summary)==180 and not prior_summary.duplicated(["cohort","geometry","pf","length_factor","policy"]).any(),"Prior factor summary")
    audited=0
    published=pd.read_csv(folders["cr04d"]/"qualified_bess_audit.csv")
    req(len(published)==20 and published.infeasible_hours.eq(0).all(),"Prior portfolio")
    summaries=[];archives=[];physical=reference_reuse=matched_reuse=0
    for item in plan["cases"]:
        cohort=item["cohort"];geo=item["geometry"];a,territory=cohort.split("_");a0="A0" if a=="SHARED" else a
        s=next(eligible[eligible.case.eq(item["source_case"])].itertuples(index=False))
        ids=groups[a0][territory];trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index);demand=trace.sum(axis=1)
        req(s.cohort==cohort and ";".join(ids)==s.house_ids,"Membership")
        kva=float(s.inverter_limit_kva);panels=int(s.panels);modules=int(item["modules"])
        t0=read_energy(s)
        corrected=item["stage"] in ("cr04c1","cr04c2")
        cm,raw,energy=read_zip(folders[item["stage"]]/item["archive"],corrected)
        req(cm["case"]==item["source_case"],"Prior case manifest")
        if corrected:
            req(cm["original_schedule_sha256"]==s.hourly_sha256,"Corrected origin")
            tb=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        else:
            req(cm["source_energy_sha256"]==s.hourly_sha256 and cm["geometry"]==geo,"Original schedule identity")
            tb=t0
        port=min(2.24*modules,float(devices[kva]["battery_continuous_kw"]))
        audit_energy(tb,trace,pv,panels,modules,kva,port)
        qualified=read_ac(raw,tb,trace,cohort,geo)
        refrows=published[(published.cohort==cohort)&(published.geometry==geo)]
        req(len(refrows)==2 and refrows.ac_member_sha256.eq(sha(raw)).all() and refrows.modules.eq(modules).all(),"Published audit identity")
        selected=select_points(tb,trace,qualified)
        sample_archive=cohort+"_"+geo+"_sensitivity.zip"
        with zipfile.ZipFile(folders["cr04e1"]/sample_archive) as z:
            req(z.testzip() is None and set(z.namelist())=={"sample_points.csv","case_manifest.json"},"Sample archive")
            scm=json.loads(z.read("case_manifest.json"));sraw=z.read("sample_points.csv")
        req(scm["cohort"]==cohort and scm["geometry"]==geo and scm["modules"]==modules and scm["reference_ac_sha256"]==sha(raw) and scm["sample_points_sha256"]==sha(sraw),"Sample provenance")
        sf=pd.read_csv(io.BytesIO(sraw),parse_dates=["timestamp_lst"])
        req(len(sf)==1152 and not sf.duplicated(["timestamp_lst","pf","length_factor","policy"]).any(),"Sample row scope")
        req(set(sf.pf)=={.95,.98,1.} and set(sf.length_factor)=={1.,1.3,1.6} and set(sf.policy)=={"SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"},"Sample factor scope")
        for (f,l,pol),gg in sf.groupby(["pf","length_factor","policy"]):
            req(set(gg.timestamp_lst)=={ts for ts,_ in selected} and len(gg)==64,"Sample clock")
            sr=prior_summary[(prior_summary.cohort==cohort)&(prior_summary.geometry==geo)&(prior_summary.pf==f)&(prior_summary.length_factor==l)&(prior_summary.policy==pol)]
            req(len(sr)==1 and int(sr.iloc[0].failed_points)==int((~gg.all_lv_feasible).sum()) and int(sr.iloc[0].headroom_failed_points)==int((~gg.headroom_pass).sum()) and int(sr.iloc[0].converged)==int(gg.status.eq("CONVERGED").sum()),"Sample summary parity")
        audited+=len(sf)
        severe=sf[(sf.pf==.95)&(sf.length_factor==1.6)]
        lookup={(r["timestamp_lst"],r["policy"]):r for r in severe.to_dict("records")}
        req(len(lookup)==128,"Severe sample scope")
        points=[(ts,"FULL_YEAR") for ts in tb.index]
        frames={"SURPLUS_EXPORT":tb,"MATCHED_ZERO_EXPORT":comparator(tb)}
        rows=[];case_summaries=[]
        for pf in plan["pf"]:
            for length in plan["length"]:
                reference=False
                if not reference:
                    terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,a0,territory,ids,length)
                    net,meta=build_net(terr,"head")
                    req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==kva,"Sensitivity electrical identity")
                batch=[]
                for ts,reason in points:
                    base=None
                    for policy,t in frames.items():
                        x=t.loc[ts];power=max(0.,float(x.inverter_ac_kw))
                        if (ts,policy) in lookup:
                            rec=lookup[(ts,policy)].copy()
                            req(abs(float(rec["scheduled_inverter_kw"])-power)<=1e-9 and abs(float(rec["gross_demand_kw"])-float(trace.loc[ts].sum()))<=1e-8 and abs(float(rec["scheduled_import_kw"])-float(x.grid_import_kw))<=1e-8 and abs(float(rec["scheduled_export_kw"])-float(x.grid_export_kw))<=1e-8,"Prior severe operating identity")
                            req(rec["load_pf"]==pf and rec["length_factor"]==length and (rec["status"]!="CONVERGED" or rec["q_selected_kvar"]==0.),"Prior severe factor identity")
                            origin="SEVERE_SAMPLE";reference_reuse+=1
                        elif base is not None and abs(power-base["scheduled_inverter_kw"])<=1e-10:
                            rec=base.copy();origin="MATCHED_POLICY";matched_reuse+=1
                        else:
                            rec=v.solve_ac_hour(net,meta,terr,ts,trace.loc[ts],pf,power,kva,float(x.pv_dc_available_kw),0.,9,"pvbess",pp)
                            physical+=1;origin="NEW_AC"
                            if rec["status"]=="CONVERGED":
                                pcc=float(net.res_ext_grid.p_mw.sum())*1000./3.;qcc=float(net.res_ext_grid.q_mvar.sum())*1000./3.
                                residual=pcc-float(trace.loc[ts].sum())+power-float(rec["loss_kw"])
                                req(abs(residual)<.002,"AC active balance")
                                lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                                req(np.isfinite(lv).all(),"LV voltage")
                                rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_lv_feasible=bool(rec["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6))
                            else:rec.update(all_lv_feasible=False)
                        headroom=bool(rec["status"]=="CONVERGED" and rec["lv_min_pu"]>=.951 and rec["lv_max_pu"]<=1.049 and rec["max_trafo_pct"]<=99. and rec["max_line_pct"]<=99.)
                        rec.update(timestamp_lst=str(ts),case=item["source_case"],cohort=cohort,geometry=geo,modules=modules,policy=policy,pf=pf,length_factor=length,point_origin=origin,selection_reason=reason,scheduled_inverter_kw=power,scheduled_import_kw=float(x.grid_import_kw),scheduled_export_kw=float(x.grid_export_kw),pv_dc_available_kw=float(x.pv_dc_available_kw),battery_soc_usable_kwh=float(x.battery_soc_usable_kwh),headroom_pass=headroom)
                        if policy=="SURPLUS_EXPORT":base=rec.copy()
                        batch.append(rec);rows.append(rec)
                f=pd.DataFrame(batch)
                for policy,gg in f.groupby("policy"):
                    good=gg[gg.status.eq("CONVERGED")];bad=gg[~gg.all_lv_feasible.astype(bool)]
                    def val(col,fn):return float(fn(pd.to_numeric(good[col]))) if len(good) else None
                    rec={"cohort":cohort,"geometry":geo,"modules":modules,"policy":policy,"pf":pf,"length_factor":length,"points":len(gg),"converged":len(good),"failed_points":len(bad),"night_failed_points":int((bad.pv_dc_available_kw<=1e-9).sum()),"headroom_failed_points":int((~gg.headroom_pass).sum()),"min_lv_v":val("lv_min_pu",min),"max_lv_v":val("lv_max_pu",max),"peak_trafo_pct":val("max_trafo_pct",max),"peak_line_pct":val("max_line_pct",max),"new_AC":int(gg.point_origin.eq("NEW_AC").sum()),"reference_reuse":int(gg.point_origin.eq("SEVERE_SAMPLE").sum()),"matched_reuse":int(gg.point_origin.eq("MATCHED_POLICY").sum())}
                    rec.update(annual_converged_import_kwh=val("ac_import_kw",sum),annual_converged_export_kwh=val("ac_export_kw",sum),annual_converged_loss_kwh=val("loss_kw",sum),longest_consecutive_violation_hours=longest_run(~gg.all_lv_feasible.to_numpy(bool)))
                    req(len(gg)==8760,"Point count")
                    summaries.append(rec);case_summaries.append(rec)
        f=pd.DataFrame(rows);req(len(f)==17520 and not f.duplicated(["timestamp_lst","pf","length_factor","policy"]).any(),"Case factor coverage")
        archive=cohort+"_"+geo+"_sensitivity.zip";archives.append(archive)
        payload=f.to_csv(index=False).encode("utf-8")
        with zipfile.ZipFile(out/archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("annual_ac.csv",payload)
            z.writestr("case_manifest.json",json.dumps({"cohort":cohort,"geometry":geo,"modules":modules,"reference_ac_sha256":sha(raw),"annual_ac_sha256":sha(payload),"summaries":case_summaries},indent=2,allow_nan=False)+"\n")
        pd.DataFrame(summaries).to_csv(out/"annual_stress_summary.csv",index=False)
        print("CR04E2_CASE "+cohort+" "+geo+" "+json.dumps([r for r in case_summaries if r["policy"]=="SURPLUS_EXPORT"],allow_nan=False),flush=True)
    req(len(summaries)==20 and audited==11520 and reference_reuse==1280 and physical+reference_reuse+matched_reuse==175200,"Annual stress scope")
    receipt={"status":"CR04E2_ANNUAL_STRESS_COMPLETE","geometry_cases":10,"factor_combinations":1,"policy_factor_cases":20,"annual_policy_rows":175200,"prior_sample_rows_audited":audited,"reference_reuse":reference_reuse,"matched_policy_reuse":matched_reuse,"new_AC":physical,"new_LP":0,"full_year_AC_runs":20,"source_files":41,"output_sha256":{n:sha((out/n).read_bytes()) for n in ["annual_stress_summary.csv"]+archives},"limitation":plan["limitations"]}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR04E2_PASS "+json.dumps(receipt),flush=True)
if __name__=="__main__":main()
