"""Conditional 120/240 V closed-metallic-return kernel. Static fixtures only.
No annual entry point. Explicit neutral, no earth-current or fault interpretation.
"""
from pathlib import Path
import csv,json,math
import numpy as np
from scipy.optimize import brentq, minimize_scalar
HERE=Path(__file__).resolve().parent
CFG=json.loads((HERE/'config.json').read_text())
K=2*math.pi*CFG['frequency_hz']*2e-7*1000
B=np.array([[1.,0.],[0.,1.],[-1.,-1.]])
D=np.diag([1.,-1.])
def require(ok,msg):
    if not ok: raise ValueError(msg)
def table(name):
    with (HERE/'inputs'/name).open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def one(rows,**filters):
    hit=[r for r in rows if all(str(r[k])==str(v) or (isinstance(v,(int,float)) and float(r[k])==v) for k,v in filters.items())]
    require(len(hit)==1,'missing or ambiguous parameter '+str(filters))
    return hit[0]
def primitive(r,g,d):
    r,g,d=np.asarray(r),np.asarray(g),np.asarray(d)
    require(np.all(r>0) and np.all(g>0) and d.shape==(len(r),len(r)),'invalid geometry')
    x=np.zeros_like(d,dtype=float)
    for i in range(len(r)):
        for j in range(len(r)):
            if i==j:x[i,j]=K*np.log(1/g[i])
            else:
                require(d[i,j]>0,'invalid spacing')
                x[i,j]=K*np.log(1/d[i,j])
    return np.diag(r)+1j*x
def aac(gauge,temp=75,spacing=1):
    r=one(table('FA2_9_LOOP_CANDIDATES.csv'),phase=gauge,temp_C=temp,spacing_factor=spacing)
    f=lambda k:float(r[k])
    p,n=f('gmr_phase_mm')/1000,f('gmr_neutral_mm')/1000
    a,b=f('d12_mm')/1000,f('d1n_mm')/1000
    z=primitive([f('r_phase_ohm_km')]*2+[f('r_neutral_ohm_km')],[p,p,n],[[0,a,b],[a,0,b],[b,b,0]])
    expected=np.array([[complex(f('r_loop_self'),f('x_loop_self')),complex(f('r_loop_mutual'),f('x_loop_mutual'))],[complex(f('r_loop_mutual'),f('x_loop_mutual')),complex(f('r_loop_self'),f('x_loop_self'))]])
    np.testing.assert_allclose(B.T@z@B,expected,rtol=1e-8,atol=1e-9)
    return z
def acsr(neutral='ACSR2',spacing=.3):
    r=one(table('FA2_12_ACSR_LOOP_CANDIDATES.csv'),neutral_hypothesis=neutral,spacing_m=spacing)
    f=lambda k:float(r[k])
    z=primitive([f('phase_R75_proxy_ohm_km')]*2+[f('neutral_R75_proxy_ohm_km')],[f('effective_phase_GMR_m')]*2+[f('effective_neutral_GMR_m')],[[0,2*spacing,spacing],[2*spacing,0,spacing],[spacing,spacing,0]])
    expected=np.array([[complex(f('loop_Rself_ohm_km'),f('loop_Xself_ohm_km')),complex(f('loop_Rmut_ohm_km'),f('loop_Xmut_ohm_km'))],[complex(f('loop_Rmut_ohm_km'),f('loop_Xmut_ohm_km')),complex(f('loop_Rself_ohm_km'),f('loop_Xself_ohm_km'))]])
    np.testing.assert_allclose(B.T@z@B,expected,rtol=1e-8,atol=1e-10)
    return z
def service(temp=75,neutral_ratio=1,x_factor=1):
    require(temp in (20,75,90) and neutral_ratio in (1,1.1,1.25) and x_factor in (.5,1,2),'unapproved service sensitivity')
    r=CFG['service_r20_ohm_km']*(1+CFG['service_alpha']*(temp-20))
    x=CFG['service_xloop_ohm_km']*x_factor/2
    return np.diag([r+1j*x,r*neutral_ratio+1j*x])
def transformer(kva,beta=.8,source=None):
    if source is None:source={3:'CENS2015_secondary_proxy',5:'GM02_reference'}[kva]
    r=one(table('FA2_10_WINDING_MATRIX.csv'),rating_kva=kva,source=source,beta=beta)
    ex=one(table('FA2_10_EXCITATION.csv'),rating_kva=kva,source=source)
    f=lambda k:float(r[k])
    z=np.array([[complex(f('Rself_ohm'),f('Xself_ohm')),complex(f('Rmut_ohm'),f('Xmut_ohm'))],[complex(f('Rmut_ohm'),f('Xmut_ohm')),complex(f('Rself_ohm'),f('Xself_ohm'))]])
    return D@z@D,ex,r
def terminal_current(v,a,b,s):
    if s==0:return np.zeros(3,complex)
    require(abs(v[a]-v[b])>1e-6,'zero terminal voltage')
    i=np.conj(s/(v[a]-v[b])); out=np.zeros(3,complex);out[a]=i;out[b]=-i
    return out
def solve(kva,edges,loads,source_pu=1,tap=0):
    """Edges (parent, child, conductor indices, total primitive ohm, ampacity).
    Loads (node, from, to, complex VA); negative consumption is injection.
    Fixed point backward-forward sweep; no fallback or curtailment.
    """
    require(source_pu in (.97,1,1.03) and tap in (-1,0,1),'unapproved source/tap')
    zt,ex,_=transformer(kva)
    E=120*source_pu/(1+.025*tap); ideal=np.array([E,-E,0],complex)
    nodes={'sec':{0,1,2}}; parents={}
    for parent,child,ids,z,cap in edges:
        require(parent in nodes and child not in nodes and set(ids)<=nodes[parent] and 2 in ids and len(ids) in (2,3) and len(set(ids))==len(ids),'not rooted ordered radial or missing neutral')
        require(z.shape==(len(ids),len(ids)) and np.all(np.diag(z.real)>0) and cap>0,'invalid impedance')
        nodes[child]=set(ids);parents[child]=parent
    for node,a,b,s in loads:
        require(node in nodes and a in nodes[node] and b in nodes[node] and a!=b and np.isfinite(s),'invalid load connection')
    v={n:ideal.copy() for n in nodes}
    for iteration in range(500):
        currents={n:np.zeros(3,complex) for n in nodes}
        for n,a,b,s in loads:currents[n]+=terminal_current(v[n],a,b,s)
        branch={}
        for parent,child,ids,z,cap in reversed(edges):
            i=currents[child].copy()
            require(abs(i.sum())<1e-8 and all(abs(i[j])<1e-8 for j in set(range(3))-set(ids)),'metallic return KCL')
            branch[child]=i;currents[parent]+=i
        ir=currents['sec'];require(abs(ir.sum())<1e-8,'source KCL')
        nxt={'sec':ideal.copy()};nxt['sec'][:2]-=zt@ir[:2]
        for parent,child,ids,z,cap in edges:
            nxt[child]=nxt[parent].copy();ix=list(ids);nxt[child][ix]-=z@branch[child][ix]
        err=max(max(abs(nxt[n][list(nodes[n])]-v[n][list(nodes[n])])) for n in nodes)
        v=nxt
        if err<1e-10:break
    else:raise RuntimeError('NONCONVERGED')
    coil=float(np.vdot(ir[:2],zt@ir[:2]).real)
    line=sum(float(np.vdot(branch[ch][list(ids)],z@branch[ch][list(ids)]).real) for _,ch,ids,z,_ in edges)
    delivered=sum(s for _,_,_,s in loads)
    input_va=np.dot(ideal,np.conj(ir))
    p0=float(ex['P0_W'])*source_pu**2;q0=float(ex['Q0_var'])*source_pu**2
    primary_va=input_va+complex(p0,q0)
    primary_i=abs(primary_va)/(7621*source_pu)
    half=abs(ir[:2]);limit=kva*1000/240
    violations=[]
    if max(half)>limit+1e-8:violations.append('HALF_WINDING')
    if primary_i>kva*1000/7621+1e-8:violations.append('PRIMARY_CURRENT')
    for _,ch,ids,z,cap in edges:
        if max(abs(branch[ch][list(ids)]))>cap+1e-8:violations.append('CONDUCTOR:'+ch)
    for n,a,b,s in loads:
        if b==2 and a!=2 and s.real>0 and not 114<=abs(v[n][a]-v[n][b])<=126:violations.append('VOLTAGE:'+n)
    return dict(v=v,branch=branch,root_i=ir,coil_w=coil,line_w=line,excitation_w=p0,primary_va=primary_va,primary_a=primary_i,half_a=half,violations=violations,p_balance_w=float(input_va.real-delivered.real-coil-line),iterations=iteration+1)
def inverter_limit(kva,vll,p,q,daylight):
    require(kva in (3,5) and vll>0,'invalid inverter boundary')
    return abs(p)<=5000+1e-9 and abs(complex(p,q))<=min(kva*1000,CFG['inverter_current_a']*vll)+1e-9 and (daylight or abs(q)<1e-9)
def dc_step(kva,n,soc,pv,charge,discharge,ac,curtail,dt=1):
    """kW at DC terminals, kWh physical store. Explicit nonnegative flows.
    ac is active output kW. No grid charge; no simultaneous charge/discharge."""
    require(kva in (3,5) and isinstance(n,int) and 0<=n<=16 and dt>0,'invalid DC inputs')
    vals=np.array([soc,pv,charge,discharge,ac,curtail,dt]);require(np.all(np.isfinite(vals)) and np.all(vals>=0),'negative/nonfinite flow')
    cap=n*CFG['module_kwh'];floor=cap*CFG['soc_floor']
    port=min(n*CFG['module_current_a']*CFG['battery_v_min']/1000,CFG['port_current_a']*CFG['battery_v_min']/1000,3 if kva==3 else float('inf'))
    require(floor-1e-9<=soc<=cap+1e-9 and pv<=CFG['pv_port_kw']+1e-9 and max(charge,discharge)<=port+1e-9 and min(charge,discharge)<1e-10 and charge<=pv+1e-9 and ac<=kva+1e-9,'DC/SOC limit')
    residual=pv+discharge-charge-ac/CFG['eta_inverter']-curtail
    require(abs(residual*dt)<=1e-8,'DC balance')
    after=soc+dt*(charge*CFG['eta_battery']-discharge/CFG['eta_battery'])
    require(floor-1e-9<=after<=cap+1e-9,'SOC crossing')
    return after
def iv(g,t):
    require(g>0 and np.isfinite(g) and np.isfinite(t),'invalid IV state')
    il,io,rs,rsh,a=CFG['pv_fit'];T=t+273.15;require(T>0,'temperature')
    eg=1.121*(1-.0002677*(T-298.15));k=8.617333262145e-5
    il=g/1000*(il+14.22*.0005*(T-298.15));io*= (T/298.15)**3*math.exp(1.121/(k*298.15)-eg/(k*T));rsh*=1000/g;a*=T/298.15
    def f(i,v):return il-i-io*np.expm1((v+i*rs)/a)-(v+i*rs)/rsh
    voc=brentq(lambda v:f(0,v),0,100)
    def current(v):return 0. if v>=voc else brentq(lambda i:f(i,v),0,il+1e-6)
    mp=minimize_scalar(lambda v:-v*current(v),bounds=(0,voc),method='bounded',options={'xatol':1e-10})
    return voc,current(0),mp.x,current(mp.x),current
def tracker(n,g,t):
    require(isinstance(n,int) and n>=0 and g>=0,'invalid tracker')
    if n==0 or g==0:return 0.
    voc,isc,vmp,imp,i=iv(g,t)
    if n*voc>=500 or isc>22:raise ValueError('PV absolute limit')
    lo=150/n;hi=min(425/n,voc)
    if hi<=lo or n*voc<125 or i(hi)>13:return 0.
    if i(lo)>13:lo=brentq(lambda v:i(v)-13,lo,hi)
    v=min(max(vmp,lo),hi)
    return n*v*i(v)/1000
def pv_available(strings,g,t):
    require(len(strings)==2,'two trackers')
    return min(CFG['pv_port_kw'],sum(tracker(n,g,t) for n in strings))*CFG['pv_loss_factor']
