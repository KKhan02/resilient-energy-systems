"""ER55e independent larger-bank pilot audit and gated annual R20 equal-shared validation."""
import argparse,os
from er55d_audit import *
from er55e_recover import REG,original
P27_BASE='case1/studies/architecture_comparison/outputs/er55d_campaign/pipeline_3204089996/'
P27_PINS={
    "er55d-p27-PF95_L16-H3-ID_ALTERNATE": "847ee5f2771de3e7fe4da03c27d2f0175acf7e610ced588097d1a18081f5a2f6",
    "er55d-p27-PF98_L10-H3-DISTANCE_ALTERNATE": "5175163a792ce7f627698f2566fd06f0d3a8be45d38f0a44f79b525b8e7a38f6",
    "er55d-p27-PF98_L10-H3-ID_ALTERNATE": "69863c1c568de9cab3792cc4225b9c61c6b9f6006e4f0ebc943ad77974b99b0c",
    "er55d-p27-PF98_L10-MST-DISTANCE_ALTERNATE": "7124f0c2a16106f32c1395ebb7b98e307ce58292ea7687806da43d4e7c3f103e",
    "er55d-p27-PF98_L10-MST-DISTANCE_BLOCK": "f3fce8a191706398efd5a3c9609bb15f856cc5ccd66f40f18ddb52444c110498",
    "er55d-p27-PF98_L10-MST-ID_ALTERNATE": "04b291bc31f90fe4b4a08b433604358c8de33c474f572ee8edcc6f440bde1fd1",
    "er55d-p27-PF98_L10-STAR-DISTANCE_ALTERNATE": "54303bc83d3e234e67c16c282da1bf156aef90edf93e6e0a31be151e3ed0116b",
    "er55d-p27-PF98_L10-STAR-DISTANCE_BLOCK": "777f3b88fa2ca779c1da315598d90a0ff350c0e12705bc0501cbedc4b769177b"
}
MISSING='er55d-p27-PF95_L16-H3-DISTANCE_BLOCK'
def p27_input(mode):
    if mode in P27_PINS:
        raw,r=archive(P27_BASE+mode+'/',P27_PINS[mode],5)
        check(r['pipeline']=='3204089996' and r['source_commit']=='c19d1cdce4a9f7e7de2f3592e9d02fc756f5e09e','P27 producer identity')
        return raw,r,'SIGNED_ORIGINAL'
    if mode in REG:
        raw,r=original(mode)
        return raw,r,'TRACE_PINNED_RECOVERED'
    check(mode==MISSING,'unregistered producer')
    pid=pub.gate();folder=Path(r'C:\Users\ResearchRunner\SEEDExchange-Recovery')/('OVERNIGHT-'+pid)/mode
    names={'new_states.npz','summary.csv','points.csv','witnesses.csv','receipt.json'}
    check(folder.is_dir() and {x.name for x in folder.iterdir()}==names,'same pipeline producer coverage')
    raw={n:(folder/n).read_bytes() for n in names};r=json.loads(raw['receipt.json'])
    check(r['pipeline']==pid and r['source_commit']==os.environ['ER_NEXT_SOURCE_SHA'],'same pipeline source')
    check(r['output_sha256']=={n:pub.sha(v) for n,v in raw.items() if n!='receipt.json'},'same pipeline member hashes')
    return raw,r,'SAME_PIPELINE_NEW'
def cache_inputs(label,top,hyp):
    m=geometry(label,top,hyp);check(m['parent'] is not None,'complete grid parent')
    raw,_=parent_archive('er55c-annual-'+label+'-'+top+'-'+hyp,7)
    pr,_,_=pilot(label);old=asdata(pr[top+'_'+hyp+'.npz'])
    cache={}
    for j,x in enumerate(old['rows']):cache[tuple(x[:4])]=(x[4:],old['voltage_v'][j],old['current_a'][j],2)
    prev={}
    for place,(na,nb) in PLACES.items():
        z=asdata(raw[place+'.npz']);prev[place]=z
        np.testing.assert_array_equal(z['timestamp'],CLOCK);check(np.isin(z['evidence'],[1,2,3]).all(),'P18 parent convergence')
        for t in np.flatnonzero(z['evidence']!=1):
            k=injkey(t,z['p_a_kw'][t],z['p_b_kw'][t],na,nb)
            if k not in cache:cache[k]=(z['metrics'][t],z['voltage_v'][t],z['current_a'][t],3)
    return m,cache,prev
def audit(label,top,hyp,m,cache):
    mode='er55d-p27-'+label+'-'+top+'-'+hyp
    raw,r,origin=p27_input(mode);q=readcsv(raw['points.csv']);s=readcsv(raw['summary.csv']);w=readcsv(raw['witnesses.csv']);z=asdata(raw['new_states.npz'])
    check(r['logical_rows']==len(q)==1416 and r['nonconverged']==0 and len(s)==24 and len(w)==r['dss_witnesses'],'pilot coverage')
    check(not q.duplicated(['reserve','policy','placement','hour']).any(),'logical keys')
    check((q.evidence!='NONCONVERGED').all(),'pilot convergence')
    a=z['rows'];v=z['voltage_v'];i=z['current_a']
    np.testing.assert_array_equal(z['columns'],('hour','sec_injection_kw','H04_injection_kw','H28_injection_kw')+KEYS)
    for k,mk in [('voltage_keys','vk'),('current_keys','ik'),('house_voltage_indices','hi')]:np.testing.assert_array_equal(z[k],m[mk])
    near(z['voltage_base'],m['vb']);near(z['current_limit'],m['lim'])
    check(len(a)==r['new_AC'] and np.isfinite(a).all() and np.isfinite(v).all() and np.isfinite(i).all(),'new state scope')
    near(a[:,4],(v[:,m['hi']]/120).min(axis=1));near(a[:,5],(v[:,m['hi']]/120).max(axis=1));near(a[:,6],(v/m['vb']).min(axis=1));near(a[:,7],(v/m['vb']).max(axis=1));near(a[:,13],(i-m['lim']).max(axis=1));near(a[:,11],a[:,17]+a[:,18]+a[:,19])
    check((abs((a[:,10]-m['dm'][a[:,0].astype(int)]+a[:,1:4].sum(axis=1))*1000-a[:,11])<=2).all(),'new-state balance')
    p27={}
    for j,x in enumerate(a):
        k=tuple(x[:4]);check(k not in cache and k not in p27,'unique new physical state')
        p27[k]=(x[4:],v[j],i[j],4)
    for col,lim in [('v_error_v',.12),('angle_error_deg',.05),('primary_error_va',2),('neutral_gauge_error_v',.12),('balance_error_w',2)]:
        check(np.isfinite(w[col]).all() and (w[col]<=lim+1e-10).all(),'witness '+col)
    f=readcsv(signed(ENERGY+'fixtures.csv',F_SHA));f=f[f.hardware=='P27_B5']
    fi={(x.reserve,x.policy,x.hour):x for x in f.itertuples(index=False)};check(len(fi)==354,'fixture coverage')
    par=m['parent'];used=set();recounts={}
    for x in q.itertuples(index=False):
        t=int(x.hour);na,nb=PLACES[x.placement];ff=fi[x.reserve,x.policy,t]
        near([x.p_a_kw,x.p_b_kw,x.gross_kw],[ff.p_a_kw,ff.p_b_kw,m['dm'][t]])
        if x.p_a_kw==0 and x.p_b_kw==0:
            aa=par['metrics'][t];fl=np.r_[par['flags'][t,:2],0];check(x.evidence=='GRID_PARENT','grid evidence')
        else:
            k=injkey(t,x.p_a_kw,x.p_b_kw,na,nb)
            if k in cache:
                aa,vv,ii,typ=cache[k];check(x.evidence==('P18_PILOT' if typ==2 else 'P18_ANNUAL'),'parent evidence')
            else:
                aa,vv,ii,typ=p27[k];check(x.evidence in ('NEW','NEW_REUSE'),'P27 evidence');used.add(k)
            fl=flags(aa,vv,x.p_a_kw,x.p_b_kw,na,nb,m['vi'])
        near([x.strict_fail,x.engineering_fail,x.device_fail],fl);near([x.loss_w,x.min_house_pu,x.max_house_pu],aa[[7,0,1]])
        recounts[x.evidence]=recounts.get(x.evidence,0)+1
    check(len(used)==len(p27) and all(recounts.get(k,0)==val for k,val in r['counts'].items()),'new-state coverage/evidence counts')
    rows=[]
    for x in s.itertuples(index=False):
        g=q[(q.reserve==x.reserve)&(q.policy==x.policy)&(q.placement==x.placement)]
        near([len(g),g.strict_fail.sum(),g.engineering_fail.sum(),g.device_fail.sum(),g.loss_w.sum()/1000],[x.hours,x.strict_adverse,x.engineering_adverse,x.device_adverse_known,x.sample_loss_kwh],1e-7)
        rows.append(dict(reserve=x.reserve,policy=x.policy,placement=x.placement,hours=len(g),strict_adverse=int(g.strict_fail.sum()),engineering_adverse=int(g.engineering_fail.sum()),device_adverse=int(g.device_fail.sum()),source=origin))
    cache.update(p27)
    return q,rows,origin,pub.sha(raw['receipt.json'])
def main(label,top,hyp):
    check(label=='PF98_L10' or top=='H3','severe full baseline gate')
    m,cache,prev=cache_inputs(label,top,hyp);q,ar,origin,rhash=audit(label,top,hyp,m,cache)
    out=Output('er55e-annual-'+label+'-'+top+'-'+hyp);savecsv(out,'pilot_audit.csv',ar)
    A,B,d,e,pv,cap,chmax,dismax=trajectory('P27_B5',.2,'EQUAL_SHARED');near(d+e,m['dm'])
    q=q[(q.reserve==.2)&(q.policy=='EQUAL_SHARED')]
    check(len(q)==236,'annual fixture coverage')
    A=A.copy();B=B.copy()
    for x in q[q.placement=='CENTRAL_TWO_BANKS'].itertuples(index=False):
        near([A[x.hour,2],B[x.hour,2]],[x.p_a_kw,x.p_b_kw],2e-7);A[x.hour,2]=x.p_a_kw;B[x.hour,2]=x.p_b_kw
    par=m['parent'];sample=set(q.hour);summ=[];w=[];total_new=0;bad=0
    for place,(na,nb) in PLACES.items():
        data=np.full((8760,len(KEYS)),np.nan);v=np.full((8760,len(m['vk'])),np.nan);i=np.full((8760,len(m['ik'])),np.nan);fs=np.zeros((8760,3),np.uint8);ev=np.zeros(8760,np.uint8);checked=False
        for t in range(8760):
            pa,pb=A[t,2],B[t,2];key=injkey(t,pa,pb,na,nb)
            if pa==0 and pb==0:
                a=par['metrics'][t];vs=par['voltage_v'][t];ii=par['current_a'][t];f=np.r_[par['flags'][t,:2],0];ev[t]=1
            else:
                if key in cache:
                    a,vs,ii,typ=cache[key];ev[t]=typ
                else:
                    check(t not in sample,'sample state must be reused');total_new+=1
                    try:a,vs,ii,ww=state(m,t,pa,pb,na,nb,not checked)
                    except RuntimeError as err:
                        if str(err)!='NONCONVERGED':raise
                        ev[t]=6;fs[t,:2]=1;bad+=1;continue
                    ev[t]=5;cache[key]=(a,vs,ii,7)
                    if ww is not None:w.append(dict(placement=place,hour=t,**ww));checked=True
                f=flags(a,vs,pa,pb,na,nb,m['vi'])
            data[t]=a;v[t]=vs;i[t]=ii;fs[t]=f
        for x in q[q.placement==place].itertuples(index=False):
            near(fs[x.hour],[x.strict_fail,x.engineering_fail,x.device_fail]);near(data[x.hour,[7,0,1]],[x.loss_w,x.min_house_pu,x.max_house_pu],2e-6)
        check((ev>0).all() and np.isfinite(data[ev!=6,:9]).all(),'annual coverage')
        out.save(place+'.npz',npz(timestamp=CLOCK,metrics=data,metric_keys=np.array(KEYS),voltage_v=v,current_a=i,voltage_keys=m['vk'],voltage_base=m['vb'],current_keys=m['ik'],current_limit=m['lim'],house_voltage_indices=m['hi'],flags=fs,flag_keys=np.array(['strict','engineering','device']),evidence=ev,p_a_kw=A[:,2],p_b_kw=B[:,2],gross_kw=m['dm'],soc_a_start=A[:,0],soc_b_start=B[:,0]))
        ok=ev!=6;old=prev[place];f0=old['flags']
        row=dict(label=label,topology=top,hypothesis=hyp,placement=place,hours=8760,nonconverged=int((~ok).sum()),strict_adverse=int(fs[:,0].sum()),engineering_adverse=int(fs[:,1].sum()),device_adverse_known=int(fs[:,2].sum()),strict_rescued_vs_P18=int(((f0[:,0]==1)&(fs[:,0]==0)).sum()),strict_introduced_vs_P18=int(((f0[:,0]==0)&(fs[:,0]==1)).sum()),solved_loss_kwh=float(data[ok,7].sum()/1000),solved_pcc_import_kwh=float(data[ok,6].sum()),p18_loss_kwh=float(old['metrics'][:,7].sum()/1000),p18_pcc_import_kwh=float(old['metrics'][:,6].sum()),min_house_pu=float(data[ok,0].min()),max_house_pu=float(data[ok,1].max()),grid_reuse=int((ev==1).sum()),p18_pilot_reuse=int((ev==2).sum()),p18_annual_reuse=int((ev==3).sum()),p27_pilot_reuse=int((ev==4).sum()),new_AC=int(((ev==5)|(ev==6)).sum()),new_reuse=int((ev==7).sum()))
        check(sum(row[k] for k in ('grid_reuse','p18_pilot_reuse','p18_annual_reuse','p27_pilot_reuse','new_AC','new_reuse'))==8760,'accounting');summ.append(row);emit('ER55E_CASE',row)
    check(sum(x['new_AC'] for x in summ)==total_new and sum(x['nonconverged'] for x in summ)==bad,'job accounting')
    savecsv(out,'summary.csv',summ)
    out.save('witnesses.csv',pd.DataFrame(w,columns=['placement','hour','v_error_v','angle_error_deg','i_error_a','loss_error_w','primary_error_va','neutral_gauge_error_v','balance_error_w','near_boundary_comparisons']).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='ER55E_P27_MATCHED_ANNUAL',label=label,topology=top,hypothesis=hyp,logical_rows=35040,pilot_audited_rows=1416,pilot_origin=origin,pilot_receipt_sha256=rhash,new_AC=total_new,new_LP=0,nonconverged=bad,conditional_fixed_dispatch=True,actual_parallel_claim=False))
    check(bad==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();main(x.label,x.top,x.hyp)
