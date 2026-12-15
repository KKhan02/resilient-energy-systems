"""ER55b archive audit, targeted MST gap, and independent energy investigations."""
import argparse
from er55bc_common import *
def audit(label):
    f=verify_fixture();raw,r,d=pilot(label);s=readcsv(raw['summary.csv']);w=readcsv(raw['witnesses.csv'])
    check(len(d)==4248 and len(s)==72 and len(w)==36,'audit population')
    check(not d.duplicated(['topology','hypothesis','policy','placement','hour']).any(),'duplicate points')
    for col,limit in [('v_error_v',.12),('angle_error_deg',.05),('primary_error_va',2),('neutral_gauge_error_v',.12),('balance_error_w',2)]:
        check(np.isfinite(w[col]).all() and (w[col]<=limit+1e-10).all(),'witness '+col)
    checks=[];used=0
    fixtures={(int(x.hour),x.policy):x for x in f.itertuples(index=False)}
    for top in ('STAR','MST','H3'):
      for hyp in HYP:
        m=geometry(label,top,hyp);z=asdata(raw[top+'_'+hyp+'.npz']);a=z['rows'];v=z['voltage_v'];i=z['current_a']
        np.testing.assert_array_equal(z['columns'],('hour','sec_injection_kw','H04_injection_kw','H28_injection_kw')+KEYS)
        for k in ('voltage_keys','current_keys'):np.testing.assert_array_equal(z[k],m['vk' if k=='voltage_keys' else 'ik'])
        near(z['voltage_base'],m['vb']);near(z['current_limit'],m['lim']);np.testing.assert_array_equal(z['house_voltage_indices'],m['hi'])
        check(np.isfinite(a).all() and np.isfinite(v).all() and np.isfinite(i).all(),'array finite')
        near(a[:,4],(v[:,m['hi']]/120).min(axis=1));near(a[:,5],(v[:,m['hi']]/120).max(axis=1))
        near(a[:,6],(v/m['vb']).min(axis=1));near(a[:,7],(v/m['vb']).max(axis=1));near(a[:,13],(i-m['lim']).max(axis=1))
        near(a[:,11],a[:,17]+a[:,18]+a[:,19])
        check((abs((a[:,10]-m['dm'][a[:,0].astype(int)]+a[:,1:4].sum(axis=1))*1000-a[:,11])<=2).all(),'binary energy balance')
        idx={tuple(x[:4]):j for j,x in enumerate(a)};check(len(idx)==len(a),'unique array keys')
        q=d[(d.topology==top)&(d.hypothesis==hyp)];seen=set()
        for x in q.itertuples(index=False):
            near(x.gross_kw,m['dm'][x.hour]);ff=fixtures[x.hour,x.policy];near([x.p_a_kw,x.p_b_kw],[ff.p_a_kw,ff.p_b_kw])
            na,nb=PLACES[x.placement];check((na,nb)==(x.bank_a_node,x.bank_b_node),'placement')
            if x.evidence.startswith('GRID_ARCHIVE'):
                if x.evidence=='GRID_ARCHIVE_MISSING':check(m['parent'] is None and pd.isna(x.strict_fail),'missing scope')
                else:
                    par=m['parent'];check(par is not None,'signed grid parent')
                    near([getattr(x,k) for k in KEYS],par['metrics'][x.hour]);near([x.strict_fail,x.engineering_fail],par['flags'][x.hour,:2])
                continue
            k=injkey(x.hour,x.p_a_kw,x.p_b_kw,na,nb);j=idx.get(k)
            check(j is not None,'point to binary key');seen.add(j)
            near([getattr(x,k) for k in KEYS],a[j,4:])
            near([x.strict_fail,x.engineering_fail,x.device_fail],flags(a[j,4:],v[j],x.p_a_kw,x.p_b_kw,na,nb,m['vi']))
        check(len(seen)==len(a),'all binary states used');used+=len(a)
        checks.append(dict(topology=top,hypothesis=hyp,unique_binary_states=len(a),logical_rows=len(q),unknown=int(q.strict_fail.isna().sum())))
    check(used==r['new_AC']==2691,'unique solves')
    for x in s.itertuples(index=False):
        q=d[(d.topology==x.topology)&(d.hypothesis==x.hypothesis)&(d.policy==x.policy)&(d.placement==x.placement)]
        check(len(q)==x.hours and q.strict_fail.notna().sum()==x.known_classification_hours and q.strict_fail.sum()==x.strict_adverse and q.engineering_fail.sum()==x.engineering_adverse,'summary parity')
        near(q.loss_w.sum()/1000,x.sample_loss_kwh)
    out=Output('er55b-audit-'+label);savecsv(out,'summary.csv',checks)
    out.finish(dict(stage='ER55B_BINARY_AUDIT',label=label,logical_rows=len(d),unique_binary_states=used,witnesses=len(w),unknown=int(d.strict_fail.isna().sum()),new_AC=0,new_LP=0))
def outage(hw,reserve):
    out=Output('er55b-outage-'+hw+'-R'+str(round(reserve*100)));summary=[];data={};count=0;durations=(24,72,168,336)
    for policy in ('EQUAL_SHARED','GROUP_LOCAL'):
      A,B,d,e,pv,cap,chmax,dismax=trajectory(hw,reserve,policy)
      data[policy+'_normal_a']=A;data[policy+'_normal_b']=B
      for resource in ('PV','NO_PV'):
        sa=A[:,0].copy();sb=B[:,0].copy();ens=np.zeros(8760);gross=np.zeros(8760);un=np.zeros(8760);first=np.full(8760,-1.);ix=np.arange(8760)
        for k in range(1,337):
            n=8761-k;ix=ix[:n];sa=sa[:n];sb=sb[:n];ens=ens[:n];gross=gross[:n];un=un[:n];first=first[:n];t=ix+k-1
            sol=pv[t] if resource=='PV' else np.zeros(n)
            aa=step(sa,sol,d[t],cap,.2,chmax,dismax);bb=step(sb,sol,e[t],cap,.2,chmax,dismax)
            sa,sb=aa[0],bb[0];short=np.maximum(0,aa[6])+np.maximum(0,bb[6]);bad=short>1e-8
            ens+=short;gross+=d[t]+e[t];un+=bad;first=np.where((first<0)&bad,k-1,first)
            if k not in durations:continue
            check(np.isfinite(ens).all() and (ens<=gross+1e-8).all() and (sa>=.2*cap-1e-8).all() and (sb>=.2*cap-1e-8).all(),'outage physical bounds')
            data[policy+'_'+resource+'_'+str(k)]=np.column_stack([gross,ens,un,first,sa,sb])
            count+=n;summary.append(dict(hardware=hw,reserve=reserve,policy=policy,resource=resource,duration_h=k,events=n,mean_ens_kwh=ens.mean(),p95_ens_kwh=np.quantile(ens,.95),max_ens_kwh=ens.max(),full_service_events=int((ens<=1e-8).sum()),mean_demand_kwh=gross.mean()))
    check(count==4*sum(8761-k for k in durations),'outage population')
    out.save('events.npz',npz(timestamp=CLOCK,normal_columns=np.array(['soc_start','soc_end','served_ac','direct_dc','charge_dc','discharge_dc','curtail_dc','grid_import']),event_columns=np.array(['demand','ens','unserved_hours','first_unserved_offset','soc_a_end','soc_b_end']),**data))
    savecsv(out,'summary.csv',summary);out.finish(dict(stage='ER55B_CONDITIONAL_BANK_OUTAGES',hardware=hw,reserve=reserve,events=count,conditional_energy_only=True,actual_island_claim=False,new_AC=0,new_LP=0))
def finance():
    s=readcsv(signed(ENERGY+'summary.csv',S_SHA));factor=(1-1.06**-25)/.06;rows=[]
    for policy in ('EQUAL_SHARED','GROUP_LOCAL'):
      for reserve in (.2,.4,.6):
        a,b=[s[(s.hardware==h)&(s.policy==policy)&(s.reserve==reserve)].iloc[0] for h in ('P18_B4','P27_B5')]
        delta=a.import_proxy_kwh-b.import_proxy_kwh
        rows.append(dict(policy=policy,reserve=reserve,avoided_import_kwh=delta,annual_historical_usd=.29*delta,pv_headroom_usd=.29*delta*factor,extra_pv_kwp=b.pv_kwp-a.pv_kwp,extra_battery_kwh=b.battery_kwh-a.battery_kwh,extra_curtail_dc_kwh=b.curtail_dc_kwh-a.curtail_dc_kwh))
    out=Output('er55b-finance');savecsv(out,'summary.csv',rows)
    out.finish(dict(stage='ER55B_ENERGY_COST_HEADROOM',cases=len(rows),historical_price=.29,discount=.06,years=25,actual_tariff_or_npv_claim=False,new_AC=0,new_LP=0))
def gap():
    raw,r,d=pilot('PF95_L16');out=Output('er55b-gap-MST');rows=[];w=[];new=0;compact=0
    for hyp in HYP:
        m=geometry('PF95_L16','MST',hyp);q=d[(d.topology=='MST')&(d.hypothesis==hyp)]
        check(m['parent'] is None,'gap parent must be absent')
        hours=sorted(q.hour.unique());check(len(hours)==59,'gap coverage')
        old=readcsv(m['raw']['witnesses.csv']);old=old[(old.scope=='B_NETWORK')&(old.site=='B_G0329_S1')&(old.label=='PF95_L16')&(old.topology=='MST')&(old.hypothesis==hyp)&(old.rating_kva==10)&(old.fixture=='PEAK_NOMINAL')]
        check(len(old)==1,'compact peak');peak=int(m['dm'].argmax());v=[];i=[];ar=[];checked=False
        for t in hours:
            if t==peak:
                o=old.iloc[0];check(o.status=='PASS' and o.timestamp==CLOCK[t],'peak identity');near(o.gross_kw,m['dm'][t])
                rows.append(dict(hypothesis=hyp,hour=t,evidence='SIGNED_COMPACT_PEAK',strict_fail=int(o.strict_adverse),engineering_fail=int(o.reference_engineering_adverse),loss_w=float(o.loss_w)));compact+=1;continue
            a,vs,ii,ww=state(m,t,0.,0.,'sec','sec',not checked);new+=1
            if ww is not None:w.append(dict(hypothesis=hyp,hour=t,**ww));checked=True
            sf,ef=classify(a,a[9]>1e-8);ar.append([t,*a]);v.append(vs);i.append(ii)
            rows.append(dict(hypothesis=hyp,hour=t,evidence='FRESH_TARGETED_REPLAY',strict_fail=int(sf),engineering_fail=int(ef),loss_w=a[7]))
        out.save(hyp+'.npz',npz(rows=np.array(ar),columns=np.array(('hour',)+KEYS),voltage_v=np.array(v),current_a=np.array(i),voltage_keys=m['vk'],voltage_base=m['vb'],current_keys=m['ik'],current_limit=m['lim']))
    check(new+compact==177 and len(rows)==177 and len(w)==3,'targeted gap population')
    savecsv(out,'summary.csv',rows);savecsv(out,'witnesses.csv',w)
    out.finish(dict(stage='ER55B_MST_TARGETED_REPLACEMENT',original_artifact_recovered=False,logical_baseline_states=177,compact_reuse=compact,new_AC=new,new_LP=0,nonconverged=0,star_replayed=False))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['audit','gap','outage','finance']);a.add_argument('args',nargs='*');x=a.parse_args()
    if x.mode=='audit':audit(*x.args)
    elif x.mode=='gap':gap()
    elif x.mode=='finance':finance()
    elif x.mode=='outage':outage(x.args[0],int(x.args[1])/100)
