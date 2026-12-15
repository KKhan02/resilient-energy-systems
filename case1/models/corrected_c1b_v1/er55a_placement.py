"""ER55a matched-placement electrical pilot using exact parallel energy fixtures.
Conditional separate banks, no physical parallel inverter capability, islanding or investment claim.
"""
import argparse,io,json
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er54d_studyb_annual import BASE,HASH,HYP,KEYS,FLAGS,archive,near,readcsv,load_sources,aac,table,spec,solve,compare
from er54d_readback import PINS as BPINS
from er54k_pins import PARENT as PREVIOUS,BPINS as HPINS
from er53c_chronology import HIST_CH,HIST_DIS,ETA,EB
from er53a_screen import signed
from wp1_overnight import npz
ENERGY='case1/studies/architecture_comparison/outputs/er55a_parallel_energy_2026-12-15/'
F_SHA='0575c1470a663eb44f1270174e6a6eca78483fe23b9f24f4a55d992544280993'
S_SHA='50dbe4093cbff2f0c868b6bb6e9ef6d57b1a28c01fc96d344e67bc94f8b01b19'
PV='case1/studies/architecture_comparison/outputs/er53a_candidate_screen/pipeline_3191844541/'
PV_SHA='b60e5dc8b421a5ba9d63e2018a96ed57d8056397540e469e15ac9aa18a17f3da'
GROUPS=(('H02','H03','H04','H24','H25','H26'),('H01','H27','H28','H29','H34','H35'))
PLACES={'CENTRAL_TWO_BANKS':('sec','sec'),'CLUSTER_H04_H28':('H04','H28'),'HYBRID_H04':('H04','sec'),'HYBRID_H28':('sec','H28')}
P_MAX=33.4*.88*240/1000
def verify_fixture():
    f=readcsv(signed(ENERGY+'fixtures.csv',F_SHA));s=readcsv(signed(ENERGY+'summary.csv',S_SHA))
    check(len(s)==12 and len(f)==708 and f.hour.nunique()==59 and not f.duplicated(['hour','hardware','policy','reserve']).any(),'energy fixture scope')
    check((f.groupby('hour').size()==12).all(),'hour population')
    raw,rec=archive(PV,PV_SHA,4);q=readcsv(raw['pv_candidate_hourly.csv']);q=q[q.model=='SUN-8K-SG05LP2-US-SM2'].reset_index(drop=True)
    check(len(q)==8760 and (q[['absolute_limit_flag','no_tracking_window','operating_limited','dc_power_limited','nameplate_exceeds_published_input']]==0).all().all(),'unrestricted MPP')
    near(q.unconstrained_mpp_kw,q.tracker_upper_dc_kw);near(q.post_loss_proxy_kw,.8*q.tracker_upper_dc_kw)
    for x in f.itertuples(index=False):
        panels,modules=(18,4) if x.hardware=='P18_B4' else (27,5)
        check(x.hardware in ('P18_B4','P27_B5') and x.policy in ('EQUAL_SHARED','GROUP_LOCAL') and x.reserve in (.2,.4,.6),'fixture enum')
        near(x.per_bank_pv_dc_kw,float(q.loc[x.hour,'post_loss_proxy_kw'])*panels/27);check(x.timestamp==q.loc[x.hour,'timestamp'],'PV clock')
        cap=5.12*modules;bc=min(190,50*modules)*44.8/1000
        for d,start,end,p in [(x.group_a_kw,x.soc_a_start,x.soc_a_end,x.p_a_kw),(x.group_b_kw,x.soc_b_start,x.soc_b_end,x.p_b_kw)]:
            if x.policy=='EQUAL_SHARED':d=x.gross_kw/2
            sol=x.per_bank_pv_dc_kw;target=min(d,P_MAX);direct=min(sol,target/ETA)
            dis=min(max(0,target/ETA-direct),min(bc,HIST_DIS),max(0,start-cap*x.reserve)*EB)
            ch=min(max(0,sol-direct),min(bc,HIST_CH),max(0,cap-start)/EB)
            near(end,start+EB*ch-dis/EB);near(p,ETA*(direct+dis))
            check(cap*x.reserve-1e-8<=start<=cap+1e-8 and cap*x.reserve-1e-8<=end<=cap+1e-8 and ch*dis==0,'bank bounds')
        near(x.gross_kw,x.group_a_kw+x.group_b_kw);check(x.p_a_kw+x.p_b_kw<=x.gross_kw+1e-8,'gross injection cap')
    return f[(f.hardware=='P18_B4')&(f.reserve==.2)].copy()
def classify(a,co):
    house=a[0]<.90 or a[1]>1.10;half=a[4]>10000/240+1e-8;pri=a[5]>10000/7621+1e-8;ex=a[6]<-1e-8
    eng=house or half or pri or co or ex
    return bool(eng or a[2]<.95 or a[3]>1.05),bool(eng)
def main(label):
    out=Output('er55a-placement-'+label);f=verify_fixture();check(len(f)==118,'primary R20 fixture population')
    raw,rec=archive(BASE,HASH,5);check(rec['converged_witnesses']==148,'geometry qualification')
    geom=json.loads(raw['geometry.json']);hraw,hrec=archive(PREVIOUS+'overnight-b-N12-'+label+'/',HPINS['N12-'+label],12);hg=json.loads(hraw['geometry.json'])
    check(hrec['nonconverged']==0 and hrec['annual_trajectories']==6,'H3 parent')
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    profiles=load_sources()[-1];clock=profiles.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
    expect={(x['hypothesis'],x['house']):(0 if x['leg']=='L1' else 1,int(x['profile_index'])) for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A0'}
    old={}
    for top in ('STAR','MST'):
        k='N12-'+label+'-'+top
        if k in BPINS:
            a,r=archive('case1/studies/architecture_comparison/outputs/er54d_studyb_annual/pipeline_3195104995/'+k+'/',BPINS[k],9)
            check(r['nonconverged']==0 and r['retained_rows']==52560,'grid parent');old[top]=a
    rows=[];witness=[];counts=dict(new_AC=0,nonconverged=0,cache_hits=0,grid_archive_hits=0,grid_archive_missing=0)
    z0=aac('1/0')
    for hyp in HYP:
        base={top:next(g for g in geom if (g['site'],g['label'],g['hypothesis'],g['topology'])==('B_G0329_S1',label,hyp,top)) for top in ('STAR','MST')}
        h3=next(g for g in hg if g['hypothesis']==hyp and g['reconnections']==3);check(h3['terminals']==base['STAR']['terminals']==base['MST']['terminals'],'H3 frozen terminals')
        base['H3']=dict(h3,members=base['STAR']['members'],route_length_m=h3['route_m'])
        for top,g in base.items():
            hs=g['members'];terms=g['terminals'];check(set(hs)==set(GROUPS[0]+GROUPS[1]) and all(tuple(terms[h][1:])==expect[hyp,h] for h in hs),'exact roster/legs')
            kw=profiles[[terms[h][2] for h in hs]].to_numpy(float);near(kw.sum(axis=0),1898.)
            dm=kw.sum(axis=1);ga=kw[:,[hs.index(h) for h in GROUPS[0]]].sum(axis=1);gb=kw[:,[hs.index(h) for h in GROUPS[1]]].sum(axis=1)
            for x in f.itertuples(index=False):
                check(x.timestamp==clock[x.hour],'demand clock');near([x.gross_kw,x.group_a_kw,x.group_b_kw],[dm[x.hour],ga[x.hour],gb[x.hour]])
            edges=[(e['parent'],e['child'],tuple(e['conductors']),z0*e['length_m']/1000,float(e['cap_a'])) for e in g['edges']]
            check(all(e['conductors']==[0,1,2] and e['cap_a']==75 for e in g['edges']),'qualified triplex');near(sum(e['length_m'] for e in g['edges']),g['route_length_m'])
            vp,ip=spec(dict(edges=edges,terms=terms,pf=pf,route=route));vk=np.array([x[3] for x in vp]);vb=np.array([x[4] for x in vp]);ik=np.array([x[2] for x in ip]);lim=np.array([x[3] for x in ip])
            hi=[list(vk).index(terms[h][0]+':L'+str(terms[h][1]+1)+'N') for h in hs];vi={v:list(vk).index(v+':L1L2') for v in ('sec','H04','H28')}
            prev=None
            if top=='H3' or top in old:
                rr=hraw[hyp+'_H3.npz'] if top=='H3' else old[top][hyp+'_T10.npz']
                with np.load(io.BytesIO(rr),allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['house_ids'],hs);np.testing.assert_array_equal(z['metric_keys'],KEYS);np.testing.assert_array_equal(z['flag_keys'],FLAGS);near(z['house_demand_kw'],kw)
                    prev=(z['metrics'],z['flags'],z['voltage_v'],z['evidence'])
                check((prev[3]!=3).all(),'grid-only parent convergence')
            cache={};fresh=[];fresh_v=[];fresh_i=[];seen=set();qf=np.tan(np.arccos(pf))
            for x in f.itertuples(index=False):
                t=int(x.hour);pa,pb=float(x.p_a_kw),float(x.p_b_kw)
                for placement,(na,nb) in PLACES.items():
                    injections={}
                    for n,p in ((na,pa),(nb,pb)):
                        if p>0:injections[n]=injections.get(n,0.)+p
                    key=(t,tuple(sorted(injections.items())))
                    evidence='';a=None;v=None;grid_sf=None;grid_ef=None
                    if prev is not None:
                        grid_sf,grid_ef=map(int,prev[1][t,:2])
                    if not injections:
                        if prev is None:counts['grid_archive_missing']+=1;evidence='GRID_ARCHIVE_MISSING'
                        else:
                            counts['grid_archive_hits']+=1;a=prev[0][t];v=prev[2][t];evidence='GRID_ARCHIVE_FULL' if np.isfinite(v).all() else 'GRID_ARCHIVE_COMPACT'
                    elif key in cache:
                        counts['cache_hits']+=1;a,v,evidence0=cache[key];evidence='CACHE_'+evidence0
                    else:
                        ls=[(terms[h][0],terms[h][1],2,complex(1000*float(y),1000*float(y)*qf)) for h,y in zip(hs,kw[t])]+[(n,0,1,complex(-1000*p,0)) for n,p in sorted(injections.items())]
                        counts['new_AC']+=1
                        try:
                            if placement not in seen:
                                sol,w=compare(10,edges,ls,1.,0);seen.add(placement);witness.append(dict(topology=top,hypothesis=hyp,placement=placement,hour=t,p_a_kw=pa,p_b_kw=pb,**w));evidence='NEW_DSS'
                            else:sol=solve(10,edges,ls,1.,0);evidence='NEW_NATIVE'
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED':raise
                            counts['nonconverged']+=1;evidence='NONCONVERGED';cache[key]=(None,None,evidence)
                        else:
                            v=np.array([abs(sol['v'][n][j]-sol['v'][n][k]) for n,j,k,_,_ in vp]);i=np.array([abs(sol['branch'][ch][j]) for ch,j,_,_ in ip]);hv=v[hi]/120;allv=v/vb;loss=sol['coil_w']+sol['line_w']+sol['excitation_w']
                            a=np.array([hv.min(),hv.max(),allv.min(),allv.max(),max(sol['half_a']),sol['primary_a'],sol['primary_va'].real/1000,loss,max(abs(b[2]) for b in sol['branch'].values()),float((i-lim).max()),*sol['half_a'],sol['primary_va'].imag/1000,sol['coil_w'],sol['line_w'],sol['excitation_w'],sol['iterations']])
                            check(np.isfinite(a).all() and abs((a[6]-dm[t]+pa+pb)*1000-loss)<=2,'electrical balance')
                            cache[key]=(a,v,evidence);fresh.append([t,*[injections.get(n,0.) for n in ('sec','H04','H28')],*a]);fresh_v.append(v);fresh_i.append(i)
                    r=dict(label=label,topology=top,hypothesis=hyp,placement=placement,policy=x.policy,hour=t,timestamp=x.timestamp,gross_kw=dm[t],p_a_kw=pa,p_b_kw=pb,bank_a_node=na,bank_b_node=nb,grid_strict_fail=grid_sf,grid_engineering_fail=grid_ef,evidence=evidence,route_m=g['route_length_m'])
                    if a is None:
                        failed='NONCONVERGED' in evidence;r.update(strict_fail=1 if failed else None,engineering_fail=1 if failed else None,metrics_complete=False,device_fail=None)
                    else:
                        if not injections:
                            sf,ef=map(bool,prev[1][t,:2]);df=False;va=float(v[vi[na]]) if np.isfinite(v[vi[na]]) else np.nan;vb0=float(v[vi[nb]]) if np.isfinite(v[vi[nb]]) else np.nan;ia=ib=0.
                        else:
                            sf,ef=classify(a,a[9]>1e-8);va=float(v[vi[na]]);vb0=float(v[vi[nb]]);ia=1000*pa/va;ib=1000*pb/vb0
                            df=(pa>1e-9 and not 211.2<va<264) or (pb>1e-9 and not 211.2<vb0<264) or ia>33.4+1e-8 or ib>33.4+1e-8
                        r.update(strict_fail=int(sf or df),engineering_fail=int(ef or df),device_fail=int(df),metrics_complete=bool(np.isfinite(a).all() and np.isfinite(v).all()),bank_a_ll_v=va,bank_b_ll_v=vb0,bank_a_current_a=ia,bank_b_current_a=ib,**dict(zip(KEYS,map(float,a))))
                    rows.append(r)
            check(len(fresh)>0 and len(seen)>=1,'new-state DSS coverage')
            out.save(top+'_'+hyp+'.npz',npz(rows=np.asarray(fresh),columns=np.array(('hour','sec_injection_kw','H04_injection_kw','H28_injection_kw')+KEYS),voltage_v=np.asarray(fresh_v),voltage_keys=vk,voltage_base=vb,current_a=np.asarray(fresh_i),current_keys=ik,current_limit=lim,house_voltage_indices=np.array(hi)))
            emit('ER55A_PLACEMENT_CASE',dict(label=label,topology=top,hypothesis=hyp,new_AC=len(fresh),witnesses=len(seen)))
    df=pd.DataFrame(rows);check(len(df)==4248 and 9<=len(witness)<=36 and not df.duplicated(['topology','hypothesis','placement','policy','hour']).any(),'matched pilot coverage')
    check(sum(counts[k] for k in ('new_AC','cache_hits','grid_archive_hits','grid_archive_missing'))==len(df),'request accounting')
    summary=[]
    for key,q in df.groupby(['topology','hypothesis','policy','placement'],sort=False):
        known=q.strict_fail.notna();matched=known&q.grid_strict_fail.notna()
        summary.append(dict(zip(['topology','hypothesis','policy','placement'],key),hours=len(q),known_classification_hours=int(known.sum()),unknown_grid_state_hours=int((~known).sum()),strict_adverse=int(q.strict_fail.sum()),engineering_adverse=int(q.engineering_fail.sum()),device_adverse=int(q.device_fail.sum()),strict_rescued_vs_grid=int((matched&(q.grid_strict_fail==1)&(q.strict_fail==0)).sum()),strict_introduced_vs_grid=int((matched&(q.grid_strict_fail==0)&(q.strict_fail==1)).sum()),matched_grid_hours=int(matched.sum()),min_house_pu=q.min_house_pu.min(),max_house_pu=q.max_house_pu.max(),sample_loss_kwh=q.loss_w.sum()/1000,complete_electrical_metrics=int(q.metrics_complete.sum())))
    out.save('points.csv',df.to_csv(index=False,lineterminator='\n').encode());out.save('summary.csv',pd.DataFrame(summary).to_csv(index=False,lineterminator='\n').encode());out.save('witnesses.csv',pd.DataFrame(witness).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='ER55A_MATCHED_PLACEMENT_PILOT',label=label,logical_rows=len(df),selected_hours=59,hardware='P18_B4',reserve=.2,independent_DSS=len(witness),source_energy_fixture_sha256=F_SHA,actual_inverter_parallel_claim=False,annual_claim=False,new_LP=0,**counts))
    check(counts['nonconverged']==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);x=a.parse_args();main(x.label)
