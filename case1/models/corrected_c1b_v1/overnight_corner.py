"""Fixed nominal HOLD-first dispatch cross replay under previously qualified source/tap corners.
Do not claim adaptive corner chronology; preserve partial prior device failures without re-solving them.
"""
import argparse,gzip,io
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er54j_annual_hold_first import I,IH,E,EH,F,FH,G,GH,ENERGY,COMMON,MODEL,DEV,RESERVES,annual_energy,archive,near,readcsv,case_spec,ident,load_sources,loads,solve,compare,metrics,strict,engineering
from er53j_annual_inhibit import I as LI,IH as LIH
from er53k_resilience_cost import J,JH
from wp1_overnight import npz
PARENT='case1/studies/architecture_comparison/outputs/er54j_annual_hold_first/pipeline_3198366202/'
PINS={'1_0':'6fe7df85cbfa054099076e02395cca81b3047923f0e59ffaa735906e5335d646','2':'a565c47c6fd7d39f9185607a7c0242dc0497e5bba10340f2c53cdc762bd2e508'}
LABEL='PF95_L16';HYP='DISTANCE_ALTERNATE'
def run(trunk,corner):
    spu,tap=(.97,-1) if corner=='LOW' else (1.03,0);k=trunk.replace('/','_')
    mode='overnight-corner-'+k+'-'+corner;out=Output(mode)
    raw,rec=archive(PARENT+LABEL+'-'+k+'/',PINS[k],8);check(rec['annual_trajectories']==3 and rec['nonconverged']==0,'nominal parent')
    m,vp,ip,ix,kw,clock,leg=case_spec(load_sources(),LABEL,HYP,trunk);case=ident(HYP,trunk)
    hi,vi,ui,ni,uii,vb,lim=ix;dm=kw.sum(axis=1);at={x:t for t,x in enumerate(clock)}
    clock=np.asarray(clock,dtype=str);cache={};partial=set();failed=set();new=[];witness=[];counts=dict(new_AC=0,nonconverged=0,archive_hits=0,partial_hits=0,same_new_hits=0)
    def store(t,p,v,tag):
        key=(int(t),float(p))
        if key in cache:near([cache[key][0][x] for x in COMMON],[v[x] for x in COMMON],1e-7)
        else:cache[key]=(v,tag)
    for path,pin,count,name in [(G,GH,7,'points.csv'),(E,EH,5,'new_points.csv'),(F,FH,5,'new_points.csv'),(I,IH,5,'new_points.csv')]:
        a,rr=archive(path,pin,count);q=readcsv(a[name]);q=q[(q.label==LABEL)&(q.case==case)&(q.source_pu==spu)&(q.tap==tap)]
        for x in q.itertuples(index=False):
            check(x.converged==1,'prior convergence');store(at[x.timestamp],x.injection_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
    a,rr=archive(LI,LIH,7);q=readcsv(gzip.decompress(a['steps.csv.gz']))
    q=q[(q.label==LABEL)&(q.case==case)&(q.source_pu==spu)&(q.tap==tap)]
    for x in q.itertuples(index=False):
        t=at[x.timestamp];store(t,x.p_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
        if x.trial_device_fail:partial.add((t,float(x.trial_p_kw)))
    a,rr=archive(J+k+'/',JH[k],8)
    for policy in ('UNCONTROLLED','WINDOW_ONLY'):
        n='sp'+str(round(spu*100))+'_tap'+str(tap).replace('-','m')+'_'+policy+'.npz'
        with np.load(io.BytesIO(a[n]),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);check(bool(z['closed']),'prior corner chronology');q=pd.DataFrame(z['rows'],columns=z['columns'])
        check(len(q)==52560,'prior corner population')
        for x in q.itertuples(index=False):
            store(x.hour,x.p_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
            if x.trial_device_fail:partial.add((int(x.hour),float(x.trial_p_kw)))
    def trial(t,p):
        key=(int(t),float(p))
        if key in cache:
            v,tag=cache[key];counts['archive_hits' if tag=='ARCHIVE' else 'same_new_hits']+=1;return v,tag
        if key in partial:counts['partial_hits']+=1;return None,'PARTIAL_DEVICE_FAIL'
        if key in failed:return None,'NONCONVERGED'
        ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
        counts['new_AC']+=1
        try:
            if len(witness)<2:o,w=compare(5,m['edges'],ls,spu,tap);witness.append(dict(hour=t,injection_kw=p,**w));tag='NEW_DSS'
            else:o=solve(5,m['edges'],ls,spu,tap);tag='NEW_NATIVE'
        except RuntimeError as err:
            if str(err)!='NONCONVERGED' or len(witness)<2:raise
            counts['nonconverged']+=1;failed.add(key);return None,'NONCONVERGED'
        vv=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);ii=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
        r0=metrics(vv,ii,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
        v={n:float(r0[n]) for n in COMMON};near(v['primary_kw'],dm[t]-p+v['loss_w']/1000)
        cache[key]=(v,tag);new.append((t,p,*[v[n] for n in COMMON]));return v,tag
    summaries=[]
    for r in RESERVES:
        with np.load(io.BytesIO(raw['HOLD_FIRST_R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);np.testing.assert_array_equal(z['columns'],ENERGY);a=z['rows'];nom=z['metrics'];np.testing.assert_array_equal(z['metric_keys'],COMMON)
        check(a.shape==(8760,len(ENERGY)),'fixed chronology')
        arr=np.full((8760,len(COMMON)),np.nan);flags=np.ones((8760,2),np.uint8);ev=np.empty(8760,dtype='U24')
        for t,p in enumerate(a[:,2]):
            v,tag=trial(t,p);ev[t]=tag
            if v is not None:arr[t]=[v[n] for n in COMMON];flags[t]=[not strict(v,p),not engineering(v,p)]
        valid=np.isfinite(arr).all(axis=1);check(np.array_equal(valid,~np.isin(ev,['PARTIAL_DEVICE_FAIL','NONCONVERGED'])),'no invented metrics')
        old=a[:,8:10]==0;delta=arr[:,COMMON.index('primary_kw')]-nom[:,COMMON.index('primary_kw')]
        row=dict(label=LABEL,case=case,corner=corner,source_pu=spu,tap=tap,reserve=r,hours=8760,complete_metrics=int(valid.sum()),partial_known_device_fail=int((ev=='PARTIAL_DEVICE_FAIL').sum()),nonconverged=int((ev=='NONCONVERGED').sum()),strict_adverse=int(flags[:,0].sum()),engineering_adverse=int(flags[:,1].sum()),strict_introduced_vs_nominal=int((~old[:,0]&(flags[:,0]==1)).sum()),engineering_introduced_vs_nominal=int((~old[:,1]&(flags[:,1]==1)).sum()),matched_valid_import_delta_kwh=float(delta[valid].sum()),all_hours_import_delta_known=bool(valid.all()),min_house_pu=float(arr[valid,0].min()),max_house_pu=float(arr[valid,1].max()))
        out.save('R'+str(round(r*100))+'.npz',npz(timestamp=clock,nominal_rows=a,nominal_columns=np.array(ENERGY),metrics=arr,metric_keys=np.array(COMMON),flags=flags,flag_keys=np.array(['strict_fail','engineering_fail']),evidence=ev));summaries.append(row);emit('OVERNIGHT_CORNER_CASE',row)
    out.save('probes.npz',npz(rows=np.array(new,dtype=float).reshape(-1,2+len(COMMON)),columns=np.array(('hour','injection_kw')+COMMON)))
    out.save('summary.csv',pd.DataFrame(summaries).to_csv(index=False,lineterminator='\n').encode());out.save('witnesses.csv',(pd.DataFrame(witness) if witness else pd.DataFrame(columns=['hour','injection_kw'])).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='FIXED_DISPATCH_SOURCE_TAP_CROSS_REPLAY',case=case,source_pu=spu,tap=tap,retained_rows=26280,trajectories=3,original_soc_unchanged=True,adaptive_corner_claim=False,dss_witnesses=len(witness),new_LP=0,**counts))
    check(counts['nonconverged']==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('trunk',choices=['1/0','2']);a.add_argument('corner',choices=['LOW','HIGH']);x=a.parse_args();run(x.trunk,x.corner)
