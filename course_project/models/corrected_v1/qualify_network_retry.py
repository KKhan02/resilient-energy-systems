"""FA4.3: source readback and bounded geometry-based electrical fixtures.
Synthetic loads/PV/SOC only; no historical-hour selection, annual AC, LP or design claims.
"""
import json,os,sys,traceback
import opendssdirect as dss
from kernel import *
from controller import step
from geometry import source_geometry
from resource_consumer import load_resource
from dss_retry import dss_result

def compare(kva,edges,loads,ac,spu,tap):
    signed=loads+[('sec',0,1,-complex(ac*1000,0))]
    native=solve(kva,edges,signed,spu,tap)
    v,ir,br,copper,line=dss_result(kva,edges,signed,spu,tap)
    nodes={'sec':(0,1,2)}|{ch:ids for _,ch,ids,_,_ in edges}
    volt=[];angle=[];neutral=[];ierr=[];boundary=0
    tol=CFG['tolerances']
    def agree_limit(a,b,low,high,t):
        nonlocal boundary
        if min(abs(b-low),abs(b-high))<=t:boundary+=1
        else:require((low<=a<=high)==(low<=b<=high),'voltage class mismatch')
    for n,ids in nodes.items():
        va=native['v'][n];vb=v[n]
        neutral.append(abs(va[2]-vb[2]))
        pairs=[(j,2,114,126) for j in ids if j!=2]
        if len(ids)==3:pairs.append((0,1,228,252))
        for a,b,lo,hi in pairs:
            x,y=va[a]-va[b],vb[a]-vb[b]
            require(abs(y)>1e-8,'zero reference voltage')
            volt.append(abs(abs(x)-abs(y)));angle.append(abs(np.angle(x/y,deg=True)))
            agree_limit(abs(x),abs(y),lo,hi,tol['voltage_v'])
    def compare_i(a,b,limit):
        nonlocal boundary
        err=abs(a-b)
        require(np.all(err<=np.maximum(tol['current_a'],tol['current_rel']*abs(b))),'current error')
        ierr.extend(err.tolist())
        for u,w in zip(abs(a),abs(b)):
            band=max(tol['current_a'],tol['current_rel']*w)
            if abs(w-limit)<=band:boundary+=1
            else:require((u>limit)==(w>limit),'current class mismatch')
    compare_i(native['root_i'][:2],ir,kva*1000/240)
    for _,ch,ids,z,cap in edges:compare_i(native['branch'][ch][list(ids)],br[ch],cap)
    loss=abs(native['coil_w']+native['line_w']-copper-line)
    E=120*spu/(1+.025*tap);_,ex,_=transformer(kva)
    primary_dss=np.dot(np.array([E,-E]),np.conj(ir))+complex(float(ex['P0_W']),float(ex['Q0_var']))*spu**2
    primary_err=abs(native['primary_va']-primary_dss)
    compare_i(np.array([native['primary_a']]),np.array([abs(primary_dss)/(7621*spu)]),kva*1000/7621)
    require(max(volt)<=tol['voltage_v'] and max(angle)<=tol['angle_deg'],'voltage agreement')
    require(loss<=max(tol['loss_w'],tol['loss_rel']*abs(copper+line)),'loss agreement')
    require(abs(native['p_balance_w'])<=tol['balance_w'] and primary_err<=tol['balance_w'],'primary balance')
    # Same primitive gauge only. Not a touch-voltage or earth-current result.
    require(max(neutral)<=tol['voltage_v'],'model-gauge neutral agreement')
    return dict(v_error_v=max(volt),angle_error_deg=max(angle),i_error_a=max(ierr),
        loss_error_w=loss,primary_error_va=primary_err,neutral_gauge_error_v=max(neutral),
        balance_error_w=abs(native['p_balance_w']),near_boundary_comparisons=boundary)

def witnesses():
    require(dss.__version__=='0.9.4','DSS version')
    report,networks,profiles=source_geometry(include_networks=True)
    require(len(networks)==30,'geometry count')
    plan=json.loads((HERE/'FA4_4_RETRY_PLAN.json').read_text())
    wanted={(x['key'],x['case']) for x in plan['exact_failed_cases']}
    require(len(wanted)==8 and plan['retained_pass_count']==102 and not plan['annual_release'],'retry plan')
    rows=[]
    for key,n in sorted(networks.items()):
        kva=n['kva'];edges=n['edges'];house=n['house_terminals']
        # Synthetic deliberately unequal constant power, no profile values used.
        def loads(base,pf):
            return [(node,leg,2,complex(w,w*math.tan(math.acos(pf))))
                    for i,(h,(node,leg,profile)) in enumerate(sorted(house.items()))
                    for w in [base*(1+.1*(i%3))]]
        g=pv_available(tuple(CFG['strings'][str(kva)]),800.,45.)
        cases=[('GRID',loads(150,.98),0,0.,0.,.2,'MATCHED_ZERO_EXPORT',1.,0),
               ('PV_ZERO',loads(200,.98),0,0.,g,.2,'MATCHED_ZERO_EXPORT',1.,0),
               ('PV_EXPORT',loads(150,.98),0,0.,g,.2,'SURPLUS_EXPORT',1.,0)]
        if key[-1]=='ID_ALTERNATE':
            cases += [('BESS_HOLD',loads(300,.95),2,8.,0.,.4,'MATCHED_ZERO_EXPORT',1.,0),
                      ('LOW_SOURCE_TAP',loads(150,.95),0,0.,0.,.2,'MATCHED_ZERO_EXPORT',.97,1)]
        for label,l,m,s,pv,reserve,policy,spu,tap in cases:
            if ('|'.join(key),label) not in wanted:continue
            row=dict(key='|'.join(key),case=label,houses=len(house),kva=kva)
            try:
                x=step(kva,edges,l,m,s,pv,reserve,policy,spu,tap)
                e=compare(kva,edges,l,x['ac_kw'],spu,tap)
                hv=[x['voltages_v'][node+':L'+str(leg+1)] for node,leg,_ in house.values()]
                row.update(status='PASS',**e,pcc_kw=x['pcc_kw'],ac_kw=x['ac_kw'],
                    min_house_v=min(hv),max_house_v=max(hv),max_half_a=max(x['half_a']),
                    max_neutral_a=max(x['neutral_a'].values(),default=0),
                    physical_flags=len(x['violations']),feasible=x['feasible'])
            except Exception as e:
                traceback.print_exc()
                row.update(status='FAIL',error=str(e))
            rows.append(row)
    require(len(rows)==8 and {(r['key'],r['case']) for r in rows}==wanted,'fixed retry count')
    passed=[r for r in rows if r['status']=='PASS']
    maxima={k:max((r[k] for r in passed),default=None) for k in
        ('v_error_v','angle_error_deg','i_error_a','loss_error_w','primary_error_va','neutral_gauge_error_v','balance_error_w')}
    return dict(status='PASS' if len(passed)==8 else 'FAIL',count=8,passed=len(passed),geometry_count=30,
        dss_version=dss.__version__,synthetic_only=True,max_errors=maxima,
        adverse_witness_count=sum(not r['feasible'] for r in passed),rows=rows)

def main():
    require(not CFG['approval']['annual_science_authorized'],'annual hold')
    result={}
    prior=json.loads((HERE/'FA4_3_RECEIPT.json').read_text())
    require(prior['gates']['resource']['status']=='PASS' and prior['gates']['witnesses']['passed']==102,'prior gate')
    result['resource_retained']=prior['gates']['resource']
    try:result['witnesses']=witnesses()
    except Exception as e:
        traceback.print_exc();result['witnesses']={'status':'FAIL','error':str(e)}
    receipt=dict(stage='FA4.4_TARGETED_WITNESS_RETRY',commit=os.environ.get('CI_COMMIT_SHA','LOCAL'),
        annual_release=False,new_annual_ac=0,new_lp=0,new_annual_dispatch=0,gates=result)
    # Print one summary plus individually recoverable rows; avoid trace truncation.
    w=result.get('witnesses',{})
    rows=w.pop('rows',[])
    print('FA44_RECEIPT_JSON '+json.dumps(receipt,allow_nan=False),flush=True)
    for row in rows:print('FA44_WITNESS_JSON '+json.dumps(row,allow_nan=False),flush=True)
    return 0 if all(x['status']=='PASS' for x in result.values()) else 1
if __name__=='__main__':sys.exit(main())
