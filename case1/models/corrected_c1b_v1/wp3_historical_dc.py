"""WP3: corrected historical DC availability on identical reference array.
Use archived raw GHI/T2M, not legacy AC yield. No new dispatch or reliability claim.
"""
import argparse,gzip,io,json,os,subprocess
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from er53a_screen import ROOT,FOUND,blob,signed,readcsv,near,CANDIDATES
from case1.workflows import runner_signed_publication_v1 as pub
REF='91765f5ce6952dde81c66017cdaccd511acac92d'
PATH='Research Data/Shehan/Reference_Release_v2/data/pv_data/PV_sources_hourly_2014_2023.csv'
SHA='254d5b925e1b58823d363fa921ef484ea071fe599aaa7ca8869ec4f18f2387a8'
COLS={'NASA':('NASA_GHI_W/m2','NASA_T2M_C'),'NSRDB':('NSRDB_GHI_W/m2','NSRDB_Temp_C')}
MODEL='SUN-8K-SG05LP2-US-SM2'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def poa_for(pvlib,clock,ghi):
    time=clock.tz_localize('Etc/GMT+5')+pd.Timedelta(minutes=30)
    sun=pvlib.solarposition.get_solarposition(time,6.2523,-75.0143,altitude=1291.33)
    zen=sun.zenith.to_numpy()
    c=pvlib.irradiance.erbs(ghi,zen,time)
    dni=np.maximum(c.dni.to_numpy(),0);dhi=np.maximum(c.dhi.to_numpy(),0)
    plane=np.maximum(0,np.asarray(pvlib.irradiance.get_total_irradiance(5,180,sun.apparent_zenith.to_numpy(),sun.azimuth.to_numpy(),dni,ghi,dhi,albedo=.20,model='isotropic')['poa_global']))
    mask=(ghi>20)&(zen<87);cl=dni*np.maximum(0,np.cos(np.deg2rad(zen)))+dhi
    require(np.isfinite(plane).all() and np.isfinite(cl).all() and mask.any(),'POA finite')
    return plane,float(np.max(abs(cl[mask]-ghi[mask])/ghi[mask]))
def main(source,first):
    pipeline=pub.gate()
    # Gate version-independent by exact archived 2025 reference POA, prior to new calculations.
    import pvlib
    weather=readcsv(signed('case1/data/NASA_POWER_SanRafael_hourly_2025.csv','b8555ec0e89c2cff4909c70a0b02d78b9f770e9356e0904dba00599219db9736'))
    rb=gzip.decompress(blob(FOUND+'fa2_6_pv_resource/hourly.csv.gz'));require(pub.sha(rb)=='98410b8783484ca5ae45bfb1d1183a467654f4e29f030e3b85690f898ac7094a','2025 corrected resource pin')
    r=readcsv(rb);t0=pd.DatetimeIndex(pd.to_datetime(weather.timestamp_lst))
    np.testing.assert_array_equal(pd.to_datetime(r.iloc[:,0]).to_numpy(),t0.to_numpy())
    plane0,cl0=poa_for(pvlib,t0,weather.ALLSKY_SFC_SW_DWN.to_numpy(float));delta=float(np.max(abs(plane0-r.corrected_poa_global_wm2.to_numpy())))
    require(delta<=1e-5 and cl0<=.02,'2025 POA regression')
    print('WP3_2025_POA_REGRESSION '+json.dumps(dict(pvlib=pvlib.__version__,max_delta_wm2=delta,closure=cl0)),flush=True)
    b=subprocess.check_output(['git','show',REF+':'+PATH],cwd=ROOT);require(pub.sha(b)==SHA,'historical team weather source')
    a=readcsv(b);utc=pd.DatetimeIndex(pd.to_datetime(a.time_utc_start));clock=pd.DatetimeIndex(pd.to_datetime(a['time_local_start (UTC-5)']))
    np.testing.assert_array_equal(utc.to_numpy()-np.timedelta64(5,'h'),clock.to_numpy())
    take=(clock.year>=first)&(clock.year<first+3);a=a.loc[take].reset_index(drop=True);clock=clock[take]
    expected=pd.date_range(str(first)+'-01-01',str(first+3)+'-01-01',freq='h',inclusive='left')
    np.testing.assert_array_equal(clock.to_numpy(),expected.to_numpy())
    g=a[COLS[source][0]].to_numpy(float);temp=a[COLS[source][1]].to_numpy(float)
    require(np.isfinite(g).all() and np.isfinite(temp).all() and (g>=0).all() and (temp>-100).all(),'raw weather finite')
    poa,closure=poa_for(pvlib,clock,g);require(closure<=.02,'historical component closure')
    tc=temp+25/800*poa;fixture=FOUND+'FA2_13_STATIC_IV_FIXTURE.py';code=blob(fixture);ns={'__name__':'fixture_import'};exec(compile(code,fixture,'exec'),ns);z=ns['fit']()
    near(np.exp(z),[14.25343849550822,1.871201562901879e-12,.15253268430233258,64.86580027938412,1.3279101342587405],2e-5)
    voc,isc,vmp,imp,_=ns['state'](z,800,45);require(abs(vmp-30.15)/30.15<.04 and abs(vmp*imp-325)/325<.03,'NOCT holdout')
    d=CANDIDATES[MODEL];out=ROOT/'remote-research'/('wp3-'+source+'-'+str(first));out.mkdir(parents=True,exist_ok=False)
    rows=[];summary=[];files={}
    for year in range(first,first+3):
        ii=np.flatnonzero(clock.year==year);rr=[]
        for k in ii:
            voc=isc=vmp=imp=total=0.;blocked=limited=no_window=False
            if poa[k]>0:
                voc,isc,vmp,imp,iv=ns['state'](z,float(poa[k]),float(tc[k]))
                for parallel in d['trackers']:
                    if 9*voc*1.03>=500 or parallel*isc*1.03>d['sc_a']:blocked=True;continue
                    lo=150/9;hi=min(425/9,voc);cap=d['op_a']/parallel
                    if hi<=lo or iv(hi)>cap:no_window=True;continue
                    if iv(lo)>cap:lo=brentq(lambda v:iv(v)-cap,lo,hi)
                    vm=min(max(vmp,lo),hi);limited|=abs(vm-vmp)>1e-7;total+=9*parallel*vm*iv(vm)
            avail=np.nan if blocked else min(total,d['pv_w'])/1000
            rr.append(dict(timestamp=clock[k].strftime('%Y-%m-%d %H:%M:%S'),ghi_wm2=g[k],ambient_c=temp[k],poa_wm2=poa[k],cell_c=tc[k],module_voc=voc,module_isc=isc,unconstrained_mpp_kw=27*vmp*imp/1000,tracker_upper_dc_kw=avail,post_loss_proxy_kw=.8*avail,absolute_limit_flag=int(blocked),no_tracking_window=int(no_window),operating_limited=int(limited),dc_power_limited=int(total>d['pv_w'])))
        f=pd.DataFrame(rr);require(len(f)==len(ii),'year coverage')
        known=f.post_loss_proxy_kw.notna();require((f.loc[known,'post_loss_proxy_kw']>=0).all() and (f.loc[known,'post_loss_proxy_kw']<=.8*d['pv_w']/1000+1e-8).all(),'DC envelope')
        fname='hourly_'+str(year)+'.csv.gz';files[fname]=gzip.compress(f.to_csv(index=False,lineterminator='\n').encode(),mtime=0);(out/fname).write_bytes(files[fname])
        check=readcsv(gzip.decompress(files[fname]));np.testing.assert_array_equal(check.timestamp,f.timestamp);near(check.post_loss_proxy_kw,f.post_loss_proxy_kw)
        row=dict(source=source,year=year,hours=len(f),known_hours=int(known.sum()),absolute_limit_hours=int(f.absolute_limit_flag.sum()),no_tracking_hours=int(f.no_tracking_window.sum()),operating_limited_hours=int(f.operating_limited.sum()),dc_power_limited_hours=int(f.dc_power_limited.sum()),ghi_kwh_m2=float(f.ghi_wm2.sum()/1000),poa_kwh_m2=float(f.poa_wm2.sum()/1000),known_tracker_upper_dc_kwh=float(f.tracker_upper_dc_kw.sum()),known_post_loss_proxy_kwh=float(f.post_loss_proxy_kw.sum()),peak_known_dc_kw=float(f.post_loss_proxy_kw.max()),max_tol_string_v=float(9*f.module_voc.max()*1.03),max_tol_tracker_isc_a=float(2*f.module_isc.max()*1.03))
        summary.append(row);print('WP3_YEAR '+json.dumps(row,allow_nan=False),flush=True)
    require(sum(x['hours'] for x in summary)==len(clock),'block coverage')
    files['summary.csv']=pd.DataFrame(summary).to_csv(index=False,lineterminator='\n').encode()
    receipt=dict(stage='WP3_HISTORICAL_DC_RESOURCE',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),weather_source=source,weather_commit=REF,weather_sha256=SHA,first_year=first,last_year=first+2,hours=len(clock),pvlib=pvlib.__version__,reference_2025_poa_max_delta_wm2=delta,max_daylight_closure_error=closure,fit_parameters=np.exp(z).tolist(),iv_fixture_sha256=pub.sha(code),model=MODEL,panel_count=27,tracker_strings=[2,1],post_loss_proxy=.8,new_AC=0,new_LP=0,new_dispatch=0,output_sha256={k:pub.sha(b) for k,b in files.items()})
    files['receipt.json']=pub.canonical(receipt)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='wp3-history-'+source+'-'+str(first);prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('WP3_HISTORY_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('source',choices=list(COLS));a.add_argument('first',type=int,choices=[2014,2017,2020]);x=a.parse_args();main(x.source,x.first)
