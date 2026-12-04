"""ARCH03e: independent ARCH03d stored audit and one bounded follow-up LP.
Retain 81 corrected targets and restore original known-passing P at 12 new failures.
No new AC; no continuous AC corridor assumption, no automatic iteration.
"""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03d_annual_ac_v1 as w
c=w.c;b=w.b;x=w.x;a=w.a;d=w.d;ROOT=w.ROOT;check=w.check;sha=w.sha
DIR=ROOT/"case1/studies/architecture_comparison/outputs/arch03d_2026-12-04"
PIN="5c8a2316c0f83080d430d06b1b7fd47844d101aa65db353ccc8438d0dfa06664"
CPIN="b4065c4c252ce57c715339a5e4486aa7a7e0b22c7dffcee34a9840a532964a3c"
TOL=1e-7
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def audit(out):
    z=x.unpack(DIR/"ARCH03D_ANNUAL_AC.zip",PIN);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/"ARCH03D_ANNUAL_AC_RECEIPT.json").read_bytes()) and r["status"]=="ARCH03D_ANNUAL_AC_VALIDATION_COMPLETE" and r["new_AC"]==8760 and r["new_LP"]==0,"annual receipt")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    az=x.unpack(DIR/"ARCH03C_INDEPENDENT_AUDIT.zip",CPIN);ar=json.loads(az["receipt.json"])
    check(set(az)=={"receipt.json"} and ar==json.loads((DIR/"ARCH03C_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()) and ar["status"]=="ARCH03C_INDEPENDENT_STORED_ENERGY_AUDIT_PASS" and ar["source_sha256"]==w.CPIN and ar["hours"]==8760,"energy qualification")
    cfg=json.loads(z["configuration.json"])
    check(cfg["parent_annual_sha256"]==x.PIN and cfg["energy_sha256"]==w.CPIN and cfg["parent_option"]=="MST_SEVERE_K" and cfg["members"]==a.MEMBERS and cfg["placement"]==list(a.PLACEMENTS["K"]) and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["panels"],cfg["battery_modules"],cfg["battery_power_dc_kw"],cfg["inverter_kva"],cfg["q_kvar"])==(.95,1.6,5,40,8,12,12,0),"case identity")
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);f=b.table(fz,"annual_hourly.csv")
    fcfg=json.loads(fz["configuration.json"]);check(near(fcfg["route_m"],cfg["route_m"]) and fcfg["core_sources"]==cfg["source_core"],"graph and core")
    q=b.table(z,"annual_hourly.csv");ev=b.table(z,"matched_failure_events.csv")
    cz,cr=w.source("ARCH03C_CHRONOLOGICAL",w.CPIN)
    t=b.table(cz,"energy_hourly.csv");targets=b.table(cz,"exact_targets.csv")
    base,_,_=x.parent.inputs()
    bz,br=c.source("ARCH03B_RESERVE_DIAGNOSTIC",c.BPIN);probes=b.table(bz,"reserve_probes.csv")
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    def validate(v,energy,expected):
        check(len(v)==len(energy)==8760 and v.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(v.timestamp)).equals(clock) and pd.DatetimeIndex(pd.to_datetime(energy.timestamp_lst)).equals(clock),"annual clock")
        check(v.converged.all(),"convergence")
        for k in ("gross_kw","total_p_kw","site1_p_kw","site2_p_kw","min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","loss_kw","feeder_loss_kw","transformer_loss_kw","balance_residual_kw","q_kvar","site1_voltage_pu","site2_voltage_pu"):
            check(np.isfinite(v[k]).all(),"finite "+k)
        p=energy.inverter_ac_kw.clip(lower=0).to_numpy(float)
        for k,y in (("gross_kw",energy.demand_kw),("total_p_kw",p),("site1_p_kw",p/2),("site2_p_kw",p/2),("q_kvar",0)):
            check(np.allclose(v[k],y,atol=TOL,rtol=0),"injections "+k)
        flags=dict(under_voltage_hours=v.min_lv_voltage_pu<.95-1e-8,over_voltage_hours=v.max_lv_voltage_pu>1.05+1e-8,trafo_overload_hours=v.trafo_loading_pct>100+1e-6,line_overload_hours=v.line_loading_pct>100+1e-6,reverse_export_hours=v.pcc_p_kw< -1e-6)
        fail=pd.DataFrame(flags).any(axis=1);check((fail==~v.all_lv_pass).all(),"recomputed classifications")
        residual=v.pcc_p_kw-v.gross_kw+v.total_p_kw-v.loss_kw
        loss=v.loss_kw-v.feeder_loss_kw-v.transformer_loss_kw
        check(residual.abs().max()<.002 and np.allclose(residual,v.balance_residual_kw,atol=1e-8,rtol=0) and loss.abs().max()<1e-8 and v[["feeder_loss_kw","transformer_loss_kw"]].min().min()>=-1e-8,"balances")
        for k in ("site1_voltage_pu","site2_voltage_pu"):check(((v[k]>=v.min_lv_voltage_pu-1e-8)&(v[k]<=v.max_lv_voltage_pu+1e-8)).all(),"site voltage")
        check(set(v.min_voltage_house)<=set(a.MEMBERS),"house identity")
        result=dict(hours=8760,converged_hours=8760,failed_hours=int(fail.sum()),**{k:int(y.sum()) for k,y in flags.items()},optional_under_097_hours=int((v.min_lv_voltage_pu<.97).sum()),min_voltage_pu=float(v.min_lv_voltage_pu.min()),max_voltage_pu=float(v.max_lv_voltage_pu.max()),peak_trafo_pct=float(v.trafo_loading_pct.max()),peak_line_pct=float(v.line_loading_pct.max()))
        for k in ("loss_kw","feeder_loss_kw","transformer_loss_kw"):result["annual_"+k.replace("_kw","_kwh")]=float(v[k].sum())
        result["annual_pcc_import_kwh"]=float(v.pcc_p_kw.clip(lower=0).sum());result["annual_equipment_plus_actual_import_usd"]=3483.681537318088+.29*result["annual_pcc_import_kwh"]
        for k,y in result.items():check(near(y,expected[k],1e-5),"KPI "+k)
        return fail,result,float(residual.abs().max()),float(loss.abs().max())
    fo,k0,bal0,ls0=validate(f,base,r["baseline"]);fn,k1,bal1,ls1=validate(q,t,r["corrected"])
    same=(q.total_p_kw-f.total_p_kw).abs()<=1e-9
    metrics=["min_lv_voltage_pu","max_lv_voltage_pu","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu"]
    max_same=float((q.loc[same,metrics]-f.loc[same,metrics]).abs().max().max())
    check(int(same.sum())==r["unchanged_input_regressions"]==8470 and max_same<TOL and (q.loc[same,"min_voltage_house"]==f.loc[same,"min_voltage_house"]).all() and (fo[same]==fn[same]).all(),"unchanged parity")
    ids=np.flatnonzero(fo).tolist();check(targets.hour_index.tolist()==ids and len(ids)==81,"target set")
    max_target=0.
    for target in targets.itertuples(index=False):
        i=int(target.hour_index);sub=probes[probes.hour_index.eq(i)&probes.equal_split&probes.all_lv_pass]
        pr=sub[(sub.total_p_kw-target.selected_equal_p_kw).abs()<=1e-10]
        check(len(pr)==1 and not fn.iloc[i] and near(q.total_p_kw.iloc[i],target.selected_equal_p_kw),"target identity")
        y=pr.iloc[0];delta=max(abs(float(q.at[i,k])-float(y[k])) for k in metrics)
        check(delta<TOL and q.at[i,"min_voltage_house"]==y.min_voltage_house,"target parity");max_target=max(max_target,delta)
    rescued=fo&~fn;new=~fo&fn;both=fo&fn
    counts=dict(resolved=int(rescued.sum()),new_failures=int(new.sum()),both_fail=int(both.sum()),both_pass=int((~fo&~fn).sum()))
    check(counts=={k:r[k] for k in counts} and counts==dict(resolved=81,new_failures=12,both_fail=0,both_pass=8667),"transition counts")
    check(ev.hour_index.tolist()==np.flatnonzero(fo|fn).tolist(),"event coverage")
    for row in ev.itertuples(index=False):
        i=int(row.hour_index)
        check(pd.Timestamp(row.timestamp)==clock[i] and b.flag(row.baseline_failed)==bool(fo.iloc[i]) and b.flag(row.corrected_failed)==bool(fn.iloc[i]) and row.transition==("RESOLVED" if rescued.iloc[i] else "NEW" if new.iloc[i] else "BOTH_FAIL"),"event identity")
        for k,y in (("baseline_p_kw",f.total_p_kw.iloc[i]),("corrected_p_kw",q.total_p_kw.iloc[i]),("baseline_min_v_pu",f.min_lv_voltage_pu.iloc[i]),("corrected_min_v_pu",q.min_lv_voltage_pu.iloc[i]),("baseline_trafo_pct",f.trafo_loading_pct.iloc[i]),("corrected_trafo_pct",q.trafo_loading_pct.iloc[i]),("baseline_soc_usable_kwh",base.battery_soc_usable_kwh.iloc[i]),("corrected_soc_usable_kwh",t.battery_soc_usable_kwh.iloc[i]),("pv_available_kw",t.pv_dc_available_kw.iloc[i])):
            check(near(getattr(row,k),y),"event "+k)
    rows=[]
    for i in np.flatnonzero(new):
        rows.append(dict(hour_index=int(i),timestamp=str(clock[i]),original_p_kw=float(f.total_p_kw.iloc[i]),corrected_p_kw=float(q.total_p_kw.iloc[i]),p_reduction_kw=float(f.total_p_kw.iloc[i]-q.total_p_kw.iloc[i]),original_min_v_pu=float(f.min_lv_voltage_pu.iloc[i]),corrected_min_v_pu=float(q.min_lv_voltage_pu.iloc[i]),original_min_house=f.min_voltage_house.iloc[i],corrected_min_house=q.min_voltage_house.iloc[i],pv_available_kw=float(t.pv_dc_available_kw.iloc[i]),original_start_reserve_each_kwh=float(base.battery_soc_usable_kwh.iloc[(i-1)%8760]/2-b.FLOOR),corrected_start_reserve_each_kwh=float(t.battery_soc_usable_kwh.iloc[(i-1)%8760]/2-b.FLOOR),original_end_soc_usable_kwh=float(base.battery_soc_usable_kwh.iloc[i]),corrected_end_soc_usable_kwh=float(t.battery_soc_usable_kwh.iloc[i])))
    new_events=pd.DataFrame(rows)
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"new_failure_diagnosis.csv",new_events.to_csv(index=False).encode())
    target_rows=[dict(hour_index=int(row.hour_index),timestamp=row.timestamp,target_p_kw=float(row.selected_equal_p_kw),origin="ARCH03B_SIGNED_PASS") for row in targets.itertuples(index=False)]
    target_rows.extend(dict(hour_index=int(row.hour_index),timestamp=row.timestamp,target_p_kw=float(row.original_p_kw),origin="ARCH02_SIGNED_PASS") for row in new_events.itertuples(index=False))
    combined=pd.DataFrame(target_rows).sort_values("hour_index")
    check(len(combined)==93 and combined.hour_index.is_unique,"combined target set")
    a.q.write_new(out/"combined_targets.csv",combined.to_csv(index=False).encode())
    gate=bool((new_events.p_reduction_kw>TOL).all() and (new_events.corrected_min_v_pu<.95-1e-8).all() and (new_events.original_min_v_pu>=.95-1e-8).all())
    names=["new_failure_diagnosis.csv","combined_targets.csv"]
    rec=dict(status="ARCH03D_INDEPENDENT_STORED_AC_AUDIT_PASS",source_sha256=PIN,annual_rows=8760,baseline=k0,corrected=k1,**counts,unchanged_regressions=int(same.sum()),max_unchanged_delta=max_same,target_regressions=81,max_target_delta=max_target,max_balance_residual_kw=max(bal0,bal1),max_loss_reconciliation_kw=max(ls0,ls1),new_failures_no_pv=int((new_events.pv_available_kw<=1e-8).sum()),new_failures_lower_injection=int((new_events.p_reduction_kw>TOL).sum()),new_failure_p_reduction_kwh=float(new_events.p_reduction_kw.sum()),max_new_failure_p_reduction_kw=float(new_events.p_reduction_kw.max()),bounded_lp_gate=gate,new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",rec);print("ARCH03D_AUDIT_RECEIPT "+json.dumps(rec),flush=True);a.transport(out,names+["receipt.json"],"ARCH03D_INDEPENDENT_AUDIT")
    return combined,base,t,rec
def followup(b1,out,targets,base,prior,audit):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"exact_targets.csv",targets.to_csv(index=False).encode())
    names=["exact_targets.csv"]
    if not audit["bounded_lp_gate"]:
        r=dict(status="ARCH03E_LP_NOT_AUTHORIZED_BY_EVIDENCE",new_LP=0,new_AC=0,output_sha256={k:sha((out/k).read_bytes()) for k in names})
        d.json_new(out/"receipt.json",r);print("ARCH03E_RECEIPT "+json.dumps(r),flush=True);a.transport(out,names+["receipt.json"],"ARCH03E_BOUNDED_FOLLOWUP");return
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1);dem=profiles.sum(axis=1)
    check(pd.DatetimeIndex(pd.to_datetime(base.timestamp_lst)).equals(dem.index) and np.allclose(base.demand_kw,dem,atol=TOL,rtol=0) and np.allclose(base.pv_dc_available_kw,40*.435*pv,atol=TOL,rtol=0),"frozen profiles")
    energy=a.EnergyModel(ROOT);m=energy.model;hw=energy.fixed_module.Hardware(40,8,12.,12.,5.,.9,.98,"zero",0.,0.)
    check((m.ETA_INV,m.ETA_BAT)==(.95,np.sqrt(.95)),"efficiency")
    energy.validate_annual(prior,dem,hw,.2,"ARCH03e parent")
    corridors={pd.Timestamp(row.timestamp):(float(row.target_p_kw),float(row.target_p_kw)) for row in targets.itertuples(index=False)}
    check(len(corridors)==93 and all(ts in dem.index for ts in corridors),"exact targets")
    d.json_new(out/"configuration.json",dict(hardware=hw.__dict__,source_arch03d_sha256=PIN,audit_target_sha256=audit["output_sha256"]["combined_targets.csv"],source_model_hashes=energy.source_hashes,policy="One bounded iteration, exact 81 ARCH03b and 12 ARCH02 signed passing equal P; no untested band or new physical assumptions."));names+=["configuration.json"]
    try:t,s=energy.fixed(hw,dem,pv,corridors,.2)
    except RuntimeError as err:
        if "infeasible" not in str(err).lower():raise
        r=dict(status="ARCH03E_EXACT_TARGET_LP_INFEASIBLE",reason=str(err),new_LP=1,new_AC=0,output_sha256={k:sha((out/k).read_bytes()) for k in names},limitation="Selected exact targets infeasible, not proof all schedules infeasible.")
        d.json_new(out/"receipt.json",r);print("ARCH03E_RECEIPT "+json.dumps(r),flush=True);a.transport(out,names+["receipt.json"],"ARCH03E_BOUNDED_FOLLOWUP");return
    energy.validate_annual(t,dem,hw,.2,"ARCH03e solution")
    check(t.index.equals(dem.index) and np.allclose(t.pv_dc_available_kw,40*.435*pv,atol=TOL,rtol=0),"clock/PV")
    for k,v in (("panels_equivalent",40),("battery_modules_equivalent",8),("battery_power_dc_kw",12),("inverter_ac_kva_assumed_unity_pf",12)):check(near(s[k],v),"hardware "+k)
    ch=t.battery_charge_dc_kw.to_numpy(float)/2;dis=t.battery_discharge_dc_kw.to_numpy(float)/2;soc=t.battery_soc_usable_kwh.to_numpy(float)/2;inv=t.inverter_ac_kw.to_numpy(float)/2;gen=t.pv_dc_generated_kw.to_numpy(float)/2;av=t.pv_dc_available_kw.to_numpy(float)/2
    dc=gen+dis-ch-inv/m.ETA_INV;sb=soc-np.roll(soc,1)-m.ETA_BAT*ch+dis/m.ETA_BAT
    check(max(np.abs(dc).max(),np.abs(sb).max())<1e-5 and soc.min()>=b.FLOOR-1e-6 and soc.max()<=4*4.325+1e-6,"site DC/SOC")
    check(min(ch.min(),dis.min(),inv.min(),gen.min())>=-1e-6 and ch.max()<=6+1e-6 and (dis/m.ETA_BAT).max()<=6+1e-6 and inv.max()<=6+1e-6 and (gen<=av+1e-6).all() and not ((ch>1e-6)&(dis>1e-6)).any(),"site port/PV")
    delta=[]
    for row in targets.itertuples(index=False):
        i=int(row.hour_index);actual=float(t.inverter_ac_kw.iloc[i]);check(near(actual,row.target_p_kw,1e-6),"exact target")
        delta.append(dict(hour_index=i,timestamp=row.timestamp,origin=row.origin,target_p_kw=row.target_p_kw,actual_p_kw=actual,site_start_above_floor_kwh=float(soc[(i-1)%8760]-b.FLOOR),site_end_above_floor_kwh=float(soc[i]-b.FLOOR)))
    a.q.write_new(out/"energy_hourly.csv",t.to_csv(index=True,float_format="%.10f").encode());energy.validate_annual(pd.read_csv(out/"energy_hourly.csv"),dem,hw,.2,"persisted")
    a.q.write_new(out/"target_checks.csv",pd.DataFrame(delta).to_csv(index=False).encode());names+=["energy_hourly.csv","target_checks.csv"]
    def kpi(y):
        return dict(import_kwh=float(y.grid_import_kw.sum()),self_sufficiency_pct=float(100*(1-y.grid_import_kw.sum()/dem.sum())),curtailment_dc_kwh=float(y.curtailed_pv_dc_kw.sum()),physical_window_efc=float(y.battery_discharge_dc_kw.sum()/m.ETA_BAT/(8*4.096)),charge_dc_kwh=float(y.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(y.battery_discharge_dc_kw.sum()),min_physical_soc_pct=float(100*(.2+(y.battery_soc_usable_kwh.min()-2*b.FLOOR)/(8*5.12))))
    k0,k1,k2=kpi(base),kpi(prior),kpi(t)
    r=dict(status="ARCH03E_EXACT_TARGET_LP_OPTIMAL",hours=8760,target_hours=93,baseline=k0,prior=k1,corrected=k2,annual_energy_import_cost_delta_usd=(k2["import_kwh"]-k0["import_kwh"])*m.IMPORT_USD_KWH,changed_vs_prior_hours=int((np.abs(t.inverter_ac_kw.to_numpy()-prior.inverter_ac_kw.to_numpy())>1e-6).sum()),max_target_delta_kw=max(abs(y["actual_p_kw"]-y["target_p_kw"]) for y in delta),max_site_dc_residual_kw=float(np.abs(dc).max()),max_site_soc_residual_kwh=float(np.abs(sb).max()),new_LP=1,new_AC=0,limitation="Perfect foresight; no annual AC or causal claim. One bounded follow-up; no automatic iteration.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH03E_RECEIPT "+json.dumps(r,allow_nan=False),flush=True);a.transport(out,names+["receipt.json"],"ARCH03E_BOUNDED_FOLLOWUP")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    state=audit(args.audit_out.resolve());followup(args.b1.resolve(),args.out.resolve(),*state)
