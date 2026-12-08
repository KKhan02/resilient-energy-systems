"""CR05B: fixed hardware, causal annual dispatch, scalar electrical diagnostic only."""
from pathlib import Path
import io,json,os,sys,zipfile,subprocess
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,periodic
from fixture_cr05a import PIN
from pv_only_cr04d import read_zip,read_energy,audit_energy
import publish_cr05b as pub
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def j(p):return json.loads(p.read_bytes())
def sha(p):return pub.sha(p.read_bytes())
def main():
    pipeline=pub.gate();prefix="course_project/results/cr05b_pipeline_"+pipeline+"/"
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    out=COURSE/"results"/("cr05b_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pins={**PIN,"config/CR04E2_PLAN.json":"a6331eaafc923d7d7fe3ec916db5376d4c89fae46621d4d6babdfa860719a360",
          "workflows/causal_cr05.py":"55ef9405b8d738e906e92f518ac9cf1c2df38ab737e04a218a86da2301fe5506",
          "results/cr00_pipeline_3164664688/receipt.json":"bb0d96206d1567779262124a1911cf2b9f972b6d6a337e763874646847c20684",
          "data/SNAPSHOT_V1_ADDENDUM.json":"8879356724fb338cbe34749be1b7617d732b712c076b2db4e994950ad9d1d3ee",
          "results/cr05a_pipeline_3171628219/receipt.json":"5d6e93d68d031e9f794ca03c32d86be2798023b594e74d3a388cb52bb87c6ff8",
          "results/cr04e3b_pipeline_3169815985/receipt.json":"9ca075fd128b5c5749131a1f9a49c50860fead52cab23648f7a8393edd971ae3"}
    for path,expected in pins.items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==expected,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    receipt=j(COURSE/"results/cr05a_pipeline_3171628219/receipt.json")
    req(receipt["checks"]==86 and receipt["hourly_records"]==632 and receipt["status"]=="CR05A_CAUSAL_FIXTURE_PASS","Fixture gate")
    for n,h in receipt["output_sha256"].items():req(sha(COURSE/"results/cr05a_pipeline_3171628219"/n)==h,"Fixture member")
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Source "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    folders={s:COURSE/"results"/(s+"_pipeline_"+n) for s,n in (("cr03a","3165454978"),("cr03b","3165663178"),("cr04b2","3166358024"),("cr04c1","3168097395"),("cr04c2","3168151795"),("cr04d","3168216553"))}
    for st,folder in folders.items():
        req(sha(folder/"receipt.json")==plan["source_receipts"][st],"Prior receipt "+st)
        for n,digest in j(folder/"receipt.json")["output_sha256"].items():req(sha(folder/n)==digest,"Prior evidence "+n)
    severe=COURSE/"results/cr04e3b_pipeline_3169815985"
    for n,digest in j(severe/"receipt.json")["output_sha256"].items():req(sha(severe/n)==digest,"Severe evidence "+n)
    with zipfile.ZipFile(severe/"candidate_schedules.zip") as z:
        cm=j(severe/"receipt.json")
        req(z.testzip() is None,"Candidate archive CRC")
        man=json.loads(z.read("case_manifest.json"))
        req(set(z.namelist())=={"case_manifest.json",*man["member_sha256"]},"Candidate member set")
        for n,digest in man["member_sha256"].items():req(pub.sha(z.read(n))==digest,"Candidate hash "+n)
        severe_members={n:z.read(n) for n in man["member_sha256"]}
    ss=pd.read_csv(severe/"summary.csv").set_index("cohort")
    audit=pd.read_csv(folders["cr04d"]/"qualified_bess_audit.csv")
    tables=[]
    for st in ("cr03a","cr03b"):
        x=pd.read_csv(folders[st]/"annual_summary.csv");x["archive_root"]=str(folders[st]);tables.append(x)
    prior=pd.concat(tables,ignore_index=True);req(len(prior)==44 and prior.case.is_unique,"Prior case scope")
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json");groups=hist["groups"]
    req(mapping==hist["mapping"],"House mapping")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(profiles.index.equals(pv.index) and pv.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Clock")
    req(abs(float(solar.nasa_pv_dc_kw.sum())-6338.705210707929)<1e-6,"Solar energy")
    terr={x["id"]:x for x in cfg["territories"]}
    req(groups["A0"]["92395"]==groups["A1"]["92395"],"Shared cohort")
    for a in ("A0","A1"):
        ids=[i for t in terr for i in groups[a][t]]
        req(len(ids)==len(set(ids))==34 and "H08" not in ids,"Assignment membership")
        req(abs(sum(float(profiles[mapping[i]].sum()) for i in ids)-64532)<.1,"Annual assignment energy")
    cases=[x for x in plan["cases"] if x["geometry"]!="mst"]
    req(len(cases)==9 and len({x["cohort"] for x in cases})==9,"Cohort scope")
    rows=[];max_res=0.;archive_names=[]
    for item in cases:
        c=item["cohort"];a,t=c.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][t];trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        d=trace.sum(axis=1);h=Hardware(int(item["modules"]),int(terr[t]["inverter_operating_kva"]))
        av=pv*h.panels*.435
        req(len(ids)==terr[t][a0] and abs(float(d.sum())-1898*len(ids))<.1,"Cohort demand")
        s=next(prior[prior.case.eq(item["source_case"])].itertuples(index=False))
        req(s.cohort==c and s.house_ids==";".join(ids),"Prior membership")
        corrected=item["stage"] in ("cr04c1","cr04c2")
        cm,ac_raw,energy=read_zip(folders[item["stage"]]/item["archive"],corrected)
        req(cm["case"]==item["source_case"],"Prior case")
        if corrected:
            req(cm["original_schedule_sha256"]==s.hourly_sha256,"Corrected origin")
            old=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        else:
            req(cm["source_energy_sha256"]==s.hourly_sha256 and cm["geometry"]==item["geometry"],"Original origin")
            old=read_energy(s)
        audit_energy(old,trace,pv,h.panels,h.modules,h.kva,h.port)
        arow=audit[(audit.cohort==c)&(audit.geometry==item["geometry"])&(audit.policy=="SURPLUS_EXPORT")].iloc[0]
        req(arow.ac_member_sha256==pub.sha(ac_raw) and arow.modules==h.modules and arow.infeasible_hours==0,"Reference AC evidence")
        base_import=float(old.grid_import_kw.sum())
        req(abs(base_import-arow.energy_import_kwh)<1e-6,"Reference energy evidence")
        severe_import=None
        if c in ss.index and ss.loc[c,"status"]=="OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED":
            v0=pd.read_csv(io.BytesIO(severe_members[c+"_energy.csv"]),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
            audit_energy(v0,trace,pv,h.panels,h.modules,h.kva,h.port)
            severe_import=float(v0.grid_import_kw.sum())
            req(abs(severe_import-ss.loc[c,"candidate_imports_kwh"])<1e-6,"Severe energy evidence")
        members={}; summaries=[]
        for r in (.2,.4,.6):
            rr,it=periodic(list(d.index.to_pydatetime()),d.to_numpy(float),av.to_numpy(float),h,r)
            f=pd.DataFrame(rr).set_index("timestamp_lst")
            f.index=pd.DatetimeIndex(pd.to_datetime(f.index));f.index.name="timestamp_lst"
            req(f.index.equals(d.index) and len(f)==8760,"Annual clock")
            z=f.copy();ex=z.grid_export_kw.copy();z["grid_export_kw"]=0.;z["inverter_ac_kw"]-=ex
            z["curtailed_pv_dc_kw"]+=ex/.95;z["export_enabled"]=False
            req(np.array_equal(z.soc_end_kwh,f.soc_end_kwh) and np.array_equal(z.grid_import_kw,f.grid_import_kw),"Matched policy")
            for pol,x in (("SURPLUS_EXPORT",f),("MATCHED_ZERO_EXPORT",z)):
                def arr(k):return x[k].to_numpy(float)
                def close(a,b,msg):
                    nonlocal max_res
                    error=float(np.max(np.abs(np.asarray(a)-np.asarray(b))));max_res=max(max_res,error);req(error<=1e-8,msg)
                req(np.isfinite(x.select_dtypes(include=[np.number]).to_numpy()).all(),"Finite")
                close(arr("demand_kw"),d,"Demand")
                close(arr("pv_dc_available_kw"),av,"PV")
                close(arr("soc_start_kwh"),np.roll(arr("soc_end_kwh"),1),"Cyclic continuity")
                close(arr("soc_end_kwh")-arr("soc_start_kwh"),np.sqrt(.95)*arr("battery_charge_dc_kw")-arr("battery_store_withdrawal_kw"),"SOC")
                close(arr("battery_discharge_dc_kw"),np.sqrt(.95)*arr("battery_store_withdrawal_kw"),"Discharge efficiency")
                close(arr("pv_dc_available_kw")+arr("battery_discharge_dc_kw")-arr("battery_charge_dc_kw")-arr("curtailed_pv_dc_kw"),arr("inverter_ac_kw")/.95,"DC")
                close(arr("inverter_ac_kw")+arr("grid_import_kw")-arr("grid_export_kw"),arr("demand_kw"),"AC")
                close(arr("direct_pv_ac_kw"),np.minimum(np.minimum(arr("pv_dc_available_kw")*.95,arr("demand_kw")),h.kva),"PV first")
                req(x.soc_end_kwh.min()>=h.reserve(r)-1e-8 and x.soc_end_kwh.max()<=h.maximum+1e-8,"Reserve range")
                req(x.battery_charge_dc_kw.max()<=h.port+1e-8 and x.battery_store_withdrawal_kw.max()<=h.port+1e-8 and x.inverter_ac_kw.max()<=h.kva+1e-8,"Port and inverter")
                req((x.select_dtypes(include=[np.number])>=-1e-8).all().all(),"Nonnegative")
                req(x.unserved_kw.max()==0 and x.grid_available.all(),"Grid accounting")
                for k,l in (("battery_charge_dc_kw","battery_store_withdrawal_kw"),("grid_import_kw","grid_export_kw"),("battery_discharge_dc_kw","grid_export_kw")):close(arr(k)*arr(l),0,"Exclusive flow")
                req(np.max(arr("battery_charge_dc_kw")-np.maximum(arr("pv_dc_available_kw")-arr("direct_pv_ac_kw")/.95,0))<=1e-8,"No grid charging")
                x["pcc_signed_kw_proxy"]=x.grid_import_kw-x.grid_export_kw
                x["battery_physical_soc_pct"]=100*(x.soc_end_kwh+h.modules*(5.12-4.325))/(h.modules*5.12)
                row=dict(cohort=c,territory=t,assignment=a,households=len(ids),modules=h.modules,panels=h.panels,kva=h.kva,reserve_pct=int(r*100),policy=pol,
                    hours=8760,warmup_iterations=it,demand_kwh=float(d.sum()),imports_kwh=float(x.grid_import_kw.sum()),exports_kwh=float(x.grid_export_kw.sum()),
                    self_sufficiency_pct=float(100*(1-x.grid_import_kw.sum()/d.sum())),pv_available_dc_kwh=float(av.sum()),pv_spill_dc_kwh=float(x.curtailed_pv_dc_kw.sum()),
                    battery_charge_dc_kwh=float(x.battery_charge_dc_kw.sum()),battery_discharge_dc_kwh=float(x.battery_discharge_dc_kw.sum()),
                    store_withdrawal_kwh=float(x.battery_store_withdrawal_kw.sum()),equivalent_full_cycles=float(x.battery_store_withdrawal_kw.sum()/(h.maximum-h.floor)),
                    reserve_floor_hours=int((x.soc_end_kwh<=h.reserve(r)+1e-8).sum()),soc_min_pct=float(x.battery_physical_soc_pct.min()),soc_max_pct=float(x.battery_physical_soc_pct.max()),
                    mean_soc_pct=float(x.battery_physical_soc_pct.mean()),reference_perfect_foresight_imports_kwh=base_import,
                    import_delta_reference_kwh=float(x.grid_import_kw.sum()-base_import),severe_perfect_foresight_imports_kwh=severe_import)
                for pf,suffix in ((.98,"98"),(.95,"95")):
                    x["pcc_q_kvar_proxy_"+suffix]=d*np.sqrt(1/pf**2-1)
                    x["pcc_kva_proxy_"+suffix]=np.hypot(x.pcc_signed_kw_proxy,x["pcc_q_kvar_proxy_"+suffix])
                    row["proxy_violation_hours_"+suffix]=int((x["pcc_kva_proxy_"+suffix]>h.kva+1e-8).sum())
                    row["proxy_peak_kva_"+suffix]=float(x["pcc_kva_proxy_"+suffix].max())
                name=f"R{int(r*100)}_{pol}.csv";raw=x.to_csv().encode("utf-8");members[name]=raw;row["hourly_member"]=name;row["hourly_sha256"]=pub.sha(raw)
                summaries.append(row);rows.append(row)
        name=c+".zip";archive_names.append(name)
        members["case_manifest.json"]=pub.canonical(dict(cohort=c,reference_ac_sha256=pub.sha(ac_raw),reference_energy_sha256=pub.sha(energy) if corrected else s.hourly_sha256,
            severe_energy_sha256=pub.sha(severe_members[c+"_energy.csv"]) if severe_import is not None else None,
            member_sha256={k:pub.sha(v) for k,v in members.items()},summaries=summaries))
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zf:
            for n,raw in members.items():zf.writestr(n,raw)
        pd.DataFrame(rows).to_csv(out/"annual_summary.csv",index=False)
        print("CR05B_COHORT "+json.dumps(summaries,allow_nan=False),flush=True)
    f=pd.DataFrame(rows);req(len(f)==54 and not f.duplicated(["cohort","reserve_pct","policy"]).any(),"Summary scope")
    portfolio=[]
    for a in ("A0","A1"):
        for r in (20,40,60):
            for pol in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
                z=f[(f.assignment.isin([a,"SHARED"]))&(f.reserve_pct==r)&(f.policy==pol)]
                req(len(z)==5 and abs(z.demand_kwh.sum()-64532)<.1,"Portfolio scope")
                totals={k:float(z[k].sum()) for k in ("demand_kwh","imports_kwh","exports_kwh","pv_available_dc_kwh","pv_spill_dc_kwh","store_withdrawal_kwh","reference_perfect_foresight_imports_kwh","import_delta_reference_kwh")}
                portfolio.append(dict(assignment=a,reserve_pct=r,policy=pol,**totals,
                    self_sufficiency_pct=100*(1-totals["imports_kwh"]/totals["demand_kwh"]),battery_nominal_kwh=float(z.modules.sum()*5.12),
                    proxy_violation_territory_hours_98=int(z.proxy_violation_hours_98.sum()),proxy_violation_territory_hours_95=int(z.proxy_violation_hours_95.sum())))
    pd.DataFrame(portfolio).to_csv(out/"portfolio_summary.csv",index=False)
    names=["annual_summary.csv","portfolio_summary.csv",*archive_names]
    rec=dict(status="CR05B_CAUSAL_ANNUAL_ENERGY_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],source_pins=pins,
        cohorts=9,independent_annual_trajectories=27,matched_derived_trajectories=27,annual_policy_rows=473040,portfolio_rows=12,
        max_independent_residual=max_res,new_AC=0,new_LP=0,production_outage_runs=0,output_sha256={n:sha(out/n) for n in names},
        limitation="Causal energy-only operation with repeated-year initialization, no grid import clipping, scalar signed-P/Q proxy not AC feasibility; zero export derived at lossless local AC boundary. No field or islanding claim.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05b_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR05B_PASS "+json.dumps(rec,allow_nan=False),flush=True)
if __name__=="__main__":main()
