"""ER5.3j conditional annual local-inhibit chronology, matched severe alternate geometry.
Synthetic constant source corners and hourly held load/weather. 10-min numerical control
assumption, not actual firmware or relay timing. No further curve tuning or equipment choice.
"""
import argparse,gzip,io,json,os
import numpy as np
import pandas as pd
from er53i_local_voltage import (ROOT,ident,loads,load_sources,solve,compare,near,readcsv,archive,DEV,MODEL,COMMON,case_spec,metrics,classify,annual_energy,CAP,ETA,EB,DT,STEPS,FLOOR,PN,P_MAX,CH_MAX,DIS_MAX,decision,energy_step,echeck,classify_row,window,G,GH,fixtures)
from er53h_reclassification import flags
from case1.workflows import runner_signed_publication_v1 as pub
I='case1/studies/architecture_comparison/outputs/er53i_local_voltage_pilot/pipeline_3192849844/'
IH='3dee5a5333a220c2b14d08bfdf868755b6cdcfcc3eca96d98d207ade5122278c'
LABEL='PF95_L16'
HYP='DISTANCE_ALTERNATE'
CORNERS=((.97,-1),(1.03,0))
POLICIES=('UNCONTROLLED','WINDOW_ONLY')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def audit_i():
    raw,rec=archive(I,IH,7);q=readcsv(gzip.decompress(raw['steps.csv.gz']));a=readcsv(raw['fixtures.csv']);s=readcsv(raw['summary.csv'])
    keys=['label','case','timestamp','source_pu','tap','policy'];require(len(q)==rec['steps']==33840 and len(a)==5640 and len(s)==288 and rec['nonconverged']==0,'I identity')
    require(not q.duplicated(keys+['tick']).any() and not a.duplicated(keys).any(),'I uniqueness')
    near(q.soc_end,q.soc_start+DT*(EB*q.charge_dc_kw-q.discharge_dc_kw/EB));near(q.pv_dc_kw,q.pv_direct_dc_kw+q.charge_dc_kw+q.curtail_dc_kw);near(q.p_kw,ETA*(q.pv_direct_dc_kw+q.discharge_dc_kw));near(q.primary_kw,q.gross_kw-q.p_kw+q.loss_w/1000)
    require((q.soc_end>=FLOOR-1e-8).all() and (q.soc_end<=CAP+1e-8).all() and (q.charge_dc_kw*q.discharge_dc_kw==0).all(),'I energy bounds')
    f=flags(q.min_house_pu,q.max_house_pu,q.min_all_lv_pu,q.max_all_lv_pu,q.u1_ll_v,q.p_kw,q.u1_current_a,q.max_half_a,q.primary_a,q.conductor_overload,q.primary_kw<-1e-8)
    np.testing.assert_array_equal(q.strict_pass,1-f['strict_fail'].astype(int));np.testing.assert_array_equal(q.reference_engineering_pass,1-f['reference_engineering_fail'].astype(int))
    z=q.groupby(keys,sort=False);require((z.size()==6).all(),'I fixture shape')
    near(z.soc_start.shift(-1).dropna(),q.soc_end[q.tick<5]);near(z.observed_u1_v.shift(-1).dropna(),q.u1_ll_v[q.tick<5])
    for n,m in [('lock_start','lock_end'),('dwell_start','dwell_end')]:np.testing.assert_array_equal(z[n].shift(-1).dropna(),q[m][q.tick<5])
    for row in q.itertuples(index=False):
        locked,dwell,cap=decision(row.policy,row.observed_u1_v,bool(row.lock_start),int(row.dwell_start))
        near(cap,row.cap_kw)
        e=energy_step(row.soc_start,row.pv_dc_kw,row.gross_kw,cap,locked)
        near(e['p'],row.trial_p_kw)
        if row.ideal_trip:locked=True;dwell=0;e=energy_step(row.soc_start,row.pv_dc_kw,row.gross_kw,0.,True)
        require(int(locked)==row.lock_end and dwell==row.dwell_end,'I lock decision')
        near([e['end'],e['p'],e['direct'],e['charge'],e['discharge'],e['curtail']],[row.soc_end,row.p_kw,row.pv_direct_dc_kw,row.charge_dc_kw,row.discharge_dc_kw,row.curtail_dc_kw])
    for n,c in [('strict_pass','strict_pass_intervals'),('reference_engineering_pass','reference_engineering_pass_intervals'),('ideal_trip','ideal_trips')]:
        x=z[n].sum().rename('recomputed').reset_index().merge(a[keys+[c]],on=keys,validate='one_to_one');require(len(x)==5640,'I fixture join');np.testing.assert_array_equal(x.recomputed,x[c])
    for c in ('strict_whole_fixture_pass','reference_engineering_whole_fixture_pass'):
        v=a[c.replace('_whole_fixture_pass','_pass_intervals')]==6;np.testing.assert_array_equal(a[c],v.astype(int))
    require(int(q.ideal_trip.sum())==738 and rec['new_AC']+rec['archive_requests']+rec['same_new_state_requests']==len(q)+int(q.ideal_trip.sum()),'I state accounting')
    return q,rec
def main(trunk):
    pipeline=pub.gate();nf=fixtures();iq,irec=audit_i();gr,gc=archive(G,GH,7);g=readcsv(gr['points.csv']);require(len(g)==19566 and gc['nonconverged_rows']==0,'G identity')
    source=load_sources();energy=annual_energy();e=energy[energy.reserve==.2]
    case=ident(HYP,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,LABEL,HYP,trunk)
    hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1);at={stamp:t for t,stamp in enumerate(clock)}
    np.testing.assert_array_equal(e.timestamp,clock);near(e.demand_kw,gross)
    pv=e.pv_available_dc_kw.to_numpy();known={};partial={};cache={};witness=[];checked=set()
    counts=dict(archive_requests=0,partial_trial_requests=0,same_new_state_requests=0,new_AC=0,nonconverged=0)
    def store(key,r):
        if key in known:near([r[n] for n in COMMON],[known[key][n] for n in COMMON],1e-7)
        else:known[key]=r
    for s in g[(g.label==LABEL)&(g.case==case)].itertuples(index=False):
        if (s.source_pu,s.tap) in CORNERS:store((at[s.timestamp],float(s.source_pu),int(s.tap),float(s.injection_kw)),{n:float(getattr(s,n)) for n in COMMON})
    for s in iq[(iq.label==LABEL)&(iq.case==case)].itertuples(index=False):
        if (s.source_pu,s.tap) not in CORNERS:continue
        k=(at[s.timestamp],float(s.source_pu),int(s.tap),float(s.p_kw));store(k,{n:float(getattr(s,n)) for n in COMMON})
        k=(at[s.timestamp],float(s.source_pu),int(s.tap),float(s.trial_p_kw))
        if k in partial:near(partial[k],[s.trial_u1_v,s.trial_device_fail],1e-7)
        partial[k]=[float(s.trial_u1_v),int(s.trial_device_fail)]
    for k in partial.keys()&known.keys():near(partial[k],[known[k]['u1_ll_v'],classify(known[k],k[3])['device_fail']],1e-7)
    out=ROOT/'remote-research'/('er53j-'+trunk.replace('/','_'));out.mkdir(parents=True,exist_ok=False)
    def state(t,spu,tap,p,trial_only=False):
        k=(t,spu,tap,p)
        if k in known:counts['archive_requests']+=1;return known[k],'ARCHIVE'
        if k in cache:counts['same_new_state_requests']+=1;return cache[k],'SAME_NEW'
        if k in partial:
            # Previously inhibited trial has only local measurement and classification preserved.
            # Reuse it for an inhibit decision, never manufacture missing delivered metrics.
            if trial_only and partial[k][1]:
                counts['partial_trial_requests']+=1;return {'u1_ll_v':partial[k][0],'partial_device_fail':1},'PARTIAL_TRIAL'
            raise ValueError('Historical partial trial requires complete metric recovery; do not repeat solve '+str(k))
        counts['new_AC']+=1
        ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
        w=(spu,tap) not in checked
        try:
            if w:
                o,err=compare(5,m['edges'],ls,spu,tap);checked.add((spu,tap));witness.append(dict(case=case,timestamp=clock[t],source_pu=spu,tap=tap,injection_kw=p,**err))
            else:o=solve(5,m['edges'],ls,spu,tap)
        except RuntimeError as err:
            counts['nonconverged']+=1;(out/'failure.json').write_bytes(pub.canonical(dict(case=case,timestamp=clock[t],source_pu=spu,tap=tap,injection_kw=p,counts=counts,error=str(err))));raise
        v=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
        r0=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
        r={n:r0[n] for n in COMMON}
        near(r['primary_kw'],gross[t]-p+r['loss_w']/1000);near(r['u1_ll_v']*r['u1_current_a']/1000,p)
        cache[k]=r;return r,'NEW_DSS' if w else 'NEW'
    # Continuous year with actual preceding local voltage; trial and delivered states distinct.
    # Warm-up passes reuse their own cached solutions; no perfect foresight.
    columns=['hour','tick','soc_start','soc_end','observed_u1_v','lock_start','dwell_start','cap_kw','trial_p_kw','trial_u1_v','trial_device_fail','ideal_trip','lock_end','dwell_end','p_kw','pv_direct_dc_kw','charge_dc_kw','discharge_dc_kw','curtail_dc_kw',*COMMON,'strict_pass','reference_engineering_pass','house_reference_pass','device_fail']
    warm=[];summ=[];files={}
    for spu,tap in CORNERS:
        idle,_=state(0,spu,tap,0.)
        for policy in POLICIES:
            start=(float(e.soc_start_kwh.iloc[0]),idle['u1_ll_v'],False,0)
            for year in range(1,9):
                soc,obs,locked,dwell=start
                arr=np.empty((8760*STEPS,len(columns)),dtype=np.float64)
                idx=0
                for t in range(8760):
                    for tick in range(STEPS):
                        old_soc=soc;before=obs;old_lock=locked;old_dwell=dwell
                        locked,dwell,cap=decision(policy,before,locked,dwell)
                        trial=energy_step(soc,float(pv[t]),float(gross[t]),cap,locked)
                        tr,_=state(t,spu,tap,trial['p'],trial_only=policy=='WINDOW_ONLY')
                        fail=tr.get('partial_device_fail')
                        if fail is None:fail=classify(tr,trial['p'])['device_fail']
                        trip=policy=='WINDOW_ONLY' and trial['p']>1e-9 and bool(fail)
                        if trip:
                            locked=True;dwell=0;actual=energy_step(soc,float(pv[t]),float(gross[t]),0.,True);r,_=state(t,spu,tap,0.)
                        else:actual=trial;r=tr
                        echeck(soc,actual,pv[t],gross[t]);cf=classify_row(r,actual['p'])
                        if policy=='WINDOW_ONLY':require(cf['device_fail']==0,'inhibit delivered window')
                        soc=actual['end'];obs=r['u1_ll_v']
                        arr[idx]=[t,tick,old_soc,soc,before,int(old_lock),old_dwell,cap,trial['p'],tr['u1_ll_v'],fail,int(trip),int(locked),dwell,actual['p'],actual['direct'],actual['charge'],actual['discharge'],actual['curtail'],*[r[n] for n in COMMON],*[cf[n] for n in ('strict_pass','reference_engineering_pass','house_reference_pass','device_fail')]]
                        idx+=1
                end=(soc,obs,locked,dwell);closed=abs(end[0]-start[0])<=1e-8 and abs(end[1]-start[1])<=1e-8 and end[2:]==start[2:]
                warm.append(dict(case=case,source_pu=spu,tap=tap,policy=policy,year=year,start_soc=start[0],end_soc=end[0],start_v=start[1],end_v=end[1],start_lock=int(start[2]),end_lock=int(end[2]),start_dwell=start[3],end_dwell=end[3],closed=int(closed),cumulative_new_AC=counts['new_AC']))
                (out/'warmup.csv').write_text(pd.DataFrame(warm).to_csv(index=False),encoding='utf-8');print('ER53J_WARMUP '+json.dumps(warm[-1]),flush=True)
                name='sp'+str(round(spu*100))+'_tap'+str(tap).replace('-','m')+'_'+policy+'.npz'
                if closed:break
                start=end
            # Keep final year even if periodic state did not close; do not rank it as cyclic.
            np.savez_compressed(out/name,rows=arr,columns=np.array(columns),timestamp=clock,pv_dc_kw=pv,gross_kw=gross,source_pu=spu,tap=tap,policy=policy,closed=closed)
            b=(out/name).read_bytes();files[name]=b
            with np.load(io.BytesIO(b),allow_pickle=False) as zz:
                q=pd.DataFrame(zz['rows'],columns=zz['columns']);np.testing.assert_array_equal(zz['timestamp'],clock)
            np.testing.assert_array_equal(q.hour,np.repeat(np.arange(8760),STEPS));np.testing.assert_array_equal(q.tick,np.tile(np.arange(STEPS),8760))
            demand=gross[q.hour.to_numpy(int)];solar=pv[q.hour.to_numpy(int)]
            near(q.soc_start.iloc[1:],q.soc_end.iloc[:-1]);near(q.observed_u1_v.iloc[1:],q.u1_ll_v.iloc[:-1]);np.testing.assert_array_equal(q.lock_start.iloc[1:],q.lock_end.iloc[:-1]);np.testing.assert_array_equal(q.dwell_start.iloc[1:],q.dwell_end.iloc[:-1])
            near(q.soc_end,q.soc_start+DT*(EB*q.charge_dc_kw-q.discharge_dc_kw/EB));near(solar,q.pv_direct_dc_kw+q.charge_dc_kw+q.curtail_dc_kw);near(q.p_kw,ETA*(q.pv_direct_dc_kw+q.discharge_dc_kw));near(q.primary_kw,demand-q.p_kw+q.loss_w/1000)
            require((q.soc_end>=FLOOR-1e-8).all() and (q.soc_end<=CAP+1e-8).all() and (q.p_kw<=np.minimum(demand,np.minimum(P_MAX,q.cap_kw))+1e-8).all() and (q.charge_dc_kw*q.discharge_dc_kw==0).all(),'annual energy bounds')
            f=flags(q.min_house_pu,q.max_house_pu,q.min_all_lv_pu,q.max_all_lv_pu,q.u1_ll_v,q.p_kw,q.u1_current_a,q.max_half_a,q.primary_a,q.conductor_overload,q.primary_kw<-1e-8)
            for n,k in [('strict_pass','strict_fail'),('reference_engineering_pass','reference_engineering_fail'),('house_reference_pass','house_reference_fail')]:np.testing.assert_array_equal(q[n],1-f[k].astype(int))
            if policy=='WINDOW_ONLY':require((q.device_fail==0).all() and (q.loc[q.ideal_trip==1,'p_kw']==0).all(),'annual inhibit')
            item=dict(label=LABEL,case=case,source_pu=spu,tap=tap,policy=policy,closed=int(closed),warmup_years=year,intervals=len(q),start_soc=float(q.soc_start.iloc[0]),end_soc=float(q.soc_end.iloc[-1]),min_soc=float(q.soc_end.min()),max_soc=float(q.soc_end.max()),grid_import_kwh=float(q.primary_kw.sum()*DT),inverter_kwh=float(q.p_kw.sum()*DT),network_loss_kwh=float(q.loss_w.sum()*DT/1000),pv_curtail_kwh=float(q.curtail_dc_kw.sum()*DT),battery_charge_kwh=float(q.charge_dc_kw.sum()*DT),battery_discharge_kwh=float(q.discharge_dc_kw.sum()*DT),ideal_trips=int(q.ideal_trip.sum()),locked_intervals=int(q.lock_end.sum()),trial_device_fail=int(q.trial_device_fail.sum()),delivered_device_fail=int(q.device_fail.sum()),strict_adverse_intervals=int((q.strict_pass==0).sum()),engineering_adverse_intervals=int((q.reference_engineering_pass==0).sum()),house_adverse_intervals=int((q.house_reference_pass==0).sum()),strict_adverse_hours=int((q.strict_pass==0).groupby(q.hour).any().sum()),engineering_adverse_hours=int((q.reference_engineering_pass==0).groupby(q.hour).any().sum()),house_adverse_hours=int((q.house_reference_pass==0).groupby(q.hour).any().sum()),min_house_pu=float(q.min_house_pu.min()),max_all_lv_pu=float(q.max_all_lv_pu.max()),max_u1_v=float(q.u1_ll_v.max()))
            summ.append(item);print('ER53J_TRAJECTORY '+json.dumps(item),flush=True)
    require(len(summ)==4 and len(witness)<=2 and counts['nonconverged']==0,'scope')
    for n,t in [('summary.csv',pd.DataFrame(summ)),('warmup.csv',pd.DataFrame(warm)),('dss_witnesses.csv',pd.DataFrame(witness))]:files[n]=t.to_csv(index=False,lineterminator='\n').encode()
    rec=dict(stage='ER53J_ANNUAL_INHIBIT_PILOT',pipeline=pipeline,source_commit=os.environ.get('ER53J_SOURCE_SHA'),label=LABEL,case=case,trajectories=4,retained_intervals=210240,cyclic_trajectories=sum(x['closed'] for x in summ),parent_I_steps=33840,parent_I_fixtures=5640,fixture_tests=nf,dss_witnesses=len(witness),dss_native_included_in_new_AC=True,new_LP=0,**counts,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='er53j-annual-'+trunk.replace('/','_');prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=rec['new_AC'],files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53J_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
    require(rec['cyclic_trajectories']==4,'noncyclic annual retained, qualification pending')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('trunk',choices=['2','1/0']);main(ap.parse_args().trunk)
