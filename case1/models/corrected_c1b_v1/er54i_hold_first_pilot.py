"""ER54i matched daylight and nighttime HOLD-first controller pilot."""
import argparse,io,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from case1.workflows import runner_signed_publication_v1 as pub
from er53f_combined import archive,readcsv,near,annual_energy,case_spec,load_sources,loads,solve,compare,metrics,COMMON,MODEL,DEV,RESERVES,LABELS,TRUNKS,HYPOTHESES,ident,classify
from er53h_reclassification import G,GH,flags
from er53c_chronology import caps,CAP,ETA,EB
from wp1_overnight import stat,CONT_KEYS
from course_release_search import choose,selftest
def check(ok,msg):
    if not ok:raise ValueError(msg)
def emit(tag,x):
    print(tag+' '+json.dumps(x,allow_nan=False),flush=True)
def publish(mode,tables,receipt):
    pid=pub.gate();out=pub.ROOT/'remote-research'/mode;out.mkdir(parents=True,exist_ok=False)
    files={n:t.to_csv(index=False,lineterminator='\n').encode() for n,t in tables.items()}
    for n,b in files.items():check(len(readcsv(b))==len(tables[n]),'serialized rows '+n)
    receipt.update(pipeline=pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(receipt)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination(mode,pid);data={prefix+n:b for n,b in files.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    emit('TRANSFER_RECEIPT',receipt);pub.publish_exact(mode,prefix,data,pid)
from hold_first_controller import decision,fixtures,device

def pilot():
    check(fixtures()==5,'HOLD-first fixtures')
    prior,pr=archive('case1/studies/architecture_comparison/outputs/er54e_release_pilot/pipeline_3196639145/','b7eba8ea2a0d4894681d07a318c4761870e2c21f5aef972324bc961529e1a636',5)
    old=readcsv(prior['decisions.csv']);points=readcsv(prior['new_points.csv']);check(len(old)==1764 and len(points)==810 and pr['nonconverged']==0,'transfer parent')
    second,sr=archive('case1/studies/architecture_comparison/outputs/er54f_engineering_release/pipeline_3196702851/','8c240e632653d44c42c495820297fb3e72e0096011612710dd6e6b9e6b7aea58',5)
    q=readcsv(second['new_points.csv']);check(len(q)==165 and sr['nonconverged']==0,'engineering parent');points=pd.concat([points,q],ignore_index=True)
    check(len(points)==975,'prior probes')
    check(selftest()==5,'course search fixtures')
    raw,r=archive(G,GH,7);g=readcsv(raw['points.csv']);check(len(g)==19566 and r['points']==19566 and (g.converged==1).all(),'oracle identity')
    key=['label','case','timestamp','source_pu','tap','injection_kw'];check(not g.duplicated(key).any(),'oracle uniqueness')
    energy=annual_energy();src=load_sources();rows=[];new=[];wit=[];reuse=0;fresh=0;nonconv=0
    pmax,chmax,dmax=caps(MODEL)
    for label in LABELS:
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(src,label,hyp,trunk)
                hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1)
                idx={stamp:t for t,stamp in enumerate(clock)}
                ec={r:energy[energy.reserve==r].set_index('timestamp') for r in RESERVES}
                for e in ec.values():np.testing.assert_array_equal(e.index,clock);near(e.demand_kw,gross)
                subset=g[(g.label==label)&(g.case==case)]
                witnessed=False
                for stamp,group in subset.groupby('timestamp',sort=False):
                    t=idx[stamp]
                    for spu,tap in ((1.,0),(.97,-1),(1.03,0)):
                        parent=group[(group.source_pu==spu)&(group.tap==tap)]
                        cache={float(x.injection_kw):({n:float(getattr(x,n)) for n in COMMON},'ARCHIVE') for x in parent.itertuples(index=False)}
                        for x in points[(points.label==label)&(points.case==case)&(points.timestamp==stamp)&(points.source_pu==spu)&(points.tap==tap)].itertuples(index=False):
                            p=float(x.injection_kw);check(p not in cache,'parent exact novel key');cache[p]=({n:float(getattr(x,n)) for n in COMMON},'PRIOR_RELEASE')
                        check(0. in cache,'zero parent')
                        def trial(p):
                            nonlocal reuse,fresh,nonconv,witnessed
                            p=float(p)
                            if p in cache:
                                reuse+=1;return cache[p][0]
                            fresh+=1;ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
                            evidence='NEW_NATIVE'
                            try:
                                if not witnessed:
                                    o,w=compare(5,m['edges'],ls,spu,tap)
                                    wit.append(dict(label=label,case=case,timestamp=stamp,source_pu=spu,tap=tap,injection_kw=p,**w));witnessed=True;evidence='NEW_DSS'
                                else:o=solve(5,m['edges'],ls,spu,tap)
                            except RuntimeError as err:
                                if str(err)!='NONCONVERGED' or not witnessed:raise
                                v=None;nonconv+=1;evidence='NONCONVERGED'
                            else:
                                vv=np.array([abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp]);ii=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                                full=metrics(vv,ii,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
                                v={n:float(full[n]) for n in COMMON}
                            cache[p]=(v,evidence)
                            new.append(dict(label=label,case=case,timestamp=stamp,source_pu=spu,tap=tap,injection_kw=p,evidence=evidence,converged=int(v is not None),**(v or {})))
                            return v
                        def safe(p):
                            v=trial(p);return v is not None and bool(classify(v,p)['pass_screen'])
                        def engineering(v,p):
                            if v is None:return False
                            return not bool(flags(v['min_house_pu'],v['max_house_pu'],v['min_all_lv_pu'],v['max_all_lv_pu'],v['u1_ll_v'],p,v['u1_current_a'],v['max_half_a'],v['primary_a'],v['conductor_overload']>0,v['primary_kw']<-1e-8)['reference_engineering_fail'])
                        for reserve in RESERVES:
                            ee=ec[reserve].loc[stamp];s=float(ee.soc_start_kwh);pv=float(ee.pv_available_dc_kw)
                            hold=float(ee.inverter_p_kw)
                            end,p,d,ch,dis,curt,reason,h,limit=decision(s,pv,float(gross[t]),reserve,trial)
                            near(h,hold);near(end,s+EB*ch-dis/EB);near(pv,d+ch+curt);near(p,ETA*(d+dis))
                            if reason==0:near(end,ee.soc_end_kwh);near(p,hold)
                            base=trial(0.);bv=trial(hold);v=trial(p)
                            rows.append(dict(label=label,case=case,timestamp=stamp,source_pu=spu,tap=tap,reserve=reserve,daylight=int(pv>1e-9),pv_kw=pv,soc_start=s,end_soc=end,hold_end_soc=float(ee.soc_end_kwh),gross_kw=float(gross[t]),limit_kw=limit,hold_kw=hold,selected_kw=p,reason=reason,direct_dc=d,charge_dc=ch,discharge_dc=dis,curtail_dc=curt,hold_curtail_dc=float(ee.curtail_dc_kw),grid_strict_pass=int(safe(0.)),hold_strict_pass=int(safe(hold)),selected_strict_pass=int(safe(p)),hold_engineering_pass=int(engineering(bv,hold)),selected_engineering_pass=int(engineering(v,p)),hold_device_pass=int(device(bv,hold)),selected_device_pass=int(device(v,p)),hold_import_kw=bv['primary_kw'],selected_import_kw=v['primary_kw']))
    df=pd.DataFrame(rows);check(len(df)==2115 and not df.duplicated(['label','case','timestamp','source_pu','tap','reserve']).any(),'pilot unique')
    df['strict_rescued']=((df.hold_strict_pass==0)&(df.selected_strict_pass==1)).astype(int)
    df['strict_introduced']=((df.hold_strict_pass==1)&(df.selected_strict_pass==0)).astype(int)
    df['engineering_rescued']=((df.hold_engineering_pass==0)&(df.selected_engineering_pass==1)).astype(int)
    df['engineering_introduced']=((df.hold_engineering_pass==1)&(df.selected_engineering_pass==0)).astype(int)
    df['soc_change_vs_hold']=df.end_soc-df.hold_end_soc
    df['import_change_kw']=df.selected_import_kw-df.hold_import_kw
    df['curtail_change_kw']=df.curtail_dc-df.hold_curtail_dc
    check(df.strict_introduced.sum()==df.engineering_introduced.sum()==0,'same SOC regressions')
    summary=df.groupby(['label','source_pu','tap','reserve','daylight'],sort=False).agg(case_hours=('reason','size'),unchanged_hold=('reason',lambda x:int((x==0).sum())),strict_rescued=('strict_rescued','sum'),engineering_rescued=('engineering_rescued','sum'),hold_strict_pass=('hold_strict_pass','sum'),selected_strict_pass=('selected_strict_pass','sum'),hold_engineering_pass=('hold_engineering_pass','sum'),selected_engineering_pass=('selected_engineering_pass','sum'),selected_device_pass=('selected_device_pass','sum'),unresolved=('reason',lambda x:int((x==4).sum())),mean_soc_change_vs_hold=('soc_change_vs_hold','mean'),mean_import_change_kw=('import_change_kw','mean'),mean_curtail_change_kw=('curtail_change_kw','mean')).reset_index()
    check(fresh==len(new),'solve accounting')
    nt=pd.DataFrame(new) if new else pd.DataFrame(columns=key+['evidence','converged'])
    wt=pd.DataFrame(wit) if wit else pd.DataFrame(columns=key)
    publish('er54i-hold-first',{'decisions.csv':df,'summary.csv':summary,'new_points.csv':nt,'witnesses.csv':wt},dict(stage='ER54I_HOLD_FIRST_PILOT',fixtures=10,oracle_rows=19566,prior_release_points=975,decisions=len(df),new_AC=fresh,dss_witnesses=len(wit),cache_queries=reuse,nonconverged=nonconv,new_LP=0,strict_introduced=int(df.strict_introduced.sum()),engineering_introduced=int(df.engineering_introduced.sum()),annual_policy_claim=False,actual_controller_claim=False))
    check(nonconv==0,'retained nonconvergence')
if __name__=='__main__':pilot()
