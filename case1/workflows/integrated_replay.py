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
from case1.core.energy_interface import EnergyModel,check_series,authenticate,load_checked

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
    from the B42 local and coordinated controller policies. No new annual LP.
    """
    require(isinstance(household_kw,pd.DataFrame),"Named household DataFrame required")
    require(household_kw.columns.is_unique and set(household_kw.columns)==set(meta["loads"]),
            "Network/cohort identity mismatch")
    values=household_kw.to_numpy(float)
    require(np.isfinite(values).all() and (values>=0).all(),"Invalid household demand")
    demand=household_kw.sum(axis=1)
    check_series(demand,pv_pu,fixture)
    require(math.isfinite(pf) and 0<pf<=1,"Invalid PF")
    require(policy in ("A_V6","B42_Q0","B42_CONTROL"),"Unsupported explicit replay policy")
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
    if policy=="B42_CONTROL":
        energy.a.repo_modules(energy.repo)
        for name,rel,h in (
            ("hil_voltvar","case1/studies/epm_gis_pandapower_v1/hil_voltvar.py","9a63bd182b7c1ac29e15afdfbe7fe6f67d5402a9ad655b6dcd8a4bddefe70b5c"),
            ("coordinated_q_control","case1/studies/epm_gis_pandapower_v1/coordinated_q_control.py","10560af0fedfa9a92f72621ac775273be59eca0493fdf2eed4b4ec8d26504325"),
            ("corridors","case1/studies/ac_aware_redispatch_v1/corridors.py", "baf75dd3d3f966812f5254780421af87e83d6057c17b92d1f34cc1d1e7d77689")):
            path=energy.repo/rel
            authenticate(path,h);load_checked(name,path)
        from case1.core.b_adapter import measure,control
    rows=[]
    for i in ids:
        ts=demand.index[i];load=household_kw.iloc[i]
        active=float(p[i]);solar=float(frame.pv_dc_available_kw.iloc[i])
        if policy=="A_V6":
            result=solve_a_hour(network,meta,territory,ts,load,pf,active,hardware.inverter_kva,solar,q_ratio,q_grid,"pvbess",pp)
        elif policy=="B42_CONTROL":
            base=measure(network,meta,load,pf,active,0.)
            require(base["converged"],"B42 Q0 baseline failed")
            info=dict(hour_index=int(i),timestamp=str(ts),gross_kw=float(demand.iloc[i]),inverter_p_kw=active,pv_dc_available_kw=solar)
            rows.append(info|dict(policy="Q0",q_ratio=0.,q_capability_kvar=0.,controller_status="Q0_REPLAY",local_iterations=0,q_request_kvar=0.,unique_search_probes=0,controller_complete=True,baseline_all_lv_pass=base["all_lv_pass"],policy_pass=base["all_lv_pass"],**base))
            for ratio in (.25,.48):
                rr,_,cap=control(network,meta,load,pf,active,hardware.inverter_kva,solar,ratio,base)
                for pol,v,status,iters,req,count,complete in rr:
                    rows.append(info|dict(policy=pol,q_ratio=ratio,q_capability_kvar=cap,controller_status=status,local_iterations=iters,q_request_kvar=req,unique_search_probes=int(count),controller_complete=complete,baseline_all_lv_pass=base["all_lv_pass"],policy_pass=bool(v["all_lv_pass"] and (pol!="LOCAL_VOLT_VAR" or complete)),**v))
            continue
        else:
            result=ac.legacy_b(ac.solve_point(network,meta,load,pf,active,0.),ac.B42,0.)
        rows.append(dict(hour_index=int(i),timestamp=str(ts),gross_kw=float(demand.iloc[i]),inverter_p_kw=active,pv_dc_available_kw=solar,**result))
    return ReplayResult(pd.DataFrame(rows),origin,policy)
