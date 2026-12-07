"""CR04A: reuse existing Study A AC model at deterministic stress points.
No optimization, no changes to historical schedules. Signed PCC plus loss balance.
"""
from pathlib import Path
import hashlib,io,json,os,sys,zipfile
import numpy as np
import pandas as pd
from annual_cr03a import comparator
from course_dispatch import req
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(p.read_bytes())
def choose(t):
    # Include highest stress in both power-flow directions; every season represented.
    specs=[("gross_peak",t.demand_kw,False),("gross_min",t.demand_kw,True),
      ("PCC_peak",t.pcc_kva_proxy,False),("import_peak",t.grid_import_kw,False),
      ("export_peak",t.grid_export_kw,False),("inverter_peak",t.inverter_ac_kw,False),
      ("PV_peak",t.pv_dc_available_kw,False),("SOC_min",t.battery_soc_usable_kwh,True),
      ("SOC_max",t.battery_soc_usable_kwh,False),("discharge_peak",t.battery_discharge_dc_kw,False),
      ("charge_peak",t.battery_charge_dc_kw,False)]
    selected={}
    for name,s,ascending in specs:
        if float(s.max()-s.min())<1e-10:continue
        for ts in s.sort_values(ascending=ascending,kind="stable").index[:1]:
            selected.setdefault(ts,name)
    for i in [0,2190,4380,6570,8759,12,2202,4392,6582]:
        selected.setdefault(t.index[i],"seasonal_anchor")
    for name,s,ascending in specs:
        if float(s.max()-s.min())<1e-10:continue
        for ts in s.sort_values(ascending=ascending,kind="stable").index[1:2]:
            if len(selected)<24:selected.setdefault(ts,name+"_second")
    # Keep all specified extrema and fill missing positions in a reproducible way.
    for i in np.linspace(0,8759,48,dtype=int):
        selected.setdefault(t.index[i],"calendar_fill")
        if len(selected)>=24:break
    return list(selected.items())[:24]
def main():
    plan=j(COURSE/"config/CR04A_PLAN.json")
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
    for stage,num in (("cr03a","3165454978"),("cr03b","3165663178")):
        folder=COURSE/"results"/(stage+"_pipeline_"+num);r=j(folder/"receipt.json")
        req(sha((folder/"receipt.json").read_bytes())==plan["source_receipts"][stage],"Source receipt "+stage)
        for name,expected in r["output_sha256"].items():req(sha((folder/name).read_bytes())==expected,"Archive file "+name)
        s=pd.read_csv(folder/"annual_summary.csv");s["archive_root"]=str(folder);tables.append(s)
    summary=pd.concat(tables,ignore_index=True);req(len(summary)==44 and summary.case.is_unique,"Annual cases")
    eligible=summary[summary.status.eq("OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED")]
    req(len(eligible)==41,"Eligible cases")
    out=COURSE/"results"/("cr04a_job_"+os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    rows=[];summaries=[];physical=0
    for cohort,ss in eligible.groupby("cohort",sort=True):
        a,territory=cohort.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        for geometry in (("star","mst") if a=="SHARED" else ("mapped",)):
            terr=make_territory(houses,trafos,Territory,geometry,1.) if a=="SHARED" else v.new_territory(SNAP,a0,territory,ids,1.)
            net,meta=build_net(terr,"head")
            req(set(meta["loads"])==set(ids),"Electrical membership")
            for s in ss.itertuples(index=False):
                req(";".join(ids)==s.house_ids and float(terr.trafo["kva"])==s.inverter_limit_kva,"Case identity")
                with zipfile.ZipFile(Path(s.archive_root)/(cohort+".zip")) as z:raw=z.read(s.hourly_member)
                req(sha(raw)==s.hourly_sha256,"Hourly member "+s.case)
                t=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
                req(len(t)==8760 and t.index.equals(trace.index) and np.allclose(t.demand_kw,trace.sum(axis=1),rtol=0,atol=1e-6),"Chronology "+s.case)
                req(np.isfinite(t.to_numpy(float)).all(),"Finite schedule")
                close=t.inverter_ac_kw+t.grid_import_kw-t.grid_export_kw-t.demand_kw
                req(close.abs().max()<1e-5,"Schedule balance")
                matched=comparator(t)
                points=choose(t);req(len(points)==24,"Point selection")
                batch=[]
                for ts,reason in points:
                    base=None
                    for policy,frame in (("SURPLUS_EXPORT",t),("MATCHED_ZERO_EXPORT",matched)):
                        x=frame.loc[ts];p=max(0.,float(x.inverter_ac_kw))
                        reuse=base is not None and abs(p-base["scheduled_inverter_kw"])<=1e-10
                        if reuse:
                            rec={k:vv for k,vv in base.items() if k not in ("policy","reused_physical_point","scheduled_export_kw","scheduled_import_kw","scheduled_inverter_kw")}
                        else:
                            r=v.solve_ac_hour(net,meta,terr,ts,trace.loc[ts],.98,p,float(s.inverter_limit_kva),float(x.pv_dc_available_kw),0.,9,"pvbess",pp)
                            physical+=1
                            rec=dict(r)
                            if r["status"]=="CONVERGED":
                                pcc=float(net.res_ext_grid.p_mw.sum())*1000./3.
                                qcc=float(net.res_ext_grid.q_mvar.sum())*1000./3.
                                residual=pcc-float(trace.loc[ts].sum())+p-float(r["loss_kw"])
                                req(abs(residual)<.002,"AC active balance "+s.case)
                                lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                                req(np.isfinite(lv).all(),"LV voltage")
                                rec.update(pcc_signed_kw=pcc,pcc_q_kvar=qcc,ac_import_kw=max(pcc,0),ac_export_kw=max(-pcc,0),balance_residual_kw=residual,lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_lv_feasible=bool(r["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6))
                            else:rec.update(all_lv_feasible=False)
                        rec.update(case=s.case,cohort=cohort,geometry=geometry,policy=policy,selection_reason=reason,scheduled_inverter_kw=p,scheduled_import_kw=float(x.grid_import_kw),scheduled_export_kw=float(x.grid_export_kw),reused_physical_point=reuse)
                        if policy=="SURPLUS_EXPORT":base=rec.copy()
                        batch.append(rec);rows.append(rec)
                f=pd.DataFrame(batch)
                for policy,g in f.groupby("policy"):
                    good=g[g.status.eq("CONVERGED")]
                    def ext(col,fn):return float(fn(good[col])) if len(good) else None
                    summaries.append(dict(case=s.case,cohort=cohort,geometry=geometry,policy=policy,points=len(g),converged=len(good),feasible=int(g.ac_feasible.sum()),all_lv_feasible=int(g.all_lv_feasible.sum()),min_house_v=ext("min_v_pu",min),max_house_v=ext("max_v_pu",max),peak_trafo_pct=ext("max_trafo_pct",max),peak_line_pct=ext("max_line_pct",max),max_balance_residual_kw=ext("balance_residual_kw",lambda a:abs(a).max()),physical_points=int((~g.reused_physical_point).sum())))
                print("CR04A_CASE "+s.case+" "+geometry+" "+json.dumps(summaries[-2:],allow_nan=False),flush=True)
                pd.DataFrame(summaries).to_csv(out/"sample_summary.csv",index=False)
    req(len(summaries)==96 and len(rows)==2304,"Sample scope")
    pd.DataFrame(rows).to_csv(out/"sample_points.csv",index=False)
    files=["sample_summary.csv","sample_points.csv"]
    rec={"status":"CR04A_SAMPLED_AC_COMPLETE","eligible_energy_cases":41,"geometry_cases":48,"points_per_geometry":24,"policy_case_summaries":96,"point_policy_rows":2304,"new_AC":physical,"new_LP":0,"full_year_AC_runs":0,"source_files":41,"output_sha256":{n:sha((out/n).read_bytes()) for n in files},"limitation":plan["limitations"]}
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("CR04A_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
