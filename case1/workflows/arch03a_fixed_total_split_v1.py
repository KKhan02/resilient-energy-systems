"""ARCH03a: bounded fixed-total-power redistribution screen of the 81 clustered severe MST failures.
No LP, no annual AC replay, no changed topology, no chronological dispatch claim.
"""
import argparse,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch01_matched_placement_v1 as a
from case1.workflows import arch02_matched_annual_v1 as parent
from case1.workflows import b43_corrective_diagnostics_v1 as d
ROOT=a.ROOT; check=a.check; sha=a.sha
D=ROOT/"case1/studies/architecture_comparison/outputs/arch02_2026-12-04"
PIN="123d518c6554aad560973d577793bc980031c3644d363c07d405c07a94380482"
AUDIT="8e8fd14eb717841bfd68e9f86dac63cb176be1fc9309b6b760f295dfdb4cdde2"
TOL=1e-7
def unpack(path,pin):
    b=path.read_bytes();check(sha(b)==pin,"source SHA "+path.name)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"source CRC")
        return {k:z.read(k) for k in z.namelist()}
def split_bounds(p,cap):
    check(0<=p<=12+TOL and 0<=cap<=6+TOL,"port bound")
    return max(0.,p-cap),min(cap,p)
def instant_cap(pv_dc,soc0,floor,eta_bat,eta_inv):
    # Frozen equal site resource and start-of-hour SOC; can curtail PV; no AC charging.
    # This is an upper envelope, not a feasible chronological end-SOC schedule.
    check(pv_dc>=-TOL and soc0>=floor-TOL,"instantaneous source")
    return min(6.,eta_inv*(max(0.,pv_dc)+eta_bat*min(6.,max(0.,soc0-floor))))
def selftest():
    check(split_bounds(4,6)==(0.,4.),"4kW split")
    check(split_bounds(10,6)==(4.,6.),"10kW split")
    check(split_bounds(0,6)==(0.,0.),"zero lever")
    check(instant_cap(0,1,1,.97,.95)==0,"empty dark")
    check(abs(instant_cap(0,3,1,.97,.95)-1.843)<TOL,"discharge efficiency")
    check(instant_cap(20,1,1,.97,.95)==6.,"inverter cap")
def solve_split(net,meta,second,sites,values,pf,p,p1):
    p2=p-p1;check(-TOL<=p1<=6+TOL and -TOL<=p2<=6+TOL,"two inverter limits")
    # Same shared extraction, scaling and Q0 as signed ARCH01/02.
    ac=a.ac
    houses,gross=ac.inject(net,meta,values,pf,p1,0.,exact_cohort=True)
    net.sgen.at[second,"p_mw"]=p2*ac.ROOT_FACTOR/1000.
    net.sgen.at[second,"q_mvar"]=0.
    try:a.pp.runpp(net,**ac.SOLVER)
    except a.LoadflowNotConverged:return dict(converged=False,all_lv_pass=False,q_kvar=0.)
    check(bool(net.converged),"convergence flag")
    m=ac.extract(net,meta,houses,gross,p,0.)
    x=ac.legacy_b(m,ac.B42,0.)
    x.update(site1_voltage_pu=float(net.res_bus.at[sites[0],"vm_pu"]),
             site2_voltage_pu=float(net.res_bus.at[sites[1],"vm_pu"]),
             feeder_loss_kw=float(net.res_line.pl_mw.sum())*1000./ac.ROOT_FACTOR,
             transformer_loss_kw=float(net.res_trafo.pl_mw.sum())*1000./ac.ROOT_FACTOR,
             min_voltage_house=m.min_house)
    check(abs(x["feeder_loss_kw"]+x["transformer_loss_kw"]-m.loss_kw)<1e-8,"loss balance")
    return x
def regression(x,y):
    d.compare_baseline(x,y)
    for k in ("site1_voltage_pu","site2_voltage_pu","feeder_loss_kw","transformer_loss_kw"):
        check(abs(float(x[k])-float(y[k]))<TOL,"baseline "+k)
    check(x["min_voltage_house"]==y["min_voltage_house"],"baseline min house")
    return max(abs(float(x[k])-float(y[k])) for k in a.q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu","feeder_loss_kw","transformer_loss_kw"])
def run(b1,out):
    selftest()
    audit=unpack(D/"ARCH02_INDEPENDENT.zip",AUDIT)
    rr=json.loads(audit["receipt.json"])
    check(rr==json.loads((D/"INDEPENDENT_QUALIFICATION.json").read_bytes()) and rr["status"]=="ARCH02_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and rr["annual_rows"]==70080,"parent audit")
    for k,h in rr["output_sha256"].items():check(sha(audit[k])==h,"audit table")
    z=unpack(D/"MST_SEVERE_K_ARCH02.zip",PIN)
    rec=json.loads(z["receipt.json"]);cfg=json.loads(z["configuration.json"])
    check(rec==json.loads((D/"MST_SEVERE_K_ARCH02_RECEIPT.json").read_bytes()) and rec["configuration"]==cfg,"original receipt")
    for k,h in rec["output_sha256"].items():check(sha(z[k])==h,"annual member")
    check(cfg["option"]=="MST_SEVERE_K" and tuple(cfg["placement"])==a.PLACEMENTS["K"] and cfg["members"]==a.MEMBERS and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["panels"],cfg["battery_modules"],cfg["battery_power_dc_kw"],cfg["inverter_kva"])==(.95,1.6,5,40,8,12,12),"case identity")
    f=pd.read_csv(io.BytesIO(z["annual_hourly.csv"]))
    t,s,_=parent.inputs()
    g,profiles,pv,old,points,annual,archive,reg=a.source(b1)
    check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all(),"annual coverage")
    check(pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(profiles.index) and pd.DatetimeIndex(pd.to_datetime(t.timestamp_lst)).equals(profiles.index),"clock")
    check(np.allclose(f.total_p_kw,t.inverter_ac_kw,atol=TOL,rtol=0) and np.allclose(f.gross_kw,profiles.sum(axis=1),atol=TOL,rtol=0),"trajectory")
    ids=f.loc[~f.all_lv_pass,"hour_index"].astype(int).tolist()
    check(len(ids)==81 and rec["failed_hours"]==81,"bounded residual events")
    contrast=pd.read_csv(io.BytesIO(audit["matched_failure_events.csv"]))
    ck=contrast[contrast.option.eq("MST_SEVERE_K") & contrast.alternative_failed]
    check(sorted(ck.hour_index.tolist())==ids,"matched audit events")
    energy=a.EnergyModel(ROOT);m=energy.model
    check((m.ETA_INV,m.ETA_BAT)==(.95,np.sqrt(.95)),"efficiency")
    floor=energy.fixed_module.physical_soc_floor_usable_kwh(4,.2)
    net,meta,second,sites,length=a.network(g,"MST",1.6,a.PLACEMENTS["K"])
    check(second is not None and abs(length-cfg["route_m"])<TOL,"signed graph")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    pre_ids=sorted({ids[0],ids[-1],int(f.min_lv_voltage_pu.idxmin()),int(f.trafo_loading_pct.idxmax()),int(f.total_p_kw.idxmax()),int(f.total_p_kw.idxmin())})
    worst=0.;solves=0;replays=0;reg_rows=[]
    for i in pre_ids:
        p=max(0.,float(f.total_p_kw.iloc[i]));x=solve_split(net,meta,second,sites,profiles.iloc[i],.95,p,p/2)
        delta=regression(x,f.iloc[i]);worst=max(worst,delta);solves+=1;replays+=1;reg_rows.append(dict(hour_index=i,phase="preflight",max_metric_delta=delta))
    d.json_new(out/"preflight.json",dict(status="ARCH03A_BASELINE_REGRESSION_PASS",hours=pre_ids,new_AC=solves,max_metric_delta=worst))
    events=[];probes=[]
    for i in ids:
        base=f.iloc[i];p=max(0.,float(base.total_p_kw))
        pvdc=float(t.pv_dc_available_kw.iloc[i])/2
        soc0=float(t.battery_soc_usable_kwh.iloc[(i-1)%8760])/2
        soc1=float(t.battery_soc_usable_kwh.iloc[i])/2
        cap=instant_cap(pvdc,soc0,floor,m.ETA_BAT,m.ETA_INV)
        lo,hi=split_bounds(p,6.);elo,ehi=split_bounds(p,cap)
        check(elo<=ehi+TOL and p/2<=cap+TOL,"signed proportional point inside instantaneous envelope")
        row=dict(hour_index=i,timestamp=str(base.timestamp),baseline_p_kw=p,baseline_vmin_pu=float(base.min_lv_voltage_pu),baseline_trafo_pct=float(base.trafo_loading_pct),baseline_min_house=base.min_voltage_house,pv_dc_each_kw=pvdc,soc_start_usable_each_kwh=soc0,soc_end_usable_each_kwh=soc1,physical_floor_usable_each_kwh=floor,instant_cap_each_kw=cap,split_lo_kw=lo,split_hi_kw=hi,energy_split_lo_kw=elo,energy_split_hi_kw=ehi)
        if p<=1e-8:
            events.append(dict(**row,zero_total_p=True,probes=0,converged_probes=0,ac_feasible_probe=False,instant_energy_and_ac_feasible_probe=False,best_vmin_pu=float(base.min_lv_voltage_pu),best_instant_energy_vmin_pu=float(base.min_lv_voltage_pu)))
            continue
        # Include endpoints of both envelopes, equal split, and eleven evenly spaced
        # inverter-bounded points. No inference between finite tested points.
        candidates=[float(x) for x in [*np.linspace(lo,hi,11),max(lo,min(hi,elo)),max(lo,min(hi,ehi))]]
        # Include the signed midpoint exactly once, even when floating-point
        # grid arithmetic returns a nearly identical value.
        xs=[p/2]
        for x in sorted(candidates):
            x=max(lo,min(hi,x))
            if all(abs(x-y)>1e-12 for y in xs):xs.append(x)
        xs.sort()
        check(len(xs)<=14 and lo-TOL<=xs[0]<=xs[-1]<=hi+TOL,"probe cap")
        local=[]
        for p1 in xs:
            p1=max(lo,min(hi,p1));p2=p-p1
            if abs(p1-p/2)<1e-12:p1=p/2;p2=p/2
            x=solve_split(net,meta,second,sites,profiles.iloc[i],.95,p,p1);solves+=1
            if p1==p/2:
                delta=regression(x,base);worst=max(worst,delta);replays+=1;reg_rows.append(dict(hour_index=i,phase="equal_split",max_metric_delta=delta))
            inst=p1<=cap+TOL and p2<=cap+TOL
            local.append(dict(hour_index=i,timestamp=str(base.timestamp),total_p_kw=p,site1_p_kw=p1,site2_p_kw=p2,instant_energy_envelope=inst,**x))
        probes.extend(local)
        ok=[x for x in local if x["converged"]]
        inst=[x for x in ok if x["instant_energy_envelope"]]
        events.append(dict(**row,zero_total_p=False,probes=len(local),converged_probes=len(ok),ac_feasible_probe=any(x["all_lv_pass"] for x in ok),instant_energy_and_ac_feasible_probe=any(x["all_lv_pass"] for x in inst),best_vmin_pu=max(x["min_lv_voltage_pu"] for x in ok),best_instant_energy_vmin_pu=max(x["min_lv_voltage_pu"] for x in inst)))
    ef=pd.DataFrame(events);pf=pd.DataFrame(probes)
    check(len(ef)==81 and ef.hour_index.is_unique and solves<=6+81*14,"coverage cap")
    check(replays==len(pre_ids)+int((~ef.zero_total_p).sum()),"equal split regressions")
    a.q.write_new(out/"failure_events.csv",ef.to_csv(index=False).encode())
    # Explicit headers even if every failure has zero aggregate injection.
    if pf.empty:pf=pd.DataFrame(columns=["hour_index","timestamp","total_p_kw","site1_p_kw","site2_p_kw","instant_energy_envelope","converged","all_lv_pass","min_lv_voltage_pu"])
    a.q.write_new(out/"split_probes.csv",pf.to_csv(index=False).encode())
    a.q.write_new(out/"baseline_regressions.csv",pd.DataFrame(reg_rows).to_csv(index=False).encode())
    names=["preflight.json","failure_events.csv","split_probes.csv","baseline_regressions.csv"]
    r=dict(status="ARCH03A_FIXED_TOTAL_SPLIT_DIAGNOSTIC_COMPLETE",source_annual_sha256=PIN,source_audit_sha256=AUDIT,events=81,zero_total_p_events=int(ef.zero_total_p.sum()),positive_total_p_events=int((~ef.zero_total_p).sum()),ac_feasible_sampled_events=int(ef.ac_feasible_probe.sum()),instant_energy_and_ac_feasible_sampled_events=int(ef.instant_energy_and_ac_feasible_probe.sum()),events_at_start_floor=int((ef.soc_start_usable_each_kwh<=floor+TOL).sum()),events_without_pv=int((ef.pv_dc_each_kw<=1e-8).sum()),new_AC=solves,new_LP=0,annual_AC=0,baseline_regressions=replays,max_regression_delta=worst,probe_rows=len(pf),max_probe_cap=1140,source_core=reg["core_sources"],limitation="Finite fixed-total active-power screen, equal frozen initial SOC, instantaneous upper envelope only; no chronological schedule, no proof of infeasibility between probes, no outages.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH03A_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
    a.transport(out,names+["receipt.json"],"ARCH03A_SPLIT_DIAGNOSTIC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path);p.add_argument("--out",type=Path);p.add_argument("--self-test",action="store_true");x=p.parse_args()
    if x.self_test:selftest();print("ARCH03A 6 synthetic envelope checks PASS")
    else:check(x.b1 is not None and x.out is not None,"required arguments");run(x.b1.resolve(),x.out.resolve())
