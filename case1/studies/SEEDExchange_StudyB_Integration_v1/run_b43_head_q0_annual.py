"""B4.3 initial head-Q0 annual replay. Original annual bytes are mandatory.
No dispatch optimization, no changes to physical hardware. One N per batch.
"""
import argparse, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from qualify_and_plot_b4 import HERE, load, check, sha, parity

KEY=["run_id","case_id","condition","layout","transformer_kva"]
MET=["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw"]
CONDS={"REFERENCE":(.98,1.),"SEVERE":(.95,1.6)}
LAYOUT="UNIFORM_AAC10"

def sources():
    rec=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"))
    d=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",rec["archive"]["sha256"],rec["report"])
    parity(d["plan.csv"],pd.DataFrame(rec["preflight"]["plan"]),["run_id"])
    return rec,d

def plan_cases(hw,sampled):
    a=hw[hw.role.eq("MIN_HIST_COST_PVBESS")]
    check(len(a)==6 and a.groupby("house_count").size().eq(2).all() and set(a.house_count)=={5,10,15},"six anchor schedules")
    check(a.groupby("house_count").transformer_kva.apply(lambda t:set(t)=={5.,10.}).all(),"both ratings")
    h=sampled[sampled.layout.eq(LAYOUT)&sampled.run_id.isin(a.run_id)]
    cols=KEY+["site_id","topology","pf","route_factor"]
    cases=h[cols].drop_duplicates()
    check(len(cases)==24 and not cases.duplicated(KEY).any(),"24 unique annual cases")
    check(cases.groupby("run_id").size().eq(4).all(),"four cases per schedule")
    for run,t in cases.groupby("run_id"):
        check(set(zip(t.topology,t.condition))=={(k,c) for k in ("STAR","MST") for c in CONDS},"matched topology/condition")
        pr=a[a.run_id.eq(run)].iloc[0]
        check(t.site_id.eq(pr.site_id).all() and t.transformer_kva.eq(pr.transformer_kva).all(),"site/rating")
    for c,(pf,factor) in CONDS.items():
        t=cases[cases.condition.eq(c)]
        check(t.pf.eq(pf).all() and t.route_factor.eq(factor).all(),"PF/route")
    cases=cases.merge(a[["run_id","house_count","members","equipment_id","inverter_kva"]],on="run_id",validate="many_to_one")
    cases=cases.sort_values(["house_count","run_id","topology","condition"]).reset_index(drop=True)
    cases["case_year_id"]=["B43_Q0_%02d"%(i+1) for i in range(len(cases))]
    cases["placement"]="head";cases["policy"]="Q0";cases["hours"]=8760
    check(cases.groupby("house_count").size().eq(8).all(),"eight per batch")
    return cases

def summary(frame,energy,annual_equipment_usd,tariff):
    conv=frame.converged.astype(bool)
    ok=frame.all_lv_pass.astype(bool)&conv
    c=frame.loc[conv]
    def extreme(name,fun):
        return None if c.empty else float(getattr(c[name],fun)())
    complete=bool(len(frame)==8760 and conv.all())
    imports=float(c.pcc_p_kw.clip(lower=0).sum()) if complete else None
    loss=float(c.loss_kw.sum()) if complete else None
    return dict(hours=len(frame),converged_hours=int(conv.sum()),pass_hours=int(ok.sum()),failed_hours=int((~ok).sum()),
        nonconvergent_hours=int((~conv).sum()),full_year_pass=bool(len(frame)==8760 and ok.all()),
        under_voltage_hours=int((conv&(frame.min_lv_voltage_pu<.95-1e-8)).sum()),
        over_voltage_hours=int((conv&(frame.max_lv_voltage_pu>1.05+1e-8)).sum()),
        trafo_overload_hours=int((conv&(frame.trafo_loading_pct>100+1e-6)).sum()),
        line_overload_hours=int((conv&(frame.line_loading_pct>100+1e-6)).sum()),
        reverse_export_hours=int((conv&(frame.pcc_p_kw< -1e-6)).sum()),
        min_voltage_pu=extreme("min_lv_voltage_pu","min"),max_voltage_pu=extreme("max_lv_voltage_pu","max"),
        peak_trafo_pct=extreme("trafo_loading_pct","max"),peak_line_pct=extreme("line_loading_pct","max"),
        max_balance_residual_kw=None if c.empty else float(c.balance_residual_kw.abs().max()),
        complete_converged_energy_accounting=complete,
        energy_only_import_kwh=float(energy.grid_import_kw.sum()),ac_import_kwh=imports,ac_loss_kwh=loss,
        curtailment_dc_kwh=float(energy.curtailed_pv_dc_kw.sum()),battery_discharge_dc_kwh=float(energy.battery_discharge_dc_kw.sum()),
        annual_equipment_usd=float(annual_equipment_usd),energy_only_import_cost_usd=float(energy.grid_import_kw.sum())*tariff,
        ac_import_cost_usd=None if imports is None else imports*tariff,
        ac_import_plus_der_equipment_usd=None if imports is None else imports*tariff+annual_equipment_usd,
        economically_feasible_design_claim=False)

def replay(root,b1,archive,out,house_count,preflight_only=False):
    from run_b42_control import measure,net_for
    from run_b4_exact_cohort_pilot import verify,tables,read_archive,make_territory,BASE,PV
    from qualify_b4_annual_inputs import qualify
    from fixed_hardware import load_existing_pypsa_model
    rec,d=sources();plan=plan_cases(d["plan.csv"],d["sampled_ac.csv"])
    plan=plan[plan.house_count.eq(house_count)].copy()
    check(len(plan)==8,"batch coverage")
    # Full source qualification always precedes any AC solve, including regressions.
    check(not out.exists(),"output path exists")
    out.mkdir(parents=True)
    qualify(root,archive,out/"source_qualification")
    verify(root);read_archive()
    r1=json.loads((HERE/"B1_RUN_3124217129_RECEIPT.json").read_text(encoding="utf-8"))
    g=tables(b1,r1)
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    model=load_existing_pypsa_model(root)
    tariff=float(model.IMPORT_USD_KWH)
    summaries={s["run_id"]:s for s in rec["report"]["dispatch_summary"]}
    p=out/"plan.csv";plan.to_csv(p,index=False)
    reports=[];regressions=0;new_solves=0
    base=d["sampled_ac.csv"]
    with zipfile.ZipFile(archive) as z:
        for r in plan.itertuples():
            name=r.run_id+"_hourly.csv";b=z.read(name)
            check(sha(b)==rec["report"]["output_hashes"][name],"trajectory hash")
            t=pd.read_csv(io.BytesIO(b))
            members=r.members.split(";")
            no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
            en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
            terr,_,_=make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
            net,meta=net_for(terr,no,"head");check(set(meta["loads"])==set(members),"exact cohort")
            sample=base.copy()
            for k in KEY:sample=sample[sample[k].eq(getattr(r,k))]
            check(len(sample)>0 and sample.hour_index.is_unique and sample.converged.all(),"regression source")
            sidx=sample.set_index("hour_index")
            # Sample hours are solved once, and reused inside the annual chronology.
            ids=sorted(sidx.index) if preflight_only else range(8760)
            rows=[]
            for i in ids:
                v=t.iloc[i];values=profiles.iloc[i];p=float(v.inverter_ac_kw)
                check(abs(float(values[members].sum())-v.demand_kw)<1e-8,"hourly demand")
                a=measure(net,meta,values,r.pf,p,0.)
                new_solves+=1
                if i in sidx.index:
                    old=sidx.loc[i];check(a["converged"] and a["screen_pass"]==bool(old.screen_pass),"signed sample classification")
                    for col in MET:check(abs(a[col]-float(old[col]))<1e-7,"sample "+col)
                    regressions+=1
                rows.append(dict(hour_index=int(i),timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,
                    pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            frame=pd.DataFrame(rows)
            # Stable columns even if an entire new case fails to converge.
            for c in MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:
                if c not in frame:frame[c]=np.nan
            f=out/(r.case_year_id+"_hours.csv");frame.to_csv(f,index=False)
            result=dict(case_year_id=r.case_year_id,run_id=r.run_id,topology=r.topology,condition=r.condition,transformer_kva=float(r.transformer_kva),trajectory_sha256=sha(b),hourly_sha256=sha(f.read_bytes()))
            if preflight_only:
                result.update(hours=len(frame),status="SAMPLE_REGRESSIONS_ONLY")
            else:
                check(frame.hour_index.tolist()==list(range(8760)),"chronology")
                result.update(summary(frame,t,summaries[r.run_id]["annual_equipment_usd"],tariff))
            reports.append(result)
            pd.DataFrame(reports).to_csv(out/"case_summary.csv",index=False)
            print("B43_CASE_JSON "+json.dumps(result,allow_nan=False),flush=True)
    check(len(reports)==8 and (preflight_only or new_solves==70080),"batch solve count")
    result=dict(status="B43_SAMPLE_PREFLIGHT_PASS" if preflight_only else "B43_Q0_ANNUAL_BATCH_COMPLETE",house_count=house_count,case_years=len(reports),new_AC_solves=new_solves,new_LP_solves=0,signed_sample_regressions=regressions,archive_sha256=sha(archive.read_bytes()),results=reports,output_hashes={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")},interpretation="Fixed original schedules, Q0, loss-adjusted import accounting only; no loss-integrated dispatch or network-cost optimization. Full-year metrics absent for sample-only preflight.")
    (out/"manifest.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B43_REPORT_JSON "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--repo-root",type=Path,default=Path("."))
    a.add_argument("--b1",type=Path)
    a.add_argument("--archive",type=Path)
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--houses",type=int,choices=[5,10,15])
    a.add_argument("--plan-only",action="store_true")
    a.add_argument("--preflight-only",action="store_true")
    x=a.parse_args()
    if x.plan_only:
        check(not x.preflight_only,"choose one mode")
        rec,d=sources();pl=plan_cases(d["plan.csv"],d["sampled_ac.csv"])
        x.out.mkdir(parents=True,exist_ok=False)
        pl.to_csv(x.out/"plan.csv",index=False)
        print("B43_PLAN_JSON "+json.dumps(dict(status="PLAN_ONLY_NO_AC_OR_LP",case_years=len(pl),planned_hours=int(pl.hours.sum()),plan_sha256=sha((x.out/"plan.csv").read_bytes()),cases=pl.to_dict("records")),allow_nan=False),flush=True)
    else:
        check(x.archive is not None and x.archive.is_file() and x.b1 is not None and x.houses is not None,"original recovered annual archive, B1 geometry and N required")
        replay(x.repo_root.resolve(),x.b1,x.archive,x.out,x.houses,x.preflight_only)
