"""ER5.3d: independent ER5.3c policy readback and nominal annual C1b DER replay.
No redispatch, new hardware, optimized sizing, field claims, or new phase assignments.
"""
import argparse, io, json, os, sys, math
import numpy as np
import pandas as pd
from er52_grid import ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,spec,loads,load_matrix,load_sources,build,solve,compare
from er53c_chronology import archive,DEV,RESERVES,CAP,ETA,EB,HIST_CH,HIST_DIS
from er53a_screen import BASE,MANIFESTS,signed,near,readcsv
from er53b_source_tap import CAND,CAND_HASH
from case1.workflows import runner_signed_publication_v1 as pub
PARENT='case1/studies/architecture_comparison/outputs/er53c_chronology/pipeline_3191933706/'
PARENT_SHA='ba0c2f1158df4fe5046b96aa40286adc9471b82e563f48773478cc76fb19b68b'
KEYS=('primary_kw','primary_kvar','primary_a','half_l1_a','half_l2_a','coil_w','line_w','excitation_w','balance_w','iterations','min_all_lv_pu','max_all_lv_pu','min_l1n_pu','max_l1n_pu','min_l2n_pu','max_l2n_pu','min_ll_pu','max_ll_pu','u1_ll_v','u1_current_a','u1_neutral_a','max_neutral_a','max_conductor_loading','max_conductor_excess_a','secondary_l1_kw','secondary_l2_kw')
IX={n:i for i,n in enumerate(KEYS)}
MODEL=next(iter(DEV))
def require(ok,msg):
    if not ok:raise ValueError(msg)
def folder(label):
    require(label in LABELS,'label');return ROOT/'remote-research'/('er53d-'+label)
def policy_inputs(source):
    raw,rec=archive(PARENT,PARENT_SHA,6)
    require(rec['energy_rows']==52560 and rec['sample_rows']==1116 and rec['nonconverged_sample_rows']==0,'parent receipt')
    cand,_=archive(CAND,CAND_HASH,4)
    pvdf=readcsv(cand['pv_candidate_hourly.csv']);energy=readcsv(raw['energy_hourly.csv']);samples=readcsv(raw['coupled_samples.csv'])
    es=readcsv(raw['energy_summary.csv']);require(len(es)==6 and len(energy)==52560 and len(samples)==1116,'parent coverage')
    require(not energy.duplicated(['model','reserve','timestamp']).any() and not samples.duplicated(['model','reserve','label','case','timestamp']).any(),'parent unique')
    base=build(source,LABELS[0],HYPOTHESES[0],TRUNKS[0],True);kw,clock=load_matrix(source,base);d=kw.sum(axis=1)
    commands=[];frames={};max_error=0.;comparisons=0
    fields=['soc_start_kwh','soc_end_kwh','inverter_p_kw','pv_direct_dc_kw','charge_dc_kw','discharge_dc_kw','curtail_dc_kw','energy_import_kw']
    # Independent causal law, expressed as explicit surplus/deficit branches rather than calling producer step().
    for model,(rated,current,bc) in DEV.items():
        h=pvdf[pvdf.model==model];np.testing.assert_array_equal(h.timestamp,clock)
        require((h.absolute_limit_flag==0).all(),'PV absolute flags')
        pv=h.post_loss_proxy_kw.to_numpy()
        pcap=min(rated,current*211.2/1000);bcap=min(bc,250.)*44.8/1000
        chcap=min(HIST_CH,bcap);discap=min(HIST_DIS,bcap)
        for reserve in RESERVES:
            g=energy[(energy.model==model)&(energy.reserve==reserve)].reset_index(drop=True)
            np.testing.assert_array_equal(g.timestamp,clock);near(g.demand_kw,d);near(g.pv_available_dc_kw,pv)
            floor=CAP*reserve
            def cycle(initial):
                out=[];state=initial
                for gen,load in zip(pv,d):
                    start=state;req=min(load,pcap)/ETA
                    if gen>=req:
                        direct=req;dis=0.;ch=min(gen-req,chcap,(CAP-state)/EB);ch=max(0.,ch)
                    else:
                        direct=gen;ch=0.;dis=min(req-gen,discap,max(0.,state-floor)*EB)
                    state=start+EB*ch-dis/EB
                    ac=ETA*(direct+dis)
                    out.append((start,state,ac,direct,ch,dis,gen-direct-ch,load-ac))
                return state,np.array(out)
            initial=floor
            for n in range(1,31):
                end,_=cycle(initial)
                if abs(end-initial)<=1e-9:break
                initial=end
            else:raise ValueError('independent warm-up')
            end,a=cycle(initial)
            delta=np.max(abs(g[fields].to_numpy()-a))
            require(delta<=1e-8 and abs(end-initial)<=1e-9,'independent policy replay')
            max_error=max(max_error,float(delta));comparisons+=a.size
            sr=es[(es.model==model)&(es.reserve==reserve)].iloc[0]
            near([initial,end,g.energy_import_kw.sum(),g.curtail_dc_kw.sum(),g.charge_dc_kw.sum(),g.discharge_dc_kw.sum()],[sr.soc_start_kwh,sr.soc_end_kwh,sr.energy_import_kwh,sr.curtail_dc_kwh,sr.battery_charge_dc_kwh,sr.battery_discharge_dc_kwh])
            frames[model,reserve]=g
    for reserve in RESERVES:
        a,b=[frames[k,reserve] for k in DEV]
        # Exact value equality required to reduce 6 to 3 annual schedules, not assumed from summary.
        np.testing.assert_array_equal(a[fields+['demand_kw','pv_available_dc_kw']],b[fields+['demand_kw','pv_available_dc_kw']])
        commands.append(a.inverter_p_kw.to_numpy())
    return kw,clock,np.array(commands),frames,samples,dict(files=7,energy_rows=52560,comparisons=comparisons,max_policy_delta=max_error,identical_candidate_pairs=3)
def indices(m,vp,ip):
    hi=[next(j for j,r in enumerate(vp) if r[:3]==(m['terms'][h][0],m['terms'][h][1],2)) for h in HOUSES]
    vi=[[j for j,r in enumerate(vp) if r[1:3]==ab] for ab in [(0,2),(1,2),(0,1)]]
    ui=next(j for j,r in enumerate(vp) if r[3]=='U1:L1L2')
    ni=[j for j,r in enumerate(ip) if r[1]==2]
    uii=[next(j for j,r in enumerate(ip) if r[0]=='U1' and r[1]==k) for k in range(3)]
    vb=np.array([v[4] for v in vp]);lim=np.array([v[3] for v in ip])
    return hi,vi,ui,ni,uii,vb,lim
def compact(v,i,x,root_power,ix):
    hi,vi,ui,ni,uii,vb,lim=ix;pu=v/vb
    return np.array([*x[2:],pu.min(),pu.max(),*[val for k in vi for val in (pu[k].min(),pu[k].max())],v[ui],max(i[uii[0]],i[uii[1]]),i[uii[2]],max(i[ni]),max(i/lim),max(i-lim),*root_power]),v[hi]
def state(m,kw,p,vp,ip,ix):
    ls=loads(m,kw)+[('U1',0,1,complex(-1000*p,0))]
    o=solve(5,m['edges'],ls,1.,0)
    v=np.array([abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
    x=[kw.sum(),0.,o['primary_va'].real/1000,o['primary_va'].imag/1000,o['primary_a'],*o['half_a'],o['coil_w'],o['line_w'],o['excitation_w'],o['p_balance_w'],o['iterations']]
    sec=o['v']['sec'];power=np.real((sec[:2]-sec[2])*np.conj(o['root_i'][:2]))/1000
    return compact(v,i,x,power,ix)
def flags(a,h,p,valid):
    g=lambda k:a[...,IX[k]]
    low=(h<114).any(axis=-1);high=(h>126).any(axis=-1)
    al=g('min_all_lv_pu')<.95;ah=g('max_all_lv_pu')>1.05
    hw=(g('half_l1_a')>5000/240+1e-8)|(g('half_l2_a')>5000/240+1e-8)
    pr=g('primary_a')>5000/7621+1e-8;co=g('max_conductor_excess_a')>1e-8
    ex=g('primary_kw')<-1e-8
    u1=(g('u1_ll_v')<228)|(g('u1_ll_v')>252)
    dev=(g('u1_current_a')>DEV[MODEL][1]+1e-8)|((p>1e-9)&((g('u1_ll_v')<=211.2)|(g('u1_ll_v')>=264)))
    out=np.stack([low,high,al,ah,hw,pr,co,ex,u1,dev,~valid],axis=-1)
    out[~valid,:-1]=False
    return out
FLAG_KEYS=('house_low','house_high','all_lv_low','all_lv_high','half_overload','primary_overload','conductor_overload','export','u1_band','device_fail','nonconverged')
def produce(label):
    source=load_sources();kw,clock,cmd,frames,samples,replay=policy_inputs(source)
    out=folder(label);out.mkdir(parents=True,exist_ok=False)
    (out/'energy_replay.json').write_bytes(pub.canonical(replay));pre={};counts={}
    base=BASE+label+'/';man=json.loads(signed(base+'publication_manifest.json',MANIFESTS[label]))
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            case=ident(hyp,trunk);m=build(source,label,hyp,trunk,True);vp,ip=spec(m);ix=indices(m,vp,ip)
            q,cl=load_matrix(source,m);np.testing.assert_array_equal(q,kw);np.testing.assert_array_equal(cl,clock)
            path=base+case+'.npz';raw=signed(path,man['files'][path]['sha256'])
            with np.load(io.BytesIO(raw),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);np.testing.assert_array_equal(z['house_kw'],kw)
                np.testing.assert_array_equal(z['voltage_keys'],[v[3] for v in vp]);np.testing.assert_array_equal(z['current_keys'],[i[2] for i in ip])
                require(z['converged'].all(),'baseline convergence')
                vv=z['voltage_v'];ii=z['current_a'];xx=z['metrics']
            data=np.full((3,8760,len(KEYS)),np.nan);hv=np.full((3,8760,8),np.nan);valid=np.zeros((3,8760),bool);ev=np.zeros((3,8760),np.uint8)
            for t in range(8760):
                cache={}
                for r in range(3):
                    p=float(cmd[r,t])
                    if p==0.:
                        a,h=compact(vv[t],ii[t],xx[t],[np.nan,np.nan],ix);ev[r,t]=1
                    elif p in cache:
                        a,h=cache[p];ev[r,t]=3
                    else:
                        ev[r,t]=2
                        try:a,h=state(m,kw[t],p,vp,ip,ix)
                        except RuntimeError as err:
                            if str(err)!='NONCONVERGED':raise
                            a=np.full(len(KEYS),np.nan);h=np.full(8,np.nan)
                        cache[p]=(a,h)
                    data[r,t]=a;hv[r,t]=h;valid[r,t]=np.isfinite(a[0])
            f=flags(data,hv,cmd,valid)
            np.savez_compressed(out/(case+'.npz'),timestamp=clock,house_ids=np.array(HOUSES),house_leg=np.array([m['terms'][h][1] for h in HOUSES]),reserves=np.array(RESERVES),injection_kw=cmd,metrics=data,metric_keys=np.array(KEYS),house_voltage_v=hv,converged=valid,evidence=ev,flags=f,flag_keys=np.array(FLAG_KEYS))
            # Compare actual previously qualified sampled commands before extending claims.
            match=samples[(samples.label==label)&(samples.case==case)&(samples.model==MODEL)]
            for s in match.itertuples():
                t=int(np.flatnonzero(clock==s.timestamp)[0]);r=RESERVES.index(s.reserve)
                require(valid[r,t],'sample convergence');near(cmd[r,t],s.injection_kw)
                a=data[r,t];h=hv[r,t]
                near([a[IX['primary_kw']],a[IX['u1_ll_v']],a[IX['min_all_lv_pu']],a[IX['max_all_lv_pu']],max(a[3:5]),h.min()/120,h.max()/120],[s.primary_kw,s.u1_ll_v,s.min_all_lv_pu,s.max_all_lv_pu,s.max_half_a,s.min_house_pu,s.max_house_pu],1e-8)
            # New independent witnesses at maximum injection, worst house and max U1 in R20.
            # Includes daytime max U1 and peak load indirectly; unique keys only.
            ok=np.flatnonzero(valid[0]);require(len(ok)>0,'no converged R20')
            idx=sorted({int(cmd[0].argmax()),int(ok[hv[0,ok].min(axis=1).argmin()]),int(ok[data[0,ok,IX['u1_ll_v']].argmax()])})
            pre[case]=[]
            for t in idx:
                o,e=compare(5,m['edges'],loads(m,kw[t])+[('U1',0,1,complex(-1000*float(cmd[0,t]),0))],1.,0)
                near(abs(o['v']['U1'][0]-o['v']['U1'][1]),data[0,t,IX['u1_ll_v']])
                pre[case].append(dict(timestamp=clock[t],injection_kw=float(cmd[0,t]),**e))
            counts[case]=dict(archive=int((ev==1).sum()),new=int((ev==2).sum()),same=int((ev==3).sum()),nonconverged=int((~valid).sum()),sample_parity=len(match),witnesses=len(idx))
            (out/'witnesses.json').write_bytes(pub.canonical(pre))
            (out/'counts.json').write_bytes(pub.canonical(counts))
            print('ER53D_CASE '+json.dumps(dict(label=label,case=case,**counts[case])),flush=True)
def audit(label):
    source=load_sources();kw,clock,cmd,frames,samples,replay=policy_inputs(source);out=folder(label)
    require(json.loads((out/'energy_replay.json').read_bytes())==replay,'independent policy receipt parity')
    counts=json.loads((out/'counts.json').read_bytes());witness=json.loads((out/'witnesses.json').read_bytes())
    summary=[];adverse=[]
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            case=ident(hyp,trunk);m=build(source,label,hyp,trunk,True);leg=np.array([m['terms'][h][1] for h in HOUSES])
            with np.load(out/(case+'.npz'),allow_pickle=False) as z:
                for n,v in [('timestamp',clock),('metric_keys',KEYS),('flag_keys',FLAG_KEYS),('house_ids',HOUSES),('house_leg',leg),('reserves',RESERVES),('injection_kw',cmd)]:np.testing.assert_array_equal(z[n],v)
                a=z['metrics'];h=z['house_voltage_v'];valid=z['converged'];ev=z['evidence'];f=z['flags']
            require(a.shape==(3,8760,len(KEYS)) and h.shape==(3,8760,8) and f.shape==(3,8760,len(FLAG_KEYS)),'array shape')
            require(np.isfinite(a[valid,:-2]).all() and np.isfinite(h[valid]).all() and np.isnan(a[~valid]).all() and np.isnan(h[~valid]).all(),'finite/unknown')
            np.testing.assert_array_equal(ev==1,cmd==0.);require(valid[ev==1].all(),'archive valid')
            require(np.isnan(a[ev==1,-2:]).all() and np.isfinite(a[valid&(ev!=1),-2:]).all(),'signed leg evidence')
            np.testing.assert_array_equal(f,flags(a,h,cmd,valid))
            g=lambda k:a[...,IX[k]]
            loss=g('coil_w')+g('line_w')+g('excitation_w')
            d=np.broadcast_to(kw.sum(axis=1),cmd.shape)
            near((g('primary_kw')-d+cmd)[valid],loss[valid]/1000)
            require((loss[valid]>=0).all() and abs(g('balance_w')[valid]).max()<=2 and abs(g('u1_neutral_a')[valid]).max()<1e-8,'balance/neutral')
            near(g('u1_current_a')[valid]*g('u1_ll_v')[valid]/1000,cmd[valid])
            near(g('primary_a')[valid],np.hypot(g('primary_kw'),g('primary_kvar'))[valid]*1000/7621)
            known=valid&(ev!=1)
            near((g('secondary_l1_kw')+g('secondary_l2_kw'))[known],(d-cmd+g('line_w')/1000)[known])
            require((g('min_all_lv_pu')[valid]<=h[valid].min(axis=1)/120+1e-12).all() and (g('max_all_lv_pu')[valid]>=h[valid].max(axis=1)/120-1e-12).all(),'all terminal invariant')
            require((g('min_all_lv_pu')[valid]<=g('u1_ll_v')[valid]/240+1e-12).all() and (g('max_all_lv_pu')[valid]>=g('u1_ll_v')[valid]/240-1e-12).all(),'U1 invariant')
            for r,reserve in enumerate(RESERVES):
                ok=valid[r];bad=f[r,:,2:].any(axis=1);x=a[r];hv=h[r];ee=frames[MODEL,reserve]
                require(ok.any(),'no converged rows')
                v=lambda k:x[:,IX[k]]
                item=dict(label=label,case=case,reserve=reserve,rows=8760,converged=int(ok.sum()),adverse_hours=int(bad.sum()),archive_rows=int((ev[r]==1).sum()),new_rows=int((ev[r]==2).sum()),same_command_rows=int((ev[r]==3).sum()),energy_import_kwh=float(ee.energy_import_kw.sum()),ac_import_solved_kwh=float(np.maximum(v('primary_kw')[ok],0).sum()),ac_export_solved_kwh=float(np.maximum(-v('primary_kw')[ok],0).sum()),loss_solved_kwh=float(loss[r,ok].sum()/1000),min_house_l1_pu=float(hv[ok][:,leg==0].min()/120),min_house_l2_pu=float(hv[ok][:,leg==1].min()/120),max_house_l1_pu=float(hv[ok][:,leg==0].max()/120),max_house_l2_pu=float(hv[ok][:,leg==1].max()/120),min_all_lv_pu=float(v('min_all_lv_pu')[ok].min()),max_all_lv_pu=float(v('max_all_lv_pu')[ok].max()),min_u1_ll_v=float(v('u1_ll_v')[ok].min()),max_u1_ll_v=float(v('u1_ll_v')[ok].max()),max_half_l1_a=float(v('half_l1_a')[ok].max()),max_half_l2_a=float(v('half_l2_a')[ok].max()),max_primary_kva=float(np.hypot(v('primary_kw')[ok],v('primary_kvar')[ok]).max()),max_neutral_a=float(v('max_neutral_a')[ok].max()),max_conductor_loading=float(v('max_conductor_loading')[ok].max()),known_signed_leg_hours=int(known[r].sum()),reverse_l1_known_hours=int((v('secondary_l1_kw')<-1e-8).sum()),reverse_l2_known_hours=int((v('secondary_l2_kw')<-1e-8).sum()),pv_day_high_hours=int((f[r,:,3]&(ee.pv_available_dc_kw.to_numpy()>0)).sum()))
                item.update({k+'_hours':int(f[r,:,j].sum()) for j,k in enumerate(FLAG_KEYS)})
                summary.append(item)
                for t in np.flatnonzero(bad):
                    adverse.append(dict(label=label,case=case,reserve=reserve,timestamp=clock[t],injection_kw=cmd[r,t],**{k:int(f[r,t,j]) for j,k in enumerate(FLAG_KEYS)}))
    require(len(summary)==18 and len(counts)==len(witness)==6,'audit scope')
    pd.DataFrame(summary).to_csv(out/'summary.csv',index=False,lineterminator='\n')
    pd.DataFrame(adverse,columns=['label','case','reserve','timestamp','injection_kw',*FLAG_KEYS]).to_csv(out/'adverse.csv',index=False,lineterminator='\n')
    names=[ident(h,t)+'.npz' for h in HYPOTHESES for t in TRUNKS]+['summary.csv','adverse.csv','energy_replay.json','witnesses.json','counts.json']
    files={n:(out/n).read_bytes() for n in names}
    rec=dict(stage='ER53D_ANNUAL_NOMINAL',label=label,pipeline=pub.gate(),source_commit=os.environ.get('ER53D_SOURCE_SHA'),case_hours=157680,converged=sum(s['converged'] for s in summary),adverse_case_hours=len(adverse),new_AC=sum(x['new'] for x in counts.values()),archive_reuse=sum(x['archive'] for x in counts.values()),same_command_reuse=sum(x['same'] for x in counts.values()),dss_witnesses=sum(x['witnesses'] for x in counts.values()),additional_native_witness_solves=sum(x['witnesses'] for x in counts.values()),new_LP=0,energy_replay=replay,conditional_scope='nominal source/tap, fixed causal P commands, Q=0, no network feedback, no hardware adoption',output_sha256={k:pub.sha(v) for k,v in files.items()})
    require(rec['new_AC']+rec['archive_reuse']+rec['same_command_reuse']==157680,'evidence coverage')
    files['receipt.json']=pub.canonical(rec);(out/'receipt.json').write_bytes(files['receipt.json'])
    mode='er53d-annual-'+label;prefix=pub.destination(mode,rec['pipeline']);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=rec['pipeline'],execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53D_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True)
    pub.publish_exact(mode,prefix,result,rec['pipeline'])
    require(rec['converged']==157680,'retained nonconvergence')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['produce','audit']);ap.add_argument('label',choices=LABELS);a=ap.parse_args();pub.gate()
    (produce if a.mode=='produce' else audit)(a.label)
