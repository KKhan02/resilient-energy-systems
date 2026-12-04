"""ARCH03c: independent stored ARCH03b audit, then one fixed-hardware annual equal-split LP.
Exact tested setpoints at 81 failure hours; no interpolated AC corridor or annual AC.
"""
import argparse,io,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03b_nighttime_reserve_v1 as b
x=b.x;a=b.a;d=b.d;ROOT=b.ROOT;check=b.check;sha=b.sha
DATA=ROOT/"case1/studies/architecture_comparison/outputs/arch03b_2026-12-04"
APIN="1fccdf9608329e5d256af18444a56dbb55c937ba0c8576841e39af735ced8ea6"
BPIN="82eea5dcdd22d662c8460bfdf285f26ff48c0b99ae6d865cd76ffcad64207700"
TOL=1e-7
def source(kind,pin):
    z=x.unpack(DATA/(kind+".zip"),pin)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((DATA/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity "+kind)
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members "+kind)
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def audit(out):
    az,ar=source("ARCH03A_INDEPENDENT_AUDIT",APIN)
    z,r=source("ARCH03B_RESERVE_DIAGNOSTIC",BPIN)
    check(ar["status"]=="ARCH03A_INDEPENDENT_STORED_AUDIT_PASS" and ar["source_sha256"]==b.PIN and ar["events"]==81 and ar["instant_energy_and_ac_feasible_sampled_events"]==0 and ar["events_without_pv"]==81,"ARCH03a gate")
    check(r["status"]=="ARCH03B_NIGHTTIME_RESERVE_DIAGNOSTIC_COMPLETE" and r["source_arch03a_sha256"]==b.PIN and r["new_LP"]==r["annual_AC"]==0,"ARCH03b scope")
    ev=b.table(az,"audited_events.csv");f=b.table(x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN),"annual_hourly.csv")
    ep=b.table(z,"reserve_requirements.csv");p=b.table(z,"reserve_probes.csv");reg=b.table(z,"baseline_regressions.csv")
    ids=f.loc[~f.all_lv_pass,"hour_index"].tolist()
    check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all(),"parent chronology")
    check(len(ids)==81 and ev.hour_index.tolist()==ep.hour_index.tolist()==reg.hour_index.tolist()==ids,"exact events")
    check(len(p)==r["probe_rows"]==r["new_AC"]==3445 and len(reg)==r["baseline_regressions"]==81 and reg.max_metric_delta.max()<TOL,"probe/replay coverage")
    check(not p.duplicated(["hour_index","total_p_kw","site1_p_kw"]).any() and set(p.hour_index)==set(ids),"unique probes")
    t,_,_=x.parent.inputs()
    cap=min(6.,6*b.ETA,b.WINDOW*b.ETA);check(near(cap,r["site_cap_kw"]) and near(b.WINDOW,r["physical_window_each_kwh"]),"hardware")
    events=[];worst=0.;converged=0
    for i,base_ev,summary in zip(ids,ev.itertuples(index=False),ep.itertuples(index=False)):
        orig=f.iloc[i];energy=t.iloc[i];p0=float(orig.total_p_kw);gross=float(orig.gross_kw)
        avail=max(0.,float(t.battery_soc_usable_kwh.iloc[(i-1)%8760])/2-b.FLOOR)
        upper=max(p0,min(gross,2*cap))
        check(pd.Timestamp(summary.timestamp)==pd.Timestamp(base_ev.timestamp)==pd.Timestamp(orig.timestamp)==pd.Timestamp(energy.timestamp_lst),"clock")
        check(near(base_ev.baseline_p_kw,p0) and near(base_ev.start_above_floor_each_kwh,avail) and near(summary.available_each_above_floor_kwh,avail) and near(summary.baseline_p_kw,p0) and near(summary.upper_tested_total_kw,upper),"event bounds")
        check(float(energy.pv_dc_available_kw)<=1e-8,"night resource")
        sub=p[p.hour_index.eq(i)];check(1<=len(sub)<=45 and len(sub)==summary.probes,"event probes")
        local=[];mid=0;ok=0
        for pr in sub.itertuples(index=False):
            total=float(pr.total_p_kw);p1=float(pr.site1_p_kw);p2=float(pr.site2_p_kw)
            check(pd.Timestamp(pr.timestamp)==pd.Timestamp(orig.timestamp) and p0-TOL<=total<=upper+TOL and near(p1+p2,total) and -TOL<=p1<=cap+TOL and -TOL<=p2<=cap+TOL,"probe bounds")
            req1=p1/b.ETA;req2=p2/b.ETA;extra=max(0.,req1-avail)+max(0.,req2-avail)
            check(near(req1,pr.required_above_floor_site1_kwh) and near(req2,pr.required_above_floor_site2_kwh) and near(extra,pr.extra_start_energy_kwh) and max(req1,req2)<=6+TOL,"reserve requirement")
            equal=abs(p1-p2)<=1e-12
            check(equal==b.flag(pr.equal_split) and (extra<=TOL)==b.flag(pr.within_frozen_start),"reserve flags")
            passed=b.classification(pr);check(passed==b.flag(pr.all_lv_pass),"AC class")
            if b.flag(pr.converged):
                ok+=1;res=pr.pcc_p_kw-gross+total-pr.loss_kw
                check(near(res,pr.balance_residual_kw,1e-8),"balance recompute");worst=max(worst,abs(res))
            if near(total,p0,1e-12) and near(p1,p0/2,1e-12):
                mid+=1;check(b.flag(pr.converged) and not passed,"baseline class")
                for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","site1_voltage_pu","site2_voltage_pu","feeder_loss_kw","transformer_loss_kw"):
                    check(near(getattr(pr,k),orig[k]),"baseline "+k)
            if passed:local.append(pr)
        converged+=ok;check(mid==1 and ok==summary.converged_probes,"probe counts")
        equal=[pr for pr in local if b.flag(pr.equal_split)]
        check(bool(local)==b.flag(summary.any_feasible) and bool(equal)==b.flag(summary.equal_feasible) and any(b.flag(pr.within_frozen_start) for pr in local)==b.flag(summary.frozen_start_feasible),"summary flags")
        choose=lambda q:min(q,key=lambda pr:(pr.total_p_kw,pr.extra_start_energy_kwh,pr.loss_kw)) if q else None
        both=[]
        for prefix,item in (("independent",choose(local)),("equal",choose(equal))):
            check(item is not None,"decision gate")
            for k in ("total_p_kw","site1_p_kw","site2_p_kw","extra_start_energy_kwh","required_above_floor_site1_kwh","required_above_floor_site2_kwh","min_lv_voltage_pu","trafo_loading_pct"):
                check(near(getattr(summary,prefix+"_"+k),getattr(item,k)),"selected "+prefix+" "+k)
            both.append(item)
        ind,eq=both
        events.append(dict(hour_index=i,timestamp=str(orig.timestamp),baseline_p_kw=p0,selected_equal_p_kw=float(eq.total_p_kw),selected_independent_p_kw=float(ind.total_p_kw),equal_reserve_each_kwh=float(eq.required_above_floor_site1_kwh),equal_extra_start_kwh=float(eq.extra_start_energy_kwh),independent_extra_start_kwh=float(ind.extra_start_energy_kwh),equal_min_voltage_pu=float(eq.min_lv_voltage_pu),equal_trafo_pct=float(eq.trafo_loading_pct),frozen_start_feasible=b.flag(summary.frozen_start_feasible)))
    e=pd.DataFrame(events);check(len(e)==81 and int(e.frozen_start_feasible.sum())==r["frozen_start_sampled_feasible"]==2 and r["equal_sampled_feasible"]==r["any_sampled_feasible"]==81 and r["independent_only_sampled_feasible"]==0,"receipt conclusions")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"verified_targets.csv",e.to_csv(index=False).encode())
    extra=e.selected_equal_p_kw-e.baseline_p_kw
    receipt=dict(status="ARCH03B_INDEPENDENT_STORED_AUDIT_PASS",source_sha256=BPIN,events=81,probe_rows=len(p),converged_probes=converged,baseline_regressions=81,max_balance_residual_kw=worst,equal_sampled_feasible=81,frozen_start_sampled_feasible=2,additional_equal_injection_at_targets_kwh=float(extra.sum()),max_additional_equal_injection_kw=float(extra.max()),max_equal_total_injection_kw=float(e.selected_equal_p_kw.max()),max_equal_reserve_each_kwh=float(e.equal_reserve_each_kwh.max()),max_equal_extra_start_kwh=float(e.equal_extra_start_kwh.max()),equal_minus_independent_selected_injection_kwh=float((e.selected_equal_p_kw-e.selected_independent_p_kw).sum()),events_independent_lower_total=int((e.selected_equal_p_kw-e.selected_independent_p_kw>TOL).sum()),new_AC=0,new_LP=0,output_sha256={"verified_targets.csv":sha((out/"verified_targets.csv").read_bytes())})
    d.json_new(out/"receipt.json",receipt);print("ARCH03B_AUDIT_RECEIPT "+json.dumps(receipt),flush=True)
    a.transport(out,["verified_targets.csv","receipt.json"],"ARCH03B_INDEPENDENT_AUDIT")
    return e,t,receipt
def chronological(b1,out,e,base,ar):
    g,profiles,pv,old,points,annual,archive,reg=a.source(b1)
    demand=profiles.sum(axis=1)
    check(pd.DatetimeIndex(pd.to_datetime(base.timestamp_lst)).equals(demand.index) and np.allclose(base.demand_kw,demand,atol=TOL,rtol=0) and np.allclose(base.pv_dc_available_kw,40*.435*pv,atol=TOL,rtol=0),"signed input identity")
    energy=a.EnergyModel(ROOT);m=energy.model
    hw=energy.fixed_module.Hardware(40,8,12.,12.,5.,.9,.98,"zero",0.,0.)
    check((m.ETA_INV,m.ETA_BAT)==(.95,np.sqrt(.95)) and near(energy.fixed_module.physical_soc_floor_usable_kwh(4,.2),b.FLOOR),"historical constants")
    energy.validate_annual(base,demand,hw,.2,"ARCH03c signed baseline")
    # Exact tested equal-allocation setpoints, not untested interpolated ranges.
    corridors={pd.Timestamp(row.timestamp):(float(row.selected_equal_p_kw),float(row.selected_equal_p_kw)) for row in e.itertuples(index=False)}
    check(len(corridors)==81 and all(ts in demand.index for ts in corridors),"target timestamps")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"exact_targets.csv",e.to_csv(index=False).encode())
    cfg=dict(status="ARCH03C_EXACT_EQUAL_TARGETS",target_hours=81,source_arch03b_sha256=BPIN,source_audit_target_sha256=ar["output_sha256"]["verified_targets.csv"],hardware=hw.__dict__,source_model_hashes=energy.source_hashes,limitations="Perfect foresight; unchanged energy proxy PF .98/loading .90; severe PF .95/route1.6 applies to AC target evidence only. Exact selected P at target hours; no inferred continuous AC bands. Annual AC not run.")
    d.json_new(out/"configuration.json",cfg)
    names=["exact_targets.csv","configuration.json"]
    try:t,s=energy.fixed(hw,demand,pv,corridors,.2)
    except RuntimeError as err:
        if "infeasible" not in str(err).lower():raise
        r=dict(status="ARCH03C_EXACT_TARGET_LP_INFEASIBLE",reason=str(err),new_LP=1,new_AC=0,annual_AC=0,output_sha256={k:sha((out/k).read_bytes()) for k in names},limitation="Selected exact targets infeasible, not proof all reserve policies/hardware infeasible.")
        d.json_new(out/"receipt.json",r);print("ARCH03C_RECEIPT "+json.dumps(r),flush=True);a.transport(out,names+["receipt.json"],"ARCH03C_CHRONOLOGICAL");return
    energy.validate_annual(t,demand,hw,.2,"ARCH03c solution")
    check(len(t)==8760 and t.index.equals(demand.index),"result clock")
    check(np.allclose(t.pv_dc_available_kw,40*.435*pv,atol=TOL,rtol=0),"PV availability")
    for k,v in (("panels_equivalent",40),("battery_modules_equivalent",8),("battery_power_dc_kw",12),("inverter_ac_kva_assumed_unity_pf",12)):
        check(near(s[k],v),"hardware "+k)
    split=t[["pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","curtailed_pv_dc_kw"]]/2
    for k in split:check(np.isfinite(split[k]).all() and split[k].min()>=-1e-6,"site nonnegative "+k)
    soc=split.battery_soc_usable_kwh.to_numpy(float);ch=split.battery_charge_dc_kw.to_numpy(float);dis=split.battery_discharge_dc_kw.to_numpy(float)
    dc=split.pv_dc_generated_kw+split.battery_discharge_dc_kw-split.battery_charge_dc_kw-split.inverter_ac_kw/m.ETA_INV
    sb=soc-np.roll(soc,1)-m.ETA_BAT*ch+dis/m.ETA_BAT
    check(dc.abs().max()<1e-5 and np.abs(sb).max()<1e-5 and soc.min()>=b.FLOOR-1e-6 and soc.max()<=4*4.325+1e-6,"local DC/SOC balance")
    check(ch.max()<=6+1e-6 and (dis/m.ETA_BAT).max()<=6+1e-6 and split.inverter_ac_kw.max()<=6+1e-6 and not ((ch>1e-6)&(dis>1e-6)).any(),"local ratings")
    check((split.pv_dc_generated_kw<=split.pv_dc_available_kw+1e-6).all(),"PV limit")
    checks=[]
    for row in e.itertuples(index=False):
        i=int(row.hour_index);target=float(row.selected_equal_p_kw);actual=float(t.inverter_ac_kw.iloc[i]);start=float(soc[(i-1)%8760]-b.FLOOR)
        check(near(actual,target,1e-6) and start>=float(row.equal_reserve_each_kwh)-1e-6,"target and reserve")
        checks.append(dict(hour_index=i,timestamp=row.timestamp,target_p_kw=target,actual_p_kw=actual,site_start_above_floor_kwh=start,site_required_kwh=row.equal_reserve_each_kwh,site_end_above_floor_kwh=float(soc[i]-b.FLOOR)))
    a.q.write_new(out/"energy_hourly.csv",t.to_csv(index=True,float_format="%.10f").encode())
    stored=pd.read_csv(out/"energy_hourly.csv");energy.validate_annual(stored,demand,hw,.2,"ARCH03c persisted")
    a.q.write_new(out/"target_checks.csv",pd.DataFrame(checks).to_csv(index=False).encode())
    names+=["energy_hourly.csv","target_checks.csv"]
    def kpi(z):
        return dict(import_kwh=float(z.grid_import_kw.sum()),energy_only_self_sufficiency_pct=float(100*(1-z.grid_import_kw.sum()/demand.sum())),curtailment_dc_kwh=float(z.curtailed_pv_dc_kw.sum()),physical_window_efc=float(z.battery_discharge_dc_kw.sum()/m.ETA_BAT/(8*4.096)),charge_dc_kwh=float(z.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(z.battery_discharge_dc_kw.sum()),min_physical_soc_pct=float(100*(.2+(z.battery_soc_usable_kwh.min()-2*b.FLOOR)/(8*5.12))),max_pcc_kva_proxy=float(z.pcc_kva_proxy.max()))
    k0=kpi(base);k1=kpi(t)
    r=dict(status="ARCH03C_EQUAL_EXACT_TARGET_LP_OPTIMAL",hours=8760,target_hours=81,new_LP=1,new_AC=0,annual_AC=0,baseline=k0,corrected=k1,energy_only_annual_import_cost_delta_usd=float((k1["import_kwh"]-k0["import_kwh"])*m.IMPORT_USD_KWH),annual_equipment_usd=float(s["annual_equipment_usd"]),changed_inverter_hours=int((np.abs(t.inverter_ac_kw.to_numpy()-base.inverter_ac_kw.to_numpy())>1e-6).sum()),max_target_delta_kw=max(abs(y["actual_p_kw"]-y["target_p_kw"]) for y in checks),max_site_dc_residual_kw=float(dc.abs().max()),max_site_soc_residual_kwh=float(np.abs(sb).max()),limitation="Energy-only chronological perfect foresight, not annual AC qualification or causal policy. Equal split of two identical independent local DC trajectories; physical site costs excluded.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH03C_RECEIPT "+json.dumps(r),flush=True)
    a.transport(out,names+["receipt.json"],"ARCH03C_CHRONOLOGICAL")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    e,t,ar=audit(args.audit_out.resolve())
    chronological(args.b1.resolve(),args.out.resolve(),e,t,ar)
