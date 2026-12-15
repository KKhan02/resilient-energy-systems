"""Overnight HOLD-first independent annual audit and conditional outage comparison."""
import io,json,os,sys,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from overnight_common import Output,snapshot,from_snapshot,pub
from er54g_annual_release import ENERGY,COMMON,POLICIES,strict,engineering,P_MAX,CH_MAX,DIS_MAX,CAP,ETA,EB,DEV,MODEL,archive,near,readcsv,annual_energy
from wp1_overnight import step,stat,npz,fixtures,CONT_KEYS,FLOOR,K,KH
from wp1_overnight_audit import BASE as OLD_BASE,HASHES
PARENT='case1/studies/architecture_comparison/outputs/er54j_annual_hold_first/pipeline_3198366202/'
PINS={'PF95_L16-1_0':'6fe7df85cbfa054099076e02395cca81b3047923f0e59ffaa735906e5335d646','PF95_L16-2':'a565c47c6fd7d39f9185607a7c0242dc0497e5bba10340f2c53cdc762bd2e508','PF98_L10-1_0':None,'PF98_L10-2':None}
EXEC='a004686afae62850143793594ff8b1bacf45261f'
SRC='0072c7e8fe04ca2c15faa4f90e2fca61dc508679'
RECOVERED_SRC='8bc0ac72beda06c78f94747a786449978c02623b'
PREVIOUS='case1/studies/architecture_comparison/outputs/er54h_release_outages/pipeline_3197209715/'

DURS=(24,72,168,336)
MODES=('PV','NO_PV')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    out=Output('overnight-hold-first-outages');pid=out.pid;check(fixtures()==6,'outage fixtures');commit=snapshot();manifest_pins={}
    energy=annual_energy();e=energy[energy.reserve==.2];clock=e.timestamp.to_numpy(dtype=str);pv=e.pv_available_dc_kw.to_numpy();dm=e.demand_kw.to_numpy()
    check(len(clock)==8760,'clock')
    base_soc={r:energy[energy.reserve==r].soc_start_kwh.to_numpy() for r in (.2,.4,.6)}
    allsum=[];unique={};mapping=[];n_ac=0;parity=0;rows=0
    for label,h in PINS.items():
        raw,rec,pin=from_snapshot(commit,PARENT+label+'/', '3198366202',EXEC,RECOVERED_SRC if label=='PF95_L16-1_0' else SRC,'er54j-annual-'+label,h);manifest_pins[label]=pin;su=readcsv(raw['summary.csv']);check(len(raw)==8 and rec['pipeline']==('3197329848' if label=='PF95_L16-1_0' else '3198366202'),'original receipt identity')
        check(rec['retained_rows']==26280 and rec['annual_trajectories']==3 and rec['nonconverged']==0 and len(su)==12,'annual receipt')
        check(not su.duplicated(['policy','reserve']).any(),'annual summary key')
        pr=[]
        for i in (1,2):
            with np.load(io.BytesIO(raw['probes_'+str(i)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw','converged')+COMMON));pr.append(z['rows'])
        q=np.concatenate(pr);check(len(q)==rec['new_AC'] and np.isfinite(q).all() and (q[:,2]==1).all() and len(np.unique(q[:,:2],axis=0))==len(q),'new probe keys')
        near(q[:,3+COMMON.index('primary_kw')],dm[q[:,0].astype(int)]-q[:,1]+q[:,3+COMMON.index('loss_w')]/1000)
        n_ac+=len(q);parity+=rec['pilot_parity']
        for policy in ('HOLD_FIRST',):
            for r in (.2,.4,.6):
                with np.load(io.BytesIO(raw[policy+'_R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);near(z['pv_kw'],pv)
                    np.testing.assert_array_equal(z['columns'],ENERGY);np.testing.assert_array_equal(z['metric_keys'],COMMON)
                    a=z['rows'];m=z['metrics'];hs=z['hold_strict_pass'];he=z['hold_engineering_pass'];ev=z['evidence'];ss=z['same_soc_hold_strict_pass'];dp=z['device_pass']
                check(a.shape==(8760,len(ENERGY)) and m.shape==(8760,len(COMMON)) and np.isfinite(a).all() and np.isfinite(m).all(),'annual shapes')
                s,end,p,d,ch,dis,curt,reason,sp,ep,same,hp=a.T
                near(s[1:],end[:-1]);near(s[0],end[-1]);near(end,s+EB*ch-dis/EB);near(pv,d+ch+curt);near(p,ETA*(d+dis));near(m[:,COMMON.index('primary_kw')],dm-p+m[:,COMMON.index('loss_w')]/1000);near(m[:,COMMON.index('u1_ll_v')]*m[:,COMMON.index('u1_current_a')]/1000,p)
                check((end>=FLOOR-1e-8).all() and (end<=CAP+1e-8).all() and (ch<=CH_MAX+1e-8).all() and (dis<=DIS_MAX+1e-8).all() and (ch*dis==0).all() and (p<=np.minimum(dm,P_MAX)+1e-8).all(),'physical limits')
                check((m[:,COMMON.index('primary_kw')]>=-1e-8).all(),'export')
                # Independent vectorized classification, not the producer chooser.
                v={k:m[:,j] for j,k in enumerate(COMMON)}
                thermal=(v['max_half_a']>5000/240+1e-8)|(v['primary_a']>5000/7621+1e-8)|(v['conductor_overload']>0)
                dev=(v['u1_current_a']>DEV[MODEL][1]+1e-8)|((p>1e-9)&((v['u1_ll_v']<=211.2)|(v['u1_ll_v']>=264)))
                sb=(v['min_all_lv_pu']<.95)|(v['max_all_lv_pu']>1.05)|(v['u1_ll_v']<228)|(v['u1_ll_v']>252)|thermal|dev|(v['primary_kw']<-1e-8)
                eb=(v['min_house_pu']<.90)|(v['max_house_pu']>1.10)|thermal|dev|(v['primary_kw']<-1e-8)
                np.testing.assert_array_equal(sp,~sb);np.testing.assert_array_equal(ep,~eb)
                check(not ((same==1)&eb).any() and not ((ss==1)&sb).any(),'same SOC guard');np.testing.assert_array_equal(dp,~(dev|(v['primary_kw']<-1e-8)));check((dis[pv>1e-9]<=np.maximum(0,s[pv>1e-9]-CAP*r)*EB+1e-8).all(),'daytime reserve')
                sr=su[(su.policy==policy)&(su.reserve==r)].iloc[0]
                near([sr.strict_adverse,sr.engineering_adverse,sr.strict_rescued_vs_hold,sr.strict_introduced_vs_hold,sr.engineering_rescued_vs_hold,sr.engineering_introduced_vs_hold,sr.grid_import_kwh,sr.loss_kwh,sr.inverter_kwh,sr.curtail_dc_kwh,sr.mean_soc,sr.min_soc,sr.charge_dc_kwh,sr.discharge_dc_kwh],[sb.sum(),eb.sum(),( ~hs&~sb).sum(),(hs&sb).sum(),(~he&~eb).sum(),(he&eb).sum(),v['primary_kw'].sum(),v['loss_w'].sum()/1000,p.sum(),curt.sum(),s.mean(),end.min(),ch.sum(),dis.sum()])
                digest=pub.sha(np.ascontiguousarray(s,dtype='<f8').tobytes())
                if digest in unique:np.testing.assert_array_equal(s,unique[digest])
                else:unique[digest]=s.copy()
                mapping.append(dict(label=label,policy=policy,reserve=r,soc_sha256=digest));rows+=len(a)
        allsum.append(su)
        print('ER54H_AUDIT '+json.dumps(dict(label=label,rows=26280,new_AC_original=len(q))),flush=True)
    check(rows==105120 and len(mapping)==12,'total annual scope')
    annual=pd.concat(allsum,ignore_index=True);ids=list(unique);mp=pd.DataFrame(mapping)
    print('ER54H_UNIQUE '+json.dumps(dict(logical=12,unique=len(ids))),flush=True)
    oldraw,_=archive(K,KH,8);old24=readcsv(gzip.decompress(oldraw['outage_events.csv.gz']))
    prev,prevrec=archive(PREVIOUS,'422fd6080e0ae6d9db3a1c2a482d5a958c96369181072ec19985776da6eb427c',14);check(prevrec['unique_soc_trajectories']==12,'RELEASE outage parent')
    with np.load(io.BytesIO(prev['soc_vectors.npz']),allow_pickle=False) as z:
        np.testing.assert_array_equal(z['timestamp'],clock);prev_ids=z['soc_sha256'].tolist();prev_soc=z['soc']
    for id in set(ids)&set(prev_ids):np.testing.assert_array_equal(unique[id],prev_soc[prev_ids.index(id)])
    fresh_ids=[id for id in ids if id not in prev_ids]
    # HOLD vectors may be exactly identical; reuse full old metrics for 72/168/336 and 24h ENS/served/end where available. To retain uniform full 24h event schema, record missing first/longest as NaN for exact HOLD matches, not new computation.
    base_ids={pub.sha(np.ascontiguousarray(s,dtype='<f8').tobytes()):r for r,s in base_soc.items()}
    fresh_ids=[id for id in fresh_ids if id not in base_ids]
    for id in set(ids)&set(base_ids):np.testing.assert_array_equal(unique[id],base_soc[base_ids[id]])
    hold={};summary=[];trade=[];files={};previous_summary=readcsv(prev['outage_summary.csv']);previous_trade=readcsv(prev['tradeoff.csv'])
    for mode in MODES:
        folder='continuous-pv' if mode=='PV' else 'continuous-no-pv'
        older,_=archive(OLD_BASE+folder+'/',HASHES[folder],9);old_data={}
        for r in (.2,.4,.6):
            name='NOMINAL_R'+str(round(r*100));q=old24[(old24.soc_source==name)&(old24.outage_hypothesis==('IDEAL_POOL_PV' if mode=='PV' else 'IDEAL_POOL_NO_PV'))]
            np.testing.assert_array_equal(q.start_timestamp,clock[:8737]);near(q.initial_soc_kwh,base_soc[r][:8737]);hold[r,24]=q.ens_kwh.to_numpy();old_data[r,24]=np.column_stack([q.demand_kwh,q.ens_kwh,q.unserved_hours,np.full(len(q),np.nan),np.full(len(q),np.nan),q.end_soc_kwh])
            with np.load(io.BytesIO(older[name+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);near(z['initial_soc'],base_soc[r]);np.testing.assert_array_equal(z['columns'],CONT_KEYS)
                ds=z['durations'].tolist();a=z['data'];lens=z['valid_counts']
                for k in DURS[1:]:
                    j=ds.index(k);n=8761-k;check(int(lens[j])==n,'old event coverage');hold[r,k]=a[j,:n,1].copy();old_data[r,k]=a[j,:n].copy()
        # vectorize across all unique SOC trajectories; no repeated exact SOC initial vectors
        soc=np.stack([unique[x] for x in fresh_ids]) if fresh_ids else np.empty((0,8760));ix=np.arange(8760);ens=np.zeros_like(soc);un=np.zeros_like(soc);first=np.full_like(soc,-1.);run=np.zeros_like(soc);long=np.zeros_like(soc);od=np.zeros(8760)
        for k in range(1,337):
            n=8761-k;ix=ix[:n];soc=soc[:,:n];ens=ens[:,:n];un=un[:,:n];first=first[:,:n];run=run[:,:n];long=long[:,:n];od=od[:n]
            d=dm[ix+k-1];sol=pv[ix+k-1] if mode=='PV' else np.zeros(n)
            soc,service,c,di,cu=step(soc,sol,d,FLOOR);short=np.maximum(0,d-service);bad=short>1e-8
            ens+=short;od+=d;un+=bad;first=np.where((first<0)&bad,k-1,first);run=np.where(bad,run+1,0);long=np.maximum(long,run)
            if k not in DURS:continue
            fresh=np.stack([np.broadcast_to(od,ens.shape),ens,un,first,long,soc],axis=-1)
            check(np.isfinite(fresh).all() and (ens<=od+1e-8).all(),'event bounds')
            with np.load(io.BytesIO(prev[mode+'_'+str(k)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock[:n]);np.testing.assert_array_equal(z['columns'],CONT_KEYS);np.testing.assert_array_equal(z['soc_sha256'],prev_ids);previous=z['data']
            data=np.stack([previous[prev_ids.index(id)] if id in prev_ids else old_data[base_ids[id],k] if id in base_ids else fresh[fresh_ids.index(id)] for id in ids]);check(np.isfinite(data[:,:,[0,1,2,5]]).all(),'event known metrics')
            files[mode+'_'+str(k)+'.npz']=npz(timestamp=clock[:n],soc_sha256=np.array(ids),data=data,columns=np.array(CONT_KEYS))
            for z in mp.itertuples(index=False):
                x=data[ids.index(z.soc_sha256)];old=hold[z.reserve,k];benefit=old-x[:,1]
                if np.isnan(x).any():
                    # exact prior HOLD 24h lacks first/long run fields; preserve missingness explicitly
                    st=dict(events=len(x),mean_demand_kwh=float(x[:,0].mean()),mean_ens_kwh=float(x[:,1].mean()),median_ens_kwh=float(np.median(x[:,1])),p95_ens_kwh=float(np.quantile(x[:,1],.95)),max_ens_kwh=float(x[:,1].max()),fully_served_events=int((x[:,1]<=1e-8).sum()),mean_served_fraction=float(np.mean(1-x[:,1]/np.maximum(x[:,0],1e-12))),mean_unserved_hours=float(x[:,2].mean()),max_unserved_run_h=np.nan,median_first_unserved_offset_if_failed=np.nan)
                else:st=stat(x,CONT_KEYS)
                sr=annual[(annual.label==z.label.split('-')[0])&(annual.case==('DISTANCE_ALTERNATE_AAC'+z.label.split('-')[1]))&(annual.policy==z.policy)&(annual.reserve==z.reserve)].iloc[0]
                hr=annual[(annual.label==sr.label)&(annual.case==sr.case)&(annual.policy=='HOLD_ARCHIVE')&(annual.reserve==z.reserve)].iloc[0]
                delta=float(sr.grid_import_kwh-hr.grid_import_kwh);gain=float(benefit.mean())
                summary.append(dict(label=z.label,policy=z.policy,reserve=z.reserve,soc_sha256=z.soc_sha256,pv_mode=mode,duration_h=k,**st))
                trade.append(dict(label=z.label,policy=z.policy,reserve=z.reserve,pv_mode=mode,duration_h=k,events=n,hold_mean_ens_kwh=float(old.mean()),release_mean_ens_kwh=st['mean_ens_kwh'],hold_full=int((old<=1e-8).sum()),release_full=st['fully_served_events'],mean_ens_avoided_kwh=gain,improved_events=int((benefit>1e-8).sum()),worsened_events=int((benefit<-1e-8).sum()),unchanged_events=int((abs(benefit)<=1e-8).sum()),annual_import_increment_kwh=delta,historical_cost_increment_usd=.29*delta,break_even_event_rate_times_voll=.29*delta/gain if gain>0 else np.nan))
            print('ER54H_OUTAGE '+json.dumps(dict(mode=mode,duration=k,unique_soc=len(ids),unique_events=len(fresh_ids)*n,logical_events=12*n)),flush=True)
    logical=12*2*sum(8761-k for k in DURS);new=len(fresh_ids)*2*sum(8761-k for k in DURS)
    check(len(summary)==len(trade)==96,'comparison coverage')
    for n,t in [('annual.csv',annual),('soc_mapping.csv',mp),('outage_summary.csv',pd.DataFrame(summary)),('tradeoff.csv',pd.DataFrame(trade))]:files[n]=t.to_csv(index=False,lineterminator='\n').encode()
    files['soc_vectors.npz']=npz(timestamp=clock,soc_sha256=np.array(ids),soc=np.stack([unique[x] for x in ids]))
    # Keep prior RELEASE comparison alongside new HOLD-first results without re-executing.
    files['all_policy_tradeoff.csv']=pd.concat([previous_trade,pd.DataFrame(trade)],ignore_index=True).to_csv(index=False,lineterminator='\n').encode()
    for n,b in files.items():out.save(n,b)
    out.finish(dict(stage='HOLD_FIRST_ANNUAL_AUDIT_AND_CONDITIONAL_OUTAGES',snapshot_commit=commit,source_manifest_sha256=manifest_pins,annual_files_verified=36,annual_rows=rows,original_new_AC=n_ac,original_pilot_parity=parity,logical_soc_trajectories=12,unique_soc_trajectories=len(ids),new_unique_soc_trajectories=len(fresh_ids),logical_event_rows=logical,new_unique_events=new,hold_events_reused=True,release_events_reused=True,new_AC=0,new_LP=0,actual_island_claim=False))
if __name__=='__main__':main()
