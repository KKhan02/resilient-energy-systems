"""Independent ARCH05a audit and bounded matched timing sensitivity.
Same fixed injection-loss mechanism; no DC/recovery or load shedding."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch05a_inverter_loss_pilot_v1 as m
a=m.a;x=m.x;w=m.w;d=m.d;check=m.check;sha=m.sha
DIR=a.ROOT/"case1/studies/architecture_comparison/outputs/arch05a_2026-12-04"
PIN="e8ac56173675b357d98e262a2490c2094dac30063bd9a3508b2da32f5804d0ed"
CPIN="84b59384c74242b4ec778b957d906abff92502204a7a1b92b07d1724e42e9413"
TOL=1e-7
CONDS={"REFERENCE":(.98,1.),"SEVERE":(.95,1.6)}
CASES={"C_INVERTER_LOSS":("C",0),"K_H04_LOSS":("K",6),"K_H28_LOSS":("K",6),"K_COMMON_MODE_LOSS":("K",0)}
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def eq(u,v,label):check(np.allclose(u,v,atol=TOL,rtol=0),label)
def read(z,k):return w.a.b.table(z,k)
def source():
    m.gate()
    z=x.unpack(DIR/"ARCH05A_INVERTER_LOSS.zip",PIN);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/"ARCH05A_INVERTER_LOSS_RECEIPT.json").read_bytes()),"pilot receipt")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    check(r["status"]=="ARCH05A_MATCHED_INVERTER_LOSS_AC_PILOT_COMPLETE" and r["new_AC"]==24 and r["preflight_regressions"]==8 and r["max_preflight_delta"]<TOL and r["new_LP"]==0,"pilot scope")
    cfg=json.loads(z["configuration.json"]);check(cfg==r["configuration"] and cfg["source_arch02_pins"]==m.PINS and cfg["source_arch04_audit_sha256"]==m.APIN and cfg["grid_available"] and cfg["event_duration_h"]==2,"configuration")
    base,_,_=x.parent.inputs();clock=pd.DatetimeIndex(pd.to_datetime(base.timestamp_lst))
    check(clock.equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"clock")
    p=base.inverter_ac_kw.clip(lower=0).to_numpy(float);load=base.demand_kw.to_numpy(float)
    parents={};config={}
    for opt,pin in m.PINS.items():
        zz=x.unpack(x.D/(opt+"_ARCH02.zip"),pin);rr=json.loads(zz["receipt.json"]);cc=json.loads(zz["configuration.json"])
        check(rr==json.loads((x.D/(opt+"_ARCH02_RECEIPT.json")).read_bytes()) and cc==rr["configuration"] and cc["core_sources"]==cfg["core_sources"],"parent identity")
        for k,h in rr["output_sha256"].items():check(sha(zz[k])==h,"parent member")
        f=read(zz,"annual_hourly.csv")
        check(f.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(clock) and f.converged.all(),"parent coverage")
        eq(f.total_p_kw,p,"parent P");eq(f.gross_kw,load,"parent demand")
        parents[opt]=f;config[opt]=cc
    return z,r,cfg,base,clock,p,load,parents,config
def expected(s,p):
    return (p/2 if s=="K_H28_LOSS" else 0.,p/2 if s=="K_H04_LOSS" else 0.)
def verify(row,pr,s,p,load):
    p1,p2=expected(s,p);total=p1+p2
    for k,v in (("normal_total_p_kw",p),("gross_kw",load),("site1_p_kw",p1),("site2_p_kw",p2),("total_p_kw",total),("lost_local_p_kw",p-total),("remaining_inverter_rating_kva",CASES[s][1]),("baseline_min_v_pu",pr.min_lv_voltage_pu),("baseline_trafo_pct",pr.trafo_loading_pct),("baseline_pcc_p_kw",pr.pcc_p_kw),("baseline_loss_kw",pr.loss_kw),("q_kvar",0)):
        check(near(row[k],v),"field "+k)
    check(bool(row["baseline_pass"])==bool(pr.all_lv_pass) and total<=CASES[s][1]+TOL,"baseline/rating")
    if not bool(row["converged"]):
        check(not bool(row["all_lv_pass"]),"nonconvergence")
        return 0.
    flag=(row["min_lv_voltage_pu"]<.95-1e-8 or row["max_lv_voltage_pu"]>1.05+1e-8 or row["trafo_loading_pct"]>100+1e-6 or row["line_loading_pct"]>100+1e-6 or row["pcc_p_kw"]< -1e-6)
    check(flag==not_pass(row),"classification")
    bal=row["pcc_p_kw"]-load+total-row["loss_kw"]
    check(abs(bal)<.002 and near(bal,row["balance_residual_kw"],1e-8) and near(row["loss_kw"],row["feeder_loss_kw"]+row["transformer_loss_kw"],1e-8),"balance")
    check(near(row["extra_pcc_import_kw"],row["pcc_p_kw"]-pr.pcc_p_kw) and near(row["delta_loss_kw"],row["loss_kw"]-pr.loss_kw) and abs(row["extra_pcc_import_kw"]-(p-total)-row["delta_loss_kw"])<.004,"incremental balance")
    check(row["min_voltage_house"] in a.MEMBERS,"house identity")
    return abs(bal)
def not_pass(row):return not bool(row["all_lv_pass"])
def summarize(u,cond,s):
    complete=bool(u.converged.all());v=u[u.converged]
    return dict(condition=cond,scenario=s,architecture=CASES[s][0],event_hours=len(u),remaining_inverter_rating_kva=CASES[s][1],lost_local_energy_kwh=float(u.lost_local_p_kw.sum()),failed_hours=int((~u.all_lv_pass).sum()),baseline_failed_hours=int((~u.baseline_pass).sum()),new_failure_hours=int((u.baseline_pass&~u.all_lv_pass).sum()),converged_hours=int(u.converged.sum()),min_voltage_pu=float(v.min_lv_voltage_pu.min()) if len(v) else None,peak_trafo_pct=float(v.trafo_loading_pct.max()) if len(v) else None,extra_pcc_import_kwh=float(u.extra_pcc_import_kw.sum()) if complete else None,incremental_import_cost_usd=.29*float(u.extra_pcc_import_kw.sum()) if complete else None)
def compare(row,old,saved):
    for k,v in row.items():
        if isinstance(v,str):check(v==old[k]==saved[k],"summary "+k)
        else:check(near(v,old[k]) and near(v,saved[k]),"summary "+k)
def audit(out):
    z,r,cfg,base,clock,p,load,parents,config=source()
    scores=100*(p[:-1]+p[1:])/(2*load.max());i=int(np.argmax(scores))
    sel=read(z,"selection.csv");v=read(z,"event_ac.csv");s=read(z,"event_summary.csv")
    check(len(sel)==8759 and sel.hour_index.tolist()==list(range(8759)) and pd.DatetimeIndex(pd.to_datetime(sel.timestamp)).equals(clock[:-1]),"selection coverage")
    eq(sel.normalized_two_hour_local_supply_pct,scores,"selection scores")
    check(i==cfg["event_start_index"]==6523 and str(clock[i])==cfg["event_start"] and str(clock[i+1]+pd.Timedelta(hours=1))==cfg["event_end_exclusive"] and near(scores[i],cfg["normalized_score_pct"]) and near(p[i:i+2].sum(),cfg["normal_local_energy_kwh"]),"selection")
    check(len(v)==16 and not v.duplicated(["condition","scenario","hour_index"]).any() and v.converged.all() and len(s)==8,"pilot coverage")
    summary=[];bal=0.;parity=0.
    for cond in CONDS:
        for case,(lab,cap) in CASES.items():
            u=v[v.condition.eq(cond)&v.scenario.eq(case)]
            check(u.hour_index.tolist()==[i,i+1] and u.architecture.eq(lab).all(),"pilot sequence")
            for row in u.to_dict("records"):
                j=row["hour_index"];check(pd.Timestamp(row["timestamp"])==clock[j],"timestamp")
                bal=max(bal,verify(row,parents["MST_"+cond+"_"+lab].iloc[j],case,p[j],load[j]))
            t=summarize(u,cond,case);compare(t,r["summary"][len(summary)],s.iloc[len(summary)]);summary.append(t)
        # With all AC injection zero, both placements must have identical
        # physical network results; location-specific inverter voltage excluded.
        f=v[v.condition.eq(cond)&v.scenario.eq("C_INVERTER_LOSS")].reset_index(drop=True)
        q=v[v.condition.eq(cond)&v.scenario.eq("K_COMMON_MODE_LOSS")].reset_index(drop=True)
        keys=["min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw"]
        delta=float((f[keys]-q[keys]).abs().max().max());check(delta<TOL and (f.all_lv_pass==q.all_lv_pass).all() and (f.min_voltage_house==q.min_voltage_house).all(),"common-mode physical parity");parity=max(parity,delta)
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"qualified_event_summary.csv",pd.DataFrame(summary).to_csv(index=False).encode())
    rec=dict(status="ARCH05A_INDEPENDENT_STORED_AUDIT_PASS",source_sha256=PIN,selection_rows=8759,event_rows=16,max_balance_residual_kw=bal,max_full_loss_placement_delta=parity,summary=summary,new_AC=0,new_LP=0,output_sha256={"qualified_event_summary.csv":sha((out/"qualified_event_summary.csv").read_bytes())})
    d.json_new(out/"receipt.json",rec);print("ARCH05A_AUDIT_RECEIPT "+json.dumps(rec),flush=True);a.transport(out,["qualified_event_summary.csv","receipt.json"],"ARCH05A_INDEPENDENT_AUDIT")
    return cfg,base,clock,p,load,parents,config,v,rec
def screen(b1,out,cfg,base,clock,p,load,parents,config,pilot,ar):
    # Reuse independently qualified ARCH04c stress-hour population, not
    # a probability sample. Treat each valid hour as start of a 2h event.
    sz,sr=w.source("ARCH04C_TARGETED_AC",w.PIN)
    zd=x.unpack(m.DIR/"ARCH04C_INDEPENDENT_AUDIT.zip",CPIN);rr=json.loads(zd["receipt.json"])
    check(rr==json.loads((m.DIR/"ARCH04C_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()) and rr["status"]=="ARCH04C_INDEPENDENT_STORED_AC_AUDIT_PASS" and rr["source_sha256"]==w.PIN and rr["matched_hours"]==127,"stress gate")
    for k,h in rr["output_sha256"].items():check(sha(zd[k])==h,"stress member")
    sel=read(sz,"selection.csv");check(len(sel)==127 and sel.hour_index.is_unique,"stress selection")
    starts=sorted({int(j) for j in sel.hour_index if 0<=j<8759}|{cfg["event_start_index"]})
    ids=sorted({j for i in starts for j in (i,i+1)})
    check(len(starts)<=128 and len(ids)<=256,"bounded set")
    g,profiles,pv,old,points,annual,parent,reg=a.source(b1)
    check(profiles.index.equals(clock) and reg["core_sources"]==cfg["core_sources"],"graph source");eq(profiles.sum(axis=1),load,"load");eq(40*.435*pv,base.pv_dc_available_kw,"PV")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    rows=[];counts={"NEW":0,"PILOT":0,"ZERO_P_PARENT":0};regress=0;worst=0.
    fields=list(pilot.columns)
    for cond,(pf,rf) in CONDS.items():
        nets={}
        for lab in ("C","K"):
            opt="MST_"+cond+"_"+lab
            net,meta,second,sites,length=a.network(g,"MST",rf,a.PLACEMENTS[lab]);check(near(length,config[opt]["route_m"],1e-8),"route")
            nets[lab]=(net,meta,second,sites)
            for i in (cfg["event_start_index"],cfg["event_start_index"]+1):
                v=a.solve(net,meta,second,sites,profiles.iloc[i],pf,float(p[i]));pr=parents[opt].iloc[i];d.compare_baseline(v,pr)
                for k in ("site1_voltage_pu","feeder_loss_kw","transformer_loss_kw")+(("site2_voltage_pu",) if lab=="K" else ()):
                    check(near(v[k],pr[k]),"preflight")
                check(v["min_voltage_house"]==pr.min_voltage_house,"preflight house")
                worst=max(worst,max(abs(v[k]-float(pr[k])) for k in a.q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","site1_voltage_pu","feeder_loss_kw","transformer_loss_kw"]));regress+=1
        for case,(lab,cap) in CASES.items():
            opt="MST_"+cond+"_"+lab;net,meta,second,sites=nets[lab]
            for i in ids:
                pr=parents[opt].iloc[i];normal=float(p[i]);p1,p2=expected(case,normal);total=p1+p2
                hit=pilot[pilot.condition.eq(cond)&pilot.scenario.eq(case)&pilot.hour_index.eq(i)]
                if len(hit)==1:
                    row=hit.iloc[0].to_dict();src="PILOT"
                else:
                    if normal<=1e-9:
                        # Reuse same architecture, same hour, same injection
                        # within the already qualified AC reuse tolerance.
                        v={k:pr[k] for k in fields if k in pr.index and k not in ("condition","scenario","architecture","hour_index","timestamp","gross_kw","normal_total_p_kw","total_p_kw","site1_p_kw","site2_p_kw","lost_local_p_kw","remaining_inverter_rating_kva","baseline_pass","baseline_min_v_pu","baseline_trafo_pct","baseline_pcc_p_kw","baseline_loss_kw","extra_pcc_import_kw","delta_loss_kw")}
                        src="ZERO_P_PARENT"
                    else:
                        v=a.solve(net,meta,second,sites,profiles.iloc[i],pf,0.) if lab=="C" else x.solve_split(net,meta,second,sites,profiles.iloc[i],pf,total,p1)
                        src="NEW"
                    row=dict(condition=cond,scenario=case,architecture=lab,hour_index=i,timestamp=str(clock[i]),gross_kw=float(load[i]),normal_total_p_kw=normal,total_p_kw=total,site1_p_kw=p1,site2_p_kw=p2,lost_local_p_kw=normal-total,remaining_inverter_rating_kva=cap,baseline_pass=bool(pr.all_lv_pass),baseline_min_v_pu=float(pr.min_lv_voltage_pu),baseline_trafo_pct=float(pr.trafo_loading_pct),baseline_pcc_p_kw=float(pr.pcc_p_kw),baseline_loss_kw=float(pr.loss_kw),**v)
                    if v["converged"]:
                        row["extra_pcc_import_kw"]=float(v["pcc_p_kw"]-pr.pcc_p_kw);row["delta_loss_kw"]=float(v["loss_kw"]-pr.loss_kw)
                verify(row,pr,case,normal,load[i]);row["source"]=src;counts[src]+=1;rows.append(row)
    v=pd.DataFrame(rows);check(len(v)==8*len(ids) and regress==8,"coverage")
    events=[];summary=[]
    for cond in CONDS:
        for case in CASES:
            u=v[v.condition.eq(cond)&v.scenario.eq(case)].set_index("hour_index")
            group=[]
            for i in starts:
                t=summarize(u.loc[[i,i+1]],cond,case)
                t.update(start_index=i,timestamp=str(clock[i]),normal_local_energy_kwh=float(p[i:i+2].sum()))
                group.append(t);events.append(t)
            q=pd.DataFrame(group)
            summary.append(dict(condition=cond,scenario=case,windows=len(q),windows_with_failure=int((q.failed_hours>0).sum()),windows_with_new_failure=int((q.new_failure_hours>0).sum()),windows_with_nonconvergence=int((q.converged_hours<2).sum()),min_voltage_pu=float(q.min_voltage_pu.min()) if q.min_voltage_pu.notna().any() else None,peak_trafo_pct=float(q.peak_trafo_pct.max()) if q.peak_trafo_pct.notna().any() else None,mean_lost_local_energy_kwh=float(q.lost_local_energy_kwh.mean()),mean_extra_pcc_import_kwh=float(q.extra_pcc_import_kwh.mean()) if q.extra_pcc_import_kwh.notna().any() else None))
    ev=pd.DataFrame(events);contrasts=[]
    for cond in CONDS:
        u=ev[ev.condition.eq(cond)].pivot(index="start_index",columns="scenario",values="failed_hours")
        one=u.K_H04_LOSS>0;two=u.K_H28_LOSS>0
        contrasts.append(dict(condition=cond,h04_loss_only_failed=int((one&~two).sum()),h28_loss_only_failed=int((~one&two).sum()),both_single_loss_failed=int((one&two).sum()),both_single_loss_passed=int((~one&~two).sum())))
    tables={"selected_starts.csv":pd.DataFrame(dict(start_index=starts,timestamp=clock[starts])),"unique_hourly_ac.csv":v,"matched_event_windows.csv":ev,"summary.csv":pd.DataFrame(summary),"site_loss_contrasts.csv":pd.DataFrame(contrasts)}
    for k,t in tables.items():a.q.write_new(out/k,t.to_csv(index=False).encode())
    rec=dict(status="ARCH05B_MATCHED_TIMING_SENSITIVITY_COMPLETE",source_pilot_sha256=PIN,source_stress_sha256=w.PIN,source_stress_audit_sha256=CPIN,audit_output_sha256=ar["output_sha256"],core_sources=reg["core_sources"],matched_starts=len(starts),unique_hours=len(ids),event_windows=8*len(starts),hourly_records=len(v),source_counts=counts,new_AC=counts["NEW"]+regress,preflight_regressions=regress,max_preflight_delta=worst,new_LP=0,summary=summary,site_loss_contrasts=contrasts,limitation="Selected stress windows, overlapping starts, no annual failure frequency or independent event probability; fixed surviving signed injection, no DC or chronological recovery, no actual ENS or protection proof.",output_sha256={k:sha((out/k).read_bytes()) for k in tables})
    d.json_new(out/"receipt.json",rec);print("ARCH05B_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.transport(out,list(tables)+["receipt.json"],"ARCH05B_TIMING_SENSITIVITY")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    state=audit(args.audit_out.resolve());screen(args.b1.resolve(),args.out.resolve(),*state)
