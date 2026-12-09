"""CR05C2C bounded current-state night-support pilot; unchanged daylight energy rule.
Complete annual SOC and night AC, sampled daylight AC only. No outage or field claim.
"""
from pathlib import Path
import io,json,os,sys,zipfile,subprocess
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,ETA_INV,ETA_BAT,step
from diagnose_cr05c2a import checked,sha,j,req,close,hard,headroom,CLOCK,RESERVES,POLICIES
import publish_cr05c2c as pub
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
PILOTS=(("A1_106039","REFERENCE"),("A1_113699","REFERENCE"),("A0_94022","REFERENCE"),("A0_106039","SEVERE"),("A1_106039","SEVERE"),("A1_113699","SEVERE"),("A0_94022","SEVERE"))
MODES=((20,"HOLD"),(40,"HOLD"),(40,"RELEASE"),(60,"HOLD"),(60,"RELEASE"))
CAP=50000
ETA=ETA_INV*ETA_BAT
from pilot_cr05c2b import night_choice,selftest
from audit_cr05c2b import audit_pilot
def main():
    pipeline=pub.gate();prefix="course_project/results/cr05c2c_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr05c2c_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    source_path="course_project/workflows/pilot_cr05c2b.py"
    source_raw=subprocess.check_output(["git","show","HEAD:"+source_path],cwd=ROOT)
    req(pub.sha(source_raw)=="b4c43e24b18d0dac2cc0d9efb74a8f77d12b89ae19e94d0603754a98e10b5dfa","Pilot source identity")
    req((ROOT/source_path).read_bytes().replace(b"\r\n",b"\n")==source_raw.replace(b"\r\n",b"\n"),"Pilot checkout identity")
    (out/"fixture.json").write_bytes(pub.canonical(selftest()))
    base=COURSE/"results/cr05b_pipeline_3171775693";screen=COURSE/"results/cr05c1_pipeline_3171856417";diag=COURSE/"results/cr05c2a_pipeline_3174072671"
    br=checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    sr=checked(screen,"3e0a0334701e4865a5bba11e81d032d4f13de867f3a97ea74a38b20c87e535d2","7f4a9f39a8f9eb778c2ee680a07e4f49fc6f51b1207175de3f5d4d6af0f65bd9")
    dr=checked(diag,"0ef6f660804e1d4310409a325d2ba436e43ba1d5f8e315bac16b6a06b75e8f61","921c424475e4401b1c1d2b521b4ba8cec8b8673d9e54234f5cb04aec4c2409d3")
    req(dr["sample_rows_audited"]==14136 and dr["failed_policy_rows"]==3918 and dr["source_sample_receipt_sha256"]==sha(screen/"receipt.json"),"Diagnosis gate")
    for path,digest in br["source_pins"].items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==digest,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Snapshot "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    b0dir=COURSE/"results/cr04d_pipeline_3168216553";checked(b0dir,plan["source_receipts"]["cr04d"])
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json");groups=hist["groups"]
    req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"House mapping/clock")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(CLOCK),"PV clock")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_epm_validation import build_net
    import pandapower as pp
    territories={x["id"]:x for x in cfg["territories"]}
    audit_pilot(out,profiles,mapping,groups,pv,plan,territories,screen)
    audit=pd.read_csv(screen/"causal_audit.csv");newAC=reused=hits=0;summaries=[];names=["fixture.json","pilot_readback.csv"]
    for c,label in PILOTS:
        a,t=c.split("_");ids=groups[a][t];item=next(x for x in plan["cases"] if x["cohort"]==c and x["geometry"]=="mapped")
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        demand=trace.sum(axis=1).to_numpy(float);hw=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        av=(pv*hw.panels*.435).to_numpy(float);night=av<=1e-9
        pf,length=(.98,1.) if label=="REFERENCE" else (.95,1.6)
        terr=v.new_territory(SNAP,a,t,ids,length);net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==hw.kva,"Network identity")
        states=[(tuple(row),float(g)) for row,g in zip(trace.to_numpy(float),av)]
        cache={};archive={};oracle_rows=[]
        def record(w):
            converged=w["status"]=="CONVERGED"
            ok=converged and all(float(w[k])>=.95-1e-6 for k in ("min_v_pu","lv_min_pu")) and all(float(w[k])<=1.05+1e-6 for k in ("max_v_pu","lv_max_pu")) and float(w["max_trafo_pct"])<=100+1e-4 and float(w["max_line_pct"])<=100+1e-4
            if converged:req(float(w["q_selected_kvar"])==0. and abs(float(w["balance_residual_kw"]))<.002,"AC Q/balance")
            return dict(ok=bool(ok),status=w["status"],lv_min_pu=float(w["lv_min_pu"]) if converged else None,lv_max_pu=float(w["lv_max_pu"]) if converged else None,max_trafo_pct=float(w["max_trafo_pct"]) if converged else None,max_line_pct=float(w["max_line_pct"]) if converged else None,loss_kw=float(w["loss_kw"]) if converged else None)
        def register(f):
            for w in f.to_dict("records"):
                ts=pd.Timestamp(w["timestamp_lst"]);i=CLOCK.get_loc(ts)
                req(abs(float(w["gross_demand_kw"])-demand[i])<1e-8 and abs(float(w["pv_dc_available_kw"])-av[i])<1e-8 and float(w["load_pf"])==pf,"Archive operating identity")
                r=record(w);req(r["ok"]==bool(w["all_lv_feasible"]),"Archive classification")
                archive.setdefault(states[i],[]).append((float(w["scheduled_inverter_kw"]),r))
        with zipfile.ZipFile(screen/(c+"_mapped.zip")) as z:
            cm=json.loads(z.read("case_manifest.json"));raw=z.read("sample_points.csv")
            req(pub.sha(raw)==cm["sample_sha256"] and cm["cohort"]==c,"Screen inner hash")
        sampled=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]);sampled=sampled[sampled.condition.eq(label)]
        register(sampled)
        if label=="REFERENCE":
            with zipfile.ZipFile(b0dir/(c+"_mapped_B0.zip")) as z:
                cm=json.loads(z.read("case_manifest.json"));raw=z.read("ac_hourly.csv")
                req(pub.sha(raw)==cm["member_sha256"]["ac_hourly.csv"],"B0 inner hash")
            b0=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
            req(len(b0)==17520 and not b0.duplicated(["timestamp_lst","policy"]).any(),"B0 clock")
            register(b0)
        def query(i,p):
            nonlocal newAC,reused,hits
            p=float(p);req(0<=p<=hw.kva+1e-8,"Inverter P")
            k=states[i];entries=cache.setdefault(k,[])
            for q,w in entries:
                if abs(q-p)<=1e-10:hits+=1;return w
            w=next((w for q,w in archive.get(k,[]) if abs(q-p)<=1e-10),None)
            if w is not None:reused+=1;origin="SIGNED_EXACT_STATE"
            else:
                req(newAC<CAP,"New AC budget");newAC+=1
                w0=v.solve_ac_hour(net,meta,terr,CLOCK[i],trace.iloc[i],pf,p,hw.kva,av[i],0.,9,"pvbess",pp)
                if w0["status"]=="CONVERGED":
                    lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                    pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                    w0.update(lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),balance_residual_kw=pcc-demand[i]+p-float(w0["loss_kw"]))
                w=record(w0);origin="NEW_AC"
                if newAC%1000==0:print("CR05C2C_NEW_AC "+str(newAC),flush=True)
            entries.append((p,w));oracle_rows.append(dict(hour_index=i,timestamp_lst=str(CLOCK[i]),p_kw=p,origin=origin,**w));return w
        originals={}
        with zipfile.ZipFile(base/(c+".zip")) as z:
            cm=json.loads(z.read("case_manifest.json"))
            for r in RESERVES:
                for pol in POLICIES:
                    n=f"R{r}_{pol}.csv";raw=z.read(n);au=audit[(audit.cohort==c)&(audit.reserve_pct==r)&(audit.policy==pol)]
                    req(len(au)==1 and pub.sha(raw)==cm["member_sha256"][n]==au.iloc[0].member_sha256,"Original causal hash")
                    e=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]);req(pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK),"Original clock")
                    close(e.demand_kw,demand,"Original demand");close(e.pv_dc_available_kw,av,"Original PV");originals[(r,pol)]=e
        members={};baseline={}
        for r in RESERVES:
            x=originals[(r,"SURPLUS_EXPORT")];y=originals[(r,"MATCHED_ZERO_EXPORT")]
            close(x.inverter_ac_kw.to_numpy()[night],y.inverter_ac_kw.to_numpy()[night],"Original night policy parity")
            brs=[]
            for i in np.flatnonzero(night):
                w=query(int(i),float(x.inverter_ac_kw.iloc[i]))
                brs.append(dict(hour_index=int(i),timestamp_lst=str(CLOCK[i]),p_kw=float(x.inverter_ac_kw.iloc[i]),**w))
            bf=pd.DataFrame(brs);baseline[r]=set(bf.loc[~bf.ok,"hour_index"].astype(int))
            members[f"R{r}_baseline_night.csv"]=bf.to_csv(index=False).encode("utf-8")
        for r,mode in MODES:
            initial=hw.maximum
            for it in range(1,31):
                s=initial;rows=[]
                for i,(d,g) in enumerate(zip(demand,av)):
                    d=float(d);g=float(g)
                    if night[i]:
                        power,w,reason=night_choice(d,s,hw,r,mode,lambda p:query(i,p))
                        use=power/ETA
                        e=dict(demand_kw=d,pv_dc_available_kw=g,soc_start_kwh=s,soc_end_kwh=max(hw.floor,s-use),direct_pv_ac_kw=0.,battery_charge_dc_kw=0.,battery_store_withdrawal_kw=use,battery_discharge_dc_kw=use*ETA_BAT,local_supply_kw=power,inverter_ac_kw=power,grid_import_kw=d-power,grid_export_kw=0.,curtailed_pv_dc_kw=g,unserved_kw=0.)
                        e.update(night=True,decision=reason,night_ac_pass=w["ok"],night_ac_status=w["status"],night_lv_min_pu=w["lv_min_pu"],night_trafo_pct=w["max_trafo_pct"])
                    else:
                        e=step(d,g,s,hw,r/100,export=True,grid=True)
                        e.update(night=False,decision="UNCHANGED_DAYLIGHT_RULE",night_ac_pass=None,night_ac_status=None,night_lv_min_pu=None,night_trafo_pct=None)
                    e.update(timestamp_lst=str(CLOCK[i]));s=e["soc_end_kwh"];rows.append(e)
                if abs(s-initial)<=1e-9:break
                initial=s
            else:raise RuntimeError("Cyclic SOC closure")
            f=pd.DataFrame(rows)
            close(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),"Cyclic continuity",1e-8)
            close(f.soc_end_kwh-f.soc_start_kwh,f.battery_charge_dc_kw*ETA_BAT-f.battery_store_withdrawal_kw,"SOC balance",1e-8)
            close(f.grid_import_kw+f.local_supply_kw,f.demand_kw,"Load balance")
            close(f.inverter_ac_kw,f.local_supply_kw+f.grid_export_kw,"Inverter balance")
            close(f.pv_dc_available_kw,f.direct_pv_ac_kw/ETA_INV+f.battery_charge_dc_kw+f.grid_export_kw/ETA_INV+f.curtailed_pv_dc_kw,"PV balance")
            req(f.soc_end_kwh.between(hw.floor-1e-8,hw.maximum+1e-8).all() and f.inverter_ac_kw.between(-1e-8,hw.kva+1e-8).all(),"Limits")
            req((f.battery_store_withdrawal_kw<=hw.port+1e-8).all() and (f.battery_charge_dc_kw<=hw.port+1e-8).all() and not ((f.battery_charge_dc_kw>1e-8)&(f.battery_store_withdrawal_kw>1e-8)).any(),"Port/flow")
            if mode=="HOLD":req(f.soc_end_kwh.min()>=hw.reserve(r/100)-1e-8,"Hold floor")
            for pol in POLICIES:
                z=f.copy()
                if pol=="MATCHED_ZERO_EXPORT":
                    z.curtailed_pv_dc_kw+=z.grid_export_kw/ETA_INV;z.inverter_ac_kw-=z.grid_export_kw;z.grid_export_kw=0.
                # All original screened clocks + new daylight extrema, not a full daylight AC replay.
                historical=set(sampled.loc[(sampled.reserve_pct==r)&(sampled.policy==pol),"hour_index"].astype(int))
                day=z.loc[~night];dayidx={i for i in historical if not night[i]}
                for col in ("inverter_ac_kw","grid_import_kw","grid_export_kw","battery_charge_dc_kw","battery_store_withdrawal_kw"):
                    dayidx.update(day[col].nlargest(4).index)
                dayrows=[]
                for i in sorted(dayidx):
                    w=query(int(i),float(z.inverter_ac_kw.iloc[i]));dayrows.append(dict(hour_index=int(i),timestamp_lst=str(CLOCK[i]),**w))
                df=pd.DataFrame(dayrows);original=originals[(r,pol)]
                base_fail=sampled[(sampled.reserve_pct==r)&(sampled.policy==pol)&(~sampled.all_lv_feasible)]
                original_failed=set(base_fail.hour_index.astype(int));req(all(night[i] for i in original_failed),"Historical night events")
                nfail=int((~z.loc[night,"night_ac_pass"].astype(bool)).sum())
                remaining=sum(not bool(z.night_ac_pass.iloc[i]) for i in original_failed)
                new_outside=sum(not bool(z.night_ac_pass.iloc[i]) for i in np.flatnonzero(night) if i not in original_failed)
                actual_failed={int(i) for i in np.flatnonzero(night) if not bool(z.night_ac_pass.iloc[i])}
                summary=dict(cohort=c,condition=label,reserve_pct=r,mode=mode,policy=pol,hours=len(z),cyclic_iterations=it,night_hours=int(night.sum()),night_failed=nfail,
                    baseline_night_failed=len(baseline[r]),baseline_night_resolved=len(baseline[r]-actual_failed),new_vs_baseline_night_failed=len(actual_failed-baseline[r]),
                    historical_sample_failed=len(original_failed),historical_sample_remaining=remaining,historical_sample_resolved=len(original_failed)-remaining,night_fail_outside_historical_failed_sample=new_outside,
                    day_sample_hours=len(df),day_sample_failed=int((~df.ok).sum()),annual_import_kwh=float(z.grid_import_kw.sum()),original_import_kwh=float(original.grid_import_kw.sum()),
                    annual_export_kwh=float(z.grid_export_kw.sum()),annual_curtailment_kwh=float(z.curtailed_pv_dc_kw.sum()),self_sufficiency_pct=float(100*(1-z.grid_import_kw.sum()/z.demand_kw.sum())),
                    store_withdrawal_kwh=float(z.battery_store_withdrawal_kw.sum()),below_normal_reserve_hours=int((z.soc_end_kwh<hw.reserve(r/100)-1e-8).sum()),min_store_kwh=float(z.soc_end_kwh.min()),
                    support_hours=int(z.decision.str.startswith("SUPPORT_").sum()),support_below_reserve_hours=int(z.decision.eq("SUPPORT_BELOW_RESERVE").sum()))
                summaries.append(summary)
                tag=f"R{r}_{mode}_{pol}";members[tag+"_annual.csv"]=z.to_csv(index=False).encode("utf-8");members[tag+"_day_sample.csv"]=df.to_csv(index=False).encode("utf-8")
                print("CR05C2C_POLICY "+json.dumps(summary,allow_nan=False),flush=True)
        members["oracle.csv"]=pd.DataFrame(oracle_rows).to_csv(index=False).encode("utf-8")
        name=c+"_"+label+".zip";names.append(name)
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
            for n,raw in members.items():zz.writestr(n,raw)
            zz.writestr("case_manifest.json",pub.canonical(dict(cohort=c,condition=label,member_sha256={n:pub.sha(raw) for n,raw in members.items()})))
        pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
    req(len(summaries)==70 and newAC<=CAP,"Extension scope")
    names.append("summary.csv")
    rec=dict(status="CR05C2C_CHRONOLOGICAL_NIGHT_PILOT_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],source_diagnosis_sha256=sha(diag/"receipt.json"),source_pilot_sha256=sha(COURSE/"results/cr05c2b_pipeline_3174322887/receipt.json"),pilot_geometry_conditions=7,independent_annual_trajectories=35,matched_policy_trajectories=35,annual_policy_rows=613200,prior_pilot_rows_audited=262800,baseline_night_rows=91413,new_AC=newAC,prior_AC_reuse=reused,cache_hits=hits,new_LP=0,full_year_AC_runs=0,output_sha256={n:sha(out/n) for n in names},limitation="Ideal current per-house state and immediate AC observation. Full night annual AC, sampled daylight only. Full matched baseline night comparison for seven extension conditions only; pilot baseline remains sampled. No full daylight AC. No field controller, optimal reserve, islanding or full-year AC certificate.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05c2c_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR05C2C_PASS "+json.dumps(rec,allow_nan=False),flush=True)
if __name__=="__main__":main()
