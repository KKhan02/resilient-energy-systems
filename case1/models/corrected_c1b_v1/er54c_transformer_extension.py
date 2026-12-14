"""Additive, conditional 10 kVA historical GM02 candidate; no scaling from 5 kVA."""
import hashlib,io,math,subprocess
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
BASE='case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/'
def signed(path,sha):
    b=subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
    if hashlib.sha256(b).hexdigest()!=sha:raise ValueError('10 kVA evidence hash '+path)
    return b
@lru_cache(maxsize=3)
def params(beta=.8):
    if beta not in (.4,.8,1.2):raise ValueError('beta')
    a=pd.read_csv(io.BytesIO(signed(BASE+'foundation_audit/FA2_3_TRANSFORMER_CANDIDATES.csv','7c9d56ca87e85d4c1b83d5dc5d243c11a316f2cc7343121c7f2ef8be0fc0aa9e')))
    t=signed(BASE+'P2_FOUNDATION_CORRECTION.md','fb3f94337182b4b2613d4837ef4a011ef630fb9042897e57291864780f91afad').decode()
    if '140W/no-load50W' not in t or 'i0 2.5 for5/10kVA' not in t:raise ValueError('rating-specific evidence missing')
    q=a[(a.rating_kva==10)&(a.source_status=='GM02_reference')]
    if len(q)!=1:raise ValueError('rating identity')
    q=q.iloc[0];S=10000.;pc=float(q.pc_w);p0=float(q.p0_w);vk=float(q.vk_pct)
    np.testing.assert_array_equal([pc,p0,vk],[140.,50.,3.])
    r=100*pc/S;x=math.sqrt(vk**2-r**2);rh=r/2;rl=r;xlt=beta*x;xh=x-xlt/4;xl=xlt/2;xhl=xh+xl;zb=120**2/S
    np.testing.assert_allclose([r,x,rh,rl],[q.r_pct,q.x_pct,q.rH_pct,q.rL1_pct],rtol=0,atol=1e-12)
    if beta==.8:np.testing.assert_allclose([xhl,xlt],[q.xHL_pct,q.xLT_pct],rtol=0,atol=1e-12)
    zself=zb*complex(rh+rl,xhl)/100;zmut=zb*complex(rh,xh)/100
    z=np.array([[zself,-zmut],[-zmut,zself]])
    I=S/240;q0=math.sqrt((S*.025)**2-p0**2)
    np.testing.assert_allclose([2*I**2*(zself+zmut).real,abs(zself+zmut)*I/120*100],[pc,vk],rtol=0,atol=1e-10)
    ex=dict(rating_kva=10,source='GM02_reference',P0_W=p0,Q0_var=q0,noload_pct=100*p0/S,imag_pct=100*q0/S,Ihalf_A=I,Iprimary_rated_A=S/7621)
    row=dict(rating_kva=10,source='GM02_reference',beta=beta,Rself_ohm=zself.real,Rmut_ohm=zmut.real,Xself_ohm=zself.imag,Xmut_ohm=zmut.imag,balanced_copper_W=pc,single_leg_copper_W=I**2*zself.real)
    z.setflags(write=False)
    return z,ex,row
