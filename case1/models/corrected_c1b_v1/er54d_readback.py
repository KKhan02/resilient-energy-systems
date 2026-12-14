"""Independent signed archive audit and non-destructive recovery; zero new science."""
import argparse, gzip, io, json, os, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import runner_signed_publication_v1 as pub

ORIGINAL = '3195104995'
EXEC = '65df914cfa1ef0650712085e0dfea2ce609ecb0a'
SOURCE = 'c50e890c05b50b7fd2f99fdc74324559e83e3531'
PINS = json.loads(r'''{"NASA-2014":"5b265d5fb05f1c3af2c70fc2e16e94b64e6c559a017d2dc9a92bdad33323bf88","NASA-2017":"bbde16abcb14dcef1bbb6ce43f8202b05ab20c992e1fcda68a904bbea1b0d845","NASA-2020":"7fde68d187811409dfded07eaea9af7ddf1e85a620c1e1672c74ab8995a688bf","NSRDB-2014":"8f949f8317450734cc849d9ece7a252f4b73bbe111cbe8210c44e91e71c5bec0","NSRDB-2017":"7706b184c6ec90649118e100d467ecdf0e33c3921d7432169b788ec0aae536e1","NSRDB-2020":"82b0c223f6b2ddea30a0d85d55daad6d99db00b1434e43c75066dd32f89112da","N12-PF98_L10-STAR":"fc1e68d08d13a728b04114b22c3149d0e0a91348278fb98956e376f6f47dc649","N12-PF98_L10-MST":"e4649f53690c5047428bc25aed20d283fdd81def95e8512471766d629536f773","N14-PF98_L10-STAR":"c840087afd6ffeca8ac9310ba92b3dfc7e5c61692d187e5027a1fa118bc30bea","N14-PF98_L10-MST":"50842837c2b7cfc47d963df9a19faf791537cfa7dc51ec76263b2c68877b0213","N14-PF95_L16-STAR":"794f34463ef1a4490c411827f974bf41ec7c0b4e6cf6fddd640f971bdc522992","N14-PF95_L16-MST":"841a3f1879872c7a5061f7a928f627bf4c8339510d9d78bbeba32284eee91df4"}''')
FAILED = json.loads(r'''{"STAR":{"job_id":18943302962,"receipt":{"stage":"ER54D_STUDYB_ANNUAL_GRID","pipeline":"3195104995","source_commit":"c50e890c05b50b7fd2f99fdc74324559e83e3531","site":"N12","label":"PF95_L16","topology":"STAR","retained_rows":52560,"annual_trajectories":6,"dss_witnesses":6,"new_LP":0,"new_AC":52554,"compact_reuse":6,"nonconverged":0,"output_sha256":{"ID_ALTERNATE_T5.npz":"8715ea305a0ee18850dd5f43d51881c5b38e0878279582885288e91969a849b1","ID_ALTERNATE_T10.npz":"ae7187412b940ae92c15cd8c8d2eff6617e00deb302d942e72af48a2891694bb","DISTANCE_ALTERNATE_T5.npz":"4f2f5e2aa872abb3a2b66a674944c67ab45b5bcd7c5c25ca1062acd3bddd63ed","DISTANCE_ALTERNATE_T10.npz":"b1bd1174e98df2c78839bf3c6fa5cd0ee0cbbc3bd62706cacfacaf2f13d3d30c","DISTANCE_BLOCK_T5.npz":"f48238f6e05dbd7ce5a33feb36cbdac91320fcf733bf09e507825e6ea44b9482","DISTANCE_BLOCK_T10.npz":"f1c2e42652e176268c83e5dad42ce70ad23d954a6bb06061001d4e75e3cb2b6c","summary.csv":"fba4955f7389185fa5997ca1da2e79aadb3e701f7451b4a168ba41a408a85e85","dss_witnesses.csv":"31aee842b310e8cc14869e527c0dbc0a040b746cd717644b7b7c8b325860b6f3"}}},"MST":{"job_id":18943302963,"receipt":{"stage":"ER54D_STUDYB_ANNUAL_GRID","pipeline":"3195104995","source_commit":"c50e890c05b50b7fd2f99fdc74324559e83e3531","site":"N12","label":"PF95_L16","topology":"MST","retained_rows":52560,"annual_trajectories":6,"dss_witnesses":6,"new_LP":0,"new_AC":52554,"compact_reuse":6,"nonconverged":0,"output_sha256":{"ID_ALTERNATE_T5.npz":"92774214d29b48c1df91544c76bfe011394879a0175586c0a33e4f25108cb5b3","ID_ALTERNATE_T10.npz":"1832332d95b2ac1f987698276d3f70c19b7335499b6339bb28045f60a435d84d","DISTANCE_ALTERNATE_T5.npz":"8131a89f17a54d61ebe661e7f2d138d7710651de6e312db4dfb66386fbac32f1","DISTANCE_ALTERNATE_T10.npz":"4d5a342f2b18bacce3a0541fc24dc13ff7d014c6d525acf101c933c649910688","DISTANCE_BLOCK_T5.npz":"f8bdf277ba075b32529f844608a1cf559055a4d6982644a3cee296730f0e4159","DISTANCE_BLOCK_T10.npz":"f6b2f541306066d8e33183bc5d7ce055e8a9e339fe165ab3f1a9e5cab51d95ee","summary.csv":"775e7385dda07ebb2e42b88a23efc799a02c890e3ab77672ae411a55b42bed57","dss_witnesses.csv":"8914e7688c47c623a3f7286c658f0fd9f91ad229986f6539b9e04cb3357cfff1"}}}}''')
BASE = 'case1/studies/architecture_comparison/outputs/'
HYP = ('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK')
def require(c,m):
    if not c: raise RuntimeError(m)
def emit(tag,x):
    print(tag+' '+json.dumps(x,allow_nan=False),flush=True)
def near(a,b,atol=1e-6):
    np.testing.assert_allclose(a,b,rtol=1e-9,atol=atol)
def blob(path):
    return subprocess.check_output(['git','show',os.environ['ER_NEXT_SOURCE_SHA']+':'+path],cwd=pub.ROOT)
def signed(label,weather):
    prefix=BASE+('wp3_historical_dc' if weather else 'er54d_studyb_annual')+'/pipeline_'+ORIGINAL+'/'+label+'/'
    raw=blob(prefix+'publication_manifest.json')
    require(pub.sha(raw)==PINS[label],'original trace manifest SHA '+label)
    man=json.loads(raw)
    require(man['pipeline_id']==ORIGINAL and man['execution_commit']==EXEC,'execution pin')
    files={}
    for path,spec in man['files'].items():
        require(path.startswith(prefix) and '/' not in path[len(prefix):],'path scope')
        b=blob(path);require(len(b)==spec['bytes'] and pub.sha(b)==spec['sha256'],'archive hash '+path)
        files[path[len(prefix):]]=b
    rec=json.loads(files['receipt.json'])
    require(rec['pipeline']==ORIGINAL and rec['source_commit']==SOURCE,'receipt identity')
    require(set(files)==set(rec['output_sha256'])|{'receipt.json'},'receipt coverage')
    for n,h in rec['output_sha256'].items():require(pub.sha(files[n])==h,'receipt hash '+n)
    return files,rec
def audit_b(files,rec):
    rows=pd.read_csv(io.BytesIO(files['summary.csv']))
    w=pd.read_csv(io.BytesIO(files['dss_witnesses.csv']))
    require(len(rows)==len(w)==6 and rec['retained_rows']==52560 and rec['new_AC']==52554,'B coverage')
    require(set(zip(rows.hypothesis,rows.rating_kva))=={(h,r) for h in HYP for r in (5,10)},'case coverage')
    n=0
    for row in rows.itertuples(index=False):
        with np.load(io.BytesIO(files[row.hypothesis+'_T'+str(row.rating_kva)+'.npz']),allow_pickle=False) as z:
            ev=z['evidence'];m=z['metrics'];f=z['flags'];kw=z['house_demand_kw'];v=z['voltage_v'];i=z['current_a']
            np.testing.assert_array_equal(pd.to_datetime(z['timestamp']).to_numpy(),pd.date_range('2025-01-01',periods=8760,freq='h').to_numpy())
            require(kw.shape==(8760,int(rec['site'][1:])) and (kw>=0).all() and np.isfinite(kw).all(),'demand shape')
            near(kw.sum(axis=0),1898.)
            require(m.shape==(8760,17) and f.shape==(8760,8) and np.isin(f,[0,1]).all(),'matrix shape')
            require(np.isin(ev,[1,2,3]).all() and (ev==1).sum()==1 and int(np.argmax(kw.sum(axis=1)))==int(np.flatnonzero(ev==1)[0]),'compact peak')
            full=ev==2;ok=ev!=3
            require(np.isfinite(m[ok,:9]).all() and np.isfinite(v[full]).all() and np.isfinite(i[full]).all(),'finite full')
            require(np.isnan(v[~full]).all() and np.isnan(i[~full]).all(),'no invented compact vectors')
            hv=v[full][:,z['house_voltage_indices']]/120
            av=v[full]/z['voltage_base']
            near(m[full,0],hv.min(axis=1));near(m[full,1],hv.max(axis=1))
            near(m[full,2],av.min(axis=1));near(m[full,3],av.max(axis=1))
            near(m[full,9],(i[full]-z['current_limit']).max(axis=1))
            near(m[full,7],m[full,13:16].sum(axis=1))
            near((m[ok,6]-kw[ok].sum(axis=1))*1000,m[ok,7],atol=2.)
            r=row.rating_kva
            house=(m[ok,0]<.90)|(m[ok,1]>1.10)
            half=m[ok,4]>r*1000/240+1e-8;pri=m[ok,5]>r*1000/7621+1e-8;ex=m[ok,6]<-1e-8
            eng=house|half|pri|ex|f[ok,5].astype(bool)
            strict=eng|(m[ok,2]<.95)|(m[ok,3]>1.05)
            for k,calc in [(0,strict),(1,eng),(2,house),(3,half),(4,pri),(6,ex)]:np.testing.assert_array_equal(f[ok,k],calc)
            np.testing.assert_array_equal(f[full,5],m[full,9]>1e-8)
            require((f[~ok,0:2]==1).all() and (f[~ok,7]==1).all(),'failure retention')
            for j,k in enumerate(z['flag_keys']): require(int(f[:,j].sum())==int(getattr(row,str(k)+'_hours')),'flag count')
            for val,expected in [(kw.sum(),row.annual_demand_kwh),(m[ok,6].sum(),row.solved_import_kwh),(m[ok,7].sum()/1000,row.solved_loss_kwh),(m[ok,0].min(),row.min_house_pu)]:near(val,expected)
            require(int(ok.sum())==row.converged and int((~ok).sum())==row.nonconverged,'convergence count')
            n+=len(ev)
    return n
def audit_weather(files,rec):
    s=pd.read_csv(io.BytesIO(files['summary.csv']))
    require(len(s)==3 and rec['weather_sha256']=='254d5b925e1b58823d363fa921ef484ea071fe599aaa7ca8869ec4f18f2387a8','weather source pin')
    require(rec['reference_2025_poa_max_delta_wm2']<=1e-5 and rec['max_daylight_closure_error']<=.02,'regression gate')
    series=[]
    for row in s.itertuples(index=False):
        f=pd.read_csv(io.BytesIO(gzip.decompress(files['hourly_'+str(row.year)+'.csv.gz'])))
        t=pd.to_datetime(f.timestamp)
        np.testing.assert_array_equal(t.to_numpy(),pd.date_range(str(row.year)+'-01-01',str(row.year+1)+'-01-01',freq='h',inclusive='left').to_numpy())
        require(len(f)==row.hours and f.post_loss_proxy_kw.notna().sum()==row.known_hours,'weather coverage')
        require((f.ghi_wm2>=0).all() and (f.poa_wm2>=0).all(),'irradiance')
        near(f.post_loss_proxy_kw,.8*f.tracker_upper_dc_kw)
        for k,col in [('absolute_limit_hours','absolute_limit_flag'),('no_tracking_hours','no_tracking_window'),('operating_limited_hours','operating_limited'),('dc_power_limited_hours','dc_power_limited')]:require(int(f[col].sum())==getattr(row,k),'weather flags')
        for val,expected in [(f.ghi_wm2.sum()/1000,row.ghi_kwh_m2),(f.poa_wm2.sum()/1000,row.poa_kwh_m2),(f.tracker_upper_dc_kw.sum(),row.known_tracker_upper_dc_kwh),(f.post_loss_proxy_kw.sum(),row.known_post_loss_proxy_kwh)]:near(val,expected)
        series.append(pd.Series(f.post_loss_proxy_kw.to_numpy(),index=pd.DatetimeIndex(t)))
    require(sum(map(len,series))==rec['hours'],'block length')
    return series
def recover(pipeline):
    roots=[Path(os.environ['CI_PROJECT_DIR'])]
    build=Path(r'C:\Users\ResearchRunner\GitLab-Runner\builds\miZz7XEkq')
    roots += [build/str(k)/'KKhan02'/'resilient-energy-systems' for k in (0,1)]
    for top,old in FAILED.items():
        rec=old['receipt'];mode='er54d-N12-PF95_L16-'+top
        found=None
        for root in dict.fromkeys(roots):
            folder=root/'remote-research'/mode
            if not folder.is_dir():continue
            try:
                raw=(folder/'receipt.json').read_bytes()
                require(json.loads(raw)==rec,'receipt differs from original trace')
                files={n:(folder/n).read_bytes() for n in rec['output_sha256']}
                require(all(pub.sha(b)==rec['output_sha256'][n] for n,b in files.items()),'hash mismatch')
                files['receipt.json']=raw
                audit_b(files,rec);found=files;break
            except (OSError,ValueError,RuntimeError,AssertionError) as err:
                emit('RECOVERY_CANDIDATE_REJECTED',dict(topology=top,error=type(err).__name__))
        if found is None:
            emit('RECOVERY_MISSING',dict(topology=top,original_job=old['job_id'],new_AC=0));continue
        prefix=pub.destination(mode,pipeline);data={prefix+n:b for n,b in found.items()}
        data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,original_pipeline=ORIGINAL,original_job=old['job_id'],new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
        pub.publish_exact(mode,prefix,data,pipeline)
        emit('RECOVERY_PASS',dict(topology=top,original_job=old['job_id'],rows=52560,new_AC=0))
def main(mode):
    pipeline=pub.gate()
    if mode=='recover':recover(pipeline);return
    total=0;files_count=0;series={}
    for label in PINS:
        weather=label.startswith(('NASA','NSRDB'))
        if weather != (mode=='weather'):continue
        files,rec=signed(label,weather)
        files_count+=len(files)+1
        if weather:
            out=audit_weather(files,rec);series.setdefault(rec['weather_source'],[]).extend(out);total+=sum(map(len,out))
        else:total+=audit_b(files,rec)
        emit('READBACK_CASE_PASS',dict(label=label,files=len(files)+1,rows=rec['hours'] if weather else rec['retained_rows']))
    if mode=='weather':
        for name,blocks in series.items():
            f=pd.concat(blocks).sort_index()
            require(len(f)==78888 and not f.index.has_duplicates and f.notna().all(),'full source chronology')
            for h in (24,72,168,336):
                roll=f.rolling(h,min_periods=h).sum().dropna();end=roll.idxmin()
                emit('WEATHER_ROLLING_MIN',dict(source=name,duration_h=h,windows=len(roll),start=str(end-pd.Timedelta(hours=h-1)),energy_kwh=float(roll.min()),p05_kwh=float(roll.quantile(.05)),median_kwh=float(roll.median())))
        require(total==157776 and files_count==36,'resource population')
    else:require(total==315360 and files_count==60,'B population')
    emit('READBACK_PASS',dict(mode=mode,files=files_count,rows=total,new_AC=0,new_LP=0,new_dispatch=0))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['recover','weather','electrical']);main(a.parse_args().mode)
