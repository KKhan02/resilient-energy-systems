"""CR03A annual transformer-constrained energy frontier, conditional hardware envelopes.
Exact no-battery algebra; qualified chronological LP for battery cases.
"""
from pathlib import Path
import hashlib,json,os,sys,zipfile
import numpy as np
import pandas as pd
from course_dispatch import solve_course,req
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def j(p):return json.loads(p.read_bytes())
def pv_only(d,pv,panels,kva):
    av=pv.to_numpy(float)*panels*.435
    demand=d.to_numpy(float)
    q=demand*np.sqrt(1/.98**2-1)
    bound=np.sqrt(np.maximum(0,kva*kva-q*q))
    direct=np.minimum(demand,np.minimum(av*.95,kva))
    imp=demand-direct
    ex=np.minimum(np.maximum(np.minimum(av*.95,kva)-demand,0),bound)
    gen=(direct+ex)/.95
    over=(q>kva+1e-8)|(imp>bound+1e-8)
    diagnostic={"requested_import_kwh":float(imp.sum()),"requested_proxy_violation_hours":int(over.sum()),"requested_peak_pcc_kva":float(np.hypot(imp,q).max()),"requested_max_import_kw":float(imp.max())}
    if over.any():
        return None,{"status":"INFEASIBLE_ENERGY_SCREEN","solver_calls":0,"condition":"analytic_PCC_envelope_violation",**diagnostic}
    t=pd.DataFrame({"demand_kw":demand,"pv_dc_generated_kw":gen,"pv_dc_available_kw":av,
      "battery_charge_dc_kw":0.,"battery_discharge_dc_kw":0.,"inverter_ac_kw":direct+ex,
      "battery_soc_usable_kwh":0.,"grid_import_kw":imp,"grid_export_kw":ex,"unserved_kw":0.,
      "curtailed_pv_dc_kw":np.maximum(av-gen,0),"pcc_q_kvar_proxy":q,
      "pcc_p_kw":imp-ex,"pcc_kva_proxy":np.hypot(imp-ex,q)},index=d.index)
    t.index.name="timestamp_lst"
    req(np.max(np.abs(t.inverter_ac_kw+t.grid_import_kw-t.grid_export_kw-t.demand_kw))<1e-8,"B0 balance")
    req(t.pcc_kva_proxy.max()<=kva+1e-8,"B0 transformer")
    return t,{"status":"OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED","solver_calls":0,
        "demand_kwh":float(demand.sum()),"imports_kwh":float(imp.sum()),"exports_kwh":float(ex.sum()),
        "pv_available_dc_kwh":float(av.sum()),"spill_dc_kwh":float(t.curtailed_pv_dc_kw.sum()),
        "self_sufficiency_pct":float(100*(1-imp.sum()/demand.sum())),"battery_port_bound_kw":0.,
        "max_pcc_kva":float(t.pcc_kva_proxy.max()),"max_soc_residual_kwh":0.,"max_dc_residual_kw":0.,"economic_results":None,**diagnostic}
def comparator(t):
    x=t.copy();ex=x.grid_export_kw.copy()
    x.grid_export_kw=0.
    x.inverter_ac_kw-=ex
    x.pv_dc_generated_kw-=ex/.95
    x.curtailed_pv_dc_kw=x.pv_dc_available_kw-x.pv_dc_generated_kw
    x.pcc_p_kw=x.grid_import_kw
    x.pcc_kva_proxy=np.hypot(x.pcc_p_kw,x.pcc_q_kvar_proxy)
    req((x.inverter_ac_kw+x.grid_import_kw-x.demand_kw).abs().max()<1e-5,"Matched no-export AC balance")
    req((x.pv_dc_generated_kw+x.battery_discharge_dc_kw-x.battery_charge_dc_kw-x.inverter_ac_kw/.95).abs().max()<1e-5,"Matched no-export DC balance")
    req(x.curtailed_pv_dc_kw.min()>-1e-5,"Matched spill")
    return x
def main():
    refine=sys.argv[1:]==["--refine"]
    req(refine or not sys.argv[1:],"Unexpected command arguments")
    stage="cr03b" if refine else "cr03a"
    old=COURSE/"results/cr02_fixture_pipeline_3165405921/receipt.json"
    req(sha(old)=="dd68fe675f32b2fa1c3be2c2efecee8066d1e8e2b18070d1bf704e3af266afd1","CR02 gate")
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");original=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=original["copies"]+ext["added_import_dependencies"]
    req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Source identity "+x["source"])
    plan=j(COURSE/"config/CR03A_PLAN.json");cfg=j(COURSE/"config/course.json");hw=j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")
    req(plan["modules"]==[0,1,2,4] and len(plan["cohorts"])==9,"Bounded plan")
    case_plan={c:plan["modules"] for c in plan["cohorts"]}
    if refine:
        refinement=j(COURSE/"config/CR03B_PLAN.json")
        case_plan=refinement["cases"]
        req(case_plan=={"A0_85398":[3,5,6],"A1_85398":[3],"A1_94022":[3],"SHARED_92395":[3,5,6]},"Refinement scope")
    expected_cases=sum(map(len,case_plan.values()))
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json")
    req(mapping==hist["mapping"],"House mapping")
    groups=hist["groups"]
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(profiles.index) and abs(float(solar.nasa_pv_dc_kw.sum())-6338.705210707929)<1e-6,"Solar clock/energy")
    req(groups["A0"]["92395"]==groups["A1"]["92395"],"Shared cohort")
    for a in ("A0","A1"):
        all_ids=[i for x in cfg["territories"] for i in groups[a][x["id"]]]
        req(len(all_ids)==len(set(all_ids))==34 and "H08" not in all_ids,"Cohort membership")
        req(abs(sum(float(profiles[mapping[i]].sum()) for i in all_ids)-64532)<.1,"Annual assignment energy")
    devices={x["operating_kva"]:x for x in hw["candidates"]}
    territories={x["id"]:x for x in cfg["territories"]}
    out=COURSE/"results"/(stage+"_job_"+os.environ["CI_PIPELINE_ID"]);out.mkdir(parents=True,exist_ok=False)
    extra=[]
    if refine:
        from audit_cr03a import audit_prior
        audit,previous=audit_prior(COURSE/"results/cr03a_pipeline_3165454978",groups,mapping,profiles,pv,territories,devices,pv_only,req)
        audit.to_csv(out/"prior_audit.csv",index=False);extra.append("prior_audit.csv")
        print("CR03B_PRIOR_AUDIT_PASS "+str(len(audit)),flush=True)
    rows=[];archives=[]
    for cohort in case_plan:
        a,t=cohort.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][t];d=profiles[[mapping[i] for i in ids]].sum(axis=1)
        c=territories[t];kva=c["inverter_operating_kva"];panels=c["panels"];dev=devices[kva]
        req(len(ids)==c[a0] and abs(float(d.sum())-1898*len(ids))<.1,"Cohort energy")
        archive=cohort+".zip";archives.append(archive)
        cases=[]
        with zipfile.ZipFile(out/archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for b in case_plan[cohort]:
                case=cohort+"_B"+str(b)
                print(stage.upper()+"_BEGIN "+case,flush=True)
                if b==0:hourly,r=pv_only(d,pv,panels,kva)
                else:hourly,r=solve_course(SNAP,d,pv,panels,b,kva,dev["battery_continuous_kw"],True)
                row={"case":case,"cohort":cohort,"assignment":"A0_EQUALS_A1" if a=="SHARED" else a,
                     "territory":t,"households":len(ids),"house_ids":";".join(ids),"panels":panels,
                     "pv_kwp":panels*.435,"inverter_limit_kva":kva,"conditional_device":dev["id"],
                     "modules":b,"battery_nominal_kwh":5.12*b,"battery_physical_window_kwh":4.096*b,
                     "annual_demand_kwh":float(d.sum()),"annual_hours":8760,**r}
                if hourly is not None:
                    req(len(hourly)==8760 and hourly.index.equals(d.index),"Annual trajectory")
                    matched=comparator(hourly)
                    req(matched.pcc_kva_proxy.max()<=kva+1e-5,"Matched PCC")
                    row.update({"matched_zero_export_imports_kwh":float(matched.grid_import_kw.sum()),
                        "matched_zero_export_spill_dc_kwh":float(matched.curtailed_pv_dc_kw.sum()),
                        "matched_zero_export_max_pcc_kva":float(matched.pcc_kva_proxy.max()),
                        "battery_charge_kwh":float(hourly.battery_charge_dc_kw.sum()),
                        "battery_discharge_kwh":float(hourly.battery_discharge_dc_kw.sum()),
                        "max_inverter_ac_kw":float(hourly.inverter_ac_kw.max()),
                        "soc_usable_min_kwh":float(hourly.battery_soc_usable_kwh.min()),
                        "soc_usable_max_kwh":float(hourly.battery_soc_usable_kwh.max()),
                        "hourly_member":case+".csv"})
                    payload=hourly.to_csv(index=True).encode("utf-8")
                    z.writestr(row["hourly_member"],payload);row["hourly_sha256"]=hashlib.sha256(payload).hexdigest()
                rows.append(row);cases.append(row)
                print(stage.upper()+"_RESULT "+json.dumps(row,allow_nan=False),flush=True)
            z.writestr("case_manifest.json",json.dumps({"cohort":cohort,"cases":cases,"matched_zero_export":"Derive from export schedule by removing PV export and corresponding PV DC output; identical SOC/imports. Not separately tie-break optimized."},indent=2,allow_nan=False)+"\n")
        # Save incremental machine-readable summary even if a later cohort fails.
        pd.DataFrame(rows).to_csv(out/"annual_summary.csv",index=False)
    req(len(rows)==expected_cases and len({r["case"] for r in rows})==expected_cases,"Case count")
    good=[r for r in rows if r["status"]=="OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED"]
    bad=[r for r in rows if r["status"]=="INFEASIBLE_ENERGY_SCREEN"]
    req(len(good)+len(bad)==expected_cases,"Terminal classification")
    if refine:
        req(len(good)==8,"Larger capacity unexpectedly infeasible")
        combined=pd.concat([previous.reset_index(),pd.DataFrame(rows)],ignore_index=True)
        for cohort in case_plan:
            vals=combined[(combined.cohort==cohort)&combined.status.eq("OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED")].sort_values("modules").imports_kwh.to_numpy(float)
            req((np.diff(vals)<=1e-4).all(),"Nonmonotonic sizing "+cohort)
    receipt={"status":"CR03B_REFINEMENT_COMPLETE" if refine else "CR03A_ANNUAL_SCREEN_COMPLETE","cases":expected_cases,"cohorts":len(case_plan),"analytic_B0_cases":sum(0 in v for v in case_plan.values()),
      "annual_LP_cases":expected_cases-sum(0 in v for v in case_plan.values()),"new_LP":sum(r["solver_calls"] for r in rows),"new_AC":0,"optimal_cases":len(good),
      "infeasible_cases":len(bad),"annual_hourly_rows":8760*len(good),"source_files":41,
      "selected_sku":None,"output_sha256":{n:sha(out/n) for n in ["annual_summary.csv"]+archives+extra},
      "limitation":"Conditional device-port assumptions, scalar lossless PCC proxy, no actual AC feasibility, no GFM claim, no tariff/economic optimization. B0 infeasible requested imports diagnostic only. Matched zero-export schedule not independently secondary-optimized. Initial coarse module set, not final battery sizing."}
    if refine:receipt.update({"prior_cases_audited":36,"prior_hourly_members_audited":33,"prior_hourly_rows_audited":289080})
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(stage.upper()+"_PASS "+json.dumps(receipt),flush=True)
if __name__=="__main__":main()
