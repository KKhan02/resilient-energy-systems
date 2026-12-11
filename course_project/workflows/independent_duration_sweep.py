"""Offline extension of qualified CR08C2a energy-only replay, not island AC.
Usage: python duration_sweep.py ZIP_DIR AUDIT_CSV OUTPUT_DIR
Authenticated against the previously independently verified member hashes.
"""
import sys, pathlib, hashlib, json, zipfile, io
import numpy as np
import pandas as pd
DURS=(4,8,12,24,48,72)
ETA_INV=.95; ETA_BAT=np.sqrt(.95); TOL=1e-8

def replay(d,g,s,modules,kva):
    n=len(d); starts=np.arange(n); soc=s.copy(); ens=np.zeros(n); dem=np.zeros(n); first=np.full(n,72,dtype=int); full=np.zeros(n,dtype=int)
    port=min(2.24*modules,{3:3.,5:5.376}[kva]); floor=.229*modules; cap=4.325*modules
    out={}
    for k in range(max(DURS)):
        m=n-k; dv=d[k:]; pv=g[k:]; prev=soc[:m]
        direct=np.minimum(pv,np.minimum(dv,kva)/ETA_INV)
        charge=np.minimum(np.minimum(np.maximum(0,pv-direct),port),np.maximum(0,cap-prev)/ETA_BAT)
        withdraw=np.minimum(np.minimum(port,np.maximum(0,prev-floor)),np.maximum(0,np.minimum(dv,kva)-direct*ETA_INV)/(ETA_INV*ETA_BAT))
        local=direct*ETA_INV+withdraw*ETA_BAT*ETA_INV
        lost=np.maximum(0,dv-local)
        soc[:m]=prev+charge*ETA_BAT-withdraw
        assert np.isfinite(soc[:m]).all() and soc[:m].min()>=floor-TOL and soc[:m].max()<=cap+TOL
        assert np.max(np.abs(local+lost-dv))<TOL
        ens[:m]+=lost; dem[:m]+=dv; first[:m][(first[:m]==72)&(lost>TOL)]=k; full[:m]+=lost<=TOL
        if k+1 in DURS:
            h=k+1; out[h]=dict(demand=dem[:m].copy(),ens=ens[:m].copy(),prefix=np.minimum(first[:m],h).copy(),full=full[:m].copy(),end=soc[:m].copy())
    return out

def scalar(d,g,s,b,kva):
    port=min(2.24*b,{3:3.,5:5.376}[kva]); floor=.229*b; cap=4.325*b
    total=0.; lost=[]
    for dv,pv in zip(d,g):
        direct=min(pv,min(dv,kva)/ETA_INV); charge=min(max(0,pv-direct),port,max(0,cap-s)/ETA_BAT)
        w=min(port,max(0,s-floor),max(0,min(dv,kva)-direct*ETA_INV)/(ETA_INV*ETA_BAT))
        lost.append(max(0,dv-direct*ETA_INV-w*ETA_BAT*ETA_INV)); s+=charge*ETA_BAT-w
    return sum(lost),next((i for i,x in enumerate(lost) if x>TOL),len(lost)),sum(x<=TOL for x in lost),s

def stats(e,h):
    d=e['demand']; ens=e['ens']; full=e['full']==h; prefix=e['prefix']
    return dict(starts=len(d),mean_gfl_ens_kwh=d.mean(),mean_gfm_ens_kwh=ens.mean(),mean_avoided_ens_kwh=(d-ens).mean(),gfm_served_pct=100*(d-ens).sum()/d.sum(),gfm_full_events=int(full.sum()),gfm_full_pct=100*full.mean(),gfm_mean_full_prefix_h=prefix.mean(),gfm_worst_prefix_h=int(prefix.min()),gfm_p95_ens_kwh=np.quantile(ens,.95),gfm_max_ens_kwh=ens.max())

def main():
    root,audit,out=map(pathlib.Path,sys.argv[1:]); out.mkdir(exist_ok=True,parents=True)
    auth=pd.read_csv(audit); assert len(auth)==100 and auth.member_sha256.nunique()==100
    cache={}; territory=[]; checks=0; ars=[]; month=[]
    for name,group in auth.groupby('archive'):
        zpath=root/name; ars.append(dict(archive=name,sha256=hashlib.sha256(zpath.read_bytes()).hexdigest()))
        with zipfile.ZipFile(zpath) as z:
            assert z.testzip() is None
            m=json.loads(z.read('case_manifest.json'))
            for _,r in group.iterrows():
                raw=z.read(r.variant+'.csv'); sha=hashlib.sha256(raw).hexdigest(); assert sha==r.member_sha256==m['member_sha256'][r.variant+'.csv']; assert (m['cohort'],m['geometry'],m['condition'])==(r.cohort,r.geometry,r.condition)
                f=pd.read_csv(io.BytesIO(raw),usecols=['demand_kw','pv_dc_available_kw','soc_start_kwh','timestamp_lst']); assert len(f)==8760 and pd.DatetimeIndex(pd.to_datetime(f.timestamp_lst)).equals(pd.date_range('2025-01-01',periods=8760,freq='h'))
                kva=3 if r.cohort.endswith('113699') else 5
                modules={'A0_106039':3,'A1_106039':1,'A0_94022':2,'A1_94022':3,'A0_113699':2,'A1_113699':1,'A0_85398':3,'A1_85398':3,'SHARED_92395':3}[r.cohort] if r.variant.startswith('BESS') else 0
                d,g,s=(f[k].to_numpy(float) for k in ['demand_kw','pv_dc_available_kw','soc_start_kwh']); assert np.isfinite(np.array([d,g,s])).all(); assert s.min()>=.229*modules-TOL and s.max()<=4.325*modules+TOL
                key=(r.cohort,r.geometry,r.condition,r.variant); assert key not in cache
                result=replay(d,g,s,modules,kva); cache[key]=result
                for h,e in result.items():
                    for i in sorted({0,len(e['ens'])-1,int(np.argmax(e['ens'])),int(np.argmin(e['ens'])),int(np.argmax(s[:len(e['ens'])])),int(np.argmin(s[:len(e['ens'])]))}):
                        vals=scalar(d[i:i+h],g[i:i+h],s[i],modules,kva); want=(e['ens'][i],e['prefix'][i],e['full'][i],e['end'][i]); assert np.allclose(vals,want,rtol=0,atol=1e-7),(key,h,i,vals,want); checks+=1
                    territory.append(dict(cohort=r.cohort,geometry=r.geometry,condition=r.condition,variant=r.variant,modules=modules,kva=kva,duration_h=h,source_member_sha256=sha,**stats(e,h)))
    assert len(cache)==100 and len(ars)==20
    portfolios=[]
    for assignment in ['A0','A1']:
        for geometry in ['star','mst']:
            for condition in ['REFERENCE','SEVERE']:
                for variant in ['GRID_ONLY','PV_ONLY_EXPORT','PV_ONLY_ZERO','BESS_EXPORT','BESS_ZERO']:
                    ks=[k for k in cache if k[2:]==(condition,variant) and (k[0].startswith(assignment+'_') or (k[0]=='SHARED_92395' and k[1]==geometry))]; assert len(ks)==5
                    for h in DURS:
                        es=[cache[k][h] for k in ks]; d=sum(e['demand'] for e in es); ens=sum(e['ens'] for e in es); full=np.logical_and.reduce([e['full']==h for e in es]); prefix=np.minimum.reduce([e['prefix'] for e in es]); e=dict(demand=d,ens=ens,full=np.where(full,h,0),prefix=prefix)
                        portfolios.append(dict(assignment=assignment,geometry=geometry,condition=condition,variant=variant,duration_h=h,**stats(e,h)))
    t=pd.DataFrame(territory); p=pd.DataFrame(portfolios); assert len(t)==600 and len(p)==240
    t.to_csv(out/'territory_duration.csv',index=False,float_format='%.10g'); p.to_csv(out/'portfolio_duration.csv',index=False,float_format='%.10g')
    # Smaller export for human review and transfer.
    p.query("geometry=='star' and variant=='BESS_EXPORT'").to_csv(out/'bess_star_duration.csv',index=False,float_format='%.10g')
    (out/'receipt.json').write_text(json.dumps(dict(status='EXECUTED_OFFLINE_CONDITIONAL_ENERGY_ONLY',durations=list(DURS),archives=ars,source_members=len(cache),territory_rows=len(t),portfolio_rows=len(p),trajectory_events=int(t.starts.sum()),scalar_parity_checks=checks,new_AC=0,new_LP=0,limitations='Independent nonwrapping starts, actual pre-hour SOC; ideal energized GFM, no post-outage recovery, no actual outage probability, no AC/dynamic/protection validation. GFL with no forming source has no local AC supply. No changes to frozen models.'),indent=2)+'\n')
    print(p.query("geometry=='star' and variant=='BESS_EXPORT'")[['assignment','condition','duration_h','starts','mean_gfl_ens_kwh','mean_gfm_ens_kwh','gfm_served_pct','gfm_full_events','gfm_mean_full_prefix_h']].to_string(index=False)); print('scalar checks',checks,'events',int(t.starts.sum()))
if __name__=='__main__':main()
