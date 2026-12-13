"""ER5.4b bounded corrected C1a/A1 annual nominal fixed P replay.
Same signed physical graphs, 120V fixed household terminals, corrected R20 commands.
No new physical assumptions, no controller tuning. Prior witness exact keys reused
as compact records; unavailable per-node details explicitly not claimed.
"""
import argparse,io,json,os
import numpy as np
import pandas as pd
from er54a_c1a_witness import ROOT,build_a,load_sources,loads,load_matrix,spec,compare,solve,HYPOTHESES,TRUNKS,annual_energy
from er53c_chronology import archive,DEV
from er53a_screen import near,readcsv
from er53d_annual import MODEL
from case1.workflows import runner_signed_publication_v1 as pub
A='case1/studies/architecture_comparison/outputs/er54a_c1a_witnesses/pipeline_3192930019/'
AH='da065dccad87ddfdb3f5159c51d88ba3004d0a456fc7370360bbfed8005dbdd8'
KEYS=('min_house_pu','max_house_pu','min_all_lv_pu','max_all_lv_pu','u1_ll_v','primary_kw','max_half_a','primary_a','max_conductor_excess_a','loss_w','u1_current_a')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def main(label):
    pipeline=pub.gate();raw,rec=archive(A,AH,3);w=readcsv(raw['witnesses.csv']);geo=json.loads(raw['geometry.json'])
    require(len(w)==60 and len(geo)==24 and rec['witnesses']==60,'witness coverage')
    source=load_sources();e=annual_energy();e=e[e.reserve==.2];out=ROOT/'remote-research'/('er54b-'+label);out.mkdir(parents=True,exist_ok=False)
    rows=[];wit=[];files={};counts=dict(new_AC=0,archive_requests=0,idle_base_reuse=0,nonconverged=0)
    for hyp in HYPOTHESES:
        base=build_a(source,label,hyp);kw,clock=load_matrix(source,base);gross=kw.sum(axis=1);np.testing.assert_array_equal(e.timestamp,clock);near(e.demand_kw,gross)
        cmds=e.inverter_p_kw.to_numpy();peak=int(gross.argmax())
        def checkgeo(m,trunk):
            x=[a for a in geo if a['label']==label and a['hypothesis']==hyp and a['trunk']==trunk]
            require(len(x)==1 and x[0]['edge_audit']==m['edge_audit'],'qualified graph parity')
        checkgeo(base,'NONE')
        def state(m,t,p,site,witness):
            ls=loads(m,kw[t])+([('U1',0,1,complex(-1000*p,0))] if site else [])
            try:
                if witness:
                    o,err=compare(5,m['edges'],ls,1.,0);wit.append(dict(label=label,hypothesis=hyp,trunk=site or 'NONE',hour=t,injection_kw=p,**err))
                else:o=solve(5,m['edges'],ls,1.,0)
            except RuntimeError as err:
                counts['nonconverged']+=1;(out/'failure.json').write_bytes(pub.canonical(dict(label=label,hypothesis=hyp,site=site,hour=t,p=p,counts=counts,error=str(err))));raise
            counts['new_AC']+=1
            vp,ip=spec(m);pu=np.array([abs(o['v'][n][a]-o['v'][n][b])/v for n,a,b,_,v in vp]);hv=[abs(o['v'][v][leg]-o['v'][v][2])/120 for v,leg,_ in m['terms'].values()]
            ul=float(abs(o['v']['U1'][0]-o['v']['U1'][1])) if site else float(abs(o['v']['N91732752'][0]-o['v']['N91732752'][1]))
            cur=float(abs(o['branch']['U1'][0])) if site else 0.
            ce=max(float(abs(o['branch'][ch][j])-cap) for ch,j,_,cap in ip)
            r=np.array([min(hv),max(hv),pu.min(),pu.max(),ul,o['primary_va'].real/1000,max(o['half_a']),o['primary_a'],ce,o['coil_w']+o['line_w']+o['excitation_w'],cur])
            near(r[5],gross[t]-p+r[9]/1000)
            return r,0
        def prior(trunk):
            x=w[(w.label==label)&(w.hypothesis==hyp)&(w.trunk==trunk)&(w.source_pu==1)&(w.tap==0)]
            require(len(x)==1 and x.timestamp.iloc[0]==clock[peak] and x.injection_kw.iloc[0]==0,'prior exact key')
            a=x.iloc[0];fl=json.loads(a.native_flags);conductor=any(v.startswith('CONDUCTOR') for v in fl);primary=any(v.startswith('PRIMARY_CURRENT') for v in fl)
            # Archive has native flags, not actual primary current or conductor excess.
            r=np.array([a.min_house_pu,a.max_house_pu,a.min_all_lv_pu,a.max_all_lv_pu,a.u1_ll_v,a.primary_kw,a.max_half_a,np.nan,np.nan,a.loss_w,0.])
            counts['archive_requests']+=1
            return r,int(primary)*1+int(conductor)*2
        # Grid-only A1 retains the original no-spur network. Exact prior peak reused.
        b=np.empty((8760,len(KEYS)));flag=np.zeros(8760,np.int16);evidence=np.full(8760,2,np.uint8)
        for t in range(8760):
            if t==peak:b[t],flag[t]=prior('NONE');evidence[t]=1
            else:b[t],flag[t]=state(base,t,0.,None,t==0)
        def save(trunk,a,f,ev,p,kind):
            ix={k:i for i,k in enumerate(KEYS)};g=lambda k:a[:,ix[k]]
            half=g('max_half_a')>5000/240+1e-8;pri=np.where(np.isfinite(g('primary_a')),g('primary_a')>5000/7621+1e-8,(f&1)!=0);co=np.where(np.isfinite(g('max_conductor_excess_a')),g('max_conductor_excess_a')>1e-8,(f&2)!=0)
            ex=g('primary_kw')<-1e-8;hh=(g('min_house_pu')<.90)|(g('max_house_pu')>1.10)
            dev=(g('u1_current_a')>DEV[MODEL][1]+1e-8)|((p>1e-9)&((g('u1_ll_v')<=211.2)|(g('u1_ll_v')>=264)))
            strict=(g('min_all_lv_pu')<.95)|(g('max_all_lv_pu')>1.05)|half|pri|co|ex|dev
            if trunk!='NONE':strict|=(g('u1_ll_v')<228)|(g('u1_ll_v')>252)
            eng=hh|half|pri|co|ex|dev
            near(g('primary_kw'),gross-p+g('loss_w')/1000)
            require((ev>0).all(),'state evidence')
            name=hyp+'_AAC'+trunk.replace('/','_')+'.npz'
            np.savez_compressed(out/name,metrics=a,metric_keys=np.array(KEYS),timestamp=clock,injection_kw=p,evidence=ev,compact_flags=f,strict_fail=strict,reference_engineering_fail=eng,house_reference_fail=hh,device_fail=dev)
            files[name]=(out/name).read_bytes()
            with np.load(io.BytesIO(files[name]),allow_pickle=False) as z:np.testing.assert_array_equal(z['metrics'],a);np.testing.assert_array_equal(z['strict_fail'],strict)
            rows.append(dict(label=label,hypothesis=hyp,trunk=trunk,mode=kind,rows=8760,strict_adverse_hours=int(strict.sum()),engineering_adverse_hours=int(eng.sum()),house_reference_adverse_hours=int(hh.sum()),device_adverse_hours=int(dev.sum()),half_overload_hours=int(half.sum()),primary_overload_hours=int(pri.sum()),conductor_overload_hours=int(co.sum()),export_hours=int(ex.sum()),primary_import_kwh=float(g('primary_kw').sum()),loss_kwh=float(g('loss_w').sum()/1000),min_house_pu=float(g('min_house_pu').min()),max_all_lv_pu=float(g('max_all_lv_pu').max()),min_u1_v=float(np.nanmin(g('u1_ll_v'))) if trunk!='NONE' else np.nan,max_u1_v=float(np.nanmax(g('u1_ll_v'))) if trunk!='NONE' else np.nan,compact_rows=int((ev==1).sum()),idle_reused=int((ev==3).sum()),new_rows=int((ev==2).sum())))
        save('NONE',b,flag,evidence,np.zeros(8760),'A1_GRID_ONLY')
        # Exact idle equivalence established in ER54a. Retain base endpoint LL in
        # metric slot u1_ll_v (base has no U1), use for zero-P C1a states.
        # Compact peak C1a witnesses supply their own U1 voltage.
        for trunk in TRUNKS:
            m=build_a(source,label,hyp,trunk);checkgeo(m,trunk)
            a=np.empty_like(b);f=np.zeros(8760,np.int16);ev=np.full(8760,2,np.uint8);checked=False
            for t,p in enumerate(cmds):
                if p==0 and t==peak:a[t],f[t]=prior(trunk);ev[t]=1
                elif p==0:
                    require(np.isfinite(b[t,4]),'base endpoint voltage')
                    a[t]=b[t];f[t]=flag[t];ev[t]=3;counts['idle_base_reuse']+=1
                else:
                    a[t],f[t]=state(m,t,float(p),trunk,not checked);checked=True

            save(trunk,a,f,ev,cmds,'C1A_DER_R20')
        print('ER54B_CASE '+json.dumps(dict(label=label,hypothesis=hyp,counts=counts)),flush=True)
    require(len(rows)==12 and len(wit)<=12 and counts['nonconverged']==0,'annual coverage')
    require(sum(x['new_rows'] for x in rows)==counts['new_AC'],'new rows');require(sum(x['compact_rows'] for x in rows)==counts['archive_requests'],'reuse rows')
    files['summary.csv']=pd.DataFrame(rows).to_csv(index=False,lineterminator='\n').encode();files['dss_witnesses.csv']=pd.DataFrame(wit).to_csv(index=False,lineterminator='\n').encode()
    receipt=dict(stage='ER54B_C1A_A1_ANNUAL',pipeline=pipeline,source_commit=os.environ.get('ER_OVERNIGHT_SOURCE_SHA'),label=label,annual_trajectories=12,retained_rows=105120,dss_witnesses=len(wit),new_LP=0,**counts,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(receipt)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='er54b-annual-'+label;prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=counts['new_AC'],files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER54B_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('label',choices=['PF98_L10','PF95_L16']);main(a.parse_args().label)
