"""ER5.4g matched continuous annual supervisory RELEASE.
Nominal source and tap; fixed signed hardware, geometry, demand, PV and terminals.
HOLD comparator is read from existing signed annual evidence. No island/firmware claim.
"""
import argparse,io,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from case1.workflows import runner_signed_publication_v1 as pub
from er53f_combined import (ROOT,LABELS,TRUNKS,ident,load_sources,case_spec,loads,solve,compare,metrics,COMMON,MODEL,DEV,RESERVES,annual_energy,archive,near,readcsv,BASE,MANIFESTS,D,DH,baseline,common_d,classify)
from er53h_reclassification import flags,G,GH
from er53c_chronology import caps,CAP,ETA,EB
from course_release_search import choose,selftest
from wp1_overnight import npz
E='case1/studies/architecture_comparison/outputs/er54e_release_pilot/pipeline_3196639145/'
EH='b7eba8ea2a0d4894681d07a318c4761870e2c21f5aef972324bc961529e1a636'
F='case1/studies/architecture_comparison/outputs/er54f_engineering_release/pipeline_3196702851/'
FH='8c240e632653d44c42c495820297fb3e72e0096011612710dd6e6b9e6b7aea58'
HYP='DISTANCE_ALTERNATE'
POLICIES=('STRICT_RELEASE','ENGINEERING_RELEASE')
P_MAX,CH_MAX,DIS_MAX=caps(MODEL)
ENERGY=('soc_start','soc_end','injection_kw','direct_dc','charge_dc','discharge_dc','curtail_dc','reason','strict_pass','engineering_pass','same_soc_hold_engineering_pass','same_soc_hold_kw')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def strict(v,p):
    return v is not None and bool(classify(v,p)['pass_screen'])
def engineering(v,p):
    if v is None:return False
    return not bool(flags(v['min_house_pu'],v['max_house_pu'],v['min_all_lv_pu'],v['max_all_lv_pu'],v['u1_ll_v'],p,v['u1_current_a'],v['max_half_a'],v['primary_a'],v['conductor_overload']>0,v['primary_kw']<-1e-8)['reference_engineering_fail'])
def hold(s,a,d,reserve):
    # Same causal PV-first energy law as ER53c, including recovery from below normal reserve.
    target=min(d,P_MAX);direct=min(a,target/ETA)
    dis=min(max(0.,target/ETA-direct),DIS_MAX,max(0.,s-CAP*reserve)*EB)
    ch=min(max(0.,a-direct),CH_MAX,max(0.,CAP-s)/EB)
    end=s+EB*ch-dis/EB;p=ETA*(direct+dis)
    return end,p,direct,ch,dis,max(0.,a-direct-ch)
def night(s,d,reserve,policy,trial):
    _,h,_,_,_,_=hold(s,0.,d,reserve)
    limit=min(d,P_MAX,ETA*DIS_MAX,ETA*EB*max(0.,s-.2*CAP))
    p,reason=choose(limit,lambda x:strict(trial(x),x))
    if policy=='ENGINEERING_RELEASE':
        if engineering(trial(p),p):reason=10
        else:
            c,why=choose(limit,lambda x:engineering(trial(x),x))
            if engineering(trial(c),c):p,reason=c,20+why
            elif engineering(trial(h),h):p,reason=h,30
            else:p,reason=0.,40
        check(not engineering(trial(h),h) or engineering(trial(p),p),'introduced same-SOC engineering failure')
    check(p<=limit+1e-8,'night cap')
    return p,reason,h
def main(label,trunk):
    pid=pub.gate();check(selftest()==5,'course fixtures')
    src=load_sources();case=ident(HYP,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(src,label,HYP,trunk)
    hi,vi,ui,ni,uii,vb,lim=ix;dm=kw.sum(axis=1);clock=np.asarray(clock,dtype=str)
    mode='er54g-annual-'+label+'-'+trunk.replace('/','_')
    out=ROOT/'remote-research'/mode;out.mkdir(parents=True,exist_ok=False)
    grid,gr=archive(BASE+label+'/',MANIFESTS[label],10)
    der,dr=archive(D+label+'/',DH[label],12)
    check(gr['converged']==52560 and dr['converged']==157680,'parent scope')
    ba,h0,bad0=baseline(grid,case,kw,clock,ix,vp,ip)
    with np.load(io.BytesIO(der[case+'.npz']),allow_pickle=False) as z:
        np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['reserves'],RESERVES)
        pp=z['injection_kw'];aa=z['metrics'];hh=z['house_voltage_v'];check(z['converged'].all(),'HOLD convergence')
    energy=annual_energy();ec={r:energy[energy.reserve==r].reset_index(drop=True) for r in RESERVES}
    pv=ec[.2].pv_available_dc_kw.to_numpy()
    for j,r in enumerate(RESERVES):
        np.testing.assert_array_equal(ec[r].timestamp,clock);np.testing.assert_array_equal(pp[j],ec[r].inverter_p_kw)
        near(ec[r].demand_kw,dm);near(ec[r].pv_available_dc_kw,pv)
    check(len(clock)==8760,'annual population')
    # Cache signed same-geometry nominal state keys only, never different P/time/geometry.
    cache=[{} for _ in clock];origin=[{} for _ in clock];at={stamp:t for t,stamp in enumerate(clock)}
    def store(t,p,v,tag):
        p=float(p)
        if p in cache[t]:
            near([cache[t][p][k] for k in COMMON],[v[k] for k in COMMON],1e-7)
        else:cache[t][p]=v;origin[t][p]=tag
    for t in range(8760):
        store(t,0.,common_d(ba[t],h0[t]),'GRID')
        for j in range(3):store(t,pp[j,t],common_d(aa[j,t],hh[j,t]),'HOLD')
    e,er=archive(E,EH,5);f,fr=archive(F,FH,5);g,gg=archive(G,GH,7)
    check(er['decisions']==fr['decisions']==1764 and er['new_AC']==810 and fr['new_AC']==165 and gg['points']==19566,'pilot parent identities')
    for raw,tag,n in [(g,'ORACLE',19566),(e,'STRICT_PILOT',810),(f,'ENGINEERING_PILOT',165)]:
        table=readcsv(raw['points.csv' if tag=='ORACLE' else 'new_points.csv']);check(len(table)==n and (table.converged==1).all(),'point archive')
        subset=table[(table.label==label)&(table.case==case)&(table.source_pu==1.)&(table.tap==0)]
        for x in subset.itertuples(index=False):store(at[x.timestamp],x.injection_kw,{k:float(getattr(x,k)) for k in COMMON},tag)
    new=[];witness=[];nc=0;reuse=0;fresh=0;counts={}
    def trial(t,p):
        nonlocal nc,reuse,fresh
        p=float(p)
        if p in cache[t]:
            reuse+=1;return cache[t][p]
        fresh+=1;ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
        # First two genuinely novel states get independent native/DSS comparison.
        tag='NEW_NATIVE'
        try:
            if len(witness)<2:
                o,w=compare(5,m['edges'],ls,1.,0)
                witness.append(dict(timestamp=clock[t],injection_kw=p,**w));tag='NEW_DSS'
            else:o=solve(5,m['edges'],ls,1.,0)
        except RuntimeError as err:
            if str(err)!='NONCONVERGED' or len(witness)<2:raise
            v=None;nc+=1;tag='NONCONVERGED'
        else:
            vv=np.array([abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp]);ii=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
            full=metrics(vv,ii,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],1.,hi,ui,vb,lim,ni,uii)
            v={k:float(full[k]) for k in COMMON}
            near(v['primary_kw'],dm[t]-p+v['loss_w']/1000);near(v['u1_ll_v']*v['u1_current_a']/1000,p)
        cache[t][p]=v;origin[t][p]=tag;new.append((t,p,int(v is not None),*[v[k] if v is not None else np.nan for k in COMMON]))
        counts[tag]=counts.get(tag,0)+1
        return v
    # Reproduce all nominal sampled pilot decisions for this exact geometry and signed initial SOC.
    parity=0
    for raw,policy in [(e,POLICIES[0]),(f,POLICIES[1])]:
        z=readcsv(raw['decisions.csv']);sub=z[(z.label==label)&(z.case==case)&(z.source_pu==1.)&(z.tap==0)]
        for q in sub.itertuples(index=False):
            t=at[q.timestamp];check(pv[t]<=1e-9,'night sample')
            before=fresh
            p,reason,h=night(float(q.soc_start),float(dm[t]),float(q.reserve),policy,lambda p:trial(t,p))
            near(p,q.release_kw);near(h,q.hold_kw);check(reason==q.reason,'pilot decision parity')
            check(before==fresh,'pilot exact cache coverage');parity+=1
    check(parity>0,'pilot regression coverage')
    files={};summary=[]
    def save(name,b):files[name]=b;(out/name).write_bytes(b)
    def summary_row(policy,r,a,met,hflags,warm):
        s,e,p,d,ch,dis,curt,reason,sp,ep,same,h=a.T
        strict_bad=sp==0;eng_bad=ep==0;hs=~hflags[:,0];he=~hflags[:,1]
        return dict(label=label,case=case,policy=policy,reserve=r,hours=len(a),warmup_years=warm,strict_adverse=int(strict_bad.sum()),engineering_adverse=int(eng_bad.sum()),strict_rescued_vs_hold=int((hs&~strict_bad).sum()),strict_introduced_vs_hold=int((~hs&strict_bad).sum()),engineering_rescued_vs_hold=int((he&~eng_bad).sum()),engineering_introduced_vs_hold=int((~he&eng_bad).sum()),grid_import_kwh=float(met[:,COMMON.index('primary_kw')].sum()),loss_kwh=float(met[:,COMMON.index('loss_w')].sum()/1000),inverter_kwh=float(p.sum()),curtail_dc_kwh=float(curt.sum()),charge_dc_kwh=float(ch.sum()),discharge_dc_kwh=float(dis.sum()),min_soc=float(e.min()),mean_soc=float(s.mean()),start_soc=float(s[0]),end_soc=float(e[-1]),night_support_hours=int(((pv<=1e-9)&(p>1e-10)).sum()),below_normal_reserve_hours=int((e<CAP*r-1e-8).sum()),min_house_pu=float(met[:,0].min()),max_house_pu=float(met[:,1].max()),max_all_lv_pu=float(met[:,3].max()))
    for j,r in enumerate(RESERVES):
        ee=ec[r];hm=np.array([[common_d(aa[j,t],hh[j,t])[k] for k in COMMON] for t in range(8760)])
        hflags=np.array([[strict(dict(zip(COMMON,v)),float(p)),engineering(dict(zip(COMMON,v)),float(p))] for v,p in zip(hm,pp[j])],bool)
        he=ee[['soc_start_kwh','soc_end_kwh','inverter_p_kw','pv_direct_dc_kw','charge_dc_kw','discharge_dc_kw','curtail_dc_kw']].to_numpy()
        ha=np.column_stack([he,np.zeros(8760),hflags,hflags[:,1],pp[j]])
        summary.append(summary_row('HOLD_ARCHIVE',r,ha,hm,hflags,0))
        for policy in POLICIES:
            initial=CAP*r
            # Reuse exact trial cache and unchanged chronological transitions across warm-ups.
            a=np.empty((8760,len(ENERGY)));met=np.empty((8760,len(COMMON)));last=np.full(8760,np.nan);used=np.empty(8760,dtype='U24')
            for warm in range(1,31):
                s=initial
                for t in range(8760):
                    if last[t]==s:s=float(a[t,1]);continue
                    last[t]=s
                    if pv[t]<=1e-9:
                        p,reason,h=night(s,float(dm[t]),r,policy,lambda p:trial(t,p))
                        direct=0.;ch=0.;dis=p/ETA;curt=float(pv[t]);end=s-dis/EB
                        same=int(engineering(trial(t,h),h))
                    else:
                        end,p,direct,ch,dis,curt=hold(s,float(pv[t]),float(dm[t]),r);reason=0;h=p;same=-1
                    v=trial(t,p);check(v is not None,'nonconverged selected state')
                    a[t]=[s,end,p,direct,ch,dis,curt,reason,int(strict(v,p)),int(engineering(v,p)),same,h]
                    met[t]=[v[k] for k in COMMON];used[t]=origin[t][float(p)];s=end
                if abs(s-initial)<=1e-9:break
                initial=s
            else:raise ValueError('annual SOC closure')
            s,e,p,d,ch,dis,curt,reason,sp,ep,same,h=a.T
            near(s[1:],e[:-1]);near(e,s+EB*ch-dis/EB);near(pv,d+ch+curt);near(p,ETA*(d+dis));near(met[:,COMMON.index('primary_kw')],dm-p+met[:,COMMON.index('loss_w')]/1000)
            check(abs(e[-1]-s[0])<=1e-9 and (e>=.2*CAP-1e-8).all() and (e<=CAP+1e-8).all() and (ch<=CH_MAX+1e-8).all() and (dis<=DIS_MAX+1e-8).all() and (p<=np.minimum(dm,P_MAX)+1e-8).all() and (ch*dis==0).all(),'annual energy bounds')
            check((met[:,COMMON.index('primary_kw')]>=-1e-8).all(),'no export')
            if policy==POLICIES[1]:check(not ((same==1)&(ep==0)&(pv<=1e-9)).any(),'engineering same-SOC annual guard')
            np.testing.assert_array_equal(sp,[strict(dict(zip(COMMON,v)),float(q)) for v,q in zip(met,p)])
            np.testing.assert_array_equal(ep,[engineering(dict(zip(COMMON,v)),float(q)) for v,q in zip(met,p)])
            row=summary_row(policy,r,a,met,hflags,warm);summary.append(row)
            save(policy+'_R'+str(round(r*100))+'.npz',npz(timestamp=clock,gross_kw=dm,pv_kw=pv,rows=a,columns=np.array(ENERGY),metrics=met,metric_keys=np.array(COMMON),evidence=used,hold_strict_pass=hflags[:,0],hold_engineering_pass=hflags[:,1]))
            print('ER54G_CASE '+json.dumps(row,allow_nan=False),flush=True)
    check(len(summary)==9 and fresh==len(new) and nc==0,'coverage/nonconvergence')
    probes=np.array(new,dtype=float).reshape(-1,3+len(COMMON))
    # Split by fixed index range to keep individual files bounded, including empty second part.
    cut=len(probes)//2
    for i,x in enumerate((probes[:cut],probes[cut:]),1):save('probes_'+str(i)+'.npz',npz(rows=x,columns=np.array(('hour','injection_kw','converged')+COMMON)))
    save('summary.csv',pd.DataFrame(summary).to_csv(index=False,lineterminator='\n').encode())
    save('witnesses.csv',pd.DataFrame(witness).to_csv(index=False,lineterminator='\n').encode())
    rec=dict(stage='ER54G_ANNUAL_RELEASE',pipeline=pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],label=label,case=case,source_pu=1.,tap=0,annual_trajectories=6,retained_rows=52560,hold_archive_rows=26280,pilot_parity=parity,new_AC=fresh,dss_witnesses=len(witness),cache_queries=reuse,nonconverged=nc,new_LP=0,local_firmware=False,output_sha256={k:pub.sha(v) for k,v in files.items()})
    save('receipt.json',pub.canonical(rec));prefix=pub.destination(mode,pid);data={prefix+n:b for n,b in files.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    print('ER54G_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact(mode,prefix,data,pid)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=LABELS);a.add_argument('trunk',choices=TRUNKS);x=a.parse_args();main(x.label,x.trunk)
