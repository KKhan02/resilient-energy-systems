"""WP1 overnight bounded outage-duration and recovery campaign.
No AC/LP, no actual islanding or assumed outage probabilities. Each job independently
reads the same signed SOC, demand, resource and 24h regression evidence.
"""
import argparse,gzip,io,json,os
import numpy as np
import pandas as pd
from er53k_resilience_cost import ROOT,archive,near,readcsv,annual_energy,J,JH,FLOOR,CAP,ETA,EB,P_MAX,CH_MAX,DIS_MAX
from case1.workflows import runner_signed_publication_v1 as pub
K='case1/studies/architecture_comparison/outputs/er53k_resilience_cost/pipeline_3192930019/'
KH='fe5baac8b29366246687ab37ffe8101563368b03b68b70754c1df724dfe09541'
DURATIONS=(1,2,4,6,8,12,24,48,72,96,120,168,336)
OUTAGES=(1,2,4,6,8,12,24)
GAPS=(1,2,4,8,12,24,48)
COUNTS=(2,3,5,10)
RESERVES=(.2,.4,.6)
MODES=('PV','NO_PV')
TAIL=48
SOURCES=('NOMINAL_R20','NOMINAL_R40','NOMINAL_R60','J_2_S97_T-1','J_2_S103_T0','J_1_0_S97_T-1','J_1_0_S103_T0')
SOURCE_FILES=tuple(x.replace('-','m')+'.npz' for x in SOURCES)
CONT_KEYS=('demand_kwh','ens_kwh','unserved_hours','first_unserved_offset','longest_unserved_run','end_soc_kwh')
SEQ_KEYS=('outage_demand_kwh','ens_kwh','unserved_hours','first_unserved_offset','longest_unserved_run','end_outage_soc_kwh','end_tail_soc_kwh','grid_recovery_import_kwh','recovery_to_start_h','recovery_to_reserve_h','curtail_kwh','battery_discharge_kwh','battery_charge_kwh','unserved_episodes')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def inputs(all_sources):
    e=annual_energy();b=e[e.reserve==.2];clock=b.timestamp.to_numpy(dtype=str);pv=b.pv_available_dc_kw.to_numpy();dm=b.demand_kw.to_numpy()
    require(len(clock)==8760 and np.isfinite(pv).all() and (pv>=0).all() and (dm>=0).all(),'signed year')
    starts={}
    for r in RESERVES:
        x=e[e.reserve==r];np.testing.assert_array_equal(x.timestamp,clock);near(x.pv_available_dc_kw,pv);near(x.demand_kw,dm)
        starts['NOMINAL_R'+str(round(r*100))]=x.soc_start_kwh.to_numpy()
    if all_sources:
        for trunk,h in JH.items():
            raw,rec=archive(J+trunk+'/',h,8);require(rec['cyclic_trajectories']==4,'J closure')
            for spu,tap in ((97,-1),(103,0)):
                n='sp'+str(spu)+'_tap'+str(tap).replace('-','m')+'_WINDOW_ONLY.npz'
                with np.load(io.BytesIO(raw[n]),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock);near(z['pv_dc_kw'],pv);near(z['gross_kw'],dm);require(bool(z['closed']),'J closure')
                    q=pd.DataFrame(z['rows'],columns=z['columns'])
                require(len(q)==52560,'J annual coverage');near(q.soc_start.iloc[1:],q.soc_end.iloc[:-1]);near(q.soc_start.iloc[0],q.soc_end.iloc[-1])
                starts['J_'+trunk+'_S'+str(spu)+'_T'+str(tap)]=q.loc[q.tick==0,'soc_start'].to_numpy()
    for s in starts.values():require(len(s)==8760 and np.isfinite(s).all() and (s>=FLOOR-1e-8).all() and (s<=CAP+1e-8).all(),'SOC domain')
    raw,k=archive(K,KH,8);require(k['events']==183477 and k['new_AC']==0,'K identity')
    old=readcsv(gzip.decompress(raw['outage_events.csv.gz']));require(len(old)==183477 and not old.duplicated(['soc_source','outage_hypothesis','start_timestamp']).any(),'K coverage')
    return clock,pv,dm,starts,old
def step(s,a,d,floor):
    # Current-hour causal dispatch. A connected battery depleted below normal reserve
    # may recharge from PV but cannot discharge below that reserve. Physical floor20%.
    target=np.minimum(d,P_MAX)
    direct=np.minimum(a,target/ETA)
    dis=np.minimum(np.minimum(np.maximum(0,target/ETA-direct),DIS_MAX),np.maximum(0,s-floor)*EB)
    ch=np.minimum(np.minimum(np.maximum(0,a-direct),CH_MAX),np.maximum(0,CAP-s)/EB)
    serve=ETA*(direct+dis);end=s+EB*ch-dis/EB;curt=np.maximum(0,a-direct-ch)
    require((end>=FLOOR-1e-8).all() and (end<=CAP+1e-8).all() and (serve<=d+1e-8).all() and (ch*dis==0).all(),'step bounds')
    return end,serve,ch,dis,curt
def fixtures():
    # Independent scalar hand-derived energy boundaries, including recovery below reserve.
    s=np.array([FLOOR,CAP,FLOOR,10.,FLOOR])
    a=np.array([0.,20.,20.,0.,1.])
    d=np.array([4.,0.,0.,4.,2.])
    end,serve,ch,dis,curt=step(s,a,d,FLOOR)
    near(serve[0],0.);near(ch[1],0.);near(ch[2],min(CH_MAX,(CAP-FLOOR)/EB));near(serve[3],ETA*min(4/ETA,DIS_MAX,(10-FLOOR)*EB));near(serve[4],ETA)
    end,serve,ch,dis,curt=step(np.array([FLOOR]),np.array([0.]),np.array([2.]),.6*CAP);near(serve,0.);near(end,FLOOR)
    return 6
def npz(**kw):
    # Never emit pickle-backed object arrays. Preserve timestamps as Unicode.
    kw={k:np.asarray(v) for k,v in kw.items()}
    require(all(v.dtype.kind!='O' for v in kw.values()),'unsafe object dtype in archive')
    b=io.BytesIO();np.savez_compressed(b,**kw);raw=b.getvalue()
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        require(set(z.files)==set(kw),'NPZ members')
        for k,v in kw.items():np.testing.assert_array_equal(z[k],v)
    return raw
def stat(x,keys):
    a={k:x[:,i] for i,k in enumerate(keys)}
    ens=a['ens_kwh'];d=a.get('demand_kwh',a.get('outage_demand_kwh'))
    near(np.maximum(ens-d,0),0)
    z=dict(events=len(x),mean_demand_kwh=float(d.mean()),mean_ens_kwh=float(ens.mean()),median_ens_kwh=float(np.median(ens)),p95_ens_kwh=float(np.quantile(ens,.95)),max_ens_kwh=float(ens.max()),fully_served_events=int((ens<=1e-8).sum()),mean_served_fraction=float(np.mean(1-ens/np.maximum(d,1e-12))),mean_unserved_hours=float(a['unserved_hours'].mean()),max_unserved_run_h=int(a['longest_unserved_run'].max()))
    fail=a['first_unserved_offset']>=0;z['median_first_unserved_offset_if_failed']=float(np.median(a['first_unserved_offset'][fail])) if fail.any() else np.nan
    if 'recovery_to_start_h' in a:
        for name in ('recovery_to_start_h','recovery_to_reserve_h'):
            ok=a[name]>=0;z[name+'_recovered_events']=int(ok.sum());z[name+'_median_if_recovered']=float(np.median(a[name][ok])) if ok.any() else np.nan
        for name in ('grid_recovery_import_kwh','curtail_kwh','battery_discharge_kwh','battery_charge_kwh'):z['mean_'+name]=float(a[name].mean())
    return z
def continuous(mode,out):
    clock,pv,dm,starts,old=inputs(True);files={};summ=[];checks=0;events=0
    durations=tuple(d for d in DURATIONS if d!=24)
    for name in SOURCES:
        s=starts[name].copy();ix=np.arange(8760);ens=np.zeros(8760);demand=np.zeros(8760);un=np.zeros(8760);first=np.full(8760,-1.);run=np.zeros(8760);long=np.zeros(8760)
        data=np.full((len(durations),8760,len(CONT_KEYS)),np.nan);lens=[]
        for k in range(1,max(DURATIONS)+1):
            n=8761-k;ix=ix[:n];s=s[:n];ens=ens[:n];demand=demand[:n];un=un[:n];first=first[:n];run=run[:n];long=long[:n]
            d=dm[ix+k-1];a=pv[ix+k-1] if mode=='PV' else np.zeros(n)
            s,serve,ch,dis,curt=step(s,a,d,FLOOR);short=np.maximum(0,d-serve);bad=short>1e-8
            ens+=short;demand+=d;un+=bad;first=np.where((first<0)&bad,k-1,first);run=np.where(bad,run+1,0);long=np.maximum(long,run)
            if k==24:
                label='IDEAL_POOL_PV' if mode=='PV' else 'IDEAL_POOL_NO_PV'
                x=old[(old.soc_source==name)&(old.outage_hypothesis==label)]
                np.testing.assert_array_equal(x.start_timestamp,clock[:n]);near(x.initial_soc_kwh,starts[name][:n]);near(x.ens_kwh,ens);near(x.demand_kwh,demand);near(x.unserved_hours,un);near(x.end_soc_kwh,s);checks+=n
                continue
            if k in durations:
                j=durations.index(k);x=np.column_stack([demand,ens,un,first,long,s]);data[j,:n]=x;lens.append(n);events+=n
                summ.append(dict(soc_source=name,pv_mode=mode,duration_h=k,**stat(x,CONT_KEYS)))
                if mode=='PV' and name==SOURCES[0]:
                    # No-island reference is analytic, independent of SOC and PV.
                    y=np.column_stack([demand,demand,np.full(n,k),np.zeros(n),np.full(n,k),np.full(n,np.nan)])
                    summ.append(dict(soc_source='ALL',pv_mode='NO_ISLAND',duration_h=k,**stat(y,CONT_KEYS)))
        filename=name.replace('-','m')+'.npz'
        files[filename]=npz(data=data,durations=np.array(durations),valid_counts=np.array(lens),columns=np.array(CONT_KEYS),timestamp=clock,initial_soc=starts[name])
        (out/filename).write_bytes(files[filename]);print('WP1_SOURCE_COMPLETE '+name,flush=True)
    require(checks==7*8737,'24h original regression')
    return files,summ,dict(events=events,regression_24h_rows=checks,soc_sources=7,standalone_24h_repeated=False)
def mask_for(lengths,gaps):
    require(len(gaps)==len(lengths)-1,'mask dimensions')
    a=[]
    for j,d in enumerate(lengths):
        a.extend([True]*d)
        if j<len(gaps):a.extend([False]*gaps[j])
    return np.array(a+[False]*TAIL,bool)
def matched(total):
    q=total//3
    a=[('CONTINUOUS',[total],[])]
    for gap in (2,8,24):a.append(('THREE_GAP'+str(gap),[q]*3,[gap]*2))
    if total==24:a.append(('IRREGULAR',[4,8,12],[3,12]))
    if total==72:a.append(('LONG_THEN_REPEAT',[48,24],[12]))
    return a
def factorial(d):
    return [('D'+str(d)+'_G'+str(g)+'_N'+str(n),[d]*n,[g]*(n-1)) for g in GAPS for n in COUNTS if not(n==3 and d in (8,24) and g in (2,8,24))]
def sequence(s0,pv,dm,idx,mask,mode,reserve):
    s=s0[idx].copy();initial=s.copy();n=len(idx);last=int(np.flatnonzero(mask)[-1]);ens=np.zeros(n);od=np.zeros(n);un=np.zeros(n);first=np.full(n,-1.);run=np.zeros(n);long=np.zeros(n);ep=np.zeros(n);grid=np.zeros(n);curt=np.zeros(n);chsum=np.zeros(n);dissum=np.zeros(n);recs=np.full(n,-1.);recr=np.full(n,-1.);endout=None
    for k,out in enumerate(mask):
        d=dm[idx+k];a=pv[idx+k] if (not out or mode=='PV') else np.zeros(n)
        s,serve,ch,dis,c=step(s,a,d,FLOOR if out else reserve*CAP)
        chsum+=ch;dissum+=dis;curt+=c
        if out:
            short=np.maximum(0,d-serve);bad=short>1e-8
            od+=d;ens+=short;un+=bad;first=np.where((first<0)&bad,k,first);ep+=(bad&(run==0));run=np.where(bad,run+1,0);long=np.maximum(long,run)
        else:
            grid+=d-serve;run[:]=0
        if k==last:endout=s.copy()
        if k>=last:
            recs=np.where((recs<0)&(s>=initial-1e-8),k-last,recs)
            recr=np.where((recr<0)&(s>=reserve*CAP-1e-8),k-last,recr)
    require(endout is not None and (ens<=od+1e-8).all() and (grid>=-1e-8).all(),'sequence closure')
    near(s,initial+EB*chsum-dissum/EB)
    return np.column_stack([od,ens,un,first,long,endout,s,grid,recs,recr,curt,dissum,chsum,ep])
def recurring(kind,num,out):
    clock,pv,dm,starts,old=inputs(False);spec=matched(num) if kind=='matched' else factorial(num)
    masks=[mask_for(d,g) for _,d,g in spec];stride=1 if kind=='matched' else 6
    common=np.arange(0,8761-max(map(len,masks)),stride) if kind=='matched' else None
    files={};summ=[];events=0;checks=0
    for r in RESERVES:
        name='NOMINAL_R'+str(round(r*100))
        for mode in MODES:
            data=np.full((len(spec),len(np.arange(0,8760,stride)),len(SEQ_KEYS)),np.nan)
            starts_array=np.full(data.shape[:2],-1,dtype=np.int32);lens=[]
            base=None
            for j,((sid,d,g),mask) in enumerate(zip(spec,masks)):
                idx=common if common is not None else np.arange(0,8761-len(mask),stride)
                x=sequence(starts[name],pv,dm,idx,mask,mode,r);n=len(idx);data[j,:n]=x;starts_array[j,:n]=idx;lens.append(n);events+=n
                if kind=='matched' and j==0:
                    base=x.copy()
                    if num==24:
                        prior=old[(old.soc_source==name)&(old.outage_hypothesis==('IDEAL_POOL_PV' if mode=='PV' else 'IDEAL_POOL_NO_PV'))].set_index('start_timestamp').loc[clock[idx]]
                        near(x[:,0],prior.demand_kwh);near(x[:,1],prior.ens_kwh);near(x[:,2],prior.unserved_hours);near(x[:,5],prior.end_soc_kwh);checks+=n
                row=dict(soc_source=name,pv_mode=mode,scenario=sid,outage_lengths=json.dumps(d,separators=(',',':')),recovery_gaps=json.dumps(g,separators=(',',':')),total_outage_h=sum(d),span_to_last_outage_h=len(mask)-TAIL,recovery_tail_h=TAIL,start_stride_h=stride,**stat(x,SEQ_KEYS))
                if base is not None:row.update(mean_ens_delta_vs_continuous=float((x[:,1]-base[:,1]).mean()),events_better_than_continuous=int((x[:,1]<base[:,1]-1e-8).sum()),events_worse_than_continuous=int((x[:,1]>base[:,1]+1e-8).sum()))
                summ.append(row)
            filename='R'+str(round(r*100))+'_'+mode+'.npz'
            files[filename]=npz(data=data,start_indices=starts_array,valid_counts=np.array(lens),columns=np.array(SEQ_KEYS),scenario_ids=np.array([x[0] for x in spec]),timestamp=clock,initial_soc=starts[name])
            (out/filename).write_bytes(files[filename]);print('WP1_SOURCE_COMPLETE '+filename,flush=True)
    files['schedule_catalog.json']=pub.canonical([dict(scenario=sid,outage_lengths=d,gaps=g,span_h=len(m)-TAIL,tail_h=TAIL,mask=m.astype(int).tolist()) for (sid,d,g),m in zip(spec,masks)])
    return files,summ,dict(events=events,regression_24h_rows=checks,scenario_count=len(spec),soc_sources=3,start_stride_h=stride,tail_h=TAIL)
def main(job):
    pipeline=pub.gate();nf=fixtures()
    out=ROOT/'remote-research'/('wp1-'+job);out.mkdir(parents=True,exist_ok=False)
    test_clock=pd.Series(['2025-01-01 00:00:00','2025-01-01 01:00:00']).to_numpy(dtype=str)
    npz(timestamp=test_clock,data=np.array([1.,np.nan]),columns=np.array(['test']))
    print('WP1_SAFE_NPZ_PREFLIGHT_PASS',flush=True)
    if job.startswith('continuous-'):files,summ,meta=continuous('PV' if job.endswith('-pv') and not job.endswith('-no-pv') else 'NO_PV',out)
    else:
        kind,num=job.split('-');files,summ,meta=recurring(kind,int(num),out)
    files['summary.csv']=pd.DataFrame(summ).to_csv(index=False,lineterminator='\n').encode()
    rec=dict(stage='WP1_OVERNIGHT_OUTAGE',job=job,pipeline=pipeline,source_commit=os.environ.get('ER_OVERNIGHT_SOURCE_SHA'),fixture_checks=nf,new_AC=0,new_LP=0,**meta,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='wp1-night-'+job;prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('WP1_NIGHT_RECEIPT '+json.dumps(rec),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('job',choices=['continuous-pv','continuous-no-pv']+['matched-'+str(x) for x in (24,48,72)]+['factorial-'+str(x) for x in OUTAGES]);main(a.parse_args().job)
