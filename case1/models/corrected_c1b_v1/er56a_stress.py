"""ER56a fixed-dispatch source/tap stress on both matched equipment sizes.
Use previously approved source 0.97/1/1.03 and taps -1/0/+1, no control claim.
"""
import argparse,itertools
from er56a_audit import *
CORNERS=tuple(itertools.product((.97,1.,1.03),(-1,0,1)))
def corner_state(m,t,pa,pb,na,nb,source,tap,witness):
    qf=np.tan(np.arccos(m['pf']))
    ls=[(m['terms'][h][0],m['terms'][h][1],2,complex(1000*float(y),1000*float(y)*qf)) for h,y in zip(m['hs'],m['kw'][t])]
    inj={}
    for n,p in ((na,pa),(nb,pb)):
        if p>0:inj[n]=inj.get(n,0.)+p
    ls += [(n,0,1,complex(-1000*p,0)) for n,p in sorted(inj.items())]
    if witness:sol,w=compare(10,m['edges'],ls,source,tap)
    else:sol=solve(10,m['edges'],ls,source,tap);w=None
    v=np.array([abs(sol['v'][n][j]-sol['v'][n][k]) for n,j,k,_,_ in m['vp']]);i=np.array([abs(sol['branch'][ch][j]) for ch,j,_,_ in m['ip']])
    hv=v[m['hi']]/120;allv=v/m['vb'];loss=sol['coil_w']+sol['line_w']+sol['excitation_w']
    a=np.array([hv.min(),hv.max(),allv.min(),allv.max(),max(sol['half_a']),sol['primary_a'],sol['primary_va'].real/1000,loss,max(abs(b[2]) for b in sol['branch'].values()),float((i-m['lim']).max()),*sol['half_a'],sol['primary_va'].imag/1000,sol['coil_w'],sol['line_w'],sol['excitation_w'],sol['iterations']])
    check(np.isfinite(a).all() and abs((a[6]-m['dm'][t]+pa+pb)*1000-loss)<=2,'corner power balance')
    return a,v,i,w
def main(label,top,hyp):
    check(label=='PF98_L10' or top=='H3','severe baseline gate')
    m=geometry(label,top,hyp);check(m['parent'] is not None,'grid parent')
    old,orc=parent_archive('er55c-annual-'+label+'-'+top+'-'+hyp,7);large,lrc=larger_archive(label,top,hyp)
    data={hw:{pl:asdata(raw[pl+'.npz']) for pl in PLACES} for hw,raw in [('P18_B4',old),('P27_B5',large)]}
    f=readcsv(signed(ENERGY+'fixtures.csv',F_SHA));selected={}
    def add(t,reason):selected.setdefault(int(t),set()).add(reason)
    for t in f.hour.unique():add(t,'COMMON_ER55A_FIXTURE')
    check(len(selected)==59,'common fixture population')
    # Preserve the common 59-hour comparison; extend deterministically with
    # actual annual extrema and residual failure endpoints from both hardware sizes.
    for hw,places in data.items():
        for pl,z in places.items():
            np.testing.assert_array_equal(z['timestamp'],CLOCK);near(z['gross_kw'],m['dm'])
            a=z['metrics'];fl=z['flags']
            for ix,kind,fn in [(0,'MIN_HOUSE',np.nanargmin),(1,'MAX_HOUSE',np.nanargmax),(2,'MIN_ALL_LV',np.nanargmin),(3,'MAX_ALL_LV',np.nanargmax),(4,'MAX_HALF',np.nanargmax),(5,'MAX_PRIMARY',np.nanargmax),(8,'MAX_NEUTRAL',np.nanargmax),(9,'MAX_CONDUCTOR_EXCESS',np.nanargmax)]:
                add(fn(a[:,ix]),hw+':'+pl+':'+kind)
            for k,name in [(0,'STRICT'),(1,'ENGINEERING'),(2,'DEVICE')]:
                bad=np.flatnonzero(fl[:,k])
                if len(bad):
                    add(bad[0],hw+':'+pl+':FIRST_'+name);add(bad[-1],hw+':'+pl+':LAST_'+name)
    check(59<=len(selected)<=59+8*14,'bounded stress population')
    hours=sorted(selected);rows=[];new=[];newv=[];newi=[];wit=[];cache={};seen=set();new_ac=0;bad_new=0;bad_logical=0;reuse=0;nominal=0
    out=Output('er56a-stress-'+label+'-'+top+'-'+hyp)
    savecsv(out,'selected_hours.csv',[dict(hour=t,timestamp=CLOCK[t],reasons=';'.join(sorted(selected[t]))) for t in hours])
    for hw,places in data.items():
      for pl,(na,nb) in PLACES.items():
        z=places[pl]
        for t in hours:
          pa,pb=float(z['p_a_kw'][t]),float(z['p_b_kw'][t]);inj=injkey(t,pa,pb,na,nb)
          for source,tap in CORNERS:
            a=v=i=None
            if (source,tap)==(1.,0):
                a=z['metrics'][t];v=z['voltage_v'][t];i=z['current_a'][t];fl=z['flags'][t];ev='SIGNED_NOMINAL';nominal+=1
                check(np.isfinite(a[:9]).all(),'nominal metric scope')
                if pa>0 or pb>0:near(fl,flags(a,v,pa,pb,na,nb,m['vi']))
            else:
                key=(source,tap,*inj)
                if key in cache:
                    reuse+=1;res=cache[key]
                    if res is None:ev='NONCONVERGED_REUSE'
                    else:a,v,i=res;ev='STRESS_REUSE'
                else:
                    new_ac+=1
                    try:a,v,i,w=corner_state(m,t,pa,pb,na,nb,source,tap,(source,tap) not in seen)
                    except RuntimeError as err:
                        if str(err)!='NONCONVERGED':raise
                        cache[key]=None;bad_new+=1;ev='NONCONVERGED_NEW'
                    else:
                        cache[key]=(a,v,i);ev='NEW_STRESS';new.append([*key,*a]);newv.append(v);newi.append(i)
                        if w is not None:
                            wit.append(dict(hardware=hw,placement=pl,hour=t,source_pu=source,tap=tap,**w));seen.add((source,tap))
                if a is None:
                    bad_logical+=1;fl=np.array([1,1,0])
                else:fl=flags(a,v,pa,pb,na,nb,m['vi'])
            row=dict(hardware=hw,placement=pl,hour=t,source_pu=source,tap=tap,p_a_kw=pa,p_b_kw=pb,gross_kw=float(m['dm'][t]),evidence=ev,strict_fail=int(fl[0]),engineering_fail=int(fl[1]),device_fail=int(fl[2]) if a is not None else np.nan,nonconverged=int(a is None),min_house_pu=float(a[0]) if a is not None else np.nan,max_house_pu=float(a[1]) if a is not None else np.nan,min_all_lv_pu=float(a[2]) if a is not None else np.nan,max_all_lv_pu=float(a[3]) if a is not None else np.nan,max_half_a=float(a[4]) if a is not None else np.nan,primary_a=float(a[5]) if a is not None else np.nan,pcc_import_kw=float(a[6]) if a is not None else np.nan,loss_w=float(a[7]) if a is not None else np.nan,max_neutral_a=float(a[8]) if a is not None else np.nan)
            rows.append(row)
    q=pd.DataFrame(rows);N=len(hours);check(len(q)==N*72 and len(q)==nominal+new_ac+reuse and len(new)==new_ac-bad_new,'logical/physical accounting')
    check(not q.duplicated(['hardware','placement','hour','source_pu','tap']).any(),'logical keys')
    check(nominal==N*8 and len(seen)==8,'nominal and eight new-corner DSS coverage')
    summ=[];rob=[];comp=[]
    for (hw,pl,source,tap),g in q.groupby(['hardware','placement','source_pu','tap']):
        check(len(g)==N,'corner coverage')
        summ.append(dict(hardware=hw,placement=pl,source_pu=source,tap=tap,sample_hours=N,strict_adverse=int(g.strict_fail.sum()),engineering_adverse=int(g.engineering_fail.sum()),device_adverse_known=int(g.device_fail.sum()),nonconverged=int(g.nonconverged.sum()),min_house_pu=g.min_house_pu.min(),max_house_pu=g.max_house_pu.max()))
    for (hw,pl),g in q.groupby(['hardware','placement']):
        for k in ('strict_fail','engineering_fail'):
            fixed={tap:int((g[g.tap==tap].groupby('hour')[k].sum()==0).sum()) for tap in (-1,0,1)}
            common=g.groupby(['hour','tap'])[k].sum().groupby('hour').min()
            oracle=g.groupby(['hour','source_pu'])[k].min().groupby('hour').sum()
            rob.append(dict(hardware=hw,placement=pl,screen=k,sample_hours=N,all_sources_tap_minus1_pass=fixed[-1],all_sources_tap_0_pass=fixed[0],all_sources_tap_plus1_pass=fixed[1],any_common_tap_per_hour_pass=int((common==0).sum()),any_source_conditioned_tap_per_hour_pass=int((oracle==0).sum()),all_nine_corners_pass=int((g.groupby('hour')[k].sum()==0).sum())))
    keys=['placement','hour','source_pu','tap'];a=q[q.hardware=='P18_B4'];b=q[q.hardware=='P27_B5'];j=a.merge(b,on=keys,suffixes=('_p18','_p27'),validate='one_to_one');check(len(j)==N*36,'matched hardware corner states')
    for pl,g in j.groupby('placement'):
        comp.append(dict(placement=pl,matched_states=len(g),strict_rescued=int(((g.strict_fail_p18==1)&(g.strict_fail_p27==0)).sum()),strict_introduced=int(((g.strict_fail_p18==0)&(g.strict_fail_p27==1)).sum()),engineering_rescued=int(((g.engineering_fail_p18==1)&(g.engineering_fail_p27==0)).sum()),engineering_introduced=int(((g.engineering_fail_p18==0)&(g.engineering_fail_p27==1)).sum()),nonconverged_p18=int(g.nonconverged_p18.sum()),nonconverged_p27=int(g.nonconverged_p27.sum())))
    out.save('new_states.npz',npz(rows=np.asarray(new,float).reshape(-1,6+len(KEYS)),columns=np.array(('source_pu','tap','hour','sec_injection_kw','H04_injection_kw','H28_injection_kw')+KEYS),voltage_v=np.asarray(newv,float).reshape(-1,len(m['vk'])),current_a=np.asarray(newi,float).reshape(-1,len(m['ik'])),voltage_keys=m['vk'],voltage_base=m['vb'],current_keys=m['ik'],current_limit=m['lim'],house_voltage_indices=m['hi']))
    savecsv(out,'points.csv',rows);savecsv(out,'summary.csv',summ);savecsv(out,'robustness.csv',rob);savecsv(out,'comparison.csv',comp);savecsv(out,'witnesses.csv',wit)
    out.finish(dict(stage='ER56A_FIXED_DISPATCH_SOURCE_TAP_STRESS',label=label,topology=top,hypothesis=hyp,sample_hours=N,common_fixture_hours=59,logical_rows=len(q),nominal_reuse=nominal,stress_reuse=reuse,new_AC=new_ac,new_nonconverged=bad_new,logical_nonconverged=bad_logical,dss_witnesses=len(wit),new_LP=0,source_pu=[.97,1.,1.03],tap_positions=[-1,0,1],fixed_dispatch=True,annual_robustness_claim=False,actual_tap_control_claim=False))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();main(x.label,x.top,x.hyp)
