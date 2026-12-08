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
import publish_cr04e3b as pub
from course_dispatch import solve_course
from capacity_cr04c2 import max_circular_deficit
def main():
    pipeline=pub.gate()
    plan=j(COURSE/"config/CR04E2_PLAN.json")
    events=j(COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json")
    req(events["pf"]==.95 and events["length_factor"]==1.6 and len(events["cases"])==6,"Event scope")
    out=COURSE/"results"/("cr04e3b_job_"+pipeline)
    out.mkdir(parents=True,exist_ok=False)
    pub.validate_members("course_project/results/cr04e3b_pipeline_"+pipeline+"/",{n:b"" for n in pub.NAMES},pipeline,relative=True)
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
    prior=COURSE/"results/cr04e3a_pipeline_3169665866"
    receipt=j(prior/"receipt.json")
    req(sha((prior/"receipt.json").read_bytes())=="bf8b49267bbf77d03a98d9b4475050423329b9151ed3d880fc27b7c1a30a747d","Prior receipt")
    req(sha((prior/"publication_manifest.json").read_bytes())=="1f832d157f8e73bbf90ce50145e8c34c2fd1bc565dc080a14203359bb74067a1","Prior manifest")
    for n,digest in receipt["output_sha256"].items():req(sha((prior/n).read_bytes())==digest,"Prior member "+n)
    corridors=pd.read_csv(prior/"corridors.csv",parse_dates=["timestamp_lst"])
    samples=pd.read_csv(prior/"samples.csv",parse_dates=["timestamp_lst"])
    req(len(corridors)==505 and not corridors.duplicated(["cohort","timestamp_lst"]).any() and len(samples)==11708 and samples.status.eq("CONVERGED").all(),"Prior scope")
    req(corridors.status.value_counts().to_dict()=={"SAMPLED_BAND_AVAILABLE":498,"NO_FEASIBLE_SAMPLE":7},"Prior status")
    req(receipt["event_index_sha256"]==sha((COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json").read_bytes()),"Event index identity")
    grouped=samples.groupby(["cohort","timestamp_lst"])
    for row in corridors.itertuples(index=False):
        g=grouped.get_group((row.cohort,row.timestamp_lst))
        req(len(g)==row.sample_count,"Prior sample count")
        if row.status=="SAMPLED_BAND_AVAILABLE":
            for endpoint in (row.candidate_min_p_kw,row.candidate_max_p_kw):
                req(((g.p_kw-endpoint).abs()<=1e-9).where(g.feasible,False).any(),"Prior endpoint")
        else:req(not g.feasible.any(),"Prior no-feasible evidence")
    summaries=[];probes=[];exceptions=[];members={};physical=lp_calls=0
    def add_member(name,raw):
        req(name not in members,"Duplicate archive member")
        members[name]=raw
    for item in plan["cases"]:
        cohort=item["cohort"];geo=item["geometry"];key=cohort+"_"+geo
        if key not in events["cases"]:continue
        a,territory=cohort.split("_")
        s=next(eligible[eligible.case.eq(item["source_case"])].itertuples(index=False))
        ids=groups[a][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        demand=trace.sum(axis=1)
        req(s.cohort==cohort and ";".join(ids)==s.house_ids,"Membership")
        kva=float(s.inverter_limit_kva);modules=int(item["modules"]);panels=int(s.panels)
        t0=read_energy(s)
        corrected=item["stage"] in ("cr04c1","cr04c2")
        cm,raw,energy=read_zip(folders[item["stage"]]/item["archive"],corrected)
        req(cm["case"]==item["source_case"],"Reference identity")
        if corrected:
            req(cm["original_schedule_sha256"]==s.hourly_sha256,"Corrected origin")
            t=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        else:
            req(cm["source_energy_sha256"]==s.hourly_sha256 and cm["geometry"]==geo,"Original schedule identity")
            t=t0
        device_port=float(devices[kva]["battery_continuous_kw"])
        port=min(2.24*modules,device_port)
        audit_energy(t,trace,pv,panels,modules,kva,port)
        qualified=read_ac(raw,t,trace,cohort,geo)
        req(all(f.all_lv_feasible.all() for f in qualified.values()),"Reference qualification")
        c=corridors[corridors.cohort.eq(cohort)].sort_values("hour_index")
        req(c.hour_index.tolist()==events["cases"][key]["hours"] and c.modules.eq(modules).all(),"Original event identity")
        known=c[c.status.eq("SAMPLED_BAND_AVAILABLE")].set_index("timestamp_lst")
        unknown=c[c.status.eq("NO_FEASIBLE_SAMPLE")]
        bounds=pd.DataFrame({"p_min_kw":0.,"p_max_kw":kva},index=demand.index)
        bounds.loc[known.index,"p_min_kw"]=np.minimum(known.candidate_min_p_kw+.01,known.candidate_max_p_kw)
        bounds.loc[known.index,"p_max_kw"]=known.candidate_max_p_kw
        req((pv.loc[known.index]*panels*.435<=1e-9).all(),"Night bounds")
        # Necessary chronological feasibility bound, including the PF .95 scalar
        # transformer limit at all 8760 hours. The full LP is still the next test.
        d=demand.to_numpy(float);av=pv.to_numpy(float)*panels*.435
        eta=.95;eb=np.sqrt(.95);q=d*np.sqrt(1/.95**2-1)
        pcc=np.sqrt(np.maximum(0,kva*kva-q*q))
        direct=np.minimum(d,np.minimum(kva,av*eta))
        lower=np.maximum(bounds.p_min_kw.to_numpy(float),d-pcc)
        upper=np.minimum(bounds.p_max_kw.to_numpy(float),np.minimum(d,kva))
        withdrawal=np.maximum(0,lower-direct)/(eta*eb)
        surplus=np.maximum(av-np.minimum(d,kva)/eta,0)
        charge=np.minimum(surplus,port)*eb
        net=withdrawal-charge
        maximum,start,end=max_circular_deficit(net)
        bad=(q>kva+1e-8)|(withdrawal>port+1e-8)|(lower>upper+1e-8)
        window=4.096*modules
        necessary=bool(not bad.any() and net.sum()<=1e-8 and maximum<=window+1e-8)
        record={"cohort":cohort,"modules":modules,"nominal_kwh":5.12*modules,"usable_window_kwh":window,
                "known_bounds":len(known),"unresolved_bounds":len(unknown),
                "mandatory_withdrawal_kwh":float(withdrawal.sum()),"max_charge_to_store_kwh":float(charge.sum()),
                "annual_net_required_kwh":float(net.sum()),"max_circular_deficit_kwh":maximum,
                "capacity_shortfall_kwh":max(0.,maximum-window),"point_power_or_bound_violations":int(bad.sum()),
                "critical_start":str(demand.index[start%8760]),"critical_end_inclusive":str(demand.index[(end-1)%8760]) if end>start else None,
                "critical_interval_hours":end-start,"necessary_screen_pass":necessary,
                "reference_imports_kwh":float(t.grid_import_kw.sum()),"solver_calls":0}
        bounds.index.name="timestamp_lst"
        add_member(cohort+"_bounds.csv",bounds.to_csv().encode("utf-8"))
        if len(unknown):
            req(cohort=="A0_94022" and len(unknown)==7 and modules==2,"Unresolved scope")
            record["status"]="INCOMPLETE_ELECTRICAL_BOUNDS_NO_LP"
            # Conditional third module: this is a power-envelope diagnostic,
            # not a selected capacity or a full-year dispatch change.
            terr=v.new_territory(SNAP,a,territory,ids,1.6)
            net_ac,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==kva,"Electrical identity")
            for row in unknown.itertuples(index=False):
                ts=row.timestamp_lst;i=int(row.hour_index);loads=trace.iloc[i];gross=float(loads.sum())
                req(demand.index[i]==ts and pv.iloc[i]*panels*.435<=1e-9,"Night witness")
                cap2=float(row.night_power_cap_kw)
                cap3=min(kva,gross,min(3*2.24,device_port)*eb*eta)
                g=grouped.get_group((cohort,ts));edge=g.loc[(g.p_kw-cap2).abs().idxmin()]
                req(abs(float(edge.p_kw)-cap2)<=1e-9 and not bool(edge.feasible),"Original cap endpoint")
                candidates=[]
                if cap3>cap2+1e-9:
                    for p0 in np.linspace(cap2,cap3,17)[1:]:
                        p0=float(p0)
                        r=v.solve_ac_hour(net_ac,meta,terr,ts,loads,.95,p0,kva,0.,0.,9,"pvbess",pp)
                        physical+=1
                        lvmin=lvmax=None;ok=False
                        if r["status"]=="CONVERGED":
                            lv=net_ac.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                            req(np.isfinite(lv).all(),"LV voltage")
                            lvmin=float(lv.min());lvmax=float(lv.max())
                            pcc_ac=float(net_ac.res_ext_grid.p_mw.sum())*1000/3
                            req(abs(pcc_ac-gross+p0-float(r["loss_kw"]))<.002,"AC balance")
                            ok=bool(r["min_v_pu"]>=.95-1e-6 and r["max_v_pu"]<=1.05+1e-6 and lvmin>=.95-1e-6 and lvmax<=1.05+1e-6 and r["max_trafo_pct"]<=100+1e-4 and r["max_line_pct"]<=100+1e-4)
                        pr={"timestamp_lst":ts,"hour_index":i,"p_kw":p0,"status":r["status"],"feasible":ok,"lv_min_pu":lvmin,"lv_max_pu":lvmax,"max_trafo_pct":r["max_trafo_pct"],"max_line_pct":r["max_line_pct"]}
                        probes.append(pr);candidates.append(pr)
                good=[x["p_kw"] for x in candidates if x["feasible"]]
                exceptions.append({"cohort":cohort,"timestamp_lst":ts,"hour_index":i,"demand_kw":gross,
                    "b2_cap_kw":cap2,"b3_cap_kw":cap3,"b2_cap_voltage_pu":float(edge.lv_min_pu),
                    "additional_samples":len(candidates),"b3_best_lv_pu":max([float(edge.lv_min_pu)]+[x["lv_min_pu"] for x in candidates if x["lv_min_pu"] is not None]),
                    "minimum_new_feasible_p_kw":min(good) if good else None,
                    "status":"NEW_FEASIBLE_SAMPLE" if good else "NO_ADDITIONAL_POWER_WITHIN_LOCAL_DEMAND" if not candidates else "NO_FEASIBLE_ADDITIONAL_SAMPLE"})
        elif not necessary:
            record["status"]="NECESSARY_CHRONOLOGICAL_SCREEN_INFEASIBLE_NO_LP"
        else:
            candidate,r=solve_course(SNAP,demand,pv,panels,modules,kva,device_port,True,night_bounds=bounds,load_pf=.95)
            record["solver_calls"]=r["solver_calls"];lp_calls+=r["solver_calls"]
            record["status"]=r["status"]
            if candidate is not None:
                audit_energy(candidate,trace,pv,panels,modules,kva,port)
                req(candidate.pcc_kva_proxy.max()<=kva+1e-3,"PF95 transformer envelope")
                req(np.allclose(candidate.pcc_q_kvar_proxy,q,rtol=0,atol=1e-5),"PF95 identity")
                req((candidate.inverter_ac_kw>=bounds.p_min_kw-1e-5).all() and (candidate.inverter_ac_kw<=bounds.p_max_kw+1e-5).all(),"Corridor compliance")
                zero=comparator(candidate)
                req(zero.pcc_kva_proxy.max()<=kva+1e-3,"Matched zero-export scalar envelope")
                record.update(candidate_imports_kwh=float(candidate.grid_import_kw.sum()),candidate_exports_kwh=float(candidate.grid_export_kw.sum()),
                    candidate_ss_pct=float(100*(1-candidate.grid_import_kw.sum()/demand.sum())),
                    candidate_peak_scalar_kva=float(candidate.pcc_kva_proxy.max()),
                    candidate_changed_inverter_hours=int((candidate.inverter_ac_kw-t.inverter_ac_kw).abs().gt(1e-10).sum()))
                add_member(cohort+"_energy.csv",candidate.to_csv().encode("utf-8"))
                add_member(cohort+"_matched_zero_export.csv",zero.to_csv().encode("utf-8"))
        summaries.append(record)
        print("CR04E3B_CASE "+json.dumps(record,allow_nan=False),flush=True)
    req(len(summaries)==6 and len(exceptions)==7 and len(probes)==physical and physical<=112 and lp_calls<=10,"Campaign scope")
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
    pd.DataFrame(exceptions).to_csv(out/"seven_hour_diagnosis.csv",index=False)
    pd.DataFrame(probes).to_csv(out/"additional_power_samples.csv",index=False)
    with zipfile.ZipFile(out/"candidate_schedules.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(members.items()):z.writestr(name,data)
        z.writestr("case_manifest.json",pub.canonical({"member_sha256":{n:sha(b) for n,b in members.items()},"prior_receipt_sha256":sha((prior/"receipt.json").read_bytes()),"pf":.95,"length_factor":1.6,"status":"ENERGY_CANDIDATES_NOT_ANNUAL_AC_VALIDATED"}))
    names=("summary.csv","seven_hour_diagnosis.csv","additional_power_samples.csv","candidate_schedules.zip")
    rec={"status":"CR04E3B_CHRONOLOGICAL_DIAGNOSTIC_COMPLETE","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"prior_receipt_sha256":sha((prior/"receipt.json").read_bytes()),"cohorts":6,"prior_corridors_audited":505,"prior_samples_audited":11708,"new_AC":physical,"new_LP":lp_calls,"full_year_AC_runs":0,"limitation":"Fixed hardware necessary screen and LP for five complete-bound cohorts only; A0 94022 partial screen plus seven-hour conditional B3 power diagnosis; no annual AC validation, no MST, no hardware selection.","output_sha256":{n:sha((out/n).read_bytes()) for n in names}}
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    dest="course_project/results/cr04e3b_pipeline_"+pipeline+"/"
    files={dest+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[dest+"publication_manifest.json"]=pub.canonical({"schema":"cr04e3b_publication_v1","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"files":{k:{"sha256":sha(v),"bytes":len(v)} for k,v in files.items()}})
    (out/"publication_manifest.json").write_bytes(files[dest+"publication_manifest.json"])
    pub.publish_exact(dest,files,pipeline)
    print("CR04E3B_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
