"""ARCH04d: audit matched stress screen, then complete annual causal comparison
by reusing authenticated same-hour/same-injection AC results (1e-9 kW).
Preserve unique new solves and a reconstruction ledger, not duplicate annual tables."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch04c_causal_ac_screen_v1 as c
from case1.workflows.arch03f_final_annual_ac_v1 import metrics
a=c.a;arch=c.arch;x=c.x;check=c.check;sha=c.sha
DIR=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04c_2026-12-04"
PIN="f6611076acbe32b6b9d47d5b6bb4c9f331bbb32cc1d0b3f82d016c6e7adc865c"
APIN="19a534c6c0e263d79e74175d43b7f6293d869d102c8cd35b0245a8186090026a"
PTOL=1e-9;TOL=1e-7
FIELDS=["min_lv_voltage_pu","max_lv_voltage_pu","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu"]
def source(kind,pin):
    z=x.unpack(DIR/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def flags(v):
    u=v.converged
    return pd.DataFrame(dict(under_voltage=u&(v.min_lv_voltage_pu<.95-1e-8),over_voltage=u&(v.max_lv_voltage_pu>1.05+1e-8),trafo_overload=u&(v.trafo_loading_pct>100+1e-6),line_overload=u&(v.line_loading_pct>100+1e-6),reverse_export=u&(v.pcc_p_kw< -1e-6),nonconverged=~u))
def validate(v):
    u=v[v.converged]
    check(np.isfinite(u[FIELDS+["gross_kw","total_p_kw","balance_residual_kw"]]).all().all(),"finite AC")
    f=flags(v);check((f.any(axis=1)==~v.all_lv_pass).all(),"classification")
    bal=u.pcc_p_kw-u.gross_kw+u.total_p_kw-u.loss_kw
    check((bal.abs()<.002).all() and np.allclose(bal,u.balance_residual_kw,atol=1e-8,rtol=0) and ((u.loss_kw-u.feeder_loss_kw-u.transformer_loss_kw).abs()<1e-8).all(),"balance")
    return f
def transition(p,q):
    return dict(resolved=int((p&~q).sum()),new_failures=int((~p&q).sum()),both_fail=int((p&q).sum()),both_pass=int((~p&~q).sum()))
def audit(out):
    z,r=source("ARCH04C_TARGETED_AC",PIN);az,ar=source("ARCH04B_INDEPENDENT_AUDIT",APIN)
    check(ar["status"]=="ARCH04B_INDEPENDENT_STORED_AUDIT_PASS" and ar["source_sha256"]==c.PIN and ar["independent_event_replays"]==26211 and r["audit_sha256"]==ar["output_sha256"],"energy audit")
    check(r["status"]=="ARCH04C_TARGETED_CAUSAL_AC_SCREEN_COMPLETE" and r["source_sha256"]==c.PIN and r["matched_hours"]==127 and r["new_AC"]==387 and r["new_LP"]==0 and r["preflight_regressions"]==6 and r["max_preflight_delta"]<TOL,"screen receipt")
    nz,nr=c.source();n=a.b.table(nz,"normal_hourly.csv")
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);fz2=x.unpack(c.FD/"ARCH03F_ANNUAL_AC.zip",c.FPIN)
    f=a.b.table(fz,"annual_hourly.csv");q=a.b.table(fz2,"annual_hourly.csv")
    cfg=json.loads(fz["configuration.json"]);cfg2=json.loads(fz2["configuration.json"])
    check(cfg["core_sources"]==cfg2["source_core"]==r["core_sources"] and c.near(cfg["route_m"],r["route_m"]) and c.near(cfg2["route_m"],r["route_m"]) and (r["pf"],r["route_factor"],r["transformer_kva"],r["placement"])==(.95,1.6,5,["H04","H28"]),"graph")
    clock=pd.DatetimeIndex(pd.to_datetime(n.timestamp_lst))
    for v in (f,q):
        check(len(v)==8760 and v.hour_index.tolist()==list(range(8760)) and v.converged.all() and pd.DatetimeIndex(pd.to_datetime(v.timestamp)).equals(clock),"parent coverage")
        c.eq(v.gross_kw,n.demand_kw,"parent load")
    # Reconstruct selection from the qualified original 10-decimal stored energy table.
    reasons={}
    def add(ids,why):
        for i in ids:reasons.setdefault(int(i),set()).add(why)
    add(np.flatnonzero(~f.all_lv_pass),"ARCH02_FAIL");add(np.flatnonzero(~q.all_lv_pass),"ARCH03F_FAIL");add(n.demand_kw.nlargest(12).index,"GROSS_TOP12")
    for label in c.LABELS:
        ref=n[label+"_reference_proxy_kva"];sev=n[label+"_severe_proxy_kva"]
        add(np.flatnonzero((ref>4.5+TOL)|(sev>5+TOL)),label+"_PROXY")
        for mo in range(1,13):
            idx=np.flatnonzero(clock.month==mo);add([int(sev.iloc[idx].idxmax())],label+"_MONTH_MAX")
        if label!="R20":add((n.R20_inverter_ac_kw-n[label+"_inverter_ac_kw"]).nlargest(12).index,label+"_P_REDUCTION")
    ids=sorted(reasons)
    s=a.b.table(z,"selection.csv");v=a.b.table(z,"matched_ac.csv");summary=a.b.table(z,"summary.csv")
    check(len(ids)==127 and s.hour_index.tolist()==ids and len(v)==381 and not v.duplicated(["case","hour_index"]).any(),"sample coverage")
    for row in s.itertuples(index=False):
        i=int(row.hour_index)
        check(pd.Timestamp(row.timestamp)==clock[i] and row.reasons==";".join(sorted(reasons[i])) and a.b.flag(row.baseline_pass)==bool(f.all_lv_pass.iloc[i]) and a.b.flag(row.final_perfect_foresight_pass)==bool(q.all_lv_pass.iloc[i]),"selection")
    masks=[];frames=[]
    for j,label in enumerate(c.LABELS):
        u=v[v.case.eq(label)].reset_index(drop=True)
        check(u.hour_index.tolist()==ids and pd.DatetimeIndex(pd.to_datetime(u.timestamp)).equals(clock[ids]) and u.converged.all(),"sample chronology")
        p=n[label+"_inverter_ac_kw"].iloc[ids].to_numpy(float)
        for k,y in (("gross_kw",n.demand_kw.iloc[ids]),("total_p_kw",p),("site1_p_kw",p/2),("site2_p_kw",p/2),("q_kvar",0),("reference_proxy_kva",n[label+"_reference_proxy_kva"].iloc[ids]),("severe_proxy_kva",n[label+"_severe_proxy_kva"].iloc[ids])):c.eq(u[k],y,"sample "+k)
        fl=validate(u);mask=fl.any(axis=1);masks.append(mask);frames.append(u)
        row=dict(case=label,matched_hours=len(u),converged=int(u.converged.sum()),failed=int(mask.sum()),under_voltage=int(fl.under_voltage.sum()),trafo_overload=int(fl.trafo_overload.sum()),line_overload=int(fl.line_overload.sum()),over_voltage=int(fl.over_voltage.sum()),reverse_export=int(fl.reverse_export.sum()),min_v_pu=float(u.min_lv_voltage_pu.min()),peak_trafo_pct=float(u.trafo_loading_pct.max()))
        c.compare(row,r["summary"][j],summary.iloc[j])
    # Cross-check independent AC observations wherever input matches.
    max_delta=0.;comparisons=0
    for j,u in enumerate(frames):
        for parent in [f.iloc[ids].reset_index(drop=True),q.iloc[ids].reset_index(drop=True)]+frames[:j]:
            same=(u.total_p_kw-parent.total_p_kw).abs()<=PTOL
            if same.any():
                delta=float((u.loc[same,FIELDS]-parent.loc[same,FIELDS]).abs().max().max())
                check(delta<TOL and (u.loc[same,"all_lv_pass"]==parent.loc[same,"all_lv_pass"]).all() and (u.loc[same,"min_voltage_house"]==parent.loc[same,"min_voltage_house"]).all(),"identical input parity")
                max_delta=max(max_delta,delta);comparisons+=int(same.sum())
    contrast={label:transition(masks[0],masks[j]) for j,label in enumerate(c.LABELS)}
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    detail=pd.DataFrame(dict(hour_index=ids,timestamp=clock[ids]))
    for j,label in enumerate(c.LABELS):detail[label+"_failed"]=masks[j];detail[label+"_p_kw"]=frames[j].total_p_kw
    arch.q.write_new(out/"matched_transitions.csv",detail.to_csv(index=False).encode())
    rec=dict(status="ARCH04C_INDEPENDENT_STORED_AC_AUDIT_PASS",source_sha256=PIN,matched_hours=127,rows=381,identical_input_comparisons=comparisons,max_metric_delta=max_delta,contrasts=contrast,new_AC=0,new_LP=0,output_sha256={"matched_transitions.csv":sha((out/"matched_transitions.csv").read_bytes())})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04C_AUDIT_RECEIPT "+json.dumps(rec),flush=True);arch.transport(out,["matched_transitions.csv","receipt.json"],"ARCH04C_INDEPENDENT_AUDIT")
    return n,f,q,v,cfg,r,rec
def annual(b1,out,n,f,q,s,cfg,r,ar):
    g,profiles,pv,old,points,annual,parent,reg=arch.source(b1)
    c.eq(n.demand_kw,profiles.sum(axis=1),"graph load");c.eq(n.pv_available_dc_kw,40*.435*pv,"resource")
    check(pd.DatetimeIndex(pd.to_datetime(n.timestamp_lst)).equals(profiles.index) and reg["core_sources"]==cfg["core_sources"],"graph identity")
    net,meta,second,sites,length=arch.network(g,"MST",1.6,arch.PLACEMENTS["K"]);check(second is not None and c.near(length,cfg["route_m"],1e-8),"graph parity")
    pre=sorted({0,8759,int(f.min_lv_voltage_pu.idxmin()),int(f.trafo_loading_pct.idxmax()),int(q.min_lv_voltage_pu.idxmin()),int(q.trafo_loading_pct.idxmax())})
    pre_delta=0.
    for i in pre:pre_delta=max(pre_delta,x.regression(arch.solve(net,meta,second,sites,profiles.iloc[i],.95,float(f.total_p_kw.iloc[i])),f.iloc[i]))
    # Preflight and all reused data are same graph, same hour, same injection.
    lookup=[[] for _ in range(8760)]
    for name,frame in [("ARCH02",f),("ARCH03F",q)]+[(k,s[s.case.eq(k)]) for k in c.LABELS]:
        for row in frame.to_dict("records"):
            i=int(row["hour_index"]);key=("SCREEN_"+name if name in c.LABELS else name)
            lookup[i].append((key,i,float(row["total_p_kw"]),row))
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    ledger=[];new=[];frames={k:[] for k in c.LABELS};counts={};max_reuse=0.
    for i in range(8760):
        for k in c.LABELS:
            p=max(0.,float(n[k+"_inverter_ac_kw"].iloc[i]))
            matches=[hit for hit in lookup[i] if abs(hit[2]-p)<=PTOL]
            if matches:
                src,idx,actual,z=min(matches,key=lambda h:abs(h[2]-p))
                max_reuse=max(max_reuse,abs(actual-p))
            else:
                z=arch.solve(net,meta,second,sites,profiles.iloc[i],.95,p)
                src="NEW";idx=len(new);actual=p
                z=dict(hour_index=i,timestamp=str(profiles.index[i]),gross_kw=float(n.demand_kw.iloc[i]),total_p_kw=p,site1_p_kw=p/2,site2_p_kw=p/2,**z)
                new.append(dict(solve_id=idx,**z));lookup[i].append((src,idx,p,z))
            counts[src]=counts.get(src,0)+1
            ledger.append(dict(case=k,hour_index=i,source=src,source_row=idx,requested_p_kw=p,evaluated_p_kw=actual))
            frames[k].append(dict(z))
        if (i+1)%1460==0:print(f"ARCH04D_PROGRESS {i+1}/8760 unique_new={len(new)}",flush=True)
    check(len(ledger)==26280 and len(new)<=26280-381,"bounded coverage")
    tables={k:pd.DataFrame(v) for k,v in frames.items()}
    for k,v in tables.items():
        check(len(v)==8760 and v.hour_index.tolist()==list(range(8760)),"annual coverage")
        validate(v)
    summary=[dict(case=k,**metrics(v)) for k,v in tables.items()]
    mask0=~tables["R20"].all_lv_pass
    contrasts={k:transition(mask0,~v.all_lv_pass) for k,v in tables.items()}
    eventmask=(~f.all_lv_pass)|(~q.all_lv_pass)
    for v in tables.values():eventmask|=~v.all_lv_pass
    events=pd.DataFrame(dict(hour_index=np.flatnonzero(eventmask),timestamp=profiles.index[eventmask]))
    for k,v in [("ARCH02",f),("ARCH03F",q)]+list(tables.items()):
        events[k+"_failed"]=(~v.all_lv_pass[eventmask]).to_numpy();events[k+"_min_v_pu"]=v.min_lv_voltage_pu[eventmask].to_numpy();events[k+"_trafo_pct"]=v.trafo_loading_pct[eventmask].to_numpy()
    conf=dict(source_energy_sha256=c.PIN,source_screen_sha256=PIN,source_screen_audit_sha256=ar["output_sha256"],source_baseline_sha256=x.PIN,source_final_sha256=c.FPIN,core_sources=reg["core_sources"],route_m=length,pf=.95,route_factor=1.6,transformer_kva=5,placement=list(arch.PLACEMENTS["K"]),reuse_tolerance_kw=PTOL,ledger_rule="Source ARCH02/ARCH03F/SCREEN_R20/R40/R60 keyed by hour_index; NEW keyed by solve_id. Same hour, same network, evaluated P within 1e-9 kW of requested P. No SOC or time state in steady-state AC solve.")
    a.d.json_new(out/"configuration.json",conf)
    for k,v in {"unique_new_ac.csv":pd.DataFrame(new),"reconstruction_ledger.csv":pd.DataFrame(ledger),"annual_summary.csv":pd.DataFrame(summary),"matched_failure_events.csv":events}.items():arch.q.write_new(out/k,v.to_csv(index=False).encode())
    names=["configuration.json","unique_new_ac.csv","reconstruction_ledger.csv","annual_summary.csv","matched_failure_events.csv"]
    rec=dict(status="ARCH04D_MATCHED_ANNUAL_CAUSAL_AC_COMPLETE",annual_rows=26280,unique_new_solves=len(new),preflight_regressions=len(pre),max_preflight_delta=pre_delta,new_AC=len(new)+len(pre),new_LP=0,ledger_source_counts=counts,max_reuse_p_delta_kw=max_reuse,summary=summary,vs_R20=contrasts,limitation="Conditional balanced annual AC; no dispatch correction, no hardware change or causal network-aware controller. Energy-only policy may fail network limits; costs are hypothetical at full modeled demand, not certified feasible or tariff.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04D_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);arch.transport(out,names+["receipt.json"],"ARCH04D_ANNUAL_CAUSAL_AC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    state=audit(args.audit_out.resolve());annual(args.b1.resolve(),args.out.resolve(),*state)
