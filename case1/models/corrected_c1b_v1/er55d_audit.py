"""ER55d archive-only qualification and larger-bank electrical screening."""
import argparse
from er55bc_common import *
PARENT='case1/studies/architecture_comparison/outputs/er55bc_campaign/pipeline_3201486512/'
SOURCE='a82377c10ac9492603c11e5f96354a43579019bd'
MANIFESTS={
    "er55c-annual-PF98_L10-STAR-ID_ALTERNATE": "d236b036dc6ee4eee367f7a19251ffb3ab38bc78ef085fedf4ef42a9a74e4e4d",
    "er55c-annual-PF98_L10-STAR-DISTANCE_ALTERNATE": "d22222137bdd2f137b1d8442e824492a379fe3aff85b4ff801a6e25ab74e1c3c",
    "er55c-annual-PF98_L10-STAR-DISTANCE_BLOCK": "cf0a6eeb44194c0026215f7b4d5d12feea3af1ebbb89c561449bfabe3602dd9f",
    "er55c-annual-PF98_L10-MST-ID_ALTERNATE": "406b7e39fb164cd76eeff01780fc347803c7cc81ed82a46003a49b5f7026c76f",
    "er55c-annual-PF98_L10-MST-DISTANCE_ALTERNATE": "ba24d4df723f850d050674cadac6fa220cf9625ed70a66fe05e85f3ea2dc8cae",
    "er55c-annual-PF98_L10-MST-DISTANCE_BLOCK": "c08dd81ffa448b49be2c960daadc53581336727daf9a3b6297629474844d8a42",
    "er55c-annual-PF98_L10-H3-ID_ALTERNATE": "5406788d4c242599898acce97145c7402dbb4cacfb663c9b37bcd05a2d4bbdb9",
    "er55c-annual-PF98_L10-H3-DISTANCE_ALTERNATE": "039d039934059b8314fa3a0c69d431050170289887c4714aca788bb2c661ca6a",
    "er55c-annual-PF98_L10-H3-DISTANCE_BLOCK": "a7d981cc7c0fd3995fb610fe796f163555f6164b5fee78ad6081424c270adc78",
    "er55c-annual-PF95_L16-H3-ID_ALTERNATE": "0e60b2c1d0e655ac5d0aff6dc7a525d48a911d3e23c21b5e1273932b9affac16",
    "er55c-annual-PF95_L16-H3-DISTANCE_ALTERNATE": "fec379a48aa261e8a54de853ca534677e0a9eb6fa5593803e11bbeef449f4140",
    "er55c-annual-PF95_L16-H3-DISTANCE_BLOCK": "ba1fe12a07b6e3f6966d3d83a0b37a059e6a822b2ff8d3040ef9014943024563",
    "er55b-gap-MST": "780cee83fcec5d1f64055981d12c75a6e4f6247364f4938082f0e9d162c30529",
    "er55b-finance": "d5fc35d9bc566720f2b1e3b6cb299bbfb1d0625d3edb9378a7dfe13ff960ba86",
    "er55b-outage-P18_B4-R20": "5ff663f5a463947c6303512a5cd07376d4727ed64309d61a6b4b295584f180b5",
    "er55b-outage-P18_B4-R40": "85456421e5fea555fb95e1b8b6607a127351e7b65918d124226c51b73b690e22",
    "er55b-outage-P18_B4-R60": "f66c7bcc3093e5321887ca9da98c2d12f5f65cd935d36bcd1b0f3580d70b8bec",
    "er55b-outage-P27_B5-R20": "bdbae233c5e66e8d2c9dec6de5cc094c8214faa493f1173d43d7c6521e78b083",
    "er55b-outage-P27_B5-R40": "5f3ad27c47da35eb703faec6a607009981107fe9ff5719f80aa7752db0253dd6",
    "er55b-outage-P27_B5-R60": "82d0d9f4ed49ca872ec908718819927cde989877ea2301a8a6a5ce420155ee96"
}
def parent_archive(mode,count):
    raw,r=archive(PARENT+mode+'/',MANIFESTS[mode],count)
    check(r['pipeline']=='3201486512' and r['source_commit']==SOURCE,'parent producer identity')
    return raw,r
def same(a,b,tol=1e-8):
    np.testing.assert_allclose(a,b,rtol=0,atol=tol,equal_nan=True)
def annual_audit(label,top,hyp):
    mode='er55c-annual-'+label+'-'+top+'-'+hyp
    raw,r=parent_archive(mode,7)
    check(r['logical_rows']==35040 and r['nonconverged']==0,'annual receipt')
    s=readcsv(raw['summary.csv']);w=readcsv(raw['witnesses.csv'])
    check(len(s)==4 and len(w)==4,'annual population')
    m=geometry(label,top,hyp);par=m['parent'];pr,_,pt=pilot(label)
    z=asdata(pr[top+'_'+hyp+'.npz']);idx={tuple(x[:4]):j for j,x in enumerate(z['rows'])}
    A,B,d,e,pv,cap,chmax,dismax=trajectory('P18_B4',.2,'EQUAL_SHARED')
    near(d+e,m['dm']);results=[];fbase=None
    for place,(na,nb) in PLACES.items():
        q=asdata(raw[place+'.npz']);a=q['metrics'];v=q['voltage_v'];i=q['current_a'];f=q['flags'];ev=q['evidence'];pa=q['p_a_kw'];pb=q['p_b_kw']
        np.testing.assert_array_equal(q['timestamp'],CLOCK);np.testing.assert_array_equal(q['metric_keys'],KEYS)
        for k,mk in [('voltage_keys','vk'),('current_keys','ik'),('house_voltage_indices','hi')]:np.testing.assert_array_equal(q[k],m[mk])
        near(q['voltage_base'],m['vb']);near(q['current_limit'],m['lim']);near(q['gross_kw'],m['dm'])
        near(pa,A[:,2],2e-7);near(pb,B[:,2],2e-7);near(q['soc_a_start'],A[:,0],2e-7);near(q['soc_b_start'],B[:,0],2e-7)
        check(a.shape==(8760,len(KEYS)) and f.shape==(8760,3) and np.isin(ev,[1,2,3]).all(),'shape/evidence')
        check(np.isfinite(a[:,:9]).all() and (pa>=0).all() and (pb>=0).all(),'finite/commands')
        grid=ev==1;der=~grid
        np.testing.assert_array_equal(grid,(pa==0)&(pb==0))
        same(a[grid],par['metrics'][grid]);same(v[grid],par['voltage_v'][grid]);same(i[grid],par['current_a'][grid])
        np.testing.assert_array_equal(f[grid,:2],par['flags'][grid,:2]);check((f[grid,2]==0).all(),'grid device')
        check(np.isfinite(a[der]).all() and np.isfinite(v[der]).all() and np.isfinite(i[der]).all(),'DER arrays finite')
        vv=v[der];ii=i[der];aa=a[der]
        near(aa[:,0],(vv[:,m['hi']]/120).min(axis=1));near(aa[:,1],(vv[:,m['hi']]/120).max(axis=1));near(aa[:,2],(vv/m['vb']).min(axis=1));near(aa[:,3],(vv/m['vb']).max(axis=1));near(aa[:,9],(ii-m['lim']).max(axis=1))
        near(aa[:,7],aa[:,13]+aa[:,14]+aa[:,15])
        check((abs((a[:,6]-m['dm']+pa+pb)*1000-a[:,7])<=2).all(),'balance')
        for t in np.flatnonzero(der):
            near(f[t],flags(a[t],v[t],pa[t],pb[t],na,nb,m['vi']))
            if ev[t]==2:
                j=idx[injkey(t,pa[t],pb[t],na,nb)];near(a[t],z['rows'][j,4:]);near(v[t],z['voltage_v'][j]);near(i[t],z['current_a'][j])
        ss=s[s.placement==place].iloc[0]
        near([f[:,0].sum(),f[:,1].sum(),f[:,2].sum(),a[:,7].sum()/1000,a[:,6].sum(),(ev==1).sum(),(ev==2).sum(),(ev==3).sum()],[ss.strict_adverse,ss.engineering_adverse,ss.device_adverse_known,ss.solved_loss_kwh,ss.solved_pcc_import_kwh,ss.grid_reuse,ss.pilot_reuse,ss.new_AC],1e-7)
        if fbase is None:fbase=f.copy()
        results.append(dict(placement=place,hours=8760,strict_adverse=int(f[:,0].sum()),engineering_adverse=int(f[:,1].sum()),strict_rescued=int(((fbase[:,0]==1)&(f[:,0]==0)).sum()),strict_introduced=int(((fbase[:,0]==0)&(f[:,0]==1)).sum()),engineering_rescued=int(((fbase[:,1]==1)&(f[:,1]==0)).sum()),engineering_introduced=int(((fbase[:,1]==0)&(f[:,1]==1)).sum()),loss_kwh=float(a[:,7].sum()/1000)))
    out=Output('er55d-annual-audit-'+label+'-'+top+'-'+hyp);savecsv(out,'summary.csv',results)
    out.finish(dict(stage='ER55D_ANNUAL_ARCHIVE_AUDIT',logical_rows=35040,source_manifest=MANIFESTS[mode],new_AC=0,new_LP=0))
def outage_audit(hw,rr):
    mode='er55b-outage-'+hw+'-R'+str(rr);raw,r=parent_archive(mode,3);z=asdata(raw['events.npz']);s=readcsv(raw['summary.csv'])
    np.testing.assert_array_equal(z['timestamp'],CLOCK);check(len(s)==16,'summary count');rows=[];count=0
    for pol in ('EQUAL_SHARED','GROUP_LOCAL'):
      A,B,d,e,pv,cap,chmax,dismax=trajectory(hw,rr/100,pol)
      near(A,z[pol+'_normal_a'],2e-7);near(B,z[pol+'_normal_b'],2e-7)
      for res in ('PV','NO_PV'):
        prev=None
        for dur in (24,72,168,336):
            a=z[pol+'_'+res+'_'+str(dur)];n=8761-dur
            check(a.shape==(n,6) and np.isfinite(a).all(),'event shape')
            gross=np.r_[0,np.cumsum(d+e)];near(a[:,0],gross[dur:]-gross[:-dur],2e-7)
            check((a[:,1]>=-1e-8).all() and (a[:,1]<=a[:,0]+1e-8).all() and (a[:,2]>=0).all() and (a[:,2]<=dur).all() and (a[:,4:]>=cap*.2-1e-8).all() and (a[:,4:]<=cap+1e-8).all(),'event bounds')
            if prev is not None:check((a[:,1]>=prev[:n,1]-1e-8).all(),'prefix monotonicity')
            prev=a
            ss=s[(s.policy==pol)&(s.resource==res)&(s.duration_h==dur)].iloc[0]
            near([n,a[:,1].mean(),np.quantile(a[:,1],.95),a[:,1].max(),(a[:,1]<=1e-8).sum(),a[:,0].mean()],[ss.events,ss.mean_ens_kwh,ss.p95_ens_kwh,ss.max_ens_kwh,ss.full_service_events,ss.mean_demand_kwh],1e-7)
            for start in sorted(set([0,n//2,n-1,int(a[:,1].argmax())])):
                sa,sb=A[start,0],B[start,0];ens=un=0.;first=-1
                for j in range(dur):
                    t=start+j;sol=pv[t] if res=='PV' else 0.
                    aa=step(sa,sol,d[t],cap,.2,chmax,dismax);bb=step(sb,sol,e[t],cap,.2,chmax,dismax)
                    sa,sb=aa[0],bb[0];short=max(0,aa[6])+max(0,bb[6]);ens+=short
                    if short>1e-8:
                        un+=1
                        if first<0:first=j
                near([ens,un,first,sa,sb],a[start,1:],2e-7)
            rows.append(dict(policy=pol,resource=res,duration_h=dur,events=n,mean_ens_kwh=a[:,1].mean(),full_service_events=int((a[:,1]<=1e-8).sum())))
            count+=n
    check(count==r['events'],'event count')
    out=Output('er55d-outage-audit-'+hw+'-R'+str(rr));savecsv(out,'summary.csv',rows)
    out.finish(dict(stage='ER55D_OUTAGE_ARCHIVE_AUDIT',events=count,source_manifest=MANIFESTS[mode],new_AC=0,new_LP=0))
def gap_audit():
    raw,r=parent_archive('er55b-gap-MST',6);s=readcsv(raw['summary.csv']);pr,_,d=pilot('PF95_L16')
    check(len(s)==177 and not s.duplicated(['hypothesis','hour']).any(),'gap keys')
    q=d[d.topology=='MST'].copy();unknown=int(q.strict_fail.isna().sum())
    check(unknown==324,'MST unknown')
    q=q.merge(s[['hypothesis','hour','strict_fail','engineering_fail','loss_w']].rename(columns={k:'repaired_'+k for k in ('strict_fail','engineering_fail','loss_w')}),on=['hypothesis','hour'],validate='many_to_one')
    mask=q.strict_fail.isna();check((q.loc[mask,'p_a_kw']==0).all() and (q.loc[mask,'p_b_kw']==0).all(),'only zero injection unknown')
    for k in ('strict_fail','engineering_fail','loss_w'):q.loc[mask,k]=q.loc[mask,'repaired_'+k]
    q['baseline_evidence']='FRESH_TARGETED_OR_COMPACT';q['placement_evidence']=np.where(mask,'REPAIRED_ZERO',q.evidence)
    rows=[]
    for (hyp,pol,place),g in q.groupby(['hypothesis','policy','placement']):
        check(len(g)==59 and g.strict_fail.notna().all(),'complete MST sample')
        rows.append(dict(hypothesis=hyp,policy=pol,placement=place,hours=len(g),strict_adverse=int(g.strict_fail.sum()),engineering_adverse=int(g.engineering_fail.sum()),strict_rescued_vs_grid=int(((g.repaired_strict_fail==1)&(g.strict_fail==0)).sum()),strict_introduced_vs_grid=int(((g.repaired_strict_fail==0)&(g.strict_fail==1)).sum()),loss_kwh=float(g.loss_w.sum()/1000)))
    out=Output('er55d-gap-audit');savecsv(out,'summary.csv',rows);savecsv(out,'points.csv',q)
    out.finish(dict(stage='ER55D_MST_GAP_RECONCILIATION',restored_logical_rows=unknown,star_unknown_held=324,baseline_states=len(s),new_AC=0,new_LP=0,original_artifact_recovered=False))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['annual','outage','gap']);a.add_argument('args',nargs='*');x=a.parse_args()
    if x.mode=='annual':annual_audit(*x.args)
    elif x.mode=='outage':outage_audit(x.args[0],int(x.args[1]))
    else:gap_audit()
