"""Matched reserve/local dispatch pilot using qualified chronological and AC kernels."""
import argparse
from er56a_stress import *
def main(hw,label,top,hyp):
    check(label=='PF98_L10' or top=='H3','severe baseline gate')
    m=geometry(label,top,hyp)
    raw,_=parent_archive('er55c-annual-'+label+'-'+top+'-'+hyp,7) if hw=='P18_B4' else larger_archive(label,top,hyp)
    old={pl:asdata(raw[pl+'.npz']) for pl in PLACES}
    f=readcsv(signed(ENERGY+'fixtures.csv',F_SHA))
    hours=set(int(t) for t in f.hour.unique())
    check(len(hours)==59,'fixture coverage')
    for z in old.values():
        np.testing.assert_array_equal(z['timestamp'],CLOCK)
        near(z['gross_kw'],m['dm'])
        for k in (0,1,4,5,8,9):
            hours.add(int(np.argmin(z['metrics'][:,k]) if k==0 else np.argmax(z['metrics'][:,k])))
    hours=sorted(hours)
    out=Output('er56b-'+hw+'-'+label+'-'+top+'-'+hyp)
    cache={};rows=[];summary=[];w=[];new=0;reuse=0;bad=0;seen=set()
    for reserve,policy in [(r,p) for r in (.2,.4,.6) for p in ('EQUAL_SHARED','GROUP_LOCAL')]:
        A,B,d,e,pv,cap,chmax,dismax=trajectory(hw,reserve,policy)
        near(d+e,m['dm'])
        for pl,(na,nb) in PLACES.items():
            z=old[pl];start=len(rows)
            for t in hours:
                pa,pb=float(A[t,2]),float(B[t,2])
                for source,tap in CORNERS:
                    key=(source,tap,*injkey(t,pa,pb,na,nb))
                    if (source,tap)==(1.,0) and pa==z['p_a_kw'][t] and pb==z['p_b_kw'][t]:
                        a,v,i=z['metrics'][t],z['voltage_v'][t],z['current_a'][t];ev='SIGNED_NOMINAL';reuse+=1
                    elif key in cache:
                        a,v,i=cache[key];ev='REUSE';reuse+=1
                    else:
                        new+=1;ev='NEW'
                        try:
                            a,v,i,ww=corner_state(m,t,pa,pb,na,nb,source,tap,(source,tap) not in seen)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED':raise
                            a=v=i=None
                        else:
                            if ww is not None:
                                w.append(dict(hour=t,source_pu=source,tap=tap,**ww));seen.add((source,tap))
                        cache[key]=(a,v,i)
                    if a is None:
                        fl=[1,1,np.nan];bad+=1
                    else:fl=flags(a,v,pa,pb,na,nb,m['vi'])
                    rows.append(dict(reserve=reserve,policy=policy,placement=pl,hour=t,source_pu=source,tap=tap,p_a_kw=pa,p_b_kw=pb,evidence=ev,nonconverged=int(a is None),strict_fail=int(fl[0]),engineering_fail=int(fl[1]),device_fail=fl[2],min_house_pu=a[0] if a is not None else np.nan,max_house_pu=a[1] if a is not None else np.nan,pcc_import_kw=a[6] if a is not None else np.nan,loss_w=a[7] if a is not None else np.nan))
            q=pd.DataFrame(rows[start:])
            for (source,tap),g in q.groupby(['source_pu','tap']):
                summary.append(dict(reserve=reserve,policy=policy,placement=pl,source_pu=source,tap=tap,hours=len(g),strict_adverse=int(g.strict_fail.sum()),engineering_adverse=int(g.engineering_fail.sum()),nonconverged=int(g.nonconverged.sum()),annual_energy_only_import_kwh=float((A[:,7]+B[:,7]).sum()),annual_dc_curtail_kwh=float((A[:,6]+B[:,6]).sum()),annual_dc_discharge_kwh=float((A[:,5]+B[:,5]).sum())))
    check(len(rows)==len(hours)*216==new+reuse,'logical accounting')
    check(len(seen)==9,'DSS corner coverage')
    savecsv(out,'points.csv',rows);savecsv(out,'summary.csv',summary);savecsv(out,'witnesses.csv',w)
    out.finish(dict(stage='ER56B_RESERVE_LOCAL_STRESS',hardware=hw,label=label,topology=top,hypothesis=hyp,logical_rows=len(rows),new_AC=new,reuse=reuse,logical_nonconverged=bad,new_LP=0,annual_AC_claim=False))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('hw',choices=['P18_B4','P27_B5']);a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();main(x.hw,x.label,x.top,x.hyp)
