"""Single-step coupled electrical/DC feasibility evaluator. No annual entry point.
Explicit dispatch commands, not a causal optimizer or a field controller.
"""
from kernel import *
def evaluate(kva,edges,house_loads,modules,soc,pv,charge,discharge,ac,curtail,q=0.,daylight=True,policy='SURPLUS_EXPORT',source_pu=1,tap=0,dt=1):
    require(policy in ('SURPLUS_EXPORT','MATCHED_ZERO_EXPORT'),'export policy')
    require(all(b==2 and a in (0,1) and s.real>=0 for _,a,b,s in house_loads),'whole-house loads')
    after=dc_step(kva,modules,soc,pv,charge,discharge,ac,curtail,dt)
    out=solve(kva,edges,house_loads+[('sec',0,1,-complex(ac*1000,q*1000))],source_pu,tap)
    root=out['v']['sec'];vll=abs(root[0]-root[1]);grid=out['primary_va'].real/1000
    violations=list(out['violations'])
    # Full connected-conductor voltage screen, including unloaded ends and source.
    nodes={'sec':(0,1,2)}|{ch:ids for _,ch,ids,_,_ in edges}
    volt={}
    for n,ids in nodes.items():
        v=out['v'][n]
        for j in ids:
            if j==2:continue
            u=abs(v[j]-v[2]);volt[f'{n}:L{j+1}']=u
            if not 114<=u<=126:violations.append(f'ALL_NODE_VOLTAGE:{n}:L{j+1}')
        if len(ids)==3:
            u=abs(v[0]-v[1]);volt[f'{n}:LL']=u
            if not 228<=u<=252:violations.append(f'ALL_NODE_VOLTAGE:{n}:LL')
    if not inverter_limit(kva,vll,ac*1000,q*1000,daylight):violations.append('INVERTER_AC_LIMIT')
    if policy=='MATCHED_ZERO_EXPORT' and grid< -1e-8:violations.append('PCC_EXPORT')
    if discharge>1e-10 and grid< -1e-8:violations.append('BATTERY_EXPORT')
    # Charge only after local load served; do not allow charge while importing.
    if charge>1e-10 and grid>1e-8:violations.append('CHARGE_WHILE_IMPORTING')
    load=sum(s.real for _,_,_,s in house_loads)/1000
    loss=(out['coil_w']+out['line_w']+out['excitation_w'])/1000
    residual=grid+ac-load-loss
    require(abs(residual)<=.002,'full-system AC balance')
    return dict(soc_after_kwh=after,pcc_kw=grid,import_kw=max(grid,0),export_kw=max(-grid,0),load_kw=load,loss_kw=loss,ac_balance_kw=residual,dc_balance_kw=pv+discharge-charge-ac/CFG['eta_inverter']-curtail,vll_v=vll,voltages_v=volt,half_a=out['half_a'].tolist(),neutral_a={ch:float(abs(i[2])) for ch,i in out['branch'].items()},violations=sorted(set(violations)),feasible=not violations)
