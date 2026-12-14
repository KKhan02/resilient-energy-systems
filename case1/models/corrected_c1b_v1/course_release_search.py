"""Exact pure search function and five fixtures from course FA5.4c, pinned 9883ac5f. No course hardware constants."""
def check(ok,msg):
    if not ok: raise AssertionError(msg)

def choose(limit,query):
    if query(0.):return 0.,1
    if limit<=1e-10:return 0.,2
    if query(limit):lo=0.;hi=limit
    else:
        lo=0.;hi=None
        for frac in (.25,.5,.75):
            x=limit*frac
            if query(x):hi=x;break
            lo=x
        if hi is None:return 0.,3
    for _ in range(8):
        mid=(lo+hi)/2
        if query(mid):hi=mid
        else:lo=mid
    check(query(hi),"chosen support not feasible")
    return hi,4

def selftest():
    check(choose(2.,lambda p:True)==(0.,1),"safe")
    check(choose(0.,lambda p:False)==(0.,2),"empty")
    check(choose(2.,lambda p:False)==(0.,3),"adverse")
    x,r=choose(2.,lambda p:p>=.5)
    check(.5<=x<.51 and r==4,"threshold")
    x,r=choose(2.,lambda p:.5<=p<=1.)
    check(.5<=x<.51 and r==4,"interior feasible")
    return 5

