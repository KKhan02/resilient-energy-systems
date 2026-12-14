"""ER54j matched continuous annual HOLD-first dispatch. Reuse all exact nominal parent states. No island or field firmware claim."""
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
POLICIES=('HOLD_FIRST',)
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
from hold_first_controller import decision,fixtures,device
I='case1/studies/architecture_comparison/outputs/er54i_hold_first/pipeline_3197251179/'
IH='669bffaff5930433b82c29fae718f822a968d20845ab3444688d9eed3be1ef5d'
AN='case1/studies/architecture_comparison/outputs/er54g_annual_release/pipeline_3196976641/'
AH={'PF95_L16-1_0':'1819b2193c3e9d55eb11c309efbe69222b94e1c48a9ff8b488f9b8106ddd9101','PF95_L16-2':'b7fe62e4818a3bb02a22278de4429d5cd54fa93253a5d877e308d8c4577adb20','PF98_L10-1_0':'0cc18bf1c8b9891253fd941dc2b24ff8dec1c437cb4f634fb0fbf43f92561f0f','PF98_L10-2':'d5857fe748d93b10fe4ff94b725f8b5913389f465b5c968fb28bd0b743a05e88'}
def main(label,trunk):
    pid=pub.gate();check(selftest()==5 and fixtures()==5,'controller fixtures')
    src=load_sources();case=ident(HYP,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(src,label,HYP,trunk)
    hi,vi,ui,ni,uii,vb,lim=ix;dm=kw.sum(axis=1);clock=np.asarray(clock,dtype=str)
    mode='er54j-annual-'+label+'-'+trunk.replace('/','_')
    out=ROOT/'remote-research'/mode;out.mkdir(parents=True,exist_ok=False)
    grid,gr=archive(BASE+label+'/',MANIFESTS[label],11)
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
    e,er=archive(E,EH,5);f,fr=archive(F,FH,5);g,gg=archive(G,GH,7);i,ir=archive(I,IH,5)
    check(ir['decisions']==2115 and ir['new_AC']==2311 and ir['nonconverged']==0,'HOLD-first parent')
    check(er['decisions']==fr['decisions']==1764 and er['new_AC']==810 and fr['new_AC']==165 and gg['points']==19566,'pilot parent identities')
    for raw,tag,n in [(g,'ORACLE',19566),(e,'STRICT_PILOT',810),(f,'ENGINEERING_PILOT',165),(i,'HOLD_FIRST_PILOT',2311)]:
        table=readcsv(raw['points.csv' if tag=='ORACLE' else 'new_points.csv']);check(len(table)==n and (table.converged==1).all(),'point archive')
        subset=table[(table.label==label)&(table.case==case)&(table.source_pu==1.)&(table.tap==0)]
        for x in subset.itertuples(index=False):store(at[x.timestamp],x.injection_kw,{k:float(getattr(x,k)) for k in COMMON},tag)
    ak=label+'-'+trunk.replace('/','_')
    ar,rr=archive(AN+ak+'/',AH[ak],11);prior_summary=readcsv(ar['summary.csv'])
    check(rr['annual_trajectories']==6 and rr['retained_rows']==52560 and rr['nonconverged']==0 and len(prior_summary)==9,'annual RELEASE parent')
    nprior=0
    for j in (1,2):
        with np.load(io.BytesIO(ar['probes_'+str(j)+'.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw','converged')+COMMON));q=z['rows']
        check(np.isfinite(q).all() and (q[:,2]==1).all(),'parent probe convergence')
        for row in q:store(int(row[0]),row[1],dict(zip(COMMON,row[3:])),'RELEASE_ANNUAL_PROBE')
        nprior+=len(q)
    check(nprior==rr['new_AC'],'parent probe scope')
    for pol in ('STRICT_RELEASE','ENGINEERING_RELEASE'):
        for r in RESERVES:
            with np.load(io.BytesIO(ar[pol+'_R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['columns'],ENERGY);np.testing.assert_array_equal(z['metric_keys'],COMMON)
                p=z['rows'][:,2];a=z['metrics']
            for t in range(8760):store(t,p[t],dict(zip(COMMON,a[t])),'RELEASE_ANNUAL_SELECTED')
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
    # Exact same-SOC daylight/night pilot parity; no new native calls for the archived regression.
    parity=0
    z=readcsv(i['decisions.csv']);sub=z[(z.label==label)&(z.case==case)&(z.source_pu==1.)&(z.tap==0)]
    for q in sub.itertuples(index=False):
        t=at[q.timestamp];before=fresh
        end,p,d,ch,dis,curt,reason,h,limit=decision(float(q.soc_start),float(pv[t]),float(dm[t]),float(q.reserve),lambda p:trial(t,p))
        near([end,p,d,ch,dis,curt,h,limit],[q.end_soc,q.selected_kw,q.direct_dc,q.charge_dc,q.discharge_dc,q.curtail_dc,q.hold_kw,q.limit_kw])
        check(reason==q.reason and before==fresh,'pilot decision parity and exact cache coverage');parity+=1
    check(parity>0,'pilot regression coverage')
    files={};summary=[]
    durable=Path(r'C:\Users\ResearchRunner\SEEDExchange-Recovery')/('ER54J-'+pid)/mode
    durable.mkdir(parents=True,exist_ok=False)
    def mirror(name,b):
        tmp=durable/(name+'.tmp');tmp.write_bytes(b);tmp.replace(durable/name)
        check(pub.sha((durable/name).read_bytes())==pub.sha(b),'durable mirror hash')
    def save(name,b):
        files[name]=b;(out/name).write_bytes(b);mirror(name,b)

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
            initial=float(ee.soc_start_kwh.iloc[0])
            # Reuse exact trial cache and unchanged chronological transitions across warm-ups.
            a=np.empty((8760,len(ENERGY)));met=np.empty((8760,len(COMMON)));last=np.full(8760,np.nan);used=np.empty(8760,dtype='U32');same_strict=np.empty(8760,dtype=np.uint8);dev_pass=np.empty(8760,dtype=np.uint8)
            for warm in range(1,31):
                s=initial
                for t in range(8760):
                    if last[t]==s:s=float(a[t,1]);continue
                    last[t]=s
                    end,p,direct,ch,dis,curt,reason,h,cap=decision(s,float(pv[t]),float(dm[t]),r,lambda p:trial(t,p))
                    same=int(engineering(trial(t,h),h));same_strict[t]=int(strict(trial(t,h),h))
                    dev_pass[t]=int(device(trial(t,p),p))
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
            check(not ((same==1)&(ep==0)).any() and not ((same_strict==1)&(sp==0)).any(),'same SOC annual guards')
            check(not ((p>1e-9)&(dev_pass==0)).any(),'device guard')
            check((dis[pv>1e-9]<=np.maximum(0,s[pv>1e-9]-CAP*r)*EB+1e-8).all(),'daytime reserve')
            np.testing.assert_array_equal(sp,[strict(dict(zip(COMMON,v)),float(q)) for v,q in zip(met,p)])
            np.testing.assert_array_equal(ep,[engineering(dict(zip(COMMON,v)),float(q)) for v,q in zip(met,p)])
            row=summary_row(policy,r,a,met,hflags,warm);row.update(unchanged_hold_hours=int((reason==0).sum()),strict_correction_hours=int((reason==1).sum()),engineering_correction_hours=int((reason==2).sum()),device_fallback_hours=int((reason==3).sum()),unresolved_zero_hours=int((reason==4).sum()),daylight_corrected_hours=int(((pv>1e-9)&(reason!=0)).sum()),night_corrected_hours=int(((pv<=1e-9)&(reason!=0)).sum()),same_soc_strict_introduced=int(((same_strict==1)&(sp==0)).sum()),same_soc_engineering_introduced=int(((same==1)&(ep==0)).sum()),device_adverse_hours=int((dev_pass==0).sum()));summary.append(row)
            save(policy+'_R'+str(round(r*100))+'.npz',npz(timestamp=clock,gross_kw=dm,pv_kw=pv,rows=a,columns=np.array(ENERGY),metrics=met,metric_keys=np.array(COMMON),evidence=used,hold_strict_pass=hflags[:,0],hold_engineering_pass=hflags[:,1],same_soc_hold_strict_pass=same_strict,device_pass=dev_pass))
            # Preserve the completed reserve and all cumulative probe/witness evidence before moving on.
            rn='R'+str(round(r*100))
            mirror('checkpoint_'+rn+'_probes.npz',npz(rows=np.array(new,dtype=float).reshape(-1,3+len(COMMON)),columns=np.array(('hour','injection_kw','converged')+COMMON)))
            mirror('checkpoint_'+rn+'_witnesses.csv',(pd.DataFrame(witness) if witness else pd.DataFrame(columns=['timestamp','injection_kw'])).to_csv(index=False,lineterminator='\n').encode())
            mirror('checkpoint_'+rn+'.json',pub.canonical(dict(row=row,pipeline=pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],probe_count=fresh,nonconverged=nc,trajectory_sha256=pub.sha(files[policy+'_'+rn+'.npz']))))
            print('ER54J_CASE '+json.dumps(row,allow_nan=False),flush=True)
            print('ER54J_CHECKPOINT '+json.dumps(dict(reserve=r,trajectory_sha256=pub.sha(files[policy+'_'+rn+'.npz']),probe_count=fresh)),flush=True)

    check(len(summary)==6 and fresh==len(new) and nc==0,'coverage/nonconvergence')
    probes=np.array(new,dtype=float).reshape(-1,3+len(COMMON))
    # Split by fixed index range to keep individual files bounded, including empty second part.
    cut=len(probes)//2
    for i,x in enumerate((probes[:cut],probes[cut:]),1):save('probes_'+str(i)+'.npz',npz(rows=x,columns=np.array(('hour','injection_kw','converged')+COMMON)))
    newsummary=pd.DataFrame(summary);matched=pd.concat([prior_summary,newsummary[newsummary.policy=='HOLD_FIRST']],ignore_index=True);check(len(matched)==12 and not matched.duplicated(['policy','reserve']).any(),'matched comparison coverage')
    save('summary.csv',matched.to_csv(index=False,lineterminator='\n').encode())
    save('witnesses.csv',(pd.DataFrame(witness) if witness else pd.DataFrame(columns=['timestamp','injection_kw'])).to_csv(index=False,lineterminator='\n').encode())
    rec=dict(stage='ER54J_ANNUAL_HOLD_FIRST',pipeline=pid,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],label=label,case=case,source_pu=1.,tap=0,annual_trajectories=3,retained_rows=26280,hold_archive_rows=26280,release_archive_rows=52560,prior_probes=nprior,pilot_parity=parity,new_AC=fresh,dss_witnesses=len(witness),cache_queries=reuse,nonconverged=nc,new_LP=0,local_firmware=False,output_sha256={k:pub.sha(v) for k,v in files.items()})
    save('receipt.json',pub.canonical(rec));prefix=pub.destination(mode,pid);data={prefix+n:b for n,b in files.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pid,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    print('ER54J_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True);pub.publish_exact(mode,prefix,data,pid)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=LABELS);a.add_argument('trunk',choices=TRUNKS);x=a.parse_args();main(x.label,x.trunk)
