"""ER5.3b: corrected C1b source/tap and U1 response screen.
Signed ER5.2 nominal rows reused, no annual rerun, no dispatch/LP/field claims.
"""
import io, json, os, sys, itertools
import numpy as np
import pandas as pd
from er52_grid import ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,spec,loads,load_matrix,load_sources,build,solve,compare
sys.path.insert(0,str(ROOT))
from case1.workflows import runner_signed_publication_v1 as pub
from er53a_screen import BASE,MANIFESTS,blob,signed,near,readcsv
CAND='case1/studies/architecture_comparison/outputs/er53a_candidate_screen/pipeline_3191844541/'
CAND_HASH='b60e5dc8b421a5ba9d63e2018a96ed57d8056397540e469e15ac9aa18a17f3da'
FRACTIONS=(0.,.25,.5,.75,1.)
CORNERS=tuple(itertools.product((.97,1.,1.03),(-1,0,1)))
def require(ok,msg):
    if not ok:raise ValueError(msg)
def check_candidate():
    m=json.loads(signed(CAND+'publication_manifest.json',CAND_HASH))
    require(m['pipeline_id']=='3191844541' and len(m['files'])==4,'candidate parent')
    raw={}
    for n,r in m['files'].items():
        require(n.startswith(CAND),'candidate path')
        b=signed(n,r['sha256']);require(len(b)==r['bytes'],'candidate size');raw[n[len(CAND):]]=b
    rec=json.loads(raw['receipt.json']);require(rec['annual_archive']['case_hours']==105120 and rec['adopted_hardware'] is False,'candidate receipt')
    require(rec['output_sha256']=={n:pub.sha(b) for n,b in raw.items() if n!='receipt.json'},'candidate receipt hashes')
    hourly=readcsv(raw['pv_candidate_hourly.csv']);summary=readcsv(raw['pv_candidate_summary.csv'])
    require(len(hourly)==35040 and len(summary)==4 and not hourly.duplicated(['model','timestamp']).any(),'candidate chronology coverage')
    clock=pd.date_range('2025-01-01',periods=8760,freq='h').strftime('%Y-%m-%d %H:%M:%S').to_numpy()
    for r in summary.itertuples():
        h=hourly[hourly.model==r.model]
        np.testing.assert_array_equal(h.timestamp,clock)
        near(h.tracker_upper_dc_kw.sum(),r.known_tracker_upper_kwh)
        near(h.post_loss_proxy_kw.sum(),r.known_post_loss_proxy_kwh)
        near(h.tracker_upper_dc_kw.max(),r.peak_tracker_upper_kw)
        for k,col in [('absolute_limit_hours','absolute_limit_flag'),('operating_limited_hours','operating_limited'),('dc_power_limited_hours','dc_power_limited'),('no_tracking_hours','no_tracking_window')]:require(getattr(r,k)==h[col].sum(),'candidate flags '+k)
        near(h.post_loss_proxy_kw,.8*h.tracker_upper_dc_kw)
    return dict(files=5,rows=len(hourly),manifest_sha256=CAND_HASH)
def choose_hours(kw,clock,hpu,half,neut):
    reasons={}
    def add(i,r):reasons.setdefault(int(i),[]).append(r)
    total=kw.sum(axis=1)
    for month in range(1,13):
        idx=np.flatnonzero(pd.DatetimeIndex(pd.to_datetime(clock)).month==month)
        add(idx[total[idx].argmax()],f'MONTH_{month:02d}_PEAK')
    add(0,'FIRST')
    add(total.argmin(),'MIN_GROSS_DEMAND')
    add(hpu.min(axis=1).argmin(),'WORST_HOUSE_VOLTAGE')
    add(half.max(axis=1).argmax(),'PEAK_HALF_CURRENT')
    add(neut.max(axis=1).argmax(),'PEAK_NEUTRAL_CURRENT')
    return reasons
def metrics(v,i,primary_kw,primary_a,half,loss,balance,spu,hi,ui,vb,lim,ni,ui_i):
    h=v[hi]/120;allv=v/vb
    require(np.isfinite(v).all() and np.isfinite(i).all() and abs(balance)<=2,'finite/balance')
    require(abs(i[ui_i[2]])<1e-8,'U1 direct neutral')
    ll=float(v[ui]);ll_current=float(max(i[ui_i[0]],i[ui_i[1]]))
    lo=bool(h.min()<.95);high=bool(h.max()>1.05);av=bool(allv.min()<.95 or allv.max()>1.05)
    hw=bool(max(half)>5000/240+1e-8);pr=bool(primary_a>5000/7621+1e-8);co=bool((i>lim+1e-8).any())
    export=bool(primary_kw<-1e-8)
    return dict(min_house_pu=float(h.min()),max_house_pu=float(h.max()),min_all_lv_pu=float(allv.min()),max_all_lv_pu=float(allv.max()),u1_ll_v=ll,u1_current_a=ll_current,max_half_a=float(max(half)),max_neutral_a=float(i[ni].max()),primary_kw=float(primary_kw),primary_a=float(primary_a),loss_w=float(loss),balance_w=float(balance),house_low=int(lo),house_high=int(high),all_lv_violation=int(av),half_overload=int(hw),primary_overload=int(pr),conductor_overload=int(co),export=int(export),u1_band_violation=int(not 228<=ll<=252),pass_screen=int(not(av or hw or pr or co or export)))
def main():
    pipeline=pub.gate();cand=check_candidate();source=load_sources()
    rows=[];sample=[];wit=[];dem=[];lossrows=[];new=0;reuse=0;expected=0
    for label in LABELS:
        prefix=BASE+label+'/'
        man=json.loads(signed(prefix+'publication_manifest.json',MANIFESTS[label]))
        sumraw=signed(prefix+'summary.csv',man['files'][prefix+'summary.csv']['sha256']);summary=readcsv(sumraw)
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m=build(source,label,hyp,trunk,True);vp,ip=spec(m)
                kw,clock=load_matrix(source,m)
                path=prefix+case+'.npz';raw=signed(path,man['files'][path]['sha256'])
                with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock)
                    np.testing.assert_array_equal(z['house_kw'],kw)
                    require(z['converged'].all(),'ER52 convergence')
                    np.testing.assert_array_equal(z['voltage_keys'],[v[3] for v in vp])
                    np.testing.assert_array_equal(z['current_keys'],[i[2] for i in ip])
                    vv=z['voltage_v'];ii=z['current_a'];xx=z['metrics'];vb=z['voltage_base'];lim=z['current_limit']
                hi=[next(j for j,r in enumerate(vp) if r[:3]==(m['terms'][h][0],m['terms'][h][1],2)) for h in HOUSES]
                ui=next(j for j,r in enumerate(vp) if r[3]=='U1:L1L2')
                ni=[j for j,r in enumerate(ip) if r[1]==2]
                ui_i=[next(j for j,r in enumerate(ip) if r[0]=='U1' and r[1]==leg) for leg in range(3)]
                hours=choose_hours(kw,clock,vv[:,hi]/120,xx[:,5:7],ii[:,ni])
                require(12<=len(hours)<=17,'sample count')
                expected+=len(hours)*len(CORNERS)*len(FRACTIONS)
                leg=[np.array([j for j,h in enumerate(HOUSES) if m['terms'][h][1]==k]) for k in (0,1)]
                total=kw.sum(axis=1);legs=[kw[:,j].sum(axis=1) for j in leg]
                corr=np.corrcoef(kw,rowvar=False)
                dem.append(dict(label=label,case=case,annual_kwh=float(total.sum()),gross_peak_kw=float(total.max()),sum_house_peaks_kw=float(kw.max(axis=0).sum()),coincidence_factor=float(total.max()/kw.max(axis=0).sum()),mean_pair_correlation=float(corr[np.triu_indices(8,1)].mean()),leg1_peak_kw=float(legs[0].max()),leg2_peak_kw=float(legs[1].max()),max_abs_leg_difference_kw=float(np.max(abs(legs[0]-legs[1]))),sample_hours=len(hours)))
                sr=summary[summary.case==case].iloc[0]
                lossrows.append(dict(label=label,case=case,import_kwh=float(sr.import_solved_kwh),loss_kwh=float(sr.import_solved_kwh-sr.demand_total_kwh),half_overload_hours=int(sr.half_overload_hours)))
                # Two independent actual-load witnesses at the selected extreme source/tap corners.
                peak=int(total.argmax())
                for spu,tap,frac in [(.97,1,0.),(1.03,-1,1.)]:
                    power=float(total[peak]*frac);ls=loads(m,kw[peak])+[('U1',0,1,complex(-1000*power,0))]
                    o,e=compare(5,m['edges'],ls,spu,tap)
                    require(abs(o['branch']['U1'][2])<1e-8,'DSS witness U1 neutral')
                    wit.append(dict(label=label,case=case,timestamp=clock[peak],source_pu=spu,tap=tap,injection_kw=power,**e))
                for t,reasons in sorted(hours.items()):
                    sample.append(dict(label=label,case=case,timestamp=clock[t],gross_kw=float(total[t]),reasons=';'.join(reasons)))
                    for spu,tap in CORNERS:
                        for f in FRACTIONS:
                            pinj=float(total[t]*f)
                            key=dict(label=label,case=case,timestamp=clock[t],source_pu=spu,tap=tap,injection_fraction=f,injection_kw=pinj,gross_kw=float(total[t]))
                            if spu==1 and tap==0 and f==0:
                                x=xx[t];r=metrics(vv[t],ii[t],x[2],x[4],x[5:7],x[7:10].sum(),x[10],spu,hi,ui,vb,lim,ni,ui_i);reuse+=1
                                rows.append(dict(**key,status='ARCHIVE_REUSE',**r));continue
                            new+=1
                            ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*pinj,0))]
                            try:o=solve(5,m['edges'],ls,spu,tap)
                            except RuntimeError as err:
                                if str(err)!='NONCONVERGED':raise
                                rows.append(dict(**key,status='NONCONVERGED',pass_screen=0));continue
                            v=np.array([abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp])
                            i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                            r=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,ui_i)
                            require(not r['export'],'P <= gross load, positive loss grid import expected')
                            rows.append(dict(**key,status='SOLVED',**r))
                print('ER53B_CASE '+json.dumps(dict(label=label,case=case,hours=len(hours),new_ac_cumulative=new,reused_cumulative=reuse)),flush=True)
    require(len(rows)==expected==new+reuse and len(wit)==24 and reuse==len(sample),'scope')
    df=pd.DataFrame(rows);require(not df.duplicated(['label','case','timestamp','source_pu','tap','injection_fraction']).any(),'duplicate point')
    corner=[];rob=[]
    for key,g in df.groupby(['label','case','source_pu','tap'],sort=False):
        a=g[g.injection_fraction==0];good=g[g.pass_screen==1];rescue=set(good.timestamp)-set(a[a.pass_screen==1].timestamp)
        corner.append(dict(zip(['label','case','source_pu','tap'],key),sample_hours=len(a),grid_only_pass=int(a.pass_screen.sum()),any_tested_injection_pass_hours=good.timestamp.nunique(),rescued_grid_only_adverse_hours=len(rescue),nonconverged=int((g.status=='NONCONVERGED').sum()),min_house_pu=g.min_house_pu.min(),max_u1_ll_v=g.u1_ll_v.max(),max_half_a=g.max_half_a.max()))
    for key,g in df.groupby(['label','case','timestamp'],sort=False):
        ok=g.groupby('injection_fraction').pass_screen.sum()
        possible=[float(f) for f,k in ok.items() if k==9]
        robust0=int(ok.loc[0.]==9)
        rob.append(dict(zip(['label','case','timestamp'],key),grid_only_all_corners_pass=robust0,any_common_tested_fraction_all_corners_pass=int(bool(possible)),common_passing_fractions=';'.join(map(str,possible)),passing_corner_count_best=int(ok.max())))
    economics=[]
    for label in LABELS:
        for hyp in HYPOTHESES:
            a=next(x for x in lossrows if x['label']==label and x['case']==ident(hyp,'2'))
            b=next(x for x in lossrows if x['label']==label and x['case']==ident(hyp,'1/0'))
            saved=a['loss_kwh']-b['loss_kwh']
            annual=saved*.29
            economics.append(dict(label=label,hypothesis=hyp,loss_saving_kwh=saved,historical_annual_saving_usd=annual,historical_25y_6pct_pv_usd=annual*(1-1.06**-25)/.06))
    files={}
    for n,table in [('points.csv',df),('selected_hours.csv',pd.DataFrame(sample)),('source_tap_summary.csv',pd.DataFrame(corner)),('common_fraction_screen.csv',pd.DataFrame(rob)),('dss_witnesses.csv',pd.DataFrame(wit)),('demand_diagnostics.csv',pd.DataFrame(dem)),('loss_value_proxy.csv',pd.DataFrame(economics))]:
        files[n]=table.to_csv(index=False,lineterminator='\n').encode()
    rec=dict(stage='ER53B_U1_SOURCE_TAP_SCREEN',pipeline=pipeline,source_commit=os.environ.get('ER53B_SOURCE_SHA'),candidate_readback=cand,configurations=12,sample_case_hours=len(sample),corners=9,injection_fractions=list(FRACTIONS),points=expected,new_AC=new,nominal_archive_reuse=reuse,dss_witnesses=len(wit),additional_native_witness_solves=len(wit),new_LP=0,nonconverged=int((df.status=='NONCONVERGED').sum()),common_pass_case_hours=sum(x['any_common_tested_fraction_all_corners_pass'] for x in rob),grid_only_common_pass_case_hours=sum(x['grid_only_all_corners_pass'] for x in rob),output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec)
    out=ROOT/'remote-research'/'er53b';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53b-source-tap',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53b-source-tap',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53B_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True)
    pub.publish_exact('er53b-source-tap',prefix,result,pipeline)
    require(rec['nonconverged']==0,'retained nonconvergence, scientific gate open')
if __name__=='__main__':main()
