"""ER55d matched larger-bank pilot: same topology, demand and hardware envelope.
No new physical assumptions, no annual AC or installation claim.
"""
import argparse
from er55d_audit import *
def main(label,top,hyp):
    check(label=='PF98_L10' or top=='H3','severe unavailable grid baseline')
    mode='er55c-annual-'+label+'-'+top+'-'+hyp
    raw,rec=parent_archive(mode,7);m=geometry(label,top,hyp);par=m['parent'];check(par is not None,'signed grid parent')
    pr,_,pt=pilot(label);old=asdata(pr[top+'_'+hyp+'.npz'])
    cache={}
    for j,x in enumerate(old['rows']):
        cache[tuple(x[:4])]=(x[4:],old['voltage_v'][j],old['current_a'][j],'P18_PILOT')
    # Use exact signed annual dispatch if the physical nodal injection and hour match.
    for place,(na,nb) in PLACES.items():
        z=asdata(raw[place+'.npz']);np.testing.assert_array_equal(z['timestamp'],CLOCK)
        check(np.isin(z['evidence'],[1,2,3]).all(),'annual parent convergence')
        for t in np.flatnonzero(z['evidence']!=1):
            k=injkey(t,z['p_a_kw'][t],z['p_b_kw'][t],na,nb)
            if k not in cache:cache[k]=(z['metrics'][t],z['voltage_v'][t],z['current_a'][t],'P18_ANNUAL')
    f=readcsv(signed(ENERGY+'fixtures.csv',F_SHA));f=f[f.hardware=='P27_B5']
    check(len(f)==354 and f.hour.nunique()==59,'larger-bank fixture coverage')
    rows=[];summary=[];w=[];new=[];newv=[];newi=[];seen=set();counts={'P18_PILOT':0,'P18_ANNUAL':0,'GRID_PARENT':0,'NEW':0,'NEW_REUSE':0,'NONCONVERGED':0}
    out=Output('er55d-p27-'+label+'-'+top+'-'+hyp)
    for reserve in (.2,.4,.6):
      for pol in ('EQUAL_SHARED','GROUP_LOCAL'):
        A,B,d,e,pv,cap,chmax,dismax=trajectory('P27_B5',reserve,pol)
        near(d+e,m['dm']);q=f[(f.reserve==reserve)&(f.policy==pol)]
        check(len(q)==59,'fixture group')
        for x in q.itertuples(index=False):
            t=int(x.hour);pa,pb=float(x.p_a_kw),float(x.p_b_kw)
            near([A[t,2],B[t,2]],[pa,pb],2e-7)
            for place,(na,nb) in PLACES.items():
                key=injkey(t,pa,pb,na,nb);a=v=i=None
                if pa==0 and pb==0:
                    a=par['metrics'][t];v=par['voltage_v'][t];i=par['current_a'][t];fl=np.r_[par['flags'][t,:2],0];ev='GRID_PARENT'
                else:
                    if key in cache:
                        a,v,i,ev=cache[key]
                        if ev=='NEW':ev='NEW_REUSE'
                    else:
                        try:
                            a,v,i,ww=state(m,t,pa,pb,na,nb,place not in seen)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED':raise
                            ev='NONCONVERGED';fl=np.array([1,1,0])
                        else:
                            ev='NEW';cache[key]=(a,v,i,ev);new.append([*key,*a]);newv.append(v);newi.append(i)
                            if ww is not None:w.append(dict(placement=place,hour=t,reserve=reserve,policy=pol,**ww));seen.add(place)
                    if a is not None:fl=flags(a,v,pa,pb,na,nb,m['vi'])
                counts[ev]+=1
                rows.append(dict(reserve=reserve,policy=pol,placement=place,hour=t,p_a_kw=pa,p_b_kw=pb,gross_kw=m['dm'][t],strict_fail=int(fl[0]),engineering_fail=int(fl[1]),device_fail=int(fl[2]) if a is not None else np.nan,evidence=ev,loss_w=float(a[7]) if a is not None else np.nan,min_house_pu=float(a[0]) if a is not None else np.nan,max_house_pu=float(a[1]) if a is not None else np.nan))
    df=pd.DataFrame(rows);check(len(df)==1416 and sum(counts.values())==1416,'logical coverage')
    check(not df.duplicated(['reserve','policy','placement','hour']).any(),'logical keys')
    for (r,pol,place),q in df.groupby(['reserve','policy','placement']):
        check(len(q)==59,'sample coverage')
        summary.append(dict(reserve=r,policy=pol,placement=place,hours=len(q),strict_adverse=int(q.strict_fail.sum()),engineering_adverse=int(q.engineering_fail.sum()),device_adverse_known=int(q.device_fail.sum()),nonconverged=int((q.evidence=='NONCONVERGED').sum()),sample_loss_kwh=float(q.loss_w.sum()/1000),new_AC=int((q.evidence=='NEW').sum()),reused=int((q.evidence!='NEW').sum()-(q.evidence=='NONCONVERGED').sum())))
    out.save('new_states.npz',npz(rows=np.asarray(new,float).reshape(-1,4+len(KEYS)),columns=np.array(('hour','sec_injection_kw','H04_injection_kw','H28_injection_kw')+KEYS),voltage_v=np.asarray(newv,float).reshape(-1,len(m['vk'])),current_a=np.asarray(newi,float).reshape(-1,len(m['ik'])),voltage_keys=m['vk'],voltage_base=m['vb'],current_keys=m['ik'],current_limit=m['lim'],house_voltage_indices=m['hi']))
    savecsv(out,'summary.csv',summary);savecsv(out,'points.csv',rows)
    # Explicit columns even when every state was reusable.
    out.save('witnesses.csv',pd.DataFrame(w,columns=['placement','hour','reserve','policy','v_error_v','angle_error_deg','i_error_a','loss_error_w','primary_error_va','neutral_gauge_error_v','balance_error_w','near_boundary_comparisons']).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='ER55D_LARGER_BANK_MATCHED_PILOT',label=label,topology=top,hypothesis=hyp,logical_rows=1416,new_AC=counts['NEW']+counts['NONCONVERGED'],nonconverged=counts['NONCONVERGED'],counts=counts,dss_witnesses=len(w),new_LP=0,annual_claim=False,actual_parallel_claim=False))
    check(counts['NONCONVERGED']==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();main(x.label,x.top,x.hyp)
