"""ER5.4b readback and matched nominal C1a/C1b topology consequences.
All original numerical states reused; no AC or optimization.
"""
import io,json,os
import numpy as np
import pandas as pd
from er54b_annual import ROOT,archive,near,readcsv,HYPOTHESES,TRUNKS,annual_energy,DEV,MODEL,KEYS
from er53f_combined import D,DH,KEYS as DK,IX,ident
from er53h_reclassification import flags
from case1.workflows import runner_signed_publication_v1 as pub
BASE='case1/studies/architecture_comparison/outputs/er54b_c1a_a1_annual/pipeline_3192988453/'
HASH={'PF98_L10':'b1f8cdd29e3389fb58cc897908371f9f6138fe7e8b998be53ee3df0b9ba29ede','PF95_L16':'ee29cc632f5b9a7e1c02c55a13cc1679803c0eb37ce96ff3a11d491aed8a85fb'}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def transition(a,b):
    return dict(a_adverse=int(a.sum()),b_adverse=int(b.sum()),rescued=int((a&~b).sum()),introduced=int((~a&b).sum()),persistent=int((a&b).sum()),both_pass=int((~a&~b).sum()))
def main():
    pipeline=pub.gate();e=annual_energy();e=e[e.reserve==.2];clock=e.timestamp.to_numpy(dtype=str);dm=e.demand_kw.to_numpy();cmd=e.inverter_p_kw.to_numpy();summary=[];matched=[];months=[];records=0
    month=pd.DatetimeIndex(pd.to_datetime(clock)).month.to_numpy()
    for label,sha in HASH.items():
        raw,r=archive(BASE+label+'/',sha,15);d,dr=archive(D+label+'/',DH[label],12);s=readcsv(raw['summary.csv'])
        require(r['retained_rows']==105120 and r['nonconverged']==0 and len(s)==12 and dr['converged']==157680,'parent scope')
        for h in HYPOTHESES:
            base=None
            for t in ('NONE',*TRUNKS):
                with np.load(io.BytesIO(raw[h+'_AAC'+t.replace('/','_')+'.npz']),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['metric_keys'],KEYS)
                    a=z['metrics'];f=z['compact_flags'];ev=z['evidence'];p=z['injection_kw'];records+=len(a);require(len(a)==8760,'annual length')
                    near(p,np.zeros(8760) if t=='NONE' else cmd);g=lambda k:a[:,KEYS.index(k)]
                    half=g('max_half_a')>5000/240+1e-8
                    pri=np.where(np.isfinite(g('primary_a')),g('primary_a')>5000/7621+1e-8,(f&1)!=0)
                    co=np.where(np.isfinite(g('max_conductor_excess_a')),g('max_conductor_excess_a')>1e-8,(f&2)!=0)
                    ex=g('primary_kw')<-1e-8;hh=(g('min_house_pu')<.90)|(g('max_house_pu')>1.10)
                    dev=(g('u1_current_a')>DEV[MODEL][1]+1e-8)|((p>1e-9)&((g('u1_ll_v')<=211.2)|(g('u1_ll_v')>=264)))
                    strict=(g('min_all_lv_pu')<.95)|(g('max_all_lv_pu')>1.05)|half|pri|co|ex|dev
                    if t!='NONE':strict|=(g('u1_ll_v')<228)|(g('u1_ll_v')>252)
                    eng=hh|half|pri|co|ex|dev
                    for name,v in [('strict_fail',strict),('reference_engineering_fail',eng),('house_reference_fail',hh),('device_fail',dev)]:np.testing.assert_array_equal(z[name],v)
                    near(g('primary_kw'),dm-p+g('loss_w')/1000);q=s[(s.hypothesis==h)&(s.trunk==t)];require(len(q)==1,'summary identity');q=q.iloc[0]
                    vals=dict(strict_adverse_hours=int(strict.sum()),engineering_adverse_hours=int(eng.sum()),house_reference_adverse_hours=int(hh.sum()),device_adverse_hours=int(dev.sum()),half_overload_hours=int(half.sum()),primary_overload_hours=int(pri.sum()),conductor_overload_hours=int(co.sum()),export_hours=int(ex.sum()),primary_import_kwh=float(g('primary_kw').sum()),loss_kwh=float(g('loss_w').sum()/1000),min_house_pu=float(g('min_house_pu').min()),max_all_lv_pu=float(g('max_all_lv_pu').max()),compact_rows=int((ev==1).sum()),idle_reused=int((ev==3).sum()),new_rows=int((ev==2).sum()))
                    for k,v in vals.items():near(q[k],v)
                    if t=='NONE':base=(strict.copy(),eng.copy(),a.copy(),ev.copy())
                    else:
                        require(base is not None,'base order');ix=ev==3;near(a[ix],base[2][ix]);require((p[ix]==0).all(),'idle reuse')
                    summary.append(dict(label=label,hypothesis=h,trunk=t,architecture='A1_GRID_ONLY' if t=='NONE' else 'C1A_DER_R20',**vals))
                    if t=='NONE':continue
                    for screen,old,new in [('STRICT',base[0],strict),('REFERENCE_ENGINEERING',base[1],eng)]:
                        matched.append(dict(label=label,hypothesis=h,trunk=t,comparison='A1_to_C1a',screen=screen,**transition(old,new),delta_import_kwh=float(g('primary_kw').sum()-base[2][:,KEYS.index('primary_kw')].sum()),delta_loss_kwh=float((g('loss_w')-base[2][:,KEYS.index('loss_w')]).sum()/1000)))
                    if t not in ('2','1/0'):continue
                    case=ident(h,t)
                    with np.load(io.BytesIO(d[case+'.npz']),allow_pickle=False) as zz:
                        np.testing.assert_array_equal(zz['timestamp'],clock);np.testing.assert_array_equal(zz['metric_keys'],DK);require(zz['converged'].all(),'D convergence')
                        ixr=int(np.flatnonzero(zz['reserves']==.2)[0]);da=zz['metrics'][ixr];dh=zz['house_voltage_v'][ixr];dp=zz['injection_kw'][ixr];near(dp,p)
                        dg=lambda k:da[:,IX[k]]
                        df=flags(dh.min(axis=1)/120,dh.max(axis=1)/120,dg('min_all_lv_pu'),dg('max_all_lv_pu'),dg('u1_ll_v'),dp,dg('u1_current_a'),da[:,3:5].max(axis=1),dg('primary_a'),dg('max_conductor_excess_a')>1e-8,dg('primary_kw')<-1e-8)
                        np.testing.assert_array_equal(df['strict_fail'],zz['flags'][ixr,:,2:].any(axis=1))
                        dloss=sum(dg(k) for k in ('coil_w','line_w','excitation_w'));near(dg('primary_kw'),dm-p+dloss/1000)
                    delta=float(dg('primary_kw').sum()-g('primary_kw').sum());near(delta,(dloss-g('loss_w')).sum()/1000)
                    for screen,old,new in [('STRICT',strict,df['strict_fail']),('REFERENCE_ENGINEERING',eng,df['reference_engineering_fail'])]:
                        matched.append(dict(label=label,hypothesis=h,trunk=t,comparison='C1a_to_C1b',screen=screen,**transition(old,new),delta_import_kwh=delta,delta_loss_kwh=delta,historical_incremental_savings_pv_usd=-delta*.29*(1-1.06**-25)/.06))
                        for m in range(1,13):
                            mi=month==m;months.append(dict(label=label,hypothesis=h,trunk=t,screen=screen,month=m,**transition(old[mi],new[mi]),delta_import_kwh=float((dg('primary_kw')[mi]-g('primary_kw')[mi]).sum())))
    require(records==210240 and len(summary)==24 and len(matched)==60 and len(months)==288,'scope')
    files={n:pd.DataFrame(t).to_csv(index=False,lineterminator='\n').encode() for n,t in [('annual_readback.csv',summary),('matched_transitions.csv',matched),('monthly_c1a_c1b.csv',months)]}
    receipt=dict(stage='ER54B_INDEPENDENT_MATCHED_READBACK',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),annual_records=records,matched_trajectories=12,matched_case_hours=12*8760,parent_files=58,new_AC=0,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(receipt);out=ROOT/'remote-research'/'er54b-readback';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='er54b-readback';prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER54B_READBACK_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':main()
