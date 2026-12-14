"""FA5.1 independent archive-equation readback, not a power-flow rerun.
Shares the approved source geometry and parameters, not the solver or publisher readback.
"""
import hashlib,io,json,os,subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from geometry import source_geometry
from kernel import transformer

ROOT=Path(__file__).resolve().parents[3]
BASE="course_project/results/fa51_pipeline_3190604982/"
N=8760
FLAGS=["household_ln","all_node_ln","all_node_ll","half_winding","primary_current","conductor_current"]

def check(ok,msg):
    if not ok: raise AssertionError(msg)

def git_bytes(path):
    return subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)

def sha(b):return hashlib.sha256(b).hexdigest()

def close(a,b,tol,msg):
    x=np.asarray(a); y=np.asarray(b)
    check(x.shape==y.shape or y.ndim==0,msg+" shape")
    d=float(np.max(np.abs(x-y))) if x.size else 0.
    check(np.isfinite(d) and d<=tol,msg+" residual "+str(d))
    return d

def equal(a,b,msg):
    check(np.array_equal(a,b),msg)

def audit(a,s,n,profiles,available,policy,modules,reserve,pf,source_pu):
    check(source_pu in (.97,1.03),"source sensitivity");tap=0
    edges=n["edges"];terms=n["house_terminals"];kva=n["kva"]
    houses=sorted(terms);nodes=["sec"]+[e[1] for e in edges]
    ix={v:j for j,v in enumerate(nodes)}
    mask=np.zeros((len(nodes),3),bool);mask[0]=True
    bm=np.zeros((len(edges),3),bool)
    for j,(p,c,ids,z,cap) in enumerate(edges):
        mask[ix[c],list(ids)]=True;bm[j,list(ids)]=True
    equal(a["nodes"],nodes,"nodes");equal(a["houses"],houses,"houses")
    equal(a["node_mask"],mask,"node mask");equal(a["branch_mask"],bm,"branch mask")
    equal(a["branch_parent"],[e[0] for e in edges],"parents")
    equal(a["branch_child"],[e[1] for e in edges],"children")
    equal(a["branch_cap_a"],[e[4] for e in edges],"branch caps")
    equal(a["house_nodes"],[terms[h][0] for h in houses],"house nodes")
    equal(a["house_legs"],[terms[h][1] for h in houses],"legs")
    ids=[terms[h][2] for h in houses]
    equal(a["profile_index"],ids,"profiles")
    ts=pd.date_range("2025-01-01",periods=N,freq="h")
    check(pd.DatetimeIndex(pd.to_datetime(a["timestamp"])).equals(ts),"clock")
    kw=a["demand_kw"];equal(kw,profiles[ids].to_numpy(),"source demand")
    close(kw.sum(0),1898.,1e-8,"profile energy")
    check(kw.shape==(N,len(houses)) and np.isfinite(kw).all() and (kw>=0).all(),"demand")
    check(a["status"].shape==(N,) and np.all(a["status"]=="CONVERGED"),"unexpected unresolved state")
    check(np.all((a["iterations"]>=1)&(a["iterations"]<=500)),"iterations")
    v=a["voltage_complex_v"];i=a["branch_current_complex_a"]
    check(v.shape==(N,len(nodes),3) and i.shape==(N,len(edges),3),"state shape")
    check(np.isfinite(v[:,mask]).all() and np.isfinite(i[:,bm]).all(),"finite state")
    check(np.isnan(v[:,~mask]).all() and np.isnan(i[:,~bm]).all(),"absent conductor")
    # Rebuild complex household terminal currents directly from archived voltages and demand.
    load=np.zeros_like(v)
    hv=np.empty((N,len(houses)))
    q=kw*np.tan(np.arccos(pf))
    for j,h in enumerate(houses):
        node,leg,_=terms[h];k=ix[node];dv=v[:,k,leg]-v[:,k,2]
        hv[:,j]=abs(dv)
        check(np.all(abs(dv)>1e-6),"zero terminal")
        il=np.conj(1000*(kw[:,j]+1j*q[:,j])/dv)
        load[:,k,leg]+=il;load[:,k,2]-=il
    ac=a["ac_kw"];pv=a["pv_dc_kw"];spill=a["curtail_dc_kw"]
    equal(pv,available,"qualified resource")
    check(ac.shape==pv.shape==spill.shape==(N,) and np.isfinite(ac).all() and np.isfinite(spill).all() and np.min(ac)>=0 and np.min(spill)>=-1e-10,"PV flows")
    charge=a["charge_dc_kw"];dis=a["discharge_dc_kw"];before=a["soc_before_kwh"];after=a["soc_after_kwh"]
    cap=5.12*modules;eta=np.sqrt(.95);port=min(2.24*modules,5.376,3 if kva==3 else float("inf"))
    check(all(x.shape==(N,) and np.isfinite(x).all() for x in (charge,dis,before,after)),"battery states")
    check(np.min(charge)>=0 and np.min(dis)>=0 and np.max(charge)<=port+1e-8 and np.max(dis)<=port+1e-8,"DC port")
    check(np.max(charge-pv)<=1e-8 and np.max(np.minimum(charge,dis))<=1e-10,"PV charging, exclusivity")
    check(np.min(before)>=cap*.2-1e-8 and np.min(after)>=cap*.2-1e-8 and np.max(before)<=cap+1e-8 and np.max(after)<=cap+1e-8,"SOC bounds")
    close(after,before+charge*eta-dis/eta,1e-8,"SOC conservation")
    close(before[1:],after[:-1],1e-10,"chronology")
    close(before[0],after[-1],1e-8,"cyclic SOC")
    night=pv<=1e-9;decision=a["night_decision"];base_flags=a["base_flags"].astype(bool)
    check(decision.shape==(N,) and base_flags.shape==(N,6) and np.all(np.isin(decision,[0,1,2,3,4])),"night evidence")
    equal(decision==0,~night,"day/night classification")
    check(np.all(after[(dis>1e-10)&~night]>=cap*reserve-1e-8),"daylight HOLD reserve")
    check(np.all(charge[night]<=1e-10),"night charge")
    equal(decision==1,night&~base_flags.any(1),"safe baseline")
    check(np.all(dis[night&(decision!=4)]<=1e-10) and np.all(dis[decision==4]>0),"night dispatch")
    check(np.all(before[decision==2]<=cap*.2+1e-8),"empty battery")
    check(s["night_support_hours"]==int((decision==4).sum()) and s["below_reserve_support_hours"]==int(((decision==4)&(after<cap*reserve-1e-8)).sum()) and s["night_no_feasible_hours"]==int((decision==3).sum()),"night summary")
    close(pv+dis-charge-ac/.95-spill,0.,1e-8,"DC balance")
    close(charge.sum(),s["annual_charge_dc_kwh"],1e-7,"charge")
    close(dis.sum(),s["annual_discharge_dc_kwh"],1e-7,"discharge")
    close(before[0],s["soc_initial_kwh"],1e-9,"initial SOC")
    close(after[-1],s["soc_final_kwh"],1e-9,"final SOC")
    vll=v[:,0,0]-v[:,0,1]
    inj=np.conj(ac*1000/vll)
    check(np.all(ac<=kva+1e-9) and np.all(abs(inj)<=20.8+1e-8),"device current/nameplate")
    # Generator terminal current entering network: +I on L1, -I on L2, zero neutral.
    load[:,0,0]-=inj;load[:,0,1]+=inj
    leg1=v[:,0,0]*np.conj(inj);leg2=-v[:,0,1]*np.conj(inj)
    close(leg1+leg2,ac*1000,1e-8,"inverter terminal complex power")
    residual=load.copy()
    lva=np.zeros(N,complex);kvl=0.;metal=0.
    capflags=np.zeros(N,bool);neutral=np.zeros(N)
    for j,(p,c,ids,z,cap) in enumerate(edges):
        k=ix[c];u=ix[p];d=list(ids);ij=i[:,j,d]
        residual[:,k,d]-=ij;residual[:,u,d]+=ij
        dv=v[:,u,d]-v[:,k,d]
        kvl=max(kvl,close(dv,ij@z.T,1e-6,"branch KVL"))
        metal=max(metal,close(ij.sum(1),0.,1e-6,"branch metallic KCL"))
        lva+=np.sum(dv*np.conj(ij),axis=1)
        capflags|=np.any(abs(ij)>cap+1e-8,axis=1)
        neutral=np.maximum(neutral,abs(i[:,j,2]))
    ir=a["root_current_complex_a"]
    kcl=max(close(residual[:,1:,:],0.,1e-6,"node KCL"),
            close(residual[:,0,:],ir,1e-6,"root KCL"),
            close(ir.sum(1),0.,1e-6,"root metallic KCL"))
    zt,ex,_=transformer(kva)
    E=120*source_pu/(1+.025*tap)
    ideal=np.array([E,-E,0.])
    dv=ideal[:2]-v[:,0,:2]
    kvl=max(kvl,close(dv,ir[:,:2]@zt.T,1e-6,"winding KVL"))
    close(v[:,0,2],0.,1e-9,"source neutral")
    coil=np.sum(dv*np.conj(ir[:,:2]),axis=1)
    exc=complex(float(ex["P0_W"]),float(ex["Q0_var"]))*source_pu**2
    primary=np.sum(ideal*np.conj(ir),axis=1)+exc
    loss=np.column_stack([lva.real,coil.real,np.full(N,exc.real)])
    check(np.min(loss)>=-1e-7,"negative active loss")
    balance=primary/1000+ac-(kw+1j*q).sum(1)-(lva+coil+exc)/1000
    berr=close(balance,0.,1e-6,"complex system balance kVA")
    close(primary,a["primary_complex_va"],1e-5,"primary VA")
    if policy=="MATCHED_ZERO_EXPORT":check(np.min(primary.real/1000)>=-1e-8,"PCC zero export")
    check(np.all(primary.real[dis>1e-10]/1000>=-1e-8),"no battery export")
    check(np.all(primary.real[charge>1e-10]/1000<=1e-8),"no grid charge")
    close(np.maximum(primary.real,0).sum()/1000,s["annual_import_kwh"],1e-7,"import")
    close(np.maximum(-primary.real,0).sum()/1000,s["annual_export_kwh"],1e-7,"export")
    close(ac.sum(),s["annual_ac_kwh"],1e-7,"PV AC")
    close(pv.sum(),s["annual_pv_dc_kwh"],1e-7,"PV DC")
    close(spill.sum(),s["annual_curtail_dc_kwh"],1e-7,"curtailment")
    close(loss,a["loss_w"],1e-5,"loss W")
    close(balance.real,a["balance_kw"],1e-8,"stored balance")
    close(hv,a["house_ln_v"],1e-10,"house voltage")
    half=abs(ir[:,:2]);close(half,a["half_current_a"],1e-10,"winding A")
    ln=np.column_stack([abs(v[:,j,k]-v[:,j,2]) for j in range(len(nodes)) for k in (0,1) if mask[j,k]])
    ll=np.column_stack([abs(v[:,j,0]-v[:,j,1]) for j in range(len(nodes)) if mask[j].all()])
    outside=lambda x,lo,hi:np.any((x<lo)|(x>hi),axis=1)
    flags=np.column_stack([outside(hv,114,126),outside(ln,114,126),outside(ll,228,252),
        np.any(half>kva*1000/240+1e-8,axis=1),abs(primary)/(7621*source_pu)>kva*1000/7621+1e-8,capflags])
    equal(a["flag_names"],FLAGS,"flag names");equal(a["flags"],flags.astype(np.int8),"flags")
    check(not flags[decision==4].any(),"night support actual electrical feasibility")
    equal(flags[night&(decision!=4)],base_flags[night&(decision!=4)],"no-support grid parity")
    anybad=flags.any(1)
    counts={f:int(flags[:,j].sum()) for j,f in enumerate(FLAGS)}
    check(s["violation_hours"]==counts and s["any_violation_hours"]==int(anybad.sum()),"summary flags")
    check(s["hours"]==s["converged"]==N and s["unresolved"]==0 and s["complete"] is True and not s["fixture"],"manifest status")
    check(s["annual_feasible"]==bool(not anybad.any()),"annual classification")
    for name,value in dict(scheduled_demand_kwh=kw.sum(),converged_demand_kwh=kw.sum(),unresolved_demand_kwh=0.,
        known_net_grid_kwh=primary.real.sum()/1000,annual_net_grid_kwh=primary.real.sum()/1000,
        known_loss_kwh=loss.sum()/1000,annual_loss_kwh=loss.sum()/1000,min_house_v=hv.min(),
        max_house_v=hv.max(),max_half_a=half.max(),max_neutral_a=neutral.max()).items():
        close(value,s[name],1e-7,name)
    close(abs(balance.real).max(),s["max_balance_kw"],1e-8,"summary balance")
    hmin=np.unravel_index(hv.argmin(),hv.shape)
    low=(hv<114);high=(hv>126)
    return dict(case=s["case"],hours=N,converged=N,any_violation_hours=int(anybad.sum()),flags=counts,
        voltage_low_hours=int(low.any(1).sum()),voltage_high_hours=int(high.any(1).sum()),
        winding_only_hours=int((flags[:,3]&~flags[:,:3].any(1)).sum()),
        winding_while_primary_ok=int((flags[:,3]&~flags[:,4]).sum()),
        both_windings_over_hours=int((half>kva*1000/240+1e-8).all(1).sum()),
        winding_over_hours_by_leg=(half>kva*1000/240+1e-8).sum(0).tolist(),
        loss_components_kwh=(loss.sum(0)/1000).tolist(),worst_house=houses[hmin[1]],worst_timestamp=str(ts[hmin[0]]),
        minimum_house_v=float(hv.min()),monthly_violation_hours=[int(anybad[ts.month==m].sum()) for m in range(1,13)],
        monthly_voltage_low_hours=[int(low[ts.month==m].any(1).sum()) for m in range(1,13)],
        max_kcl_a=kcl,max_kvl_v=kvl,max_metallic_a=metal,max_complex_balance_kva=berr,
        margins=margin_metrics(hv,half,primary,kva,source_pu),max_inverter_leg_a=float(abs(inj).max()),max_inverter_leg1_kva=float(abs(leg1).max()/1000),max_inverter_leg2_kva=float(abs(leg2).max()/1000),max_dc_balance_kw=float(abs(pv+dis-charge-ac/.95-spill).max()),max_soc_balance_kwh=float(abs(after-before-charge*eta+dis/eta).max()),cyclic_soc_error_kwh=float(abs(after[-1]-before[0])))

def margin_metrics(hv,half,primary,kva,source_pu):
    # Counts of hours, not customer-hours; thresholds are diagnostics, not regulatory limits.
    w=half.max(axis=1)/(kva*1000/240)
    p=abs(primary)/(source_pu*kva*1000)
    v=hv.min(axis=1)/120
    hi=hv.max(axis=1)/120
    return dict(winding_loading_pct=float(w.max()*100),primary_loading_pct=float(p.max()*100),
        winding_above_pct={str(t):int((w>t/100).sum()) for t in (90,95,100,110)},
        primary_above_pct={str(t):int((p>t/100).sum()) for t in (90,95,100,110)},
        voltage_below_pu={str(t):int((v<t).sum()) for t in (.95,.93,.90)},
        voltage_above_pu={str(t):int((hi>t).sum()) for t in (1.05,1.07,1.10)})
