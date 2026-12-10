"""Final actual-SOC bounded static island qualification. No field or startup claim."""
import io,json,os,sys,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import publish_cr08c2b as pub
from run_cr08c2a import pin,PLAN_SHA,SOURCES,METHODS,CLOCK,N,TOL,COURSE,ROOT,SNAP
from run_cr06c import static_ac,fixture
from causal_cr05 import Hardware,step
from outage_cr06 import outage
from audit_cr08b_hourly import req,close
EVENT_DIR=COURSE/"results/cr08c2a_pipeline_3180845929"
EVENT_MANIFEST="0dde0fd1bac13a7a3ebfcc3ba5bae8c5a0b0eeede8db57cfa992cacc6c1d236d"
EXTRA={"run_cr06c.py":"2dfd3401c3ff50c79cbf270e8b1cda45d53180c9bad2990fae2c398724f681c1","run_cr08c2a.py":"9a68c3aa19505fcf8ba407427727f6c929fad264f0a79aca94c831af94c0932e","publish_cr08c2a.py":"f18e68d8bfa63177ed85aeb42ffbb55cb0a82512363d3900fbd101a4656bc902"}
KEY=["cohort","geometry","condition","variant"]
def authenticate(folder,digest):
    prefix=folder.relative_to(ROOT).as_posix()+"/"
    m=json.loads(pin(prefix+"publication_manifest.json",digest))
    for path,info in m["files"].items():
        req(path.startswith(prefix) and "/" not in path[len(prefix):],"Publication path")
        b=(ROOT/path).read_bytes()
        req(len(b)==info["bytes"] and pub.sha(b)==info["sha256"],"Publication member "+path)
    return m
def main():
    pipeline=pub.gate();prefix="course_project/results/cr08c2b_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr08c2b_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    plan=json.loads(pin("course_project/config/CR08A_PLAN.json",PLAN_SHA))
    req(len(plan["source_sha256"])==51,"Source count")
    for p,d in plan["source_sha256"].items():pin(p,d)
    for p,d in {**METHODS,**EXTRA}.items():pin("course_project/workflows/"+p,d)
    authenticate(EVENT_DIR,EVENT_MANIFEST)
    receipt=json.loads((EVENT_DIR/"receipt.json").read_bytes())
    req(receipt["events"]==873700 and receipt["annual_rows_audited"]==876000 and receipt["source_manifests"]==SOURCES and receipt["plan_sha256"]==PLAN_SHA,"C2a receipt")
    for folder,digest in SOURCES.items():authenticate(COURSE/"results"/folder,digest)
    sums=pd.read_csv(EVENT_DIR/"summary.csv");au=pd.read_csv(EVENT_DIR/"source_audit.csv")
    req(len(sums)==len(au)==100 and not sums.duplicated(KEY).any() and not au.duplicated(KEY).any() and au.status.eq("PASS_STORED_HOURLY_AUDIT").all(),"Source key coverage")
    req(int(au.hours.sum())==876000 and int(au.converged.sum())==876000 and int(au.failed.sum())==3447,"Source audit totals")
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=json.loads((vdir/"outputs/run_01/input_manifest_v6_2.json").read_bytes())
    req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"House mapping/clock")
    pv=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp").nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(CLOCK),"PV clock")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_epm_validation import build_net
    from run_92395_star_mst import make_territory
    import pandapower as pp
    import networkx as nx
    fx=fixture(pp,v.inject_individual_loads)
    (out/"fixture.json").write_bytes(pub.canonical(fx))
    events=[];hourly=[];snapshots=[];audits=[];seen=set()
    for sel in plan["cases"]:
        c=sel["cohort"];geo=sel["geometry"];tid=sel["territory"];a=sel["assignment"];assign="A0" if a=="SHARED" else a
        ids=sel["house_ids"];req(ids==hist["groups"][assign][tid],"House identity")
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        demand=trace.sum(axis=1).to_numpy(float)
        for cond in plan["conditions"]:
            label=cond["name"];pf=float(cond["pf"]);length=float(cond["route_factor"])
            terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,assign,tid,ids,length)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==sel["kva"],"Network identity")
            net.ext_grid.loc[:,"in_service"]=False;net.trafo.loc[:,"in_service"]=False;net.sgen.loc[:,"in_service"]=False
            net.bus.loc[~net.bus.index.isin(list(meta["buses"].values())),"in_service"]=False
            slack=pp.create_ext_grid(net,meta["inv_bus"],vm_pu=1.,name="CONDITIONAL_IDEAL_GFM")
            req(set(meta["line_ids"])==set(net.line.index[net.line.in_service]),"Active line identity")
            graph=nx.Graph();graph.add_nodes_from(meta["buses"].values());graph.add_edges_from((int(net.line.at[i,"from_bus"]),int(net.line.at[i,"to_bus"])) for i in meta["line_ids"])
            req(set(graph.nodes)==set(meta["buses"].values()) and nx.is_connected(graph),"Connected island graph")
            cache={}
            grp=sums[(sums.cohort==c)&(sums.geometry==geo)&(sums.condition==label)]
            req(len(grp)==5,"Five variants")
            archive=c+"_"+geo+"_"+label+".zip"
            with zipfile.ZipFile(EVENT_DIR/archive) as ez:
                em=json.loads(ez.read("case_manifest.json"))
                req(ez.testzip() is None and (em["cohort"],em["geometry"],em["condition"])==(c,geo,label) and len(em["member_sha256"])==5 and len(ez.namelist())==6,"Event archive identity")
                for variant in plan["variants"]:
                    vn=variant["name"];k=(c,geo,label,vn);req(k not in seen,"Duplicate trajectory");seen.add(k)
                    r=grp[grp.variant.eq(vn)].iloc[0];ar=au[(au.cohort==c)&(au.geometry==geo)&(au.condition==label)&(au.variant==vn)].iloc[0]
                    grid=vn=="GRID_ONLY";bess=vn.startswith("BESS")
                    h=Hardware(sel["modules"] if bess else 0,sel["kva"])
                    req(int(r.modules)==h.modules and int(r.kva)==h.kva and r.policy==variant["policy"],"Frozen hardware/policy")
                    member=vn+".csv"
                    req(r.event_archive==archive and r.event_member==member and r.source_folder==em["source_folder"] and r.source_archive==em["source_archive"] and r.source_folder in SOURCES,"Archive path identity")
                    src=COURSE/"results"/r.source_folder/r.source_archive
                    with zipfile.ZipFile(src) as z:
                        cm=json.loads(z.read("case_manifest.json"));b=z.read(member)
                        req((cm["cohort"],cm["geometry"],cm["condition"],cm["plan_sha256"])==(c,geo,label,PLAN_SHA),"Annual archive identity")
                        req(pub.sha(b)==cm["member_sha256"][member]==r.source_member_sha256==ar.member_sha256,"Annual member hash")
                    f=pd.read_csv(io.BytesIO(b))
                    req(len(f)==8760 and np.array_equal(f.hour_index,np.arange(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp_lst)).equals(CLOCK),"Annual clock")
                    av=np.zeros(8760) if grid else (pv*h.panels*.435).to_numpy(float)
                    soc=f.soc_start_kwh.to_numpy(float)
                    close(f.demand_kw,demand,TOL,"Demand");close(f.pv_dc_available_kw,av,TOL,"PV")
                    close(soc,np.roll(f.soc_end_kwh.to_numpy(float),1),TOL,"SOC continuity")
                    req(soc.min()>=h.floor-TOL and soc.max()<=h.maximum+TOL,"SOC bounds")
                    b=ez.read(member);req(pub.sha(b)==em["member_sha256"][member]==r.event_member_sha256,"Outage member hash")
                    e=pd.read_csv(io.BytesIO(b))
                    req(len(e)==N and np.array_equal(e.start_hour,np.arange(N)) and pd.DatetimeIndex(pd.to_datetime(e.start_timestamp_lst)).equals(CLOCK[:N]),"Event chronology")
                    close(e.start_soc_store_kwh,soc[:N],TOL,"Event initial SOC")
                    close(e.gfm_served_kwh+e.gfm_ens_kwh,e.demand_kwh,1e-8,"Event balance")
                    close(e.gfm_mean_ens_kwh if "gfm_mean_ens_kwh" in e else [e.gfm_ens_kwh.mean()],[r.gfm_mean_ens_kwh],1e-8,"ENS summary")
                    req(int((e.gfm_full_service_hours==24).sum())==int(r.gfm_full_24h_events),"Full events summary")
                    ident=dict(cohort=c,geometry=geo,condition=label,variant=vn,policy=r.policy,modules=h.modules,kva=h.kva,reserve_pct=int(r.reserve_pct),mode=r["mode"],source_member_sha256=r.source_member_sha256,event_member_sha256=r.event_member_sha256)
                    selectors={"FIRST":0,"LAST":N-1,"MIN_INITIAL_SOC":int(np.argmin(soc[:N])),"MAX_INITIAL_SOC":int(np.argmax(soc[:N])),"WORST_ENS":int(e.gfm_ens_kwh.idxmax()),"BEST_ENS":int(e.gfm_ens_kwh.idxmin()),"MAX_START_LOAD":int(np.argmax(demand[:N]))}
                    night=np.flatnonzero(av[:N]<=1e-9)
                    if len(night):selectors["MAX_NIGHT_START_LOAD"]=int(night[np.argmax(demand[night])])
                    for start in sorted(set(selectors.values())):
                        initial=float(soc[start]);state=initial;full=0;failure="NONE";offset_fail=None
                        scalar=outage(CLOCK[start:start+24],demand[start:start+24],av[start:start+24],initial,h,"GFM")
                        lost=np.array([x["unserved_kw"] for x in scalar]);fail=np.flatnonzero(lost>TOL);energy_prefix=int(fail[0]) if len(fail) else 24
                        req(abs(lost.sum()-float(e.iloc[start].gfm_ens_kwh))<1e-7 and energy_prefix==int(e.iloc[start].gfm_continuous_full_hours),"Scalar/event parity")
                        for offset in range(24):
                            i=start+offset
                            row=dict(cohort=c,geometry=geo,condition=label,variant=vn,start_hour=start,offset=offset,hour_index=i,timestamp_lst=str(CLOCK[i]),soc_start_kwh=None,soc_end_kwh=None,available_ac_kw=None,loss_adjusted_full_service=False)
                            if grid:
                                if offset==0:failure="NO_LOCAL_SOURCE";offset_fail=0;row["status"]=failure
                                else:row["status"]="NOT_EVALUATED_AFTER_FIRST_FAILURE"
                            else:
                                if i not in cache:
                                    req(len(cache)<1920,"Per-network snapshot cap")
                                    ac=static_ac(net,meta,slack,trace.iloc[i],pf,h,pp,v.inject_individual_loads)
                                    cache[i]=dict(cohort=c,geometry=geo,condition=label,hour_index=i,timestamp_lst=str(CLOCK[i]),pf=pf,route_factor=length,inverter_kva=h.kva,**ac)
                                ac=cache[i]
                                if failure!="NONE":row["status"]="NOT_EVALUATED_AFTER_FIRST_FAILURE"
                                else:
                                    row["soc_start_kwh"]=state
                                    if not ac["ac_converged"]:reason="NONCONVERGENT"
                                    elif not ac["voltage_ok"]:reason="VOLTAGE"
                                    elif not ac["line_ok"]:reason="LINE_THERMAL"
                                    elif not ac["apparent_ok"]:reason="INVERTER_KVA"
                                    else:
                                        u=step(ac["required_p_kw"],float(av[i]),state,h,.2,grid=False,export=False)
                                        row["available_ac_kw"]=u["local_supply_kw"]
                                        reason="ENERGY_OR_DC_PORT" if u["unserved_kw"]>TOL else "NONE"
                                        if reason=="NONE":
                                            req(abs(u["local_supply_kw"]-ac["required_p_kw"])<=TOL and u["grid_import_kw"]==0 and u["grid_export_kw"]==0 and h.floor-TOL<=u["soc_end_kwh"]<=h.maximum+TOL,"Island resource balance")
                                            state=u["soc_end_kwh"];row["soc_end_kwh"]=state;row["loss_adjusted_full_service"]=True;full+=1
                                    if reason!="NONE":failure=reason;offset_fail=offset
                                    row["status"]="FULL_SERVICE_CONDITIONAL" if reason=="NONE" else reason
                            hourly.append(row)
                        req(full<=energy_prefix and (full==24)==(failure=="NONE"),"Prefix consistency")
                        events.append(dict(**ident,start_hour=start,start_timestamp_lst=str(CLOCK[start]),selectors="|".join(s for s,i in selectors.items() if i==start),initial_soc_kwh=initial,last_full_service_soc_kwh=state,energy_only_ens_kwh=float(e.iloc[start].gfm_ens_kwh),energy_only_full_prefix_h=energy_prefix,conditional_ac_full_prefix_h=full,first_failure=failure,first_failure_offset=offset_fail))
                    audits.append(dict(**ident,annual_hours=8760,event_rows=N,selected_events=len(set(selectors.values())),status="PASS"))
            snapshots.extend(cache.values())
            print("CR08C2B_NETWORK",c,geo,label,"unique_static_AC",len(cache),flush=True)
    expected={(x["cohort"],x["geometry"],c["name"],w["name"]) for x in plan["cases"] for c in plan["conditions"] for w in plan["variants"]}
    req(seen==expected and len(seen)==100 and 100<=len(events)<=800 and len(hourly)==24*len(events) and len(snapshots)<=15360,"Bounded final scope")
    ev=pd.DataFrame(events);hr=pd.DataFrame(hourly);sn=pd.DataFrame(snapshots)
    req(not ev.duplicated(KEY+["start_hour"]).any() and not hr.duplicated(KEY+["start_hour","offset"]).any() and not sn.duplicated(["cohort","geometry","condition","hour_index"]).any(),"Output keys")
    grouped=hr.groupby(KEY+["start_hour"]).loss_adjusted_full_service.sum().reset_index(name="readback_full")
    check=ev.merge(grouped,on=KEY+["start_hour"],validate="one_to_one")
    req(len(check)==len(ev) and check.readback_full.eq(check.conditional_ac_full_prefix_h).all(),"Hourly prefix readback")
    stats=[]
    for k,g in ev.groupby(KEY):
        stats.append(dict(zip(KEY,k),selected_events=len(g),energy_only_full_24h=int(g.energy_only_full_prefix_h.eq(24).sum()),conditional_ac_full_24h=int(g.conditional_ac_full_prefix_h.eq(24).sum()),shortened_vs_energy=int((g.conditional_ac_full_prefix_h<g.energy_only_full_prefix_h).sum()),mean_conditional_prefix_h=float(g.conditional_ac_full_prefix_h.mean()),zero_prefix=int(g.conditional_ac_full_prefix_h.eq(0).sum())))
    req(len(stats)==100,"Trajectory summary")
    pd.DataFrame(audits).to_csv(out/"source_readback.csv",index=False);sn.to_csv(out/"island_snapshots.csv",index=False);ev.to_csv(out/"event_prefix_summary.csv",index=False);hr.to_csv(out/"event_prefix_hourly.csv",index=False);pd.DataFrame(stats).to_csv(out/"trajectory_summary.csv",index=False)
    names=[n for n in pub.NAMES if n not in ("receipt.json","publication_manifest.json")]
    rec=dict(status="CR08C2B_BOUNDED_CONDITIONAL_ISLAND_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],source_event_manifest=EVENT_MANIFEST,source_annual_manifests=SOURCES,plan_sha256=PLAN_SHA,trajectories=100,annual_hours_readback=876000,energy_events_readback=873700,selected_events=len(ev),selected_event_hours=len(hr),unique_static_island_snapshots=len(sn),converged_static=int(sn.ac_converged.sum()),new_AC=len(sn)+3,fixture_AC=3,new_LP=0,grid_only_no_source_events=int(ev.variant.eq("GRID_ONLY").sum()),full_24h_events=int(ev.conditional_ac_full_prefix_h.eq(24).sum()),shortened_vs_energy=int((ev.conditional_ac_full_prefix_h<ev.energy_only_full_prefix_h).sum()),first_failure_counts={str(k):int(v) for k,v in ev.first_failure.value_counts().items()},limitation="Selected nonprobabilistic events only. Ideal energized GFM, PV-only hypothetical, grid-only no source. No partial load allocation or SOC continuation after first failed full-service hour. No dynamic, transfer, black start, equipment or protection approval.",output_sha256={n:pub.sha((out/n).read_bytes()) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec));files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr08c2b_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR08C2B_COMPLETE",json.dumps(rec),flush=True)
if __name__=="__main__":main()
