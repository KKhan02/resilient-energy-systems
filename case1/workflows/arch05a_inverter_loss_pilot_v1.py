"""ARCH05a: WP1 S06 two-hour matched AC injection-loss pilot.
No altered DC dispatch, recovery, load shedding or outage probability model."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03a_fixed_total_split_v1 as x
from case1.workflows import arch04d_annual_causal_ac_v1 as w
a=x.a;d=x.d;check=x.check;sha=x.sha
PINS={"MST_SEVERE_C":"dca2c0d5a80dcf273ea5e833b86582455f57d8f42cd28581060ea0ccbb420774","MST_SEVERE_K":x.PIN,"MST_REFERENCE_C":"1a5b40fb3693a81585d582147ef6fc282f35aaef62ac7357b249a44ad3216cb6","MST_REFERENCE_K":"9b0926532cfd507b9aa85a1a4c52f2ebc9d7361ef67c8244bd8fb5f8250e55f8"}
DIR=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04d_2026-12-04"
APIN="367227771b8b98f6f4dd9cf6697a83f4ed82e56084c9de95d1ebb16e85f15e5e"
def gate():
    z=x.unpack(DIR/"ARCH04D_INDEPENDENT_AUDIT.zip",APIN);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/"ARCH04D_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()) and r["status"]=="ARCH04D_INDEPENDENT_LEDGER_AUDIT_PASS" and r["annual_rows"]==26280,"fixed reserve closure")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"audit member")
    q=x.unpack(x.D/"ARCH02_INDEPENDENT.zip",x.AUDIT);v=json.loads(q["receipt.json"])
    check(v==json.loads((x.D/"INDEPENDENT_QUALIFICATION.json").read_bytes()) and v["status"]=="ARCH02_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and v["annual_rows"]==70080,"architecture gate")
    for k,h in v["output_sha256"].items():check(sha(q[k])==h,"architecture audit member")
def run(b1,out):
    gate()
    base,_,_=x.parent.inputs()
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1)
    clock=profiles.index;load=profiles.sum(axis=1).to_numpy(float)
    p=base.inverter_ac_kw.to_numpy(float)
    check(len(p)==8760 and pd.DatetimeIndex(pd.to_datetime(base.timestamp_lst)).equals(clock) and np.allclose(load,base.demand_kw,atol=1e-8,rtol=0) and np.allclose(base.pv_dc_available_kw,40*.435*pv,atol=1e-8,rtol=0),"frozen sources")
    check(np.isfinite(p).all() and p.min()>=-1e-8 and p.max()<=12+1e-8,"signed P")
    p=np.maximum(p,0)
    # WP1 cells64/65: maximize two-hour lost local supply normalized by
    # peak load times duration. All matched architectures have identical P.
    scores=100*(p[:-1]+p[1:])/(2*load.max())
    start=int(np.argmax(scores));ids=[start,start+1]
    check(start<8759 and scores[start]>0,"event selection")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"selection.csv",pd.DataFrame(dict(hour_index=np.arange(8759),timestamp=clock[:-1],normalized_two_hour_local_supply_pct=scores)).to_csv(index=False).encode())
    rows=[];summary=[];checks=0;worst=0.
    for condition,pf,rf in (("REFERENCE",.98,1.),("SEVERE",.95,1.6)):
        parents={};nets={}
        for label in ("C","K"):
            opt="MST_"+condition+"_"+label
            z=x.unpack(x.D/(opt+"_ARCH02.zip"),PINS[opt]);r=json.loads(z["receipt.json"]);cfg=json.loads(z["configuration.json"])
            check(r==json.loads((x.D/(opt+"_ARCH02_RECEIPT.json")).read_bytes()) and r["configuration"]==cfg,"parent receipt")
            for k,h in r["output_sha256"].items():check(sha(z[k])==h,"parent member")
            check(cfg["option"]==opt and cfg["members"]==a.MEMBERS and cfg["placement"]==list(a.PLACEMENTS[label]) and cfg["core_sources"]==reg["core_sources"] and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["panels"],cfg["battery_modules"],cfg["battery_power_dc_kw"],cfg["inverter_kva"])==(pf,rf,5,40,8,12,12),"parent identity")
            f=w.a.b.table(z,"annual_hourly.csv")
            check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all() and pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(clock) and np.allclose(f.total_p_kw,p,atol=1e-8,rtol=0) and np.allclose(f.gross_kw,load,atol=1e-8,rtol=0),"annual input parity")
            parents[label]=f
            net,meta,second,sites,length=a.network(g,"MST",rf,a.PLACEMENTS[label]);check(abs(length-cfg["route_m"])<1e-8,"graph length")
            nets[label]=(net,meta,second,sites)
            for i in ids:
                v=a.solve(net,meta,second,sites,profiles.iloc[i],pf,float(p[i]));pr=f.iloc[i]
                d.compare_baseline(v,pr)
                for k in ("site1_voltage_pu","feeder_loss_kw","transformer_loss_kw")+ (("site2_voltage_pu",) if label=="K" else ()):
                    check(abs(v[k]-float(pr[k]))<1e-7,"baseline "+k)
                check(v["min_voltage_house"]==pr.min_voltage_house,"minimum house")
                worst=max(worst,max(abs(v[k]-float(pr[k])) for k in a.q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","site1_voltage_pu","feeder_loss_kw","transformer_loss_kw"]))
                checks+=1
        for scenario,label,available in (("C_INVERTER_LOSS","C",0),("K_H04_LOSS","K",6),("K_H28_LOSS","K",6),("K_COMMON_MODE_LOSS","K",0)):
            net,meta,second,sites=nets[label]
            group=[]
            for i in ids:
                normal=float(p[i])
                p1=normal/2 if scenario=="K_H28_LOSS" else 0.
                p2=normal/2 if scenario=="K_H04_LOSS" else 0.
                total=p1+p2
                if label=="C":v=a.solve(net,meta,second,sites,profiles.iloc[i],pf,0.)
                else:v=x.solve_split(net,meta,second,sites,profiles.iloc[i],pf,total,p1)
                pr=parents[label].iloc[i]
                check(total<=available+1e-8,"surviving rating")
                row=dict(condition=condition,scenario=scenario,architecture=label,hour_index=i,timestamp=str(clock[i]),gross_kw=float(load[i]),normal_total_p_kw=normal,total_p_kw=total,site1_p_kw=p1,site2_p_kw=p2,lost_local_p_kw=normal-total,remaining_inverter_rating_kva=available,baseline_pass=bool(pr.all_lv_pass),baseline_min_v_pu=float(pr.min_lv_voltage_pu),baseline_trafo_pct=float(pr.trafo_loading_pct),baseline_pcc_p_kw=float(pr.pcc_p_kw),baseline_loss_kw=float(pr.loss_kw),**v)
                if v["converged"]:
                    bal=v["pcc_p_kw"]-load[i]+total-v["loss_kw"]
                    check(abs(bal)<.002,"AC balance")
                    row["extra_pcc_import_kw"]=float(v["pcc_p_kw"]-pr.pcc_p_kw)
                    row["delta_loss_kw"]=float(v["loss_kw"]-pr.loss_kw)
                    check(abs(row["extra_pcc_import_kw"]-(normal-total)-row["delta_loss_kw"])<.004,"incremental balance")
                rows.append(row);group.append(row)
            u=pd.DataFrame(group);complete=bool(u.converged.all());ok=u[u.converged]
            summary.append(dict(condition=condition,scenario=scenario,architecture=label,event_hours=2,remaining_inverter_rating_kva=available,lost_local_energy_kwh=float(u.lost_local_p_kw.sum()),failed_hours=int((~u.all_lv_pass).sum()),baseline_failed_hours=int((~u.baseline_pass).sum()),new_failure_hours=int((u.baseline_pass&~u.all_lv_pass).sum()),converged_hours=int(u.converged.sum()),min_voltage_pu=float(ok.min_lv_voltage_pu.min()) if len(ok) else None,peak_trafo_pct=float(ok.trafo_loading_pct.max()) if len(ok) else None,extra_pcc_import_kwh=float(u.extra_pcc_import_kw.sum()) if complete else None,incremental_import_cost_usd=.29*float(u.extra_pcc_import_kw.sum()) if complete else None))
    check(len(rows)==16 and checks==8 and len(summary)==8,"bounded scope")
    tables={"event_ac.csv":pd.DataFrame(rows),"event_summary.csv":pd.DataFrame(summary)}
    for k,v in tables.items():a.q.write_new(out/k,v.to_csv(index=False).encode())
    cfg=dict(source_arch02_pins=PINS,source_arch04_audit_sha256=APIN,core_sources=reg["core_sources"],event_start_index=start,event_start=str(clock[start]),event_end_exclusive=str(clock[start]+pd.Timedelta(hours=2)),event_duration_h=2,normalized_score_pct=float(scores[start]),normal_local_energy_kwh=float(p[ids].sum()),grid_available=True,policy="Fixed signed surviving AC injection, no DC or post-event state replay.")
    d.json_new(out/"configuration.json",cfg)
    names=["selection.csv",*tables,"configuration.json"]
    rec=dict(status="ARCH05A_MATCHED_INVERTER_LOSS_AC_PILOT_COMPLETE",configuration=cfg,summary=summary,new_AC=24,preflight_regressions=checks,max_preflight_delta=worst,new_LP=0,limitation="Conditional full-demand steady-state AC screen with grid slack. Inverter AC injection lost only; no physical failure-mode, DC charging, post-event SOC, redispatch, ENS, actual service continuity, outage probability or protection claim.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",rec);print("ARCH05A_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.transport(out,names+["receipt.json"],"ARCH05A_INVERTER_LOSS")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args();run(args.b1.resolve(),args.out.resolve())
