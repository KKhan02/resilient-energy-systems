"""ER5.1 topology-specific OpenDSS witnesses; no annual science."""
import os,traceback
import opendssdirect as dss
from adapter import *
from dss_retry import dss_result
def compare(kva,edges,signed,spu,tap):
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
    return native,dict(v_error_v=max(volt),angle_error_deg=max(angle),i_error_a=max(ierr),
        loss_error_w=loss,primary_error_va=primary_err,neutral_gauge_error_v=max(neutral),
        balance_error_w=abs(native['p_balance_w']),near_boundary_comparisons=boundary)


def main():
    require(dss.__version__=='0.9.4','DSS version')
    source=load_sources();rows=[];geometries=[]
    for label in ('PF98_L10','PF95_L16'):
        for hyp in HYPOTHESES:
            for trunk in ('2','1/0'):
                n=build(source,label,hyp,trunk,False);u=build(source,label,hyp,trunk,True)
                for spur,m in [(False,n),(True,u)]:
                    geometries.append(dict(label=label,hypothesis=hyp,trunk=trunk,spur=spur,nodes=m['geometry_nodes'],edges=m['geometry_edges'],phase_edges=len(m['edges']),length_m=sum(x['length_m'] for x in m['edge_audit']),house_count=len(m['terms'])))
                def loads(m,base):
                    return [(v,leg,2,complex(w,w*math.tan(math.acos(m['pf'])))) for i,(h,(v,leg,ix)) in enumerate(sorted(m['terms'].items())) for w in [base*(1+.1*(i%3))]]
                tests=[('NO_LOAD',n,[],1.,0),('UNEQUAL_GRID',n,loads(n,200.),1.,0),('LOW_TAP',n,loads(n,200.),.97,1),('HEAVY_GRID',n,loads(n,500.),1.,0),('U1_INJECTION',u,loads(u,200.)+[('U1',0,1,-1000+0j)],1.,0),('U1_REVERSE',u,loads(u,150.)+[('U1',0,1,-2500+0j)],1.,0)]
                for name,m,ls,spu,tap in tests:
                    row=dict(label=label,hypothesis=hyp,trunk=trunk,case=name)
                    try:
                        o,e=compare(5,m['edges'],ls,spu,tap)
                        house=[abs(o['v'][v][leg]-o['v'][v][2]) for v,leg,_ in m['terms'].values()]
                        if name.startswith('U1_'):require(abs(o['branch']['U1'][2])<1e-8,'U1 direct neutral contribution')
                        row.update(status='PASS',**e,min_house_v=min(house),max_house_v=max(house),max_half_a=float(max(o['half_a'])),max_neutral_a=max(float(abs(x[2])) for x in o['branch'].values()),primary_p_kw=float(o['primary_va'].real/1000),native_flags=o['violations'],u1_ll_v=float(abs(o['v']['U1'][0]-o['v']['U1'][1])) if name.startswith('U1_') else None)
                    except Exception as e:
                        traceback.print_exc();row.update(status='FAIL',error=str(e))
                    rows.append(row);print('ER51_WITNESS_JSON '+json.dumps(row,allow_nan=False),flush=True)
    require(len(rows)==72 and len(geometries)==24,'witness/geometry coverage')
    passed=[r for r in rows if r['status']=='PASS']
    receipt=dict(stage='ER5.1_C1B_WITNESSES',status='PASS' if len(passed)==72 else 'FAIL',commit=os.environ.get('ER51_SOURCE_SHA','LOCAL'),source_files=len(PINS['files']),component_tables=len(PINS['component_tables']),households=8,annual_demand_kwh=15184,geometry_count=24,witnesses=72,passed=len(passed),new_annual_ac=0,new_lp=0,max_errors={k:max((r[k] for r in passed),default=None) for k in ('v_error_v','angle_error_deg','i_error_a','loss_error_w','primary_error_va','neutral_gauge_error_v','balance_error_w')},geometry=geometries)
    print('ER51_RECEIPT_JSON '+json.dumps(receipt,allow_nan=False),flush=True)
    return 0 if len(passed)==72 else 1
if __name__=='__main__':sys.exit(main())
