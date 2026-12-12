"""FA4.1 resource invariant and coupled step fixtures; no annual science."""
import json,os,sys,traceback
from scipy.optimize import brentq
from kernel import *
from resource_consumer import load_resource
from dispatch_step import evaluate
def main():
    require(not CFG['approval']['annual_science_authorized'],'annual hold')
    res={}
    try:
        table,receipt=load_resource();res['resource']={'status':'PASS',**receipt}
    except Exception as e:
        traceback.print_exc();res['resource']={'status':'FAIL','error':str(e)}
    try:
        edges=[('sec','tap',(0,1,2),aac('4')*.08,75),('tap','h1',(0,2),service()*.025,40),('tap','h2',(1,2),service()*.025,40)]
        loads=[('h1',0,2,900+180j),('h2',1,2,400+80j)]
        rows=[]
        def check(name,x,expected=()):
            require(abs(x['ac_balance_kw'])<=.002 and abs(x['dc_balance_kw'])<=1e-8,'accounting '+name)
            require(all(v in x['violations'] for v in expected),'expected flag '+name)
            if not expected:require(x['feasible'],'unexpected violations '+name+':'+str(x['violations']))
            rows.append({'case':name,**x})
        check('grid_only',evaluate(5,edges,loads,0,0,0,0,0,0,0,daylight=False))
        g=pv_available((6,6),800,45)
        check('pv_surplus',evaluate(5,edges,loads,0,0,g,0,0,.95*g,0))
        def zero(ac):
            return evaluate(5,edges,loads,0,0,g,0,0,ac,g-ac/.95,policy='MATCHED_ZERO_EXPORT')
        ac=brentq(lambda x:zero(x)['pcc_kw'],0,.95*g,xtol=1e-12)
        z=zero(ac);require(abs(z['pcc_kw'])<1e-8,'zero export actual primary boundary')
        check('zero_export_actual',z)
        check('pv_charge_surplus',evaluate(5,edges,loads,2,5,g,1,0,ac,g-1-ac/.95,policy='MATCHED_ZERO_EXPORT'))
        check('night_battery_support',evaluate(5,edges,loads,2,6,0,0,1,.95,0,daylight=False))
        check('battery_export_rejected',evaluate(5,edges,loads,2,6,0,0,2,1.9,0,daylight=False),('BATTERY_EXPORT',))
        check('zero_export_violation',evaluate(5,edges,loads,0,0,g,0,0,.95*g,0,policy='MATCHED_ZERO_EXPORT'),('PCC_EXPORT',))
        check('charge_while_importing',evaluate(5,edges,loads,2,5,1,1,0,0,0),('CHARGE_WHILE_IMPORTING',))
        check('night_q_rejected',evaluate(5,edges,loads,0,0,0,0,0,0,0,q=.1,daylight=False),('INVERTER_AC_LIMIT',))
        check('source_tap_unloaded',evaluate(5,[],[],0,0,0,0,0,0,0,daylight=False,source_pu=.97,tap=1),('ALL_NODE_VOLTAGE:sec:L1',))
        res['coupled']={'status':'PASS','cases':rows,'fixture_count':len(rows)}
    except Exception as e:
        traceback.print_exc();res['coupled']={'status':'FAIL','error':str(e)}
    print('FA41_RECEIPT_JSON '+json.dumps({'commit':os.environ.get('CI_COMMIT_SHA','LOCAL'),'annual_release':False,'new_annual_ac':0,'new_lp':0,'new_annual_dispatch':0,'gates':res},allow_nan=False),flush=True)
    return 0 if all(x['status']=='PASS' for x in res.values()) else 1
if __name__=='__main__':sys.exit(main())
