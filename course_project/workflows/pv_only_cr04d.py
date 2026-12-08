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
from publish_cr04d import producer_folder
def read_zip(path,corrected=False):
    with zipfile.ZipFile(path) as z:
        req(z.testzip() is None,"ZIP CRC "+path.name)
        cm=json.loads(z.read("case_manifest.json"))
        if corrected:
            req(set(z.namelist())=={"case_manifest.json",*cm["member_sha256"]},"Corrected member set")
            for n,digest in cm["member_sha256"].items():req(sha(z.read(n))==digest,"Corrected member hash")
            return cm,z.read("corrected_ac.csv"),z.read("corrected_energy.csv")
        req(set(z.namelist())=={"case_manifest.json","ac_hourly.csv"},"Annual member set")
        raw=z.read("ac_hourly.csv");req(sha(raw)==cm["ac_hourly_sha256"],"Annual member hash")
        return cm,raw,None
def read_energy(s):
    with zipfile.ZipFile(Path(s.archive_root)/(s.cohort+".zip")) as z:raw=z.read(s.hourly_member)
    req(sha(raw)==s.hourly_sha256,"Original energy hash")
    return pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
def read_ac(raw,t,trace,cohort,geometry):
    f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
    req(len(f)==17520 and not f.duplicated(["timestamp_lst","policy"]).any(),"Prior AC scope")
    result={}
    for pol,x in (("SURPLUS_EXPORT",t),("MATCHED_ZERO_EXPORT",comparator(t))):
        gg=f[f.policy.eq(pol)].set_index("timestamp_lst")
        req(gg.index.equals(trace.index) and gg.cohort.eq(cohort).all() and gg.geometry.eq(geometry).all(),"Prior AC identity")
        req(gg.status.eq("CONVERGED").all() and (gg.q_selected_kvar==0).all() and (gg.load_pf==.98).all(),"Prior point scope")
        for c1,c2 in (("gross_demand_kw",x.demand_kw),("scheduled_inverter_kw",x.inverter_ac_kw),("scheduled_import_kw",x.grid_import_kw),("scheduled_export_kw",x.grid_export_kw),("battery_soc_usable_kwh",x.battery_soc_usable_kwh)):
            req(np.allclose(gg[c1],c2,rtol=0,atol=1e-8),"Prior AC energy parity "+cohort+" "+c1)
        req(np.allclose(gg.pcc_signed_kw-gg.gross_demand_kw+gg.scheduled_inverter_kw-gg.loss_kw,gg.balance_residual_kw,rtol=0,atol=1e-6) and gg.balance_residual_kw.abs().max()<.002,"Prior AC balance")
        ok=(gg.min_v_pu>=.95-1e-6)&(gg.max_v_pu<=1.05+1e-6)&(gg.lv_min_pu>=.95-1e-6)&(gg.lv_max_pu<=1.05+1e-6)&(gg.max_trafo_pct<=100+1e-4)&(gg.max_line_pct<=100+1e-4)
        req((ok==gg.all_lv_feasible).all(),"Prior AC classification")
        result[pol]=gg
    return result
def audit_energy(t,trace,pv,panels,modules,kva,port):
    req(t.index.equals(trace.index) and len(t)==8760 and np.isfinite(t.to_numpy(float)).all(),"Energy clock")
    d=trace.sum(axis=1);eta=.95;eb=np.sqrt(.95)
    def close(a,b,msg):req(np.allclose(a,b,rtol=0,atol=1e-5),msg)
    close(t.demand_kw,d,"Demand")
    close(t.pv_dc_available_kw,pv*panels*.435,"PV")
    close(t.inverter_ac_kw+t.grid_import_kw-t.grid_export_kw,t.demand_kw,"AC energy")
    close(t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw,t.inverter_ac_kw/eta,"DC energy")
    close(t.pv_dc_available_kw-t.pv_dc_generated_kw,t.curtailed_pv_dc_kw,"Spill")
    close(t.unserved_kw,0,"ENS")
    e=t.battery_soc_usable_kwh.to_numpy(float)
    close(e-np.roll(e,1),eb*t.battery_charge_dc_kw-t.battery_discharge_dc_kw/eb,"Cyclic SOC")
    req(e.min()>=.229*modules-1e-5 and e.max()<=4.325*modules+1e-5,"SOC window")
    req(t.battery_charge_dc_kw.max()<=port+1e-5 and t.battery_discharge_dc_kw.max()<=port*eb+1e-5 and t.inverter_ac_kw.max()<=kva+1e-5,"Device cap")
    for x,y in (("grid_import_kw","grid_export_kw"),("battery_discharge_dc_kw","grid_export_kw"),("battery_discharge_dc_kw","battery_charge_dc_kw")):close(t[x]*t[y],0,"Disjoint flows")
def requested_b0(d,pv,panels,kva):
    av=pv.to_numpy(float)*panels*.435;demand=d.to_numpy(float);q=demand*np.sqrt(1/.98**2-1)
    bound=np.sqrt(np.maximum(0,kva*kva-q*q));direct=np.minimum(demand,np.minimum(av*.95,kva))
    imp=demand-direct;ex=np.minimum(np.maximum(np.minimum(av*.95,kva)-demand,0),bound);gen=(direct+ex)/.95
    t=pd.DataFrame({"demand_kw":demand,"pv_dc_generated_kw":gen,"pv_dc_available_kw":av,"battery_charge_dc_kw":0.,"battery_discharge_dc_kw":0.,"inverter_ac_kw":direct+ex,"battery_soc_usable_kwh":0.,"grid_import_kw":imp,"grid_export_kw":ex,"unserved_kw":0.,"curtailed_pv_dc_kw":np.maximum(av-gen,0),"pcc_q_kvar_proxy":q,"pcc_p_kw":imp-ex,"pcc_kva_proxy":np.hypot(imp-ex,q)},index=d.index)
    t.index.name="timestamp_lst"
    return t
def summarize(f,t,kva):
    good=f[f.status.eq("CONVERGED")];bad=f[~f.all_lv_feasible.astype(bool)]
    def val(c,fn):return float(fn(pd.to_numeric(good[c]))) if len(good) else None
    return {"hours":len(f),"converged":len(good),"infeasible_hours":len(bad),"night_infeasible_hours":int((bad.pv_dc_available_kw<=1e-9).sum()),"min_lv_v":val("lv_min_pu",min),"max_lv_v":val("lv_max_pu",max),"peak_trafo_pct":val("max_trafo_pct",max),"peak_line_pct":val("max_line_pct",max),"converged_ac_import_kwh":val("ac_import_kw",sum),"converged_ac_export_kwh":val("ac_export_kw",sum),"converged_loss_kwh":val("loss_kw",sum),"scalar_violation_hours":int((t.pcc_kva_proxy>kva+1e-8).sum()),"demand_kwh":float(t.demand_kw.sum()),"energy_import_kwh":float(t.grid_import_kw.sum()),"energy_export_kwh":float(t.grid_export_kw.sum()),"energy_ss_pct":float(100*(1-t.grid_import_kw.sum()/t.demand_kw.sum())),"pv_spill_dc_kwh":float(t.curtailed_pv_dc_kw.sum()),"battery_discharge_kwh":float(t.battery_discharge_dc_kw.sum())}
def main():
    plan=j(COURSE/"config/CR04D_PLAN.json")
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
    folders={s:COURSE/"results"/(s+"_pipeline_"+n) for s,n in (("cr04a","3165694939"),("cr04b1","3165724022"),("cr04b2","3166358024"),("cr04c1","3168097395"),("cr04c2","3168151795"))}
    for st,folder in folders.items():
        req(sha((folder/"receipt.json").read_bytes())==plan["source_receipts"][st],"Prior receipt "+st)
        for name,digest in j(folder/"receipt.json")["output_sha256"].items():req(sha((folder/name).read_bytes())==digest,"Prior file "+name)
    sample=pd.read_csv(folders["cr04a"]/"sample_points.csv",parse_dates=["timestamp_lst"])
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(profiles.index),"Solar clock")
    devices={x["operating_kva"]:x for x in j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")["candidates"]}
    req(len(plan["cases"])==10 and len({(x["cohort"],x["geometry"]) for x in plan["cases"]})==10,"Plan scope")
    out=producer_folder(os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    summaries=[];audits=[];archives=[];physical=prior_reuse=matched_reuse=0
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
        caches=[("QUALIFIED_BESS",qualified)]
        if corrected:
            cm0,raw0,_=read_zip(folders["cr04b1"]/(s.case+"_mapped.zip"))
            req(cm0["source_energy_sha256"]==s.hourly_sha256 and cm["original_ac_sha256"]==sha(raw0),"Original AC identity")
            caches.append(("ORIGINAL_BESS",read_ac(raw0,t0,trace,cohort,geo)))
        for pol,f in qualified.items():
            tx=tb if pol=="SURPLUS_EXPORT" else comparator(tb)
            r=summarize(f,tx,kva)
            req(r["infeasible_hours"]==0 and r["converged"]==8760,"Qualified BESS annual feasibility")
            audits.append({"cohort":cohort,"geometry":geo,"policy":pol,"modules":modules,"source_stage":item["stage"],"source_archive":item["archive"],"ac_member_sha256":sha(raw),**r})
        t=requested_b0(demand,pv,panels,kva)
        check,diag=pv_only(demand,pv,panels,kva)
        b0=summary[summary.case.eq(cohort+"_B0")].iloc[0]
        req(abs(diag["requested_import_kwh"]-t.grid_import_kw.sum())<1e-6 and int(diag["requested_proxy_violation_hours"])==int(b0.requested_proxy_violation_hours),"PV-only historical parity")
        req((check is None)==(b0.status=="INFEASIBLE_ENERGY_SCREEN"),"B0 classification")
        if check is not None:
            b0old=read_energy(next(summary[summary.case.eq(cohort+"_B0")].itertuples(index=False)))
            req(np.allclose(b0old[t.columns],t,rtol=0,atol=1e-8),"B0 archive parity")
        audit_energy(t,trace,pv,panels,0,kva,0.)
        terr=make_territory(houses,trafos,Territory,geo,1.) if a=="SHARED" else v.new_territory(SNAP,a0,territory,ids,1.)
        net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==kva,"Electrical identity")
        sp=sample[(sample.case==cohort+"_B0")&(sample.geometry==geo)]
        sample_lookup={(x["timestamp_lst"],x["policy"]):x for x in sp.to_dict("records")}
        frames={"SURPLUS_EXPORT":t,"MATCHED_ZERO_EXPORT":comparator(t)}
        rows=[]
        for i,ts in enumerate(t.index):
            base=None
            for pol,x in frames.items():
                e=x.iloc[i];power=max(0.,float(e.inverter_ac_kw));rec=None
                if base is not None and abs(power-base["scheduled_inverter_kw"])<=1e-10:
                    rec=base.copy();origin="MATCHED_POLICY";matched_reuse+=1
                else:
                    # Reuse prior same-time, same-geometry, same-Q operating point regardless of policy.
                    for label,cache in caches:
                        for prevpol,prev in cache.items():
                            rr=prev.iloc[i]
                            if abs(power-float(rr.scheduled_inverter_kw))<=1e-10:
                                rec=rr.to_dict();origin=label;break
                        if rec is not None:break
                    if rec is None:
                        rr=sample_lookup.get((ts,pol))
                        if rr is not None and abs(power-float(rr["scheduled_inverter_kw"]))<=1e-10:
                            req(abs(float(rr["gross_demand_kw"])-demand.iloc[i])<1e-8 and rr["load_pf"]==.98 and rr["q_selected_kvar"]==0,"Sample point parity")
                            rec=rr.copy();origin="B0_SAMPLE"
                    if rec is not None:prior_reuse+=1
                    else:
                        rec=v.solve_ac_hour(net,meta,terr,ts,trace.iloc[i],.98,power,kva,float(e.pv_dc_available_kw),0.,9,"pvbess",pp);physical+=1;origin="NEW_AC"
                        if rec["status"]=="CONVERGED":
                            pcc=float(net.res_ext_grid.p_mw.sum())*1000./3.;qcc=float(net.res_ext_grid.q_mvar.sum())*1000./3.
                            residual=pcc-float(demand.iloc[i])+power-float(rec["loss_kw"])
                            req(abs(residual)<.002,"AC balance")
                            lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                            req(np.isfinite(lv).all(),"LV voltage")
                            rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_lv_feasible=bool(rec["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6))
                        else:rec.update(all_lv_feasible=False)
                rec.update(timestamp_lst=str(ts),case=cohort+"_B0",cohort=cohort,geometry=geo,policy=pol,point_origin=origin,selection_reason="PV_ONLY_REQUESTED",scheduled_inverter_kw=power,scheduled_import_kw=float(e.grid_import_kw),scheduled_export_kw=float(e.grid_export_kw),pv_dc_available_kw=float(e.pv_dc_available_kw),battery_soc_usable_kwh=0.)
                rec.pop("reused_physical_point",None)
                if pol=="SURPLUS_EXPORT":base=rec.copy()
                rows.append(rec)
            if (i+1)%2000==0:print("CR04D_PROGRESS "+cohort+" "+geo+" "+str(i+1),flush=True)
        f=pd.DataFrame(rows);req(len(f)==17520 and not f.duplicated(["timestamp_lst","policy"]).any(),"PV-only annual coverage")
        case_summary=[]
        for pol,x in frames.items():
            ff=f[f.policy.eq(pol)]
            r=summarize(ff,x,kva)
            row={"cohort":cohort,"geometry":geo,"policy":pol,"modules":0,"scalar_status":b0.status,**r,"new_AC":int(ff.point_origin.eq("NEW_AC").sum()),"matched_reuse":int(ff.point_origin.eq("MATCHED_POLICY").sum()),"prior_reuse":int(ff.point_origin.isin(["QUALIFIED_BESS","ORIGINAL_BESS","B0_SAMPLE"]).sum())}
            summaries.append(row);case_summary.append(row)
        name=cohort+"_"+geo+"_B0.zip";archives.append(name)
        members={"requested_energy.csv":t.to_csv(index=True).encode(),"ac_hourly.csv":f.to_csv(index=False).encode()}
        members["case_manifest.json"]=(json.dumps({"cohort":cohort,"geometry":geo,"summaries":case_summary,"member_sha256":{n:sha(b) for n,b in members.items()}},indent=2,allow_nan=False)+"\n").encode()
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n,b in members.items():z.writestr(n,b)
        pd.DataFrame(summaries).to_csv(out/"pv_only_summary.csv",index=False);pd.DataFrame(audits).to_csv(out/"qualified_bess_audit.csv",index=False)
        print("CR04D_CASE "+json.dumps(case_summary,allow_nan=False),flush=True)
    req(len(summaries)==len(audits)==20 and physical+prior_reuse+matched_reuse==175200,"Campaign scope")
    receipt={"status":"CR04D_PV_ONLY_COMPARISON_COMPLETE","geometry_cases":10,"annual_policy_rows":175200,"qualified_bess_rows_audited":175200,"new_AC":physical,"prior_AC_reuse":prior_reuse,"matched_policy_reuse":matched_reuse,"new_LP":0,"source_files":41,"output_sha256":{n:sha((out/n).read_bytes()) for n in ["pv_only_summary.csv","qualified_bess_audit.csv"]+archives},"limitation":plan["limitations"]}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR04D_PASS "+json.dumps(receipt),flush=True)
if __name__=="__main__":main()
