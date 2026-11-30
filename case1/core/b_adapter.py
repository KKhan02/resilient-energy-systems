"""B42 controller adapter: same historical search and scoring, common AC measurement.
No monkeypatching, and no new control policy. Requires authenticated legacy modules.
"""
import math
import numpy as np
from pandapower.auxiliary import LoadflowNotConverged
from . import ac_point as ac
from hil_voltvar import HILParams, capability_kvar, q_command, solve_q
from coordinated_q_control import ACLimits, ACPoint, choose_q, score
from corridors import q_ratio_at_hour

ROOT_FACTOR=3.0
LIMIT=ACLimits(.95,1.05,100.,100.)
def check(ok,msg):
    if not ok: raise ValueError(msg)
def measure(net,meta,values,pf,p,q):
    return ac.legacy_b(ac.solve_point(net,meta,values,pf,p,q,exact_cohort=True),ac.B42,q)

def point(a):
    return ACPoint(a["q_kvar"],a["min_lv_voltage_pu"],a["max_lv_voltage_pu"],a["trafo_loading_pct"],a["line_loading_pct"],a["loss_kw"],math.hypot(a["pcc_p_kw"],a["pcc_q_kvar"]))

class ProbeNonconverged(Exception):
    pass

def control(net,meta,values,pf,p,s,pv,ratio,baseline):
    # Existing run_coordinated_q default: installed AC active rating = S_kVA
    # only as an explicit historical unity-PF rating proxy, not PV DC kWp/vendor rating.
    active_rating=s
    eff=q_ratio_at_hour(pv,ratio,False)
    hp=HILParams(q_ratio=eff)
    cap=capability_kvar(p,s,active_rating,hp)
    if cap<1e-9:
        status="ZERO_SOLAR_Q_OFF" if eff==0 else "ZERO_CAPABILITY"
        return [(policy,baseline.copy(),status,0,0.,0.,True) for policy in ("LOCAL_VOLT_VAR","COORDINATED_Q")],[],cap
    cache={0.:baseline.copy()}; attempts=[]
    def get(q):
        q=float(q);k=round(q,11)
        check(abs(q)<=cap+1e-7 and p*p+q*q<=s*s+1e-6,"Q capability")
        if k not in cache:
            cache[k]=measure(net,meta,values,pf,p,q);attempts.append(cache[k])
        return cache[k]
    # Reset exact fixed load and inverter P/Q before original local controller.
    get(0.)
    # The prior baseline call set P/load; measure can have been used by previous ratio.
    # solve_q itself resets Q and leaves P/load unchanged.
    iters=0;req=0.;local_status="LOCAL_SETTLED";local=None
    try:
        req,_,iters=solve_q(net,meta["inv"],meta["inv_bus"],p,s,active_rating,"volt_var",hp,ROOT_FACTOR,tolerance_kvar=.001)
        local=get(req)
        if not local["converged"]:
            local_status="LOCAL_AC_NONCONVERGED"
        elif abs(q_command(local["inverter_voltage_pu"],p,s,active_rating,params=hp)-req)>.003+1e-8:
            local_status="LOCAL_RESIDUAL_NOT_SETTLED"
    except LoadflowNotConverged:
        local_status="LOCAL_AC_NONCONVERGED"
    except RuntimeError as e:
        if "Volt-Var solver failed to settle" not in str(e):
            raise
        local_status="LOCAL_NOT_SETTLED"
    if local is None:local=dict(converged=False,all_lv_pass=False,q_kvar=None)
    local_ok=local_status=="LOCAL_SETTLED"
    if not local_ok:
        # Preserve physical classification separately from controller settlement.
        req=0.
    req=float(req)
    def adapter(q):
        a=get(q)
        if not a["converged"]:raise ProbeNonconverged()
        return point(a)
    search_complete=True
    try:
        choose_q(adapter,cap,req,LIMIT,grid_points=11,refine=1)
    except ProbeNonconverged:
        search_complete=False
        # The original search stops on a nonconvergent probe. Continue remaining
        # initial grid points explicitly, retaining actual converged/nonconverged outcomes.
        for q in np.linspace(-cap,cap,11):get(float(q))
    valid=[a for a in cache.values() if a["converged"]]
    check(valid,"baseline convergence")
    # Original score only ranks the actual points; strict all-LV + zero export
    # overrides its looser feasibility tolerance and missing reverse-export test.
    win=min(valid,key=lambda a:(not a["all_lv_pass"],score(point(a),LIMIT,req,cap),abs(a["q_kvar"])))
    status=("SAMPLED_Q_FEASIBLE" if win["all_lv_pass"] else "NO_SAMPLED_Q_FEASIBLE")
    if not search_complete:status+="_GRID_FALLBACK"
    check(not baseline["all_lv_pass"] or win["all_lv_pass"],"coordinated search must retain Q0 pass")
    return [("LOCAL_VOLT_VAR",local,local_status,iters,req,float(len(attempts)),local_ok),
            ("COORDINATED_Q",win,status,0,req,float(len(attempts)),search_complete)],attempts,cap

