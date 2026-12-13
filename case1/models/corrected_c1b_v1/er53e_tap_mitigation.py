"""ER5.3e: exact independent annual readback and matched utility tap-only mitigation.
No previous AC simulation repeated. Nominal source, fixed prior terminal hypotheses.
Existing sampled tap-only results reused with explicit missing per-leg values.
"""
import argparse, io, json, os
import numpy as np
import pandas as pd
from er52_grid import ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,spec,loads,load_matrix,load_sources,build,solve,compare
from er53a_screen import BASE,MANIFESTS,near,readcsv
from er53c_chronology import archive,DEV,RESERVES
from er53b_source_tap import metrics
from er53d_annual import indices,KEYS,IX,FLAG_KEYS,MODEL
from case1.workflows import runner_signed_publication_v1 as pub
D='case1/studies/architecture_comparison/outputs/er53d_annual_nominal/pipeline_3191954407/'
DH={'PF98_L10':'27e7dc868583d38a9dbf1934ba0514117ae9ac1f11edc63d61a9698d1d7bc469','PF95_L16':'aca088d154465c947fc2960cd4beb9eb8f53e25453a76ed508d4a1cf06764595'}
B='case1/studies/architecture_comparison/outputs/er53b_source_tap/pipeline_3191861303/'
BH='92ebe93f5f90ea7a7bc069696bbe38ac05bfbd1f6f944cb6daf393cbb66cefa2'
C='case1/studies/architecture_comparison/outputs/er53c_chronology/pipeline_3191933706/'
CH='ba0c2f1158df4fe5046b96aa40286adc9471b82e563f48773478cc76fb19b68b'
TAPS=(-1,1)
COMMON=('min_house_pu','max_house_pu','min_all_lv_pu','max_all_lv_pu','u1_ll_v','u1_current_a','max_half_a','max_neutral_a','primary_kw','primary_a','loss_w','balance_w','conductor_overload')
DETAIL=('min_house_l1_pu','min_house_l2_pu','max_house_l1_pu','max_house_l2_pu','half_l1_a','half_l2_a','primary_kvar','coil_w','line_w','excitation_w','max_conductor_excess_a','iterations')
TK=COMMON+DETAIL;TI={k:j for j,k in enumerate(TK)}
TF=('house_low','house_high','all_lv_low','all_lv_high','half_overload','primary_overload','conductor_overload','export','u1_band','nonconverged')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def folder(label):
    require(label in LABELS,'label');return ROOT/'remote-research'/('er53e-'+label)
def case_spec(source,label,hyp,trunk):
    m=build(source,label,hyp,trunk,True);vp,ip=spec(m);ix=indices(m,vp,ip);kw,clock=load_matrix(source,m)
    leg=np.array([m['terms'][h][1] for h in HOUSES]);return m,vp,ip,ix,kw,clock,leg
def prior_points():
    raw,rec=archive(B,BH,8);df=readcsv(raw['points.csv'])
    require(len(df)==8370 and rec['sample_case_hours']==186 and rec['nonconverged']==0,'ER53b identity')
    d=df[(df.source_pu==1.)&(df.injection_fraction==0.)&(df.tap.isin(TAPS))]
    require(len(d)==372 and not d.duplicated(['label','case','tap','timestamp']).any(),'sample reuse scope')
    require((d.status=='SOLVED').all() and (d.injection_kw==0.).all(),'sample reuse state')
    return d
def calc_tap_flags(a,valid):
    g=lambda k:a[...,TI[k]]
    z=np.stack([g('min_house_pu')<.95,g('max_house_pu')>1.05,g('min_all_lv_pu')<.95,g('max_all_lv_pu')>1.05,g('max_half_a')>5000/240+1e-8,g('primary_a')>5000/7621+1e-8,g('conductor_overload')==1,g('primary_kw')<-1e-8,(g('u1_ll_v')<228)|(g('u1_ll_v')>252),~valid],axis=-1)
    z[~valid,:-1]=False
    return z
def produce(label):
    source=load_sources();prior=prior_points();out=folder(label);out.mkdir(parents=True,exist_ok=False)
    witnesses=[];counts={}
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
            hi,vi,ui,ni,uii,vb,lim=ix;gross=kw.sum(axis=1)
            a=np.full((2,8760,len(TK)),np.nan);h=np.full((2,8760,8),np.nan);valid=np.zeros((2,8760),bool);ev=np.zeros((2,8760),np.uint8)
            for k,tap in enumerate(TAPS):
                prev=prior[(prior.label==label)&(prior.case==case)&(prior.tap==tap)]
                mapping={s.timestamp:s for s in prev.itertuples(index=False)}
                missing=np.array([t for t,stamp in enumerate(clock) if stamp not in mapping])
                require(12<=len(mapping)<=17 and len(mapping)+len(missing)==8760,'signed reuse')
                # Choose independent witnesses from genuinely NEW hours, so compare() supplies
                # the native result directly and never repeats a completed native operating point.
                witness_idx={int(missing[gross[missing].argmin()]),int(missing[gross[missing].argmax()])}
                require(len(witness_idx)==2,'distinct new witness hours')
                for t,stamp in enumerate(clock):
                    if stamp in mapping:
                        r=mapping[stamp];near(r.gross_kw,gross[t])
                        a[k,t,:len(COMMON)]=[getattr(r,n) for n in COMMON]
                        ev[k,t]=1;valid[k,t]=True;continue
                    ls=loads(m,kw[t]);ev[k,t]=2
                    if t in witness_idx:
                        o,e=compare(5,m['edges'],ls,1.,tap)
                        witnesses.append(dict(case=case,tap=tap,timestamp=stamp,**e))
                    else:
                        try:o=solve(5,m['edges'],ls,1.,tap)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED':raise
                            continue
                    v=np.array([abs(o['v'][n][x]-o['v'][n][y]) for n,x,y,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                    require(abs(o['branch']['U1']).max()<1e-8,'idle U1')
                    hh=v[hi];h[k,t]=hh
                    r=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],1.,hi,ui,vb,lim,ni,uii)
                    detail=[hh[leg==0].min()/120,hh[leg==1].min()/120,hh[leg==0].max()/120,hh[leg==1].max()/120,*o['half_a'],o['primary_va'].imag/1000,o['coil_w'],o['line_w'],o['excitation_w'],max(i-lim),o['iterations']]
                    a[k,t]=[*[r[n] for n in COMMON],*detail];valid[k,t]=True
            f=calc_tap_flags(a,valid)
            np.savez_compressed(out/(case+'.npz'),timestamp=clock,house_ids=np.array(HOUSES),house_leg=leg,taps=np.array(TAPS),metrics=a,metric_keys=np.array(TK),house_voltage_v=h,converged=valid,evidence=ev,flags=f,flag_keys=np.array(TF))
            counts[case]=dict(new_AC=int((ev==2).sum()),archive_reuse=int((ev==1).sum()),nonconverged=int((~valid).sum()),dss_witnesses=4)
            (out/'witnesses.json').write_bytes(pub.canonical(witnesses));(out/'counts.json').write_bytes(pub.canonical(counts))
            print('ER53E_CASE '+json.dumps(dict(label=label,case=case,**counts[case])),flush=True)
def annual_energy():
    raw,rec=archive(C,CH,6);e=readcsv(raw['energy_hourly.csv'])
    require(rec['energy_rows']==len(e)==52560 and not e.duplicated(['model','reserve','timestamp']).any(),'energy scope')
    return e[e.model==MODEL]
def transition(old,new):
    require(old.shape==new.shape==(8760,),'transition shape')
    return dict(baseline_adverse=int(old.sum()),adverse_hours=int(new.sum()),rescued_hours=int((old&~new).sum()),introduced_hours=int((~old&new).sum()),persistent_hours=int((old&new).sum()),both_pass_hours=int((~old&~new).sum()))
def baseline(raw,case,kw,clock,ix,vp,ip):
    hi,vi,ui,ni,uii,vb,lim=ix
    with np.load(io.BytesIO(raw[case+'.npz']),allow_pickle=False) as z:
        np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['house_kw'],kw)
        np.testing.assert_array_equal(z['voltage_keys'],[v[3] for v in vp]);np.testing.assert_array_equal(z['current_keys'],[i[2] for i in ip]);require(z['converged'].all(),'ER52 convergence')
        v=z['voltage_v'];i=z['current_a'];x=z['metrics'];pu=v/vb;h=v[:,hi]
    a=np.column_stack([x[:,2:],pu.min(axis=1),pu.max(axis=1),*[value for ids in vi for value in (pu[:,ids].min(axis=1),pu[:,ids].max(axis=1))],v[:,ui],i[:,uii[:2]].max(axis=1),i[:,uii[2]],i[:,ni].max(axis=1),(i/lim).max(axis=1),(i-lim).max(axis=1)])
    require(a.shape==(8760,len(KEYS)-2),'baseline compact order')
    bad=(a[:,IX['min_all_lv_pu']]<.95)|(a[:,IX['max_all_lv_pu']]>1.05)|(a[:,3:5].max(axis=1)>5000/240+1e-8)|(a[:,IX['primary_a']]>5000/7621+1e-8)|(a[:,IX['max_conductor_excess_a']]>1e-8)
    return a,h,bad
def audit_der(raw,case,kw,clock,leg,base,h0,bad0,energy,summ,ledger,label):
    with np.load(io.BytesIO(raw[case+'.npz']),allow_pickle=False) as z:
        for n,v in [('timestamp',clock),('metric_keys',KEYS),('flag_keys',FLAG_KEYS),('house_ids',HOUSES),('house_leg',leg),('reserves',RESERVES)]:np.testing.assert_array_equal(z[n],v)
        a=z['metrics'];h=z['house_voltage_v'];valid=z['converged'];ev=z['evidence'];p=z['injection_kw'];f=z['flags']
    require(a.shape==(3,8760,len(KEYS)) and h.shape==(3,8760,8) and f.shape==(3,8760,len(FLAG_KEYS)) and valid.all(),'ER53d coverage')
    g=lambda k:a[...,IX[k]]
    require(np.isfinite(a[...,:-2]).all() and np.isfinite(h).all(),'ER53d finite')
    require(np.isin(ev,[1,2,3]).all(),'evidence code');np.testing.assert_array_equal(ev==1,p==0.)
    for r,res in enumerate(RESERVES):
        ee=energy[energy.reserve==res];np.testing.assert_array_equal(ee.timestamp,clock);np.testing.assert_array_equal(p[r],ee.inverter_p_kw)
        near(ee.demand_kw,kw.sum(axis=1))
        zero=ev[r]==1
        np.testing.assert_array_equal(a[r,zero,:-2],base[zero]);np.testing.assert_array_equal(h[r,zero],h0[zero])
    require(np.isnan(a[ev==1,-2:]).all() and np.isfinite(a[ev!=1,-2:]).all(),'leg-flow evidence mask')
    for r in range(3):
        for t in np.flatnonzero(ev[r]==3):
            previous=[j for j in range(r) if p[j,t]==p[r,t] and ev[j,t]==2]
            require(len(previous)==1,'identical command parent')
            np.testing.assert_array_equal(a[r,t],a[previous[0],t]);np.testing.assert_array_equal(h[r,t],h[previous[0],t])
    loss=g('coil_w')+g('line_w')+g('excitation_w')
    near(g('primary_kw'),kw.sum(axis=1)[None,:]-p+loss/1000)
    near(g('u1_current_a')*g('u1_ll_v')/1000,p)
    near(g('primary_a'),np.hypot(g('primary_kw'),g('primary_kvar'))*1000/7621)
    known=ev!=1;near((g('secondary_l1_kw')+g('secondary_l2_kw'))[known],(kw.sum(axis=1)[None,:]-p+g('line_w')/1000)[known])
    require((loss>=0).all() and abs(g('u1_neutral_a')).max()<1e-8 and abs(g('balance_w')).max()<=2,'ER53d physical closure')
    expect=np.stack([(h<114).any(axis=-1),(h>126).any(axis=-1),g('min_all_lv_pu')<.95,g('max_all_lv_pu')>1.05,np.maximum(g('half_l1_a'),g('half_l2_a'))>5000/240+1e-8,g('primary_a')>5000/7621+1e-8,g('max_conductor_excess_a')>1e-8,g('primary_kw')<-1e-8,(g('u1_ll_v')<228)|(g('u1_ll_v')>252),(g('u1_current_a')>DEV[MODEL][1]+1e-8)|((p>1e-9)&((g('u1_ll_v')<=211.2)|(g('u1_ll_v')>=264))),~valid],axis=-1)
    np.testing.assert_array_equal(f,expect)
    require((g('min_all_lv_pu')<=h.min(axis=-1)/120+1e-12).all() and (g('max_all_lv_pu')>=h.max(axis=-1)/120-1e-12).all() and (g('min_all_lv_pu')<=g('u1_ll_v')/240+1e-12).all() and (g('max_all_lv_pu')>=g('u1_ll_v')/240-1e-12).all(),'all terminal invariant')
    rows=[]
    for r,res in enumerate(RESERVES):
        s=summ[(summ.case==case)&(summ.reserve==res)].iloc[0];bad=f[r,:,2:].any(axis=1)
        require(int(bad.sum())==s.adverse_hours and int(valid[r].sum())==s.converged,'ER53d summary count')
        for j,k in enumerate(FLAG_KEYS):require(int(f[r,:,j].sum())==s[k+'_hours'],'ER53d flag count '+k)
        l=ledger[(ledger.case==case)&(ledger.reserve==res)]
        np.testing.assert_array_equal(l.timestamp,clock[bad]);np.testing.assert_array_equal(l.injection_kw,p[r,bad]);np.testing.assert_array_equal(l[list(FLAG_KEYS)].to_numpy(),f[r,bad].astype(int))
        near([g('primary_kw')[r].sum(),loss[r].sum()/1000,h[r][:,leg==0].min()/120,h[r][:,leg==1].min()/120,g('max_all_lv_pu')[r].max(),g('half_l1_a')[r].max(),g('half_l2_a')[r].max()],[s.ac_import_solved_kwh,s.loss_solved_kwh,s.min_house_l1_pu,s.min_house_l2_pu,s.max_all_lv_pu,s.max_half_l1_a,s.max_half_l2_a])
        for j,k in [(1,'archive_rows'),(2,'new_rows'),(3,'same_command_rows')]:require(int((ev[r]==j).sum())==s[k],'evidence count')
        require(int((ev[r]!=1).sum())==s.known_signed_leg_hours,'leg denominator')
        for key in ('l1','l2'):require(int((g('secondary_'+key+'_kw')[r]<-1e-8).sum())==s['reverse_'+key+'_known_hours'],'leg reverse count')
        rows.append(dict(label=label,case=case,mode='DER_R'+str(round(res*100)),tap=0,**transition(bad0,bad),house_low_hours=int(f[r,:,0].sum()),house_high_hours=int(f[r,:,1].sum()),all_lv_low_hours=int(f[r,:,2].sum()),all_lv_high_hours=int(f[r,:,3].sum()),half_overload_hours=int(f[r,:,4].sum()),min_house_pu=float(h[r].min()/120),max_all_lv_pu=float(g('max_all_lv_pu')[r].max()),max_half_a=float(np.maximum(g('half_l1_a')[r],g('half_l2_a')[r]).max()),max_neutral_a=float(g('max_neutral_a')[r].max()),import_kwh=float(g('primary_kw')[r].sum()),loss_kwh=float(loss[r].sum()/1000),known_leg_hours=8760,min_l1_lower=float(s.min_house_l1_pu),min_l1_upper=float(s.min_house_l1_pu),min_l2_lower=float(s.min_house_l2_pu),min_l2_upper=float(s.min_house_l2_pu),half_l1_lower=float(s.max_half_l1_a),half_l1_upper=float(s.max_half_l1_a),half_l2_lower=float(s.max_half_l2_a),half_l2_upper=float(s.max_half_l2_a)))
    return rows
def audit(label):
    out=folder(label);source=load_sources();prior=prior_points();energy=annual_energy()
    dr,rec=archive(D+label+'/',DH[label],12);gr,grec=archive(BASE+label+'/',MANIFESTS[label],11)
    require(rec['converged']==rec['case_hours']==157680 and grec['converged']==52560,'parent receipts')
    ds=readcsv(dr['summary.csv']);dl=readcsv(dr['adverse.csv']);gs=readcsv(gr['summary.csv'])
    require(len(ds)==18 and len(dl)==rec['adverse_case_hours'] and len(gs)==6 and not ds.duplicated(['case','reserve']).any() and not dl.duplicated(['case','reserve','timestamp']).any(),'parent table cardinality')
    counts=json.loads((out/'counts.json').read_bytes());witness=json.loads((out/'witnesses.json').read_bytes())
    summary=[];adverse=[];readback=[];economics=[]
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            case=ident(hyp,trunk);m,vp,ip,ix,kw,clock,leg=case_spec(source,label,hyp,trunk)
            base,h0,bad0=baseline(gr,case,kw,clock,ix,vp,ip)
            s0=gs[gs.case==case].iloc[0];require(int(bad0.sum())==s0.adverse_solved_hours,'grid baseline parity')
            g=lambda k:base[:,IX[k]]
            loss=g('coil_w')+g('line_w')+g('excitation_w')
            summary.append(dict(label=label,case=case,mode='GRID_ONLY',tap=0,**transition(bad0,bad0),house_low_hours=int((h0<114).any(axis=1).sum()),house_high_hours=int((h0>126).any(axis=1).sum()),all_lv_low_hours=int((g('min_all_lv_pu')<.95).sum()),all_lv_high_hours=int((g('max_all_lv_pu')>1.05).sum()),half_overload_hours=int((base[:,3:5].max(axis=1)>5000/240+1e-8).sum()),min_house_pu=float(h0.min()/120),max_all_lv_pu=float(g('max_all_lv_pu').max()),max_half_a=float(base[:,3:5].max()),max_neutral_a=float(g('max_neutral_a').max()),import_kwh=float(g('primary_kw').sum()),loss_kwh=float(loss.sum()/1000),known_leg_hours=8760,min_l1_lower=float(h0[:,leg==0].min()/120),min_l1_upper=float(h0[:,leg==0].min()/120),min_l2_lower=float(h0[:,leg==1].min()/120),min_l2_upper=float(h0[:,leg==1].min()/120),half_l1_lower=float(g('half_l1_a').max()),half_l1_upper=float(g('half_l1_a').max()),half_l2_lower=float(g('half_l2_a').max()),half_l2_upper=float(g('half_l2_a').max())))
            der=audit_der(dr,case,kw,clock,leg,base,h0,bad0,energy,ds,dl,label);summary.extend(der)
            readback.append(dict(label=label,case=case,rows=26280,adverse=sum(r['adverse_hours'] for r in der),rescued=sum(r['rescued_hours'] for r in der),introduced=sum(r['introduced_hours'] for r in der),new_AC=0))
            with np.load(out/(case+'.npz'),allow_pickle=False) as z:
                for n,v in [('timestamp',clock),('metric_keys',TK),('flag_keys',TF),('house_ids',HOUSES),('house_leg',leg),('taps',TAPS)]:np.testing.assert_array_equal(z[n],v)
                a=z['metrics'];h=z['house_voltage_v'];valid=z['converged'];ev=z['evidence'];f=z['flags']
            require(a.shape==(2,8760,len(TK)) and h.shape==(2,8760,8) and f.shape==(2,8760,len(TF)),'tap shape')
            require(np.isin(ev,[1,2]).all() and valid[ev==1].all() and np.isfinite(a[valid,:len(COMMON)]).all() and np.isnan(a[~valid]).all(),'tap common finite')
            require(np.isnan(a[ev==1,len(COMMON):]).all() and np.isnan(h[ev==1]).all() and np.isnan(h[~valid]).all(),'unknown per-leg data retained')
            known=valid&(ev==2);require(np.isfinite(a[known]).all() and np.isfinite(h[known]).all(),'tap detail finite')
            np.testing.assert_array_equal(f,calc_tap_flags(a,valid))
            g=lambda key:a[...,TI[key]]
            near((g('primary_kw')-kw.sum(axis=1)[None,:])[valid],g('loss_w')[valid]/1000)
            near(g('primary_a')[known],np.hypot(g('primary_kw'),g('primary_kvar'))[known]*1000/7621)
            near(g('loss_w')[known],(g('coil_w')+g('line_w')+g('excitation_w'))[known])
            near(g('min_house_pu')[known],h[known].min(axis=1)/120);near(g('max_house_pu')[known],h[known].max(axis=1)/120)
            near(g('max_half_a')[known],np.maximum(g('half_l1_a'),g('half_l2_a'))[known])
            np.testing.assert_array_equal(g('conductor_overload')[known],(g('max_conductor_excess_a')[known]>1e-8).astype(int))
            require((g('loss_w')[valid]>=0).all() and abs(g('balance_w')[valid]).max()<=2 and abs(g('u1_current_a')[valid]).max()<1e-8 and (g('primary_kw')[valid]>=0).all(),'tap electrical closure')
            require((g('min_all_lv_pu')[valid]<=g('min_house_pu')[valid]+1e-12).all() and (g('max_all_lv_pu')[valid]>=g('max_house_pu')[valid]-1e-12).all() and (g('min_all_lv_pu')[valid]<=g('u1_ll_v')[valid]/240+1e-12).all() and (g('max_all_lv_pu')[valid]>=g('u1_ll_v')[valid]/240-1e-12).all(),'tap all-terminal invariant')
            for k,tap in enumerate(TAPS):
                prev=prior[(prior.label==label)&(prior.case==case)&(prior.tap==tap)].set_index('timestamp')
                r=ev[k]==1;np.testing.assert_array_equal(clock[r],np.sort(prev.index.to_numpy()));np.testing.assert_array_equal(a[k,r,:len(COMMON)],prev.loc[clock[r],list(COMMON)].to_numpy())
                ok=valid[k];kn=known[k];unknown=r;bad=f[k,:,2:].any(axis=1)
                require(kn.any() and unknown.any(),'known/unknown coverage')
                for j in (0,1):
                    near(g('min_house_l'+str(j+1)+'_pu')[k,kn],h[k,kn][:,leg==j].min(axis=1)/120)
                    near(g('max_house_l'+str(j+1)+'_pu')[k,kn],h[k,kn][:,leg==j].max(axis=1)/120)
                near(f[k,r,2]|f[k,r,3],prev.loc[clock[r],'all_lv_violation'].to_numpy())
                near((~bad[r]).astype(int),prev.loc[clock[r],'pass_screen'].to_numpy())
                item=dict(label=label,case=case,mode='TAP_ONLY',tap=tap,**transition(bad0,bad),house_low_hours=int(f[k,:,0].sum()),house_high_hours=int(f[k,:,1].sum()),all_lv_low_hours=int(f[k,:,2].sum()),all_lv_high_hours=int(f[k,:,3].sum()),half_overload_hours=int(f[k,:,4].sum()),min_house_pu=float(g('min_house_pu')[k,ok].min()),max_all_lv_pu=float(g('max_all_lv_pu')[k,ok].max()),max_half_a=float(g('max_half_a')[k,ok].max()),max_neutral_a=float(g('max_neutral_a')[k,ok].max()),import_kwh=float(g('primary_kw')[k,ok].sum()),loss_kwh=float(g('loss_w')[k,ok].sum()/1000),known_leg_hours=int(kn.sum()))
                # Exact whole-network extrema; per-leg extrema bounded wherever earlier sample
                # archive lacked per-leg fields. Bounds are for converged hours only.
                for j in (1,2):
                    mn=float(g('min_house_l'+str(j)+'_pu')[k,kn].min());mx=float(g('half_l'+str(j)+'_a')[k,kn].max())
                    item['min_l'+str(j)+'_lower']=min(mn,float(g('min_house_pu')[k,unknown].min()));item['min_l'+str(j)+'_upper']=mn
                    item['half_l'+str(j)+'_lower']=mx;item['half_l'+str(j)+'_upper']=max(mx,float(g('max_half_a')[k,unknown].max()))
                summary.append(item)
                for t in np.flatnonzero(bad):adverse.append(dict(label=label,case=case,tap=tap,timestamp=clock[t],evidence=int(ev[k,t]),**{n:int(f[k,t,j]) for j,n in enumerate(TF)}))
            require(counts[case]['new_AC']==int((ev==2).sum()) and counts[case]['archive_reuse']==int((ev==1).sum()) and counts[case]['nonconverged']==int((~valid).sum()),'tap counts')
    df=pd.DataFrame(summary)
    require(len(df)==36 and len(readback)==6 and len(witness)==24 and len(counts)==6,'audit scope')
    require(sum(x['adverse'] for x in readback)==rec['adverse_case_hours'],'ER53d all adverse')
    # Matched conductor upgrades and tap/DER annual loss value (historical proxy only).
    for hyp in HYPOTHESES:
        a=df[df.case==ident(hyp,'2')];b=df[df.case==ident(hyp,'1/0')]
        for x in a.itertuples():
            y=b[(b['mode']==x.mode)&(b.tap==x.tap)]
            require(len(y)==1,'matched mitigation')
            y=y.iloc[0];saved=float(x.loss_kwh-y.loss_kwh)
            economics.append(dict(label=label,hypothesis=hyp,mode=x.mode,tap=x.tap,adverse_reduction_hours=int(x.adverse_hours-y.adverse_hours),loss_savings_kwh=saved,annual_usd_proxy=saved*.29,discounted_25y_6pct_usd=saved*.29*(1-1.06**-25)/.06))
    for n,table in [('mitigation_summary.csv',df),('tap_adverse.csv',pd.DataFrame(adverse,columns=['label','case','tap','timestamp','evidence',*TF])),('er53d_readback.csv',pd.DataFrame(readback)),('conductor_value_proxy.csv',pd.DataFrame(economics))]:
        table.to_csv(out/n,index=False,lineterminator='\n')
    names=[ident(h,t)+'.npz' for h in HYPOTHESES for t in TRUNKS]+['mitigation_summary.csv','tap_adverse.csv','er53d_readback.csv','conductor_value_proxy.csv','witnesses.json','counts.json']
    files={n:(out/n).read_bytes() for n in names}
    rec2=dict(stage='ER53E_TAP_MITIGATION',pipeline=pub.gate(),source_commit=os.environ.get('ER53E_SOURCE_SHA'),label=label,parent_files_verified=13,parent_annual_rows=157680,parent_adverse_rows=rec['adverse_case_hours'],grid_files_verified=12,tap_case_hours=105120,new_AC=sum(x['new_AC'] for x in counts.values()),archive_reuse=sum(x['archive_reuse'] for x in counts.values()),nonconverged=sum(x['nonconverged'] for x in counts.values()),dss_witnesses=len(witness),dss_native_included_in_new_AC=True,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    require(rec2['new_AC']+rec2['archive_reuse']==105120,'tap coverage')
    files['receipt.json']=pub.canonical(rec2);(out/'receipt.json').write_bytes(files['receipt.json'])
    mode='er53e-tap-'+label;prefix=pub.destination(mode,rec2['pipeline']);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=rec2['pipeline'],execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53E_RECEIPT '+json.dumps(rec2,allow_nan=False),flush=True);pub.publish_exact(mode,prefix,result,rec2['pipeline'])
    require(rec2['nonconverged']==0,'retained nonconvergence')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['produce','audit']);ap.add_argument('label',choices=LABELS);a=ap.parse_args();pub.gate();(produce if a.mode=='produce' else audit)(a.label)
