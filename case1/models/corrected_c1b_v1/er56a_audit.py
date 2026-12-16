"""ER56a exact archive audit and matched economic marginal value; no new AC."""
import argparse
from er55e_annual import *
from er55e_recover import REG
EBASE='case1/studies/architecture_comparison/outputs/er55e_campaign/pipeline_3206507896/'
EPINS={
    "er55e-annual-PF98_L10-STAR-ID_ALTERNATE": "30b9b3e10f97849f0acaf8a3f5d57a7d75fae991b87bcaa73fb4e58028bf27ae",
    "er55e-annual-PF98_L10-STAR-DISTANCE_ALTERNATE": "e4f432edad3743a1d5a64b07c6860e0953426a53db9efa1680a3fa47727666c1",
    "er55e-annual-PF98_L10-STAR-DISTANCE_BLOCK": "0ed7e864af294155cc1cb06ca72b9d67615aa7fe55ed0010bcc5362adbe105de",
    "er55e-annual-PF98_L10-MST-ID_ALTERNATE": "73d0fb06ce8c9d8043522ad50098ddb756247280f54f5426715d7ba50bf9769d",
    "er55e-annual-PF98_L10-MST-DISTANCE_ALTERNATE": "8a2eb2154170f3e452483f746882c31e9da40ab800442f23ffea91d75b4b41fc",
    "er55e-annual-PF98_L10-MST-DISTANCE_BLOCK": "628419885b5f90216cd184fe65daf508892bd3df21b158da747c0607a9369f3b",
    "er55e-annual-PF98_L10-H3-ID_ALTERNATE": "c88162ea4df45f134ab35c7552d9dc5a2a82a0c6f67b71da335f466654f988c7",
    "er55e-annual-PF98_L10-H3-DISTANCE_ALTERNATE": "a4515f7cde7c3f8221d47419d510ca411db4f839986312735afcec6d27e4da4c",
    "er55e-annual-PF98_L10-H3-DISTANCE_BLOCK": "f84925144bcf9d54040f4cdc6709a22f54b2e26968c1a1669b8c7bac6385358f",
    "er55e-annual-PF95_L16-H3-ID_ALTERNATE": "272f8d4df6d22e9519e9c9b07a16ad28b94e27c6e1de9902e34e72589214c4c6",
    "er55e-annual-PF95_L16-H3-DISTANCE_ALTERNATE": "47ef309c9cc978027917d79236caf5628afe454f353f19aec7ed26c259a9e496",
    "er55e-annual-PF95_L16-H3-DISTANCE_BLOCK": "6dcef68711e91afad5f78bf9efdf3e06d823744950e9d9f83ba5358d75f0a2bb"
}
EREC={'er55d-p27-PF98_L10-STAR-ID_ALTERNATE':'03bf0e5507d43a06297316b2b02d694564dfa4db48e08b275c90c8adfc7eb9f9','er55d-p27-PF98_L10-H3-DISTANCE_BLOCK':'6118395af764b5c5c080668801432c95241db24c2dda54e44b897fc62df10cdd','er55d-p27-PF95_L16-H3-DISTANCE_ALTERNATE':'dfbf62bacbf128e50a9a02d84f952fb5528e2c9e4c19874d4bf1ee569a30b9f3'}
ESOURCE='69abf9115c83107c2a4a126010f91b19670bfa94'
def larger_archive(label,top,hyp):
    mode='er55e-annual-'+label+'-'+top+'-'+hyp
    raw,r=archive(EBASE+mode+'/',EPINS[mode],8)
    check(r['pipeline']=='3206507896' and r['source_commit']==ESOURCE and r['logical_rows']==35040 and r['pilot_audited_rows']==1416 and r['nonconverged']==0,'P27 annual producer')
    return raw,r
def published_pilot(mode):
    if mode in P27_PINS:
        raw,r=archive(P27_BASE+mode+'/',P27_PINS[mode],5)
        check(r['pipeline']=='3204089996' and r['source_commit']=='c19d1cdce4a9f7e7de2f3592e9d02fc756f5e09e','original pilot')
    elif mode in EREC:
        raw,rec=archive(EBASE+'er55e-recover-'+mode.removeprefix('er55d-')+'/',EREC[mode],6)
        check(rec['pipeline']=='3206507896' and rec['source_commit']==ESOURCE and rec['original_mode']==mode and not rec['scientific_replay'],'recovery producer')
        raw.pop('receipt.json');raw['receipt.json']=raw.pop('producer_receipt.json')
        check(set(raw)==set(REG[mode]['members']),'original scope')
        for n,v in raw.items():check(pub.sha(v)==REG[mode]['members'][n]['sha256'] and len(v)==REG[mode]['members'][n]['bytes'],'original trace byte')
        r=json.loads(raw['receipt.json']);check(r==REG[mode]['receipt'],'original receipt')
    else:
        check(mode==MISSING,'unregistered pilot')
        raw,r=archive('case1/studies/architecture_comparison/outputs/er55d_campaign/pipeline_3206507896/'+mode+'/','8fd54b968a689db99d76ad4ed4bb73cd7dcbc7ab94742b31095faa73679c3247',5)
        check(r['pipeline']=='3206507896' and r['source_commit']==ESOURCE,'new pilot')
    check(r['logical_rows']==1416 and r['nonconverged']==0,'pilot receipt')
    return raw,r
def audit_annual(label,top,hyp):
    m,cache,prev=cache_inputs(label,top,hyp)
    raw,r=larger_archive(label,top,hyp);s=readcsv(raw['summary.csv']);w=readcsv(raw['witnesses.csv'])
    check(len(s)==4 and len(readcsv(raw['pilot_audit.csv']))==24,'annual population')
    mode='er55d-p27-'+label+'-'+top+'-'+hyp
    pr,prec=published_pilot(mode)
    check(pub.sha(pr['receipt.json'])==r['pilot_receipt_sha256'],'exact pilot provenance')
    pz=asdata(pr['new_states.npz']);check(len(pz['rows'])==prec['new_AC'],'pilot physical state count')
    for j,x in enumerate(pz['rows']):
        k=tuple(x[:4]);check(k not in cache,'pilot new state');cache[k]=(x[4:],pz['voltage_v'][j],pz['current_a'][j],4)
    for col,lim in [('v_error_v',.12),('angle_error_deg',.05),('primary_error_va',2),('neutral_gauge_error_v',.12),('balance_error_w',2)]:
        check(np.isfinite(w[col]).all() and (w[col]<=lim+1e-10).all(),'witness '+col)
    A,B,d,e,pv,cap,chmax,dismax=trajectory('P27_B5',.2,'EQUAL_SHARED');near(d+e,m['dm'])
    par=m['parent'];outrows=[];total_new=0;total=0
    for place,(na,nb) in PLACES.items():
        z=asdata(raw[place+'.npz']);a=z['metrics'];v=z['voltage_v'];i=z['current_a'];f=z['flags'];ev=z['evidence'];pa=z['p_a_kw'];pb=z['p_b_kw']
        np.testing.assert_array_equal(z['timestamp'],CLOCK);np.testing.assert_array_equal(z['metric_keys'],KEYS)
        for k,mk in [('voltage_keys','vk'),('current_keys','ik'),('house_voltage_indices','hi')]:np.testing.assert_array_equal(z[k],m[mk])
        near(z['voltage_base'],m['vb']);near(z['current_limit'],m['lim']);near(z['gross_kw'],m['dm'])
        near(pa,A[:,2],2e-7);near(pb,B[:,2],2e-7);near(z['soc_a_start'],A[:,0],2e-7);near(z['soc_b_start'],B[:,0],2e-7)
        check(a.shape==(8760,len(KEYS)) and f.shape==(8760,3) and np.isin(ev,[1,2,3,4,5,7]).all(),'shape/evidence')
        grid=ev==1;der=~grid;np.testing.assert_array_equal(grid,(pa==0)&(pb==0))
        same(a[grid],par['metrics'][grid]);same(v[grid],par['voltage_v'][grid]);same(i[grid],par['current_a'][grid])
        np.testing.assert_array_equal(f[grid,:2],par['flags'][grid,:2]);check((f[grid,2]==0).all(),'grid device')
        check(np.isfinite(a[der]).all() and np.isfinite(v[der]).all() and np.isfinite(i[der]).all(),'DER finite')
        aa=a[der];vv=v[der];ii=i[der]
        near(aa[:,0],(vv[:,m['hi']]/120).min(axis=1));near(aa[:,1],(vv[:,m['hi']]/120).max(axis=1));near(aa[:,2],(vv/m['vb']).min(axis=1));near(aa[:,3],(vv/m['vb']).max(axis=1));near(aa[:,9],(ii-m['lim']).max(axis=1));near(aa[:,7],aa[:,13]+aa[:,14]+aa[:,15])
        check((abs((a[:,6]-m['dm']+pa+pb)*1000-a[:,7])<=2).all(),'balance')
        for t in np.flatnonzero(der):
            near(f[t],flags(a[t],v[t],pa[t],pb[t],na,nb,m['vi']))
            key=injkey(t,pa[t],pb[t],na,nb);typ=int(ev[t])
            if typ==5:
                check(key not in cache,'new state must not duplicate');cache[key]=(a[t],v[t],i[t],7);total_new+=1
            else:
                aa0,v0,i0,typ0=cache[key];check(typ==typ0,'reuse type');near(a[t],aa0);near(v[t],v0);near(i[t],i0)
        old=prev[place];f0=old['flags'];ss=s[s.placement==place].iloc[0]
        resc=int(((f0[:,0]==1)&(f[:,0]==0)).sum());intro=int(((f0[:,0]==0)&(f[:,0]==1)).sum())
        near([f[:,0].sum(),f[:,1].sum(),f[:,2].sum(),resc,intro,a[:,7].sum()/1000,a[:,6].sum(),old['metrics'][:,7].sum()/1000,old['metrics'][:,6].sum()],[ss.strict_adverse,ss.engineering_adverse,ss.device_adverse_known,ss.strict_rescued_vs_P18,ss.strict_introduced_vs_P18,ss.solved_loss_kwh,ss.solved_pcc_import_kwh,ss.p18_loss_kwh,ss.p18_pcc_import_kwh],1e-7)
        for typ,col in [(1,'grid_reuse'),(2,'p18_pilot_reuse'),(3,'p18_annual_reuse'),(4,'p27_pilot_reuse'),(5,'new_AC'),(7,'new_reuse')]:check(int((ev==typ).sum())==ss[col],'evidence count')
        delta=float(old['metrics'][:,6].sum()-a[:,6].sum())
        outrows.append(dict(label=label,topology=top,hypothesis=hyp,placement=place,hours=8760,p18_strict=int(f0[:,0].sum()),p27_strict=int(f[:,0].sum()),p27_engineering=int(f[:,1].sum()),p27_device=int(f[:,2].sum()),strict_rescued=resc,strict_introduced=intro,p18_import_kwh=float(old['metrics'][:,6].sum()),p27_import_kwh=float(a[:,6].sum()),avoided_import_kwh=delta,p18_loss_kwh=float(old['metrics'][:,7].sum()/1000),p27_loss_kwh=float(a[:,7].sum()/1000),annual_historical_usd=.29*delta,discounted_energy_only_headroom_usd=.29*delta*(1-1.06**-25)/.06))
        total+=8760
    check(total==35040 and total_new==r['new_AC'],'receipt accounting')
    out=Output('er56a-audit-'+label+'-'+top+'-'+hyp);savecsv(out,'summary.csv',outrows)
    out.finish(dict(stage='ER56A_P27_ANNUAL_ARCHIVE_AUDIT',logical_rows=total,matched_p18_rows=total,verified_original_new_states=total_new,source_manifest=EPINS['er55e-annual-'+label+'-'+top+'-'+hyp],historical_cost_only=True,new_AC=0,new_LP=0))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('top',choices=['STAR','MST','H3']);a.add_argument('hyp',choices=HYP);x=a.parse_args();audit_annual(x.label,x.top,x.hyp)
