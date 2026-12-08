"""Analytical cyclic battery feasibility under existing fixed PV-first policy."""
import numpy as np
import pandas as pd
from collections import deque
from course_dispatch import req
def max_circular_deficit(x):
    # Max sum over any circular interval of length <= N; exact O(N).
    n=len(x);p=np.r_[0.,np.cumsum(np.tile(x,2))]
    q=deque([0]);best=0.;start=end=0
    for j in range(1,2*n+1):
        while q and q[0]<j-n:q.popleft()
        if q:
            i=q[0];delta=p[j]-p[i]
            if delta>best:best=float(delta);start=i;end=j
        if j<n:
            while q and p[q[-1]]>=p[j]:q.pop()
            q.append(j)
    return best,start,end
def diagnose(demand,pv,panels,kva,bounds,device_port):
    d=demand.to_numpy(float);av=pv.to_numpy(float)*panels*.435
    eta=.95;eb=np.sqrt(.95)
    q=d*np.sqrt(1/.98**2-1);pcc=np.sqrt(np.maximum(0,kva*kva-q*q))
    direct=np.minimum(d,np.minimum(kva,av*eta))
    lo=np.maximum(bounds.p_min_kw.to_numpy(float),d-pcc)
    hi=np.minimum(bounds.p_max_kw.to_numpy(float),np.minimum(d,kva))
    required=np.maximum(0,lo-direct)/(eta*eb)
    surplus=np.maximum(av-np.minimum(d,kva)/eta,0)
    rows=[]
    for b in range(1,17):
        port=min(2.24*b,device_port)
        charge=np.minimum(surplus,port)*eb
        net=required-charge
        maximum,start,end=max_circular_deficit(net)
        # When direct exceeds demand, no mandatory discharge; existing export policy can curtail.
        point_bad=(q>kva+1e-8)|(required>port+1e-8)|(lo>hi+1e-8)
        total=float(net.sum());capacity=4.096*b
        ok=not point_bad.any() and total<=1e-8 and maximum<=capacity+1e-8
        rows.append({"modules":b,"nominal_kwh":5.12*b,"usable_window_kwh":capacity,"battery_port_kw":port,
          "mandatory_withdrawal_kwh":float(required.sum()),"max_charge_to_store_kwh":float(charge.sum()),
          "annual_net_required_kwh":total,"max_circular_deficit_kwh":maximum,"capacity_shortfall_kwh":max(0,maximum-capacity),
          "critical_start":str(demand.index[start%len(d)]),"critical_end_inclusive":str(demand.index[(end-1)%len(d)]) if end>start else None,
          "critical_interval_hours":end-start,"point_power_or_bound_violations":int(point_bad.sum()),"analytically_feasible":bool(ok)})
    return pd.DataFrame(rows)
