"""CR05D3: five remaining geometries; original causal HOLD dispatch."""
from pathlib import Path
import io,json,os,sys,zipfile,subprocess
import numpy as np
import pandas as pd
from causal_cr05 import Hardware
from diagnose_cr05c2a import checked,sha,j,req,close,CLOCK,POLICIES
from audit_cr05d2 import audit_d2
import publish_cr05d3 as pub
ROOT=pub.ROOT;COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
MODES=((20,"HOLD"),(40,"HOLD"),(60,"HOLD"))
def main():
    pipeline=pub.gate();prefix="course_project/results/cr05d3_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr05d3_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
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
    territories={x["id"]:x for x in cfg["territories"]}
    prior_count=audit_d2(out)
    qualified=pd.read_csv(screen/"causal_audit.csv")
    req(len(qualified)==54 and qualified.hours.sum()==473040,"Causal source readback scope")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    sys.path.insert(0,str(SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"))
    from run_epm_validation import build_net
    from run_92395_star_mst import make_territory
    import pandapower as pp
    summaries=[];names=["cr05d2_readback.csv"];new=prior=0
    cases=[("A0_113699","mapped"),("A0_85398","mapped"),("A1_85398","mapped"),("SHARED_92395","star"),("SHARED_92395","mst")]
    for c,geo in cases:
        a,t=c.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][t];item=next(x for x in plan["cases"] if x["cohort"]==c and x["geometry"]==geo)
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        d=trace.sum(axis=1).to_numpy(float);h=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        av=(pv*h.panels*.435).to_numpy(float);night=av<=1e-9
        states=[(tuple(row),float(g)) for row,g in zip(trace.to_numpy(float),av)]
        for label,pf,length in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
            terr=make_territory(houses,trafos,Territory,geo,length) if a=="SHARED" else v.new_territory(SNAP,a0,t,ids,length);net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==h.kva,"Network identity")
            cache={};members={}
            def register(i,p,r):
                cache.setdefault(states[int(i)],[]).append((float(p),r))
            def get_record(w):
                good=w["status"]=="CONVERGED"
                ok=good and all(float(w[k])>=.95-1e-6 for k in ("min_v_pu","lv_min_pu")) and all(float(w[k])<=1.05+1e-6 for k in ("max_v_pu","lv_max_pu")) and float(w["max_trafo_pct"])<=100+1e-4 and float(w["max_line_pct"])<=100+1e-4
                if good:req(float(w["q_selected_kvar"])==0. and abs(float(w["balance_residual_kw"]))<.002,"AC balance")
                return dict(ok=bool(ok),status=w["status"],min_v_pu=float(w["min_v_pu"]) if good else None,max_v_pu=float(w["max_v_pu"]) if good else None,pcc_signed_kw=float(w["pcc_signed_kw"]) if good and "pcc_signed_kw" in w else None,pcc_q_kvar=float(w["pcc_q_kvar"]) if good and "pcc_q_kvar" in w else None,lv_min_pu=float(w["lv_min_pu"]) if good else None,lv_max_pu=float(w["lv_max_pu"]) if good else None,max_trafo_pct=float(w["max_trafo_pct"]) if good else None,max_line_pct=float(w["max_line_pct"]) if good else None,loss_kw=float(w["loss_kw"]) if good else None)
            with zipfile.ZipFile(base/(c+".zip")) as z:
                m=json.loads(z.read("case_manifest.json"))
                req(m["cohort"]==c and z.testzip() is None,"Causal archive identity")
                # Prior signed annual reference PV-only points and matched causal sample.
                with zipfile.ZipFile(screen/(c+"_"+geo+".zip")) as zz:
                    mm=json.loads(zz.read("case_manifest.json"));b=zz.read("sample_points.csv");req(pub.sha(b)==mm["sample_sha256"],"Sample hash")
                f=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]);frames=[f[f.condition.eq(label)]]
                if label=="REFERENCE":
                    with zipfile.ZipFile(b0dir/(c+"_"+geo+"_B0.zip")) as zz:
                        mm=json.loads(zz.read("case_manifest.json"));b=zz.read("ac_hourly.csv");req(pub.sha(b)==mm["member_sha256"]["ac_hourly.csv"],"B0 hash")
                    frames.append(pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]))
                for f in frames:
                    for w in f.to_dict("records"):
                        i=CLOCK.get_loc(w["timestamp_lst"])
                        req(abs(float(w["gross_demand_kw"])-d[i])<1e-8 and abs(float(w["pv_dc_available_kw"])-av[i])<1e-8 and float(w["load_pf"])==pf and float(w["q_selected_kvar"])==0.,"Prior inputs")
                        r=get_record(w);req(r["ok"]==bool(w["all_lv_feasible"]),"Prior classification")
                        register(i,w["scheduled_inverter_kw"],r)
                for r,mode in MODES:
                    for pol in POLICIES:
                        tag=f"R{r}_{mode}_{pol}";member=f"R{r}_{pol}.csv";b=z.read(member)
                        q=qualified[(qualified.cohort==c)&(qualified.reserve_pct==r)&(qualified.policy==pol)]
                        req(len(q)==1 and pub.sha(b)==m["member_sha256"][member]==q.iloc[0].member_sha256,"Trajectory qualification")
                        f=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]);req(pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK),"Clock")
                        close(f.demand_kw,d,"Demand");close(f.pv_dc_available_kw,av,"PV")
                        rows=[]
                        for i,power in enumerate(f.inverter_ac_kw.to_numpy(float)):
                            req(0<=power<=h.kva+1e-8,"Inverter P")
                            entries=cache.setdefault(states[i],[])
                            found=[x for pp0,x in entries if abs(pp0-power)<=1e-10]
                            if found:
                                req(all(x["ok"]==found[0]["ok"] and x["status"]==found[0]["status"] for x in found),"Exact state classification parity")
                                x=found[0].copy();origin="SIGNED_OR_MATCHED_REUSE";prior+=1
                            else:
                                w=v.solve_ac_hour(net,meta,terr,CLOCK[i],trace.iloc[i],pf,power,h.kva,av[i],0.,9,"pvbess",pp)
                                if w["status"]=="CONVERGED":
                                    lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                                    pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
                                    w.update(lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),pcc_signed_kw=pcc,pcc_q_kvar=float(net.res_ext_grid.q_mvar.sum())*1000/3,balance_residual_kw=pcc-d[i]+power-float(w["loss_kw"]))
                                x=get_record(w);entries.append((power,x.copy()));origin="NEW_AC";new+=1
                                if new%5000==0:print("CR05D3_NEW_AC",new,flush=True)
                            rows.append(dict(hour_index=i,timestamp_lst=str(CLOCK[i]),pv_dc_kw=av[i],inverter_kw=power,origin=origin,**x))
                        g=pd.DataFrame(rows);req(len(g)==8760 and np.array_equal(g.hour_index,np.arange(8760)),"Annual scope")
                        good=g.status.eq("CONVERGED");bad=~g.ok.astype(bool)
                        summaries.append(dict(cohort=c,geometry=geo,condition=label,reserve_pct=r,mode=mode,policy=pol,hours=len(g),converged=int(good.sum()),failed=int(bad.sum()),day_failed=int((bad&~night).sum()),night_failed=int((bad&night).sum()),min_lv_v=float(g.lv_min_pu.min()) if good.any() else None,max_trafo_pct=float(g.max_trafo_pct.max()) if good.any() else None,max_line_pct=float(g.max_line_pct.max()) if good.any() else None,loss_kwh=float(g.loc[good,"loss_kw"].sum()),new_AC=int(g.origin.eq("NEW_AC").sum()),reuse=int(g.origin.ne("NEW_AC").sum())))
                        members[tag+".csv"]=g.to_csv(index=False).encode()
            name=c+"_"+geo+"_"+label+".zip";names.append(name)
            with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for n,b in members.items():z.writestr(n,b)
                z.writestr("case_manifest.json",pub.canonical(dict(cohort=c,geometry=geo,condition=label,member_sha256={n:pub.sha(b) for n,b in members.items()})))
            print("CR05D3_CASE",c,geo,label,flush=True)
    req(len(summaries)==60 and new+prior==525600,"Campaign coverage")
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False);names.append("summary.csv")
    rec=dict(status="CR05D3_ANNUAL_AC_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],annual_policy_rows=525600,prior_d2_readback_rows=prior_count,new_AC=new,reused_AC=prior,new_LP=0,limitation="Five remaining geometries, both conditions; balanced unity-PF inverter proxy, no hardware or island certificate. Retains violations. Loss totals include converged points only. All-bus extrema retained for new and signed sample points; measured PCC columns only when archived or newly solved. Missing historical PCC values remain missing.",output_sha256={n:sha(out/n) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec));files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05d3_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR05D3_PASS",rec,flush=True)
if __name__=="__main__":main()
