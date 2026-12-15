"""Source-conditioned HOLD-first chronological supervisory benchmark; no firmware or field claim."""
import argparse,gzip,io
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er54j_annual_hold_first import I,IH,E,EH,F,FH,G,GH,ENERGY,COMMON,MODEL,DEV,RESERVES,annual_energy,archive,near,readcsv,case_spec,ident,load_sources,loads,solve,compare,metrics,strict,engineering
from er53j_annual_inhibit import I as LI,IH as LIH
from er53k_resilience_cost import J,JH
from wp1_overnight import npz
from hold_first_controller import decision,fixtures,device
from er54g_annual_release import CAP,ETA,EB,P_MAX,CH_MAX,DIS_MAX
from er54k_pins import PARENT as PREVIOUS, CPINS
PARENT='case1/studies/architecture_comparison/outputs/er54j_annual_hold_first/pipeline_3198366202/'
PINS={'1_0':'6fe7df85cbfa054099076e02395cca81b3047923f0e59ffaa735906e5335d646','2':'a565c47c6fd7d39f9185607a7c0242dc0497e5bba10340f2c53cdc762bd2e508'}
LABEL='PF95_L16';HYP='DISTANCE_ALTERNATE'
def run(trunk,corner):
    spu,tap=(.97,-1) if corner=='LOW' else (1.03,0);k=trunk.replace('/','_')
    mode='er54k-adaptive-'+k+'-'+corner;out=Output(mode);check(fixtures()==5,'controller fixtures')
    raw,rec=archive(PARENT+LABEL+'-'+k+'/',PINS[k],8);check(rec['annual_trajectories']==3 and rec['nonconverged']==0,'nominal parent')
    m,vp,ip,ix,kw,clock,leg=case_spec(load_sources(),LABEL,HYP,trunk);case=ident(HYP,trunk)
    hi,vi,ui,ni,uii,vb,lim=ix;dm=kw.sum(axis=1);at={x:t for t,x in enumerate(clock)}
    clock=np.asarray(clock,dtype=str);cache={};partial=set();failed=set();new=[];witness=[];counts=dict(new_AC=0,nonconverged=0,archive_hits=0,partial_hits=0,same_new_hits=0)
    def store(t,p,v,tag):
        key=(int(t),float(p))
        if key in cache:near([cache[key][0][x] for x in COMMON],[v[x] for x in COMMON],1e-7)
        else:cache[key]=(v,tag)
    for path,pin,count,name in [(G,GH,7,'points.csv'),(E,EH,5,'new_points.csv'),(F,FH,5,'new_points.csv'),(I,IH,5,'new_points.csv')]:
        a,rr=archive(path,pin,count);q=readcsv(a[name]);q=q[(q.label==LABEL)&(q.case==case)&(q.source_pu==spu)&(q.tap==tap)]
        for x in q.itertuples(index=False):
            check(x.converged==1,'prior convergence');store(at[x.timestamp],x.injection_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
    a,rr=archive(LI,LIH,7);q=readcsv(gzip.decompress(a['steps.csv.gz']))
    q=q[(q.label==LABEL)&(q.case==case)&(q.source_pu==spu)&(q.tap==tap)]
    for x in q.itertuples(index=False):
        t=at[x.timestamp];store(t,x.p_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
        if x.trial_device_fail:partial.add((t,float(x.trial_p_kw)))
    a,rr=archive(J+k+'/',JH[k],8)
    for policy in ('UNCONTROLLED','WINDOW_ONLY'):
        n='sp'+str(round(spu*100))+'_tap'+str(tap).replace('-','m')+'_'+policy+'.npz'
        with np.load(io.BytesIO(a[n]),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);near(z['gross_kw'],dm);check(bool(z['closed']),'prior corner chronology');q=pd.DataFrame(z['rows'],columns=z['columns'])
        check(len(q)==52560,'prior corner population')
        for x in q.itertuples(index=False):
            store(x.hour,x.p_kw,{n:float(getattr(x,n)) for n in COMMON},'ARCHIVE')
            if x.trial_device_fail:partial.add((int(x.hour),float(x.trial_p_kw)))
    old,orc=archive(PREVIOUS+'overnight-corner-'+k+'-'+corner+'/',CPINS[k+'-'+corner],7)
    check(orc['retained_rows']==26280 and orc['nonconverged']==orc['partial_hits']==0,'fixed corner archive')
    with np.load(io.BytesIO(old['probes.npz']),allow_pickle=False) as z:
        np.testing.assert_array_equal(z['columns'],np.array(('hour','injection_kw')+COMMON));q=z['rows']
    check(len(q)==orc['new_AC'],'corner probe population')
    for row in q:store(int(row[0]),row[1],dict(zip(COMMON,row[2:])),'ARCHIVE')
    fixed={}
    for r in RESERVES:
        with np.load(io.BytesIO(old['R'+str(round(r*100))+'.npz']),allow_pickle=False) as z:
            np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['metric_keys'],COMMON);np.testing.assert_array_equal(z['nominal_columns'],ENERGY)
            a=z['nominal_rows'];v=z['metrics'];f=z['flags']
        check(np.isfinite(v).all() and a.shape==(8760,len(ENERGY)),'fixed complete')
        fixed[r]=(a,v,f)
        for t,p in enumerate(a[:,2]):store(t,p,dict(zip(COMMON,v[t])),'ARCHIVE')
    def trial(t,p):
        key=(int(t),float(p))
        if key in cache:
            v,tag=cache[key];counts['archive_hits' if tag=='ARCHIVE' else 'same_new_hits']+=1;return v,tag
        if key in partial:counts['partial_hits']+=1;return None,'PARTIAL_DEVICE_FAIL'
        if key in failed:return None,'NONCONVERGED'
        ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
        counts['new_AC']+=1
        try:
            if len(witness)<2:o,w=compare(5,m['edges'],ls,spu,tap);witness.append(dict(hour=t,injection_kw=p,**w));tag='NEW_DSS'
            else:o=solve(5,m['edges'],ls,spu,tap);tag='NEW_NATIVE'
        except RuntimeError as err:
            if str(err)!='NONCONVERGED' or len(witness)<2:raise
            counts['nonconverged']+=1;failed.add(key);return None,'NONCONVERGED'
        vv=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);ii=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
        r0=metrics(vv,ii,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],spu,hi,ui,vb,lim,ni,uii)
        v={n:float(r0[n]) for n in COMMON};near(v['primary_kw'],dm[t]-p+v['loss_w']/1000)
        cache[key]=(v,tag);new.append((t,p,*[v[n] for n in COMMON]));return v,tag
    energy=annual_energy();e=energy[energy.reserve==.2]
    np.testing.assert_array_equal(e.timestamp,clock);near(e.demand_kw,dm);pv=e.pv_available_dc_kw.to_numpy()
    raw_i,ir=archive(I,IH,5);q=readcsv(raw_i['decisions.csv']);q=q[(q.label==LABEL)&(q.case==case)&(q.source_pu==spu)&(q.tap==tap)]
    parity=0
    for row in q.itertuples(index=False):
        t=at[row.timestamp];before=counts['new_AC']
        end,p,d,ch,dis,cu,reason,h,cap=decision(float(row.soc_start),float(pv[t]),float(dm[t]),float(row.reserve),lambda p:trial(t,p)[0])
        near([end,p,d,ch,dis,cu,h,cap],[row.end_soc,row.selected_kw,row.direct_dc,row.charge_dc,row.discharge_dc,row.curtail_dc,row.hold_kw,row.limit_kw])
        check(reason==row.reason and before==counts['new_AC'],'corner pilot parity')
        parity+=1
    check(parity>0,'pilot regression coverage')
    summaries=[]
    for r in RESERVES:
        old_a,old_m,old_f=fixed[r];initial=float(old_a[0,0]);a=np.empty((8760,len(ENERGY)));met=np.empty((8760,len(COMMON)));last=np.full(8760,np.nan);used=np.empty(8760,dtype='U24');ss=np.empty(8760,np.uint8);dp=np.empty(8760,np.uint8)
        for warm in range(1,31):
            s=initial
            for t in range(8760):
                if last[t]==s:s=float(a[t,1]);continue
                last[t]=s
                end,p,d,ch,dis,cu,reason,h,cap=decision(s,float(pv[t]),float(dm[t]),r,lambda p:trial(t,p)[0])
                hv,_=trial(t,h);v,tag=trial(t,p);check(v is not None,'selected state unavailable')
                ss[t]=int(strict(hv,h));dp[t]=int(device(v,p))
                a[t]=[s,end,p,d,ch,dis,cu,reason,int(strict(v,p)),int(engineering(v,p)),int(engineering(hv,h)),h]
                met[t]=[v[x] for x in COMMON];used[t]=tag;s=end
            emit('ER54K_ADAPTIVE_WARM',dict(case=case,corner=corner,reserve=r,year=warm,start=initial,end=s,new_AC=counts['new_AC']))
            if abs(s-initial)<=1e-9:break
            initial=s
        else:raise ValueError('annual SOC closure')
        s,end,p,d,ch,dis,cu,reason,sp,ep,same,h=a.T
        near(s[1:],end[:-1]);near(s[0],end[-1]);near(end,s+EB*ch-dis/EB);near(pv,d+ch+cu);near(p,ETA*(d+dis));near(met[:,COMMON.index('primary_kw')],dm-p+met[:,COMMON.index('loss_w')]/1000)
        check((end>=.2*CAP-1e-8).all() and (end<=CAP+1e-8).all() and (ch<=CH_MAX+1e-8).all() and (dis<=DIS_MAX+1e-8).all() and (ch*dis==0).all() and (p<=np.minimum(dm,P_MAX)+1e-8).all(),'physical limits')
        check(not ((ss==1)&(sp==0)).any() and not ((same==1)&(ep==0)).any() and not ((p>1e-9)&(dp==0)).any() and (met[:,COMMON.index('primary_kw')]>=-1e-8).all(),'same SOC/device/no-export')
        check((dis[pv>1e-9]<=np.maximum(0,s[pv>1e-9]-CAP*r)*EB+1e-8).all(),'daytime reserve')
        sb=sp==0;eb=ep==0;old_sb=old_f[:,0]==1;old_eb=old_f[:,1]==1
        row=dict(label=LABEL,case=case,corner=corner,source_pu=spu,tap=tap,reserve=r,hours=8760,warmup_years=warm,strict_adverse=int(sb.sum()),engineering_adverse=int(eb.sum()),fixed_strict_adverse=int(old_sb.sum()),fixed_engineering_adverse=int(old_eb.sum()),strict_rescued=int((old_sb&~sb).sum()),strict_introduced=int((~old_sb&sb).sum()),engineering_rescued=int((old_eb&~eb).sum()),engineering_introduced=int((~old_eb&eb).sum()),grid_import_kwh=float(met[:,COMMON.index('primary_kw')].sum()),fixed_import_kwh=float(old_m[:,COMMON.index('primary_kw')].sum()),loss_kwh=float(met[:,COMMON.index('loss_w')].sum()/1000),curtail_dc_kwh=float(cu.sum()),fixed_curtail_dc_kwh=float(old_a[:,6].sum()),mean_soc=float(s.mean()),fixed_mean_soc=float(old_a[:,0].mean()),min_soc=float(end.min()),below_normal_reserve_hours=int((end<CAP*r-1e-8).sum()),changed_power_hours=int((abs(p-h)>1e-10).sum()),strict_correction_hours=int((reason==1).sum()),engineering_fallback_hours=int((reason==2).sum()),device_fallback_hours=int((reason==3).sum()),unresolved_zero_hours=int((reason==4).sum()),device_adverse_hours=int((dp==0).sum()),min_house_pu=float(met[:,0].min()),max_house_pu=float(met[:,1].max()))
        rn='R'+str(round(r*100))
        out.save(rn+'.npz',npz(timestamp=clock,pv_kw=pv,gross_kw=dm,rows=a,columns=np.array(ENERGY),metrics=met,metric_keys=np.array(COMMON),evidence=used,same_soc_hold_strict_pass=ss,device_pass=dp,fixed_flags=old_f,fixed_injection_kw=old_a[:,2]))
        # Persist cumulative novel probes and receipt after every completed reserve.
        for n,b in [(rn+'_checkpoint_probes.npz',npz(rows=np.array(new,dtype=float).reshape(-1,2+len(COMMON)),columns=np.array(('hour','injection_kw')+COMMON))),(rn+'_checkpoint.json',pub.canonical(dict(summary=row,counts=counts,trajectory_sha256=pub.sha(out.files[rn+'.npz']))))]:
            tmp=out.durable/(n+'.tmp');tmp.write_bytes(b);tmp.replace(out.durable/n)
        summaries.append(row);emit('ER54K_ADAPTIVE_CASE',row)
    check(len(summaries)==3 and len(new)==counts['new_AC']-counts['nonconverged'],'execution population')
    q=np.array(new,dtype=float).reshape(-1,2+len(COMMON))
    for j,z in enumerate(np.array_split(q,2),1):out.save('probes_'+str(j)+'.npz',npz(rows=z,columns=np.array(('hour','injection_kw')+COMMON)))
    out.save('summary.csv',pd.DataFrame(summaries).to_csv(index=False,lineterminator='\n').encode());out.save('witnesses.csv',(pd.DataFrame(witness) if witness else pd.DataFrame(columns=['hour','injection_kw'])).to_csv(index=False,lineterminator='\n').encode())
    out.finish(dict(stage='SOURCE_CONDITIONED_HOLD_FIRST_ANNUAL',case=case,source_pu=spu,tap=tap,retained_rows=26280,trajectories=3,pilot_parity=parity,supervisory_model_oracle=True,field_firmware_claim=False,dss_witnesses=len(witness),new_LP=0,**counts))
    check(counts['nonconverged']==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('trunk',choices=['1/0','2']);a.add_argument('corner',choices=['LOW','HIGH']);x=a.parse_args();run(x.trunk,x.corner)
