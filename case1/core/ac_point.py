"""Consolidation candidate only. No campaign imports or automatic execution.

One balanced-equivalent AC operating point, separate physical measurements
and explicit legacy policies. This module is not yet a production replacement.
"""
from dataclasses import dataclass
import math
from typing import Optional
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged

ROOT_FACTOR = 3.0
SOLVER = dict(algorithm="bfsw", init="flat", calculate_voltage_angles=False,
              max_iteration=75, tolerance_mva=1e-8)

@dataclass(frozen=True)
class Measurement:
    p_kw: float
    q_kvar: float
    gross_kw: float
    house_min: float
    house_max: float
    lv_min: float
    lv_max: float
    inverter_v: float
    trafo_pct: float
    line_pct: float
    pcc_p_kw: float
    pcc_q_kvar: float
    loss_kw: float
    residual_kw: float
    min_house: str

    @property
    def pcc_kva(self):
        return math.hypot(self.pcc_p_kw,self.pcc_q_kvar)

@dataclass(frozen=True)
class Policy:
    name: str
    voltage_tol: float
    loading_tol: float
    no_export: bool
    require_balance: bool

A_V6 = Policy("A_V6",1e-6,1e-4,False,False)
B3 = Policy("B3",1e-8,1e-6,False,True)
B4 = Policy("B4",1e-8,1e-6,True,True)
B42 = Policy("B42",1e-8,1e-6,True,True)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def inject(net, meta, values, pf, p_kw, q_kvar, *, exact_cohort=True,
           sorted_house_order=False, require_der_off=False, root_factor=ROOT_FACTOR,
           a_v6_arithmetic=False):
    """Validate identities before mutating; full population rows opt in explicitly."""
    keys = list(values.keys())
    houses = sorted(meta["loads"]) if sorted_house_order else list(meta["loads"])
    require(len(keys)==len(set(keys)), "Duplicate profile keys")
    require(bool(houses) and set(houses)<=set(keys),"Missing household")
    require(not exact_cohort or set(houses)==set(keys),"Unexpected household")
    require(math.isfinite(pf) and 0<pf<=1,"Invalid PF")
    require(math.isfinite(root_factor) and root_factor>0,"Invalid scale")
    require(math.isfinite(p_kw) and p_kw>=0 and math.isfinite(q_kvar),"Invalid inverter injection")
    demand = {h:float(values[h]) for h in houses}
    require(all(math.isfinite(v) and v>=0 for v in demand.values()),"Invalid household demand")
    if require_der_off:
        require(p_kw==0 and q_kvar==0 and float(net.sgen.p_mw.sum())==0 and
                float(net.sgen.q_mvar.sum())==0,"DER must remain off")
    qfac=math.tan(math.acos(pf))
    for h in houses:
        index=meta["loads"][h]
        p=demand[h]*root_factor/1000.
        net.load.at[index,"p_mw"]=p
        net.load.at[index,"q_mvar"]=(demand[h]*qfac*root_factor/1000.
                                      if a_v6_arithmetic else p*qfac)
    net.sgen.at[meta["inv"],"p_mw"]=p_kw*root_factor/1000.
    net.sgen.at[meta["inv"],"q_mvar"]=q_kvar*root_factor/1000.
    return houses, sum(demand.values())

def extract(net, meta, houses, gross_kw, p_kw, q_kvar, root_factor=ROOT_FACTOR):
    house_v=[float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in houses]
    lv_v=[float(net.res_bus.at[i,"vm_pu"]) for i in meta["buses"].values()]
    tr=float(net.res_trafo.at[meta["trafo"],"loading_percent"])
    line=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max())
    pcc_p=float(net.res_ext_grid.p_mw.sum())*1000./root_factor
    pcc_q=float(net.res_ext_grid.q_mvar.sum())*1000./root_factor
    loss=(float(net.res_line.pl_mw.sum())+float(net.res_trafo.pl_mw.sum()))*1000./root_factor
    residual=pcc_p-float(gross_kw)+p_kw-loss
    invv=float(net.res_bus.at[meta["inv_bus"],"vm_pu"])
    require(all(math.isfinite(v) for v in [*house_v,*lv_v,tr,line,pcc_p,pcc_q,loss,residual,invv]),
            "Nonfinite physical measurement")
    return Measurement(p_kw,q_kvar,gross_kw,min(house_v),max(house_v),min(lv_v),max(lv_v),
                       invv,tr,line,pcc_p,pcc_q,loss,residual,houses[house_v.index(min(house_v))])

def solve_point(net,meta,values,pf,p_kw,q_kvar,**kwargs) -> Optional[Measurement]:
    houses,gross=inject(net,meta,values,pf,p_kw,q_kvar,**kwargs)
    try:
        pp.runpp(net,**SOLVER)
    except LoadflowNotConverged:
        return None
    require(bool(net.converged),"Unexpected convergence flag")
    return extract(net,meta,houses,gross,p_kw,q_kvar,kwargs.get("root_factor",ROOT_FACTOR))

def classify(point,policy,*,all_lv=False):
    if point is None:
        return False
    if policy.require_balance:
        require(abs(point.residual_kw)<.002,"AC balance")
    low,high=(point.lv_min,point.lv_max) if all_lv else (point.house_min,point.house_max)
    return bool(low>=.95-policy.voltage_tol and high<=1.05+policy.voltage_tol
                and point.trafo_pct<=100+policy.loading_tol
                and point.line_pct<=100+policy.loading_tol
                and (not policy.no_export or point.pcc_p_kw>=-1e-6))

def legacy_b(point,policy,q_kvar=0.):
    """Return original B3/B4/B42 field schemas; do not infer missing values."""
    require(policy in (B3,B4,B42),"Unsupported adapter policy")
    if point is None:
        if policy==B42:
            return dict(converged=False,all_lv_pass=False,q_kvar=float(q_kvar))
        return dict(converged=False,screen_pass=False,reason="NONCONVERGED")
    ok=classify(point,policy)
    d=dict(converged=True,screen_pass=ok,min_voltage_pu=point.house_min,
           max_voltage_pu=point.house_max,trafo_loading_pct=point.trafo_pct,
           line_loading_pct=point.line_pct,pcc_p_kw=point.pcc_p_kw,
           pcc_q_kvar=point.pcc_q_kvar,loss_kw=point.loss_kw,balance_residual_kw=point.residual_kw)
    if policy==B42:
        d.update(q_kvar=point.q_kvar,all_lv_pass=classify(point,policy,all_lv=True),
                 min_lv_voltage_pu=point.lv_min,max_lv_voltage_pu=point.lv_max,
                 inverter_voltage_pu=point.inverter_v)
    else:
        d["reason"]="PASS" if ok else "LIMIT_VIOLATION"
        if policy==B3:
            d["min_voltage_house"]=point.min_house
    return d
