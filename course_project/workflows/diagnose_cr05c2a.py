"""CR05C2A: independent sample readback and nighttime capability diagnosis."""
from pathlib import Path
import io,json,os,sys,zipfile,subprocess
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,ETA_INV,ETA_BAT
import publish_cr05c2a as pub
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
CLOCK=pd.date_range("2025-01-01",periods=8760,freq="h")
POLICIES=("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT")
RESERVES=(20,40,60)
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def j(p):return json.loads(p.read_bytes())
def sha(p):return pub.sha(p.read_bytes())
def close(a,b,msg,tol=1e-8):
    aa=np.asarray(a,dtype=float);bb=np.asarray(b,dtype=float)
    req(aa.shape==bb.shape and np.isfinite(aa).all() and np.isfinite(bb).all() and np.allclose(aa,bb,rtol=0,atol=tol),msg)
def checked(folder,digest,manifest_digest=None):
    req(sha(folder/"receipt.json")==digest,"Receipt "+str(folder))
    r=j(folder/"receipt.json")
    for n,d in r["output_sha256"].items():req(sha(folder/n)==d,"Receipt member "+n)
    if manifest_digest:
        req(sha(folder/"publication_manifest.json")==manifest_digest,"Manifest "+str(folder))
        m=j(folder/"publication_manifest.json");prefix=folder.relative_to(ROOT).as_posix()+"/"
        names=set(r["output_sha256"])|{"receipt.json"}
        req(set(m["files"])=={prefix+n for n in names},"Manifest scope")
        for n in names:
            raw=(folder/n).read_bytes()
            req(m["files"][prefix+n]=={"sha256":pub.sha(raw),"bytes":len(raw)},"Manifest member "+n)
    return r
def hard(f):
    return f.status.eq("CONVERGED")&(f.min_v_pu>=.95-1e-6)&(f.max_v_pu<=1.05+1e-6)&(f.lv_min_pu>=.95-1e-6)&(f.lv_max_pu<=1.05+1e-6)&(f.max_trafo_pct<=100+1e-4)&(f.max_line_pct<=100+1e-4)
def headroom(f):
    return f.status.eq("CONVERGED")&(f.lv_min_pu>=.951)&(f.lv_max_pu<=1.049)&(f.max_trafo_pct<=99)&(f.max_line_pct<=99)
def main():
    pipeline=pub.gate();prefix="course_project/results/cr05c2a_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr05c2a_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    screen=COURSE/"results/cr05c1_pipeline_3171856417";base=COURSE/"results/cr05b_pipeline_3171775693"
    sr=checked(screen,"3e0a0334701e4865a5bba11e81d032d4f13de867f3a97ea74a38b20c87e535d2","7f4a9f39a8f9eb778c2ee680a07e4f49fc6f51b1207175de3f5d4d6af0f65bd9")
    br=checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    req(sr["source_receipt_sha256"]==sha(base/"receipt.json") and sr["sample_policy_rows"]==14136 and br["annual_policy_rows"]==473040,"Source scope")
    for path,digest in br["source_pins"].items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==digest,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Snapshot "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    refdir=COURSE/"results/cr04b2_pipeline_3166358024";sevdir=COURSE/"results/cr04e3a_pipeline_3169665866"
    checked(refdir,plan["source_receipts"]["cr04b2"])
    checked(sevdir,"bf8b49267bbf77d03a98d9b4475050423329b9151ed3d880fc27b7c1a30a747d","1f832d157f8e73bbf90ce50145e8c34c2fd1bc565dc080a14203359bb74067a1")
    refc=pd.read_csv(refdir/"night_corridors.csv",parse_dates=["timestamp_lst"])
    refs=pd.read_csv(refdir/"corridor_samples.csv",parse_dates=["timestamp_lst"])
    sevc=pd.read_csv(sevdir/"corridors.csv",parse_dates=["timestamp_lst"])
    sevs=pd.read_csv(sevdir/"samples.csv",parse_dates=["timestamp_lst"])
    req((len(refc),len(refs),len(sevc),len(sevs))==(135,2327,505,11708),"Corridor scope")
    old={}
    for label,cs,ss,key in (("REFERENCE",refc,refs,"case"),("SEVERE",sevc,sevs,"cohort")):
        req(not cs.duplicated([key,"timestamp_lst"]).any(),"Corridor keys")
        gg=ss.groupby([key,"timestamp_lst"])
        for x in cs.itertuples(index=False):
            k=(getattr(x,key),x.timestamp_lst);g=gg.get_group(k)
            req(len(g)==x.sample_count and g.feasible.dtype==bool and np.isfinite(g.p_kw).all(),"Corridor sample scope")
            points=g.loc[g.feasible & g.status.eq("CONVERGED"),"p_kw"].to_numpy(float)
            if x.status=="SAMPLED_BAND_AVAILABLE":
                req(len(points)>0 and all(np.any(np.abs(points-v)<=1e-9) for v in (x.candidate_min_p_kw,x.candidate_max_p_kw)),"Historical feasible endpoints")
            else:req(len(points)==0,"Historical unresolved corridor")
            old[(label,*k)]=(points,float(x.night_power_cap_kw))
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
    from run_92395_star_mst import make_territory
    from run_epm_validation import build_net
    import pandapower as pp
    territories={x["id"]:x for x in cfg["territories"]}
    summaries=pd.read_csv(screen/"sample_summary.csv");audit=pd.read_csv(screen/"causal_audit.csv")
    req(len(summaries)==120 and not summaries.duplicated(["cohort","geometry","condition","reserve_pct","policy"]).any(),"Summary scope")
    req(len(audit)==54 and not audit.duplicated(["cohort","reserve_pct","policy"]).any() and audit.hours.eq(8760).all(),"Causal audit scope")
    cases=[];cache_energy={};readback=[];total=0
    for item in plan["cases"]:
        c=item["cohort"];geo=item["geometry"];a,t=c.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][t];trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        demand=trace.sum(axis=1);hw=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        av=pv*hw.panels*.435
        if c not in cache_energy:
            ee={}
            with zipfile.ZipFile(base/(c+".zip")) as z:
                cm=json.loads(z.read("case_manifest.json"))
                req(z.testzip() is None and cm["cohort"]==c and set(z.namelist())=={"case_manifest.json",*cm["member_sha256"]} and len(cm["member_sha256"])==6,"Causal archive "+c)
                for r in RESERVES:
                    for pol in POLICIES:
                        name=f"R{r}_{pol}.csv";raw=z.read(name)
                        au=audit[(audit.cohort==c)&(audit.reserve_pct==r)&(audit.policy==pol)]
                        req(len(au)==1 and pub.sha(raw)==cm["member_sha256"][name]==au.iloc[0].member_sha256,"Causal inner hash")
                        e=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
                        req(e.index.equals(CLOCK),"Causal clock")
                        close(e.demand_kw,demand,"Causal demand");close(e.pv_dc_available_kw,av,"Causal PV")
                        close(e.soc_start_kwh,np.roll(e.soc_end_kwh.to_numpy(),1),"Causal SOC continuity")
                        req(e.soc_start_kwh.min()>=hw.reserve(r/100)-1e-8 and e.soc_start_kwh.max()<=hw.maximum+1e-8,"Causal SOC bounds")
                        ee[(r,pol)]=e
            cache_energy[c]=ee
        ee=cache_energy[c]
        with zipfile.ZipFile(screen/(c+"_"+geo+".zip")) as z:
            req(z.testzip() is None and set(z.namelist())=={"sample_points.csv","case_manifest.json"},"Sample ZIP")
            cm=json.loads(z.read("case_manifest.json"));raw=z.read("sample_points.csv")
        req(cm["cohort"]==c and cm["geometry"]==geo and pub.sha(raw)==cm["sample_sha256"],"Sample inner hash")
        f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
        keys=["hour_index","condition","reserve_pct","policy"]
        req(len(f)==12*cm["clock_count"] and not f.duplicated(keys).any() and f.hour_index.between(0,8759).all(),"Sample keys")
        req(f.cohort.eq(c).all() and f.geometry.eq(geo).all() and f.modules.eq(hw.modules).all(),"Sample identity")
        req(np.array_equal(CLOCK[f.hour_index.to_numpy()].to_numpy(),f.timestamp_lst.to_numpy()),"Sample clock")
        req(f.all_lv_feasible.dtype==bool and f.headroom_pass.dtype==bool and f.status.eq("CONVERGED").all(),"Sample classification fields")
        req((hard(f)==f.all_lv_feasible).all() and (headroom(f)==f.headroom_pass).all(),"Independent AC classification")
        req(f.q_selected_kvar.eq(0).all(),"Q assumption")
        close(f.pcc_signed_kw-f.gross_demand_kw+f.scheduled_inverter_kw-f.loss_kw,f.balance_residual_kw,"AC balance",1e-6)
        req(f.balance_residual_kw.abs().max()<.002,"AC balance tolerance")
        union=set(f.hour_index);req(len(union)==cm["clock_count"],"Sample clock union")
        for (label,r,pol),g in f.groupby(["condition","reserve_pct","policy"]):
            s=summaries[(summaries.cohort==c)&(summaries.geometry==geo)&(summaries.condition==label)&(summaries.reserve_pct==r)&(summaries.policy==pol)]
            req(len(s)==1 and set(g.hour_index)==union,"Matched sample clocks")
            s=s.iloc[0];bad=g[~g.all_lv_feasible];e=ee[(r,pol)].iloc[g.hour_index.to_numpy()]
            pf,length=(.98,1.) if label=="REFERENCE" else (.95,1.6)
            req(g.pf.eq(pf).all() and g.load_pf.eq(pf).all() and g.length_factor.eq(length).all(),"Electrical condition")
            for x,y in (("gross_demand_kw","demand_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("scheduled_inverter_kw","inverter_ac_kw"),("scheduled_import_kw","grid_import_kw"),("scheduled_export_kw","grid_export_kw"),("battery_soc_usable_kwh","soc_end_kwh")):close(g[x],e[y],"Sample causal "+x)
            counts=(len(g),len(g),len(bad),int((bad.pv_dc_available_kw<=1e-9).sum()),int((~g.headroom_pass).sum()))
            req(counts==tuple(int(s[k]) for k in ("points","converged","failed_points","night_failed_points","headroom_failed_points")),"Sample summary counts")
            for x,y in (("lv_min_pu","min_lv_v"),("max_trafo_pct","peak_trafo_pct"),("max_line_pct","peak_line_pct")):
                val=g[x].min() if x=="lv_min_pu" else g[x].max()
                req(abs(float(val)-float(s[y]))<1e-8,"Sample summary extrema")
            req((bad.pv_dc_available_kw<=1e-9).all(),"Night failures only")
            readback.append(dict(cohort=c,geometry=geo,condition=label,reserve_pct=r,policy=pol,points=len(g),failed_points=len(bad),member_sha256=pub.sha(raw),status="PASS"))
        req(f.groupby(["condition","reserve_pct","policy"]).ngroups==12,"Sample groups")
        total+=len(f);cases.append((item,trace,hw,ee,f))
    req(total==14136 and len(readback)==120 and len(cache_energy)==9,"All sample audit")
    pd.DataFrame(readback).to_csv(out/"sample_readback.csv",index=False)
    print("CR05C2A_SAMPLE_READBACK_PASS 14136",flush=True)
    def eventkey(item,label,i):
        return (label,item["source_case"] if label=="REFERENCE" else item["cohort"],CLOCK[int(i)])
    event_count=missing=0
    for item,trace,hw,ee,f in cases:
        for (label,i),g in f[~f.all_lv_feasible].groupby(["condition","hour_index"]):
            event_count+=1
            if eventkey(item,label,i) not in old:missing+=1
    req(653<=event_count<=800 and missing<=64,"Bounded missing corridor scope")
    events=[];new=[];historical_events=new_events=0
    for item,trace,hw,ee,f in cases:
        c=item["cohort"];geo=item["geometry"];a,t=c.split("_");a0="A0" if a=="SHARED" else a;nets={}
        for (label,i),g in f[~f.all_lv_feasible].groupby(["condition","hour_index"]):
            i=int(i);ts=CLOCK[i];loads=trace.iloc[i];d=float(loads.sum())
            pf,length=(.98,1.) if label=="REFERENCE" else (.95,1.6)
            cap=min(d,hw.kva,hw.port*ETA_INV*ETA_BAT);key=eventkey(item,label,i)
            if key in old:
                points,oldcap=old[key]
                req(oldcap<=cap+1e-6 and (points<=oldcap+1e-6).all() and (points>=0).all(),"Historical sampled power")
                points=points[points<=cap+1e-8];origin="HISTORICAL_SAMPLES";historical_events+=1
            else:
                if label not in nets:
                    ids=list(trace.columns)
                    terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,a0,t,ids,length)
                    net,meta=build_net(terr,"head")
                    req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==hw.kva,"Network identity")
                    nets[label]=(terr,net,meta)
                terr,net,meta=nets[label];measured={}
                def evaluate(p):
                    p=float(p)
                    if p in measured:return measured[p]
                    q=v.solve_ac_hour(net,meta,terr,ts,loads,pf,p,hw.kva,0.,0.,9,"pvbess",pp)
                    ok=False;lvmin=lvmax=None
                    if q["status"]=="CONVERGED":
                        lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                        req(np.isfinite(lv).all() and q["q_selected_kvar"]==0.,"Probe LV/Q")
                        lvmin=float(lv.min());lvmax=float(lv.max())
                        pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                        req(abs(pcc-d+p-float(q["loss_kw"]))<.002,"Probe AC balance")
                        ok=bool(q["min_v_pu"]>=.95-1e-6 and q["max_v_pu"]<=1.05+1e-6 and lvmin>=.95-1e-6 and lvmax<=1.05+1e-6 and q["max_trafo_pct"]<=100+1e-4 and q["max_line_pct"]<=100+1e-4)
                    measured[p]=ok
                    new.append(dict(cohort=c,geometry=geo,condition=label,hour_index=i,timestamp_lst=str(ts),p_kw=p,status=q["status"],feasible=ok,lv_min_pu=lvmin,lv_max_pu=lvmax,max_trafo_pct=q["max_trafo_pct"],max_line_pct=q["max_line_pct"]))
                    return ok
                for p in np.linspace(0,cap,17):evaluate(p)
                grid=sorted(measured);good=[p for p in grid if measured[p]]
                if good and good[0]>0:
                    lo=max(p for p in grid if p<good[0]);hi=good[0]
                    for _ in range(6):
                        mid=(lo+hi)/2
                        if evaluate(mid):hi=mid
                        else:lo=mid
                points=np.asarray([p for p,ok in measured.items() if ok]);oldcap=cap
                origin="NEW_SAMPLED_CORRIDOR";new_events+=1
            for x in g.itertuples(index=False):
                e=ee[(x.reserve_pct,x.policy)].iloc[i]
                soc=float(e.soc_start_kwh);floor=hw.floor;reserve=hw.reserve(x.reserve_pct/100)
                pr=min(cap,max(0,soc-reserve)*ETA_INV*ETA_BAT)
                physical=min(cap,max(0,soc-floor)*ETA_INV*ETA_BAT)
                req(abs(float(x.scheduled_inverter_kw)-pr)<1e-8,"Night causal maximum")
                pmin=float(np.min(points)) if len(points) else None
                if pmin is None:kind="NO_FEASIBLE_TESTED_POINT"
                elif pmin<=pr+1e-8:kind="FEASIBLE_TESTED_POINT_WITHIN_RESERVE"
                elif pmin<=physical+1e-8:kind="PHYSICAL_FLOOR_RELEASE_COULD_REACH_TESTED_POINT"
                else:kind="PREHOUR_SOC_INSUFFICIENT_FOR_TESTED_POINT"
                events.append(dict(cohort=c,geometry=geo,condition=label,hour_index=i,timestamp_lst=str(ts),reserve_pct=x.reserve_pct,policy=x.policy,
                    cause=kind,origin=origin,tested_cap_kw=oldcap,physical_power_cap_kw=cap,required_tested_p_kw=pmin,
                    causal_inverter_kw=float(x.scheduled_inverter_kw),soc_start_kwh=soc,physical_floor_kwh=floor,reserve_floor_kwh=reserve,
                    available_p_reserve_kw=pr,available_p_physical_kw=physical,
                    store_needed_kwh=None if pmin is None else pmin/(ETA_INV*ETA_BAT),
                    reserve_preserving_shortfall_kwh=None if pmin is None else max(0,pmin/(ETA_INV*ETA_BAT)-max(0,soc-reserve)),
                    physical_floor_shortfall_kwh=None if pmin is None else max(0,pmin/(ETA_INV*ETA_BAT)-max(0,soc-floor)),
                    voltage_low=bool(x.lv_min_pu<.95-1e-6 or x.min_v_pu<.95-1e-6),trafo_over=bool(x.max_trafo_pct>100+1e-4)))
    event=pd.DataFrame(events);req(len(event)==3918 and historical_events+new_events==event_count and new_events==missing and len(new)<=23*missing,"Diagnosis coverage")
    req(not event.duplicated(["cohort","geometry","condition","hour_index","reserve_pct","policy"]).any(),"Diagnosis unique keys")
    event.to_csv(out/"event_diagnosis.csv",index=False)
    summary=event.groupby(["cohort","geometry","condition","reserve_pct","policy","cause","origin"],dropna=False).agg(failed_points=("hour_index","size"),required_tested_store_sum_kwh=("store_needed_kwh",lambda x:x.sum(min_count=1)),reserve_shortfall_sum_kwh=("reserve_preserving_shortfall_kwh",lambda x:x.sum(min_count=1)),physical_shortfall_sum_kwh=("physical_floor_shortfall_kwh",lambda x:x.sum(min_count=1))).reset_index()
    summary.to_csv(out/"diagnosis_summary.csv",index=False)
    pd.DataFrame(new,columns=["cohort","geometry","condition","hour_index","timestamp_lst","p_kw","status","feasible","lv_min_pu","lv_max_pu","max_trafo_pct","max_line_pct"]).to_csv(out/"new_corridor_samples.csv",index=False)
    names=("sample_readback.csv","event_diagnosis.csv","diagnosis_summary.csv","new_corridor_samples.csv")
    rec=dict(status="CR05C2A_CAUSAL_FAILURE_DIAGNOSIS_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],source_sample_receipt_sha256=sha(screen/"receipt.json"),sample_rows_audited=total,summary_groups_audited=120,failed_policy_rows=len(event),distinct_geometry_condition_events=event_count,historical_event_corridors=historical_events,new_event_corridors=new_events,new_AC=len(new),new_LP=0,full_year_AC_runs=0,controller_changes=0,output_sha256={n:sha(out/n) for n in names},limitation="Tested feasible injection points only, not a continuous envelope or necessary minimum. Historical reference cap can be lower than installed current cap. Unreachable tested points do not prove all unsampled points unreachable. SOC comparisons are isolated counterfactuals, not causal dispatch or annual feasibility. No reserve release adopted.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05c2a_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR05C2A_PASS "+json.dumps(rec,allow_nan=False),flush=True)
if __name__=="__main__":main()
