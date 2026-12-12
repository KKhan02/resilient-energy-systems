"""FA2.13 static candidate fixtures only; no annual PV/dispatch/AC run.
Python NumPy/SciPy. De Soto-style temperature/irradiance relationships,
fitted to rounded STC and local Voc slope; not vendor inverter model."""
import numpy as np
from scipy.optimize import least_squares, brentq, minimize_scalar
VMP,IMP,VOC,ISC=33.04,13.17,39.33,14.22
ALPHA=ISC*.0005; BETA=-VOC*.0023
K=8.617333262145e-5; TREF=298.15

def params(z,g,t):
    il,io,rs,rsh,a=np.exp(z); T=t+273.15; eg=1.121*(1-.0002677*(T-TREF))
    return (g/1000*(il+ALPHA*(T-TREF)),io*(T/TREF)**3*np.exp(1.121/(K*TREF)-eg/(K*T)),rs,rsh*1000/g,a*T/TREF)

def f(i,v,p):
    il,io,rs,rsh,a=p
    return il-i-io*np.expm1((v+i*rs)/a)-(v+i*rs)/rsh

def residual(z):
    p=params(z,1000,25); il,io,rs,rsh,a=p
    e=io*np.exp((VMP+IMP*rs)/a)/a+1/rsh
    return [f(ISC,0,p),f(0,VOC,p),f(IMP,VMP,p),IMP-VMP*e/(1+rs*e),f(0,VOC+BETA*.1,params(z,1000,25.1))/.1]

def fit():
    ans=least_squares(residual,np.log([14.25,1e-10,.15,300,1.5]),bounds=(np.log([10,1e-18,.00001,1,.3]),np.log([25,.01,2,1e6,5])),xtol=1e-13,ftol=1e-13,gtol=1e-13,max_nfev=10000)
    if max(abs(np.array(residual(ans.x))))>1e-5: raise ValueError('fit failed')
    return ans.x

def state(z,g,t):
    p=params(z,g,t); il=p[0]; voc=brentq(lambda v:f(0,v,p),0,100)
    def current(v):
        if v>=voc:return 0.
        return brentq(lambda i:f(i,v,p),0,il+1e-6)
    mp=minimize_scalar(lambda v:-v*current(v),bounds=(0,voc),method='bounded',options={'xatol':1e-10})
    return voc,current(0),mp.x,current(mp.x),current

def tracker(n,z,g,t):
    if not n:return (0.,'unused')
    voc,isc,vmp,imp,i=state(z,g,t)
    if n*voc>=500 or isc>22:return (None,'electrical limit')
    lo=150/n; hi=min(425/n,voc)
    if hi<=lo or n*voc<125:return (0.,'no tracking window')
    if i(hi)>13:return (0.,'no current-feasible tracking point')
    if i(lo)>13:lo=brentq(lambda v:i(v)-13,lo,hi)
    v=min(max(vmp,lo),hi)
    return (n*v*i(v),'partial envelope' if n*v<300 else 'full range')

if __name__=='__main__':
    z=fit()
    print('fit',np.exp(z),residual(z))
    for g,t in [(1000,25),(800,45),(1000,65),(200,25),(1000,10)]:
        v,isc,vm,im,_=state(z,g,t)
        print(g,t,'module',v,isc,vm,im,vm*im)
        for a,b in [(6,6),(5,7),(4,8),(12,0),(7,0),(3,4),(1,6),(2,5)]:
            x=tracker(a,z,g,t);y=tracker(b,z,g,t)
            print(a,b,x,y,None if x[0] is None or y[0] is None else x[0]+y[0])
