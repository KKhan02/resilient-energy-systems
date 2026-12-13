"""ER5.2 independent original archive readback and ER5.3a WP3/WP4 conditional PV envelope.
No native grid solves, dispatch, LP, equipment adoption or course work.
"""
import csv, gzip, hashlib, importlib.util, io, json, os, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from case1.workflows import runner_signed_publication_v1 as pub
BASE='case1/studies/architecture_comparison/outputs/er52_corrected_c1b_grid/pipeline_3191680403/'
FOUND='case1/studies/independent_work_packages/2026-12-06/review_2026-12-11/foundation_audit/'
PIN='bae9e0030598affeb5b25a84e0460ac2316fbdc7'
MANIFESTS={'PF98_L10':'a6dc7186f616cb277a2bfe153fe708959edb9b02dddab29cfc4d6a1b99bc3466','PF95_L16':'54ba5721c1ba7019287cd967fdcb84c4f9869cf8f9a30aa97f636c8b199cf5ba'}
HOUSES=('H01','H02','H26','H27','H28','H29','H34','H35')
CLOCK=pd.date_range('2025-01-01',periods=8760,freq='h').strftime('%Y-%m-%d %H:%M:%S').to_numpy()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def blob(path):
    return subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
def signed(path,sha):
    b=blob(path);require(pub.sha(b)==sha,'SHA mismatch '+path);return b
def readcsv(b):return pd.read_csv(io.BytesIO(b),float_precision='round_trip')
def near(a,b,atol=1e-8):np.testing.assert_allclose(a,b,rtol=0,atol=atol)
def annual_readback():
    rows=[];verified=0;total_bytes=0
    for label,hash0 in MANIFESTS.items():
        path=BASE+label+'/'
        mb=signed(path+'publication_manifest.json',hash0);verified+=1;total_bytes+=len(mb)
        manifest=json.loads(mb)
        require(manifest['pipeline_id']=='3191680403' and manifest['execution_commit'].startswith('60835fdd'),'publication identity')
        raw={}
        for n,r in manifest['files'].items():
            require(n.startswith(path) and '/' not in n[len(path):],'archive path')
            b=signed(n,r['sha256']);require(len(b)==r['bytes'],'member size');raw[n[len(path):]]=b
            verified+=1;total_bytes+=len(b)
        require(len(raw)==11,'archive member count')
        rec=json.loads(raw['receipt.json']);require(rec['source_commit'].startswith('cb1e7e96') and rec['converged']==52560 and rec['dss_witnesses']==18,'producer scope')
        require(rec['output_sha256']=={n:pub.sha(b) for n,b in raw.items() if n!='receipt.json'},'producer hash membership')
        geom=json.loads(raw['geometry.json']);summary=readcsv(raw['summary.csv']);adverse=readcsv(raw['adverse.csv'])
        require(len(summary)==6 and summary.case.is_unique and not adverse.duplicated(['case','timestamp']).any(),'case/ledger uniqueness')
        for s in summary.itertuples():
            with np.load(io.BytesIO(raw[s.case+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],CLOCK)
                require(z['converged'].shape==(8760,) and z['converged'].all(),'all convergence')
                kw=z['house_kw'];x=z['metrics'];v=z['voltage_v'];i=z['current_a'];vb=z['voltage_base'];lim=z['current_limit'];vk=list(z['voltage_keys']);ik=list(z['current_keys'])
                require(kw.shape==(8760,8) and x.shape==(8760,12) and v.shape==(8760,len(vk)) and i.shape==(8760,len(ik)),'array dimensions')
                require(all(np.isfinite(a).all() for a in (kw,x,v,i,vb,lim)) and (kw>=0).all() and (v>0).all() and (i>=0).all(),'finite and sign')
                near(kw.sum(axis=0),np.full(8,1898.))
                near(x[:,0],kw.sum(axis=1),1e-10)
                near(x[:,1],kw.sum(axis=1)*np.tan(np.arccos(s.pf)),1e-10)
                near(x[:,4],1000*np.hypot(x[:,2],x[:,3])/7621,1e-10)
                require((x[:,7:10]>=-1e-10).all() and (x[:,2]>=-1e-10).all(),'loss or export')
                balance=(x[:,2]-x[:,0])*1000-x[:,7:10].sum(axis=1)
                near(balance,x[:,10]);require(abs(balance).max()<=2,'power balance')
                g=geom[s.case];hi=[vk.index(g['terms'][h][0]+':L'+str(g['terms'][h][1]+1)+'N') for h in HOUSES]
                hp=v[:,hi]/120;vp=v/vb
                hl=(hp<.95).any(axis=1);hh=(hp>1.05).any(axis=1);al=(vp<.95).any(axis=1);ah=(vp>1.05).any(axis=1)
                hw=(x[:,5:7]>5000/240+1e-8).any(axis=1);pr=x[:,4]>5000/7621+1e-8;co=(i>lim+1e-8).any(axis=1)
                bad=al|ah|hw|pr|co
                nf=hw.astype(int)+2*pr.astype(int)+4*co.astype(int)+8*((((v[:,hi]<114)|(v[:,hi]>126))&(kw>0)).any(axis=1)).astype(int)
                np.testing.assert_array_equal(z['native_flags'],nf)
                a=adverse[adverse.case==s.case]
                np.testing.assert_array_equal(a.timestamp.to_numpy(),CLOCK[bad])
                require((a.status=='LIMIT_VIOLATION').all(),'adverse status')
                for k,mask in [('house_low',hl),('house_high',hh),('all_lv_low',al),('all_lv_high',ah),('half_winding',hw),('primary',pr),('conductor',co)]:
                    np.testing.assert_array_equal(a[k].to_numpy(),mask[bad].astype(int))
                for k,m in [('min_house_pu',hp.min(axis=1)),('max_house_pu',hp.max(axis=1)),('min_all_lv_pu',vp.min(axis=1)),('max_all_lv_pu',vp.max(axis=1))]:near(a[k].to_numpy(),m[bad])
                neu=[j for j,k in enumerate(ik) if k.endswith(':N')]
                require(max(i[:,ik.index('U1:'+k)].max() for k in ('L1','L2','N'))<1e-8,'idle U1')
                result=dict(rows=8760,converged=8760,nonconverged=0,demand_total_kwh=kw.sum(),demand_solved_kwh=x[:,0].sum(),import_solved_kwh=x[:,2].sum(),coil_kwh=x[:,7].sum()/1000,line_kwh=x[:,8].sum()/1000,excitation_kwh=x[:,9].sum()/1000,max_balance_w=abs(balance).max(),min_house_pu=hp.min(),max_house_pu=hp.max(),min_all_lv_pu=vp.min(),max_all_lv_pu=vp.max(),max_u1_ll_v=v[:,vk.index('U1:L1L2')].max(),max_half_a=x[:,5:7].max(),max_primary_kva=np.hypot(x[:,2],x[:,3]).max(),max_neutral_a=i[:,neu].max(),max_conductor_loading=(i/lim).max(),house_low_hours=hl.sum(),house_high_hours=hh.sum(),all_lv_low_hours=al.sum(),all_lv_high_hours=ah.sum(),half_overload_hours=hw.sum(),primary_overload_hours=pr.sum(),conductor_overload_hours=co.sum(),adverse_solved_hours=bad.sum())
                for k,value in result.items():near(value,getattr(s,k))
                rows.append(dict(label=label,case=s.case,**{k:float(v) for k,v in result.items()}))
    require(len(rows)==12 and verified==24,'full readback scope')
    return pd.DataFrame(rows),dict(files=verified,bytes=total_bytes,case_hours=105120,adverse_case_hours=int(sum(x['adverse_solved_hours'] for x in rows)),new_AC=0,new_LP=0)
# Existing WP4 candidate specs, source rechecked on manufacturer HTML for SG05/SG02.
# All cases use historical 27 x 435W and three equal 9-module strings. 2+1 on 2 trackers, 1+1+1 on 3.
CANDIDATES={
 'SUN-8K-SG01LP1-US':dict(pv_w=10400,op_a=26,sc_a=44,trackers=(2,1),bat_a=190,ac_va=8800,ac_w=8000),
 'SUN-8K-SG05LP2-US-SM2':dict(pv_w=12800,op_a=32,sc_a=60,trackers=(2,1),bat_a=190,ac_va=8000,ac_w=8000),
 'SUN-8K-SG02LP2-US-AM2':dict(pv_w=12000,op_a=26,sc_a=44,trackers=(2,1),bat_a=190,ac_va=8000,ac_w=8000),
 'SUN-10K-SG02LP2-US-AM3':dict(pv_w=15000,op_a=26,sc_a=44,trackers=(1,1,1),bat_a=220,ac_va=10000,ac_w=10000)}
def pv_screen():
    from scipy.optimize import brentq
    resource=gzip.decompress(blob(FOUND+'fa2_6_pv_resource/hourly.csv.gz'))
    require(pub.sha(resource)=='98410b8783484ca5ae45bfb1d1183a467654f4e29f030e3b85690f898ac7094a','qualified decompressed resource SHA')
    weather=signed('case1/data/NASA_POWER_SanRafael_hourly_2025.csv','b8555ec0e89c2cff4909c70a0b02d78b9f770e9356e0904dba00599219db9736')
    r=readcsv(resource);w=readcsv(weather)
    np.testing.assert_array_equal(pd.to_datetime(r.iloc[:,0]).dt.strftime('%Y-%m-%d %H:%M:%S').to_numpy(),CLOCK)
    np.testing.assert_array_equal(pd.to_datetime(w.timestamp_lst).dt.strftime('%Y-%m-%d %H:%M:%S').to_numpy(),CLOCK)
    poa=r.corrected_poa_global_wm2.to_numpy();tc=w.T2M.to_numpy()+25/800*poa
    require(np.isfinite(poa).all() and np.isfinite(tc).all() and (poa>=0).all(),'resource finite')
    near(r.corrected_nasa_pv_dc_kw.sum(),7054.003295,1e-5)
    fixture=FOUND+'FA2_13_STATIC_IV_FIXTURE.py'
    source=blob(fixture)
    ns={'__name__':'fixture_import'};exec(compile(source,fixture,'exec'),ns)
    z=ns['fit']()
    near(np.exp(z),[14.25343849550822,1.871201562901879e-12,.15253268430233258,64.86580027938412,1.3279101342587405],2e-5)
    voc,isc,vmp,imp,_=ns['state'](z,800,45)
    require(abs(vmp-30.15)/30.15<.04 and abs(vmp*imp-325)/325<.03,'NOCT holdout')
    vals=[];summ=[]
    for k,(g,t) in enumerate(zip(poa,tc)):
        if g>0:
            voc,isc,vmp,imp,iv=ns['state'](z,float(g),float(t))
        else:voc=isc=vmp=imp=0.;iv=None
        for model,d in CANDIDATES.items():
            total=0.;blocked=False;no_window=False;limited=False
            for parallel in d['trackers']:
                if iv is None:continue
                if 9*voc*1.03>=500 or parallel*isc*1.03>d['sc_a']:blocked=True;continue
                lo=150/9;hi=min(425/9,voc)
                cap=d['op_a']/parallel
                if hi<=lo or iv(hi)>cap:no_window=True;continue
                if iv(lo)>cap:lo=brentq(lambda v:iv(v)-cap,lo,hi)
                vm=min(max(vmp,lo),hi);limited|=abs(vm-vmp)>1e-7
                total+=9*parallel*vm*iv(vm)
            total0=total
            # Absolute voltage/current flags are retained as unknown/unusable, not silently clipped.
            usable=np.nan if blocked else min(total,d['pv_w'])/1000
            vals.append(dict(timestamp=CLOCK[k],model=model,poa_wm2=g,cell_c=t,module_voc=voc,module_isc=isc,unconstrained_mpp_kw=27*vmp*imp/1000,tracker_upper_dc_kw=usable,post_loss_proxy_kw=.8*usable,absolute_limit_flag=int(blocked),no_tracking_window=int(no_window),operating_limited=int(limited),dc_power_limited=int(total0>d['pv_w']),nameplate_exceeds_published_input=int(11745>d['pv_w'])))
    df=pd.DataFrame(vals)
    for model,d in CANDIDATES.items():
        x=df[df.model==model];require(len(x)==8760,'candidate hours')
        summ.append(dict(model=model,panel_count=27,dc_nameplate_kw=11.745,published_pv_kw=d['pv_w']/1000,nameplate_gap_kw=(d['pv_w']-11745)/1000,stc_parallel_imp_a=max(d['trackers'])*13.17,operating_cap_a=d['op_a'],stc_parallel_isc_tol_a=max(d['trackers'])*14.22*1.03,isc_cap_a=d['sc_a'],max_battery_dc_kw_at_44_8v=44.8*d['bat_a']/1000,ac_kva=d['ac_va']/1000,absolute_limit_hours=int(x.absolute_limit_flag.sum()),no_tracking_hours=int(x.no_tracking_window.sum()),operating_limited_hours=int(x.operating_limited.sum()),dc_power_limited_hours=int(x.dc_power_limited.sum()),known_tracker_upper_kwh=x.tracker_upper_dc_kw.sum(),known_post_loss_proxy_kwh=x.post_loss_proxy_kw.sum(),peak_tracker_upper_kw=x.tracker_upper_dc_kw.max(),max_tol_voc_v=9*x.module_voc.max()*1.03,max_tol_tracker_isc_a=max(d['trackers'])*x.module_isc.max()*1.03))
    return df,pd.DataFrame(summ),dict(resource_sha256=pub.sha(resource),weather_sha256=pub.sha(weather),iv_fixture_sha256=pub.sha(source),fit_parameters=np.exp(z).tolist(),cell_temperature_range_c=[float(tc.min()),float(tc.max())],candidate_hours=len(df),new_AC=0,new_LP=0)
def main():
    pipeline=pub.gate()
    summary,ar=annual_readback()
    print('ER52_INDEPENDENT_READBACK '+json.dumps(ar),flush=True)
    hourly,pv,pr=pv_screen()
    files={'er52_readback.csv':summary.to_csv(index=False,lineterminator='\n').encode(),'pv_candidate_hourly.csv':hourly.to_csv(index=False,lineterminator='\n').encode(),'pv_candidate_summary.csv':pv.to_csv(index=False,lineterminator='\n').encode()}
    rec=dict(stage='ER53A_CONDITIONAL_SCREEN',pipeline=pipeline,source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),annual_archive=ar,pv_screen=pr,adopted_hardware=False,new_AC=0,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec)
    out=ROOT/'remote-research'/'er53a';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53a-candidate-screen',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53a-candidate-screen',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    for row in pv.to_dict(orient='records'):print('ER53A_SUMMARY '+json.dumps(row,allow_nan=False),flush=True)
    print('ER53A_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True)
    pub.publish_exact('er53a-candidate-screen',prefix,result,pipeline)
if __name__=='__main__':main()
