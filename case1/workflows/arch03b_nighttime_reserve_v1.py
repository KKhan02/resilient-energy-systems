"""Independent ARCH03a stored audit followed by bounded nighttime reserve-power diagnostic.
No LP, no annual AC replay, no changed hardware or operating policy.
"""
import argparse,io,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch03a_fixed_total_split_v1 as x
a=x.a; d=x.d; ROOT=x.ROOT; check=x.check; sha=x.sha
PIN="791067bb76b6a4ce929427999272c415c6b49b3e506e24b7b7b6385621d2bb83"
D=ROOT/"case1/studies/architecture_comparison/outputs/arch03a_2026-12-04"
ETA=.95*math.sqrt(.95)
FLOOR=4*(4.325-.8*5.12)
WINDOW=4*.8*5.12
TOL=1e-7
def table(z,k):return pd.read_csv(io.BytesIO(z[k]))
def near(a,b,tol=TOL):return abs(float(a)-float(b))<=tol
def flag(v):
    check(str(v).lower() in ("true","false"),"boolean value")
    return str(v).lower()=="true"
def classification(r):
    if not flag(r.converged):return False
    check(abs(r.balance_residual_kw)<.002,"power balance")
    check(abs(r.loss_kw-r.feeder_loss_kw-r.transformer_loss_kw)<1e-8,"loss balance")
    return bool(r.min_lv_voltage_pu>=.95-1e-8 and r.max_lv_voltage_pu<=1.05+1e-8 and r.trafo_loading_pct<=100+1e-6 and r.line_loading_pct<=100+1e-6 and r.pcc_p_kw>=-1e-6)
def audit(out):
    z=x.unpack(D/"ARCH03A_SPLIT_DIAGNOSTIC.zip",PIN)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((D/"RUNNER_RECEIPT.json").read_bytes()) and r["status"]=="ARCH03A_FIXED_TOTAL_SPLIT_DIAGNOSTIC_COMPLETE","receipt")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    pre=json.loads(z["preflight.json"]); e=table(z,"failure_events.csv");p=table(z,"split_probes.csv");reg=table(z,"baseline_regressions.csv")
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);f=table(fz,"annual_hourly.csv")
    az=x.unpack(x.D/"ARCH02_INDEPENDENT.zip",x.AUDIT);ar=json.loads(az["receipt.json"])
    check(ar["status"]=="ARCH02_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and ar["annual_rows"]==70080,"parent audit")
    for k,h in ar["output_sha256"].items():check(sha(az[k])==h,"parent audit member")
    t,_,_=x.parent.inputs()
    check(len(t)==len(f)==8760 and f.hour_index.tolist()==list(range(8760)),"chronology")
    ids=f.loc[~f.all_lv_pass,"hour_index"].tolist()
    check(len(ids)==len(e)==81 and e.hour_index.tolist()==ids and e.hour_index.is_unique and len(p)==397,"event coverage")
    matched=table(az,"matched_failure_events.csv")
    check(sorted(matched.loc[matched.option.eq("MST_SEVERE_K")&matched.alternative_failed,"hour_index"].tolist())==ids,"matched events")
    check(len(reg)==37 and reg.max_metric_delta.max()<TOL and pre["status"]=="ARCH03A_BASELINE_REGRESSION_PASS" and len(pre["hours"])==6 and len(p)+len(pre["hours"])==r["new_AC"]==403,"replay accounting")
    check(sorted(reg.loc[reg.phase.eq("preflight"),"hour_index"].tolist())==pre["hours"],"preflight identities")
    check(not p.duplicated(["hour_index","site1_p_kw"]).any() and set(p.hour_index)<=set(ids),"probe identity")
    counts=dict(events=81,zero_total_p_events=0,positive_total_p_events=0,ac_feasible_sampled_events=0,instant_energy_and_ac_feasible_sampled_events=0,events_at_start_floor=0,events_without_pv=0)
    rows=[]
    for er in e.itertuples(index=False):
        i=int(er.hour_index);base=f.iloc[i];energy=t.iloc[i];p0=max(0.,float(base.total_p_kw))
        check(pd.Timestamp(er.timestamp)==pd.Timestamp(base.timestamp)==pd.Timestamp(energy.timestamp_lst),"event clock")
        pv=float(energy.pv_dc_available_kw)/2;soc=float(t.battery_soc_usable_kwh.iloc[(i-1)%8760])/2;end=float(energy.battery_soc_usable_kwh)/2
        cap=min(6.,.95*(max(0.,pv)+math.sqrt(.95)*min(6.,max(0.,soc-FLOOR))))
        for k,v in [("baseline_p_kw",p0),("baseline_vmin_pu",base.min_lv_voltage_pu),("baseline_trafo_pct",base.trafo_loading_pct),("pv_dc_each_kw",pv),("soc_start_usable_each_kwh",soc),("soc_end_usable_each_kwh",end),("physical_floor_usable_each_kwh",FLOOR),("instant_cap_each_kw",cap),("split_lo_kw",max(0.,p0-6)),("split_hi_kw",min(6.,p0)),("energy_split_lo_kw",max(0.,p0-cap)),("energy_split_hi_kw",min(cap,p0))]:
            check(near(getattr(er,k),v),"event source "+k)
        check(er.baseline_min_house==base.min_voltage_house,"min house")
        counts["events_at_start_floor"]+=soc<=FLOOR+TOL;counts["events_without_pv"]+=pv<=1e-8
        sub=p[p.hour_index.eq(i)];zero=p0<=1e-8
        check(flag(er.zero_total_p)==zero and len(sub)==er.probes,"event coverage")
        counts["zero_total_p_events"]+=zero;counts["positive_total_p_events"]+=not zero
        acpass=0;epass=0;ok=0;vs=[];es=[];mid=0
        for pr in sub.itertuples(index=False):
            check(pd.Timestamp(pr.timestamp)==pd.Timestamp(base.timestamp) and near(pr.total_p_kw,p0) and near(pr.site1_p_kw+pr.site2_p_kw,p0),"probe clock/P")
            check(-TOL<=pr.site1_p_kw<=6+TOL and -TOL<=pr.site2_p_kw<=6+TOL,"port")
            inst=pr.site1_p_kw<=cap+TOL and pr.site2_p_kw<=cap+TOL
            check(flag(pr.instant_energy_envelope)==inst,"energy envelope")
            passed=classification(pr);check(passed==flag(pr.all_lv_pass),"AC classification")
            if near(pr.site1_p_kw,p0/2,1e-12):
                mid+=1
                check(flag(pr.converged) and not passed,"midpoint")
                for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","site1_voltage_pu","site2_voltage_pu","feeder_loss_kw","transformer_loss_kw"):
                    check(near(getattr(pr,k),base[k]),"midpoint "+k)
            if flag(pr.converged):
                ok+=1;vs.append(pr.min_lv_voltage_pu)
                check(near(pr.pcc_p_kw-base.gross_kw+p0-pr.loss_kw,pr.balance_residual_kw,1e-8),"recomputed balance")
                if inst:es.append(pr.min_lv_voltage_pu)
            acpass+=passed;epass+=passed and inst
        check(mid==(0 if zero else 1) and ok==er.converged_probes,"probe counts")
        check(bool(acpass)==flag(er.ac_feasible_probe) and bool(epass)==flag(er.instant_energy_and_ac_feasible_probe),"summary classification")
        check(near(er.best_vmin_pu,max(vs) if vs else base.min_lv_voltage_pu) and near(er.best_instant_energy_vmin_pu,max(es) if es else base.min_lv_voltage_pu),"summary voltage")
        counts["ac_feasible_sampled_events"]+=bool(acpass);counts["instant_energy_and_ac_feasible_sampled_events"]+=bool(epass)
        rows.append(dict(hour_index=i,timestamp=er.timestamp,baseline_p_kw=p0,zero_p=zero,start_above_floor_each_kwh=max(0.,soc-FLOOR),pv_each_kw=pv,ac_feasible_probes=acpass,instant_feasible_probes=epass))
    for k,v in counts.items():check(v==r[k],"receipt count "+k)
    check(counts["events_without_pv"]==81 and counts["instant_energy_and_ac_feasible_sampled_events"]==0 and counts["zero_total_p_events"]==50,"decision gate")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"audited_events.csv",pd.DataFrame(rows).to_csv(index=False).encode())
    result=dict(status="ARCH03A_INDEPENDENT_STORED_AUDIT_PASS",source_sha256=PIN,**counts,probe_rows=len(p),regression_rows=len(reg),new_AC=0,new_LP=0,output_sha256={"audited_events.csv":sha((out/"audited_events.csv").read_bytes())})
    d.json_new(out/"receipt.json",result);print("ARCH03A_AUDIT_RECEIPT "+json.dumps(result),flush=True)
    a.transport(out,["audited_events.csv","receipt.json"],"ARCH03A_INDEPENDENT_AUDIT")
    return e,f,t
def diagnostic(b1,out,e,f,t):
    g,profiles,pv,old,points,annual,archive,reg=a.source(b1)
    check(pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(profiles.index) and pd.DatetimeIndex(pd.to_datetime(t.timestamp_lst)).equals(profiles.index),"profile clock")
    check(np.allclose(f.gross_kw,profiles.sum(axis=1),rtol=0,atol=TOL),"gross parity")
    energy=a.EnergyModel(ROOT)
    check(near(energy.model.ETA_INV,.95) and near(energy.model.ETA_BAT,math.sqrt(.95)) and near(energy.fixed_module.physical_soc_floor_usable_kwh(4,.2),FLOOR),"hardware convention")
    net,meta,second,sites,length=a.network(g,"MST",1.6,a.PLACEMENTS["K"])
    check(second is not None,"two sites")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    cap=min(6.,6.*ETA,WINDOW*ETA)
    # No PV at all targets. Cap per site honors DC discharge-port convention.
    # Gross upper bound conservatively avoids relying on network losses for export headroom.
    rows=[];events=[];reg_rows=[];solves=0
    for er in e.itertuples(index=False):
        i=int(er.hour_index);base=f.iloc[i];p0=float(er.baseline_p_kw);gross=float(base.gross_kw)
        check(er.pv_dc_each_kw<=1e-8 and p0<=min(gross,2*cap)+TOL,"nighttime bound")
        b=x.solve_split(net,meta,second,sites,profiles.iloc[i],.95,p0,p0/2);solves+=1
        delta=x.regression(b,base);reg_rows.append(dict(hour_index=i,max_metric_delta=delta))
        upper=min(gross,2*cap);upper=max(upper,p0)
        candidates=[]
        for total in np.linspace(p0,upper,9):
            total=float(total);lo=max(0.,total-cap);hi=min(cap,total)
            for p1 in np.linspace(lo,hi,5):
                p1=float(p1)
                if abs(p1-total/2)<1e-12:p1=total/2
                if all(abs(total-u)>1e-12 or abs(p1-v)>1e-12 for u,v in candidates):candidates.append((total,p1))
        check(len(candidates)<=45,"bounded grid")
        local=[]
        available=max(0.,float(er.soc_start_usable_each_kwh)-FLOOR)
        for total,p1 in candidates:
            p2=total-p1
            same=abs(total-p0)<=1e-12 and abs(p1-p0/2)<=1e-12
            if same:z=b
            else:z=x.solve_split(net,meta,second,sites,profiles.iloc[i],.95,total,p1);solves+=1
            req1=p1/ETA;req2=p2/ETA
            check(max(req1,req2)<=min(6.,WINDOW)+TOL,"nighttime DC port and energy")
            extra=max(0.,req1-available)+max(0.,req2-available)
            local.append(dict(hour_index=i,timestamp=er.timestamp,total_p_kw=total,site1_p_kw=p1,site2_p_kw=p2,equal_split=abs(p1-p2)<=1e-12,required_above_floor_site1_kwh=req1,required_above_floor_site2_kwh=req2,extra_start_energy_kwh=extra,within_frozen_start=extra<=TOL,**z))
        rows.extend(local)
        feasible=[z for z in local if z["all_lv_pass"]]
        equal=[z for z in feasible if z["equal_split"]]
        choose=lambda q:min(q,key=lambda z:(z["total_p_kw"],z["extra_start_energy_kwh"],z["loss_kw"])) if q else None
        best=choose(feasible);eq=choose(equal)
        row=dict(hour_index=i,timestamp=er.timestamp,baseline_p_kw=p0,available_each_above_floor_kwh=available,upper_tested_total_kw=upper,probes=len(local),converged_probes=sum(z["converged"] for z in local),any_feasible=bool(best),equal_feasible=bool(eq),frozen_start_feasible=any(z["within_frozen_start"] for z in feasible))
        for prefix,item in (("independent",best),("equal",eq)):
            for k in ("total_p_kw","site1_p_kw","site2_p_kw","extra_start_energy_kwh","required_above_floor_site1_kwh","required_above_floor_site2_kwh","min_lv_voltage_pu","trafo_loading_pct"):
                row[prefix+"_"+k]=item[k] if item else None
        events.append(row)
    ef=pd.DataFrame(events);pf=pd.DataFrame(rows)
    check(len(ef)==81 and len(reg_rows)==81 and len(pf)<=3645 and solves<=3726,"coverage")
    check(not pf.duplicated(["hour_index","total_p_kw","site1_p_kw"]).any(),"unique probe")
    check((ef.equal_feasible<=ef.any_feasible).all(),"equal subset")
    a.q.write_new(out/"reserve_probes.csv",pf.to_csv(index=False).encode())
    a.q.write_new(out/"reserve_requirements.csv",ef.to_csv(index=False).encode())
    a.q.write_new(out/"baseline_regressions.csv",pd.DataFrame(reg_rows).to_csv(index=False).encode())
    names=["reserve_probes.csv","reserve_requirements.csv","baseline_regressions.csv"]
    r=dict(status="ARCH03B_NIGHTTIME_RESERVE_DIAGNOSTIC_COMPLETE",source_arch03a_sha256=PIN,events=81,any_sampled_feasible=int(ef.any_feasible.sum()),equal_sampled_feasible=int(ef.equal_feasible.sum()),frozen_start_sampled_feasible=int(ef.frozen_start_feasible.sum()),independent_only_sampled_feasible=int((ef.any_feasible&~ef.equal_feasible).sum()),site_cap_kw=cap,physical_window_each_kwh=WINDOW,baseline_regressions=81,max_regression_delta=max(x["max_metric_delta"] for x in reg_rows),new_AC=solves,probe_rows=len(pf),new_LP=0,annual_AC=0,limit="Finite grid, no chronological reserve schedule, no proof of continuous optimality/infeasibility. Extra starting energy is a per-event requirement, not additive annual storage size or energy.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",r);print("ARCH03B_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
    a.transport(out,names+["receipt.json"],"ARCH03B_RESERVE_DIAGNOSTIC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    e,f,t=audit(args.audit_out.resolve())
    diagnostic(args.b1.resolve(),args.out.resolve(),e,f,t)
