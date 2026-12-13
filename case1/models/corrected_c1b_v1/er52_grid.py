"""ER5.2 corrected C1b grid-only annual consumer, extended research only.
12 matched conditions, nominal source and tap, U1 spur retained electrically idle.
No DER, dispatch optimisation, new hardware or field claims.
"""
import argparse, csv, io, os, sys
from adapter import *
from qualify import compare
sys.path.insert(0,str(ROOT))
from case1.workflows import runner_signed_publication_v1 as pub

LABELS=('PF98_L10','PF95_L16')
TRUNKS=('2','1/0')
METRICS=('demand_kw','demand_kvar','primary_kw','primary_kvar','primary_a','half_l1_a','half_l2_a','coil_w','line_w','excitation_w','balance_w','iterations')
FLAGS={'HALF_WINDING':1,'PRIMARY_CURRENT':2,'CONDUCTOR':4,'VOLTAGE':8}
def ident(hyp,trunk):
    return hyp+'_AAC'+trunk.replace('/','_')
def folder(label):
    require(label in LABELS,'label')
    return ROOT/'remote-research'/('er52-grid-'+label)
def spec(m):
    nodes={'sec':(0,1,2)}
    nodes.update({ch:ids for _,ch,ids,_,_ in m['edges']})
    vp=[]
    for n,ids in nodes.items():
        for j in ids:
            if j!=2:vp.append((n,j,2,n+':L'+str(j+1)+'N',120.))
        if len(ids)==3:vp.append((n,0,1,n+':L1L2',240.))
    ip=[(ch,j,ch+':'+('L1','L2','N')[j],float(cap)) for _,ch,ids,_,cap in m['edges'] for j in ids]
    return vp,ip
def loads(m,kw):
    qf=math.tan(math.acos(m['pf']))
    return [(v,leg,2,complex(1000*float(p),1000*float(p)*qf)) for p,(v,leg,_) in zip(kw,[m['terms'][h] for h in HOUSES])]
def load_matrix(source,m):
    profile=source[-1]
    out=profile[[m['terms'][h][2] for h in HOUSES]].to_numpy(float)
    require(out.shape==(8760,8) and np.isfinite(out).all() and (out>=0).all(),'demand shape/sign')
    np.testing.assert_allclose(out.sum(axis=0),1898.,rtol=0,atol=1e-8)
    return out,profile.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
def preflight(source,label,hyp,trunk,m,kw):
    bare=build(source,label,hyp,trunk,False)
    require(bare['terms']==m['terms'],'spur terminal identity')
    idx=sorted(set([0,int(kw.sum(axis=1).argmin()),int(kw.sum(axis=1).argmax())]))
    rows=[]
    for i in idx:
        ls=loads(m,kw[i])
        o,e=compare(5,m['edges'],ls,1.,0)
        b=solve(5,bare['edges'],ls,1.,0)
        require(abs(o['branch']['U1']).max()<1e-8,'idle U1 current')
        for n,v in b['v'].items():np.testing.assert_allclose(o['v'][n],v,rtol=0,atol=1e-8)
        require(abs(o['primary_va']-b['primary_va'])<1e-8 and abs(o['line_w']-b['line_w'])<1e-8,'idle spur equivalence')
        rows.append(dict(hour=i,**e))
    return rows
def produce(label):
    source=load_sources()
    out=folder(label);out.mkdir(parents=True,exist_ok=False)
    pre={}
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            k=ident(hyp,trunk)
            m=build(source,label,hyp,trunk,True);vp,ip=spec(m)
            kw,clock=load_matrix(source,m)
            pre[k]=preflight(source,label,hyp,trunk,m,kw)
            (out/'preflight.json').write_bytes(pub.canonical(pre))
            values=np.full((8760,len(METRICS)),np.nan)
            vv=np.full((8760,len(vp)),np.nan)
            ii=np.full((8760,len(ip)),np.nan)
            valid=np.zeros(8760,bool);flags=np.zeros(8760,np.int16)
            qf=math.tan(math.acos(m['pf']))
            for t,row in enumerate(kw):
                ls=loads(m,row)
                try:o=solve(5,m['edges'],ls,1.,0)
                except RuntimeError as err:
                    if str(err)!='NONCONVERGED':raise
                    print('ER52_NONCONVERGED '+k+' '+clock[t],flush=True);continue
                require(abs(o['branch']['U1']).max()<1e-8,'idle U1 current')
                values[t]=[row.sum(),row.sum()*qf,o['primary_va'].real/1000,o['primary_va'].imag/1000,o['primary_a'],*o['half_a'],o['coil_w'],o['line_w'],o['excitation_w'],o['p_balance_w'],o['iterations']]
                vv[t]=[abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp]
                ii[t]=[abs(o['branch'][n][j]) for n,j,_,_ in ip]
                for flag in o['violations']:flags[t]|=FLAGS[flag.split(':')[0]]
                valid[t]=True
            np.savez_compressed(out/(k+'.npz'),timestamp=clock,house_kw=kw,metrics=values,metric_keys=np.array(METRICS),voltage_v=vv,voltage_keys=np.array([v[3] for v in vp]),voltage_base=np.array([v[4] for v in vp]),current_a=ii,current_keys=np.array([v[2] for v in ip]),current_limit=np.array([v[3] for v in ip]),converged=valid,native_flags=flags)
            print('ER52_CASE_COMPLETE '+json.dumps(dict(label=label,case=k,rows=8760,converged=int(valid.sum()),bytes=(out/(k+'.npz')).stat().st_size)),flush=True)
    require(len(pre)==6,'preflight cases')
def audit(label):
    source=load_sources();out=folder(label)
    pre=json.loads((out/'preflight.json').read_bytes())
    summary=[];adverse=[];geometry={}
    for hyp in HYPOTHESES:
        for trunk in TRUNKS:
            k=ident(hyp,trunk)
            m=build(source,label,hyp,trunk,True);vp,ip=spec(m)
            kw,clock=load_matrix(source,m)
            geometry[k]=dict(terms=m['terms'],edge_audit=m['edge_audit'],pf=m['pf'],route=m['route'])
            expect=sorted(set([0,int(kw.sum(axis=1).argmin()),int(kw.sum(axis=1).argmax())]))
            require([r['hour'] for r in pre[k]]==expect,'preflight hours')
            for r in pre[k]:
                require(r['v_error_v']<=CFG['tolerances']['voltage_v'] and r['angle_error_deg']<=CFG['tolerances']['angle_deg'] and r['primary_error_va']<=CFG['tolerances']['balance_w'],'preflight tolerance')
            with np.load(out/(k+'.npz'),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock)
                np.testing.assert_array_equal(z['house_kw'],kw)
                np.testing.assert_array_equal(z['metric_keys'],METRICS)
                np.testing.assert_array_equal(z['voltage_keys'],[v[3] for v in vp])
                np.testing.assert_array_equal(z['voltage_base'],[v[4] for v in vp])
                np.testing.assert_array_equal(z['current_keys'],[v[2] for v in ip])
                np.testing.assert_array_equal(z['current_limit'],[v[3] for v in ip])
                ok=z['converged'];x=z['metrics'];v=z['voltage_v'];i=z['current_a'];nf=z['native_flags']
                require(ok.shape==(8760,) and ok.dtype==bool and x.shape==(8760,len(METRICS)) and v.shape==(8760,len(vp)) and i.shape==(8760,len(ip)) and nf.shape==(8760,),'array shape')
                for arr in (x,v,i):
                    require(np.isfinite(arr[ok]).all() and np.isnan(arr[~ok]).all(),'finite and nonconvergent retention')
                require((nf[~ok]==0).all(),'nonconvergent flags')
                if ok.any():
                    xx=x[ok];vv=v[ok];ii=i[ok];dd=kw[ok]
                    require((vv>0).all() and (ii>=0).all(),'voltage/current sign')
                    np.testing.assert_allclose(xx[:,0],dd.sum(axis=1),rtol=0,atol=1e-12)
                    np.testing.assert_allclose(xx[:,1],dd.sum(axis=1)*math.tan(math.acos(m['pf'])),rtol=0,atol=1e-12)
                    np.testing.assert_allclose(xx[:,4],1000*np.hypot(xx[:,2],xx[:,3])/7621,rtol=0,atol=1e-10)
                    balance=(xx[:,2]-xx[:,0])*1000-xx[:,7:10].sum(axis=1)
                    np.testing.assert_allclose(balance,xx[:,10],rtol=0,atol=1e-8)
                    require(abs(balance).max()<=2 and (xx[:,7:10]>=-1e-10).all(),'physical balance/loss sign')
                    require((xx[:,2]>=-1e-10).all(),'unexpected grid-only export')
                    vpu=vv/np.array([j[4] for j in vp])
                    hi=[next(j for j,r in enumerate(vp) if r[:3]==(m['terms'][h][0],m['terms'][h][1],2)) for h in HOUSES]
                    hpu=vpu[:,hi];house_low=(hpu<.95).any(axis=1);house_high=(hpu>1.05).any(axis=1)
                    all_low=(vpu<.95).any(axis=1);all_high=(vpu>1.05).any(axis=1)
                    half=(xx[:,5:7]>5000/240+1e-8).any(axis=1);primary=xx[:,4]>5000/7621+1e-8
                    limits=np.array([j[3] for j in ip]);conductor=(ii>limits+1e-8).any(axis=1)
                    native_v=(((vv[:,hi]<114)|(vv[:,hi]>126))&(dd>0)).any(axis=1)
                    check=half.astype(int)+2*primary.astype(int)+4*conductor.astype(int)+8*native_v.astype(int)
                    np.testing.assert_array_equal(check,nf[ok])
                    u1=[j for j,r in enumerate(ip) if r[0]=='U1']
                    require(len(u1)==3 and ii[:,u1].max()<1e-8,'spur current readback')
                    ui=next(j for j,r in enumerate(vp) if r[3]=='U1:L1L2')
                    neutral=[j for j,r in enumerate(ip) if r[1]==2]
                    anybad=all_low|all_high|half|primary|conductor
                    for j,t in enumerate(np.flatnonzero(ok)):
                        if anybad[j]:
                            adverse.append(dict(case=k,timestamp=clock[t],status='LIMIT_VIOLATION',house_low=int(house_low[j]),house_high=int(house_high[j]),all_lv_low=int(all_low[j]),all_lv_high=int(all_high[j]),half_winding=int(half[j]),primary=int(primary[j]),conductor=int(conductor[j]),min_house_pu=float(hpu[j].min()),max_house_pu=float(hpu[j].max()),min_all_lv_pu=float(vpu[j].min()),max_all_lv_pu=float(vpu[j].max())))
                    metrics=dict(demand_solved_kwh=float(xx[:,0].sum()),import_solved_kwh=float(xx[:,2].sum()),coil_kwh=float(xx[:,7].sum()/1000),line_kwh=float(xx[:,8].sum()/1000),excitation_kwh=float(xx[:,9].sum()/1000),max_balance_w=float(abs(balance).max()),min_house_pu=float(hpu.min()),max_house_pu=float(hpu.max()),min_all_lv_pu=float(vpu.min()),max_all_lv_pu=float(vpu.max()),max_u1_ll_v=float(vv[:,ui].max()),max_half_a=float(xx[:,5:7].max()),max_primary_kva=float(np.hypot(xx[:,2],xx[:,3]).max()),max_neutral_a=float(ii[:,neutral].max()),max_conductor_loading=float((ii/limits).max()),house_low_hours=int(house_low.sum()),house_high_hours=int(house_high.sum()),all_lv_low_hours=int(all_low.sum()),all_lv_high_hours=int(all_high.sum()),half_overload_hours=int(half.sum()),primary_overload_hours=int(primary.sum()),conductor_overload_hours=int(conductor.sum()),adverse_solved_hours=int(anybad.sum()))
                else:raise ValueError('no converged points in '+k)
                for t in np.flatnonzero(~ok):
                    adverse.append(dict(case=k,timestamp=clock[t],status='NONCONVERGED'))
                summary.append(dict(label=label,case=k,pf=m['pf'],route=m['route'],rows=8760,converged=int(ok.sum()),nonconverged=int((~ok).sum()),demand_total_kwh=float(kw.sum()),**metrics))
    require(len(summary)==6 and set(pre)=={x['case'] for x in summary},'case coverage')
    def write_csv(name,rows,keys):
        with (out/name).open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(rows)
    write_csv('summary.csv',summary,list(summary[0]))
    write_csv('adverse.csv',adverse,['case','timestamp','status','house_low','house_high','all_lv_low','all_lv_high','half_winding','primary','conductor','min_house_pu','max_house_pu','min_all_lv_pu','max_all_lv_pu'])
    (out/'geometry.json').write_bytes(pub.canonical(geometry))
    rec=dict(stage='ER5.2_GRID_ONLY',label=label,pipeline=pub.gate(),source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),annual_ac_attempts=52560,new_lp=0,preflight_with_spur=sum(map(len,pre.values())),preflight_without_spur=sum(map(len,pre.values())),dss_witnesses=sum(map(len,pre.values())),converged=sum(x['converged'] for x in summary),conditional_scope='nominal source and tap, idle U1 spur, fixed eight-household profiles and terminals, no DER',source_pins=PINS,output_sha256={f.name:pub.sha(f.read_bytes()) for f in out.iterdir()})
    (out/'receipt.json').write_bytes(pub.canonical(rec))
    for row in summary:print('ER52_SUMMARY_JSON '+json.dumps(row,allow_nan=False),flush=True)
    print('ER52_RECEIPT_JSON '+json.dumps(rec,allow_nan=False),flush=True)
    return rec
def publish(label):
    rec=audit(label)
    mode='er52-grid-'+label
    pipeline=pub.gate();prefix=pub.destination(mode,pipeline)
    expected=pub.allowed_paths(mode,prefix)-{prefix+'publication_manifest.json'}
    files=pub.read_folder(folder(label),[n[len(prefix):] for n in expected])
    require(set(rec['output_sha256'])==set(files)-{'receipt.json'},'receipt member scope')
    for n,h in rec['output_sha256'].items():require(pub.sha(files[n])==h,'signed output '+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in sorted(result.items())}))
    pub.publish_exact(mode,prefix,result,pipeline)
    require(rec['converged']==52560,'numerical nonconvergence retained and published; gate blocked')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['produce','publish'])
    parser.add_argument('label',choices=LABELS)
    args=parser.parse_args();pub.gate()
    (produce if args.command=='produce' else publish)(args.label)
