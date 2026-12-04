"""ARCH04b: WP1 20/40/60% physical reserve policies, matched N12, causal hourly
dispatch and independent 24h event windows. Energy-only, no AC/LP.
Run only after archived ARCH04a independent qualification."""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch04a_conditional_adequacy_v1 as a
check=a.check;sha=a.sha
D=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04a_2026-12-04"
TOL=1e-7
LEVELS=(.20,.40,.60)
def gate(pin):
    z=a.x.unpack(D/"ARCH04A_INDEPENDENT_AUDIT.zip",pin)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((D/"ARCH04A_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()),"audit receipt")
    check(r["status"]=="ARCH04A_INDEPENDENT_STORED_EVENT_AUDIT_PASS" and r["source_sha256"]=="c57b0f72a09cc6f56b152a21bf37cc265e47d9712ab9058d34c544aad0d61f5d" and r["matched_rows"]==8737 and r["conditional_events"]==26211,"ARCH04a gate")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return r
def year(load,pv,initial,reserve):
    floor=(reserve-.2)*40.96
    soc=initial
    rows=[]
    for l,s in zip(load,pv):
        start=soc
        direct=min(s,l/a.ETA,a.INV/a.ETA)
        ch=min(max(0.,s-direct),a.PORT,max(0.,a.WINDOW-soc)/a.EB)
        withdrawal=min(max(0.,soc-floor),a.PORT,max(0.,l/a.ETA-direct)/a.EB,max(0.,a.INV/a.ETA-direct)/a.EB)
        dis=withdrawal*a.EB
        soc=start+a.EB*ch-withdrawal
        supply=a.ETA*(direct+dis)
        imp=max(0.,l-supply)
        spill=s-direct-ch
        # Same historical energy proxy; unlimited grid import is retained only
        # to isolate the policy. Exceedances are reported, not clipped or called ENS.
        proxy=math.hypot(imp,l*math.sqrt(1/.98**2-1))
        severe=math.hypot(imp,l*math.sqrt(1/.95**2-1))
        rows.append((start,soc,direct,ch,dis,supply,imp,spill,proxy,severe))
    return np.asarray(rows,float)
def cyclic(load,pv,reserve):
    initial=a.WINDOW
    for iteration in range(1,31):
        v=year(load,pv,initial,reserve)
        if abs(v[-1,1]-initial)<=TOL:return v,iteration
        initial=float(v[-1,1])
    raise RuntimeError("Cyclic warm-up failed")
def run(out,pin):
    qualified=gate(pin)
    clock,load,pv,states=a.source()
    start=np.arange(8737)
    result=pd.DataFrame(dict(hour_index=start,timestamp_lst=clock[start]))
    normal=pd.DataFrame(dict(hour_index=np.arange(8760),timestamp_lst=clock,demand_kw=load,pv_available_dc_kw=pv))
    annual=[];events=[]
    for level in LEVELS:
        label=f"R{int(round(level*100))}"
        v,iterations=cyclic(load,pv,level)
        st,en,direct,ch,dis,p,imp,spill,proxy,severe=v.T
        floor=(level-.2)*40.96
        ac=p+imp-load;dc=pv+dis-direct-dis-ch-spill
        sb=en-st-a.EB*ch+dis/a.EB
        check(np.isfinite(v).all() and max(abs(ac).max(),abs(dc).max(),abs(sb).max(),abs(en[-1]-st[0]))<TOL,"normal balance")
        check(np.max(np.abs(en[:-1]-st[1:]))<TOL,"chronology")
        check(min(st.min(),en.min())>=floor-TOL and max(st.max(),en.max())<=a.WINDOW+TOL,"reserve and physical SOC")
        check(min(direct.min(),ch.min(),dis.min(),p.min(),imp.min(),spill.min())>=-TOL and ch.max()<=a.PORT+TOL and (dis/a.EB).max()<=a.PORT+TOL and p.max()<=a.INV+TOL and not ((ch>TOL)&(dis>TOL)).any(),"limits")
        check(np.max(np.abs(p-a.ETA*(direct+dis)))<TOL,"inverter conversion")
        for key,col in zip(("start_above_floor_kwh","end_above_floor_kwh","direct_pv_dc_kw","charge_dc_kw","discharge_dc_kw","inverter_ac_kw","import_kw","curtailment_dc_kw","reference_proxy_kva","severe_proxy_kva"),v.T):normal[label+"_"+key]=col
        r=dict(case=label,physical_reserve_pct=level*100,cyclic_iterations=iterations,annual_import_kwh=float(imp.sum()),energy_only_self_sufficiency_pct=float(100*(1-imp.sum()/load.sum())),annual_curtailment_dc_kwh=float(spill.sum()),physical_window_efc=float(dis.sum()/a.EB/a.WINDOW),minimum_physical_soc_pct=float(100*(.2+en.min()/40.96)),mean_start_physical_soc_pct=float(100*(.2+st.mean()/40.96)),reference_proxy_above_4_5_hours=int((proxy>4.5+TOL).sum()),reference_proxy_above_5_hours=int((proxy>5+TOL).sum()),severe_proxy_above_5_hours=int((severe>5+TOL).sum()),max_reference_proxy_kva=float(proxy.max()),max_severe_proxy_kva=float(severe.max()),equipment_plus_energy_import_usd=3483.681537318088+.29*float(imp.sum()),max_balance=float(max(abs(ac).max(),abs(dc).max(),abs(sb).max())))
        annual.append(r)
        ev,res=a.simulate(load,pv,start,st[start]);nens=100*ev["ens"]/ev["demand"]
        for k in ("ens","end","spill","loss_hours","full_hours"):result[label+"_"+k]=ev[k]
        result[label+"_start_above_floor_kwh"]=st[start];result[label+"_nens_pct"]=nens
        events.append(dict(case=label,events=len(start),mean_ens_kwh=float(ev["ens"].mean()),p95_ens_kwh=float(np.quantile(ev["ens"],.95)),max_ens_kwh=float(ev["ens"].max()),mean_nens_pct=float(nens.mean()),p95_nens_pct=float(np.quantile(nens,.95)),full_service_events=int((ev["ens"]<=TOL).sum()),mean_performance_loss_h=float(ev["loss_hours"].mean()),mean_initial_physical_soc_pct=float(100*(.2+st[start].mean()/40.96)),max_event_balance=float(max(res))))
    result["demand_kwh"]=np.convolve(load,np.ones(24),mode="valid")
    contrasts=[]
    for row in events:
        lab=row["case"];delta=result["R20_ens"]-result[lab+"_ens"]
        cost=next(q["equipment_plus_energy_import_usd"] for q in annual if q["case"]==lab)-annual[0]["equipment_plus_energy_import_usd"]
        contrasts.append(dict(case=lab,additional_annual_energy_cost_usd=cost,mean_avoided_conditional_ens_kwh=float(delta.mean()),improved=int((delta>TOL).sum()),worsened=int((delta< -TOL).sum()),unchanged=int((abs(delta)<=TOL).sum())))
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    tables={"normal_hourly.csv":normal,"matched_24h_events.csv":result,"annual_summary.csv":pd.DataFrame(annual),"event_summary.csv":pd.DataFrame(events),"paired_tradeoff.csv":pd.DataFrame(contrasts)}
    for k,v in tables.items():a.a.q.write_new(out/k,v.to_csv(index=False,float_format="%.10f").encode())
    rec=dict(status="ARCH04B_CAUSAL_RESERVE_ENERGY_SCREEN_COMPLETE",source_independent_audit_sha256=pin,source_wp1_notebook_sha256="761090e8b938159f87ef15bb9eb759f684a8dbd6a80ed9224ff58abb5f633c2b",normal_hours=3*8760,matched_outage_starts=8737,conditional_events=3*8737,annual=annual,events=events,paired_tradeoff=contrasts,new_LP=0,new_AC=0,limitation="Causal hourly PV-first reserve policy; repeated-year cyclic initialization is a periodic benchmark, not an actual 2025 initial measurement. Grid import unlimited for energy-only reference; historical proxy exceedances explicitly reported, not ENS or AC compliance. All three are matched causal policies, distinct from signed perfect foresight. Conditional backup only; no outage probability, cost monetization or physical islanding proof.",output_sha256={k:sha((out/k).read_bytes()) for k in tables})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04B_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.a.transport(out,list(tables)+["receipt.json"],"ARCH04B_CAUSAL_RESERVE")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--audit-sha",required=True);args=p.parse_args();run(args.out.resolve(),args.audit_sha)
