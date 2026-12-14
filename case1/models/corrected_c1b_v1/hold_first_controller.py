"""HOLD-first bounded current-hour active-power correction. No future inputs."""
from er54g_annual_release import hold,strict,engineering,P_MAX,CH_MAX,DIS_MAX,CAP,ETA,EB,check
from course_release_search import choose

def device(v,p):
    from er54g_annual_release import DEV,MODEL
    return v is not None and v['primary_kw']>=-1e-8 and v['u1_current_a']<=DEV[MODEL][1]+1e-8 and (p<=1e-9 or 211.2<v['u1_ll_v']<264)

def nearest(h,cap,test):
    if test(h):return h
    candidates=[]
    if h>1e-10:
        delta,why=choose(h,lambda x:test(h-x))
        p=h-delta
        if test(p):candidates.append(p)
    if cap-h>1e-10:
        delta,why=choose(cap-h,lambda x:test(h+x))
        p=h+delta
        if test(p):candidates.append(p)
    return min(candidates,key=lambda p:(abs(p-h),p)) if candidates else None

def decision(s,pv,d,r,trial):
    _,h,hd,hc,hdis,_=hold(s,pv,d,r)
    # No extra daylight discharge beyond HOLD; nighttime may release to physical floor.
    cap=h if pv>1e-9 else max(h,min(d,P_MAX,ETA*DIS_MAX,ETA*EB*max(0.,s-.2*CAP)))
    if strict(trial(h),h):p,reason=h,0
    else:
        p=nearest(h,cap,lambda x:strict(trial(x),x))
        if p is not None:reason=1
        else:
            p=nearest(h,cap,lambda x:engineering(trial(x),x))
            if p is not None:reason=2
            else:
                p=nearest(h,cap,lambda x:device(trial(x),x))
                if p is not None:reason=3
                else:p,reason=0.,4
    direct=min(pv,p/ETA);dis=max(0.,p/ETA-direct)
    # Conservative curtailment accounting: do not introduce a new charge strategy.
    # Retain original PV-only planned charging if feasible; unused DC spills.
    ch=min(hc,max(0.,pv-direct),CH_MAX,max(0.,CAP-s)/EB) if dis<=1e-10 else 0.
    end=s+EB*ch-dis/EB;curt=max(0.,pv-direct-ch)
    check(.2*CAP-1e-8<=end<=CAP+1e-8 and 0<=p<=cap+1e-8 and p<=min(d,P_MAX)+1e-8 and dis<=DIS_MAX+1e-8 and ch<=CH_MAX+1e-8 and ch*dis==0,'physical cap')
    if pv>1e-9:check(dis<=max(0.,s-CAP*r)*EB+1e-8,'daytime reserve')
    check(not strict(trial(h),h) or strict(trial(p),p),'strict regression')
    check(not engineering(trial(h),h) or engineering(trial(p),p),'engineering regression')
    check(device(trial(p),p) or (p==0. and reason==4),'active device guard')
    return end,p,direct,ch,dis,curt,reason,h,cap

def fixtures():
    check(nearest(2.,3.,lambda x:True)==2.,'keep HOLD')
    q=nearest(2.,2.,lambda x:x<=1.);check(.99<=q<=1.,'down')
    q=nearest(1.,3.,lambda x:x>=2.);check(2.<=q<2.01,'up')
    check(nearest(1.,3.,lambda x:False) is None,'unresolved')
    q=nearest(2.,4.,lambda x:x<=1. or x>=3.);check(.99<=q<=1.,'tie prefer lower')
    return 5
