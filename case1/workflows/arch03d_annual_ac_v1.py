"""ARCH03d: stored chronological audit then one annual AC validation of severe MST K.
No new LP or hardware assumptions. Preserve all failures, including new ones.
"""
import argparse,io,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03c_equal_reserve_lp_v1 as c
b=c.b;x=c.x;a=c.a;d=c.d;ROOT=c.ROOT;check=c.check;sha=c.sha
DIR=ROOT/"case1/studies/architecture_comparison/outputs/arch03c_2026-12-04"
CPIN="0194a40848a0257dc058997be7105d7323e58f140fff10bbb659aa3affed1af4"
APIN="e40455db1078b90087a9579d5b15c89c079ae793b05daec305206416bc27077b"
TOL=1e-6
def source(kind,pin):
    z=x.unpack(DIR/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity "+kind)
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members "+kind)
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def audit(b1,out):
    z,r=source("ARCH03C_CHRONOLOGICAL",CPIN)
    az,ar=source("ARCH03B_INDEPENDENT_AUDIT",APIN)
    check(r["status"]=="ARCH03C_EQUAL_EXACT_TARGET_LP_OPTIMAL" and r["hours"]==8760 and r["target_hours"]==81 and r["new_LP"]==1 and r["new_AC"]==0,"LP status")
    check(ar["status"]=="ARCH03B_INDEPENDENT_STORED_AUDIT_PASS" and ar["source_sha256"]==c.BPIN and ar["events"]==81,"parent audit")
    check(z["exact_targets.csv"]==az["verified_targets.csv"],"exact target bytes")
    cfg=json.loads(z["configuration.json"])
    check(cfg["source_arch03b_sha256"]==c.BPIN and cfg["source_audit_target_sha256"]==ar["output_sha256"]["verified_targets.csv"],"target source")
    h=cfg["hardware"]
    check((h["panels"],h["battery_modules"],h["battery_power_dc_kw"],h["inverter_kva"],h["transformer_kva"],h["loading_pu"],h["load_pf"],h["export_policy"])==(40,8,12.,12.,5.,.9,.98,"zero"),"hardware")
    t=b.table(z,"energy_hourly.csv");e=b.table(z,"exact_targets.csv");tc=b.table(z,"target_checks.csv")
    base,_,_=x.parent.inputs()
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1)
    dem=profiles.sum(axis=1).to_numpy(float);avail=40*.435*pv.to_numpy(float)
    clock=profiles.index
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);f=b.table(fz,"annual_hourly.csv");fcfg=json.loads(fz["configuration.json"])
    check(fcfg["option"]=="MST_SEVERE_K" and tuple(fcfg["placement"])==a.PLACEMENTS["K"] and fcfg["members"]==a.MEMBERS and (fcfg["pf"],fcfg["route_factor"],fcfg["transformer_kva"])==(.95,1.6,5),"AC parent identity")
    ids=f.loc[~f.all_lv_pass,"hour_index"].tolist()
    check(len(ids)==81 and e.hour_index.tolist()==tc.hour_index.tolist()==ids,"target identities")
    check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all() and pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(clock),"annual parent clock")
    check(np.allclose(f.total_p_kw,base.inverter_ac_kw,atol=TOL,rtol=0) and np.allclose(f.gross_kw,dem,atol=TOL,rtol=0),"baseline identity")
    eta=.95;eb=math.sqrt(.95);floor=2*b.FLOOR;window=8*4.096
    def validate(v):
        check(len(v)==8760 and pd.DatetimeIndex(pd.to_datetime(v.timestamp_lst)).equals(clock),"energy clock")
        cols=["demand_kw","pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","grid_import_kw","grid_export_kw","unserved_kw","curtailed_pv_dc_kw","pcc_kva_proxy"]
        check(np.isfinite(v[cols].to_numpy(float)).all() and (v[cols]>=-TOL).all().all(),"nonfinite/negative")
        check(np.allclose(v.demand_kw,dem,atol=TOL,rtol=0) and np.allclose(v.pv_dc_available_kw,avail,atol=TOL,rtol=0),"frozen profiles")
        ch=v.battery_charge_dc_kw.to_numpy(float);dis=v.battery_discharge_dc_kw.to_numpy(float);soc=v.battery_soc_usable_kwh.to_numpy(float);inv=v.inverter_ac_kw.to_numpy(float)
        gen=v.pv_dc_generated_kw.to_numpy(float);imp=v.grid_import_kw.to_numpy(float)
        ac=inv+imp-dem;dc=gen+dis-ch-inv/eta;sb=soc-np.roll(soc,1)-eb*ch+dis/eb
        check(max(np.abs(ac).max(),np.abs(dc).max(),np.abs(sb).max())<TOL,"AC/DC/cyclic SOC")
        check(np.abs(v.grid_export_kw).max()<TOL and np.abs(v.unserved_kw).max()<TOL,"export/ENS")
        check((gen<=avail+TOL).all() and np.allclose(v.curtailed_pv_dc_kw,avail-gen,atol=TOL,rtol=0),"curtailment")
        check(ch.max()<=12+TOL and (dis/eb).max()<=12+TOL and inv.max()<=12+TOL and not ((ch>TOL)&(dis>TOL)).any(),"local ports after exact half-split")
        check(soc.min()>=floor-TOL and soc.max()<=floor+window+TOL,"physical SOC")
        proxy=np.hypot(imp,dem*math.sqrt(1/.98**2-1))
        check(np.allclose(v.pcc_kva_proxy,proxy,atol=TOL,rtol=0) and proxy.max()<=4.5+TOL,"historical energy proxy")
        return dict(import_kwh=float(imp.sum()),energy_only_self_sufficiency_pct=float(100*(1-imp.sum()/dem.sum())),curtailment_dc_kwh=float(v.curtailed_pv_dc_kw.sum()),physical_window_efc=float(dis.sum()/eb/window),charge_dc_kwh=float(ch.sum()),discharge_dc_kwh=float(dis.sum()),min_physical_soc_pct=float(100*(.2+(soc.min()-floor)/(8*5.12))),max_pcc_kva_proxy=float(proxy.max())),dict(ac=float(np.abs(ac).max()),dc=float(np.abs(dc).max()),soc=float(np.abs(sb).max()))
    k0,res0=validate(base);k1,res1=validate(t)
    for label,k in (("baseline",k0),("corrected",k1)):
        for name,value in k.items():check(near(value,r[label][name],1e-5),"KPI "+label+" "+name)
    soc=t.battery_soc_usable_kwh.to_numpy(float)/2
    for target,logged in zip(e.itertuples(index=False),tc.itertuples(index=False)):
        i=int(target.hour_index);p=float(target.selected_equal_p_kw);start=float(soc[(i-1)%8760]-b.FLOOR);req=p/2/b.ETA
        check(pd.Timestamp(target.timestamp)==pd.Timestamp(logged.timestamp)==clock[i],"target clock")
        check(near(req,target.equal_reserve_each_kwh) and near(p,t.inverter_ac_kw.iloc[i]) and start>=req-TOL,"target energy")
        for key,val in (("target_p_kw",p),("actual_p_kw",t.inverter_ac_kw.iloc[i]),("site_start_above_floor_kwh",start),("site_required_kwh",req),("site_end_above_floor_kwh",soc[i]-b.FLOOR)):
            check(near(getattr(logged,key),val),"target receipt "+key)
    changed=int((np.abs(t.inverter_ac_kw.to_numpy()-base.inverter_ac_kw.to_numpy())>TOL).sum())
    check(changed==r["changed_inverter_hours"]==290,"changed hours")
    check(near((k1["import_kwh"]-k0["import_kwh"])*.29,r["energy_only_annual_import_cost_delta_usd"],1e-5),"import cost")
    # Recover exact passing probe rows for target parity in the subsequent AC run.
    bz,br=c.source("ARCH03B_RESERVE_DIAGNOSTIC",c.BPIN)
    probes=b.table(bz,"reserve_probes.csv")
    targets={}
    for row in e.itertuples(index=False):
        sub=probes[probes.hour_index.eq(row.hour_index)&probes.equal_split&probes.all_lv_pass]
        q=sub[np.abs(sub.total_p_kw-row.selected_equal_p_kw)<=1e-10]
        check(len(q)==1,"exact signed passing probe")
        targets[int(row.hour_index)]=q.iloc[0]
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    receipt=dict(status="ARCH03C_INDEPENDENT_STORED_ENERGY_AUDIT_PASS",source_sha256=CPIN,targets=81,hours=8760,changed_inverter_hours=changed,baseline=k0,corrected=k1,baseline_residuals=res0,corrected_residuals=res1,new_LP=0,new_AC=0,limitation="Stored energy and target audit, not a new optimizer solve or AC validation.")
    d.json_new(out/"receipt.json",receipt);print("ARCH03C_AUDIT_RECEIPT "+json.dumps(receipt),flush=True)
    a.transport(out,["receipt.json"],"ARCH03C_INDEPENDENT_AUDIT")
    return t,base,f,e,targets,g,profiles,fcfg,reg
def annual_ac(out,t,base,f,e,targets,g,profiles,fcfg,reg):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    net,meta,second,sites,length=a.network(g,"MST",1.6,a.PLACEMENTS["K"])
    check(second is not None and near(length,fcfg["route_m"],1e-8),"graph parity")
    cfg=dict(option="MST_SEVERE_K_ARCH03C",parent_option=fcfg["option"],parent_annual_sha256=x.PIN,energy_sha256=CPIN,source_core=reg["core_sources"],members=a.MEMBERS,placement=list(a.PLACEMENTS["K"]),pf=.95,route_factor=1.6,route_m=length,transformer_kva=5,panels=40,battery_modules=8,battery_power_dc_kw=12,inverter_kva=12,q_kvar=0,dispatch="ARCH03c exact stored equal split",source_energy_cost_basis="historical 0.29 USD/kWh")
    d.json_new(out/"configuration.json",cfg)
    rows=[];unchanged=0;target_checks=0;max_delta=0.;max_target_delta=0.
    # Replay every hour on the same AC solver. Compare unchanged inputs and target probes, not a changed baseline.
    for i,r in enumerate(t.itertuples(index=False)):
        p=max(0.,float(r.inverter_ac_kw));v=profiles.iloc[i];old=f.iloc[i]
        z=a.solve(net,meta,second,sites,v,.95,p)
        if abs(p-float(old.total_p_kw))<=1e-9:
            max_delta=max(max_delta,x.regression(z,old));unchanged+=1
        if i in targets:
            pr=targets[i];check(z["converged"] and z["all_lv_pass"],"target electrical classification")
            for k in a.q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu","feeder_loss_kw","transformer_loss_kw"]:
                delta=abs(z[k]-float(pr[k]));check(delta<1e-7,"target parity "+k);max_target_delta=max(max_target_delta,delta)
            check(z["min_voltage_house"]==pr["min_voltage_house"],"target house")
            target_checks+=1
        rows.append(dict(hour_index=i,timestamp=str(r.timestamp_lst),gross_kw=float(r.demand_kw),total_p_kw=p,site1_p_kw=p/2,site2_p_kw=p/2,**z))
        if (i+1)%1460==0:print(f"ARCH03D_PROGRESS {i+1}/8760",flush=True)
    q=pd.DataFrame(rows);check(len(q)==8760 and q.hour_index.is_unique and target_checks==81,"annual coverage")
    ok=q[q.converged];old_fail=~f.all_lv_pass;new_fail=~q.all_lv_pass
    check(int(old_fail.sum())==81,"baseline failures")
    rescued=old_fail&~new_fail;new=~old_fail&new_fail;both=old_fail&new_fail
    ev=[]
    for i in np.flatnonzero(old_fail|new_fail):
        ev.append(dict(hour_index=int(i),timestamp=q.timestamp.iloc[i],baseline_failed=bool(old_fail.iloc[i]),corrected_failed=bool(new_fail.iloc[i]),transition="RESOLVED" if rescued.iloc[i] else "NEW" if new.iloc[i] else "BOTH_FAIL",baseline_p_kw=float(f.total_p_kw.iloc[i]),corrected_p_kw=float(q.total_p_kw.iloc[i]),baseline_min_v_pu=float(f.min_lv_voltage_pu.iloc[i]),corrected_min_v_pu=float(q.min_lv_voltage_pu.iloc[i]) if q.converged.iloc[i] else None,baseline_trafo_pct=float(f.trafo_loading_pct.iloc[i]),corrected_trafo_pct=float(q.trafo_loading_pct.iloc[i]) if q.converged.iloc[i] else None,baseline_soc_usable_kwh=float(base.battery_soc_usable_kwh.iloc[i]),corrected_soc_usable_kwh=float(t.battery_soc_usable_kwh.iloc[i]),pv_available_kw=float(t.pv_dc_available_kw.iloc[i])))
    a.q.write_new(out/"annual_hourly.csv",q.to_csv(index=False).encode())
    a.q.write_new(out/"matched_failure_events.csv",pd.DataFrame(ev).to_csv(index=False).encode())
    def metrics(v):
        u=v[v.converged];complete=len(u)==8760
        result=dict(hours=len(v),converged_hours=len(u),failed_hours=int((~v.all_lv_pass).sum()),under_voltage_hours=int((u.min_lv_voltage_pu<.95-1e-8).sum()),over_voltage_hours=int((u.max_lv_voltage_pu>1.05+1e-8).sum()),trafo_overload_hours=int((u.trafo_loading_pct>100+1e-6).sum()),line_overload_hours=int((u.line_loading_pct>100+1e-6).sum()),reverse_export_hours=int((u.pcc_p_kw< -1e-6).sum()),optional_under_097_hours=int((u.min_lv_voltage_pu<.97).sum()),min_voltage_pu=float(u.min_lv_voltage_pu.min()) if len(u) else None,max_voltage_pu=float(u.max_lv_voltage_pu.max()) if len(u) else None,peak_trafo_pct=float(u.trafo_loading_pct.max()) if len(u) else None,peak_line_pct=float(u.line_loading_pct.max()) if len(u) else None)
        for k in ("loss_kw","feeder_loss_kw","transformer_loss_kw"):result["annual_"+k.replace("_kw","_kwh")]=float(u[k].sum()) if complete else None
        result["annual_pcc_import_kwh"]=float(u.pcc_p_kw.clip(lower=0).sum()) if complete else None
        result["annual_equipment_plus_actual_import_usd"]=3483.681537318088+.29*result["annual_pcc_import_kwh"] if complete else None
        return result
    names=["configuration.json","annual_hourly.csv","matched_failure_events.csv"]
    r=dict(status="ARCH03D_ANNUAL_AC_VALIDATION_COMPLETE",baseline=metrics(f),corrected=metrics(q),resolved=int(rescued.sum()),new_failures=int(new.sum()),both_fail=int(both.sum()),both_pass=int((~old_fail&~new_fail).sum()),unchanged_input_regressions=unchanged,max_unchanged_delta=max_delta,target_regressions=target_checks,max_target_delta=max_target_delta,new_AC=8760,new_LP=0,limitation="Conditional balanced AC, perfect foresight, not a causal controller or outage validation. Actual PCC imports include AC losses; site costs excluded.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH03D_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
    a.transport(out,names+["receipt.json"],"ARCH03D_ANNUAL_AC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    state=audit(args.b1.resolve(),args.audit_out.resolve())
    annual_ac(args.out.resolve(),*state)
