"""ER5.4d: annual nominal grid-only Study B using signed ER54c geometry.
No DER sizing, phase changes, new service lengths, or prior peak re-solves."""
import argparse,io,json,os
import numpy as np
import pandas as pd
from adapter import ROOT,load_sources,aac,table
from kernel import solve
from qualify import compare
from er52_grid import spec
from er53c_chronology import archive
from er53a_screen import near,readcsv
from case1.workflows import runner_signed_publication_v1 as pub
BASE='case1/studies/architecture_comparison/outputs/er54c_studyb_witnesses/pipeline_3194794898/'
HASH='f1a8fa25cdfdd6323d84c5c5e6b7b35a46b53acb58e8879f4109092383c4a599'
SITES={'N12':'B_G0329_S1','N14':'B_G0391_S1'}
HYP=('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK')
KEYS=('min_house_pu','max_house_pu','min_all_lv_pu','max_all_lv_pu','max_half_a','primary_a','primary_kw','loss_w','max_neutral_a','max_conductor_excess_a','half_l1_a','half_l2_a','primary_kvar','coil_w','line_w','excitation_w','iterations')
FLAGS=('strict_fail','reference_engineering_fail','house_reference_fail','half_overload','primary_overload','conductor_overload','export','nonconverged')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def main(site,label,topology):
    pipeline=pub.gate();raw,rec=archive(BASE,HASH,5)
    require(rec['converged_witnesses']==148 and rec['native_nonconverged']==0,'ER54c receipt')
    geom=json.loads(raw['geometry.json']);w=readcsv(raw['witnesses.csv'])
    require(len(geom)==24 and len(w)==148,'parent coverage')
    source=load_sources();profiles=source[-1];clock=profiles.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
    expect={ (x['hypothesis'],x['house']):(0 if x['leg']=='L1' else 1,int(x['profile_index'])) for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A0'}
    require(len(expect)==102,'terminal source coverage')
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    sid=SITES[site];out=ROOT/'remote-research'/('er54d-'+site+'-'+label+'-'+topology);out.mkdir(parents=True,exist_ok=False)
    sums=[];witness=[];files={};counts=dict(new_AC=0,compact_reuse=0,nonconverged=0)
    for hyp in HYP:
        gg=[g for g in geom if (g['site'],g['label'],g['topology'],g['hypothesis'])==(sid,label,topology,hyp)]
        require(len(gg)==1,'geometry key');g=gg[0];hs=g['members'];terms=g['terminals']
        require(len(hs)==int(site[1:]) and set(hs)==set(terms) and 'H08' not in hs,'roster')
        require(all(tuple(terms[h][1:])==expect[hyp,h] for h in hs),'same frozen terminals')
        z0=aac('1/0');edges=[]
        for a in g['edges']:
            require(a['conductors']==[0,1,2] and a['cap_a']==75 and a['length_m']>0,'qualified edge')
            edges.append((a['parent'],a['child'],tuple(a['conductors']),z0*a['length_m']/1000,float(a['cap_a'])))
        near(sum(a['length_m'] for a in g['edges']),g['base_length_m']*route)
        kw=profiles[[terms[h][2] for h in hs]].to_numpy(float)
        require(kw.shape==(8760,len(hs)) and np.isfinite(kw).all() and (kw>=0).all(),'demand')
        near(kw.sum(axis=0),1898.);gross=kw.sum(axis=1);peak=int(gross.argmax())
        vp,ip=spec(dict(edges=edges,terms=terms,pf=pf,route=route))
        vk=np.array([x[3] for x in vp]);vb=np.array([x[4] for x in vp]);ik=np.array([x[2] for x in ip]);lim=np.array([x[3] for x in ip])
        hi=[list(vk).index(terms[h][0]+':L'+str(terms[h][1]+1)+'N') for h in hs]
        qf=np.tan(np.arccos(pf))
        for rating in (5,10):
            data=np.full((8760,len(KEYS)),np.nan);v=np.full((8760,len(vp)),np.nan);i=np.full((8760,len(ip)),np.nan)
            flags=np.zeros((8760,len(FLAGS)),np.uint8);ev=np.zeros(8760,np.uint8)
            old=w[(w.scope=='B_NETWORK')&(w.site==sid)&(w.label==label)&(w.topology==topology)&(w.hypothesis==hyp)&(w.rating_kva==rating)&(w.fixture=='PEAK_NOMINAL')]
            require(len(old)==1,'peak exact prior');o=old.iloc[0];require(o.status=='PASS' and o.timestamp==clock[peak] and o.source_pu==1 and o.tap==0,'prior state');near(o.gross_kw,gross[peak])
            d={k:float(o[k]) for k in KEYS[:9]}
            native=json.loads(o.native_flags);co=any(x.startswith('CONDUCTOR:') for x in native)
            def classify(r,cond):
                hh=r[0]<.90 or r[1]>1.10;half=r[4]>rating*1000/240+1e-8;pri=r[5]>rating*1000/7621+1e-8;ex=r[6]<-1e-8
                eng=hh or half or pri or cond or ex;strict=eng or r[2]<.95 or r[3]>1.05
                return np.array([strict,eng,hh,half,pri,cond,ex,False],np.uint8)
            data[peak,:9]=[d[k] for k in KEYS[:9]];flags[peak]=classify(data[peak],co)
            require(bool(flags[peak,0])==bool(o.strict_adverse) and bool(flags[peak,1])==bool(o.reference_engineering_adverse),'peak classification parity')
            ev[peak]=1;counts['compact_reuse']+=1
            near(d['primary_kw'],gross[peak]+d['loss_w']/1000,2e-6)
            checked=False
            for t in range(8760):
                if t==peak:continue
                ls=[(terms[h][0],terms[h][1],2,complex(1000*float(x),1000*float(x)*qf)) for h,x in zip(hs,kw[t])]
                counts['new_AC']+=1
                try:
                    if not checked:
                        a,e=compare(rating,edges,ls,1.,0);witness.append(dict(hypothesis=hyp,rating_kva=rating,hour=t,**e));checked=True
                    else:a=solve(rating,edges,ls,1.,0)
                except RuntimeError as err:
                    if str(err)!='NONCONVERGED':raise
                    ev[t]=3;flags[t,0]=flags[t,1]=flags[t,7]=1;counts['nonconverged']+=1;continue
                v[t]=[abs(a['v'][n][j]-a['v'][n][b]) for n,j,b,_,_ in vp];i[t]=[abs(a['branch'][ch][j]) for ch,j,_,_ in ip]
                hv=v[t,hi]/120;allv=v[t]/vb
                loss=a['coil_w']+a['line_w']+a['excitation_w'];ce=float((i[t]-lim).max())
                data[t]=[hv.min(),hv.max(),allv.min(),allv.max(),max(a['half_a']),a['primary_a'],a['primary_va'].real/1000,loss,max(abs(b[2]) for b in a['branch'].values()),ce,*a['half_a'],a['primary_va'].imag/1000,a['coil_w'],a['line_w'],a['excitation_w'],a['iterations']]
                require(np.isfinite(data[t]).all() and abs((data[t,6]-gross[t])*1000-loss)<=2,'power balance')
                flags[t]=classify(data[t],ce>1e-8);ev[t]=2
            require(checked and (ev>0).all() and (ev==1).sum()==1,'case evidence')
            ok=ev!=3;full=ev==2;require(np.isfinite(data[ok,:9]).all() and np.isnan(v[~full]).all() and np.isnan(i[~full]).all(),'compact/failed scope')
            name=hyp+'_T'+str(rating)+'.npz'
            np.savez_compressed(out/name,timestamp=clock,house_ids=np.array(hs),house_legs=np.array([terms[h][1] for h in hs]),house_demand_kw=kw,metrics=data,metric_keys=np.array(KEYS),flags=flags,flag_keys=np.array(FLAGS),evidence=ev,voltage_v=v,voltage_keys=vk,voltage_base=vb,current_a=i,current_keys=ik,current_limit=lim,house_voltage_indices=np.array(hi))
            files[name]=(out/name).read_bytes()
            with np.load(io.BytesIO(files[name]),allow_pickle=False) as zz:
                for k,arr in [('metrics',data),('flags',flags),('evidence',ev),('voltage_v',v),('current_a',i)]:np.testing.assert_array_equal(zz[k],arr)
            row=dict(site=site,label=label,topology=topology,hypothesis=hyp,rating_kva=rating,rows=8760,converged=int(ok.sum()),nonconverged=int((~ok).sum()),annual_energy_complete=bool(ok.all()),compact_reuse=1,new_AC_attempts=8759,route_m=g['route_length_m'],annual_demand_kwh=float(gross.sum()),solved_demand_kwh=float(gross[ok].sum()),solved_import_kwh=float(data[ok,6].sum()),solved_loss_kwh=float(data[ok,7].sum()/1000),min_house_pu=float(data[ok,0].min()),max_house_pu=float(data[ok,1].max()),min_all_lv_pu=float(data[ok,2].min()),max_all_lv_pu=float(data[ok,3].max()),max_half_a=float(data[ok,4].max()),max_primary_a=float(data[ok,5].max()),max_neutral_a=float(data[ok,8].max()),**{k+'_hours':int(flags[:,j].sum()) for j,k in enumerate(FLAGS)})
            sums.append(row);(out/'summary.csv').write_text(pd.DataFrame(sums).to_csv(index=False),encoding='utf-8');print('ER54D_CASE '+json.dumps(row,allow_nan=False),flush=True)
    require(len(sums)==len(witness)==6 and counts['new_AC']==52554 and counts['compact_reuse']==6,'job coverage')
    files['summary.csv']=pd.DataFrame(sums).to_csv(index=False,lineterminator='\n').encode()
    files['dss_witnesses.csv']=pd.DataFrame(witness).to_csv(index=False,lineterminator='\n').encode()
    receipt=dict(stage='ER54D_STUDYB_ANNUAL_GRID',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),site=site,label=label,topology=topology,retained_rows=52560,annual_trajectories=6,dss_witnesses=6,new_LP=0,**counts,output_sha256={k:pub.sha(b) for k,b in files.items()})
    files['receipt.json']=pub.canonical(receipt)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='er54d-'+site+'-'+label+'-'+topology;prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=counts['new_AC'],files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER54D_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('site',choices=list(SITES));a.add_argument('label',choices=['PF98_L10','PF95_L16']);a.add_argument('topology',choices=['STAR','MST']);x=a.parse_args();main(x.site,x.label,x.topology)
