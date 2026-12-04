"""Independent ARCH04a stored evidence audit, scalar replays on bounded sample."""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch04a_conditional_adequacy_v1 as a
check=a.check;sha=a.sha
D=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04a_2026-12-04"
PIN="c57b0f72a09cc6f56b152a21bf37cc265e47d9712ab9058d34c544aad0d61f5d"
TOL=1e-7
def independent_window(load,solar,i,stored):
    # Work in stored-energy withdrawals rather than DC discharge output.
    demand=ens=spill=loss=0.;full=0
    for j in range(i,i+24):
        l=float(load[j]);s=float(solar[j]);pv_ac=min(l,12.,.95*s)
        left=max(0.,l-pv_ac);head=max(0.,12.-pv_ac)
        withdrawal=min(stored,12.,left/(.95*math.sqrt(.95)),head/(.95*math.sqrt(.95)))
        charge=min(max(0.,s-pv_ac/.95),12.,max(0.,32.768-stored)/math.sqrt(.95))
        stored+=math.sqrt(.95)*charge-withdrawal
        missing=max(0.,l-pv_ac-.95*math.sqrt(.95)*withdrawal)
        demand+=l;ens+=missing;spill+=s-pv_ac/.95-charge;loss+=missing/l if l>0 else 0.;full+=missing<=TOL
        check(-TOL<=stored<=32.768+TOL,"SOC")
    return [demand,ens,stored,spill,loss,full]
def run(out):
    z=a.x.unpack(D/"ARCH04A_CONDITIONAL_ADEQUACY.zip",PIN)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((D/"ARCH04A_CONDITIONAL_ADEQUACY_RECEIPT.json").read_bytes()),"receipt parity")
    check(r["status"]=="ARCH04A_CONDITIONAL_24H_ADEQUACY_COMPLETE" and r["matched_start_hours"]==8737 and r["duration_h"]==24 and r["new_AC"]==r["new_LP"]==0,"scope")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    check(r["source_audit_sha256"]==a.PIN and r["source_prior_energy_sha256"]==a.w.CPIN and r["source_final_energy_sha256"]==a.h.PIN,"source identity")
    clock,load,solar,states=a.source()
    f=a.b.table(z,"matched_24h_events.csv");s=a.b.table(z,"summary.csv");n=8737
    check(len(f)==n and f.hour_index.tolist()==list(range(n)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp_lst)).equals(clock[:n]),"event clocks")
    demand=np.convolve(load,np.ones(24),mode="valid")
    check(np.allclose(f.demand_kwh,demand,atol=TOL,rtol=0) and np.allclose(f.no_intentional_islanding_ens_kwh,demand,atol=TOL,rtol=0) and (f.no_intentional_islanding_nens_pct==100).all(),"no-islanding baseline")
    summary=[];checks=0;worst=0.
    for i,label in enumerate(["original","first_reserve","final_reserve"]):
        start=f[label+"_start_above_floor_kwh"].to_numpy(float);ens=f[label+"_ens_kwh"].to_numpy(float);nens=f[label+"_nens_pct"].to_numpy(float);end=f[label+"_end_above_floor_kwh"].to_numpy(float);spill=f[label+"_curtailment_dc_kwh"].to_numpy(float);loss=f[label+"_performance_loss_h"].to_numpy(float);full=f[label+"_full_service_hours"].to_numpy(float)
        check(np.isfinite(np.stack([start,ens,nens,end,spill,loss,full])).all(),"finite")
        check(np.allclose(start,states[i][:n],atol=TOL,rtol=0) and end.min()>=-TOL and end.max()<=32.768+TOL and ens.min()>=-TOL and (ens<=demand+TOL).all() and spill.min()>=-TOL and loss.min()>=-TOL and loss.max()<=24+TOL and full.min()>=0 and full.max()<=24 and np.equal(full,np.floor(full)).all(),"bounds")
        check(np.allclose(nens,100*ens/demand,atol=TOL,rtol=0),"NENS")
        # Independent whole-event energy balance from net storage change and known PV
        # permits conversion losses; check served AC cannot exceed PV plus initial storage.
        pv=np.convolve(solar,np.ones(24),mode="valid")
        check((demand-ens<=.95*(pv-spill)+.95*math.sqrt(.95)*start+TOL).all(),"energy upper bound")
        row=dict(case=label,events=n,mean_ens_kwh=float(ens.mean()),p95_ens_kwh=float(np.quantile(ens,.95)),max_ens_kwh=float(ens.max()),mean_nens_pct=float(nens.mean()),p95_nens_pct=float(np.quantile(nens,.95)),max_nens_pct=float(nens.max()),events_with_ens=int((ens>TOL).sum()),full_service_events=int((ens<=TOL).sum()),mean_initial_physical_soc_pct=float(100*(.2+start.mean()/40.96)),mean_performance_loss_h=float(loss.mean()),worst_nens_start=str(clock[int(np.argmax(nens))]))
        # Tie-sensitive worst start is checked against the signed timestamp and its value.
        for key,value in row.items():
            ref=r["summary"][i][key];saved=s.iloc[i][key]
            if key=="worst_nens_start":
                j=int(clock.get_loc(pd.Timestamp(ref)));check(j<n and abs(nens[j]-row["max_nens_pct"])<TOL and str(saved)==ref,"worst timestamp")
                row[key]=ref
            elif isinstance(value,str):check(value==ref==saved,"label")
            else:check(abs(value-ref)<TOL and abs(value-float(saved))<TOL,"summary "+key)
        summary.append(row)
        ids=sorted(set([0,n-1,int(np.argmax(ens)),int(np.argmax(nens)),int(np.argmin(start)),int(np.argmax(start)),*range(0,n,137)]))
        for j in ids:
            replay=independent_window(load,solar,j,float(states[i][j]))
            expected=[demand[j],ens[j],end[j],spill[j],loss[j],full[j]]
            delta=max(abs(u-v) for u,v in zip(replay,expected));check(delta<TOL,"independent scalar replay");worst=max(worst,delta);checks+=1
    delta=f.final_reserve_ens_kwh-f.original_ens_kwh
    check(np.allclose(delta,f.final_minus_original_ens_kwh,atol=TOL,rtol=0),"paired delta")
    bound=(f.final_reserve_start_above_floor_kwh-f.original_start_above_floor_kwh).abs()*.95*math.sqrt(.95)
    check((delta.abs()<=bound+TOL).all(),"SOC difference bound")
    contrast=dict(improved=int((delta< -TOL).sum()),worsened=int((delta>TOL).sum()),unchanged=int((delta.abs()<=TOL).sum()),mean_delta_ens_kwh=float(delta.mean()),max_increase_kwh=float(delta.max()),max_reduction_kwh=float(-delta.min()))
    for k,v in contrast.items():check(abs(v-r["final_vs_original"][k])<TOL,"contrast "+k)
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.a.q.write_new(out/"qualified_summary.csv",pd.DataFrame(summary).to_csv(index=False).encode())
    rec=dict(status="ARCH04A_INDEPENDENT_STORED_EVENT_AUDIT_PASS",source_sha256=PIN,matched_rows=n,conditional_events=3*n,no_islanding_reference_events=n,independent_scalar_replays=checks,max_replay_delta=worst,summary=summary,final_vs_original=contrast,new_LP=0,new_AC=0,output_sha256={"qualified_summary.csv":sha((out/"qualified_summary.csv").read_bytes())},limitation=r["limitation"])
    a.d.json_new(out/"receipt.json",rec);print("ARCH04A_AUDIT_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.a.transport(out,["qualified_summary.csv","receipt.json"],"ARCH04A_INDEPENDENT_AUDIT")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);args=p.parse_args();run(args.out.resolve())
