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
def history():
    allannual=[];allsumm=[];events=0;normal=0;checks=0;common=None
    for label,h in PINS.items():
        raw,r=archive(HIST+label+'/',h,8);source=r['weather_source'];reserve=r['reserve']
        check(label==source+'-R'+str(round(reserve*100)) and r['normal_hours']==78888 and r['outage_events']==314956,'historical identity')
        with np.load(io.BytesIO(raw['chronology.npz']),allow_pickle=False) as z:
            t=pd.DatetimeIndex(pd.to_datetime(z['timestamp']));dm=z['demand_kw'];pv=z['pv_kw'];a=z['rows']
            np.testing.assert_array_equal(z['columns'],['soc_start','soc_end','served_ac','direct_dc','charge_dc','discharge_dc','curtail_dc','grid_import'])
        np.testing.assert_array_equal(t.to_numpy(),pd.date_range('2014-01-01','2023-01-01',freq='h',inclusive='left').to_numpy())
        check(a.shape==(78888,8) and np.isfinite(a).all() and (a>=-1e-8).all(),'chronology finite')
        if common is None:common=dm.copy()
        else:near(dm,common)
        s,e,ac,d,ch,dis,curt,imp=a.T;pmax,cmax,dmax=caps(MODEL)
        near(s[1:],e[:-1]);near(e,s+EB*ch-dis/EB);near(pv,d+ch+curt);near(ac,ETA*(d+dis));near(dm,ac+imp)
        check((e>=CAP*reserve-1e-8).all() and (e<=CAP+1e-8).all() and (ch<=cmax+1e-8).all() and (dis<=dmax+1e-8).all() and (ac<=pmax+1e-8).all() and (ch*dis==0).all(),'normal bounds')
        ann=readcsv(raw['annual.csv']);old=readcsv(raw['outage_summary.csv']);check(len(ann)==9 and len(old)==40,'summary coverage')
        for q in ann.itertuples(index=False):
            m=t.year==q.year;ix=np.flatnonzero(m)
            near([q.hours,q.demand_kwh,q.pv_dc_kwh,q.grid_import_kwh,q.curtail_dc_kwh,q.self_sufficiency_pct,q.soc_start,q.soc_end,q.min_soc,q.battery_discharge_dc_kwh,q.battery_charge_dc_kwh],[m.sum(),dm[m].sum(),pv[m].sum(),imp[m].sum(),curt[m].sum(),100*ac[m].sum()/dm[m].sum(),s[ix[0]],e[ix[-1]],e[m].min(),dis[m].sum(),ch[m].sum()])
        for k in (24,72,168,336):
            n=len(t)+1-k
            with np.load(io.BytesIO(raw['events_'+str(k)+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(pd.to_datetime(z['timestamp']),t[:n]);near(z['initial_soc'],s[:n]);np.testing.assert_array_equal(z['columns'],CONT_KEYS);x=z['data']
            check(x.shape==(n,6) and np.isfinite(x).all(),'event shape')
            cs=np.r_[0.,np.cumsum(dm)];near(x[:,0],cs[k:]-cs[:-k],1e-5)
            check((x[:,1]>=-1e-8).all() and (x[:,1]<=x[:,0]+1e-8).all() and (x[:,2]>=0).all() and (x[:,2]<=k).all() and (x[:,4]<=x[:,2]).all() and (x[:,5]>=.2*CAP-1e-8).all() and (x[:,5]<=CAP+1e-8).all(),'event bounds')
            np.testing.assert_array_equal(x[:,3]<0,x[:,2]==0)
            for y in ('ALL',*range(2014,2023)):
                mask=np.ones(n,bool) if y=='ALL' else t[:n].year==y
                row=old[(old.duration_h==k)&(old.start_year.astype(str)==str(y))]
                check(len(row)==1,'summary key')
                for name,val in stat(x[mask],CONT_KEYS).items():
                    actual=float(row.iloc[0][name])
                    if np.isnan(val):check(np.isnan(actual),'missing statistic')
                    else:near(actual,val)
                    checks+=1
            events+=n
        normal+=len(t);allannual.append(ann);allsumm.append(old)
        emit('HISTORY_AUDIT_CASE',dict(label=label,normal=len(t),events=r['outage_events'],files=9))
    aa=pd.concat(allannual,ignore_index=True);oo=pd.concat(allsumm,ignore_index=True);trade=[]
    for src in ('NASA','NSRDB'):
        for r0,r1 in ((.2,.4),(.2,.6),(.4,.6)):
            delta=float(aa[(aa.source==src)&(aa.reserve==r1)].grid_import_kwh.mean()-aa[(aa.source==src)&(aa.reserve==r0)].grid_import_kwh.mean())
            for k in (24,72,168,336):
                def ens(r):return float(oo[(oo.source==src)&(oo.reserve==r)&(oo.duration_h==k)&(oo.start_year.astype(str)=='ALL')].mean_ens_kwh.iloc[0])
                benefit=ens(r0)-ens(r1)
                trade.append(dict(source=src,reserve_from=r0,reserve_to=r1,duration_h=k,annual_mean_energy_import_increment_kwh=delta,historical_energy_cost_increment_usd=.29*delta,mean_ens_avoided_kwh=benefit,break_even_event_rate_times_voll=.29*delta/benefit if benefit>0 else np.nan))
    check(normal==473328 and events==1889736 and len(aa)==54 and len(oo)==240,'audit totals')
    publish('wp1-history-audit',{'annual.csv':aa,'outage_summary.csv':oo,'reserve_tradeoff.csv':pd.DataFrame(trade)},dict(stage='WP1_HISTORICAL_INDEPENDENT_READBACK',files_verified=54,normal_hours=normal,event_rows=events,statistic_checks=checks,new_AC=0,new_LP=0,new_dispatch=0))
def pilot():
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
                            p,reason=choose(limit,safe)
                            base=trial(0.);bv=trial(hold);v=trial(p)
                            end=s-p/ETA/EB
                            check(end>=.2*CAP-1e-8 and p<=limit+1e-8 and (p<=1e-10 or safe(p)),'release physical bound')
                            if reason==4:check(not safe(0.) and safe(p),'release reason')
                            rows.append(dict(label=label,case=case,timestamp=stamp,source_pu=spu,tap=tap,reserve=reserve,soc_start=s,release_end_soc=end,hold_end_soc=float(ee.soc_end_kwh),gross_kw=float(gross[t]),limit_kw=limit,hold_kw=hold,release_kw=p,reason=reason,grid_strict_pass=int(safe(0.)),hold_strict_pass=int(safe(hold)),release_strict_pass=int(safe(p)),grid_engineering_pass=int(engineering(base,0.)),hold_engineering_pass=int(engineering(bv,hold)),release_engineering_pass=int(engineering(v,p))))
    df=pd.DataFrame(rows);check(len(df)>0 and not df.duplicated(['label','case','timestamp','source_pu','tap','reserve']).any(),'pilot unique')
    df['rescued_vs_hold']=((df.hold_strict_pass==0)&(df.release_strict_pass==1)).astype(int)
    df['introduced_vs_hold']=((df.hold_strict_pass==1)&(df.release_strict_pass==0)).astype(int)
    df['soc_change_vs_hold']=df.release_end_soc-df.hold_end_soc
    summary=df.groupby(['label','source_pu','tap','reserve'],sort=False).agg(case_hours=('reason','size'),supported=('reason',lambda x:int((x==4).sum())),grid_strict_pass=('grid_strict_pass','sum'),hold_strict_pass=('hold_strict_pass','sum'),release_strict_pass=('release_strict_pass','sum'),hold_engineering_pass=('hold_engineering_pass','sum'),release_engineering_pass=('release_engineering_pass','sum'),rescued_vs_hold=('rescued_vs_hold','sum'),introduced_vs_hold=('introduced_vs_hold','sum'),mean_soc_change_vs_hold=('soc_change_vs_hold','mean')).reset_index()
    check(fresh==len(new),'solve accounting')
    # Nonempty typed tables even if no novel probes/witnesses were needed.
    nt=pd.DataFrame(new) if new else pd.DataFrame(columns=key+['evidence','converged'])
    wt=pd.DataFrame(wit) if wit else pd.DataFrame(columns=key)
    publish('er54e-release-pilot',{'decisions.csv':df,'summary.csv':summary,'new_points.csv':nt,'witnesses.csv':wt},dict(stage='ER54E_COURSE_RELEASE_TRANSFER_PILOT',course_commit='9883ac5fb7dc250a0f83a38166b56707dac1ee6f',course_source='course_project/models/corrected_v1/fa54c.py',fixtures=5,oracle_rows=19566,decisions=len(df),new_AC=fresh,dss_witnesses=len(wit),cache_queries=reuse,nonconverged=nonconv,new_LP=0,annual_policy_claim=False,actual_controller_claim=False))
    check(nonconv==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['history','pilot']);x=a.parse_args();history() if x.mode=='history' else pilot()
