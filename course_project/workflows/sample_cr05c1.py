"""CR05C1: independently audit saved causal trajectories, then matched AC screen."""
from pathlib import Path
import io,json,os,sys,zipfile,subprocess
import numpy as np
import pandas as pd
from causal_cr05 import Hardware
from pv_only_cr04d import read_zip,read_energy,read_ac,audit_energy
import publish_cr05c1 as pub
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def j(p):return json.loads(p.read_bytes())
def sha(p):return pub.sha(p.read_bytes())
def close(a,b,msg,tol=1e-8):
    e=float(np.max(np.abs(np.asarray(a,dtype=float)-np.asarray(b,dtype=float))))
    req(np.isfinite(e) and e<=tol,msg+" residual "+str(e))
    return e
def checked_folder(folder,digest):
    req(sha(folder/"receipt.json")==digest,"Receipt "+str(folder))
    r=j(folder/"receipt.json")
    for n,h in r["output_sha256"].items():req(sha(folder/n)==h,"Output identity "+n)
    return r
def hard(r):
    return bool(r["status"]=="CONVERGED" and r["min_v_pu"]>=.95-1e-6 and r["max_v_pu"]<=1.05+1e-6 and r["lv_min_pu"]>=.95-1e-6 and r["lv_max_pu"]<=1.05+1e-6 and r["max_trafo_pct"]<=100+1e-4 and r["max_line_pct"]<=100+1e-4)
def headroom(r):
    return bool(r["status"]=="CONVERGED" and r["lv_min_pu"]>=.951 and r["lv_max_pu"]<=1.049 and r["max_trafo_pct"]<=99 and r["max_line_pct"]<=99)
def main():
    pipeline=pub.gate();prefix="course_project/results/cr05c1_pipeline_"+pipeline+"/"
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    out=COURSE/"results"/("cr05c1_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    base=COURSE/"results/cr05b_pipeline_3171775693"
    receipt=checked_folder(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e")
    req(sha(base/"publication_manifest.json")=="7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6","Publication identity")
    req(receipt["annual_policy_rows"]==473040 and receipt["independent_annual_trajectories"]==27,"Causal source scope")
    for path,digest in receipt["source_pins"].items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==digest,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Source "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    folders={s:COURSE/"results"/(s+"_pipeline_"+n) for s,n in (("cr03a","3165454978"),("cr03b","3165663178"),("cr04b2","3166358024"),("cr04c1","3168097395"),("cr04c2","3168151795"),("cr04d","3168216553"),("cr04e1","3168376406"))}
    for st,folder in folders.items():checked_folder(folder,plan["source_receipts"][st])
    delta=COURSE/"results/cr04e3c_pipeline_3169935208"
    checked_folder(delta,"adc3753ef4f3b8489a7fa08193e928e2a27b5a7aa93027256f63d2698438fe55")
    delta_rows=pd.read_csv(delta/"delta_points.csv",parse_dates=["timestamp_lst"])
    indexpath=COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json"
    # Exact digest from the successful CR04E3A execution receipt, not a normalized checkout.
    expected_index_sha = "2104fe1e99ed8e864f0b088b7d30ad6f2cd78b2e480b1b77fa348f429a7356e7"
    actual_index_sha = sha(indexpath)
    req(actual_index_sha == expected_index_sha, "Mapped events identity: expected "+expected_index_sha+" actual "+actual_index_sha)
    events=j(indexpath)["cases"];req(sum(len(x["hours"]) for x in events.values())==505,"Mapped events scope")
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json");groups=hist["groups"]
    req(mapping==hist["mapping"],"House mapping")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(profiles.index) and pv.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Input clock")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_92395_star_mst import make_territory
    from run_epm_validation import build_net
    import pandapower as pp
    territories={x["id"]:x for x in cfg["territories"]}
    tables=[]
    for st in ("cr03a","cr03b"):
        x=pd.read_csv(folders[st]/"annual_summary.csv");x["archive_root"]=str(folders[st]);tables.append(x)
    prior=pd.concat(tables,ignore_index=True);req(len(prior)==44 and prior.case.is_unique,"Reference scope")
    summary=pd.read_csv(base/"annual_summary.csv")
    req(len(summary)==54 and not summary.duplicated(["cohort","reserve_pct","policy"]).any(),"Causal summary")
    qualified_audit=pd.read_csv(folders["cr04d"]/"qualified_bess_audit.csv")
    req(len(qualified_audit)==20 and qualified_audit.infeasible_hours.eq(0).all(),"Reference audit")
    frames={};audits=[];contexts={}
    # Audit every unique cohort BEFORE starting any new AC calculations.
    for item in plan["cases"]:
        c=item["cohort"];a,t=c.split("_");a0="A0" if a=="SHARED" else a
        if c in frames:continue
        ids=groups[a0][t];trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        d=trace.sum(axis=1);h=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        av=pv*h.panels*.435
        req(len(ids)==territories[t][a0] and abs(float(d.sum())-1898*len(ids))<.1,"Cohort membership")
        contexts[c]=(ids,trace,d,h,av)
        with zipfile.ZipFile(base/(c+".zip")) as z:
            req(z.testzip() is None,"Causal ZIP CRC")
            cm=json.loads(z.read("case_manifest.json"))
            req(cm["cohort"]==c and set(z.namelist())=={"case_manifest.json",*cm["member_sha256"]} and len(cm["member_sha256"])==6,"Causal ZIP scope")
            frames[c]={}
            for r in (20,40,60):
                for pol in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
                    name=f"R{r}_{pol}.csv";raw=z.read(name)
                    s=summary[(summary.cohort==c)&(summary.reserve_pct==r)&(summary.policy==pol)].iloc[0]
                    req(pub.sha(raw)==cm["member_sha256"][name]==s.hourly_sha256 and name==s.hourly_member,"Causal inner hash")
                    f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
                    req(f.index.equals(d.index) and len(f)==8760 and np.isfinite(f.select_dtypes(include=[np.number]).to_numpy()).all(),"Causal hourly clock/finite")
                    req(int(s.modules)==h.modules and int(s.kva)==h.kva and int(s.households)==len(ids),"Causal hardware")
                    def ar(k):return f[k].to_numpy(float)
                    start=ar("soc_start_kwh");end=ar("soc_end_kwh");dv=d.to_numpy(float);g=av.to_numpy(float);eta=.95;eb=np.sqrt(.95)
                    direct=np.minimum(g,np.minimum(dv,h.kva)/eta);charge=np.minimum(np.minimum(np.maximum(0,g-direct),h.port),np.maximum(0,h.maximum-start)/eb)
                    withdrawal=np.minimum(np.minimum(h.port,np.maximum(0,start-h.reserve(r/100))),np.maximum(0,np.minimum(dv,h.kva)-direct*eta)/(eta*eb))
                    local=direct*eta+withdrawal*eb*eta
                    ex=np.minimum(np.maximum(0,g-direct-charge)*eta,np.maximum(0,h.kva-local)) if pol=="SURPLUS_EXPORT" else np.zeros(8760)
                    residual=max(close(start,np.roll(end,1),"Cyclic continuity"),close(ar("demand_kw"),dv,"Demand"),close(ar("pv_dc_available_kw"),g,"PV"),close(ar("direct_pv_ac_kw"),direct*eta,"Direct PV"),
                      close(ar("battery_charge_dc_kw"),charge,"Causal charge"),close(ar("battery_store_withdrawal_kw"),withdrawal,"Causal withdrawal"),close(ar("battery_discharge_dc_kw"),withdrawal*eb,"Discharge DC"),
                      close(end,start+charge*eb-withdrawal,"SOC"),close(ar("local_supply_kw"),local,"Local supply"),close(ar("inverter_ac_kw"),local+ex,"Inverter"),
                      close(ar("grid_export_kw"),ex,"Export"),close(ar("grid_import_kw"),np.maximum(0,dv-local),"Import"),close(ar("curtailed_pv_dc_kw"),np.maximum(0,g-direct-charge-ex/eta),"Curtailment"),
                      close(ar("active_floor_kwh"),h.reserve(r/100),"Reserve"),close(ar("unserved_kw"),0,"ENS"))
                    req(end.min()>=h.reserve(r/100)-1e-8 and end.max()<=h.maximum+1e-8 and f.grid_available.all(),"SOC/mode")
                    req(f.export_enabled.eq(pol=="SURPLUS_EXPORT").all(),"Export mode")
                    for col,key in (("grid_import_kw","imports_kwh"),("grid_export_kw","exports_kwh"),("curtailed_pv_dc_kw","pv_spill_dc_kwh"),("battery_store_withdrawal_kw","store_withdrawal_kwh")):
                        close(f[col].sum(),s[key],"Summary "+key,1e-6)
                    for pf,suffix in ((.98,"98"),(.95,"95")):
                        q=dv*np.sqrt(1/pf**2-1);ap=np.hypot(ar("grid_import_kw")-ar("grid_export_kw"),q)
                        close(ar("pcc_kva_proxy_"+suffix),ap,"PCC proxy")
                        req(int((ap>h.kva+1e-8).sum())==int(s["proxy_violation_hours_"+suffix]),"Scalar classification")
                    frames[c][(r,pol)]=f
                    audits.append(dict(cohort=c,reserve_pct=r,policy=pol,hours=len(f),max_independent_residual=residual,member_sha256=pub.sha(raw)))
            for r in (20,40,60):
                x=frames[c][(r,"SURPLUS_EXPORT")];y=frames[c][(r,"MATCHED_ZERO_EXPORT")]
                close(x.soc_end_kwh,y.soc_end_kwh,"Matched SOC");close(x.grid_import_kw,y.grid_import_kw,"Matched imports")
    req(len(frames)==9 and len(audits)==54 and sum(x["hours"] for x in audits)==473040,"Full causal audit")
    pd.DataFrame(audits).to_csv(out/"causal_audit.csv",index=False)
    print("CR05C1_CAUSAL_AUDIT_PASS "+str(len(audits)),flush=True)
    summaries=[];names=[];total_new=total_prior=total_matched=total_rows=0
    for item in plan["cases"]:
        c=item["cohort"];geo=item["geometry"];a,t=c.split("_");a0="A0" if a=="SHARED" else a;ids,trace,d,h,av=contexts[c]
        s=next(prior[prior.case.eq(item["source_case"])].itertuples(index=False))
        req(s.cohort==c and s.house_ids==";".join(ids),"Reference membership")
        corrected=item["stage"] in ("cr04c1","cr04c2")
        cm,raw,energy=read_zip(folders[item["stage"]]/item["archive"],corrected)
        req(cm["case"]==item["source_case"],"Reference manifest")
        if corrected:
            req(cm["original_schedule_sha256"]==s.hourly_sha256,"Reference origin")
            old=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        else:
            req(cm["source_energy_sha256"]==s.hourly_sha256 and cm["geometry"]==geo,"Reference origin")
            old=read_energy(s)
        audit_energy(old,trace,pv,h.panels,h.modules,h.kva,h.port)
        qualified=read_ac(raw,old,trace,c,geo)
        qr=qualified_audit[(qualified_audit.cohort==c)&(qualified_audit.geometry==geo)]
        req(len(qr)==2 and qr.ac_member_sha256.eq(pub.sha(raw)).all(),"Reference archive identity")
        with zipfile.ZipFile(folders["cr04e1"]/(c+"_"+geo+"_sensitivity.zip")) as z:
            cm=json.loads(z.read("case_manifest.json"));raw=z.read("sample_points.csv")
            req(pub.sha(raw)==cm["sample_points_sha256"] and cm["cohort"]==c and cm["geometry"]==geo,"Historical sample identity")
            histp=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
        req(len(histp)==1152 and histp.timestamp_lst.nunique()==64,"Historical sample scope")
        with zipfile.ZipFile(folders["cr04d"]/(c+"_"+geo+"_B0.zip")) as z:
            cm=json.loads(z.read("case_manifest.json"));raw=z.read("ac_hourly.csv")
            req(pub.sha(raw)==cm["member_sha256"]["ac_hourly.csv"],"PV only AC identity")
            b0=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
        req(len(b0)==17520 and not b0.duplicated(["timestamp_lst","policy"]).any(),"PV only scope")
        # Same union of clocks for all reserve levels, policies and conditions.
        reasons={}
        def add(i,why):reasons.setdefault(int(i),set()).add(why)
        for ts in histp.timestamp_lst.unique():add(d.index.get_loc(ts),"HISTORICAL_64")
        for i in events.get(c+"_"+geo,{}).get("hours",[]):add(i,"ORIGINAL_SEVERE_MAPPED_FAILURE")
        for ts in b0.loc[~b0.all_lv_feasible.astype(bool),"timestamp_lst"].unique():add(d.index.get_loc(ts),"REFERENCE_PV_ONLY_FAILURE")
        for (r,pol),f in frames[c].items():
            for suf in ("98","95"):
                for i in np.flatnonzero(f["pcc_kva_proxy_"+suf].to_numpy()>h.kva+1e-8):add(i,"CAUSAL_SCALAR_EXCURSION")
                for ts in f["pcc_kva_proxy_"+suf].nlargest(4).index:add(d.index.get_loc(ts),"CAUSAL_PCC_EXTREME")
            for col in ("inverter_ac_kw","grid_import_kw","grid_export_kw","battery_store_withdrawal_kw"):
                if f[col].max()>1e-10:
                    for ts in f[col].nlargest(2).index:add(d.index.get_loc(ts),"CAUSAL_"+col)
        req(64<=len(reasons)<=600 and all(0<=i<8760 for i in reasons),"Bounded sample clock scope")
        rows=[]
        for label,pf,length in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
            terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,a0,t,ids,length)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==h.kva,"Electrical identity")
            cache={}
            def put(rec,origin):
                ts=pd.Timestamp(rec["timestamp_lst"]);i=d.index.get_loc(ts)
                if i not in reasons:return
                req(abs(float(rec["gross_demand_kw"])-d.iloc[i])<1e-8 and abs(float(rec["pv_dc_available_kw"])-av.iloc[i])<1e-8 and float(rec["load_pf"])==pf and float(rec["q_selected_kvar"])==0.,"Reuse operating input")
                cache.setdefault(i,[]).append((float(rec["scheduled_inverter_kw"]),rec,origin))
            if label=="REFERENCE":
                for f in qualified.values():
                    for i in reasons:
                        rec=f.iloc[i].to_dict();rec["timestamp_lst"]=str(d.index[i]);put(rec,"REFERENCE_BESS")
                for rec in b0[b0.timestamp_lst.isin(d.index[list(reasons)])].to_dict("records"):put(rec,"REFERENCE_PV_ONLY")
            else:
                for rec in histp[(histp.pf==pf)&(histp.length_factor==length)].to_dict("records"):put(rec,"SEVERE_SAMPLE")
                for rec in delta_rows[(delta_rows.cohort==c)&(delta_rows.geometry==geo)&(delta_rows.condition==label)].to_dict("records"):put(rec,"SEVERE_CORRECTED_DELTA")
            for i in sorted(reasons):
                ts=d.index[i]
                for (r,pol),f in frames[c].items():
                    x=f.iloc[i];power=max(0.,float(x.inverter_ac_kw));rec=None
                    for oldpower,oldrec,origin0 in cache.get(i,[]):
                        if abs(power-oldpower)<=1e-10:
                            rec=oldrec.copy();origin=origin0;break
                    if rec is None:
                        rec=v.solve_ac_hour(net,meta,terr,ts,trace.iloc[i],pf,power,h.kva,float(x.pv_dc_available_kw),0.,9,"pvbess",pp)
                        origin="NEW_AC";total_new+=1
                        if rec["status"]=="CONVERGED":
                            pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                            qcc=float(net.res_ext_grid.q_mvar.sum())*1000/3
                            residual=pcc-float(d.iloc[i])+power-float(rec["loss_kw"])
                            lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                            req(abs(residual)<.002 and np.isfinite(lv).all() and rec["q_selected_kvar"]==0.,"AC balance/Q")
                            rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()))
                        rec.update(timestamp_lst=str(ts),scheduled_inverter_kw=power,pv_dc_available_kw=float(x.pv_dc_available_kw))
                        cache.setdefault(i,[]).append((power,rec.copy(),"MATCHED_NEW"))
                    elif origin=="MATCHED_NEW":total_matched+=1
                    else:total_prior+=1
                    rec.update(timestamp_lst=str(ts),hour_index=i,cohort=c,geometry=geo,modules=h.modules,reserve_pct=r,policy=pol,condition=label,pf=pf,length_factor=length,
                        point_origin=origin,selection_reason=";".join(sorted(reasons[i])),scheduled_inverter_kw=power,scheduled_import_kw=float(x.grid_import_kw),scheduled_export_kw=float(x.grid_export_kw),
                        battery_soc_usable_kwh=float(x.soc_end_kwh),pv_dc_available_kw=float(x.pv_dc_available_kw),all_lv_feasible=hard(rec),headroom_pass=headroom(rec))
                    rows.append(rec)
        f=pd.DataFrame(rows);req(len(f)==12*len(reasons) and not f.duplicated(["hour_index","condition","reserve_pct","policy"]).any(),"Sample scope")
        total_rows+=len(f)
        for (label,r,pol),g in f.groupby(["condition","reserve_pct","policy"]):
            good=g[g.status.eq("CONVERGED")];bad=g[~g.all_lv_feasible]
            def stat(k,fn):return float(fn(good[k])) if len(good) else None
            summaries.append(dict(cohort=c,geometry=geo,modules=h.modules,condition=label,reserve_pct=int(r),policy=pol,points=len(g),converged=len(good),failed_points=len(bad),
                night_failed_points=int((bad.pv_dc_available_kw<=1e-9).sum()),headroom_failed_points=int((~g.headroom_pass).sum()),
                min_lv_v=stat("lv_min_pu",min),peak_trafo_pct=stat("max_trafo_pct",max),peak_line_pct=stat("max_line_pct",max),
                new_AC=int(g.point_origin.eq("NEW_AC").sum()),matched_reuse=int(g.point_origin.eq("MATCHED_NEW").sum()),prior_reuse=int((~g.point_origin.isin(["NEW_AC","MATCHED_NEW"])).sum())))
        name=c+"_"+geo+".zip";names.append(name);raw=f.to_csv(index=False).encode("utf-8")
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("sample_points.csv",raw);z.writestr("case_manifest.json",pub.canonical(dict(cohort=c,geometry=geo,clock_count=len(reasons),sample_sha256=pub.sha(raw))))
        pd.DataFrame(summaries).to_csv(out/"sample_summary.csv",index=False)
        print("CR05C1_CASE "+c+" "+geo+" "+str(len(reasons))+" clocks",flush=True)
    req(len(summaries)==120 and len(names)==10 and total_rows==total_new+total_prior+total_matched,"Campaign coverage")
    names=["causal_audit.csv","sample_summary.csv",*names]
    rec=dict(status="CR05C1_CAUSAL_AC_SCREEN_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],causal_hours_audited=473040,causal_members_audited=54,
        geometry_cases=10,summary_rows=120,sample_policy_rows=total_rows,new_AC=total_new,prior_AC_reuse=total_prior,matched_new_reuse=total_matched,new_LP=0,full_year_AC_runs=0,
        source_receipt_sha256=sha(base/"receipt.json"),output_sha256={n:sha(out/n) for n in names},
        limitation="Matched deterministic AC screening only. No annual causal AC feasibility claim, no new hardware or dispatch changes. Severe original full binary still unavailable; all 505 mapped failed clocks included, MST full failed-clock index not available.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05c1_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR05C1_PASS "+json.dumps(rec,allow_nan=False),flush=True)
if __name__=="__main__":main()
