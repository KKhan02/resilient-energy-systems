"""CR08B bounded fresh annual batch, fixed manifest, independent stored archive audit."""
from pathlib import Path
import math,json,os,sys,subprocess,zipfile
import numpy as np
import pandas as pd
import publish_cr08b_batch as pub
from audit_cr08b_hourly import audit
from causal_cr05 import Hardware,step,ETA_INV,ETA_BAT
from pilot_cr05c2b import night_choice,selftest
ROOT=pub.ROOT; COURSE=ROOT/"course_project"; SNAP=COURSE/"source_snapshot/v1"
PLAN_SHA="d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98"
CLOCK=pd.date_range("2025-01-01",periods=8760,freq="h")
ETA=ETA_INV*ETA_BAT
BATCH=pub.BATCH
CAP=int(BATCH["direct_ac_cap"])
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def check(a,b,tol,msg):
    req(np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and np.max(np.abs(np.asarray(a)-np.asarray(b)))<=tol,msg)
def main():
    pipeline=pub.gate();prefix="course_project/results/cr08b_batch_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr08b_batch_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    path=COURSE/"config/CR08A_PLAN.json";raw=subprocess.check_output(["git","show","HEAD:course_project/config/CR08A_PLAN.json"],cwd=ROOT)
    req(pub.sha(raw)==PLAN_SHA and path.read_bytes().replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n"),"Frozen plan identity")
    plan=json.loads(raw);req(len(plan["source_sha256"])==51,"Source count")
    for p,digest in plan["source_sha256"].items():
        raw=subprocess.check_output(["git","show","HEAD:"+p],cwd=ROOT);req(pub.sha(raw)==digest,"Git source "+p)
        local=(ROOT/p).read_bytes()
        req(local==raw or (p.startswith(("course_project/config/","course_project/workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+p)
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=json.loads((vdir/"outputs/run_01/input_manifest_v6_2.json").read_bytes());req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"Input mapping/clock")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(CLOCK),"PV clock")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    from run_epm_validation import build_net
    import pandapower as pp
    from pandapower.auxiliary import LoadflowNotConverged
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_92395_star_mst import make_territory
    ncases=len(BATCH["cases"])
    req(BATCH["plan_sha256"]==PLAN_SHA and len({tuple(x) for x in BATCH["cases"]})==ncases,"Batch identity")
    req((BATCH["id"]=="B06" and BATCH["cases"]==[["A0_113699","mapped"]] and CAP==180000) or (BATCH["id"]!="B06" and ncases==2 and CAP==360000),"Bounded batch identity")
    expected_trajectories=10*ncases
    expected_rows=8760*expected_trajectories
    req(BATCH["expected_final_rows"]==expected_rows,"Batch planned coverage")
    prior=COURSE/"results"/BATCH["pilot_publication"]
    prior_manifest=json.loads((prior/"publication_manifest.json").read_bytes())
    for path,info in prior_manifest["files"].items():
        local=ROOT/path
        req(local.stat().st_size==info["bytes"] and pub.sha(local.read_bytes())==info["sha256"],"Prior publication "+path)
    prior_summary=pd.read_csv(prior/"summary.csv")
    readback=audit(prior,prior_summary,plan,hist,mapping,profiles,pv,["A1_113699_REFERENCE.zip","A1_113699_SEVERE.zip"])
    req(len(readback)==10 and int(readback.hours.sum())==87600,"Pilot archive scope")
    readback.to_csv(out/"pilot_hourly_readback.csv",index=False)
    print("CR08B_PILOT_HOURLY_AUDIT_PASS",flush=True)
    summaries=[];fixtures=[];counts={"final":0,"dispatch":0,"fixture":0,"dispatch_cache_hits":0};names=["fixture.json","summary.csv","pilot_hourly_readback.csv","batch_hourly_readback.csv"];archives=[]
    for pair in BATCH["cases"]:
        sel=next(x for x in plan["cases"] if (x["cohort"],x["geometry"])==tuple(pair))
        assign=sel["assignment"] if sel["assignment"]!="SHARED" else "A0"; tid=sel["territory"]; geo=sel["geometry"]
        ids=sel["house_ids"];req(ids==hist["groups"][assign][tid] and len(ids)==sel["house_count"],"Pilot membership")
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        d=trace.sum(axis=1).to_numpy(float);req(abs(d.sum()-sel["annual_demand_kwh"])<.1,"Annual demand")
        hw0=Hardware(sel["modules"],sel["kva"]);av=(pv*hw0.panels*.435).to_numpy(float)
        req(hw0.panels==sel["panels"] and hw0.modules>=1 and sel["selected_controller"] in ("CURRENT_STATE_NIGHT_SUPPORT","CAUSAL_PV_FIRST"),"Frozen configuration")
        for cond in plan["conditions"]:
            label=cond["name"];pf=float(cond["pf"]);length=float(cond["route_factor"])
            terr=make_territory(houses,trafos,Territory,geo,length) if sel["assignment"]=="SHARED" else v.new_territory(SNAP,assign,tid,ids,length)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==hw0.kva,"Network identity")
            lv_ids=list(meta["buses"].values());hh_ids=[meta["buses"]["HOUSE_"+i] for i in ids]
            all_ids=list(net.bus.index[net.bus.in_service.astype(bool)])
            req(set(lv_ids).issubset(all_ids) and len(all_ids)==len(lv_ids)+1,"Bus inventory")
            def solve(i,power,kind):
                req(kind in ("final","dispatch","fixture"),"Solve kind")
                req(sum(counts[k] for k in ("final","dispatch","fixture"))<CAP,"Direct AC budget")
                counts[kind]+=1
                req(math.isfinite(power) and -1e-8<=power<=hw0.kva+1e-8,"Inverter P bound")
                v.inject_individual_loads(net,meta,trace.iloc[i],pf,3.)
                net.sgen.at[meta["inv"],"p_mw"]=power*3/1000
                net.sgen.at[meta["inv"],"q_mvar"]=0.
                try:
                    pp.runpp(net,algorithm="bfsw",init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8)
                except LoadflowNotConverged:
                    return dict(status="AC_FAILURE",ok=False,all_bus_ok=False,thermal_ok=False,**{k:None for k in ("household_min_pu","household_max_pu","lv_min_pu","lv_max_pu","all_bus_min_pu","all_bus_max_pu","pcc_p_kw","pcc_q_kvar","pcc_import_kw","pcc_export_kw","loss_kw","q_loss_kvar","trafo_pct","line_pct","p_balance_residual_kw","q_balance_residual_kvar","inverter_q_kvar")})
                req(bool(net.converged),"Convergence flag")
                hv=net.res_bus.loc[hh_ids,"vm_pu"].to_numpy(float)
                lv=net.res_bus.loc[lv_ids,"vm_pu"].to_numpy(float)
                vv=net.res_bus.loc[all_ids,"vm_pu"].to_numpy(float)
                req(np.isfinite(vv).all(),"All energized voltages finite")
                P=float(net.res_ext_grid.p_mw.sum())*1000/3
                Q=float(net.res_ext_grid.q_mvar.sum())*1000/3
                pl=float(net.res_line.loc[meta["line_ids"],"pl_mw"].sum()+net.res_trafo.at[meta["trafo"],"pl_mw"])*1000/3
                ql=float(net.res_line.loc[meta["line_ids"],"ql_mvar"].sum()+net.res_trafo.at[meta["trafo"],"ql_mvar"])*1000/3
                tp=float(net.res_trafo.at[meta["trafo"],"loading_percent"])
                line=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max())
                pr=P-d[i]+power-pl;qr=Q-d[i]*math.tan(math.acos(pf))-ql
                req(all(map(math.isfinite,(P,Q,pl,ql,tp,line,pr,qr))) and pl>=-1e-8 and abs(pr)<.002 and abs(qr)<.002,"AC P/Q balance")
                voltage_ok=bool(vv.min()>=.95-1e-6 and vv.max()<=1.05+1e-6)
                thermal_ok=tp<=100+1e-4 and line<=100+1e-4
                # Same decision band as existing night controller (all LV; HV fixed 1 pu).
                ok=bool(lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6 and thermal_ok)
                return dict(status="CONVERGED",ok=ok,all_bus_ok=voltage_ok,thermal_ok=bool(thermal_ok),
                    household_min_pu=float(hv.min()),household_max_pu=float(hv.max()),
                    lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_bus_min_pu=float(vv.min()),all_bus_max_pu=float(vv.max()),
                    pcc_p_kw=P,pcc_q_kvar=Q,pcc_import_kw=max(P,0.),pcc_export_kw=max(-P,0.),
                    loss_kw=pl,q_loss_kvar=ql,trafo_pct=tp,line_pct=line,p_balance_residual_kw=pr,q_balance_residual_kvar=qr,inverter_q_kvar=0.)
            # Independent direct solver compared to previously qualified implementation at new current-state points.
            for i in sorted(set([0,int(np.argmax(d)),int(np.argmax(av))])):
                power=min(float(hw0.kva),float(d[i]),float(av[i]*ETA_INV))
                old=v.solve_ac_hour(net,meta,terr,CLOCK[i],trace.iloc[i],pf,power,hw0.kva,av[i],0.,9,"pvbess",pp)
                req(old["status"]=="CONVERGED","Legacy fixture convergence")
                new=solve(i,power,"fixture");req(new["status"]=="CONVERGED","Direct fixture convergence")
                for a,b,tol in (("min_v_pu","household_min_pu",1e-8),("max_v_pu","household_max_pu",1e-8),("max_trafo_pct","trafo_pct",1e-5),("max_line_pct","line_pct",1e-5),("loss_kw","loss_kw",1e-6)):
                    check([float(old[a])],[new[b]],tol,"Fixture parity "+a)
                fixtures.append(dict(cohort=sel["cohort"],geometry=geo,condition=label,hour_index=i,p_kw=power,status="PASS"))
            cache={}
            def query(i,power):
                # Fresh-run cache used solely for warmup/controller queries; never final AC.
                power=float(power);entries=cache.setdefault(i,[])
                for q,w in entries:
                    if abs(q-power)<=1e-10:
                        counts["dispatch_cache_hits"]+=1;return w
                w=solve(i,power,"dispatch");entries.append((power,w));return w
            members={}
            for variant in plan["variants"]:
                name=variant["name"];is_bess=name.startswith("BESS");is_grid=name=="GRID_ONLY"
                hw=hw0 if is_bess else Hardware(0,hw0.kva)
                gseries=np.zeros(len(d)) if is_grid else av
                export=variant["policy"]=="SURPLUS_EXPORT"
                reserve=sel["selected_reserve_pct"]/100 if is_bess else .2
                initial=hw.maximum
                for it in range(1,31):
                    s=initial;rows=[]
                    for i,(demand,g) in enumerate(zip(d,gseries)):
                        demand=float(demand);g=float(g)
                        if is_bess and sel["selected_controller"]=="CURRENT_STATE_NIGHT_SUPPORT" and g<=1e-9:
                            power,w,reason=night_choice(demand,s,hw,sel["selected_reserve_pct"],sel["selected_mode"],lambda p:query(i,p))
                            use=power/ETA
                            e=dict(demand_kw=demand,pv_dc_available_kw=g,soc_start_kwh=s,soc_end_kwh=max(hw.floor,s-use),direct_pv_ac_kw=0.,battery_charge_dc_kw=0.,battery_store_withdrawal_kw=use,battery_discharge_dc_kw=use*ETA_BAT,local_supply_kw=power,inverter_ac_kw=power,grid_import_kw=demand-power,grid_export_kw=0.,curtailed_pv_dc_kw=g,unserved_kw=0.)
                        else:
                            e=step(demand,g,s,hw,reserve,export=export,grid=True);reason="PV_FIRST" if not is_grid else "GRID_ONLY"
                        e.update(hour_index=i,timestamp_lst=str(CLOCK[i]),decision=reason)
                        s=e["soc_end_kwh"];rows.append(e)
                    if abs(s-initial)<=1e-9:break
                    initial=s
                else:raise RuntimeError("Cyclic SOC closure")
                f=pd.DataFrame(rows)
                check(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),1e-8,"SOC cyclic")
                check(f.soc_end_kwh-f.soc_start_kwh,f.battery_charge_dc_kw*ETA_BAT-f.battery_store_withdrawal_kw,1e-8,"SOC conservation")
                check(f.battery_discharge_dc_kw,f.battery_store_withdrawal_kw*ETA_BAT,1e-8,"Battery discharge")
                check(f.pv_dc_available_kw+f.battery_discharge_dc_kw-f.battery_charge_dc_kw-f.curtailed_pv_dc_kw,f.inverter_ac_kw/ETA_INV,1e-8,"DC balance")
                check(f.inverter_ac_kw+f.grid_import_kw-f.grid_export_kw,f.demand_kw,1e-8,"Local AC balance")
                req(f.soc_end_kwh.between(hw.floor-1e-8,hw.maximum+1e-8).all() and f.inverter_ac_kw.between(-1e-8,hw.kva+1e-8).all(),"Hardware limits")
                req(f.battery_charge_dc_kw.between(-1e-8,hw.port+1e-8).all() and f.battery_store_withdrawal_kw.between(-1e-8,hw.port+1e-8).all(),"Battery port")
                req(not ((f.battery_charge_dc_kw>1e-8)&(f.battery_store_withdrawal_kw>1e-8)).any() and not ((f.grid_export_kw>1e-8)&(f.battery_discharge_dc_kw>1e-8)).any(),"Exclusive flow")
                req(np.max(f.battery_charge_dc_kw-np.maximum(f.pv_dc_available_kw-f.direct_pv_ac_kw/ETA_INV,0))<=1e-8 and f.unserved_kw.max()==0,"No grid charging and no hidden ENS")
                if not export:req(f.grid_export_kw.max()<=1e-8,"Zero export proxy")
                if is_bess:f["physical_soc_pct"]=100*(f.soc_end_kwh+hw.modules*(5.12-4.325))/(hw.modules*5.12)
                else:f["physical_soc_pct"]=None
                # Every final clock receives a fresh solve; no cache or historical classification.
                ac=[]
                for i,power in enumerate(f.inverter_ac_kw.to_numpy(float)):
                    ac.append(solve(i,float(power),"final"))
                    if counts["final"]%5000==0:print("CR08B_FRESH_FINAL_AC",counts["final"],flush=True)
                z=pd.concat([f,pd.DataFrame(ac)],axis=1);good=z.status.eq("CONVERGED")
                # Populate failure flags without silently treating unavailable metrics as zero.
                ok=good & z.ok.eq(True) & z.all_bus_ok.eq(True) & z.thermal_ok.eq(True)
                expfail=good & z.pcc_export_kw.gt(1e-6) if not export else pd.Series(False,index=z.index)
                ok=ok & ~expfail
                z["actual_export_violation"]=expfail;z["hard_feasible"]=ok
                req(len(z)==8760 and z.hour_index.is_unique and np.array_equal(z.hour_index,np.arange(8760)),"Final annual clock")
                sums={k:float(z.loc[good,k].sum()) if good.any() else None for k in ("pcc_import_kw","pcc_export_kw","loss_kw","q_loss_kvar")}
                row=dict(cohort=sel["cohort"],geometry=sel["geometry"],condition=label,variant=name,policy=variant["policy"],modules=hw.modules,kva=hw0.kva,panels=0 if is_grid else hw.panels,reserve_pct=sel["selected_reserve_pct"] if is_bess else 20,mode=sel["selected_mode"] if is_bess else "NO_STORAGE",hours=8760,converged=int(good.sum()),failed=int((~ok).sum()),actual_export_violations=int(expfail.sum()),cyclic_iterations=it,demand_kwh=float(d.sum()),pv_dc_kwh=float(gseries.sum()),scalar_import_kwh=float(f.grid_import_kw.sum()),scalar_export_kwh=float(f.grid_export_kw.sum()),curtailed_pv_dc_kwh=float(f.curtailed_pv_dc_kw.sum()),battery_store_withdrawal_kwh=float(f.battery_store_withdrawal_kw.sum()),pcc_import_kwh=sums["pcc_import_kw"],pcc_export_kwh=sums["pcc_export_kw"],loss_kwh=sums["loss_kw"],q_loss_kvarh=sums["q_loss_kvar"],household_min_pu=float(z.loc[good,"household_min_pu"].min()) if good.any() else None,lv_min_pu=float(z.loc[good,"lv_min_pu"].min()) if good.any() else None,all_bus_min_pu=float(z.loc[good,"all_bus_min_pu"].min()) if good.any() else None,all_bus_max_pu=float(z.loc[good,"all_bus_max_pu"].max()) if good.any() else None,peak_trafo_pct=float(z.loc[good,"trafo_pct"].max()) if good.any() else None,peak_line_pct=float(z.loc[good,"line_pct"].max()) if good.any() else None,annual_feasible=bool(ok.all()),pcc_totals_complete=bool(good.all()))
                summaries.append(row);members[name+".csv"]=z.to_csv(index=False).encode()
                print("CR08B_VARIANT "+json.dumps(row,allow_nan=False),flush=True)
            name=sel["cohort"]+"_"+geo+"_"+label+".zip";names.append(name);archives.append(name)
            with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
                for n,raw in members.items():zz.writestr(n,raw)
                zz.writestr("case_manifest.json",pub.canonical(dict(cohort=sel["cohort"],geometry=sel["geometry"],condition=label,plan_sha256=PLAN_SHA,member_sha256={n:pub.sha(raw) for n,raw in members.items()})))
    req(len(summaries)==expected_trajectories and counts["final"]==BATCH["expected_final_rows"]==expected_rows,"Batch coverage")
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
    audit(out,pd.DataFrame(summaries),plan,hist,mapping,profiles,pv,archives).to_csv(out/"batch_hourly_readback.csv",index=False)
    (out/"fixture.json").write_bytes(pub.canonical(dict(status="PASS",controller_fixture=selftest(),direct_legacy_parity=fixtures)))
    rec=dict(status="CR08B_BATCH_COMPLETE_NOT_UNIVERSAL_FEASIBILITY",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],plan_sha256=PLAN_SHA,source_pins=51,batch_id=BATCH["id"],final_annual_trajectories=expected_trajectories,final_hourly_rows=expected_rows,pilot_hourly_rows_audited=87600,batch_hourly_rows_audited=expected_rows,new_AC=sum(counts[k] for k in ("final","dispatch","fixture")),legacy_fixture_wrapper_calls=len(fixtures),legacy_fixture_internal_solver_calls=2*len(fixtures),new_LP=0,historical_AC_reuse=0,historical_dispatch_reuse=0,direct_AC_counts=counts,output_sha256={n:pub.sha((out/n).read_bytes()) for n in names},limitation="Conditional balanced 3/5 kVA proxies, current-state oracle, fresh annual grid-connected only. Unresolved hardware, field, tariff, protection. Nonconverged totals partial; outage replay follows.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr08b_batch_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR08B_BATCH_COMPLETE",json.dumps(rec),flush=True)
if __name__=="__main__":main()
