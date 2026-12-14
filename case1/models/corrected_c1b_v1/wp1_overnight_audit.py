"""Independent overnight numerical archive readback and resilience distributions.
No new outage trajectories, power flows, optimization, or event probabilities.
"""
import argparse,io,json,os
import numpy as np
import pandas as pd
from wp1_overnight import ROOT,archive,near,readcsv,inputs,FLOOR,CAP,CONT_KEYS,SEQ_KEYS,SOURCES,RESERVES,MODES,K,KH,DURATIONS
from case1.workflows import runner_signed_publication_v1 as pub
BASE='case1/studies/architecture_comparison/outputs/wp1_overnight_outages/pipeline_3192988453/'
HASHES={"continuous-pv":"19f917edb7c77d0785b9f57b8dac370c259d2532080a83ff5b25b2e97d2610a0","continuous-no-pv":"4732df1aa435f320df71b44673f2c31662e43e3c8984f7413b42abf54342abcd","matched-24":"79ccab8c95104bbea911f8635cdb706a9a2f91e17a529aa2e800a40bca1540e5","matched-48":"4d23a93321ad2e73cb1af68459684d52f0487ceb2c06027c5e0216700903bd99","matched-72":"8f94691df4ffe8e535406fae7ee89ed7969df2be7a82d791403db182f5ac0812","factorial-1":"08fce04b681173bfd907d06bcc6155d9df2d30884759c3d4e26db29a2fcd3e0a","factorial-2":"9d2092e40b0cac07e547e648b156dbfad01d2474817111536fd2c33c8b5d4854","factorial-4":"ed1c4c2e4cab7301e85009daa0a9ad51387ad305daa0a0b327dc29d54943534b","factorial-6":"2d5e7b4a2a736c9d347fddbb4ab4bda02fc004ec6471fba75bc15ef0f201c78c","factorial-8":"18da004eb6567ad3acb64e0655060deb6f6422a6695d519955cccf894c0cde8f","factorial-12":"92663080a0df17956ec79534bf8833a5178a10ca313e48447f550ac85dbd1903","factorial-24":"d6a021030adb4ac048b2b6f7bc2c97de038e9df609fbc0c5df034281af9e96ca"}
GROUPS={'continuous':['continuous-pv','continuous-no-pv'],'matched':['matched-24','matched-48','matched-72'],'recurring':['factorial-'+str(x) for x in (1,2,4,6,8,12,24)]}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def eq(a,b):
    if pd.isna(a) or pd.isna(b):require(pd.isna(a) and pd.isna(b),'missing value parity')
    else:near(float(a),float(b),1e-8)
def reconstruct(x,cols):
    v={k:x[:,i] for i,k in enumerate(cols)}
    d=v.get('outage_demand_kwh',v.get('demand_kwh'));u=v['ens_kwh'];full=u<=1e-8
    require(np.isfinite(x).all() and (u>=-1e-8).all() and (u<=d+1e-8).all(),'energy array bounds')
    require((v['unserved_hours']>=0).all() and (v['longest_unserved_run']<=v['unserved_hours']).all(),'unserved duration')
    fail=v['first_unserved_offset']>=0
    np.testing.assert_array_equal(fail,v['unserved_hours']>0)
    res=dict(events=len(u),mean_demand_kwh=d.mean(),mean_ens_kwh=u.mean(),median_ens_kwh=np.median(u),p95_ens_kwh=np.quantile(u,.95),max_ens_kwh=u.max(),fully_served_events=full.sum(),mean_served_fraction=np.mean(1-u/np.maximum(d,1e-12)),mean_unserved_hours=v['unserved_hours'].mean(),max_unserved_run_h=v['longest_unserved_run'].max(),median_first_unserved_offset_if_failed=np.median(v['first_unserved_offset'][fail]) if fail.any() else np.nan)
    for k in ('end_soc_kwh','end_outage_soc_kwh','end_tail_soc_kwh'):
        if k in v:require((v[k]>=FLOOR-1e-8).all() and (v[k]<=CAP+1e-8).all(),'SOC bounds')
    if 'recovery_to_start_h' in v:
        for name in ('recovery_to_start_h','recovery_to_reserve_h'):
            ok=v[name]>=0;require(((v[name]==-1)|((v[name]>=0)&(v[name]<=48))).all(),'censoring')
            res[name+'_recovered_events']=ok.sum();res[name+'_median_if_recovered']=np.median(v[name][ok]) if ok.any() else np.nan
        for name in ('grid_recovery_import_kwh','curtail_kwh','battery_discharge_kwh','battery_charge_kwh'):
            require((v[name]>=-1e-8).all(),'recovery energy');res['mean_'+name]=v[name].mean()
        require((v['unserved_episodes']<=v['unserved_hours']).all(),'episode bound')
    return res,v
def main(group):
    pipeline=pub.gate();clock,pv,dm,starts,old=inputs(group=='continuous')
    cal=pd.DatetimeIndex(pd.to_datetime(clock));months=cal.month.to_numpy();hours=cal.hour.to_numpy()
    k,_=archive(K,KH,8);cost=readcsv(k['reserve_cost_comparison.csv']).set_index('reserve').annual_import_cost_usd_historical.to_dict()
    verified=0;rows=0;all_summary=[];calendar=[];breaks=[];worst=[];receipts=[]
    for job in GROUPS[group]:
        raw,rec=archive(BASE+job+'/',HASHES[job],9);s=readcsv(raw['summary.csv']);require(rec['new_AC']==rec['new_LP']==0 and rec['job']==job,'producer identity')
        check=0;found=set();matched={};reserve_rows={}
        cont=group=='continuous';mode='NO_PV' if job.endswith('no-pv') else 'PV'
        catalog={} if cont else {x['scenario']:x for x in json.loads(raw['schedule_catalog.json'])}
        if not cont:require(len(catalog)==rec['scenario_count'],'catalog coverage')
        for fname in sorted(n for n in raw if n.endswith('.npz')):
            with np.load(io.BytesIO(raw[fname]),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock)
                col=tuple(z['columns'].tolist());require(col==tuple(CONT_KEYS if cont else SEQ_KEYS),'metric schema')
                data=z['data'];lens=z['valid_counts'];ini=z['initial_soc']
                if cont:
                    name=next(x for x in SOURCES if x.replace('-','m')+'.npz'==fname);pm=mode
                    ids=z['durations'].tolist();require(tuple(ids)==tuple(i for i in DURATIONS if i!=24),'durations')
                    ixs=None
                else:
                    n,pm=fname.removesuffix('.npz').split('_',1);name='NOMINAL_'+n;ids=z['scenario_ids'].tolist();ixs=z['start_indices']
                    require(set(ids)==set(catalog),'scenario ids')
                near(ini,starts[name]);require(len(ids)==len(lens)==data.shape[0],'array dimensions')
                for i,sid in enumerate(ids):
                    n=int(lens[i]);require(n>0 and np.isnan(data[i,n:]).all(),'padding')
                    x=data[i,:n]
                    if cont:
                        idx=np.arange(n);require(n==8761-int(sid),'continuous count');dur=int(sid);key=(name,pm,dur)
                        q=s[(s.soc_source==name)&(s.pv_mode==pm)&(s.duration_h==dur)]
                        ref_d=np.concatenate(([0.],np.cumsum(dm)));near(x[:,0],ref_d[idx+dur]-ref_d[idx])
                    else:
                        idx=ixs[i,:n].astype(int);m=np.array(catalog[sid]['mask'],bool);dur=int(m.sum())
                        require((ixs[i,n:]==-1).all() and np.all(np.diff(idx)==rec['start_stride_h']) and idx[0]==0 and idx[-1]+len(m)<=8760,'start cohort')
                        if group=='matched':
                            lim=max(len(t['mask']) for t in catalog.values());np.testing.assert_array_equal(idx,np.arange(8761-lim))
                        else:np.testing.assert_array_equal(idx,np.arange(0,8761-len(m),6))
                        key=(name,pm,sid);q=s[(s.soc_source==name)&(s.pv_mode==pm)&(s.scenario==sid)]
                        # Reconstruct outage demand exactly from the recorded mask; no dispatch replay.
                        d=np.zeros(n)
                        for off in np.flatnonzero(m):d+=dm[idx+off]
                        near(x[:,0],d)
                    require(len(q)==1 and key not in found,'summary key');found.add(key)
                    item=q.iloc[0];vals,v=reconstruct(x,col)
                    for k0,val in vals.items():eq(item[k0],val);verified+=1
                    if cont:require((v['unserved_hours']<=dur).all(),'duration bound')
                    else:
                        require((v['unserved_hours']<=dur).all(),'duration bound')
                        if group=='matched':
                            pair=(name,pm);matched.setdefault(pair,{})[sid]=(idx.copy(),v['ens_kwh'].copy(),item)
                    rows+=n;check+=n
                    out=dict(job=job,soc_source=name,pv_mode=pm,scenario=str(sid),total_outage_h=dur,**{k:float(val) for k,val in vals.items()})
                    all_summary.append(out)
                    if name.startswith('NOMINAL_'):
                        reserve_rows.setdefault((pm,str(sid)),{})[name]=(idx.copy(),v['ens_kwh'].copy())
                        e=v['ens_kwh'];d=x[:,0];season=[]
                        for kind,bins,domain in [('month',months[idx],range(1,13)),('start_hour',hours[idx],range(24))]:
                            for b in domain:
                                ix=bins==b
                                if not ix.any():continue
                                row=dict(job=job,soc_source=name,pv_mode=pm,scenario=str(sid),total_outage_h=dur,bin_type=kind,bin=b,events=int(ix.sum()),mean_ens_kwh=float(e[ix].mean()),p95_ens_kwh=float(np.quantile(e[ix],.95)),full_fraction=float((e[ix]<=1e-8).mean()),mean_served_fraction=float(np.mean(1-e[ix]/np.maximum(d[ix],1e-12))))
                                calendar.append(row)
                                if kind=='month':season.append(row)
                        hi=max(season,key=lambda a:a['mean_ens_kwh']);lo=min(season,key=lambda a:a['full_fraction'])
                        worst.append(dict(job=job,soc_source=name,pv_mode=pm,scenario=str(sid),worst_mean_month=hi['bin'],worst_month_mean_ens_kwh=hi['mean_ens_kwh'],worst_full_month=lo['bin'],worst_month_full_fraction=lo['full_fraction']))
        if group=='matched':
            for pair,group_data in matched.items():
                idx0,u0,_=group_data['CONTINUOUS']
                for sid,(idx,u,q) in group_data.items():
                    np.testing.assert_array_equal(idx,idx0);diff=u-u0
                    for k0,v in [('mean_ens_delta_vs_continuous',diff.mean()),('events_better_than_continuous',(diff<-1e-8).sum()),('events_worse_than_continuous',(diff>1e-8).sum())]:eq(q[k0],v);verified+=1
        for (pm,sid),g in reserve_rows.items():
            require(set(g)=={'NOMINAL_R20','NOMINAL_R40','NOMINAL_R60'},'reserve coverage')
            for r0,r1 in [(20,40),(20,60),(40,60)]:
                idx0,u0=g['NOMINAL_R'+str(r0)];idx1,u1=g['NOMINAL_R'+str(r1)];np.testing.assert_array_equal(idx0,idx1)
                gain=float((u0-u1).mean());delta=cost[r1/100]-cost[r0/100]
                breaks.append(dict(job=job,pv_mode=pm,scenario=sid,reserve_from=r0,reserve_to=r1,events=len(u0),mean_ens_avoided_kwh=gain,additional_annual_import_cost_usd_historical=delta,event_rate_times_voll_break_even=delta/gain if gain>1e-9 else np.nan,better_events=int((u1<u0-1e-8).sum()),worse_events=int((u1>u0+1e-8).sum()),full_fraction_gain=float((u1<=1e-8).mean()-(u0<=1e-8).mean())))
        # Reconstruct analytic NO_ISLAND summaries (only present in continuous PV).
        if job=='continuous-pv':
            for q in s[s.pv_mode=='NO_ISLAND'].itertuples(index=False):
                dur=int(q.duration_h);n=8761-dur;d=np.convolve(dm,np.ones(dur),mode='valid')
                for key,val in [('events',n),('mean_demand_kwh',d.mean()),('mean_ens_kwh',d.mean()),('median_ens_kwh',np.median(d)),('p95_ens_kwh',np.quantile(d,.95)),('max_ens_kwh',d.max()),('fully_served_events',0),('mean_served_fraction',0),('mean_unserved_hours',dur),('max_unserved_run_h',dur),('median_first_unserved_offset_if_failed',0)]:eq(getattr(q,key),val);verified+=1
        require(check==rec['events'] and len(found)==len(s[s.pv_mode!='NO_ISLAND']),'complete receipt rows')
        receipts.append(dict(job=job,rows=check,source_manifest_sha256=HASHES[job]));print('WP1_AUDIT_JOB '+json.dumps(receipts[-1]),flush=True)
    expect={'continuous':1459626,'matched':723828,'recurring':1637394}[group];require(rows==expect,'group row count')
    files={n:pd.DataFrame(t).to_csv(index=False,lineterminator='\n').encode() for n,t in [('summary.csv',all_summary),('calendar.csv',calendar),('worst_month.csv',worst),('reserve_break_even.csv',breaks)]}
    receipt=dict(stage='WP1_OVERNIGHT_INDEPENDENT_READBACK',group=group,pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),event_rows=rows,summary_comparisons=verified,calendar_rows=len(calendar),reserve_comparisons=len(breaks),parent_files=len(receipts)*10,parents=receipts,new_AC=0,new_LP=0,new_event_runs=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(receipt);out=ROOT/'remote-research'/('wp1-audit-'+group);out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='wp1-audit-'+group;prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('WP1_AUDIT_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('group',choices=list(GROUPS));main(a.parse_args().group)
