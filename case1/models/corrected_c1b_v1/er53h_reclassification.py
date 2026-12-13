"""ER5.3h: no-solve reclassification of original signed corrected C1b states.
Household reference voltage is not regulatory certification. No device action inferred.
"""
import io,json,os
import numpy as np
import pandas as pd
from er53g_active_power_oracle import audit_parent,summary_rows,F,FH
from er53f_combined import (ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,load_sources,case_spec,near,readcsv,archive,DEV,RESERVES,MODEL,D,DH,E,EH,BASE,MANIFESTS,KEYS,IX,TK,TI,TAPS,FLAG_KEYS,TF,MODES,SOURCES,TAPSET,baseline,read_tap)
from case1.workflows import runner_signed_publication_v1 as pub
G='case1/studies/architecture_comparison/outputs/er53g_active_power_oracle/pipeline_3192803592/'
GH='2545f3d0900c3186f160aa29ea8b81040c3e883c77574b049b45d5a4c34e5d4c'
def require(ok,msg):
    if not ok:raise ValueError(msg)
def flags(hlo,hhi,alo,ahi,u1,p,current,half,primary,conductor,export):
    hlo,hhi,alo,ahi,u1,p,current,half,primary,conductor,export=np.broadcast_arrays(hlo,hhi,alo,ahi,u1,p,current,half,primary,conductor,export)
    require(np.isfinite(np.stack([hlo,hhi,alo,ahi,u1,p,current,half,primary])).all(),'finite')
    require((alo<=hlo+1e-12).all() and (ahi>=hhi-1e-12).all() and (alo<=u1/240+1e-12).all() and (ahi>=u1/240-1e-12).all(),'terminal coverage')
    hhlo=hlo<.95;hhhi=hhi>1.05;ulo=u1<228;uhi=u1>252
    al=alo<.95;ah=ahi>1.05
    # Exact union, lower/upper bounds for all other terminal quantities (including U1 L-N).
    # If only the all-terminal aggregate is high, some OTHER terminal must be high.
    # Coincident high household/U1 values cannot tell whether an OTHER terminal was high.
    reflo=hlo<.90;refhi=hhi>1.10
    win=(u1<=211.2)|(u1>=264)
    active=p>1e-9;dev=(active&win)|(current>DEV[MODEL][1]+1e-8)
    thermal=(half>5000/240+1e-8)|(primary>5000/7621+1e-8)|conductor.astype(bool)
    strict=al|ah|ulo|uhi|thermal|dev|export.astype(bool)
    ref=reflo|refhi|thermal|dev|export.astype(bool)
    return dict(house_low_95=hhlo,house_high_105=hhhi,u1_low_95=ulo,u1_high_105=uhi,all_low_95=al,all_high_105=ah,other_low_lower=al&~hhlo&~ulo,other_low_upper=al,other_high_lower=ah&~hhhi&~uhi,other_high_upper=ah,house_low_90=reflo,house_high_110=refhi,house_reference_fail=reflo|refhi,all_low_90=alo<.90,all_high_110=ahi>1.10,u1_outside_window=win,active_window_fail=active&win,device_fail=dev,thermal_fail=thermal,export_fail=export.astype(bool),strict_fail=strict,reference_engineering_fail=ref,reference_pass_strict_fail=~ref&strict)
def totals(f):return {k+'_hours':int(np.sum(v)) for k,v in f.items()}
def annual():
    source=load_sources();rows=[];flow=[];house=[]
    for label in LABELS:
        gr,grec=archive(BASE+label+'/',MANIFESTS[label],11);dr,drec=archive(D+label+'/',DH[label],12);er,erec=archive(E+label+'/',EH[label],13)
        require(grec['converged']==52560 and drec['converged']==157680 and erec['tap_case_hours']==105120,'annual receipt')
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
                gross=kw.sum(axis=1);ba,h0,bad0=baseline(gr,case,kw,clock,ix,vp,ip)
                def dflags(a,h,p):
                    g=lambda k:a[:,IX[k]]
                    return flags(h.min(axis=1)/120,h.max(axis=1)/120,g('min_all_lv_pu'),g('max_all_lv_pu'),g('u1_ll_v'),p,g('u1_current_a'),a[:,3:5].max(axis=1),g('primary_a'),g('max_conductor_excess_a')>1e-8,g('primary_kw')<-1e-8)
                def add(mode,tap,f,h,lo,hi,u1):
                    rows.append(dict(label=label,case=case,mode=mode,tap=tap,rows=8760,**totals(f),min_house_pu=float(lo.min()),max_house_pu=float(hi.max()),max_u1_v=float(u1.max()),known_house_terminal_rows=int(np.isfinite(h).all(axis=1).sum())))
                    for j,name in enumerate(HOUSES):
                        v=h[:,j]/120;ok=np.isfinite(v)
                        house.append(dict(label=label,case=case,mode=mode,tap=tap,house=name,leg=int(leg[j])+1,known_hours=int(ok.sum()),unknown_hours=int((~ok).sum()),low_95_known=int((v[ok]<.95).sum()),high_105_known=int((v[ok]>1.05).sum()),low_90_known=int((v[ok]<.90).sum()),high_110_known=int((v[ok]>1.10).sum())))
                f=dflags(ba,h0,np.zeros(8760));np.testing.assert_array_equal(f['strict_fail'],bad0)
                add('GRID_ONLY',0,f,h0,h0.min(axis=1)/120,h0.max(axis=1)/120,ba[:,IX['u1_ll_v']])
                # Grid-only archive has complete voltage vectors: exact other-terminal counts.
                with np.load(io.BytesIO(gr[case+'.npz']),allow_pickle=False) as z:
                    v=z['voltage_v']/z['voltage_base'];hi,_,ui,*_=ix
                other=[j for j in range(v.shape[1]) if j not in set(hi)|{ui}]
                require(len(other)>0,'other terminal coverage')
                for side,exact in [('low',(v[:,other]<.95).any(axis=1)),('high',(v[:,other]>1.05).any(axis=1))]:
                    require((~f['other_'+side+'_lower']|exact).all() and (~exact|f['other_'+side+'_upper']).all(),'other bounds')
                    rows[-1]['other_'+side+'_lower_hours']=rows[-1]['other_'+side+'_upper_hours']=int(exact.sum())
                with np.load(io.BytesIO(dr[case+'.npz']),allow_pickle=False) as z:
                    for n,val in [('timestamp',clock),('metric_keys',KEYS),('flag_keys',FLAG_KEYS),('house_ids',HOUSES),('house_leg',leg),('reserves',RESERVES)]:np.testing.assert_array_equal(z[n],val)
                    da=z['metrics'];dh=z['house_voltage_v'];dp=z['injection_kw'];df=z['flags'];ev=z['evidence'];require(z['converged'].all(),'DER convergence')
                for k,r in enumerate(RESERVES):
                    a=da[k];h=dh[k];p=dp[k];f=dflags(a,h,p)
                    np.testing.assert_array_equal(f['strict_fail'],df[k,:,2:].any(axis=1))
                    add('DER_R'+str(round(r*100)),0,f,h,h.min(axis=1)/120,h.max(axis=1)/120,a[:,IX['u1_ll_v']])
                    g=lambda key:a[:,IX[key]]
                    known=np.isfinite(g('secondary_l1_kw'))&np.isfinite(g('secondary_l2_kw'))
                    np.testing.assert_array_equal(known,ev[k]!=1)
                    near((g('secondary_l1_kw')+g('secondary_l2_kw'))[known],(gross-p+g('line_w')/1000)[known])
                    rev1=g('secondary_l1_kw')<-1e-8;rev2=g('secondary_l2_kw')<-1e-8
                    for typ,mask in [('ALL_HIGH',f['all_high_105']),('HOUSE_HIGH',f['house_high_105']),('U1_HIGH',f['u1_high_105']),('OTHER_CERTAIN_HIGH',f['other_high_lower'])]:
                        flow.append(dict(label=label,case=case,reserve=r,category=typ,hours=int(mask.sum()),known_signed_hours=int((mask&known).sum()),unknown_signed_hours=int((mask&~known).sum()),reverse_l1=int((mask&known&rev1).sum()),reverse_l2=int((mask&known&rev2).sum()),either_reverse=int((mask&known&(rev1|rev2)).sum()),both_reverse=int((mask&known&rev1&rev2).sum()),no_reverse=int((mask&known&~rev1&~rev2).sum()),grid_import_positive=int((mask&(g('primary_kw')>1e-8)).sum())))
                ta,tev,tf=read_tap(er,case,clock,leg,gross)
                with np.load(io.BytesIO(er[case+'.npz']),allow_pickle=False) as z:th=z['house_voltage_v']
                for k,tap in enumerate(TAPS):
                    a=ta[k];g=lambda key:a[:,TI[key]]
                    f=flags(g('min_house_pu'),g('max_house_pu'),g('min_all_lv_pu'),g('max_all_lv_pu'),g('u1_ll_v'),0.,g('u1_current_a'),g('max_half_a'),g('primary_a'),g('conductor_overload'),g('primary_kw')<-1e-8)
                    np.testing.assert_array_equal(f['strict_fail'],tf[k,:,2:].any(axis=1))
                    add('TAP_ONLY',tap,f,th[k],g('min_house_pu'),g('max_house_pu'),g('u1_ll_v'))
    require(len(rows)==72 and sum(x['rows'] for x in rows)==630720 and len(flow)==144 and len(house)==576,'annual scope')
    return pd.DataFrame(rows),pd.DataFrame(flow),pd.DataFrame(house)
def stress_flags(df):
    return flags(df.min_house_pu,df.max_house_pu,df.min_all_lv_pu,df.max_all_lv_pu,df.u1_ll_v,df.injection_kw,df.u1_current_a,df.max_half_a,df.primary_a,df.conductor_overload,df.primary_kw<-1e-8)
def main():
    pipeline=pub.gate();a,flow,house=annual();f,hd=audit_parent();gr,rec=archive(G,GH,7);g=readcsv(gr['points.csv'])
    key=['label','case','timestamp','source_pu','tap','injection_kw']
    require(len(g)==rec['points']==19566 and rec['nonconverged_rows']==0 and (g.converged==1).all() and not g.duplicated(key).any(),'oracle coverage')
    p=f.merge(g[key+['pass_screen']],on=key,validate='many_to_one',suffixes=('_f','_g'));require(len(p)==8460,'fixed command coverage');np.testing.assert_array_equal(p.pass_screen_f,p.pass_screen_g)
    ff=stress_flags(f);gf=stress_flags(g)
    np.testing.assert_array_equal(~ff['strict_fail'],f.pass_screen.astype(bool));np.testing.assert_array_equal(~gf['strict_fail'],g.pass_screen.astype(bool))
    cmds={}
    for k,x in f.groupby(['label','case','timestamp']):
        y=x[(x.source_pu==1)&(x.tap==0)].set_index('mode');cmds[k]=tuple(float(y.loc['DER_R'+str(round(r*100)),'injection_kw']) for r in RESERVES)
    require(len(cmds)==235,'command identities')
    # Reconstruct existing oracle exactly before introducing alternate classifications.
    c0,r0=summary_rows(g,cmds);co=readcsv(gr['corner_oracle.csv']);ro=readcsv(gr['fixed_tap_oracle.csv'])
    for new,old in [(c0,co),(r0,ro)]:
        require(list(new.columns)==list(old.columns) and len(new)==len(old),'oracle table scope')
        for n in new.columns:
            if pd.api.types.is_numeric_dtype(new[n]):np.testing.assert_allclose(new[n],old[n],rtol=0,atol=1e-8,equal_nan=True)
            else:np.testing.assert_array_equal(new[n],old[n])
    fs=pd.concat([f[['label','case','timestamp','source_pu','tap','mode','injection_kw']],pd.DataFrame({k:np.asarray(v,dtype=int) for k,v in ff.items()})],axis=1)
    gs=pd.concat([g[key],pd.DataFrame({k:np.asarray(v,dtype=int) for k,v in gf.items()})],axis=1)
    # Summaries distinguish household-only reference from engineering reference including thermal/device/export.
    frames=[]
    for name,flag in [('HOUSE_REFERENCE','house_reference_fail'),('REFERENCE_ENGINEERING','reference_engineering_fail'),('STRICT','strict_fail')]:
        x=f.copy();x['pass_screen']=(~ff[flag]).astype(int)
        y=x.groupby(['label','case','tap','mode','timestamp']).pass_screen.sum().reset_index()
        z=y.groupby(['label','case','tap','mode']).pass_screen.agg(sample_hours='size',all_three_sources_pass_hours=lambda s:int((s==3).sum()),total_passing_source_hours='sum').reset_index();z.insert(0,'classification',name);frames.append(z)
    robust=pd.concat(frames,ignore_index=True)
    cr=[];rr=[]
    for name,flag in [('HOUSE_REFERENCE','house_reference_fail'),('REFERENCE_ENGINEERING','reference_engineering_fail')]:
        x=g.copy();x['pass_screen']=(~gf[flag]).astype(int)
        c,r=summary_rows(x,cmds);c.insert(0,'classification',name);r.insert(0,'classification',name);cr.append(c);rr.append(r)
    require(len(robust)==432 and sum(len(x) for x in cr)==16920 and sum(len(x) for x in rr)==5640,'classification cardinality')
    files={n:t.to_csv(index=False,lineterminator='\n').encode() for n,t in [('annual_summary.csv',a),('house_terminal_summary.csv',house),('high_voltage_leg_flow.csv',flow),('fixed_stress_flags.csv',fs),('oracle_stress_flags.csv',gs),('fixed_tap_reference.csv',robust),('corner_oracle_reference.csv',pd.concat(cr,ignore_index=True)),('fixed_tap_oracle_reference.csv',pd.concat(rr,ignore_index=True))]}
    for n,b in files.items():require(len(readcsv(b))>0,'serialized readback '+n)
    rec2=dict(stage='ER53H_NO_SOLVE_RECLASSIFICATION',pipeline=pipeline,source_commit=os.environ.get('ER53H_SOURCE_SHA'),annual_records=630720,annual_trajectories=72,fixed_stress_rows=8460,oracle_stress_rows=19566,signed_files_verified=94,new_AC=0,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec2);out=ROOT/'remote-research'/'er53h';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53h-reclass',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53h-reclass',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53H_RECEIPT '+json.dumps(rec2,allow_nan=False),flush=True);pub.publish_exact('er53h-reclass',prefix,result,pipeline)
if __name__=='__main__':main()
