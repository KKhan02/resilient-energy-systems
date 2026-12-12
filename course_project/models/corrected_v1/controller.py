"""Causal PV-first HOLD reference, connected grid only, bounded fixture interface.
Uses current-hour demand, available DC and pre-hour SOC, no future information.
No annual runner, network-aware reserve RELEASE, optimization or island claim.
"""
from kernel import *
from dispatch_step import evaluate
from scipy.optimize import brentq

def step(kva,edges,loads,n,soc,pv,reserve,policy,source_pu=1,tap=0,dt=1):
    require(kva in (3,5) and type(n) is int and 0<=n<=16,'hardware')
    require(reserve in (.2,.4,.6) and policy in ('SURPLUS_EXPORT','MATCHED_ZERO_EXPORT'),'policy')
    require(np.isfinite([soc,pv,dt]).all() and dt>0 and 0<=pv<=CFG['pv_port_kw'],'state')
    cap=n*CFG['module_kwh'];eta=CFG['eta_battery'];ei=CFG['eta_inverter']
    require(cap*.2-1e-9<=soc<=cap+1e-9,'initial SOC')
    port=min(n*CFG['module_current_a']*CFG['battery_v_min']/1000,CFG['port_current_a']*CFG['battery_v_min']/1000,3 if kva==3 else float('inf'))
    available_dis=min(port,max(0,soc-cap*reserve)*eta/dt)
    available_charge=min(port,max(0,cap-soc)/(eta*dt))
    # PCC includes coil, line and excitation losses; use actual terminal voltage.
    def trial(ac):
        o=solve(kva,edges,loads+[('sec',0,1,-complex(ac*1000,0))],source_pu,tap)
        v=o['v']['sec'];return o['primary_va'].real/1000,abs(v[0]-v[1])
    hi=min(float(kva),5.,ei*(pv+available_dis))
    # Bound active power against actual voltage, not nameplate voltage alone.
    def margin(ac):return ac-CFG['inverter_current_a']*trial(ac)[1]/1000
    if hi>0 and margin(hi)>0:hi=brentq(margin,0,hi,xtol=1e-12)
    # Choose the local-supply boundary. Fail closed if power relation is not
    # monotone in the bracket; no silent alternate model or load clipping.
    probes=np.linspace(0,hi,5) if hi else [0.]
    pc=[trial(float(x))[0] for x in probes]
    require(all(b<=a+1e-9 for a,b in zip(pc,pc[1:])),'nonmonotone PCC bracket')
    require(pc[0]>=-1e-8,'negative load-only PCC')
    local=hi if pc[-1]>=0 else brentq(lambda x:trial(x)[0],0,hi,xtol=1e-12)
    direct=min(pv,local/ei);dis=max(0,local/ei-direct)
    require(dis<=available_dis+1e-9,'reserve discharge bound')
    rem=max(0,pv-direct)
    # Charge only after local service is supplied at PCC; otherwise spill
    # surplus DC if the AC device is binding. Never charge from grid.
    charge=min(rem,available_charge) if trial(local)[0]<=1e-8 else 0.
    extra=min(max(0,hi-local),ei*max(0,rem-charge)) if policy=='SURPLUS_EXPORT' and dis<=1e-10 else 0.
    ac=local+extra;spill=max(0,pv+dis-charge-ac/ei)
    out=evaluate(kva,edges,loads,n,soc,pv,charge,dis,ac,spill,daylight=pv>0,policy=policy,source_pu=source_pu,tap=tap,dt=dt)
    prohibited={'PCC_EXPORT','BATTERY_EXPORT','CHARGE_WHILE_IMPORTING','INVERTER_AC_LIMIT'}
    require(not prohibited.intersection(out['violations']),'controller port/policy violation')
    if dis>1e-10:require(out['soc_after_kwh']>=cap*reserve-1e-8,'reserve crossing')
    return dict(**out,soc_before_kwh=soc,pv_dc_kw=pv,charge_dc_kw=charge,discharge_dc_kw=dis,ac_kw=ac,curtail_dc_kw=spill,reserve=reserve,policy=policy,dt_h=dt)

def fixture_trajectory(kva,edges,states,n,soc,reserve,policy,source_pu=1,tap=0):
    """Explicitly bounded to synthetic <=48-step tests while science held."""
    require(not CFG['approval']['annual_science_authorized'],'fixture hold')
    require(0<len(states)<=48,'only bounded fixture chronology')
    rows=[]
    for loads,pv in states:
        o=step(kva,edges,loads,n,soc,pv,reserve,policy,source_pu,tap)
        rows.append(o);soc=o['soc_after_kwh']
    return rows

def fixture_periodic(kva,edges,states,n,reserve,policy):
    """Find a cyclic initial SOC for synthetic fixture, not annual execution."""
    cap=n*CFG['module_kwh'];start=cap*reserve
    for it in range(100):
        rows=fixture_trajectory(kva,edges,states,n,start,reserve,policy)
        end=rows[-1]['soc_after_kwh']
        if abs(end-start)<=1e-8:return rows,it+1
        start=end
    raise RuntimeError('fixture cyclic initialization not converged')
