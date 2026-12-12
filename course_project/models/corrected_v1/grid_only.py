"""Grid-only reference runner. Annual entry point fails closed until owner release.
No optimization, DER, load clipping, field feasibility claim or alternate solver.
"""
import json,sys,os,time,hashlib
from pathlib import Path
import pandas as pd
from kernel import *
from geometry import source_geometry,COURSE

PLAN=HERE/'FA4_5_GRID_PLAN.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def release_check():
    require(CFG['approval']['annual_science_authorized'] is True,'ANNUAL SCIENCE HOLD')
    gate=HERE/'COURSE_RELEASE.json'
    require(gate.is_file(),'explicit owner release missing')
    g=json.loads(gate.read_text())
    require(g['scope']=='FULL_APPROVED_COURSE_WORKSTREAM' and g['first_eligible_stage']=='FA5.1' and g['owner_approval']=='COURSE PROJECT RELEASED' and g['plan_sha256']==sha(PLAN),'release scope/plan mismatch')
    require(g['qualification_receipt_sha256']==sha(HERE/'FA4_5_RECEIPT.json'),'qualification receipt identity')
    q=json.loads((HERE/'FA4_5_RECEIPT.json').read_text())
    require(q['status']=='PASS' and q['canonical_plan_sha256']==sha(PLAN),'integration qualification/plan identity')
    return g

def reference_networks(networks):
    result={k:v for k,v in networks.items() if k[-1]=='ID_ALTERNATE'}
    require(len(result)==10,'ten reference networks required')
    expected={(a,t,'mapped','ID_ALTERNATE') for a in ('A0','A1') for t in ('94022','106039','113699','85398')}
    expected|={('SHARED','92395',g,'ID_ALTERNATE') for g in ('star','mst')}
    require(set(result)==expected,'reference case membership')
    return result

def simulate_case(key,n,clock,kw,out,fixture=False,solver=solve):
    clock=pd.DatetimeIndex(clock);kw=np.asarray(kw,dtype=float)
    houses=sorted(n['house_terminals']);terms=n['house_terminals'];edges=n['edges'];kva=n['kva']
    require(len(clock)>0 and clock.is_unique and clock.is_monotonic_increasing,'clock')
    require(kw.shape==(len(clock),len(houses)) and np.isfinite(kw).all() and (kw>=0).all(),'demand shape/sign')
    if fixture:require(len(clock)<=48,'bounded synthetic fixture')
    else:
        release_check()
        require(clock.equals(pd.date_range('2025-01-01',periods=8760,freq='h')),'annual clock')
        np.testing.assert_allclose(kw.sum(axis=0),1898.,rtol=0,atol=1e-8)
    nodes=['sec']+[e[1] for e in edges];ni={node:i for i,node in enumerate(nodes)}
    mask=np.zeros((len(nodes),3),bool);mask[0]=True
    for _,ch,ids,_,_ in edges:mask[ni[ch],list(ids)]=True
    emask=np.zeros((len(edges),3),bool)
    for j,e in enumerate(edges):emask[j,list(e[2])]=True
    shape=(len(clock),)
    volt=np.full(shape+(len(nodes),3),np.nan+1j*np.nan,complex)
    current=np.full(shape+(len(edges),3),np.nan+1j*np.nan,complex)
    half=np.full(shape+(2,),np.nan);primary=np.full(shape,np.nan+1j*np.nan,complex)
    root_i=np.full(shape+(3,),np.nan+1j*np.nan,complex)
    loss=np.full(shape+(3,),np.nan);balance=np.full(shape,np.nan)
    house_v=np.full(shape+(len(houses),),np.nan)
    status=np.full(shape,'NOT_RUN',dtype='U24');iterations=np.zeros(shape,int)
    # Columns: household LN, all connected LN, LL, winding, primary, conductor.
    flags=np.full(shape+(6,),-1,np.int8)
    cap=np.array([e[4] for e in edges],float);qfactor=math.tan(math.acos(.98))
    for k,demand in enumerate(kw):
        loads=[(terms[h][0],terms[h][1],2,complex(w*1000,w*1000*qfactor)) for h,w in zip(houses,demand)]
        try:o=solver(kva,edges,loads,1.,0)
        except RuntimeError as e:
            if str(e)!='NONCONVERGED':raise
            status[k]='NONCONVERGED';continue
        except ValueError as e:
            if str(e)!='zero terminal voltage':raise
            status[k]='ZERO_TERMINAL';continue
        for j,node in enumerate(nodes):volt[k,j,mask[j]]=o['v'][node][mask[j]]
        for j,e in enumerate(edges):current[k,j,emask[j]]=o['branch'][e[1]][emask[j]]
        half[k]=o['half_a'];primary[k]=o['primary_va'];root_i[k]=o['root_i']
        loss[k]=[o['line_w'],o['coil_w'],o['excitation_w']]
        balance[k]=primary[k].real/1000-demand.sum()-loss[k].sum()/1000
        require(np.isfinite(balance[k]) and abs(balance[k])<=.002,'full-system balance')
        hv=[abs(o['v'][terms[h][0]][terms[h][1]]-o['v'][terms[h][0]][2]) for h in houses]
        house_v[k]=hv
        ln=[abs(o['v'][node][j]-o['v'][node][2]) for node in nodes for j in (0,1) if mask[ni[node],j]]
        ll=[abs(o['v'][node][0]-o['v'][node][1]) for node in nodes if mask[ni[node]].all()]
        def outside(a,lo,hi):return any(v<lo or v>hi for v in a)
        flags[k]=[outside(hv,114,126),outside(ln,114,126),outside(ll,228,252),
                  'HALF_WINDING' in o['violations'],'PRIMARY_CURRENT' in o['violations'],
                  any(v.startswith('CONDUCTOR:') for v in o['violations'])]
        iterations[k]=o['iterations'];status[k]='CONVERGED'
    require(not (status=='NOT_RUN').any(),'unexecuted states')
    ok=status=='CONVERGED';valid=int(ok.sum())
    complete=valid==len(clock)
    names=['household_ln','all_node_ln','all_node_ll','half_winding','primary_current','conductor_current']
    summary=dict(case='|'.join(key),fixture=fixture,hours=len(clock),converged=valid,unresolved=len(clock)-valid,
        complete=complete,annual_feasible=(complete and not bool(flags[ok].any())) if not fixture else None,
        scheduled_demand_kwh=float(kw.sum()),converged_demand_kwh=float(kw[ok].sum()),
        unresolved_demand_kwh=float(kw[~ok].sum()),
        known_import_kwh=float(primary[ok].real.sum()/1000),known_loss_kwh=float(loss[ok].sum()/1000),
        violation_hours={name:int((flags[ok,j]==1).sum()) for j,name in enumerate(names)},
        any_violation_hours=int(np.any(flags[ok]==1,axis=1).sum()),
        min_house_v=float(house_v[ok].min()) if valid else None,
        max_house_v=float(house_v[ok].max()) if valid else None,
        max_half_a=float(half[ok].max()) if valid else None,
        max_neutral_a=float(abs(current[ok,:,2]).max()) if valid and len(edges) else None,
        max_balance_kw=float(abs(balance[ok]).max()) if valid else None)
    if not fixture:
        summary['annual_import_kwh']=summary['known_import_kwh'] if complete else None
        summary['annual_loss_kwh']=summary['known_loss_kwh'] if complete else None
    target=Path(out)/('_'.join(key)+'.npz')
    require(not target.exists(),'no overwrite')
    np.savez_compressed(target,timestamp=clock.astype(str).to_numpy(dtype='U19'),
        houses=np.array(houses,dtype='U'),profile_index=np.array([terms[h][2] for h in houses]),
        house_nodes=np.array([terms[h][0] for h in houses],dtype='U'),
        house_legs=np.array([terms[h][1] for h in houses]),demand_kw=kw,
        nodes=np.array(nodes,dtype='U'),node_mask=mask,branch_mask=emask,
        branch_parent=np.array([e[0] for e in edges],dtype='U'),branch_child=np.array([e[1] for e in edges],dtype='U'),
        branch_cap_a=cap,voltage_complex_v=volt,branch_current_complex_a=current,
        half_current_a=half,root_current_complex_a=root_i,primary_complex_va=primary,
        loss_w=loss,balance_kw=balance,house_ln_v=house_v,status=status,iterations=iterations,
        flags=flags,flag_names=np.array(names,dtype='U'))
    summary['archive']=target.name;summary['sha256']=sha(target)
    return summary

def annual(out):
    # No annual path reachable from the fixture job, and no release file exists.
    gate=release_check()
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    summaries=[]
    for key,n in sorted(ref.items()):
        h=sorted(n['house_terminals'])
        kw=profiles[[n['house_terminals'][x][2] for x in h]].to_numpy()
        summaries.append(simulate_case(key,n,profiles.index,kw,out))
        print('GRID_CASE_JSON '+json.dumps(summaries[-1],allow_nan=False),flush=True)
    require(sum(s['hours'] for s in summaries)==87600,'annual case-hours')
    dump(out/'manifest.json',dict(stage='CORRECTED_GRID_ONLY_REFERENCE',commit=os.environ.get('CI_COMMIT_SHA','LOCAL'),
        release=gate,source_hashes=report['source_hashes'],plan_sha256=sha(PLAN),cases=summaries))
    return summaries

if __name__=='__main__':
    require(len(sys.argv)==2,'usage: grid_only.py output_directory')
    annual(sys.argv[1])
