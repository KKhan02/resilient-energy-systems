"""FA4.2 bounded synthetic chronology and static geometry adapter qualification."""
import json,os,sys,traceback
from kernel import *
from controller import fixture_trajectory,fixture_periodic,step
from geometry import source_geometry
from resource_consumer import load_resource

def test_controller():
    edges=[('sec','tap',(0,1,2),aac('4')*.08,75),('tap','h1',(0,2),service()*.025,40),('tap','h2',(1,2),service()*.025,40)]
    def loads(p):return [('h1',0,2,complex(700*p,140*p)),('h2',1,2,complex(400*p,80*p))]
    # Synthetic chronology, never original annual load samples.
    states=[(loads(p),g) for p,g in [(1,0),(.7,.5),(.6,3),(.5,4),(.7,3),(.9,.5),(1.2,0),(1.3,0),(1,0),(.8,0),(.6,0),(.6,0)]]
    rows=[];eta=CFG['eta_battery'];ei=CFG['eta_inverter']
    for kva in (3,5):
        for n in (0,1,2,4):
            for r in (.2,.4,.6):
                for policy in ('SURPLUS_EXPORT','MATCHED_ZERO_EXPORT'):
                    seq,it=fixture_periodic(kva,edges,states,n,r,policy)
                    start=seq[0]['soc_before_kwh'];end=seq[-1]['soc_after_kwh']
                    require(abs(start-end)<=1e-8,'cyclic SOC')
                    pre=fixture_trajectory(kva,edges,states[:6],n,start,r,policy)
                    require(pre==seq[:6],'prefix causality')
                    cap=n*CFG['module_kwh'];port=min(n*2.24,5.376,3 if kva==3 else float('inf'))
                    for x in seq:
                        require(cap*.2-1e-8<=x['soc_after_kwh']<=cap+1e-8,'SOC')
                        require(x['charge_dc_kw']<=port+1e-8 and x['discharge_dc_kw']<=port+1e-8,'port')
                        require(min(x['charge_dc_kw'],x['discharge_dc_kw'])<=1e-9,'simultaneous charge/discharge')
                        require(abs(x['soc_after_kwh']-x['soc_before_kwh']-x['charge_dc_kw']*eta+x['discharge_dc_kw']/eta)<=1e-8,'SOC balance')
                        require(abs(x['dc_balance_kw'])<=1e-8 and abs(x['ac_balance_kw'])<=.002,'energy balance')
                        if x['discharge_dc_kw']>1e-10:require(x['soc_after_kwh']>=cap*r-1e-8 and x['pcc_kw']>=-1e-8,'reserve or battery export')
                        if x['charge_dc_kw']>1e-10:require(x['pcc_kw']<=1e-8,'grid charge')
                        if policy=='MATCHED_ZERO_EXPORT':require(x['pcc_kw']>=-1e-8,'zero export')
                        require(x['ac_kw']<=min(kva,20.8*x['vll_v']/1000)+1e-8,'actual inverter current')
                    rows.append(dict(kva=kva,modules=n,reserve=r,policy=policy,steps=len(seq),cycle_iterations=it,soc_start=start,soc_end=end,import_kwh=sum(x['import_kw'] for x in seq),export_kwh=sum(x['export_kw'] for x in seq),charge_kwh=sum(x['charge_dc_kw'] for x in seq),discharge_kwh=sum(x['discharge_dc_kw'] for x in seq),curtail_kwh=sum(x['curtail_dc_kw'] for x in seq),max_ac_residual=max(abs(x['ac_balance_kw']) for x in seq),max_dc_residual=max(abs(x['dc_balance_kw']) for x in seq),electrical_flag_steps=sum(not x['feasible'] for x in seq)))
    # Below reserve following hypothetical prior depletion: do not reset SOC.
    depleted=step(5,edges,loads(1),2,3.,0.,.6,'MATCHED_ZERO_EXPORT')
    require(depleted['soc_after_kwh']==3 and depleted['discharge_dc_kw']==0,'no artificial reserve replenishment')
    # Preserve adverse electrical states, rather than clipping demand.
    overload=step(3,[],[('sec',0,2,1800+0j)],0,0,0,.2,'MATCHED_ZERO_EXPORT')
    require(not overload['feasible'] and 'HALF_WINDING' in overload['violations'],'retain overload')
    try:fixture_trajectory(5,edges,states*5,0,0,.2,'MATCHED_ZERO_EXPORT')
    except ValueError:pass
    else:raise AssertionError('annual guard')
    return dict(case_count=len(rows),chronological_steps=sum(x['steps'] for x in rows),prefix_checks=len(rows),cyclic_checks=len(rows),below_reserve_no_reset=True,adverse_retained=True,rows=rows)

def test_geometry():
    report,networks,profiles=source_geometry(include_networks=True)
    require(len(networks)==30,'network count')
    for key,n in networks.items():
        require(n['kva'] in (3,5) and n['house_terminals'],'network adapter')
        require(len({x[2] for x in n['house_terminals'].values()})==len(n['house_terminals']),'unique demand bindings')
        require(all(x[2] in profiles.columns for x in n['house_terminals'].values()),'profile binding')
    return dict(networks=len(networks),source_hashes=report['source_hashes'],profile_hours=len(profiles),source_adapter_only=True)

def main():
    require(not CFG['approval']['annual_science_authorized'],'annual hold')
    result={}
    for name,fn in [('resource',lambda:load_resource()[1]),('geometry_adapter',test_geometry),('chronology',test_controller)]:
        try:result[name]={'status':'PASS',**fn()}
        except Exception as e:
            traceback.print_exc();result[name]={'status':'FAIL','error':str(e)}
    print('FA42_RECEIPT_JSON '+json.dumps(dict(commit=os.environ.get('CI_COMMIT_SHA','LOCAL'),annual_release=False,new_annual_ac=0,new_lp=0,new_annual_dispatch=0,gates=result),allow_nan=False),flush=True)
    return 0 if all(x['status']=='PASS' for x in result.values()) else 1
if __name__=='__main__':sys.exit(main())
