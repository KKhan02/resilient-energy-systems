"""Independent historical archive readback and course night RELEASE transfer pilot."""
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
HIST='case1/studies/architecture_comparison/outputs/wp1_historical_outages/pipeline_3196439127/'
PINS={'NASA-R20':'c6c701dddc306201b35af16a8a95e472aae7abad189c3a819f4814afa044cbb1','NASA-R40':'a5585444c894cf8e0e8f0d04434e379518f383b0ea187a5f1eb61485b71c60f3','NASA-R60':'edfd311ef4109dac0794e4ea09794e334720b0eb434eb0acdfd540f5c89aa8a7','NSRDB-R20':'54a9e4bf4215d5bea15cb0ffcced64f9469406b25217fcc392f7bcdd9e6daf8f','NSRDB-R40':'2db10401487bdd811f43ddb11e330e73926b4e469c9f03694305a44e8fe3aa93','NSRDB-R60':'91c29f0bc5f7aaef82f08c467bb6bb0f558786761319fbd82d75b558f71ed084'}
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
def pilot():
    prior,pr=archive('case1/studies/architecture_comparison/outputs/er54e_release_pilot/pipeline_3196639145/','b7eba8ea2a0d4894681d07a318c4761870e2c21f5aef972324bc961529e1a636',5)
    old=readcsv(prior['decisions.csv']);points=readcsv(prior['new_points.csv']);check(len(old)==1764 and len(points)==810 and pr['nonconverged']==0,'transfer parent')
    original=old.set_index(['label','case','timestamp','source_pu','tap','reserve'])
    check(original.index.is_unique,'parent keys')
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
                    if float(ec[.2].loc[stamp,'pv_available_dc_kw'])>1e-9:continue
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
                            ee=ec[reserve].loc[stamp];s=float(ee.soc_start_kwh);hold=float(ee.inverter_p_kw)
                            limit=min(float(gross[t]),pmax,ETA*dmax,ETA*EB*max(0,s-.2*CAP))
                            previous=original.loc[(label,case,stamp,spu,tap,reserve)]
                            strict=float(previous.release_kw)
                            near(previous.soc_start,s);near(previous.hold_kw,hold);near(previous.limit_kw,limit)
                            base=trial(0.);bv=trial(hold);sv=trial(strict)
                            check(bool(previous.release_strict_pass)==safe(strict) and bool(previous.hold_engineering_pass)==engineering(bv,hold),'prior decision parity')
                            # Keep original strict choice when engineering-safe. Otherwise seek a tested engineering pass.
                            if engineering(sv,strict):p,reason=strict,10
                            else:
                                candidate,why=choose(limit,lambda x:engineering(trial(x),x))
                                if engineering(trial(candidate),candidate):p,reason=candidate,20+why
                                elif engineering(bv,hold):p,reason=hold,30
                                else:p,reason=0.,40
                            base=trial(0.);bv=trial(hold);v=trial(p)
                            end=s-p/ETA/EB
                            check(end>=.2*CAP-1e-8 and p<=limit+1e-8 and (p<=1e-10 or engineering(v,p)),'release physical bound')
                            check(not engineering(bv,hold) or engineering(v,p),'no introduced engineering failure relative to HOLD')
                            rows.append(dict(label=label,case=case,timestamp=stamp,source_pu=spu,tap=tap,reserve=reserve,soc_start=s,release_end_soc=end,hold_end_soc=float(ee.soc_end_kwh),gross_kw=float(gross[t]),limit_kw=limit,hold_kw=hold,release_kw=p,reason=reason,prior_release_kw=strict,prior_release_strict_pass=int(safe(strict)),prior_release_engineering_pass=int(engineering(sv,strict)),grid_strict_pass=int(safe(0.)),hold_strict_pass=int(safe(hold)),release_strict_pass=int(safe(p)),grid_engineering_pass=int(engineering(base,0.)),hold_engineering_pass=int(engineering(bv,hold)),release_engineering_pass=int(engineering(v,p))))
    df=pd.DataFrame(rows);check(len(df)==1764 and not df.duplicated(['label','case','timestamp','source_pu','tap','reserve']).any(),'pilot unique')
    df['rescued_vs_hold']=((df.hold_strict_pass==0)&(df.release_strict_pass==1)).astype(int)
    df['introduced_vs_hold']=((df.hold_strict_pass==1)&(df.release_strict_pass==0)).astype(int)
    df['soc_change_vs_hold']=df.release_end_soc-df.hold_end_soc
    summary=df.groupby(['label','source_pu','tap','reserve'],sort=False).agg(case_hours=('reason','size'),supported=('release_kw',lambda x:int((x>1e-10).sum())),prior_release_strict_pass=('prior_release_strict_pass','sum'),prior_release_engineering_pass=('prior_release_engineering_pass','sum'),grid_strict_pass=('grid_strict_pass','sum'),hold_strict_pass=('hold_strict_pass','sum'),release_strict_pass=('release_strict_pass','sum'),hold_engineering_pass=('hold_engineering_pass','sum'),release_engineering_pass=('release_engineering_pass','sum'),rescued_vs_hold=('rescued_vs_hold','sum'),introduced_vs_hold=('introduced_vs_hold','sum'),mean_soc_change_vs_hold=('soc_change_vs_hold','mean')).reset_index()
    check(fresh==len(new),'solve accounting')
    # Nonempty typed tables even if no novel probes/witnesses were needed.
    nt=pd.DataFrame(new) if new else pd.DataFrame(columns=key+['evidence','converged'])
    wt=pd.DataFrame(wit) if wit else pd.DataFrame(columns=key)
    publish('er54f-engineering-release',{'decisions.csv':df,'summary.csv':summary,'new_points.csv':nt,'witnesses.csv':wt},dict(stage='ER54F_ENGINEERING_PRIORITY_RELEASE_PILOT',course_commit='9883ac5fb7dc250a0f83a38166b56707dac1ee6f',course_source='course_project/models/corrected_v1/fa54c.py',fixtures=5,oracle_rows=19566,prior_release_points=810,prior_decisions=1764,decisions=len(df),new_AC=fresh,dss_witnesses=len(wit),cache_queries=reuse,nonconverged=nonconv,new_LP=0,annual_policy_claim=False,actual_controller_claim=False))
    check(nonconv==0,'retained nonconvergence')

if __name__=='__main__':pilot()
