"""ARCH03f: final bounded annual comparison. Independent ARCH03e audit first.
No new LP or further automatic correction, retain all residual/new violations.
"""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03e_bounded_reserve_followup_v1 as e
w=e.w;c=e.c;b=e.b;x=e.x;a=e.a;d=e.d;ROOT=e.ROOT;check=e.check;sha=e.sha
DIR=ROOT/"case1/studies/architecture_comparison/outputs/arch03e_2026-12-04"
PIN="f631a43a018d47d0f9ea5e24e8a92364166ac55082cb1df5e129128860448bdd"
APIN="3f90ebab61202014a0c7ad0790fb88d0b8ae69cf93d9c3c9bdccbd39891152cd"
TOL=1e-6
def source(kind,pin):
    z=x.unpack(DIR/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity "+kind)
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members "+kind)
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def audit(b1,out):
    z,r=source("ARCH03E_BOUNDED_FOLLOWUP",PIN)
    az,ar=source("ARCH03D_INDEPENDENT_AUDIT",APIN)
    check(r["status"]=="ARCH03E_EXACT_TARGET_LP_OPTIMAL" and r["hours"]==8760 and r["target_hours"]==93 and r["new_LP"]==1 and r["new_AC"]==0,"LP status")
    check(ar["status"]=="ARCH03D_INDEPENDENT_STORED_AC_AUDIT_PASS" and ar["source_sha256"]==e.PIN and ar["bounded_lp_gate"] and ar["resolved"]==81 and ar["new_failures"]==12,"parent audit")
    check(z["exact_targets.csv"]==az["combined_targets.csv"],"target bytes")
    cfg=json.loads(z["configuration.json"]);h=cfg["hardware"]
    check(cfg["source_arch03d_sha256"]==e.PIN and cfg["audit_target_sha256"]==ar["output_sha256"]["combined_targets.csv"],"source identity")
    check((h["panels"],h["battery_modules"],h["battery_power_dc_kw"],h["inverter_kva"],h["transformer_kva"],h["loading_pu"],h["load_pf"],h["export_policy"])==(40,8,12.,12.,5.,.9,.98,"zero"),"hardware")
    t=b.table(z,"energy_hourly.csv");targets=b.table(z,"exact_targets.csv");tc=b.table(z,"target_checks.csv")
    base,_,_=x.parent.inputs()
    cz,cr=w.source("ARCH03C_CHRONOLOGICAL",w.CPIN);prior=b.table(cz,"energy_hourly.csv")
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);f=b.table(fz,"annual_hourly.csv");fcfg=json.loads(fz["configuration.json"])
    dz=x.unpack(e.DIR/"ARCH03D_ANNUAL_AC.zip",e.PIN);q=b.table(dz,"annual_hourly.csv");dcfg=json.loads(dz["configuration.json"])
    check(fcfg["option"]=="MST_SEVERE_K" and dcfg["parent_annual_sha256"]==x.PIN and dcfg["energy_sha256"]==w.CPIN and near(fcfg["route_m"],dcfg["route_m"]) and fcfg["core_sources"]==dcfg["source_core"],"AC source identity")
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1)
    check(reg["core_sources"]==fcfg["core_sources"],"core parity")
    clock=profiles.index;dem=profiles.sum(axis=1).to_numpy(float);avail=40*.435*pv.to_numpy(float)
    eb=math.sqrt(.95);eta=.95;floor=2*b.FLOOR;window=8*4.096
    def validate(v):
        check(len(v)==8760 and pd.DatetimeIndex(pd.to_datetime(v.timestamp_lst)).equals(clock),"energy clock")
        cols=["demand_kw","pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","grid_import_kw","grid_export_kw","unserved_kw","curtailed_pv_dc_kw","pcc_kva_proxy"]
        check(np.isfinite(v[cols]).all().all() and (v[cols]>=-TOL).all().all(),"finite/nonnegative")
        check(np.allclose(v.demand_kw,dem,atol=TOL,rtol=0) and np.allclose(v.pv_dc_available_kw,avail,atol=TOL,rtol=0),"frozen profiles")
        ch=v.battery_charge_dc_kw.to_numpy(float);dis=v.battery_discharge_dc_kw.to_numpy(float);soc=v.battery_soc_usable_kwh.to_numpy(float);inv=v.inverter_ac_kw.to_numpy(float);gen=v.pv_dc_generated_kw.to_numpy(float);imp=v.grid_import_kw.to_numpy(float)
        ac=inv+imp-dem;dc=gen+dis-ch-inv/eta;sb=soc-np.roll(soc,1)-eb*ch+dis/eb
        check(max(np.abs(ac).max(),np.abs(dc).max(),np.abs(sb).max())<TOL,"AC/DC/cyclic SOC")
        check(np.abs(v.grid_export_kw).max()<TOL and np.abs(v.unserved_kw).max()<TOL,"export/ENS")
        check((gen<=avail+TOL).all() and np.allclose(v.curtailed_pv_dc_kw,avail-gen,atol=TOL,rtol=0),"curtailment")
        check(ch.max()<=12+TOL and (dis/eb).max()<=12+TOL and inv.max()<=12+TOL and not ((ch>TOL)&(dis>TOL)).any(),"local ports after exact half-split")
        check(soc.min()>=floor-TOL and soc.max()<=floor+window+TOL,"physical SOC")
        proxy=np.hypot(imp,dem*math.sqrt(1/.98**2-1))
        check(np.allclose(v.pcc_kva_proxy,proxy,atol=TOL,rtol=0) and proxy.max()<=4.5+TOL,"energy proxy")
        return dict(import_kwh=float(imp.sum()),self_sufficiency_pct=float(100*(1-imp.sum()/dem.sum())),curtailment_dc_kwh=float(v.curtailed_pv_dc_kw.sum()),physical_window_efc=float(dis.sum()/eb/window),charge_dc_kwh=float(ch.sum()),discharge_dc_kwh=float(dis.sum()),min_physical_soc_pct=float(100*(.2+(soc.min()-floor)/(8*5.12)))),dict(ac=float(np.abs(ac).max()),dc=float(np.abs(dc).max()),soc=float(np.abs(sb).max()))
    kpis={};res={}
    for label,v in (("baseline",base),("prior",prior),("corrected",t)):
        kpis[label],res[label]=validate(v)
        for k,y in kpis[label].items():check(near(y,r[label][k],1e-5),"KPI "+label+" "+k)
    for v,en in ((f,base),(q,prior)):
        check(len(v)==8760 and v.hour_index.tolist()==list(range(8760)) and v.converged.all() and pd.DatetimeIndex(pd.to_datetime(v.timestamp)).equals(clock),"AC chronology")
        check(np.allclose(v.total_p_kw,en.inverter_ac_kw,atol=TOL,rtol=0) and np.allclose(v.gross_kw,dem,atol=TOL,rtol=0),"AC input parity")
    first=np.flatnonzero(~f.all_lv_pass).tolist();second=np.flatnonzero(~q.all_lv_pass).tolist()
    check(len(first)==81 and len(second)==12 and not set(first)&set(second),"failure sets")
    check(targets.hour_index.tolist()==tc.hour_index.tolist()==sorted(first+second) and targets.hour_index.is_unique,"combined targets")
    bz,br=c.source("ARCH03B_RESERVE_DIAGNOSTIC",c.BPIN);probes=b.table(bz,"reserve_probes.csv")
    expected={};soc=t.battery_soc_usable_kwh.to_numpy(float)/2
    for target,logged in zip(targets.itertuples(index=False),tc.itertuples(index=False)):
        i=int(target.hour_index);p=float(target.target_p_kw)
        check(pd.Timestamp(target.timestamp)==pd.Timestamp(logged.timestamp)==clock[i] and target.origin==logged.origin,"target identity")
        if i in first:
            check(target.origin=="ARCH03B_SIGNED_PASS","first source")
            sub=probes[probes.hour_index.eq(i)&probes.equal_split&probes.all_lv_pass]
            hit=sub[(sub.total_p_kw-p).abs()<=1e-10];check(len(hit)==1,"signed probe");expected[i]=hit.iloc[0]
        else:
            check(target.origin=="ARCH02_SIGNED_PASS" and f.all_lv_pass.iloc[i] and near(p,f.total_p_kw.iloc[i]),"restored baseline");expected[i]=f.iloc[i]
        start=float(soc[(i-1)%8760]-b.FLOOR)
        check(avail[i]<=1e-8 and start>=p/2/b.ETA-TOL,"night reserve")
        for k,v in (("target_p_kw",p),("actual_p_kw",t.inverter_ac_kw.iloc[i]),("site_start_above_floor_kwh",start),("site_end_above_floor_kwh",soc[i]-b.FLOOR)):
            check(near(getattr(logged,k),v),"logged target "+k)
        check(near(p,t.inverter_ac_kw.iloc[i]),"exact dispatch")
    changed=int((np.abs(t.inverter_ac_kw.to_numpy()-prior.inverter_ac_kw.to_numpy())>TOL).sum())
    check(changed==r["changed_vs_prior_hours"]==182,"changed hours")
    check(near((kpis["corrected"]["import_kwh"]-kpis["baseline"]["import_kwh"])*.29,r["annual_energy_import_cost_delta_usd"],1e-5),"cost")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    rec=dict(status="ARCH03E_INDEPENDENT_STORED_ENERGY_AUDIT_PASS",source_sha256=PIN,hours=8760,targets=93,changed_vs_prior_hours=changed,kpis=kpis,residuals=res,new_AC=0,new_LP=0)
    d.json_new(out/"receipt.json",rec);print("ARCH03E_AUDIT_RECEIPT "+json.dumps(rec),flush=True);a.transport(out,["receipt.json"],"ARCH03E_INDEPENDENT_AUDIT")
    return t,base,prior,f,q,expected,g,profiles,fcfg,reg
def metrics(v):
    u=v[v.converged];complete=len(u)==8760
    m=dict(hours=len(v),converged_hours=len(u),failed_hours=int((~v.all_lv_pass).sum()),under_voltage_hours=int((u.min_lv_voltage_pu<.95-1e-8).sum()),over_voltage_hours=int((u.max_lv_voltage_pu>1.05+1e-8).sum()),trafo_overload_hours=int((u.trafo_loading_pct>100+1e-6).sum()),line_overload_hours=int((u.line_loading_pct>100+1e-6).sum()),reverse_export_hours=int((u.pcc_p_kw< -1e-6).sum()),optional_under_097_hours=int((u.min_lv_voltage_pu<.97).sum()),min_voltage_pu=float(u.min_lv_voltage_pu.min()) if len(u) else None,max_voltage_pu=float(u.max_lv_voltage_pu.max()) if len(u) else None,peak_trafo_pct=float(u.trafo_loading_pct.max()) if len(u) else None,peak_line_pct=float(u.line_loading_pct.max()) if len(u) else None)
    for k in ("loss_kw","feeder_loss_kw","transformer_loss_kw"):m["annual_"+k.replace("_kw","_kwh")]=float(u[k].sum()) if complete else None
    m["annual_pcc_import_kwh"]=float(u.pcc_p_kw.clip(lower=0).sum()) if complete else None
    m["annual_equipment_plus_actual_import_usd"]=3483.681537318088+.29*m["annual_pcc_import_kwh"] if complete else None
    return m
def annual(out,t,base,prior,f,q,targets,g,profiles,fcfg,reg):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    net,meta,second,sites,length=a.network(g,"MST",1.6,a.PLACEMENTS["K"]);check(second is not None and near(length,fcfg["route_m"],1e-8),"graph parity")
    cfg=dict(option="MST_SEVERE_K_ARCH03E",baseline_annual_sha256=x.PIN,prior_annual_sha256=e.PIN,energy_sha256=PIN,source_core=reg["core_sources"],members=a.MEMBERS,placement=list(a.PLACEMENTS["K"]),pf=.95,route_factor=1.6,route_m=length,transformer_kva=5,panels=40,battery_modules=8,battery_power_dc_kw=12,inverter_kva=12,q_kvar=0,dispatch="ARCH03e exact stored equal split",source_energy_cost_basis="historical 0.29 USD/kWh")
    d.json_new(out/"configuration.json",cfg)
    rows=[];same=[0,0];deltas=[0.,0.];nt=0;dt=0.
    fields=["min_lv_voltage_pu","max_lv_voltage_pu","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu"]
    for i,r in enumerate(t.itertuples(index=False)):
        p=max(0.,float(r.inverter_ac_kw));z=a.solve(net,meta,second,sites,profiles.iloc[i],.95,p)
        for j,parent in enumerate((f,q)):
            prev=parent.iloc[i]
            if abs(p-float(prev.total_p_kw))<=1e-9:
                deltas[j]=max(deltas[j],x.regression(z,prev));same[j]+=1
        if i in targets:
            pr=targets[i];check(z["converged"] and z["all_lv_pass"],"target classification")
            delta=max(abs(z[k]-float(pr[k])) for k in fields);check(delta<1e-7 and z["min_voltage_house"]==pr["min_voltage_house"],"target parity");dt=max(dt,delta);nt+=1
        rows.append(dict(hour_index=i,timestamp=str(r.timestamp_lst),gross_kw=float(r.demand_kw),total_p_kw=p,site1_p_kw=p/2,site2_p_kw=p/2,**z))
        if (i+1)%1460==0:print(f"ARCH03F_PROGRESS {i+1}/8760",flush=True)
    v=pd.DataFrame(rows);check(len(v)==8760 and v.hour_index.is_unique and nt==93,"coverage")
    masks=[~y.all_lv_pass for y in (f,q,v)];old,pre,new=masks
    def transition(p,n):return dict(resolved=int((p&~n).sum()),new_failures=int((~p&n).sum()),both_fail=int((p&n).sum()),both_pass=int((~p&~n).sum()))
    events=[]
    for i in np.flatnonzero(old|pre|new):
        row=dict(hour_index=int(i),timestamp=v.timestamp.iloc[i],target=i in targets,pv_available_kw=float(t.pv_dc_available_kw.iloc[i]))
        for label,ac,en,fail in zip(("baseline","prior","final"),(f,q,v),(base,prior,t),masks):
            row.update({label+"_failed":bool(fail.iloc[i]),label+"_p_kw":float(ac.total_p_kw.iloc[i]),label+"_min_v_pu":float(ac.min_lv_voltage_pu.iloc[i]) if ac.converged.iloc[i] else None,label+"_trafo_pct":float(ac.trafo_loading_pct.iloc[i]) if ac.converged.iloc[i] else None,label+"_start_soc_usable_kwh":float(en.battery_soc_usable_kwh.iloc[(i-1)%8760])})
        events.append(row)
    a.q.write_new(out/"annual_hourly.csv",v.to_csv(index=False).encode());a.q.write_new(out/"matched_failure_events.csv",pd.DataFrame(events).to_csv(index=False).encode())
    names=["configuration.json","annual_hourly.csv","matched_failure_events.csv"]
    rec=dict(status="ARCH03F_FINAL_BOUNDED_ANNUAL_AC_COMPLETE",baseline=metrics(f),prior=metrics(q),final=metrics(v),vs_baseline=transition(old,new),vs_prior=transition(pre,new),unchanged_vs_baseline_regressions=same[0],unchanged_vs_prior_regressions=same[1],max_unchanged_vs_baseline_delta=deltas[0],max_unchanged_vs_prior_delta=deltas[1],target_regressions=nt,max_target_delta=dt,new_AC=8760,new_LP=0,limitation="Conditional balanced AC and perfect foresight. No automatic additional correction, field certification, or causal/outage claim. Infrastructure costs excluded.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",rec);print("ARCH03F_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.transport(out,names+["receipt.json"],"ARCH03F_ANNUAL_AC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    state=audit(args.b1.resolve(),args.audit_out.resolve());annual(args.out.resolve(),*state)
