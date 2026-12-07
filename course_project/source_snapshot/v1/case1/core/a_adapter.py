"""Transitional Study A adapter. Retains the historical controller, injection,
failure schema and final-state restoration; delegates measurements to the
qualified common candidate. No production import or source replacement.
"""
import math
from . import ac_point as common
from seed_study_a_v6 import inject_individual_loads

def solve_a_hour(net, meta, territory, timestamp, loads, pf, inverter_kw,
                  inverter_kva, pv_dc_avail_kw, q_ratio, q_grid, mode, pp):
    root_factor=3.0
    inject_individual_loads(net,meta,loads,pf,root_factor)
    net.sgen.at[meta['inv'],'p_mw']=float(inverter_kw)*root_factor/1000.
    if float(inverter_kw)<-1e-7 or float(inverter_kw)>inverter_kva+1e-6:
        raise ValueError('Inverter AC output incompatible with reference rating')
    net.sgen.at[meta['inv'],'q_mvar']=0.
    res = {'timestamp_lst':str(timestamp), 'gross_demand_kw':float(loads.sum()),
           'inverter_ac_kw':float(inverter_kw),'load_pf':pf,'night_reactive_disabled':float(pv_dc_avail_kw)<=1e-9}
    from coordinated_q_control import ACLimits, ACPoint, choose_q, feasible
    limits=ACLimits(min_v=.95,max_v=1.05,max_trafo_pct=100.,max_line_pct=100.)
    try:
        # Simple load-only check; PV+BESS controller reuse is conditional on PV daylight.
        effective_ratio = 0. if mode=='gross' or float(pv_dc_avail_kw)<=1e-9 else q_ratio
        if mode=='gross' or effective_ratio==0.:
            q_req=0.
        else:
            from hil_voltvar import HILParams, capability_kvar, solve_q
            params=HILParams(q_ratio=effective_ratio)
            q_req, _, _ = solve_q(net,meta['inv'],meta['inv_bus'],float(inverter_kw),
                       float(inverter_kva),float(inverter_kva),'volt_var',params,root_factor)
            cap=capability_kvar(float(inverter_kw),float(inverter_kva),float(inverter_kva),params)
        cached={}
        def measure(q):
            key=round(float(q),11)
            if key not in cached:
                net.sgen.at[meta['inv'],'q_mvar']=float(q)*root_factor/1000.
                pp.runpp(net,**common.SOLVER)
                point=common.extract(net,meta,list(meta['loads']),float(loads.sum()),
                                     float(inverter_kw),float(q),root_factor)
                cached[key]=ACPoint(float(q),point.house_min,point.house_max,point.trafo_pct,
                                    point.line_pct,point.loss_kw,point.pcc_kva)
            return cached[key]
        if mode=='gross' or effective_ratio==0.:
            final=measure(0.); status='Q_OFF'
        else:
            choice=choose_q(measure, cap,q_req,limits,grid_points=q_grid,refine=0)
            final=choice.point; status=choice.status
        # Re-establish the selected Q before saving state, do not leave last probe.
        net.sgen.at[meta['inv'],'q_mvar']=float(final.q_kvar)*root_factor/1000.
        pp.runpp(net,**common.SOLVER)
        res.update(status='CONVERGED',ac_feasible=bool(feasible(final,limits)),q_selected_kvar=final.q_kvar,
           q_requested_kvar=q_req,q_controller_status=status,ac_evaluations=len(cached),
           min_v_pu=final.v_min,max_v_pu=final.v_max,max_trafo_pct=final.trafo_pct,
           max_line_pct=final.line_pct,loss_kw=final.loss_kw,pcc_kva=final.pcc_kva,
           voltage_below_095=int(final.v_min<.95-1e-6),voltage_above_105=int(final.v_max>1.05+1e-6),
           voltage_below_097=int(final.v_min<.97-1e-6),voltage_above_103=int(final.v_max>1.03+1e-6),
           trafo_over_100=int(final.trafo_pct>100+1e-4),line_over_100=int(final.line_pct>100+1e-4),
           error='')
    except Exception as e:
        res.update(status='AC_FAILURE',ac_feasible=False,q_selected_kvar=None,
                   q_requested_kvar=None,q_controller_status='AC_FAILURE',ac_evaluations=0,
                   min_v_pu=None,max_v_pu=None,max_trafo_pct=None,max_line_pct=None,
                   loss_kw=None,pcc_kva=None,voltage_below_095=None,voltage_above_105=None,
                   voltage_below_097=None,voltage_above_103=None,
                   trafo_over_100=None,line_over_100=None,error=str(e)[:300])
    return res

