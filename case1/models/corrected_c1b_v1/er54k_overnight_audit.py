"""Independent exact-byte readback of nine overnight jobs; no AC, LP or dispatch."""
import io,json
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er54k_pins import PARENT,BPINS,CPINS,OPIN,SOURCE
from er54d_studyb_annual import BASE,HASH,HYP,KEYS,FLAGS,archive,near,readcsv
from er54g_annual_release import COMMON,ENERGY,DEV,MODEL,CAP,ETA,EB,annual_energy
from wp1_overnight import CONT_KEYS,stat
def cflags(a,p):
    v={k:a[:,j] for j,k in enumerate(COMMON)}
    therm=(v['max_half_a']>5000/240+1e-8)|(v['primary_a']>5000/7621+1e-8)|(v['conductor_overload']>0)
    dev=(v['u1_current_a']>DEV[MODEL][1]+1e-8)|((p>1e-9)&((v['u1_ll_v']<=211.2)|(v['u1_ll_v']>=264)))|(v['primary_kw']<-1e-8)
    strict=(v['min_all_lv_pu']<.95)|(v['max_all_lv_pu']>1.05)|(v['u1_ll_v']<228)|(v['u1_ll_v']>252)|therm|dev
    eng=(v['min_house_pu']<.90)|(v['max_house_pu']>1.10)|therm|dev
    return np.column_stack([strict,eng])
def main():
    out=Output('er54k-overnight-audit');rows=[];n_ac=0;files=0;case_hours=0;events=0
    g,gr=archive(BASE,HASH,5);geom=json.loads(g['geometry.json'])
    for k,h in BPINS.items():
        raw,rec=archive(PARENT+'overnight-b-'+k+'/',h,12)
        check(rec['source_commit']==SOURCE and rec['new_AC']==52572 and rec['nonconverged']==0 and rec['dss_witnesses']==18,'B identity')
        s=readcsv(raw['summary.csv']);gg=json.loads(raw['geometry.json']);w=readcsv(raw['witnesses.csv'])
        check(len(s)==len(gg)==6 and len(w)==18 and set(zip(s.hypothesis,s.reconnections))=={(h,n) for h in HYP for n in (1,3)},'B keys')
        for q in s.itertuples(index=False):
            m=next(x for x in gg if x['hypothesis']==q.hypothesis and x['reconnections']==q.reconnections)
            original=[x for x in geom if x['label']==q.label and x['site']=={'N12':'B_G0329_S1','N14':'B_G0391_S1'}[q.site] and x['hypothesis']==q.hypothesis]
            check(len(original)==2 and all(x['terminals']==m['terminals'] for x in original),'unchanged terminal scope')
            allowed={(e['parent'],e['child'],e['length_m']) for x in original for e in x['edges']}
            check(all((e['parent'],e['child'],e['length_m']) in allowed for e in m['edges']) and len(m['edges'])==int(q.site[1:]),'signed edge membership')
            near(sum(e['length_m'] for e in m['edges']),q.route_m)
            with np.load(io.BytesIO(raw[q.hypothesis+'_H'+str(q.reconnections)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(pd.to_datetime(z['timestamp']).to_numpy(),pd.date_range('2025-01-01',periods=8760,freq='h').to_numpy())
                np.testing.assert_array_equal(z['metric_keys'],KEYS);np.testing.assert_array_equal(z['flag_keys'],FLAGS)
                a=z['metrics'];v=z['voltage_v'];i=z['current_a'];f=z['flags'];kw=z['house_demand_kw'];ev=z['evidence'];hi=z['house_voltage_indices'];vb=z['voltage_base'];lim=z['current_limit'];hs=z['house_ids'];legs=z['house_legs']
            check(a.shape==(8760,17) and f.shape==(8760,8) and np.isfinite(a).all() and np.isfinite(v).all() and np.isfinite(i).all() and np.isin(ev,[1,2]).all() and (ev==1).sum()==1,'full vectors')
            check(kw.shape==(8760,len(hs)) and all(m['terminals'][x][1]==l for x,l in zip(hs,legs)),'frozen household leg')
            near(kw.sum(axis=0),1898.);near(a[:,0],(v[:,hi]/120).min(axis=1));near(a[:,1],(v[:,hi]/120).max(axis=1));near(a[:,2],(v/vb).min(axis=1));near(a[:,3],(v/vb).max(axis=1))
            near(a[:,9],(i-lim).max(axis=1));near(a[:,7],a[:,13:16].sum(axis=1));near((a[:,6]-kw.sum(axis=1))*1000,a[:,7],2.)
            house=(a[:,0]<.90)|(a[:,1]>1.10);half=a[:,4]>10000/240+1e-8;pri=a[:,5]>10000/7621+1e-8;co=a[:,9]>1e-8;ex=a[:,6]<-1e-8
            eng=house|half|pri|co|ex;strict=eng|(a[:,2]<.95)|(a[:,3]>1.05)
            np.testing.assert_array_equal(f,np.column_stack([strict,eng,house,half,pri,co,ex,np.zeros(8760,bool)]))
            for j,name in enumerate(FLAGS):check(int(f[:,j].sum())==getattr(q,name+'_hours'),'summary flags')
            near([kw.sum(),a[:,6].sum(),a[:,7].sum()/1000,a[:,0].min(),a[:,1].max()],[q.annual_demand_kwh,q.solved_import_kwh,q.solved_loss_kwh,q.min_house_pu,q.max_house_pu])
            rows.append(dict(mode='B',case=k,hypothesis=q.hypothesis,reconnections=q.reconnections,rows=8760,strict_adverse=int(strict.sum()),engineering_adverse=int(eng.sum())))
            case_hours+=8760
        files+=13;n_ac+=rec['new_AC'];emit('ER54K_AUDIT_B',dict(case=k,rows=52560))
    for k,h in CPINS.items():
        raw,rec=archive(PARENT+'overnight-corner-'+k+'/',h,7);s=readcsv(raw['summary.csv'])
        check(rec['source_commit']==SOURCE and rec['retained_rows']==26280 and rec['nonconverged']==rec['partial_hits']==0 and len(s)==3,'corner identity')
        with np.load(io.BytesIO(raw['probes.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw')+COMMON));pr=z['rows']
        check(len(pr)==rec['new_AC'] and np.isfinite(pr).all() and len(np.unique(pr[:,:2],axis=0))==len(pr),'novel state keys')
        energy=annual_energy();dm=energy[energy.reserve==.2].demand_kw.to_numpy();pv=energy[energy.reserve==.2].pv_available_dc_kw.to_numpy();clock=energy[energy.reserve==.2].timestamp.to_numpy(dtype=str)
        for q in s.itertuples(index=False):
            with np.load(io.BytesIO(raw['R'+str(round(q.reserve*100))+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['nominal_columns'],ENERGY);np.testing.assert_array_equal(z['metric_keys'],COMMON)
                a=z['nominal_rows'];m=z['metrics'];f=z['flags'];ev=z['evidence']
            check(a.shape==(8760,len(ENERGY)) and m.shape==(8760,len(COMMON)) and np.isfinite(a).all() and np.isfinite(m).all() and not np.isin(ev,['PARTIAL_DEVICE_FAIL','NONCONVERGED']).any(),'corner complete')
            soc,end,p,d,ch,dis,curt,reason,sp,ep,same,hp=a.T
            near(soc[1:],end[:-1]);near(soc[0],end[-1]);near(end,soc+EB*ch-dis/EB);near(pv,d+ch+curt);near(p,ETA*(d+dis));near(m[:,COMMON.index('primary_kw')],dm-p+m[:,COMMON.index('loss_w')]/1000)
            ff=cflags(m,p);np.testing.assert_array_equal(f,ff)
            check(int(ff[:,0].sum())==q.strict_adverse and int(ff[:,1].sum())==q.engineering_adverse,'corner summary')
            check(int(((sp==1)&ff[:,0]).sum())==q.strict_introduced_vs_nominal and int(((ep==1)&ff[:,1]).sum())==q.engineering_introduced_vs_nominal,'corner transitions')
            rows.append(dict(mode='CORNER',case=k,reserve=q.reserve,rows=8760,strict_adverse=int(ff[:,0].sum()),engineering_adverse=int(ff[:,1].sum())));case_hours+=8760
        files+=8;n_ac+=rec['new_AC'];emit('ER54K_AUDIT_CORNER',dict(case=k,rows=26280))
    raw,rec=archive(PARENT+'overnight-hold-first-outages/',OPIN,15)
    check(rec['source_commit']==SOURCE and rec['annual_rows']==105120 and rec['unique_soc_trajectories']==rec['new_unique_soc_trajectories']==12 and rec['new_unique_events']==826656,'outage identity')
    sm=readcsv(raw['outage_summary.csv']);mp=readcsv(raw['soc_mapping.csv']);tr=readcsv(raw['tradeoff.csv'])
    check(len(sm)==len(tr)==96 and len(mp)==12,'outage summary population')
    with np.load(io.BytesIO(raw['soc_vectors.npz']),allow_pickle=False) as z:
        ids=z['soc_sha256'].tolist();soc=z['soc'];clock=z['timestamp']
    check(soc.shape==(12,8760) and set(ids)==set(mp.soc_sha256),'unique SOC')
    for id,s in zip(ids,soc):check(pub.sha(np.ascontiguousarray(s,dtype='<f8').tobytes())==id,'SOC vector identity')
    energy=annual_energy();dm=energy[energy.reserve==.2].demand_kw.to_numpy();np.testing.assert_array_equal(clock,energy[energy.reserve==.2].timestamp)
    for mode in ('PV','NO_PV'):
        for dur in (24,72,168,336):
            n=8761-dur
            with np.load(io.BytesIO(raw[mode+'_'+str(dur)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock[:n]);np.testing.assert_array_equal(z['soc_sha256'],ids);np.testing.assert_array_equal(z['columns'],CONT_KEYS);x=z['data']
            check(x.shape==(12,n,6) and np.isfinite(x).all(),'outage shape')
            demand=np.convolve(dm,np.ones(dur),mode='valid')
            near(x[:,:,0],np.broadcast_to(demand,(12,n)),1e-7)
            check((x[:,:,1]>=-1e-8).all() and (x[:,:,1]<=x[:,:,0]+1e-8).all() and (x[:,:,2]>=0).all() and (x[:,:,2]<=dur).all() and (x[:,:,4]<=x[:,:,2]).all() and (x[:,:,5]>=.2*CAP-1e-8).all() and (x[:,:,5]<=CAP+1e-8).all(),'outage physical bounds')
            for q in mp.itertuples(index=False):
                a=x[ids.index(q.soc_sha256)];st=stat(a,CONT_KEYS);s=sm[(sm.label==q.label)&(sm.reserve==q.reserve)&(sm.pv_mode==mode)&(sm.duration_h==dur)]
                check(len(s)==1,'outage summary key');s=s.iloc[0]
                for k,v in st.items():near(float(s[k]),float(v))
                t=tr[(tr.label==q.label)&(tr.reserve==q.reserve)&(tr.pv_mode==mode)&(tr.duration_h==dur)].iloc[0]
                near(t.release_mean_ens_kwh,st['mean_ens_kwh']);check(t.release_full==st['fully_served_events'] and t.improved_events+t.worsened_events+t.unchanged_events==n,'outage tradeoff count')
                near(t.mean_ens_avoided_kwh,t.hold_mean_ens_kwh-t.release_mean_ens_kwh)
            events+=12*n
    files+=16
    check(files==100 and case_hours==315360 and events==826656 and n_ac==223122,'campaign totals')
    out.save('annual_readback.csv',pd.DataFrame(rows).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='OVERNIGHT_INDEPENDENT_READBACK',parent_pipeline='3198519850',signed_files=files,annual_rows=case_hours,outage_rows=events,original_new_AC=n_ac,new_AC=0,new_LP=0,new_dispatch=0))
if __name__=='__main__':main()
