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
import publish_cr04e3a as pub
def main():
    pipeline=pub.gate()
    plan=j(COURSE/"config/CR04E2_PLAN.json")
    events=j(COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json")
    req(events["pf"]==.95 and events["length_factor"]==1.6 and len(events["cases"])==6,"Event scope")
    out=COURSE/"results"/("cr04e3a_job_"+pipeline)
    out.mkdir(parents=True,exist_ok=False)
    pub.validate_members("course_project/results/cr04e3a_pipeline_"+pipeline+"/",{n:b"" for n in pub.NAMES},pipeline,relative=True)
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
    records=[];samples=[];summaries=[];physical=0
    for item in plan["cases"]:
        cohort=item["cohort"];geo=item["geometry"];key=cohort+"_"+geo
        if key not in events["cases"]:continue
        e=events["cases"][key];hours=e["hours"];anchor=e["anchors"]
        req(len(hours)==anchor["count"] and hours==sorted(set(hours)) and all(0<=i<8760 for i in hours),"Failed clock identity")
        a,territory=cohort.split("_")
        s=next(eligible[eligible.case.eq(item["source_case"])].itertuples(index=False))
        ids=groups[a][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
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
        port=min(2.24*modules,float(devices[kva]["battery_continuous_kw"]))
        audit_energy(t,trace,pv,panels,modules,kva,port)
        qualified=read_ac(raw,t,trace,cohort,geo)
        req(all(f.all_lv_feasible.all() for f in qualified.values()),"Reference qualification")
        terr=v.new_territory(SNAP,a,territory,ids,1.6)
        net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==kva,"Electrical identity")
        bases=[];case_results=[]
        for i in hours:
            ts=t.index[i];x=t.iloc[i];loads=trace.iloc[i];d=float(loads.sum())
            req(float(x.pv_dc_available_kw)<=1e-9 and abs(float(x.grid_export_kw))<=1e-8,"Night-only scope")
            original=max(0.,float(x.inverter_ac_kw));cap=min(kva,d,port*np.sqrt(.95)*.95)
            req(original<=cap+1e-6 and cap>=0,"Physical active power envelope")
            cache={}
            def evaluate(p):
                nonlocal physical
                p=float(p)
                if p in cache:return cache[p]
                r=v.solve_ac_hour(net,meta,terr,ts,loads,.95,p,kva,0.,0.,9,"pvbess",pp)
                physical+=1
                ok=False
                lvmin=lvmax=None
                if r["status"]=="CONVERGED":
                    lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                    req(np.isfinite(lv).all(),"LV voltage")
                    lvmin=float(lv.min());lvmax=float(lv.max())
                    pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                    req(abs(pcc-d+p-float(r["loss_kw"]))<.002,"AC balance")
                    ok=bool(r["min_v_pu"]>=.95-1e-6 and r["max_v_pu"]<=1.05+1e-6 and lvmin>=.95-1e-6 and lvmax<=1.05+1e-6 and r["max_trafo_pct"]<=100+1e-4 and r["max_line_pct"]<=100+1e-4)
                row={"cohort":cohort,"timestamp_lst":ts,"p_kw":p,"status":r["status"],"feasible":ok,"lv_min_pu":lvmin,"lv_max_pu":lvmax,"max_trafo_pct":r["max_trafo_pct"],"max_line_pct":r["max_line_pct"],"loss_kw":r["loss_kw"]}
                cache[p]=row;samples.append(row);return row
            base=evaluate(original)
            req(base["status"]=="CONVERGED" and not base["feasible"],"Original failed-clock witness")
            low=base["lv_min_pu"]<.95-1e-6;over=base["max_trafo_pct"]>100+1e-4
            req(low or over,"Original binding criterion")
            bases.append({**base,"d":d,"voltage_only":int(low and not over),"trafo_only":int(over and not low),"both":int(low and over)})
            for p in np.linspace(0,cap,17):evaluate(float(p))
            grid=sorted(cache)
            feasible=[k for k,p in enumerate(grid) if cache[p]["feasible"]]
            bands=[]
            for k in feasible:
                if not bands or k!=bands[-1][-1]+1:bands.append([k])
                else:bands[-1].append(k)
            lo=hi=withdrawal=shortfall=None
            before=float(t.battery_soc_usable_kwh.iloc[(i-1)%8760]);floor=.229*modules
            if len(bands)==1:
                b=bands[0];lo=grid[b[0]];hi=grid[b[-1]]
                # Refine the lower sampled edge, retaining only an evaluated feasible endpoint.
                if b[0]>0:
                    left=grid[b[0]-1];right=lo
                    for _ in range(6):
                        mid=(left+right)/2
                        if evaluate(mid)["feasible"]:right=mid
                        else:left=mid
                    lo=right
                withdrawal=lo/(.95*np.sqrt(.95))
                shortfall=max(0.,withdrawal-max(0.,before-floor))
            status="SAMPLED_BAND_AVAILABLE" if len(bands)==1 else "MULTIPLE_SAMPLED_BANDS" if bands else "NO_FEASIBLE_SAMPLE"
            row={"cohort":cohort,"geometry":geo,"timestamp_lst":ts,"hour_index":i,"modules":modules,"status":status,"original_p_kw":original,"night_power_cap_kw":cap,"candidate_min_p_kw":lo,"candidate_max_p_kw":hi,"soc_before_kwh":before,"physical_floor_usable_kwh":floor,"required_store_withdrawal_kwh":withdrawal,"original_soc_shortfall_kwh":shortfall,"sample_count":len(cache)}
            records.append(row);case_results.append(row)
        f=pd.DataFrame(bases)
        checks={"count":len(f),"min_lv_v":f.lv_min_pu.min(),"max_trafo_pct":f.max_trafo_pct.max(),"sum_p":f.p_kw.sum(),"sum_d":f.d.sum(),"sum_loss":f.loss_kw.sum(),"voltage_only":f.voltage_only.sum(),"trafo_only":f.trafo_only.sum(),"both":f.both.sum()}
        for k,x in checks.items():
            tol={"min_lv_v":2e-6,"max_trafo_pct":.002,"sum_loss":.02,"sum_p":1e-5,"sum_d":1e-5}.get(k,0)
            req(abs(float(x)-anchor[k])<=tol,"Original failed-point aggregate parity "+key+" "+k)
        c=pd.DataFrame(case_results);known=c.status.eq("SAMPLED_BAND_AVAILABLE")
        summaries.append({"cohort":cohort,"modules":modules,"failed_hours":len(c),"single_sampled_band":int(known.sum()),"multiple_sampled_bands":int(c.status.eq("MULTIPLE_SAMPLED_BANDS").sum()),"no_feasible_sample":int(c.status.eq("NO_FEASIBLE_SAMPLE").sum()),"original_soc_shortfall_hours":int((c.original_soc_shortfall_kwh>1e-6).sum()),"sum_required_withdrawal_kwh":float(c.required_store_withdrawal_kwh.sum()),"max_required_withdrawal_kwh":float(c.required_store_withdrawal_kwh.max()) if known.any() else None,"original_anchor_parity":"PASS"})
        print("CR04E3A_CASE "+json.dumps(summaries[-1],allow_nan=False),flush=True)
    req(len(records)==505 and len(summaries)==6 and physical==len(samples),"Campaign scope")
    pd.DataFrame(records).to_csv(out/"corridors.csv",index=False)
    pd.DataFrame(samples).to_csv(out/"samples.csv",index=False)
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
    receipt={"status":"CR04E3A_SAMPLED_DIAGNOSTIC_COMPLETE","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"original_artifact_sha256":events["archive_sha256"],"event_index_sha256":sha((COURSE/"data/CR04E3A_MAPPED_EVENT_INDEX.json").read_bytes()),"mapped_failed_hours":505,"cohorts":6,"new_AC":physical,"new_LP":0,"full_year_AC_runs":0,"limitation":"Failed-clock-only sampled power corridors, not continuous feasibility, not chronological reserve feasibility. MST excluded, no hardware changes. Original binary publication still pending.","output_sha256":{n:sha((out/n).read_bytes()) for n in ("corridors.csv","samples.csv","summary.csv")}}
    (out/"receipt.json").write_bytes(pub.canonical(receipt))
    dest="course_project/results/cr04e3a_pipeline_"+pipeline+"/"
    files={dest+n:(out/n).read_bytes() for n in ("corridors.csv","samples.csv","summary.csv","receipt.json")}
    files[dest+"publication_manifest.json"]=pub.canonical({"schema":"cr04e3a_publication_v1","pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"files":{k:{"sha256":sha(v),"bytes":len(v)} for k,v in files.items()}})
    (out/"publication_manifest.json").write_bytes(files[dest+"publication_manifest.json"])
    pub.publish_exact(dest,files,pipeline)
    print("CR04E3A_PASS "+json.dumps(receipt),flush=True)
if __name__=="__main__":main()
