"""Bounded common energy-to-AC workflow during consolidation freeze.

No automatic scenario construction, hardware sizing, annual AC, or feedback
redispatch. A caller supplies an explicit network and named household series.
"""
import math
from dataclasses import dataclass
import numpy as np
import pandas as pd
import pandapower as pp
from case1.core import ac_point as ac
from case1.core.energy_interface import EnergyModel,check_series

@dataclass(frozen=True)
class ReplayResult:
    points: pd.DataFrame
    energy_origin: str
    policy: str
    annual_ac_qualified: bool = False

def require(ok,msg):
    if not ok:raise ValueError(msg)

def replay(energy: EnergyModel, hardware, household_kw, pv_pu, network, meta,
           indices, *, policy, pf, trajectory=None, territory=None, q_ratio=.25,
           q_grid=9, fixture=False):
    """Solve one fixed LP fixture or read an authenticated caller-supplied trajectory.

    Study A uses its original controller. Study B Q0 is explicitly distinct
    from the separately qualified B42 coordinated controller. No new annual LP.
    """
    require(isinstance(household_kw,pd.DataFrame),"Named household DataFrame required")
    require(household_kw.columns.is_unique and set(household_kw.columns)==set(meta["loads"]),
            "Network/cohort identity mismatch")
    values=household_kw.to_numpy(float)
    require(np.isfinite(values).all() and (values>=0).all(),"Invalid household demand")
    demand=household_kw.sum(axis=1)
    check_series(demand,pv_pu,fixture)
    require(math.isfinite(pf) and 0<pf<=1,"Invalid PF")
    require(policy in ("A_V6","B42_Q0"),"Unsupported explicit replay policy")
    require(math.isfinite(q_ratio) and 0<=q_ratio<=1 and isinstance(q_grid,int) and q_grid>=5,"Invalid control settings")
    ids=list(indices)
    require(1<=len(ids)<=48 and len(set(ids))==len(ids) and all(isinstance(i,(int,np.integer)) and 0<=i<len(demand) for i in ids),"Replay limited to 1–48 distinct valid hours")
    if trajectory is None:
        require(fixture,"Annual energy optimization disabled during freeze")
        frame,_=energy.fixed(hardware,demand,pv_pu,fixture=True)
        origin="SYNTHETIC_FIXED_LP"
    else:
        frame=trajectory.copy()
        if "timestamp_lst" in frame.columns:
            frame["timestamp_lst"]=pd.to_datetime(frame["timestamp_lst"])
            frame=frame.set_index("timestamp_lst")
        require(frame.index.equals(demand.index),"Trajectory chronology mismatch")
        if not fixture:
            energy.validate_annual(frame,demand,hardware,source_name="integrated replay")
        else:
            raise ValueError("External synthetic dispatch is not supported")
        origin="CALLER_AUTHENTICATED_ANNUAL_INPUT"
    require(np.allclose(frame.demand_kw,demand,atol=1e-5,rtol=0),"Energy/cohort demand mismatch")
    expected=pv_pu.clip(0,1)*hardware.panels*energy.model.PANEL_KW
    require(np.allclose(frame.pv_dc_available_kw,expected,atol=1e-5,rtol=0),"Energy/PV source mismatch")
    p=frame.inverter_ac_kw.to_numpy(float)
    require(np.isfinite(p).all() and (p>=-1e-7).all() and (p<=hardware.inverter_kva+1e-6).all(),"Inverter rating exceeded")
    if policy=="A_V6":
        energy.a.repo_modules(energy.repo)
        from case1.core.a_adapter import solve_a_hour
    rows=[]
    for i in ids:
        ts=demand.index[i];load=household_kw.iloc[i]
        active=float(p[i]);solar=float(frame.pv_dc_available_kw.iloc[i])
        if policy=="A_V6":
            result=solve_a_hour(network,meta,territory,ts,load,pf,active,hardware.inverter_kva,solar,q_ratio,q_grid,"pvbess",pp)
        else:
            result=ac.legacy_b(ac.solve_point(network,meta,load,pf,active,0.),ac.B42,0.)
        rows.append(dict(hour_index=int(i),timestamp=str(ts),gross_kw=float(demand.iloc[i]),inverter_p_kw=active,pv_dc_available_kw=solar,**result))
    return ReplayResult(pd.DataFrame(rows),origin,policy)
