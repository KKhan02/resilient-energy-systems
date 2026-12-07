"""ARCH04a: paired conditional 24-hour outage adequacy from authenticated normal SOC.
Same aggregate hardware, same event clocks and causal event dispatch; no precharging,
no new annual dispatch policy, no LP/AC or actual islanding claim.
"""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03f_final_annual_ac_v1 as h
w=h.w;b=h.b;x=h.x;a=h.a;d=h.d;ROOT=h.ROOT;check=h.check;sha=h.sha
DIR=ROOT/"case1/studies/architecture_comparison/outputs/arch03f_2026-12-04"
PIN="476f10df8e0623e183bcba1433290102ab596f781ae4bc8c7841ac7846a29a64"
ETA=.95; EB=math.sqrt(.95); WINDOW=8*4.096; FLOOR=8*(4.325-4.096)
PORT=12.; INV=12.; DURATION=24; TOL=1e-7
def source():
    z=x.unpack(DIR/"ARCH03F_INDEPENDENT_AUDIT.zip",PIN)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/"ARCH03F_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()) and r["status"]=="ARCH03F_INDEPENDENT_STORED_AC_AUDIT_PASS" and r["annual_rows"]==8760,"qualified final AC")
    for k,v in r["output_sha256"].items():check(sha(z[k])==v,"audit member "+k)
    base,_,_=x.parent.inputs()
    p,pr=w.source("ARCH03C_CHRONOLOGICAL",w.CPIN)
    f,fr=h.source("ARCH03E_BOUNDED_FOLLOWUP",h.PIN)
    check(pr["status"]=="ARCH03C_EQUAL_EXACT_TARGET_LP_OPTIMAL" and fr["status"]=="ARCH03E_EXACT_TARGET_LP_OPTIMAL","source LP status")
    frames=[base,b.table(p,"energy_hourly.csv"),b.table(f,"energy_hourly.csv")]
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    load=base.demand_kw.to_numpy(float);solar=base.pv_dc_available_kw.to_numpy(float)
    check(np.isfinite(load).all() and np.isfinite(solar).all() and min(load.min(),solar.min())>=-TOL,"input bounds")
    states=[]
    for frame in frames:
        check(len(frame)==8760 and pd.DatetimeIndex(pd.to_datetime(frame.timestamp_lst)).equals(clock),"clock")
        check(np.allclose(frame.demand_kw,load,rtol=0,atol=TOL) and np.allclose(frame.pv_dc_available_kw,solar,rtol=0,atol=TOL),"matched inputs")
        soc=frame.battery_soc_usable_kwh.to_numpy(float)
        ch=frame.battery_charge_dc_kw.to_numpy(float);dis=frame.battery_discharge_dc_kw.to_numpy(float)
        check(np.isfinite(soc).all() and soc.min()>=FLOOR-TOL and soc.max()<=FLOOR+WINDOW+TOL,"signed SOC")
        check(np.max(np.abs(soc-np.roll(soc,1)-EB*ch+dis/EB))<1e-6 and ch.max()<=PORT+TOL and (dis/EB).max()<=PORT+TOL,"signed SOC/port balance")
        states.append(np.clip(np.roll(soc,1)-FLOOR,0,WINDOW))
    return clock,load,solar,states
def simulate(load,solar,start,initial):
    energy=initial.copy();n=len(start)
    demand=np.zeros(n);ens=np.zeros(n);spill=np.zeros(n);loss_hours=np.zeros(n);full_hours=np.zeros(n,int)
    worst=np.zeros(3)
    for k in range(DURATION):
        ld=load[start+k];pv=solar[start+k];before=energy.copy()
        direct=np.minimum(np.minimum(pv,ld/ETA),INV/ETA)
        ch=np.minimum.reduce([np.maximum(0,pv-direct),np.full(n,PORT),np.maximum(0,WINDOW-energy)/EB])
        dis=np.minimum.reduce([np.maximum(0,ld/ETA-direct),np.full(n,PORT*EB),np.maximum(0,energy)*EB,np.maximum(0,INV/ETA-direct)])
        energy=energy+EB*ch-dis/EB
        local=ETA*(direct+dis);missing=np.maximum(0,ld-local);curt=pv-direct-ch
        residual=[np.max(np.abs(local+missing-ld)),np.max(np.abs(pv+dis-ch-local/ETA-curt)),np.max(np.abs(energy-before-EB*ch+dis/EB))]
        worst=np.maximum(worst,residual)
        check(energy.min()>=-TOL and energy.max()<=WINDOW+TOL and ch.min()>=-TOL and dis.min()>=-TOL and ch.max()<=PORT+TOL and (dis/EB).max()<=PORT+TOL and local.max()<=INV+TOL and curt.min()>=-TOL and not ((ch>TOL)&(dis>TOL)).any(),"hourly physics")
        demand+=ld;ens+=missing;spill+=curt;loss_hours+=np.divide(missing,ld,out=np.zeros(n),where=ld>0);full_hours+=missing<=TOL
    check(max(worst)<TOL and (ens<=demand+TOL).all() and demand.min()>0,"event balances")
    return dict(demand=demand,ens=ens,spill=spill,end=energy,loss_hours=loss_hours,full_hours=full_hours),worst
def scalar(load,solar,start,energy):
    ld_total=ens=spill=loss=0.;full=0
    for i in range(start,start+DURATION):
        ld=float(load[i]);pv=float(solar[i]);need=min(ld,INV)/ETA
        if pv>=need:
            direct=need;ch=min(pv-need,PORT,max(0,WINDOW-energy)/EB);dis=0.
        else:
            direct=pv;ch=0.;dis=EB*min((need-direct)/EB,PORT,max(0,energy))
        energy+=EB*ch-dis/EB
        missing=max(0,ld-ETA*(direct+dis));ld_total+=ld;ens+=missing;spill+=pv-direct-ch
        loss+=missing/ld if ld else 0.;full+=missing<=TOL
    return dict(demand=ld_total,ens=ens,spill=spill,end=energy,loss_hours=loss,full_hours=full)
def run(out):
    clock,load,solar,states=source()
    start=np.arange(8760-DURATION+1);n=len(start)
    check(n==8737,"event count")
    result=pd.DataFrame(dict(hour_index=start,timestamp_lst=clock[start]))
    summary=[];checks=0;worst=0.;max_scalar=0.;outputs={}
    labels=["original","first_reserve","final_reserve"]
    for label,initial in zip(labels,states):
        v,res=simulate(load,solar,start,initial[start]);worst=max(worst,float(max(res)))
        # Every event is independent, not a series of consecutive outages.
        for i in sorted(set([0,n-1,2252,2900,int(np.argmax(v["ens"])),int(np.argmin(initial[start])),int(np.argmax(initial[start])),*range(0,n,1000)])):
            s=scalar(load,solar,i,float(initial[i]))
            for k,val in s.items():
                delta=abs(val-float(v[k][i]));check(delta<TOL,"scalar/vector parity "+k);max_scalar=max(max_scalar,delta)
            checks+=1
        nens=100*v["ens"]/v["demand"]
        result[label+"_start_above_floor_kwh"]=initial[start]
        result[label+"_ens_kwh"]=v["ens"]
        result[label+"_nens_pct"]=nens
        result[label+"_end_above_floor_kwh"]=v["end"]
        result[label+"_curtailment_dc_kwh"]=v["spill"]
        result[label+"_performance_loss_h"]=v["loss_hours"]
        result[label+"_full_service_hours"]=v["full_hours"]
        outputs[label]=v
        worst_i=int(np.argmax(nens))
        summary.append(dict(case=label,events=n,mean_ens_kwh=float(v["ens"].mean()),p95_ens_kwh=float(np.quantile(v["ens"],.95)),max_ens_kwh=float(v["ens"].max()),mean_nens_pct=float(nens.mean()),p95_nens_pct=float(np.quantile(nens,.95)),max_nens_pct=float(nens.max()),events_with_ens=int((v["ens"]>TOL).sum()),full_service_events=int((v["ens"]<=TOL).sum()),mean_initial_physical_soc_pct=float(100*(.2+initial[start].mean()/(8*5.12))),mean_performance_loss_h=float(v["loss_hours"].mean()),worst_nens_start=str(clock[worst_i])))
    result["demand_kwh"]=outputs["original"]["demand"]
    result["no_intentional_islanding_ens_kwh"]=result.demand_kwh
    result["no_intentional_islanding_nens_pct"]=100.
    delta=outputs["final_reserve"]["ens"]-outputs["original"]["ens"]
    result["final_minus_original_ens_kwh"]=delta
    check((np.abs(delta)<=np.abs(states[2][start]-states[0][start])*ETA*EB+TOL).all(),"initial reserve energy bound")
    contrast=dict(improved=int((delta< -TOL).sum()),worsened=int((delta>TOL).sum()),unchanged=int((np.abs(delta)<=TOL).sum()),mean_delta_ens_kwh=float(delta.mean()),max_increase_kwh=float(delta.max()),max_reduction_kwh=float(-delta.min()))
    check(sum(contrast[k] for k in ("improved","worsened","unchanged"))==n,"matched contrasts")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"matched_24h_events.csv",result.to_csv(index=False,float_format="%.10f").encode())
    a.q.write_new(out/"summary.csv",pd.DataFrame(summary).to_csv(index=False).encode())
    names=["matched_24h_events.csv","summary.csv"]
    r=dict(status="ARCH04A_CONDITIONAL_24H_ADEQUACY_COMPLETE",duration_h=24,matched_start_hours=n,conditional_backup_events=3*n,no_islanding_reference_events=n,source_audit_sha256=PIN,source_prior_energy_sha256=w.CPIN,source_final_energy_sha256=h.PIN,storage_window_kwh=WINDOW,store_floor_kwh=FLOOR,battery_input_port_kw=PORT,battery_dc_output_cap_kw=PORT*EB,inverter_ac_kw=INV,scalar_vector_checks=checks,max_scalar_delta=max_scalar,max_hourly_balance=worst,summary=summary,final_vs_original=contrast,new_LP=0,new_AC=0,limitation="Conditional common AC pool, identical resource, equal local bank split and unity-PF inverter energy boundary; no intentional islanding verified. Lossless aggregate energy only, no AC island voltage/current/protection/black start. Signed normal SOC perfect foresight, not a causal preparedness policy. Event-only equally weighted starts, not expected annual ENS, outage probabilities or restoration metrics.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH04A_RECEIPT "+json.dumps(r,allow_nan=False),flush=True);a.transport(out,names+["receipt.json"],"ARCH04A_CONDITIONAL_ADEQUACY")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);args=p.parse_args();run(args.out.resolve())
