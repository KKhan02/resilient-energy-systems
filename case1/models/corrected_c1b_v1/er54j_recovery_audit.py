"""ER54j recovery: authenticate original receipt and exact files, independently audit, publish without new AC."""
import io,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
from case1.workflows import runner_signed_publication_v1 as pub
from er54g_annual_release import ENERGY,COMMON,P_MAX,CH_MAX,DIS_MAX,CAP,ETA,EB,DEV,MODEL,archive,near,readcsv,annual_energy
from er54j_annual_hold_first import AN,AH
PIN={'HOLD_FIRST_R20.npz':'ffbf698ff5e4272a1dada3b7fbdeebdcc204c0918b06e1177f3ab03d9b604f37','HOLD_FIRST_R40.npz':'a37ee9445acec1af37a0d4d3b99e09a9bd56822e54770c5cf93c38b6b8768d8e','HOLD_FIRST_R60.npz':'2304c44fb2f852bd2fd8ea797c4c28974de16f2fb90d0824e209f4dd1130b98a','probes_1.npz':'5eccf7b469e4cda10ceead35ed544a1278c56f84c863b58a876262649c159e73','probes_2.npz':'19b4990c238bf5c17db6a5ce8abee855954ee665ac166df1996658c4b981c25d','summary.csv':'b899f1bb10f362ec22809d61a3546df6a7a8c0a80d73fcc3423c138ec8a0982c','witnesses.csv':'1960d1644834a1a207e34c9b3b8b6ae96be2ef2e9e2fb32c009f5d124df79953','receipt.json':'ba2ddafb4374df1555f1ee4002663ffffde178155c28c601299d71009148f087'}
SOURCE='8bc0ac72beda06c78f94747a786449978c02623b'
ROOT=Path(r'C:\Users\ResearchRunner\SEEDExchange-Recovery\3197329848\3198343931')
LABEL='PF95_L16-1_0'
MODE='er54j-annual-'+LABEL
def check(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    pid=pub.gate()
    m=json.loads((ROOT/'recovery.json').read_bytes());check(m['original_pipeline']=='3197329848' and m['original_job']=='18960294264' and m['original_source']==SOURCE and m['recovery_pipeline']=='3198343931' and m['new_AC']==m['new_LP']==0,'recovery identity')
    check(len(m['files'])==8 and {q['name']:q['sha256'] for q in m['files']}==PIN and all(q['slot']=='0' for q in m['files']),'recovery trace hash pins')
    raw={q['name']:(ROOT/'0'/q['name']).read_bytes() for q in m['files']}
    check(all(len(raw[q['name']])==q['bytes'] and pub.sha(raw[q['name']])==q['sha256'] for q in m['files']),'recovered exact bytes')
    rec=json.loads(raw['receipt.json']);check(rec['pipeline']=='3197329848' and rec['source_commit']==SOURCE and rec['label']=='PF95_L16' and rec['case']=='DISTANCE_ALTERNATE_AAC1_0' and rec['source_pu']==1. and rec['tap']==0 and rec['annual_trajectories']==3 and rec['retained_rows']==26280 and rec['nonconverged']==0 and rec['new_LP']==0,'original receipt identity')
    check(rec['output_sha256']=={n:pub.sha(b) for n,b in raw.items() if n!='receipt.json'},'original signed member hashes')
    parent,pr=archive(AN+LABEL+'/',AH[LABEL],11);prior=readcsv(parent['summary.csv']);su=readcsv(raw['summary.csv'])
    check(len(su)==12 and len(prior)==9 and not su.duplicated(['policy','reserve']).any(),'summary coverage')
    # Exact logical match to signed prior summaries, tolerating only decimal CSV round-trip.
    old=su[su.policy!='HOLD_FIRST'].reset_index(drop=True)
    for k in prior.columns:
        if prior[k].dtype.kind in 'iuf':near(old[k],prior[k])
        else:np.testing.assert_array_equal(old[k],prior[k])
    energy=annual_energy();e=energy[energy.reserve==.2];clock=e.timestamp.to_numpy(dtype=str);pv=e.pv_available_dc_kw.to_numpy();dm=e.demand_kw.to_numpy()
    check(len(clock)==8760,'signed clock')
    probes=[]
    for i in (1,2):
        with np.load(io.BytesIO(raw['probes_'+str(i)+'.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw','converged')+COMMON));probes.append(z['rows'])
    q=np.concatenate(probes)
    check(len(q)==rec['new_AC'] and np.isfinite(q).all() and (q[:,2]==1).all() and len(np.unique(q[:,:2],axis=0))==len(q),'probe identity')
    ti=q[:,0].astype(int);check((q[:,0]==ti).all() and (ti>=0).all() and (ti<8760).all(),'probe timestamp bounds')
    near(q[:,3+COMMON.index('primary_kw')],dm[ti]-q[:,1]+q[:,3+COMMON.index('loss_w')]/1000)
    near(q[:,3+COMMON.index('u1_ll_v')]*q[:,3+COMMON.index('u1_current_a')]/1000,q[:,1])
    lookup={(int(row[0]),float(row[1])):row[3:] for row in q}
    w=readcsv(raw['witnesses.csv']);check(len(w)==rec['dss_witnesses'] and len(w)==2,'witness coverage')
    for r in (.2,.4,.6):
        name='HOLD_FIRST_R'+str(round(r*100))+'.npz'
        with np.load(io.BytesIO(raw[name]),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);near(z['pv_kw'],pv)
            np.testing.assert_array_equal(z['columns'],ENERGY);np.testing.assert_array_equal(z['metric_keys'],COMMON)
            a=z['rows'];vmat=z['metrics'];hs=z['hold_strict_pass'];he=z['hold_engineering_pass'];ss=z['same_soc_hold_strict_pass'];dp=z['device_pass'];ev=z['evidence']
        with np.load(io.BytesIO(parent['ENGINEERING_RELEASE_R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(hs,z['hold_strict_pass']);np.testing.assert_array_equal(he,z['hold_engineering_pass'])
        check(a.shape==(8760,len(ENERGY)) and vmat.shape==(8760,len(COMMON)) and np.isfinite(a).all() and np.isfinite(vmat).all(),'recovered shape')
        check(all(x.shape==(8760,) for x in (hs,he,ss,dp,ev)),'flag coverage')
        s,end,p,d,ch,dis,curt,reason,sp,ep,same,h=a.T
        near(s[1:],end[:-1]);near(s[0],end[-1]);near(end,s+EB*ch-dis/EB);near(pv,d+ch+curt);near(p,ETA*(d+dis))
        v={k:vmat[:,j] for j,k in enumerate(COMMON)}
        near(v['primary_kw'],dm-p+v['loss_w']/1000);near(v['u1_ll_v']*v['u1_current_a']/1000,p)
        check((end>=.2*CAP-1e-8).all() and (end<=CAP+1e-8).all() and (a[:,2:7]>=-1e-8).all() and (ch<=CH_MAX+1e-8).all() and (dis<=DIS_MAX+1e-8).all() and (ch*dis==0).all() and (p<=np.minimum(dm,P_MAX)+1e-8).all(),'energy bounds')
        day=pv>1e-9;check((dis[day]<=np.maximum(0,s[day]-CAP*r)*EB+1e-8).all(),'day reserve')
        thermal=(v['max_half_a']>5000/240+1e-8)|(v['primary_a']>5000/7621+1e-8)|(v['conductor_overload']>0)
        dev=(v['u1_current_a']>DEV[MODEL][1]+1e-8)|((p>1e-9)&((v['u1_ll_v']<=211.2)|(v['u1_ll_v']>=264)))|(v['primary_kw']<-1e-8)
        sb=(v['min_all_lv_pu']<.95)|(v['max_all_lv_pu']>1.05)|(v['u1_ll_v']<228)|(v['u1_ll_v']>252)|thermal|dev
        eb=(v['min_house_pu']<.90)|(v['max_house_pu']>1.10)|thermal|dev
        np.testing.assert_array_equal(sp,~sb);np.testing.assert_array_equal(ep,~eb);np.testing.assert_array_equal(dp,~dev)
        check(not ((ss==1)&sb).any() and not ((same==1)&eb).any() and not ((p>1e-9)&dev).any() and (v['primary_kw']>=-1e-8).all(),'same SOC and device guards')
        check(np.isin(reason,[0,1,2,3,4]).all(),'reason domain')
        near(p[reason==0],h[reason==0]);check((sp[reason==0]==1).all(),'unchanged strict')
        for t in np.flatnonzero(np.isin(ev,['NEW_NATIVE','NEW_DSS'])):
            check((int(t),float(p[t])) in lookup,'selected probe key');near(vmat[t],lookup[int(t),float(p[t])])
        sr=su[(su.policy=='HOLD_FIRST')&(su.reserve==r)].iloc[0]
        audit=dict(hours=len(a),strict_adverse=sb.sum(),engineering_adverse=eb.sum(),strict_rescued_vs_hold=(~hs&~sb).sum(),strict_introduced_vs_hold=(hs&sb).sum(),engineering_rescued_vs_hold=(~he&~eb).sum(),engineering_introduced_vs_hold=(he&eb).sum(),grid_import_kwh=v['primary_kw'].sum(),loss_kwh=v['loss_w'].sum()/1000,inverter_kwh=p.sum(),curtail_dc_kwh=curt.sum(),charge_dc_kwh=ch.sum(),discharge_dc_kwh=dis.sum(),min_soc=end.min(),mean_soc=s.mean(),start_soc=s[0],end_soc=end[-1],night_support_hours=((~day)&(p>1e-10)).sum(),below_normal_reserve_hours=(end<CAP*r-1e-8).sum(),min_house_pu=v['min_house_pu'].min(),max_house_pu=v['max_house_pu'].max(),max_all_lv_pu=v['max_all_lv_pu'].max(),unchanged_hold_hours=(reason==0).sum(),strict_correction_hours=(reason==1).sum(),engineering_correction_hours=(reason==2).sum(),device_fallback_hours=(reason==3).sum(),unresolved_zero_hours=(reason==4).sum(),daylight_corrected_hours=(day&(reason!=0)).sum(),night_corrected_hours=((~day)&(reason!=0)).sum(),same_soc_strict_introduced=((ss==1)&sb).sum(),same_soc_engineering_introduced=((same==1)&eb).sum(),device_adverse_hours=dev.sum())
        for k,x in audit.items():near(float(sr[k]),float(x))
        if r==.2:near([sr.strict_adverse,sr.grid_import_kwh],[544,3348.4800031508958])
        if r==.4:near([sr.strict_adverse,sr.grid_import_kwh],[512,4694.950348587652])
        print('ER54J_RECOVERY_CASE '+json.dumps(dict(reserve=r,**{k:float(x) for k,x in audit.items()})),flush=True)
    prefix=pub.destination(MODE,pid);data={prefix+n:b for n,b in raw.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=MODE,pipeline_id=pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,original_pipeline='3197329848',original_job='18960294264',recovery_pipeline='3198343931',new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    print('ER54J_RECOVERY_AUDIT '+json.dumps(dict(original_pipeline=rec['pipeline'],recovered_files=8,rows=26280,original_new_AC=rec['new_AC'],new_AC=0,new_LP=0,original_witnesses=rec['dss_witnesses'])),flush=True)
    pub.publish_exact(MODE,prefix,data,pid)
if __name__=='__main__':main()
