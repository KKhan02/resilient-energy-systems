"""CR06C bounded ideal-energized GFM island AC pilot; no equipment approval."""
import io,json,math,os,sys,zipfile,subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,step
from outage_cr06 import outage
from diagnose_cr05c2a import checked,sha,j,req,close,CLOCK,COURSE,SNAP
from audit_cr05d3 import audit_d3
import publish_cr06c as pub
ROOT=pub.ROOT
LIMIT=1e-8
N=8737

def static_ac(net,meta,slack,loads,pf,hw,pp,inject,algorithm="nr"):
    from pandapower.auxiliary import LoadflowNotConverged
    req(int(net.ext_grid.in_service.sum())==1 and bool(net.ext_grid.at[slack,"in_service"]),"Single local forming reference")
    req(not net.trafo.in_service.any() and not net.sgen.in_service.any(),"No upstream or duplicate source")
    req(set(net.bus.index[net.bus.in_service])==set(meta["buses"].values()) and int(net.ext_grid.at[slack,"bus"]) in set(meta["buses"].values()),"Active island bus identity")
    inject(net,meta,loads,pf,3.)
    d=float(loads.sum())
    record=dict(demand_kw=d,demand_kvar=d*math.tan(math.acos(pf)),ac_converged=False,voltage_ok=False,line_ok=False,apparent_ok=False)
    try:
        pp.runpp(net,algorithm=algorithm,init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8,check_connectivity=True)
    except LoadflowNotConverged:
        return dict(record,status="NONCONVERGENT")
    vv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].to_numpy(float)
    ll=net.res_line.loc[meta["line_ids"],"loading_percent"].to_numpy(float)
    p=float(net.res_ext_grid.at[slack,"p_mw"])*1000/3
    q=float(net.res_ext_grid.at[slack,"q_mvar"])*1000/3
    loss=float(net.res_line.loc[meta["line_ids"],"pl_mw"].sum())*1000/3
    qloss=float(net.res_line.loc[meta["line_ids"],"ql_mvar"].sum())*1000/3
    req(len(vv)>0 and len(ll)>0 and np.isfinite(vv).all() and np.isfinite(ll).all() and all(map(math.isfinite,(p,q,loss,qloss))),"Energized LV finite results")
    req(p>=-1e-8 and loss>=-1e-8 and abs(p-d-loss)<.002 and abs(q-record["demand_kvar"]-qloss)<.002,"Isolated AC power balance")
    s=math.hypot(p,q)
    record.update(ac_converged=True,voltage_ok=bool(vv.min()>=.95-1e-6 and vv.max()<=1.05+1e-6),line_ok=bool(ll.max()<=100+1e-4),apparent_ok=bool(s<=hw.kva+LIMIT),required_p_kw=max(0.,p),required_q_kvar=q,required_s_kva=s,loss_kw=loss,q_loss_kvar=qloss,min_lv_pu=float(vv.min()),max_lv_pu=float(vv.max()),max_line_pct=float(ll.max()),status="CONVERGED")
    return record

def fixture(pp,inject):
    def make(isolated):
        n=pp.create_empty_network(f_hz=60)
        if isolated:
            hv=pp.create_bus(n,vn_kv=13.2,in_service=False)
            b1=pp.create_bus(n,vn_kv=.24)
            b0=pp.create_bus(n,vn_kv=.24)
            pp.create_ext_grid(n,hv,vm_pu=1.,in_service=False)
            pp.create_transformer_from_parameters(n,hv,b0,sn_mva=.015,vn_hv_kv=13.2,vn_lv_kv=.24,vk_percent=3.,vkr_percent=1.8,pfe_kw=0.,i0_percent=0.,in_service=False)
            pp.create_sgen(n,b0,p_mw=0.,q_mvar=0.,in_service=False)
        else:
            b0=pp.create_bus(n,vn_kv=.24)
            b1=pp.create_bus(n,vn_kv=.24)
        sl=pp.create_ext_grid(n,b0,vm_pu=1.)
        li=pp.create_line_from_parameters(n,b0,b1,length_km=.1,r_ohm_per_km=.2,x_ohm_per_km=.1,c_nf_per_km=0,max_i_ka=.1)
        ld=pp.create_load(n,b1,p_mw=0,q_mvar=0)
        return n,dict(buses={"root":b0,"load":b1},loads={"fixture":ld},line_ids=[li]),sl
    h=Hardware(1,5)
    results={}
    for name,isolated,algorithm in (("simple_bfsw",False,"bfsw"),("simple_nr",False,"nr"),("isolated_reordered_nr",True,"nr")):
        n,m,sl=make(isolated)
        x=static_ac(n,m,sl,pd.Series({"fixture":1.}),.95,h,pp,inject,algorithm=algorithm)
        req(x["ac_converged"] and x["required_p_kw"]>1 and x["required_q_kvar"]>x["demand_kvar"] and x["required_s_kva"]>x["required_p_kw"] and x["min_lv_pu"]<1 and x["voltage_ok"] and x["line_ok"] and x["apparent_ok"],"Synthetic lossy island fixture "+name)
        req(step(x["required_p_kw"],0.,h.floor,h,.2,grid=False,export=False)["local_supply_kw"]<=LIMIT,"Slack not counted as free energy")
        results[name]=x
    base=results["simple_bfsw"]
    tolerances={"required_p_kw":1e-4,"required_q_kvar":1e-4,"required_s_kva":1e-4,"loss_kw":1e-4,"q_loss_kvar":1e-4,"min_lv_pu":1e-7,"max_lv_pu":1e-7,"max_line_pct":1e-3}
    for name in ("simple_nr","isolated_reordered_nr"):
        for key,tol in tolerances.items():
            req(abs(results[name][key]-base[key])<=tol,"Island fixture parity "+name+" "+key)
    return dict(status="PASS",fixture_AC=3,solver="nr",parity_tolerances=tolerances,results=results)

def main():
    pipeline=pub.gate();prefix="course_project/results/cr06c_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr06c_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    audited=audit_d3(out)
    bdir=COURSE/"results/cr06b_pipeline_3174857931"
    receipt=checked(bdir,"bb920854c74f6521454ac935ca89be1a75107319f212654e5955b74dcf0de4d3")
    req(receipt["summary_rows"]==160 and receipt["event_rows_stored"]==698960,"CR06B evidence")
    base=COURSE/"results/cr05b_pipeline_3171775693"
    br=checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    for path,digest in br["source_pins"].items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==digest,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Snapshot "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    ratings={x["id"]:x["inverter_operating_kva"] for x in cfg["territories"]}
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
    from run_92395_star_mst import make_territory
    import pandapower as pp
    f=fixture(pp,v.inject_individual_loads);(out/"fixture.json").write_bytes(pub.canonical(f))
    sums=pd.read_csv(bdir/"summary.csv")
    keys=["cohort","geometry","condition","reserve_pct","mode","policy"]
    req(len(sums)==160 and not sums.duplicated(keys).any(),"Outage trajectories")
    events=[];hourly=[];snapshots=[];pairs=0
    for item in plan["cases"]:
        c=item["cohort"];geo=item["geometry"];a,t=c.split("_");assignment="A0" if a=="SHARED" else a
        ids=groups[assignment][t];h=Hardware(int(item["modules"]),int(ratings[t]))
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        demand=trace.sum(axis=1).to_numpy(float);av=(pv*h.panels*.435).to_numpy(float)
        for condition,pf,length in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
            terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,assignment,t,ids,length)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==h.kva,"Island network identity")
            # Open upstream transformer; disable upstream voltage source and original PQ inverter.
            net.ext_grid.loc[:,"in_service"]=False;net.trafo.loc[:,"in_service"]=False;net.sgen.loc[:,"in_service"]=False
            net.bus.loc[~net.bus.index.isin(list(meta["buses"].values())),"in_service"]=False
            slack=pp.create_ext_grid(net,meta["inv_bus"],vm_pu=1.,name="CONDITIONAL_IDEAL_GFM")
            req(set(meta["line_ids"])==set(net.line.index[net.line.in_service]),"Active island line identity")
            import networkx as nx
            graph=nx.Graph();graph.add_nodes_from(meta["buses"].values())
            graph.add_edges_from((int(net.line.at[i,"from_bus"]),int(net.line.at[i,"to_bus"])) for i in meta["line_ids"])
            req(set(graph.nodes)==set(meta["buses"].values()) and nx.is_connected(graph),"Connected island LV graph")
            cache={}
            grp=sums[(sums.cohort==c)&(sums.geometry==geo)&(sums.condition==condition)]
            with zipfile.ZipFile(bdir/(c+"_"+geo+".zip")) as z:
                m=json.loads(z.read("case_manifest.json"));req(m["cohort"]==c and m["geometry"]==geo,"Event archive identity")
                for (reserve,mode),g in grp.groupby(["reserve_pct","mode"]):
                    req(len(g)==2 and set(g.policy)=={"SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"},"Matched policy coverage")
                    x=g[g.policy.eq("SURPLUS_EXPORT")].iloc[0];y=g[g.policy.eq("MATCHED_ZERO_EXPORT")].iloc[0]
                    req(int(x.modules)==h.modules and int(x.kva)==h.kva and int(y.modules)==h.modules and int(y.kva)==h.kva,"Fixed hardware")
                    frames=[]
                    for w in (x,y):
                        supported=w.source.startswith("cr05c2")
                        file=COURSE/"results"/w.source/(c+("_"+condition if supported else "")+".zip")
                        member=f"R{reserve}_{mode}_{w.policy}_annual.csv" if supported else f"R{reserve}_{w.policy}.csv"
                        with zipfile.ZipFile(file) as src:
                            raw=src.read(member);req(pub.sha(raw)==w.source_member_sha256,"Original chronological dispatch")
                        f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
                        req(pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK),"Source clock")
                        close(f.demand_kw,demand,"Demand");close(f.pv_dc_available_kw,av,"PV")
                        close(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),"Cyclic SOC")
                        frames.append(f)
                    req(all(np.array_equal(frames[0][k].to_numpy(),frames[1][k].to_numpy()) for k in ("demand_kw","pv_dc_available_kw","soc_start_kwh")),"Matched outage inputs")
                    req(x.event_member==y.event_member and x.event_member_sha256==y.event_member_sha256,"Matched events")
                    raw=z.read(x.event_member);req(pub.sha(raw)==x.event_member_sha256==m["member_sha256"][x.event_member],"Original event evidence")
                    e=pd.read_csv(io.BytesIO(raw));req(len(e)==N and np.array_equal(e.start_hour,np.arange(N)) and np.isfinite(e.to_numpy(float)).all(),"Event coverage")
                    socs=frames[0].soc_start_kwh.to_numpy(float)
                    close(e.start_soc_store_kwh,socs[:N],"Initial SOC",1e-8)
                    selectors={"FIRST":0,"LAST":N-1,"MIN_INITIAL_SOC":int(np.argmin(socs[:N])),"MAX_INITIAL_SOC":int(np.argmax(socs[:N])),"WORST_ENS":int(e.gfm_ens_kwh.idxmax()),"BEST_ENS":int(e.gfm_ens_kwh.idxmin()),"MAX_START_LOAD":int(np.argmax(demand[:N]))}
                    night=np.flatnonzero(av[:N]<=1e-9)
                    if len(night):selectors["MAX_NIGHT_START_LOAD"]=int(night[np.argmax(demand[night])])
                    pairs+=1
                    for start in sorted(set(selectors.values())):
                        reasons="|".join(k for k,i in selectors.items() if i==start)
                        soc=float(socs[start]);start_soc=soc
                        scalar=outage(CLOCK[start:start+24],demand[start:start+24],av[start:start+24],soc,h,"GFM")
                        lost=np.asarray([u["unserved_kw"] for u in scalar]);fail=np.flatnonzero(lost>LIMIT)
                        energy_prefix=int(fail[0]) if len(fail) else 24
                        req(abs(lost.sum()-float(e.iloc[start].gfm_ens_kwh))<1e-7 and energy_prefix==int(e.iloc[start].gfm_continuous_full_hours),"CR06B scalar parity")
                        full=0;first_failure="NONE";first_failure_hour=None
                        for offset in range(24):
                            i=start+offset
                            if i not in cache:
                                r=static_ac(net,meta,slack,trace.iloc[i],pf,h,pp,v.inject_individual_loads)
                                cache[i]=dict(cohort=c,geometry=geo,condition=condition,hour_index=i,timestamp_lst=str(CLOCK[i]),pf=pf,route_factor=length,inverter_kva=h.kva,pv_dc_kw=float(av[i]),**r)
                            ac=cache[i]
                            row=dict(cohort=c,geometry=geo,condition=condition,reserve_pct=reserve,mode=mode,start_hour=start,offset=offset,hour_index=i,timestamp_lst=str(CLOCK[i]),soc_start_kwh=None,soc_end_kwh=None,available_ac_kw=None,loss_adjusted_full_service=False)
                            if first_failure!="NONE":
                                row["status"]="NOT_EVALUATED_AFTER_FIRST_FAILURE"
                            else:
                                row["soc_start_kwh"]=soc
                                if not ac["ac_converged"]:reason="NONCONVERGENT"
                                elif not ac["voltage_ok"]:reason="VOLTAGE"
                                elif not ac["line_ok"]:reason="LINE_THERMAL"
                                elif not ac["apparent_ok"]:reason="INVERTER_KVA"
                                else:
                                    required=ac["required_p_kw"]
                                    u=step(required,float(av[i]),soc,h,.2,grid=False,export=False)
                                    row["available_ac_kw"]=u["local_supply_kw"]
                                    reason="ENERGY_OR_DC_PORT" if u["unserved_kw"]>LIMIT else "NONE"
                                    if reason=="NONE":
                                        req(abs(u["local_supply_kw"]-required)<=LIMIT and u["grid_import_kw"]==0 and u["grid_export_kw"]==0 and h.floor-LIMIT<=u["soc_end_kwh"]<=h.maximum+LIMIT,"Resource balance")
                                        soc=u["soc_end_kwh"];row["soc_end_kwh"]=soc;row["loss_adjusted_full_service"]=True;full+=1
                                if reason!="NONE":first_failure=reason;first_failure_hour=offset
                                row["status"]="FULL_SERVICE_CONDITIONAL" if reason=="NONE" else reason
                            hourly.append(row)
                        req(full<=energy_prefix,"Loss-aware full-service prefix cannot improve lossless prefix")
                        events.append(dict(cohort=c,geometry=geo,condition=condition,reserve_pct=reserve,mode=mode,start_hour=start,selectors=reasons,initial_soc_kwh=start_soc,last_full_service_soc_kwh=soc,energy_only_ens_kwh=float(e.iloc[start].gfm_ens_kwh),energy_only_full_prefix_h=energy_prefix,conditional_ac_full_prefix_h=full,first_failure=first_failure,first_failure_offset=first_failure_hour,source_member_sha256=x.source_member_sha256,event_member_sha256=x.event_member_sha256,matched_policy_count=2))
            snapshots.extend(cache.values())
            print("CR06C_CASE",c,geo,condition,"unique full-load snapshots",len(cache),flush=True)
    req(pairs==80 and 80<=len(events)<=640 and len(hourly)==24*len(events) and len(snapshots)<=len(hourly),"Bounded pilot scope")
    pd.DataFrame(snapshots).to_csv(out/"island_snapshots.csv",index=False)
    pd.DataFrame(events).to_csv(out/"event_prefix_summary.csv",index=False)
    pd.DataFrame(hourly).to_csv(out/"event_prefix_hourly.csv",index=False)
    names=["cr05d3_readback.csv","fixture.json","island_snapshots.csv","event_prefix_summary.csv","event_prefix_hourly.csv"]
    rec=dict(status="CR06C_CONDITIONAL_ISLAND_PILOT_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],prior_d3_readback_rows=audited,matched_trajectory_pairs=pairs,selected_events=len(events),selected_event_hours=len(hourly),new_AC=len(snapshots)+3,fixture_AC=3,solver="nr",new_LP=0,limitation="Ideal energized GFM at provisional head, balanced static LV proxy, 1 pu reference, isolated upstream, no partial-load allocation, no continued SOC after first infeasible full-load hour, sampled only. GFM Q capability and dynamics/black start/protection not established.",output_sha256={n:sha(out/n) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec));files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr06c_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR06C_PASS",rec,flush=True)
if __name__=="__main__":main()
