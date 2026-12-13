"""ER5.3i: local voltage measured-feedback pilot on fixed stress fixtures.
Generic sampled-data comparisons, not actual firmware, relay or annual performance.
Six 10-min held-input intervals, conservative ideal instantaneous inhibit assumption.
No source/house/internal voltage or oracle command used by control law.
"""
import gzip,json,os,itertools
import numpy as np
import pandas as pd
from er53f_combined import (ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,loads,load_sources,solve,compare,near,readcsv,archive,DEV,MODEL,COMMON,SOURCES,case_spec,metrics,classify,annual_energy)
from er53c_chronology import caps,CAP,ETA,EB
from er53g_active_power_oracle import audit_parent
from er53h_reclassification import flags,G,GH
from case1.workflows import runner_signed_publication_v1 as pub
H='case1/studies/architecture_comparison/outputs/er53h_no_solve_reclassification/pipeline_3192829023/'
HH='76e72e64a016b0dd763ec2ea968337f4e27d237fd6375110ce0fc5899e62a5bc'
DT=1/6
STEPS=6
RESERVE=.2
TAPS=(-1,0)
POLICIES=('UNCONTROLLED','WINDOW_ONLY','MANUAL_EXAMPLE_VW','EARLY_VW_HYPOTHESIS')
PN=DEV[MODEL][0]
P_MAX,CH_MAX,DIS_MAX=caps(MODEL)
FLOOR=CAP*RESERVE
def require(ok,msg):
    if not ok:raise ValueError(msg)
def window(v):
    return 211.2<v<264.
def reconnect_band(v):
    return 216.<=v<=259.2
def vw(policy,v):
    # Rating-based, not a fraction of available dispatch.
    if policy in ('UNCONTROLLED','WINDOW_ONLY'):return PN
    if policy=='MANUAL_EXAMPLE_VW':return PN*np.interp(v/240,[1.09,1.10],[1.,.2])
    if policy=='EARLY_VW_HYPOTHESIS':return PN*np.interp(v/240,[1.03,1.05],[1.,0.])
    raise ValueError(policy)
def decision(policy,v,locked,dwell):
    if policy=='UNCONTROLLED':return False,0,PN
    if locked:
        dwell=dwell+1 if reconnect_band(v) else 0
        if dwell<2:return True,dwell,0.
        locked=False;dwell=0
    if not window(v):return True,0,0.
    return locked,dwell,float(vw(policy,v))
def energy_step(soc,pv,demand,cap,blocked):
    require(FLOOR-1e-8<=soc<=CAP+1e-8 and pv>=0 and demand>=0 and cap>=0,'energy input')
    if blocked:return dict(end=soc,p=0.,direct=0.,charge=0.,discharge=0.,curtail=pv)
    target=min(demand,P_MAX,cap)
    direct=min(pv,target/ETA)
    discharge=min(max(0.,target/ETA-direct),DIS_MAX,max(0.,soc-FLOOR)*EB/DT)
    charge=min(max(0.,pv-direct),CH_MAX,max(0.,CAP-soc)/(EB*DT))
    end=soc+DT*(EB*charge-discharge/EB)
    return dict(end=end,p=ETA*(direct+discharge),direct=direct,charge=charge,discharge=discharge,curtail=max(0.,pv-direct-charge))
def echeck(s,e,pv,demand):
    near(e['end'],s+DT*(EB*e['charge']-e['discharge']/EB));near(pv,e['direct']+e['charge']+e['curtail']);near(e['p'],ETA*(e['direct']+e['discharge']))
    require(FLOOR-1e-8<=e['end']<=CAP+1e-8 and 0<=e['p']<=min(demand,P_MAX)+1e-8 and 0<=e['charge']<=CH_MAX+1e-8 and 0<=e['discharge']<=DIS_MAX+1e-8 and e['charge']*e['discharge']==0,'energy closure')
def fixtures():
    n=0
    for policy in POLICIES:
        for v in [211.2,216.,240.,247.2,252.,259.2,261.6,264.,270.]:
            for locked in [False,True]:
                for dwell in [0,1]:
                    l,d,c=decision(policy,v,locked,dwell)
                    require(0<=c<=PN and (not l or c==0),'control fixture')
                    if policy!='UNCONTROLLED' and not window(v):require(l and c==0,'window fixture')
                    for s,pv,load in [(FLOOR,0.,4.),(CAP,20.,0.),(FLOOR,20.,0.),(CAP,0.,20.),(CAP,20.,20.),(FLOOR,1.,2.)]:
                        e=energy_step(s,pv,load,c,l);echeck(s,e,pv,load)
                        if l:require(e['p']==e['charge']==e['discharge']==0 and e['end']==s,'blocked fixture')
                        n+=1
    near(vw('MANUAL_EXAMPLE_VW',261.6),PN);near(vw('MANUAL_EXAMPLE_VW',264.),.2*PN)
    near(vw('EARLY_VW_HYPOTHESIS',247.2),PN);near(vw('EARLY_VW_HYPOTHESIS',252.),0.)
    return n
def classify_row(r,p):
    c=classify(r,p);hhlo=r['min_house_pu']<.90;hhhi=r['max_house_pu']>1.10
    ref=int(not(hhlo or hhhi or c['half_overload'] or c['primary_overload'] or r['conductor_overload'] or c['export'] or c['device_fail']))
    return dict(strict_pass=c['pass_screen'],house_reference_pass=int(not(hhlo or hhhi)),reference_engineering_pass=ref,device_fail=c['device_fail'],all_high=c['all_lv_high'],house_high=int(r['max_house_pu']>1.05),u1_high=int(r['u1_ll_v']>252),other_high_lower=int(c['all_lv_high'] and r['max_house_pu']<=1.05 and r['u1_ll_v']<=252),other_high_upper=c['all_lv_high'],half_overload=c['half_overload'])
def main():
    pipeline=pub.gate();nf=fixtures();parent,hd=audit_parent();gr,gc=archive(G,GH,7);hr,hc=archive(H,HH,9)
    require(gc['points']==19566 and hc['annual_records']==630720 and hc['new_AC']==0,'archive identities')
    g=readcsv(gr['points.csv']);hf=readcsv(hr['oracle_stress_flags.csv']);ff=readcsv(hr['fixed_stress_flags.csv'])
    key=['label','case','timestamp','source_pu','tap','injection_kw']
    require(len(g)==len(hf)==19566 and len(ff)==8460 and (g.converged==1).all() and not g.duplicated(key).any(),'parent coverage')
    pair=g.merge(hf[key+['strict_fail','reference_engineering_fail','house_reference_fail']],on=key,validate='one_to_one')
    require(len(pair)==19566,'reclassification coverage');np.testing.assert_array_equal(pair.pass_screen,1-pair.strict_fail)
    reference=(pair.min_house_pu>=.90)&(pair.max_house_pu<=1.10)&(pair.max_half_a<=5000/240+1e-8)&(pair.primary_a<=5000/7621+1e-8)&(pair.conductor_overload==0)&(pair.primary_kw>=-1e-8)&(pair.u1_current_a<=DEV[MODEL][1]+1e-8)&((pair.injection_kw<=1e-9)|((pair.u1_ll_v>211.2)&(pair.u1_ll_v<264)))
    np.testing.assert_array_equal(reference.astype(int),1-pair.reference_engineering_fail)
    fk=['label','case','timestamp','source_pu','tap','mode']
    fm=parent.merge(ff[fk+['strict_fail']],on=fk,validate='one_to_one');require(len(fm)==8460,'fixed readback');np.testing.assert_array_equal(fm.pass_screen,1-fm.strict_fail)
    source=load_sources();energy=annual_energy();e=energy[energy.reserve==RESERVE];require(len(e)==8760,'R20 clock')
    steps=[];wit=[];counts={'archive_requests':0,'same_new_state_requests':0,'new_AC':0,'nonconverged':0};coverage=[]
    for label in LABELS:
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
                hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1);at={stamp:t for t,stamp in enumerate(clock)}
                np.testing.assert_array_equal(e.timestamp,clock);near(e.demand_kw,gross)
                pv=e.pv_available_dc_kw.to_numpy();soc0=e.soc_start_kwh.to_numpy()
                sh=hd[(hd.label==label)&(hd.case==case)]
                gg=g[(g.label==label)&(g.case==case)&g.tap.isin(TAPS)]
                known={(at[s.timestamp],float(s.source_pu),int(s.tap),float(s.injection_kw)):{n:float(getattr(s,n)) for n in COMMON} for s in gg.itertuples(index=False)}
                require(len(known)==len(gg),'archive keys');cache={};checked=set()
                def state(t,spu,tap,p):
                    k=(t,spu,tap,p)
                    if k in known:
                        counts['archive_requests']+=1;return known[k],'ARCHIVE'
                    if k in cache:
                        counts['same_new_state_requests']+=1;return cache[k],'SAME_NEW'
                    counts['new_AC']+=1
                    ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
                    # First genuinely new actual command at each extreme source, if one arises.
                    witness=spu in (.97,1.03) and spu not in checked
                    try:
                        if witness:
                            o,err=compare(5,m['edges'],ls,spu,tap);checked.add(spu);wit.append(dict(label=label,case=case,timestamp=clock[t],source_pu=spu,tap=tap,injection_kw=p,**err))
                        else:o=solve(5,m['edges'],ls,spu,tap)
                    except RuntimeError as err:
                        if str(err)!='NONCONVERGED' or witness:raise
                        counts['nonconverged']+=1;cache[k]=None;return None,'NONCONVERGED'
                    v=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                    full=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
                    r={n:full[n] for n in COMMON}
                    near(r['primary_kw'],gross[t]-p+r['loss_w']/1000);near(r['u1_ll_v']*r['u1_current_a']/1000,p)
                    cache[k]=r;return r,'NEW_DSS' if witness else 'NEW'
                for h in sh.itertuples(index=False):
                    t=at[h.timestamp];near(h.gross_kw,gross[t])
                    for spu,tap,policy in itertools.product(SOURCES,TAPS,POLICIES):
                        # Cold pre-energization observation is the same known zero-P state for each comparator.
                        z=known[t,spu,tap,0.];obs=z['u1_ll_v'];soc=float(soc0[t]);locked=False;dwell=0
                        for tick in range(STEPS):
                            before=obs;old_soc=soc;old_lock=locked;old_dwell=dwell
                            locked,dwell,cap=decision(policy,before,locked,dwell)
                            trial=energy_step(soc,float(pv[t]),float(gross[t]),cap,locked)
                            tr,te=state(t,spu,tap,trial['p'])
                            if tr is None:
                                out=ROOT/'remote-research'/'er53i';out.mkdir(parents=True,exist_ok=True)
                                pd.DataFrame(steps).to_csv(out/'partial_steps.csv.gz',index=False,compression='gzip')
                                (out/'failure.json').write_bytes(pub.canonical(dict(label=label,case=case,timestamp=h.timestamp,source_pu=spu,tap=tap,policy=policy,tick=tick,trial_p_kw=trial['p'],counts=counts)))
                                raise RuntimeError('LOCAL_CONTROL_NONCONVERGED retain partial evidence')
                            # Idealized immediate inhibit after an actual measured command outside
                            # the modeled operating window. Trial has zero assigned duration/energy.
                            trip=policy!='UNCONTROLLED' and trial['p']>1e-9 and (not window(tr['u1_ll_v']) or tr['u1_current_a']>DEV[MODEL][1]+1e-8)
                            if trip:
                                locked=True;dwell=0;actual=energy_step(soc,float(pv[t]),float(gross[t]),0.,True)
                                r,ae=state(t,spu,tap,0.)
                            else:actual=trial;r=tr;ae=te
                            require(r is not None,'delivered state');echeck(soc,actual,pv[t],gross[t])
                            near(r['primary_kw'],gross[t]-actual['p']+r['loss_w']/1000)
                            cf=classify_row(r,actual['p'])
                            if policy!='UNCONTROLLED':require(not cf['device_fail'],'ideal inhibit delivered state')
                            soc=actual['end'];obs=r['u1_ll_v']
                            steps.append(dict(label=label,case=case,timestamp=h.timestamp,source_pu=spu,tap=tap,policy=policy,tick=tick,dt_h=DT,pv_dc_kw=float(pv[t]),gross_kw=float(gross[t]),soc_start=old_soc,soc_end=soc,observed_u1_v=before,lock_start=int(old_lock),dwell_start=old_dwell,cap_kw=cap,trial_p_kw=trial['p'],trial_u1_v=tr['u1_ll_v'],trial_device_fail=classify(tr,trial['p'])['device_fail'],trial_evidence=te,ideal_trip=int(trip),lock_end=int(locked),dwell_end=dwell,p_kw=actual['p'],pv_direct_dc_kw=actual['direct'],charge_dc_kw=actual['charge'],discharge_dc_kw=actual['discharge'],curtail_dc_kw=actual['curtail'],delivered_evidence=ae,**r,**cf))
                coverage.append(dict(label=label,case=case,selected_hours=len(sh),witness_low=int(.97 in checked),witness_high=int(1.03 in checked),new_unique=len(cache)))
                print('ER53I_CASE '+json.dumps(coverage[-1]),flush=True)
    d=pd.DataFrame(steps);keys=['label','case','timestamp','source_pu','tap','policy'];require(len(d)==235*6*4*6==33840 and not d.duplicated(keys+['tick']).any(),'sample coverage')
    # Serialize and audit chronology, measured observations, power bounds and all classifications.
    buf=d.to_csv(index=False,lineterminator='\n').encode();q=readcsv(buf);require(len(q)==len(d),'serialized steps')
    near(q.soc_end,q.soc_start+DT*(EB*q.charge_dc_kw-q.discharge_dc_kw/EB));near(q.pv_dc_kw,q.pv_direct_dc_kw+q.charge_dc_kw+q.curtail_dc_kw);near(q.p_kw,ETA*(q.pv_direct_dc_kw+q.discharge_dc_kw))
    near(q.primary_kw,q.gross_kw-q.p_kw+q.loss_w/1000)
    require((q.soc_end>=FLOOR-1e-8).all() and (q.soc_end<=CAP+1e-8).all() and (q.p_kw<=np.minimum(q.gross_kw,np.minimum(P_MAX,q.cap_kw))+1e-8).all() and (q.charge_dc_kw*q.discharge_dc_kw==0).all(),'serialized energy bounds')
    c=flags(q.min_house_pu,q.max_house_pu,q.min_all_lv_pu,q.max_all_lv_pu,q.u1_ll_v,q.p_kw,q.u1_current_a,q.max_half_a,q.primary_a,q.conductor_overload,q.primary_kw<-1e-8)
    np.testing.assert_array_equal(q.strict_pass,1-c['strict_fail'].astype(int));np.testing.assert_array_equal(q.reference_engineering_pass,1-c['reference_engineering_fail'].astype(int))
    np.testing.assert_array_equal(q.house_reference_pass,1-c['house_reference_fail'].astype(int))
    z=q[q.policy!='UNCONTROLLED'];require((z.device_fail==0).all() and (z.loc[z.ideal_trip==1,'p_kw']==0).all(),'inhibit action')
    # Independent chronology checks using saved local observation, not feeder or oracle lookups.
    early=q[q.policy=='EARLY_VW_HYPOTHESIS'];manual=q[q.policy=='MANUAL_EXAMPLE_VW']
    for x,lo,hi,end in [(early,1.03,1.05,0.),(manual,1.09,1.10,.2)]:
        live=x.cap_kw>0;expected=PN*(1-(1-end)*np.clip((x.observed_u1_v/240-lo)/(hi-lo),0.,1.))
        near(x.cap_kw[live],expected[live])
    roll=q.groupby(keys,sort=False);near(roll.soc_start.shift(-1).dropna(),q.soc_end[q.tick<STEPS-1]);near(roll.observed_u1_v.shift(-1).dropna(),q.u1_ll_v[q.tick<STEPS-1])
    np.testing.assert_array_equal(roll.lock_start.shift(-1).dropna(),q.lock_end[q.tick<STEPS-1]);np.testing.assert_array_equal(roll.dwell_start.shift(-1).dropna(),q.dwell_end[q.tick<STEPS-1])
    require((roll.size()==STEPS).all() and len(roll)==5640,'fixture scope')
    a=roll.agg(soc_start=('soc_start','first'),soc_end=('soc_end','last'),strict_pass_intervals=('strict_pass','sum'),house_reference_pass_intervals=('house_reference_pass','sum'),reference_engineering_pass_intervals=('reference_engineering_pass','sum'),trial_device_violations=('trial_device_fail','sum'),delivered_device_violations=('device_fail','sum'),ideal_trips=('ideal_trip','sum'),internal_high_lower_intervals=('other_high_lower','sum'),all_high_intervals=('all_high','sum'),primary_kw_sum=('primary_kw','sum'),inverter_kw_sum=('p_kw','sum'),curtail_kw_sum=('curtail_dc_kw','sum'),loss_w_sum=('loss_w','sum'),min_house_pu=('min_house_pu','min'),max_all_lv_pu=('max_all_lv_pu','max'),max_u1_v=('u1_ll_v','max')).reset_index()
    for n in ['primary','inverter','curtail']:a[n+'_kwh']=a.pop(n+'_kw_sum')*DT
    a['loss_kwh']=a.pop('loss_w_sum')*DT/1000
    for n in ['strict','house_reference','reference_engineering']:a[n+'_whole_fixture_pass']=(a[n+'_pass_intervals']==STEPS).astype(int)
    agg=a.groupby(['label','case','source_pu','tap','policy'],sort=False).agg(fixtures=('policy','size'),strict_whole_pass=('strict_whole_fixture_pass','sum'),house_reference_whole_pass=('house_reference_whole_fixture_pass','sum'),engineering_whole_pass=('reference_engineering_whole_fixture_pass','sum'),trial_device_violations=('trial_device_violations','sum'),delivered_device_violations=('delivered_device_violations','sum'),ideal_trips=('ideal_trips','sum'),internal_high_lower_intervals=('internal_high_lower_intervals','sum'),primary_kwh=('primary_kwh','sum'),inverter_kwh=('inverter_kwh','sum'),curtail_kwh=('curtail_kwh','sum'),loss_kwh=('loss_kwh','sum')).reset_index()
    require(len(agg)==288 and len(coverage)==12 and len(wit)<=24 and counts['nonconverged']==0,'summary scope')
    require(counts['new_AC']==sum(x['new_unique'] for x in coverage),'new state counts')
    require(counts['new_AC']+counts['archive_requests']+counts['same_new_state_requests']==len(q)+int(q.ideal_trip.sum()),'state request accounting')
    params=dict(model=MODEL,reserve=RESERVE,step_h=DT,steps=STEPS,policies=POLICIES,taps=TAPS,sources=SOURCES,window_v=[211.2,264.],reconnect_band_v=[216.,259.2],reconnect_dwell_observations=2,manual_example_rating_curve=[[1.09,1.],[1.10,.2]],generic_early_rating_curve=[[1.03,1.],[1.05,0.]],control_timing='generic 10-minute held inputs, ideal post-trial inhibit, zero trial energy, not manufacturer trip or response timing',blocked_pv='all curtailed, SOC unchanged, no islanding or DC charge asserted')
    files={'steps.csv.gz':gzip.compress(buf,mtime=0),'fixtures.csv':a.to_csv(index=False,lineterminator='\n').encode(),'summary.csv':agg.to_csv(index=False,lineterminator='\n').encode(),'dss_witnesses.csv':pd.DataFrame(wit).to_csv(index=False,lineterminator='\n').encode(),'coverage.csv':pd.DataFrame(coverage).to_csv(index=False,lineterminator='\n').encode(),'control_parameters.json':pub.canonical(params)}
    require(gzip.decompress(files['steps.csv.gz'])==buf,'compressed exact bytes')
    rec=dict(stage='ER53I_LOCAL_VOLTAGE_PILOT',pipeline=pipeline,source_commit=os.environ.get('ER53I_SOURCE_SHA'),signed_parent_files=26,signed_energy_files=7,fixture_tests=nf,selected_case_hours=235,fixtures=len(a),steps=len(q),dss_witnesses=len(wit),dss_native_included_in_new_AC=True,new_LP=0,**counts,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec);out=ROOT/'remote-research'/'er53i';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53i-local-voltage',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53i-local-voltage',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=rec['new_AC'],files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53I_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact('er53i-local-voltage',prefix,result,pipeline)
if __name__=='__main__':main()
