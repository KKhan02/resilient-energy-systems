"""ER5.3g discrete active-power feasibility oracle, same ER5.3f stress hours.
No annual/continuous feasibility, control implementation, SOC replay or equipment adoption.
Only genuinely new exact state keys solved. Independent witnesses use new states.
"""
import json,os,itertools
import numpy as np
import pandas as pd
from er53f_combined import (ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,loads,load_sources,solve,compare,near,readcsv,archive,DEV,RESERVES,metrics,MODEL,B,BH,COMMON,MODES,SOURCES,TAPSET,case_spec,classify,annual_energy)
from case1.workflows import runner_signed_publication_v1 as pub
F='case1/studies/architecture_comparison/outputs/er53f_combined_stress/pipeline_3192209874/'
FH='a013b4e3fc4dba90a01502eea83bf153de0da3fc93f25910141517587172e46d'
FRACTIONS=tuple(j/8 for j in range(9))
BOUNDS=('GROSS','R20','R40','R60')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def audit_parent():
    raw,rec=archive(F,FH,7);df=readcsv(raw['points.csv']);hd=readcsv(raw['selected_hours.csv']);cs=readcsv(raw['corner_summary.csv']);rob=readcsv(raw['fixed_tap_robustness.csv'])
    key=['label','case','timestamp','source_pu','tap','mode']
    require(rec['points']==len(df)==8460 and rec['selected_case_hours']==len(hd)==235 and rec['nonconverged_rows']==0 and (df.converged==1).all(),'parent identity')
    require(not df.duplicated(key).any() and not hd.duplicated(key[:3]).any() and (df.groupby(key[:3]).size()==36).all(),'parent coverage')
    near(df.primary_kw,df.gross_kw-df.injection_kw+df.loss_w/1000)
    near(df.u1_current_a*df.u1_ll_v/1000,df.injection_kw)
    expected=(df.min_all_lv_pu>=.95)&(df.max_all_lv_pu<=1.05)&(df.max_half_a<=5000/240+1e-8)&(df.primary_a<=5000/7621+1e-8)&(df.conductor_overload==0)&(df.primary_kw>=-1e-8)&df.u1_ll_v.between(228,252)&(df.u1_current_a<=DEV[MODEL][1]+1e-8)&((df.injection_kw<=1e-9)|((df.u1_ll_v>211.2)&(df.u1_ll_v<264)))
    np.testing.assert_array_equal(df.pass_screen,expected.astype(int))
    ck=['label','case','source_pu','tap','mode'];rk=['label','case','tap','mode']
    require(len(cs)==432 and len(rob)==144,'summary shape')
    x=df.groupby(ck).agg(n=('pass_screen','size'),passed=('pass_screen','sum')).reset_index().merge(cs,on=ck,validate='one_to_one')
    np.testing.assert_array_equal(x.n,x.sample_hours);np.testing.assert_array_equal(x.passed,x.passing_hours)
    x=df.groupby(rk+['timestamp']).pass_screen.sum().reset_index()
    y=x.groupby(rk).agg(n=('pass_screen','size'),all3=('pass_screen',lambda v:int((v==3).sum())),zero=('pass_screen',lambda v:int((v==0).sum())),total=('pass_screen','sum')).reset_index().merge(rob,on=rk,validate='one_to_one')
    for a,b in [('n','sample_hours'),('all3','all_three_sources_pass_hours'),('zero','zero_sources_pass_hours'),('total','total_passing_source_hours')]:np.testing.assert_array_equal(y[a],y[b])
    return df,hd
def summary_rows(df,cmds):
    # All tested command sets are the same across the three source hypotheses at a given timestamp.
    # No interpolation or assumption of connected feasible intervals.
    keys=['label','case','timestamp','tap'];corner=[];rob=[]
    for k,g in df.groupby(keys,sort=False):
        powers=np.sort(g.injection_kw.unique())
        require(len(g)==len(powers)*3 and not g.duplicated(['source_pu','injection_kw']).any(),'command set coverage')
        pvt=g.pivot(index='injection_kw',columns='source_pu',values='pass_screen').reindex(index=powers,columns=SOURCES)
        require(not pvt.isna().any().any(),'all source keys')
        flags=pvt.to_numpy(bool)
        c=cmds[k[:3]]
        caps=[float(g.gross_kw.iloc[0]),*c]
        for mode,cap in zip(BOUNDS,caps):
            allow=powers<=cap # strict, no extra energy commanded
            require(allow.any(),'zero available')
            ok=flags&allow[:,None];common=ok.all(axis=1)
            any_source=ok.any(axis=0)
            for j,spu in enumerate(SOURCES):
                p=powers[ok[:,j]]
                tested=ok[allow,j]
                islands=int(tested[0])+int((~tested[:-1]&tested[1:]).sum())
                actual=pvt.loc[cap,spu] if cap in pvt.index else np.nan
                if mode!='GROSS':require(np.isfinite(actual),'actual command in grid')
                corner.append(dict(zip(keys,k),source_pu=spu,bound=mode,p_cap_kw=cap,n_tested=int(allow.sum()),n_pass=int(len(p)),any_pass=int(len(p)>0),min_pass_kw=float(p.min()) if len(p) else np.nan,max_pass_kw=float(p.max()) if len(p) else np.nan,observed_pass_runs=islands,actual_cap_pass=actual,curtail_only_rescue=int(mode!='GROSS' and actual==0 and len(p)>0)))
            p=powers[common];rob.append(dict(zip(keys,k),bound=mode,p_cap_kw=cap,all_sources_individually_feasible=int(any_source.all()),sources_with_any_pass=int(any_source.sum()),common_command_exists=int(len(p)>0),common_min_kw=float(p.min()) if len(p) else np.nan,common_max_kw=float(p.max()) if len(p) else np.nan,common_command_count=len(p),source_observation_gap=int(any_source.all() and not len(p))))
    return pd.DataFrame(corner),pd.DataFrame(rob)
def main():
    pipeline=pub.gate();parent,hd=audit_parent();br,brec=archive(B,BH,8);old=readcsv(br['points.csv'])
    require(len(old)==8370 and brec['nonconverged']==0,'ER53b identity')
    source=load_sources();energy=annual_energy();pts=[];wit=[];cmds={}
    for label in LABELS:
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
                hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1);at={stamp:t for t,stamp in enumerate(clock)}
                sh=hd[(hd.label==label)&(hd.case==case)];pf=parent[(parent.label==label)&(parent.case==case)];ob=old[(old.label==label)&(old.case==case)]
                known={};sample_stamps=set(sh.timestamp)
                parent_cmd={(s.timestamp,float(s.source_pu),int(s.tap),s.mode):float(s.injection_kw) for s in pf.itertuples(index=False)}
                def store(key,r,origin):
                    if key in known:
                        previous,_=known[key];near([r[n] for n in COMMON],[previous[n] for n in COMMON],1e-7)
                    else:known[key]=(r,origin)
                for frame,origin in [(pf,'ER53F'),(ob,'ER53B')]:
                    for s in frame.itertuples(index=False):
                        if s.timestamp not in sample_stamps:continue
                        store((at[s.timestamp],float(s.source_pu),int(s.tap),float(s.injection_kw)),{n:float(getattr(s,n)) for n in COMMON},origin)
                actual=[]
                for reserve in RESERVES:
                    e=energy[energy.reserve==reserve];np.testing.assert_array_equal(e.timestamp,clock);near(e.demand_kw,gross);actual.append(e.inverter_p_kw.to_numpy())
                request=[]
                for h in sh.itertuples(index=False):
                    t=at[h.timestamp];near(h.gross_kw,gross[t])
                    caps=tuple(float(a[t]) for a in actual);cmds[label,case,h.timestamp]=caps
                    powers=sorted({float(gross[t]*f) for f in FRACTIONS}|set(caps))
                    require(len(powers)<=12 and min(powers)==0 and max(powers)<=gross[t]+1e-8,'command grid')
                    # Parent includes all actual commands exactly; no silent float rounding.
                    for spu,tap in itertools.product(SOURCES,TAPSET):
                        for r,p in zip(MODES,(0.,*caps)):
                            require(parent_cmd[h.timestamp,spu,tap,r]==p,'signed command identity')
                        for p in powers:request.append((t,spu,tap,p))
                require(len(set(request))==len(request),'unique requests')
                new=[k for k in request if k not in known]
                lo=[k for k in new if k[1:3]==(.97,1)];hh=[k for k in new if k[1:3]==(1.03,-1)]
                require(lo and hh,'new DSS witnesses')
                # Two new mid-range stress witnesses, never rerun original native calculations.
                wkeys={max(lo,key=lambda k:(gross[k[0]],-abs(k[3]/gross[k[0]]-.5),-k[0],k[3])),max(hh,key=lambda k:(k[3],-k[0]))}
                for t,spu,tap,p in request:
                    key=(t,spu,tap,p);identity=dict(label=label,case=case,timestamp=clock[t],source_pu=spu,tap=tap,injection_kw=p,gross_kw=float(gross[t]))
                    if key in known:r,evidence=known[key]
                    else:
                        ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
                        evidence='NEW_DSS' if key in wkeys else 'NEW'
                        try:
                            if key in wkeys:
                                o,e=compare(5,m['edges'],ls,spu,tap);wit.append(dict(**identity,**e))
                            else:o=solve(5,m['edges'],ls,spu,tap)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED' or key in wkeys:raise
                            r={};evidence='NONCONVERGED'
                        else:
                            v=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                            full=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
                            r={n:full[n] for n in COMMON}
                    if not r:
                        pts.append(dict(**identity,evidence=evidence,converged=0,pass_screen=0));continue
                    near(r['primary_kw'],gross[t]-p+r['loss_w']/1000);near(r['u1_ll_v']*r['u1_current_a']/1000,p)
                    require(r['loss_w']>=0 and abs(r['balance_w'])<=2 and r['primary_kw']>=-1e-8,'physical closure')
                    pts.append(dict(**identity,evidence=evidence,converged=1,**r,**classify(r,p)))
                print('ER53G_CASE '+json.dumps(dict(label=label,case=case,selected_hours=len(sh),requested=len(request),new=len(new))),flush=True)
    df=pd.DataFrame(pts);wd=pd.DataFrame(wit)
    key=['label','case','timestamp','source_pu','tap','injection_kw']
    require(19035<=len(df)<=25380 and len(wd)==24 and len(cmds)==235 and not df.duplicated(key).any(),'scope')
    # Serialized audit and separate classification, then derive discrete response from saved bytes.
    pb=df.to_csv(index=False,lineterminator='\n').encode();q=readcsv(pb)
    require(len(q)==len(df) and not q.duplicated(key).any(),'serialized coverage')
    z=q[q.converged==1];expect=(z.min_all_lv_pu>=.95)&(z.max_all_lv_pu<=1.05)&(z.max_half_a<=5000/240+1e-8)&(z.primary_a<=5000/7621+1e-8)&(z.conductor_overload==0)&(z.primary_kw>=-1e-8)&z.u1_ll_v.between(228,252)&(z.u1_current_a<=DEV[MODEL][1]+1e-8)&((z.injection_kw<=1e-9)|((z.u1_ll_v>211.2)&(z.u1_ll_v<264)))
    np.testing.assert_array_equal(z.pass_screen,expect.astype(int));require((q.loc[q.converged!=1,'pass_screen']==0).all(),'nonconvergent retention')
    near(z.primary_kw,z.gross_kw-z.injection_kw+z.loss_w/1000)
    # Independently confirm all original actual operating commands and classifications present.
    pq=parent.merge(q[key+['pass_screen']],on=key,validate='many_to_one',suffixes=('_parent','_new'))
    require(len(pq)==8460,'parent exact command coverage');np.testing.assert_array_equal(pq.pass_screen_parent,pq.pass_screen_new)
    corner,rob=summary_rows(q,cmds)
    require(len(corner)==235*3*3*4 and len(rob)==235*3*4,'oracle coverage')
    agg=corner.groupby(['label','case','source_pu','tap','bound'],sort=False).agg(sample_hours=('any_pass','size'),feasible_hours=('any_pass','sum'),curtail_only_rescue_hours=('curtail_only_rescue','sum'),multiple_pass_runs=('observed_pass_runs',lambda x:int((x>1).sum()))).reset_index()
    ra=rob.groupby(['label','case','tap','bound'],sort=False).agg(sample_hours=('common_command_exists','size'),common_command_hours=('common_command_exists','sum'),all_sources_individually_feasible_hours=('all_sources_individually_feasible','sum'),source_observation_gap_hours=('source_observation_gap','sum')).reset_index()
    files={'points.csv':pb}
    for name,t in [('corner_oracle.csv',corner),('fixed_tap_oracle.csv',rob),('corner_summary.csv',agg),('fixed_tap_summary.csv',ra),('dss_witnesses.csv',wd)]:files[name]=t.to_csv(index=False,lineterminator='\n').encode()
    rec=dict(stage='ER53G_DISCRETE_ACTIVE_POWER_ORACLE',pipeline=pipeline,source_commit=os.environ.get('ER53G_SOURCE_SHA'),parent_files_verified=8,parent_points=8460,selected_case_hours=235,points=len(q),new_AC=int(q.evidence.isin(['NEW','NEW_DSS','NONCONVERGED']).sum()),archive_reuse=int(q.evidence.isin(['ER53B','ER53F']).sum()),nonconverged_rows=int((q.converged==0).sum()),dss_witnesses=len(wd),dss_native_included_in_new_AC=True,new_LP=0,oracle_rows=len(corner),common_rows=len(rob),output_sha256={k:pub.sha(v) for k,v in files.items()})
    require(rec['points']==rec['new_AC']+rec['archive_reuse'],'evidence accounting')
    files['receipt.json']=pub.canonical(rec);out=ROOT/'remote-research'/'er53g';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53g-oracle',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53g-oracle',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53G_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact('er53g-oracle',prefix,result,pipeline)
    require(rec['nonconverged_rows']==0,'retained nonconvergence')
if __name__=='__main__':main()
