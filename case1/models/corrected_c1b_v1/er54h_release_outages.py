"""ER54h signed annual audit and matched actual-SOC conditional outages.
No repeated HOLD dispatch or AC/LP. Deduplicate identical initial-SOC vectors.
"""
import io,json,os,sys,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from case1.workflows import runner_signed_publication_v1 as pub
from er54g_annual_release import ENERGY,COMMON,POLICIES,strict,engineering,P_MAX,CH_MAX,DIS_MAX,CAP,ETA,EB,DEV,MODEL,archive,near,readcsv,annual_energy
from wp1_overnight import step,stat,npz,fixtures,CONT_KEYS,FLOOR,K,KH
from wp1_overnight_audit import BASE as OLD_BASE,HASHES
PARENT='case1/studies/architecture_comparison/outputs/er54g_annual_release/pipeline_3196976641/'
PINS={'PF95_L16-1_0':'1819b2193c3e9d55eb11c309efbe69222b94e1c48a9ff8b488f9b8106ddd9101','PF95_L16-2':'b7fe62e4818a3bb02a22278de4429d5cd54fa93253a5d877e308d8c4577adb20','PF98_L10-1_0':'0cc18bf1c8b9891253fd941dc2b24ff8dec1c437cb4f634fb0fbf43f92561f0f','PF98_L10-2':'d5857fe748d93b10fe4ff94b725f8b5913389f465b5c968fb28bd0b743a05e88'}
DURS=(24,72,168,336)
MODES=('PV','NO_PV')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    pid=pub.gate();check(fixtures()==6,'outage fixtures')
    energy=annual_energy();e=energy[energy.reserve==.2];clock=e.timestamp.to_numpy(dtype=str);pv=e.pv_available_dc_kw.to_numpy();dm=e.demand_kw.to_numpy()
    check(len(clock)==8760,'clock')
    base_soc={r:energy[energy.reserve==r].soc_start_kwh.to_numpy() for r in (.2,.4,.6)}
    allsum=[];unique={};mapping=[];n_ac=0;parity=0;rows=0
    for label,h in PINS.items():
        raw,rec=archive(PARENT+label+'/',h,11);su=readcsv(raw['summary.csv'])
        check(rec['retained_rows']==52560 and rec['annual_trajectories']==6 and rec['nonconverged']==0 and len(su)==9,'annual receipt')
        check(not su.duplicated(['policy','reserve']).any(),'annual summary key')
        pr=[]
        for i in (1,2):
            with np.load(io.BytesIO(raw['probes_'+str(i)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw','converged')+COMMON));pr.append(z['rows'])
        q=np.concatenate(pr);check(len(q)==rec['new_AC'] and np.isfinite(q).all() and (q[:,2]==1).all() and len(np.unique(q[:,:2],axis=0))==len(q),'new probe keys')
        near(q[:,3+COMMON.index('primary_kw')],dm[q[:,0].astype(int)]-q[:,1]+q[:,3+COMMON.index('loss_w')]/1000)
        n_ac+=len(q);parity+=rec['pilot_parity']
        for policy in POLICIES:
            for r in (.2,.4,.6):
                with np.load(io.BytesIO(raw[policy+'_R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);near(z['pv_kw'],pv)
                    np.testing.assert_array_equal(z['columns'],ENERGY);np.testing.assert_array_equal(z['metric_keys'],COMMON)
                    a=z['rows'];m=z['metrics'];hs=z['hold_strict_pass'];he=z['hold_engineering_pass'];ev=z['evidence']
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
                if policy=='ENGINEERING_RELEASE':check(not ((same==1)&eb&(pv<=1e-9)).any(),'same SOC guard')
                sr=su[(su.policy==policy)&(su.reserve==r)].iloc[0]
                near([sr.strict_adverse,sr.engineering_adverse,sr.strict_rescued_vs_hold,sr.strict_introduced_vs_hold,sr.engineering_rescued_vs_hold,sr.engineering_introduced_vs_hold,sr.grid_import_kwh,sr.loss_kwh,sr.inverter_kwh,sr.curtail_dc_kwh,sr.mean_soc,sr.min_soc,sr.charge_dc_kwh,sr.discharge_dc_kwh],[sb.sum(),eb.sum(),( ~hs&~sb).sum(),(hs&sb).sum(),(~he&~eb).sum(),(he&eb).sum(),v['primary_kw'].sum(),v['loss_w'].sum()/1000,p.sum(),curt.sum(),s.mean(),end.min(),ch.sum(),dis.sum()])
                digest=pub.sha(np.ascontiguousarray(s,dtype='<f8').tobytes())
                if digest in unique:np.testing.assert_array_equal(s,unique[digest])
                else:unique[digest]=s.copy()
                mapping.append(dict(label=label,policy=policy,reserve=r,soc_sha256=digest));rows+=len(a)
        allsum.append(su)
        print('ER54H_AUDIT '+json.dumps(dict(label=label,rows=52560,new_AC_original=len(q))),flush=True)
    check(rows==210240 and n_ac==27472 and parity==420 and len(mapping)==24,'total annual scope')
    annual=pd.concat(allsum,ignore_index=True);ids=list(unique);mp=pd.DataFrame(mapping)
    print('ER54H_UNIQUE '+json.dumps(dict(logical=24,unique=len(ids))),flush=True)
    oldraw,_=archive(K,KH,8);old24=readcsv(gzip.decompress(oldraw['outage_events.csv.gz']))
    hold={};summary=[];trade=[];files={}
    for mode in MODES:
        folder='continuous-pv' if mode=='PV' else 'continuous-no-pv'
        older,_=archive(OLD_BASE+folder+'/',HASHES[folder],9)
        for r in (.2,.4,.6):
            name='NOMINAL_R'+str(round(r*100));q=old24[(old24.soc_source==name)&(old24.outage_hypothesis==('IDEAL_POOL_PV' if mode=='PV' else 'IDEAL_POOL_NO_PV'))]
            np.testing.assert_array_equal(q.start_timestamp,clock[:8737]);near(q.initial_soc_kwh,base_soc[r][:8737]);hold[r,24]=q.ens_kwh.to_numpy()
            with np.load(io.BytesIO(older[name+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);near(z['initial_soc'],base_soc[r]);np.testing.assert_array_equal(z['columns'],CONT_KEYS)
                ds=z['durations'].tolist();a=z['data'];lens=z['valid_counts']
                for k in DURS[1:]:
                    j=ds.index(k);n=8761-k;check(int(lens[j])==n,'old event coverage');hold[r,k]=a[j,:n,1].copy()
        # vectorize across all unique SOC trajectories; no repeated exact SOC initial vectors
        soc=np.stack([unique[x] for x in ids]);ix=np.arange(8760);ens=np.zeros_like(soc);un=np.zeros_like(soc);first=np.full_like(soc,-1.);run=np.zeros_like(soc);long=np.zeros_like(soc);od=np.zeros(8760)
        for k in range(1,337):
            n=8761-k;ix=ix[:n];soc=soc[:,:n];ens=ens[:,:n];un=un[:,:n];first=first[:,:n];run=run[:,:n];long=long[:,:n];od=od[:n]
            d=dm[ix+k-1];sol=pv[ix+k-1] if mode=='PV' else np.zeros(n)
            soc,service,c,di,cu=step(soc,sol,d,FLOOR);short=np.maximum(0,d-service);bad=short>1e-8
            ens+=short;od+=d;un+=bad;first=np.where((first<0)&bad,k-1,first);run=np.where(bad,run+1,0);long=np.maximum(long,run)
            if k not in DURS:continue
            data=np.stack([np.broadcast_to(od,ens.shape),ens,un,first,long,soc],axis=-1)
            check(np.isfinite(data).all() and (ens<=od+1e-8).all(),'event bounds')
            files[mode+'_'+str(k)+'.npz']=npz(timestamp=clock[:n],soc_sha256=np.array(ids),data=data,columns=np.array(CONT_KEYS))
            for z in mp.itertuples(index=False):
                x=data[ids.index(z.soc_sha256)];st=stat(x,CONT_KEYS);old=hold[z.reserve,k];benefit=old-x[:,1]
                sr=annual[(annual.label==z.label.split('-')[0])&(annual.case==('DISTANCE_ALTERNATE_AAC'+z.label.split('-')[1]))&(annual.policy==z.policy)&(annual.reserve==z.reserve)].iloc[0]
                hr=annual[(annual.label==sr.label)&(annual.case==sr.case)&(annual.policy=='HOLD_ARCHIVE')&(annual.reserve==z.reserve)].iloc[0]
                delta=float(sr.grid_import_kwh-hr.grid_import_kwh);gain=float(benefit.mean())
                summary.append(dict(label=z.label,policy=z.policy,reserve=z.reserve,soc_sha256=z.soc_sha256,pv_mode=mode,duration_h=k,**st))
                trade.append(dict(label=z.label,policy=z.policy,reserve=z.reserve,pv_mode=mode,duration_h=k,events=n,hold_mean_ens_kwh=float(old.mean()),release_mean_ens_kwh=st['mean_ens_kwh'],hold_full=int((old<=1e-8).sum()),release_full=st['fully_served_events'],mean_ens_avoided_kwh=gain,improved_events=int((benefit>1e-8).sum()),worsened_events=int((benefit<-1e-8).sum()),unchanged_events=int((abs(benefit)<=1e-8).sum()),annual_import_increment_kwh=delta,historical_cost_increment_usd=.29*delta,break_even_event_rate_times_voll=.29*delta/gain if gain>0 else np.nan))
            print('ER54H_OUTAGE '+json.dumps(dict(mode=mode,duration=k,unique_soc=len(ids),unique_events=len(ids)*n,logical_events=24*n)),flush=True)
    logical=24*2*sum(8761-k for k in DURS);new=len(ids)*2*sum(8761-k for k in DURS)
    check(len(summary)==len(trade)==192,'comparison coverage')
    for n,t in [('annual.csv',annual),('soc_mapping.csv',mp),('outage_summary.csv',pd.DataFrame(summary)),('tradeoff.csv',pd.DataFrame(trade))]:files[n]=t.to_csv(index=False,lineterminator='\n').encode()
    files['soc_vectors.npz']=npz(timestamp=clock,soc_sha256=np.array(ids),soc=np.stack([unique[x] for x in ids]))
    rec=dict(stage='ER54H_ANNUAL_AUDIT_AND_CONDITIONAL_OUTAGES',pipeline=pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],annual_files_verified=48,annual_rows=rows,original_new_AC=n_ac,original_pilot_parity=parity,logical_soc_trajectories=24,unique_soc_trajectories=len(ids),logical_event_rows=logical,new_unique_events=new,hold_events_reused=True,new_AC=0,new_LP=0,actual_island_claim=False,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec);out=pub.ROOT/'remote-research'/'er54h-release-outages';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er54h-release-outages',pid);data={prefix+n:b for n,b in files.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er54h-release-outages',pipeline_id=pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    print('ER54H_RECEIPT '+json.dumps(rec),flush=True);pub.publish_exact('er54h-release-outages',prefix,data,pid)
if __name__=='__main__':main()
