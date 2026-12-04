"""Independent ARCH04b stored audit, then bounded matched severe MST AC screen."""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import arch04b_causal_reserve_v1 as m
from case1.workflows.arch04a_independent_audit_v1 import independent_window
a=m.a;arch=a.a;x=a.x;check=a.check;sha=a.sha
D=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04b_2026-12-04"
PIN="7ecd169f993c5f6c7334c6357cacdf8af0ff13a8962d3a532f324714ca13221f"
APIN="1429356c273782a6cdad62ef99dee6d73cdddfc049876019edd039b735044482"
FPIN="d9b9aed28512faa8a35f3484ca52b84650c187b6fb428a5567fd5eb970ee7531"
FD=a.ROOT/"case1/studies/architecture_comparison/outputs/arch03f_2026-12-04"
TOL=1e-7
ETA=.95;EB=math.sqrt(.95);WINDOW=32.768
LABELS=("R20","R40","R60")
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def eq(u,v,label):check(np.allclose(u,v,atol=TOL,rtol=0),label)
def source():
    z=x.unpack(D/"ARCH04B_CAUSAL_RESERVE.zip",PIN)
    r=json.loads(z["receipt.json"])
    check(r==json.loads((D/"ARCH04B_CAUSAL_RESERVE_RECEIPT.json").read_bytes()),"receipt")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    check(r["status"]=="ARCH04B_CAUSAL_RESERVE_ENERGY_SCREEN_COMPLETE" and r["source_independent_audit_sha256"]==APIN and r["source_wp1_notebook_sha256"]=="761090e8b938159f87ef15bb9eb759f684a8dbd6a80ed9224ff58abb5f633c2b" and r["normal_hours"]==26280 and r["conditional_events"]==26211 and r["new_LP"]==r["new_AC"]==0,"scope")
    m.gate(APIN)
    return z,r
def compare(row,receipt,saved):
    for k,y in row.items():
        if isinstance(y,str):check(y==receipt[k]==saved[k],"label "+k)
        else:check(near(y,receipt[k]) and near(y,saved[k]),"metric "+k)
def audit(out):
    z,r=source()
    clock,load,pv,states=a.source()
    n=a.b.table(z,"normal_hourly.csv");e=a.b.table(z,"matched_24h_events.csv")
    an=a.b.table(z,"annual_summary.csv");ev=a.b.table(z,"event_summary.csv");tr=a.b.table(z,"paired_tradeoff.csv")
    check(len(n)==8760 and len(e)==8737 and n.hour_index.tolist()==list(range(8760)) and e.hour_index.tolist()==list(range(8737)),"coverage")
    check(pd.DatetimeIndex(pd.to_datetime(n.timestamp_lst)).equals(clock) and pd.DatetimeIndex(pd.to_datetime(e.timestamp_lst)).equals(clock[:8737]),"clock")
    eq(n.demand_kw,load,"demand");eq(n.pv_available_dc_kw,pv,"PV")
    demand=np.convolve(load,np.ones(24),mode="valid");eq(e.demand_kwh,demand,"event demand")
    annual=[];events=[];trade=[];replays=0;worst=0.;balance=0.
    for j,label in enumerate(LABELS):
        level=(20+20*j)/100;floor=(level-.2)*40.96
        st,en,direct,ch,dis,p,imp,spill,proxy,severe=[n[label+"_"+k].to_numpy(float) for k in ("start_above_floor_kwh","end_above_floor_kwh","direct_pv_dc_kw","charge_dc_kw","discharge_dc_kw","inverter_ac_kw","import_kw","curtailment_dc_kw","reference_proxy_kva","severe_proxy_kva")]
        check(np.isfinite(np.stack([st,en,direct,ch,dis,p,imp,spill,proxy,severe])).all(),"finite")
        eq(st,np.roll(en,1),"cyclic continuity")
        check(min(st.min(),en.min())>=floor-TOL and max(st.max(),en.max())<=WINDOW+TOL,"SOC")
        # Independent policy identity using AC delivery and stored energy withdrawal.
        direct_ac=np.minimum.reduce([pv*ETA,load,np.full(8760,12.)])
        charge=np.minimum.reduce([np.maximum(0,pv-direct_ac/ETA),np.full(8760,12.),np.maximum(0,WINDOW-st)/EB])
        withdrawal=np.minimum.reduce([np.maximum(0,st-floor),np.full(8760,12.),np.maximum(0,load-direct_ac)/(ETA*EB),np.maximum(0,12-direct_ac)/(ETA*EB)])
        eq(direct,direct_ac/ETA,"direct PV");eq(ch,charge,"charging rule");eq(dis,EB*withdrawal,"reserve policy")
        eq(p,direct_ac+ETA*EB*withdrawal,"injection");eq(imp,load-p,"grid import");eq(spill,pv-direct-ch,"curtailment")
        check(min(ch.min(),dis.min(),p.min(),imp.min(),spill.min())>=-TOL and ch.max()<=12+TOL and (dis/EB).max()<=12+TOL and p.max()<=12+TOL and not ((ch>TOL)&(dis>TOL)).any(),"ports")
        residual=max(np.abs(p+imp-load).max(),np.abs(pv+dis-ch-p/ETA-spill).max(),np.abs(en-st-EB*ch+dis/EB).max())
        check(residual<TOL,"balance");balance=max(balance,float(residual))
        ref=np.hypot(imp,load*math.sqrt(1/.98**2-1));sev=np.hypot(imp,load*math.sqrt(1/.95**2-1))
        eq(proxy,ref,"reference proxy");eq(severe,sev,"severe proxy")
        # Verify the documented full-start warmup reaches the same periodic state.
        warm=WINDOW
        for iteration in range(1,31):
            s=warm
            for l,y in zip(load,pv):
                ac=min(float(l),12.,float(y)*ETA)
                c=min(max(0.,y-ac/ETA),12.,max(0.,WINDOW-s)/EB)
                wd=min(max(0.,s-floor),12.,max(0.,l-ac)/(ETA*EB),max(0.,12-ac)/(ETA*EB))
                s+=EB*c-wd
            if abs(s-warm)<=TOL:break
            warm=s
        else:raise RuntimeError("warmup")
        check(near(warm,st[0]) and iteration==r["annual"][j]["cyclic_iterations"],"periodic initialization")
        row=dict(case=label,physical_reserve_pct=level*100,cyclic_iterations=iteration,annual_import_kwh=float(imp.sum()),energy_only_self_sufficiency_pct=float(100*(1-imp.sum()/load.sum())),annual_curtailment_dc_kwh=float(spill.sum()),physical_window_efc=float(dis.sum()/EB/WINDOW),minimum_physical_soc_pct=float(100*(.2+en.min()/40.96)),mean_start_physical_soc_pct=float(100*(.2+st.mean()/40.96)),reference_proxy_above_4_5_hours=int((ref>4.5+TOL).sum()),reference_proxy_above_5_hours=int((ref>5+TOL).sum()),severe_proxy_above_5_hours=int((sev>5+TOL).sum()),max_reference_proxy_kva=float(ref.max()),max_severe_proxy_kva=float(sev.max()),equipment_plus_energy_import_usd=3483.681537318088+.29*float(imp.sum()))
        compare(row,r["annual"][j],an.iloc[j]);annual.append(row)
        initial,ens,end,sp,loss,full,nens=[e[label+"_"+k].to_numpy(float) for k in ("start_above_floor_kwh","ens","end","spill","loss_hours","full_hours","nens_pct")]
        eq(initial,st[:8737],"event start state");eq(nens,100*ens/demand,"NENS")
        check(np.isfinite(np.stack([initial,ens,end,sp,loss,full,nens])).all() and min(ens.min(),end.min(),sp.min(),loss.min(),full.min())>=-TOL and end.max()<=WINDOW+TOL and (ens<=demand+TOL).all() and loss.max()<=24+TOL and full.max()<=24 and np.equal(full,np.floor(full)).all(),"event bounds")
        # Replay every event in independent stored-energy coordinates, no AC/LP.
        for i in range(8737):
            replay=independent_window(load,pv,i,float(st[i]))
            saved=[demand[i],ens[i],end[i],sp[i],loss[i],full[i]]
            delta=max(abs(u-v) for u,v in zip(replay,saved))
            check(delta<TOL,"event replay "+label);worst=max(worst,delta);replays+=1
        row=dict(case=label,events=8737,mean_ens_kwh=float(ens.mean()),p95_ens_kwh=float(np.quantile(ens,.95)),max_ens_kwh=float(ens.max()),mean_nens_pct=float(nens.mean()),p95_nens_pct=float(np.quantile(nens,.95)),full_service_events=int((ens<=TOL).sum()),mean_performance_loss_h=float(loss.mean()),mean_initial_physical_soc_pct=float(100*(.2+initial.mean()/40.96)))
        compare(row,r["events"][j],ev.iloc[j]);events.append(row)
        delta=e.R20_ens-e[label+"_ens"];bound=(initial-e.R20_start_above_floor_kwh).abs()*ETA*EB if isinstance(initial,pd.Series) else np.abs(initial-e.R20_start_above_floor_kwh.to_numpy())*ETA*EB
        check((delta.abs()<=bound+TOL).all(),"initial-energy effect bound")
        row=dict(case=label,additional_annual_energy_cost_usd=annual[j]["equipment_plus_energy_import_usd"]-annual[0]["equipment_plus_energy_import_usd"],mean_avoided_conditional_ens_kwh=float(delta.mean()),improved=int((delta>TOL).sum()),worsened=int((delta< -TOL).sum()),unchanged=int((delta.abs()<=TOL).sum()))
        compare(row,r["paired_tradeoff"][j],tr.iloc[j]);trade.append(row)
    check(replays==26211,"replay count")
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    tables={"qualified_annual.csv":pd.DataFrame(annual),"qualified_events.csv":pd.DataFrame(events),"qualified_tradeoff.csv":pd.DataFrame(trade)}
    for k,v in tables.items():arch.q.write_new(out/k,v.to_csv(index=False).encode())
    rec=dict(status="ARCH04B_INDEPENDENT_STORED_AUDIT_PASS",source_sha256=PIN,normal_rows=26280,matched_event_rows=8737,independent_event_replays=replays,max_event_replay_delta=worst,max_normal_balance=balance,annual=annual,events=events,tradeoff=trade,new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in tables})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04B_AUDIT_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);arch.transport(out,list(tables)+["receipt.json"],"ARCH04B_INDEPENDENT_AUDIT")
    return n,rec
def screen(b1,out,n,ar):
    g,profiles,pv,old,points,annual,parent,reg=arch.source(b1)
    eq(n.demand_kw,profiles.sum(axis=1),"graph demand")
    eq(n.pv_available_dc_kw,40*.435*pv,"graph resource")
    check(pd.DatetimeIndex(pd.to_datetime(n.timestamp_lst)).equals(profiles.index),"clock")
    bz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);fz=x.unpack(FD/"ARCH03F_ANNUAL_AC.zip",FPIN)
    baseline=a.b.table(bz,"annual_hourly.csv");final=a.b.table(fz,"annual_hourly.csv")
    cfg=json.loads(bz["configuration.json"]);fcfg=json.loads(fz["configuration.json"])
    check(cfg["core_sources"]==fcfg["source_core"]==reg["core_sources"] and near(cfg["route_m"],fcfg["route_m"]) and cfg["option"]=="MST_SEVERE_K","signed graph")
    for v in (baseline,final):check(len(v)==8760 and v.hour_index.tolist()==list(range(8760)) and v.converged.all() and pd.DatetimeIndex(pd.to_datetime(v.timestamp)).equals(profiles.index),"parent AC")
    check(int((~baseline.all_lv_pass).sum())==81 and int((~final.all_lv_pass).sum())==2,"parent failure sets")
    # Deterministic matched set: all proxy exceedances, original/final failure hours,
    # twelve largest gross loads, twelve largest R20-to-R40 and R20-to-R60 reductions,
    # and one highest severe-proxy point in each calendar month for each policy.
    reasons={}
    def add(ids,why):
        for i in ids:reasons.setdefault(int(i),set()).add(why)
    add(np.flatnonzero(~baseline.all_lv_pass),"ARCH02_FAIL");add(np.flatnonzero(~final.all_lv_pass),"ARCH03F_FAIL")
    add(n.demand_kw.nlargest(12).index,"GROSS_TOP12")
    for label in LABELS:
        ref=n[label+"_reference_proxy_kva"];sev=n[label+"_severe_proxy_kva"]
        add(np.flatnonzero((ref>4.5+TOL)|(sev>5+TOL)),label+"_PROXY")
        for mo in range(1,13):
            idx=np.flatnonzero(profiles.index.month==mo)
            add([int(sev.iloc[idx].idxmax())],label+"_MONTH_MAX")
        if label!="R20":add((n.R20_inverter_ac_kw-n[label+"_inverter_ac_kw"]).nlargest(12).index,label+"_P_REDUCTION")
    ids=sorted(reasons);check(1<=len(ids)<=300,"bounded sample")
    net,meta,second,sites,length=arch.network(g,"MST",1.6,arch.PLACEMENTS["K"])
    check(second is not None and near(length,cfg["route_m"],1e-8),"graph parity")
    pre=sorted({0,8759,int(baseline.min_lv_voltage_pu.idxmin()),int(baseline.trafo_loading_pct.idxmax()),int(final.min_lv_voltage_pu.idxmin()),int(final.trafo_loading_pct.idxmax())})
    max_delta=0.
    for i in pre:max_delta=max(max_delta,x.regression(arch.solve(net,meta,second,sites,profiles.iloc[i],.95,float(baseline.total_p_kw.iloc[i])),baseline.iloc[i]))
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    selection=pd.DataFrame([dict(hour_index=i,timestamp=str(profiles.index[i]),reasons=";".join(sorted(reasons[i])),baseline_pass=bool(baseline.all_lv_pass.iloc[i]),final_perfect_foresight_pass=bool(final.all_lv_pass.iloc[i])) for i in ids])
    rows=[]
    for i in ids:
        for label in LABELS:
            p=max(0.,float(n[label+"_inverter_ac_kw"].iloc[i]))
            z=arch.solve(net,meta,second,sites,profiles.iloc[i],.95,p)
            rows.append(dict(case=label,hour_index=i,timestamp=str(profiles.index[i]),gross_kw=float(n.demand_kw.iloc[i]),total_p_kw=p,site1_p_kw=p/2,site2_p_kw=p/2,reference_proxy_kva=float(n[label+"_reference_proxy_kva"].iloc[i]),severe_proxy_kva=float(n[label+"_severe_proxy_kva"].iloc[i]),**z))
    frame=pd.DataFrame(rows);check(len(frame)==3*len(ids),"sample coverage")
    summary=[]
    for label in LABELS:
        v=frame[frame.case.eq(label)];u=v[v.converged]
        summary.append(dict(case=label,matched_hours=len(v),converged=int(v.converged.sum()),failed=int((~v.all_lv_pass).sum()),under_voltage=int((u.min_lv_voltage_pu<.95-1e-8).sum()),trafo_overload=int((u.trafo_loading_pct>100+1e-6).sum()),line_overload=int((u.line_loading_pct>100+1e-6).sum()),over_voltage=int((u.max_lv_voltage_pu>1.05+1e-8).sum()),reverse_export=int((u.pcc_p_kw< -1e-6).sum()),min_v_pu=float(u.min_lv_voltage_pu.min()) if len(u) else None,peak_trafo_pct=float(u.trafo_loading_pct.max()) if len(u) else None))
    for k,v in {"selection.csv":selection,"matched_ac.csv":frame,"summary.csv":pd.DataFrame(summary)}.items():arch.q.write_new(out/k,v.to_csv(index=False).encode())
    names=["selection.csv","matched_ac.csv","summary.csv"]
    rec=dict(status="ARCH04C_TARGETED_CAUSAL_AC_SCREEN_COMPLETE",source_sha256=PIN,audit_sha256=ar["output_sha256"],core_sources=reg["core_sources"],route_m=length,pf=.95,route_factor=1.6,transformer_kva=5,placement=list(arch.PLACEMENTS["K"]),matched_hours=len(ids),preflight_regressions=len(pre),max_preflight_delta=max_delta,new_AC=3*len(ids)+len(pre),new_LP=0,summary=summary,limitation="Selected stress hours only; not annual failure frequencies, costs, supply interruption, or field feasibility. No dispatch correction, no hardware change.",output_sha256={k:sha((out/k).read_bytes()) for k in names})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04C_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);arch.transport(out,names+["receipt.json"],"ARCH04C_TARGETED_AC")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--b1",type=Path,required=True);p.add_argument("--audit-out",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    n,ar=audit(args.audit_out.resolve());screen(args.b1.resolve(),args.out.resolve(),n,ar)
