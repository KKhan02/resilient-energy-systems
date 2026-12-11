"""Extend frozen CR08B energy-only replay; bounded repeated-outage pilot.
Run: python extended_outages.py /mnt/data /mnt/data/course_extended_outages
Gap recovery uses CR05 PV-first HOLD rule at frozen reserve target, not original AC night-support replay.
"""
import sys,pathlib,hashlib,zipfile,json,io
import numpy as np,pandas as pd
root,out=map(pathlib.Path,sys.argv[1:]); out.mkdir(exist_ok=True)
sys.path.insert(0,str(root/'course_duration_sweep'))
import duration_sweep as old
N=8760; EI=.95; EB=np.sqrt(.95); TOL=1e-8; DURS=[72,96,120,168,240,336,720]; PAT=[(24,2,3),(24,6,3),(24,12,3),(24,24,3),(12,6,6)]
audit=pd.read_csv(root/'course_hourly_audit/independent_hourly_audit.csv'); auth=json.loads((root/'course_duration_sweep/receipt.json').read_text()); hashes={x['archive']:x['sha256'] for x in auth['archives']}
MOD={'A0_106039':3,'A1_106039':1,'A0_94022':2,'A1_94022':3,'A0_113699':2,'A1_113699':1,'A0_85398':3,'A1_85398':3,'SHARED_92395':3}; R60={'A0_106039','A1_106039','A0_94022','A1_94022','A1_113699'}
def run(d,g,s,b,k,r,durations=None,mask=None,hold=True):
    p=min(2.24*b,{3:3.,5:5.376}[k]); f=.229*b; c=4.325*b; normal=b*max(.229,4.325-(1-r)*5.12); soc=s.copy(); ens=np.zeros(N); dem=ens.copy(); full=ens.copy(); prefix=ens.copy(); failed=np.zeros(N,bool); imp=ens.copy(); gc=ens.copy(); gw=ens.copy(); result={}; total=max(durations) if mask is None else len(mask)
    for i in range(total):
        n=N-i; down=mask is None or mask[i]; active=f if down or not hold else normal; dv=d[i:]; pv=g[i:]; prev=soc[:n]; direct=np.minimum(pv,np.minimum(dv,k)/EI); ch=np.minimum(np.minimum(np.maximum(0,pv-direct),p),np.maximum(0,c-prev)/EB); w=np.minimum(np.minimum(p,np.maximum(0,prev-active)),np.maximum(0,np.minimum(dv,k)-direct*EI)/(EI*EB)); lost=np.maximum(0,dv-EI*(direct+w*EB)); ns=prev+ch*EB-w
        assert ns.min()>=f-TOL and ns.max()<=c+TOL and np.isfinite(ns).all(); soc[:n]=ns
        if down:
            ens[:n]+=lost; dem[:n]+=dv; full[:n]+=lost<=TOL; failed[:n]|=lost>TOL; prefix[:n]+=~failed[:n]
        else: imp[:n]+=lost; gc[:n]+=ch*EB; gw[:n]+=w
        if (mask is None and i+1 in durations) or (mask is not None and i+1==total): result[i+1]=np.stack([ens[:n],dem[:n],full[:n],prefix[:n],soc[:n],imp[:n],gc[:n],gw[:n]])
    return result

def scalar(d,g,s,b,k,r,mask,hold=True):
    p=min(2.24*b,{3:3.,5:5.376}[k]); f=.229*b; c=4.325*b; normal=b*max(.229,4.325-(1-r)*5.12); ens=dem=imports=chg=withdraw=0.; full=prefix=0; failed=False
    for dv,pv,down in zip(d,g,mask):
        direct=min(pv,min(dv,k)/EI); ch=min(max(0,pv-direct),p,max(0,c-s)/EB); floor=f if down or not hold else normal; w=min(p,max(0,s-floor),max(0,min(dv,k)-direct*EI)/(EI*EB)); loss=max(0,dv-EI*(direct+w*EB)); s+=ch*EB-w
        if down: dem+=dv; ens+=loss; full+=loss<=TOL; failed|=loss>TOL; prefix+=not failed
        else: imports+=loss; chg+=ch*EB; withdraw+=w
    return np.array([ens,dem,full,prefix,s,imports,chg,withdraw])
def stats(e,h): return old.stats(dict(ens=e[0],demand=e[1],full=e[2],prefix=e[3]),h)
def agg(es,h):
    a=np.sum(es,axis=0); a[2]=np.where(np.logical_and.reduce([e[2]==h for e in es]),h,0); a[3]=np.minimum.reduce([e[3] for e in es]); return a
def gapstats(a,z,b):
    return dict(starts=len(a[0]),mean_stagger_ens_kwh=a[0].mean(),mean_continuous_ens_kwh=b[0].mean(),mean_stagger_demand_kwh=a[1].mean(),mean_continuous_demand_kwh=b[1].mean(),stagger_served_pct=100*(1-a[0].sum()/a[1].sum()),continuous_served_pct=100*(1-b[0].sum()/b[1].sum()),mean_stagger_avoided_ens_kwh=(a[1]-a[0]).mean(),mean_continuous_avoided_ens_kwh=(b[1]-b[0]).mean(),mean_ens_change_stagger_minus_continuous_kwh=(a[0]-b[0]).mean(),pct_starts_lower_ens=100*(a[0]<b[0]-TOL).mean(),pct_starts_higher_ens=100*(a[0]>b[0]+TOL).mean(),stagger_full_events=int((a[2]==72).sum()),continuous_full_events=int((b[2]==72).sum()),mean_gap_grid_import_kwh=a[5].mean(),mean_gap_pv_charge_store_kwh=a[6].mean(),mean_gap_withdrawal_store_kwh=a[7].mean(),mean_gap_net_store_gain_kwh=(a[6]-a[7]).mean(),mean_floor_gap_ens_kwh=z[0].mean(),mean_hold_ens_benefit_vs_floor_gap_kwh=(z[0]-a[0]).mean())
def main():
    cache={}; gaps={}; terr=[]; st=[]; checks=0; nmem=0; prev=pd.read_csv(root/'course_duration_sweep/territory_duration.csv').query('duration_h==72').set_index(['cohort','geometry','condition','variant']); maxdelta=0.; npar=0
    for name,group in audit.groupby('archive'):
        zpath=root/name; assert hashlib.sha256(zpath.read_bytes()).hexdigest()==hashes[name]
        with zipfile.ZipFile(zpath) as z:
            man=json.loads(z.read('case_manifest.json'))
            for row in group.itertuples():
                raw=z.read(row.variant+'.csv'); sha=hashlib.sha256(raw).hexdigest(); assert sha==row.member_sha256==man['member_sha256'][row.variant+'.csv']; key=(row.cohort,row.geometry,row.condition,row.variant); assert key[:3]==(man['cohort'],man['geometry'],man['condition']); nmem+=1
                df=pd.read_csv(io.BytesIO(raw),usecols=['timestamp_lst','demand_kw','pv_dc_available_kw','soc_start_kwh']); assert pd.DatetimeIndex(pd.to_datetime(df.timestamp_lst)).equals(pd.date_range('2025-01-01',periods=N,freq='h')); d,g,s=(df[k].to_numpy(float) for k in ['demand_kw','pv_dc_available_kw','soc_start_kwh']); b=MOD[row.cohort] if row.variant.startswith('BESS') else 0; k=3 if row.cohort.endswith('113699') else 5; r=.6 if row.cohort in R60 else .2; assert np.isfinite([d,g,s]).all() and s.min()>=.229*b-TOL and s.max()<=4.325*b+TOL
                cache[key]=run(d,g,s,b,k,r,durations=DURS)
                for h,e in cache[key].items():
                    for i in sorted({0,len(e[0])-1,int(np.argmax(e[0])),int(np.argmin(e[0]))}):
                        assert np.allclose(scalar(d[i:i+h],g[i:i+h],s[i],b,k,r,[True]*h),e[:,i],atol=1e-7,rtol=0); checks+=1
                    stat=stats(e,h)
                    if h==72:
                        prior=prev.loc[key]; assert prior.source_member_sha256==sha
                        for col,v in stat.items():
                            delta=abs(v-prior[col]); assert delta<1e-6,(key,col,v,prior[col]); maxdelta=max(maxdelta,delta); npar+=1
                    terr.append(dict(cohort=key[0],geometry=key[1],condition=key[2],variant=key[3],modules=b,kva=k,duration_h=h,source_member_sha256=sha,**stat))
                if row.variant.startswith('BESS'):
                    gaps[key]={}
                    for block,gap,num in PAT:
                        mask=([True]*block+[False]*gap)*(num-1)+[True]*block; H=len(mask); assert sum(mask)==72
                        a=run(d,g,s,b,k,r,mask=mask)[H]; z0=run(d,g,s,b,k,r,mask=mask,hold=False)[H]; baseline=cache[key][72][:,:len(a[0])]
                        assert np.allclose(a[1],z0[1]) and (a[0]<=z0[0]+1e-7).all()
                        for i in sorted({0,len(a[0])-1,int(np.argmax(a[0])),int(np.argmin(a[0]))}):
                            for hold,arr in [(True,a),(False,z0)]:
                                assert np.allclose(scalar(d[i:i+H],g[i:i+H],s[i],b,k,r,mask,hold),arr[:,i],rtol=0,atol=1e-7); checks+=1
                        gaps[key][(block,gap,num)]=(a,z0,baseline); st.append(dict(cohort=key[0],geometry=key[1],condition=key[2],variant=key[3],block_h=block,gap_h=gap,blocks=num,span_h=H,**gapstats(a,z0,baseline)))
    pp=[]; gp=[]
    for a in ['A0','A1']:
        for geo in ['star','mst']:
            for cond in ['REFERENCE','SEVERE']:
                for v in ['GRID_ONLY','PV_ONLY_EXPORT','PV_ONLY_ZERO','BESS_EXPORT','BESS_ZERO']:
                    ks=[k for k in cache if k[2:]==(cond,v) and (k[0].startswith(a+'_') or (k[0]=='SHARED_92395' and k[1]==geo))]; assert len(ks)==5
                    for h in DURS: pp.append(dict(assignment=a,geometry=geo,condition=cond,variant=v,duration_h=h,**stats(agg([cache[k][h] for k in ks],h),h)))
                    if v.startswith('BESS'):
                        for pat in PAT:
                            aa,zz,bb=[agg([gaps[k][pat][j] for k in ks],72) for j in range(3)]; gp.append(dict(assignment=a,geometry=geo,condition=cond,variant=v,block_h=pat[0],gap_h=pat[1],blocks=pat[2],span_h=72+pat[1]*(pat[2]-1),**gapstats(aa,zz,bb)))
    assert nmem==100 and len(terr)==700 and len(pp)==280 and len(st)==200 and len(gp)==80
    for name,rows in [('territory_extended.csv',terr),('portfolio_extended.csv',pp),('territory_stagger.csv',st),('portfolio_stagger.csv',gp)]: pd.DataFrame(rows).to_csv(out/name,index=False,float_format='%.10g')
    rec=dict(status='EXECUTED_OFFLINE_CONDITIONAL_ENERGY_ONLY',source_archive_sha256=hashes,source_members=nmem,durations=DURS,patterns=PAT,continuous_trajectory_events=sum(x['starts'] for x in terr),stagger_trajectory_events=sum(x['starts'] for x in st),scalar_checks=checks,previous_72h_comparisons=npar,max_72h_rounded_delta=maxdelta,new_AC=0,new_LP=0,limitations='Nonwrapping independent start windows. Gap recovery = PV-first HOLD energy rule at frozen reserve target (not AC night-support replay); floor-gap sensitivity is analytical comparator. No grid charge. GFM ideal energized, partial energy service; no black-start/transfer/AC or actual frequency. Same outage-hour total, not same affected hours; demand and PV exposure differ. 720h is hypothetical extreme not expected local outage.')
    (out/'receipt.json').write_text(json.dumps(rec,indent=2)+'\n');print({k:v for k,v in rec.items() if k!='source_archive_sha256'});print(pd.DataFrame(pp).query("geometry=='star' and variant=='BESS_EXPORT' and condition=='REFERENCE'")[['assignment','duration_h','gfm_served_pct','mean_gfm_ens_kwh','mean_avoided_ens_kwh','gfm_full_events']].to_string(index=False));print(pd.DataFrame(gp).query("geometry=='star' and variant=='BESS_EXPORT' and condition=='REFERENCE'")[['assignment','blocks','block_h','gap_h','stagger_served_pct','mean_ens_change_stagger_minus_continuous_kwh','pct_starts_lower_ens','mean_gap_net_store_gain_kwh','mean_hold_ens_benefit_vs_floor_gap_kwh']].to_string(index=False))
if __name__=='__main__':main()
