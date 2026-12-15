"""ER55c annual matched placements, fixed P18_B4 R20 equal-shared dispatch."""
import argparse
from er55bc_common import *
def annual(label,top,hyp):
    check(label=='PF98_L10' or top=='H3','severe STAR/MST full archive gate')
    out=Output('er55c-annual-'+label+'-'+top+'-'+hyp)
    A,B,d,e,pv,cap,chmax,dismax=trajectory('P18_B4',.2,'EQUAL_SHARED')
    m=geometry(label,top,hyp);parent=m['parent'];check(parent is not None,'annual exact grid parent required')
    near(d+e,m['dm']);raw,r,points=pilot(label);z=asdata(raw[top+'_'+hyp+'.npz'])
    idx={tuple(x[:4]):j for j,x in enumerate(z['rows'])};check(len(idx)==len(z['rows']),'sample array keys')
    q=points[(points.topology==top)&(points.hypothesis==hyp)&(points.policy=='EQUAL_SHARED')]
    check(len(q)==236 and q.strict_fail.notna().all(),'complete matched sample gate')
    # Preserve exact signed command bits at sampled hours after parity of independent energy replay.
    A=A.copy();B=B.copy()
    for x in q[q.placement=='CENTRAL_TWO_BANKS'].itertuples(index=False):
        near([A[x.hour,2],B[x.hour,2]],[x.p_a_kw,x.p_b_kw],2e-7)
        A[x.hour,2]=x.p_a_kw;B[x.hour,2]=x.p_b_kw
    sample_hours=set(q.hour);summary=[];w=[];total_new=0;total_sample=0;total_grid=0;nonconv=0
    for place,(na,nb) in PLACES.items():
        data=np.full((8760,len(KEYS)),np.nan);v=np.full((8760,len(m['vk'])),np.nan);i=np.full((8760,len(m['ik'])),np.nan)
        fs=np.zeros((8760,3),np.uint8);ev=np.zeros(8760,np.uint8);checked=False
        for t in range(8760):
            pa,pb=A[t,2],B[t,2];key=injkey(t,pa,pb,na,nb)
            if pa==0 and pb==0:
                a=parent['metrics'][t];vs=parent['voltage_v'][t];ii=parent['current_a'][t];f=np.r_[parent['flags'][t,:2],0];ev[t]=1;total_grid+=1
            else:
                j=idx.get(key)
                if j is not None:
                    a=z['rows'][j,4:];vs=z['voltage_v'][j];ii=z['current_a'][j];ev[t]=2;total_sample+=1
                else:
                    check(t not in sample_hours,'must reuse every sampled nonzero command')
                    total_new+=1
                    try:a,vs,ii,ww=state(m,t,pa,pb,na,nb,not checked)
                    except RuntimeError as err:
                        if str(err)!='NONCONVERGED':raise
                        ev[t]=4;fs[t,:2]=1;nonconv+=1;continue
                    ev[t]=3
                    if ww is not None:w.append(dict(placement=place,hour=t,**ww));checked=True
                f=flags(a,vs,pa,pb,na,nb,m['vi'])
            data[t]=a;v[t]=vs;i[t]=ii;fs[t]=f
        for x in q[q.placement==place].itertuples(index=False):
            near([A[x.hour,2],B[x.hour,2]],[x.p_a_kw,x.p_b_kw],2e-7)
            near(fs[x.hour],[x.strict_fail,x.engineering_fail,x.device_fail])
            near(data[x.hour,:9],[getattr(x,k) for k in KEYS[:9]],2e-6)
        check((ev>0).all() and np.isfinite(data[ev!=4,:9]).all(),'annual coverage')
        out.save(place+'.npz',npz(timestamp=CLOCK,metrics=data,metric_keys=np.array(KEYS),voltage_v=v,current_a=i,voltage_keys=m['vk'],voltage_base=m['vb'],current_keys=m['ik'],current_limit=m['lim'],house_voltage_indices=m['hi'],flags=fs,flag_keys=np.array(['strict','engineering','device']),evidence=ev,p_a_kw=A[:,2],p_b_kw=B[:,2],gross_kw=m['dm'],soc_a_start=A[:,0],soc_b_start=B[:,0]))
        ok=ev!=4
        summary.append(dict(label=label,topology=top,hypothesis=hyp,placement=place,hours=8760,nonconverged=int((~ok).sum()),strict_adverse=int(fs[:,0].sum()),engineering_adverse=int(fs[:,1].sum()),device_adverse_known=int(fs[:,2].sum()),solved_loss_kwh=data[ok,7].sum()/1000,solved_pcc_import_kwh=data[ok,6].sum(),min_house_pu=data[ok,0].min(),max_house_pu=data[ok,1].max(),grid_reuse=int((ev==1).sum()),pilot_reuse=int((ev==2).sum()),new_AC=int((ev>=3).sum())))
        emit('ER55C_CASE',summary[-1])
    check(total_new+total_sample+total_grid==35040,'annual request accounting')
    savecsv(out,'summary.csv',summary);savecsv(out,'witnesses.csv',w)
    out.finish(dict(stage='ER55C_MATCHED_ANNUAL',label=label,topology=top,hypothesis=hyp,logical_rows=35040,new_AC=total_new,pilot_reuse=total_sample,grid_reuse=total_grid,new_LP=0,nonconverged=nonconv,conditional_fixed_dispatch=True,actual_parallel_claim=False))
    check(nonconv==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();annual(x.label,x.top,x.hyp)
