"""ER5.3f: bounded matched combined tap/DER response on signed annual stress hours.
Fixed causal commands; no retuning, no new phase hypothesis or annual inference.
Reuses every available identical source/tap/time/P state. No previous solve repeated.
"""
import io,json,os,itertools
import numpy as np
import pandas as pd
from er53e_tap_mitigation import (ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,loads,load_sources,solve,compare,BASE,MANIFESTS,near,readcsv,archive,DEV,RESERVES,metrics,KEYS,IX,FLAG_KEYS,MODEL,D,DH,B,BH,COMMON,DETAIL,TK,TI,TF,TAPS,case_spec,baseline,calc_tap_flags,annual_energy)
from case1.workflows import runner_signed_publication_v1 as pub
E='case1/studies/architecture_comparison/outputs/er53e_tap_mitigation/pipeline_3192105958/'
EH={'PF98_L10':'d4932f6a002b997d8d5649e8afb2fda5eb0f1ce5e9530952afcf1d4511d8a1dd','PF95_L16':'40156f544062671edbc832e8138241307e92703d94299e7df253bb2b1b025125'}
MODES=('GRID_ONLY','DER_R20','DER_R40','DER_R60')
SOURCES=(.97,1.,1.03)
TAPSET=(-1,0,1)
def require(ok,msg):
    if not ok:raise ValueError(msg)
def common_d(a,h):
    g=lambda k:float(a[IX[k]])
    r=dict(min_house_pu=float(h.min()/120),max_house_pu=float(h.max()/120),min_all_lv_pu=g('min_all_lv_pu'),max_all_lv_pu=g('max_all_lv_pu'),u1_ll_v=g('u1_ll_v'),u1_current_a=g('u1_current_a'),max_half_a=max(g('half_l1_a'),g('half_l2_a')),max_neutral_a=g('max_neutral_a'),primary_kw=g('primary_kw'),primary_a=g('primary_a'),loss_w=sum(g(k) for k in ('coil_w','line_w','excitation_w')),balance_w=g('balance_w'),conductor_overload=int(g('max_conductor_excess_a')>1e-8))
    return r
def common_e(a):return {k:float(a[TI[k]]) for k in COMMON}
def classify(r,p):
    lo=int(r['min_all_lv_pu']<.95);hi=int(r['max_all_lv_pu']>1.05)
    half=int(r['max_half_a']>5000/240+1e-8);primary=int(r['primary_a']>5000/7621+1e-8)
    export=int(r['primary_kw']<-1e-8);u1=int(not 228<=r['u1_ll_v']<=252)
    dev=int(r['u1_current_a']>DEV[MODEL][1]+1e-8 or (p>1e-9 and not 211.2<r['u1_ll_v']<264))
    return dict(all_lv_low=lo,all_lv_high=hi,half_overload=half,primary_overload=primary,export=export,u1_band=u1,device_fail=dev,pass_screen=int(not(lo or hi or half or primary or r['conductor_overload'] or export or u1 or dev)))
def read_tap(er,case,clock,leg,gross):
    with np.load(io.BytesIO(er[case+'.npz']),allow_pickle=False) as z:
        for n,v in [('timestamp',clock),('metric_keys',TK),('flag_keys',TF),('house_ids',HOUSES),('house_leg',leg),('taps',TAPS)]:np.testing.assert_array_equal(z[n],v)
        a=z['metrics'];h=z['house_voltage_v'];ok=z['converged'];ev=z['evidence'];f=z['flags']
    require(a.shape==(2,8760,len(TK)) and h.shape==(2,8760,8) and ok.all(),'tap archive coverage')
    require(np.isin(ev,[1,2]).all() and np.isfinite(a[...,:len(COMMON)]).all(),'tap common finite')
    require(np.isnan(a[ev==1,len(COMMON):]).all() and np.isnan(h[ev==1]).all() and np.isfinite(a[ev==2]).all() and np.isfinite(h[ev==2]).all(),'tap evidence mask')
    np.testing.assert_array_equal(f,calc_tap_flags(a,ok))
    near(a[:,:,TI['primary_kw']]-gross[None,:],a[:,:,TI['loss_w']]/1000)
    require(abs(a[:,:,TI['u1_current_a']]).max()<1e-8,'tap no injection')
    near(a[ev==2,TI['min_house_pu']],h[ev==2].min(axis=1)/120)
    near(a[ev==2,TI['max_half_a']],a[ev==2][:,[TI['half_l1_a'],TI['half_l2_a']]].max(axis=1))
    require((a[:,:,TI['min_all_lv_pu']]<=a[:,:,TI['min_house_pu']]+1e-12).all() and (a[:,:,TI['max_all_lv_pu']]>=a[:,:,TI['max_house_pu']]-1e-12).all(),'tap all-terminal invariant')
    return a,ev,f
def main():
    pipeline=pub.gate();source=load_sources();energy=annual_energy()
    br,brec=archive(B,BH,8);old=readcsv(br['points.csv']);selected=readcsv(br['selected_hours.csv'])
    require(len(old)==8370 and len(selected)==186 and brec['nonconverged']==0,'signed original sample')
    require(not old.duplicated(['label','case','timestamp','source_pu','tap','injection_kw']).any(),'original state uniqueness')
    pts=[];hours=[];witness=[];rb=[]
    for label in LABELS:
        er,erec=archive(E+label+'/',EH[label],13);dr,drec=archive(D+label+'/',DH[label],12);gr,grec=archive(BASE+label+'/',MANIFESTS[label],11)
        require(erec['tap_case_hours']==105120 and erec['nonconverged']==0 and drec['converged']==157680 and grec['converged']==52560,'parent receipts')
        es=readcsv(er['mitigation_summary.csv']);el=readcsv(er['tap_adverse.csv'])
        require(len(es)==36 and not el.duplicated(['case','tap','timestamp']).any(),'tap tables')
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
                hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1)
                ba,h0,bad0=baseline(gr,case,kw,clock,ix,vp,ip)
                ta,tev,tf=read_tap(er,case,clock,leg,gross)
                for k,tap in enumerate(TAPS):
                    s=es[(es.case==case)&(es['mode']=='TAP_ONLY')&(es.tap==tap)].iloc[0];bad=tf[k,:,2:].any(axis=1)
                    require(int(bad.sum())==s.adverse_hours and int((bad0&~bad).sum())==s.rescued_hours and int((~bad0&bad).sum())==s.introduced_hours,'tap transition counts')
                    l=el[(el.case==case)&(el.tap==tap)];np.testing.assert_array_equal(l.timestamp,clock[bad]);np.testing.assert_array_equal(l[list(TF)].to_numpy(),tf[k,bad].astype(int))
                    near([ta[k,:,TI['primary_kw']].sum(),ta[k,:,TI['loss_w']].sum()/1000,ta[k,:,TI['min_house_pu']].min(),ta[k,:,TI['max_all_lv_pu']].max(),ta[k,:,TI['max_half_a']].max()],[s.import_kwh,s.loss_kwh,s.min_house_pu,s.max_all_lv_pu,s.max_half_a])
                rb.append(dict(label=label,case=case,tap_rows=17520,adverse=int(tf[:,:,2:].any(axis=-1).sum()),archive_reuse=int((tev==1).sum()),new_AC=0))
                with np.load(io.BytesIO(dr[case+'.npz']),allow_pickle=False) as z:
                    for n,v in [('timestamp',clock),('metric_keys',KEYS),('flag_keys',FLAG_KEYS),('house_ids',HOUSES),('house_leg',leg),('reserves',RESERVES)]:np.testing.assert_array_equal(z[n],v)
                    da=z['metrics'];dh=z['house_voltage_v'];dp=z['injection_kw'];df=z['flags'];require(z['converged'].all(),'DER parent convergence')
                require(da.shape==(3,8760,len(KEYS)) and dh.shape==(3,8760,8) and dp.shape==(3,8760),'DER parent shape')
                for k,r in enumerate(RESERVES):
                    g=energy[energy.reserve==r];np.testing.assert_array_equal(g.timestamp,clock);np.testing.assert_array_equal(g.inverter_p_kw,dp[k]);near(g.demand_kw,gross)
                pv=energy[energy.reserve==RESERVES[0]].pv_available_dc_kw.to_numpy();day=np.flatnonzero(pv>0);require(len(day)>0,'daylight')
                # Predeclared deterministic stress selection, all previously selected hours retained.
                at={stamp:i for i,stamp in enumerate(clock)};choice={}
                def add(t,reason):choice.setdefault(int(t),[]).append(reason)
                sel=selected[(selected.label==label)&(selected.case==case)]
                for s in sel.itertuples():add(at[s.timestamp],'ER53B:'+s.reasons)
                add(pv.argmax(),'MAX_PV');add(day[gross[day].argmin()],'MIN_DAY_DEMAND')
                add(day[(pv[day]/gross[day]).argmax()],'MAX_PV_TO_DEMAND')
                for k,tap in enumerate(TAPS):
                    add(ta[k,:,TI['min_house_pu']].argmin(),'TAP_'+str(tap)+'_MIN_V')
                    add(ta[k,:,TI['max_all_lv_pu']].argmax(),'TAP_'+str(tap)+'_MAX_V')
                    add(ta[k,:,TI['max_half_a']].argmax(),'TAP_'+str(tap)+'_MAX_HALF')
                for k,r in enumerate(RESERVES):
                    add(da[k,:,IX['u1_ll_v']].argmax(),'R'+str(int(r*100))+'_MAX_U1')
                    add(dp[k].argmax(),'R'+str(int(r*100))+'_MAX_P')
                require(len(sel)<=len(choice)<=32,'sample bound')
                known={}
                def store(key,r,origin):
                    if key in known:
                        oldr,_=known[key]
                        near([r[n] for n in COMMON],[oldr[n] for n in COMMON],1e-7)
                    else:known[key]=(r,origin)
                ob=old[(old.label==label)&(old.case==case)]
                for s in ob.itertuples(index=False):
                    if at[s.timestamp] not in choice:continue
                    store((at[s.timestamp],float(s.source_pu),int(s.tap),float(s.injection_kw)),{n:float(getattr(s,n)) for n in COMMON},'ER53B')
                for t in choice:
                    store((t,1.,0,0.),common_d(ba[t],h0[t]),'ER52')
                    for k,tap in enumerate(TAPS):store((t,1.,tap,0.),common_e(ta[k,t]),'ER53E')
                    for k in range(3):store((t,1.,0,float(dp[k,t])),common_d(da[k,t],dh[k,t]),'ER53D')
                request=[]
                for t,reasons in sorted(choice.items()):
                    hours.append(dict(label=label,case=case,timestamp=clock[t],gross_kw=float(gross[t]),pv_dc_kw=float(pv[t]),reasons=';'.join(reasons)))
                    for spu,tap,mode in itertools.product(SOURCES,TAPSET,range(4)):
                        p=0. if mode==0 else float(dp[mode-1,t])
                        require(0<=p<=gross[t]+1e-8,'command bound')
                        request.append((t,spu,tap,mode,p))
                newkeys={(t,spu,tap,p) for t,spu,tap,mode,p in request if (t,spu,tap,p) not in known}
                # Independently solve new extreme source cases, not historical points.
                low=[k for k in newkeys if k[1:3]==(.97,1)]
                high=[k for k in newkeys if k[1:3]==(1.03,-1)]
                require(low and high,'new witness candidates')
                wkeys={max(low,key=lambda k:(gross[k[0]]-k[3],gross[k[0]],-k[0],k[3])),max(high,key=lambda k:(k[3],-gross[k[0]],-k[0]))}
                for t,spu,tap,mode,p in request:
                    key=(t,spu,tap,p);identity=dict(label=label,case=case,timestamp=clock[t],source_pu=spu,tap=tap,mode=MODES[mode],injection_kw=p,gross_kw=float(gross[t]),pv_dc_kw=float(pv[t]))
                    if key in known:
                        r,origin=known[key]
                        evidence='SAME_COMMAND' if origin in ('NEW','NEW_DSS','NONCONVERGED') else origin
                    else:
                        ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
                        origin='NEW_DSS' if key in wkeys else 'NEW'
                        try:
                            if key in wkeys:
                                o,e=compare(5,m['edges'],ls,spu,tap);witness.append(dict(**identity,**e))
                            else:o=solve(5,m['edges'],ls,spu,tap)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED' or key in wkeys:raise
                            r={};origin='NONCONVERGED'
                        else:
                            v=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                            full=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
                            r={n:full[n] for n in COMMON}
                        known[key]=(r,origin);evidence=origin
                    if not r:
                        pts.append(dict(**identity,evidence=evidence,converged=0,pass_screen=0));continue
                    near(r['primary_kw'],gross[t]-p+r['loss_w']/1000)
                    near(r['u1_current_a']*r['u1_ll_v']/1000,p)
                    require(r['loss_w']>=0 and abs(r['balance_w'])<=2 and r['primary_kw']>=-1e-8,'physical closure')
                    pts.append(dict(**identity,evidence=evidence,converged=1,**r,**classify(r,p)))
                print('ER53F_CASE '+json.dumps(dict(label=label,case=case,selected_hours=len(choice),unique_new=len(newkeys))),flush=True)
    df=pd.DataFrame(pts);hd=pd.DataFrame(hours);wd=pd.DataFrame(witness)
    require(len(df)==len(hd)*36 and len(wd)==24 and len(rb)==12,'stage coverage')
    key=['label','case','timestamp','source_pu','tap','mode']
    require(not df.duplicated(key).any() and not hd.duplicated(['label','case','timestamp']).any(),'unique sample scope')
    summary=[];rob=[]
    for k,g in df.groupby(['label','case','source_pu','tap','mode'],sort=False):
        summary.append(dict(zip(['label','case','source_pu','tap','mode'],k),sample_hours=len(g),passing_hours=int(g.pass_screen.sum()),low_hours=int(g.all_lv_low.sum()),high_hours=int(g.all_lv_high.sum()),half_hours=int(g.half_overload.sum()),device_hours=int(g.device_fail.sum()),nonconverged=int((g.converged==0).sum()),min_house_pu=g.min_house_pu.min(),max_all_lv_pu=g.max_all_lv_pu.max()))
    for k,g in df.groupby(['label','case','tap','mode'],sort=False):
        all3=g.groupby('timestamp').pass_screen.sum();require(len(g)==3*len(all3),'fixed tap coverage')
        rob.append(dict(zip(['label','case','tap','mode'],k),sample_hours=len(all3),all_three_sources_pass_hours=int((all3==3).sum()),zero_sources_pass_hours=int((all3==0).sum()),total_passing_source_hours=int(all3.sum())))
    tables={'points.csv':df,'selected_hours.csv':hd,'corner_summary.csv':pd.DataFrame(summary),'fixed_tap_robustness.csv':pd.DataFrame(rob),'tap_readback.csv':pd.DataFrame(rb),'dss_witnesses.csv':wd}
    files={n:t.to_csv(index=False,lineterminator='\n').encode() for n,t in tables.items()}
    # Separate serialized data invariants: reconstruct all flags independently of solver execution.
    q=readcsv(files['points.csv']);hs=readcsv(files['selected_hours.csv'])
    require(len(q)==len(df) and len(hs)==len(hd) and not q.duplicated(key).any(),'serialized coverage')
    ok=q.converged==1;z=q[ok]
    expect=(z.min_all_lv_pu>=.95)&(z.max_all_lv_pu<=1.05)&(z.max_half_a<=5000/240+1e-8)&(z.primary_a<=5000/7621+1e-8)&(z.conductor_overload==0)&(z.primary_kw>=-1e-8)&z.u1_ll_v.between(228,252)&(z.u1_current_a<=DEV[MODEL][1]+1e-8)&((z.injection_kw<=1e-9)|((z.u1_ll_v>211.2)&(z.u1_ll_v<264)))
    np.testing.assert_array_equal(z.pass_screen,expect.astype(int));require((q.loc[~ok,'pass_screen']==0).all(),'nonconvergent retention')
    near(z.primary_kw,z.gross_kw-z.injection_kw+z.loss_w/1000)
    rec=dict(stage='ER53F_COMBINED_STRESS',pipeline=pipeline,source_commit=os.environ.get('ER53F_SOURCE_SHA'),tap_archive_files=28,tap_archive_rows=210240,prior_DER_files=26,prior_grid_files=24,selected_case_hours=len(hd),points=len(df),new_AC=int(df.evidence.isin(['NEW','NEW_DSS','NONCONVERGED']).sum()),archive_reuse=int(df.evidence.isin(['ER52','ER53B','ER53D','ER53E']).sum()),same_command_reuse=int((df.evidence=='SAME_COMMAND').sum()),nonconverged_rows=int((df.converged==0).sum()),dss_witnesses=len(wd),dss_native_included_in_new_AC=True,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    require(rec['points']==rec['new_AC']+rec['archive_reuse']+rec['same_command_reuse'],'evidence accounting')
    files['receipt.json']=pub.canonical(rec)
    out=ROOT/'remote-research'/'er53f';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53f-combined',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53f-combined',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53F_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact('er53f-combined',prefix,result,pipeline)
    require(rec['nonconverged_rows']==0,'retained nonconvergence')
if __name__=='__main__':main()
