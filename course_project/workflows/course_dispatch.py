"""Course fixed hardware energy adapter: reuse original PyPSA network and equations.
Only base unity-PF inverter energy screening, no AC losses or field qualification.
No legacy tariff imported into the objective. Exact fixed hardware, no ENS, cyclic.
"""
from pathlib import Path
import math, sys
import numpy as np
import pandas as pd
import xarray as xr
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def solve_course(snapshot,demand,pv,panels,modules,operating_kva,port_kw,export,*,night_bounds=None,load_pf=.98):
    model_path=Path(snapshot)/"case1/studies/pypsa_joint_optimization_v1"
    sys.path.insert(0,str(model_path))
    import model
    req(Path(model.__file__).resolve()==(model_path/"model.py").resolve(),"Wrong model origin")
    req(isinstance(panels,int) and panels in (7,12) and isinstance(modules,int) and 0<=modules<=16,"Hardware counts")
    req((panels,operating_kva) in ((7,3),(12,5)),"Frozen course sizing")
    req(math.isfinite(port_kw) and port_kw>0,"Explicit battery port required")
    req(demand.index.equals(pv.index) and isinstance(demand.index,pd.DatetimeIndex),"Clock")
    req(len(demand)>=2 and (np.diff(demand.index.as_unit("ns").asi8)==3600_000_000_000).all(),"Consecutive hourly clock")
    req(np.isfinite(demand).all() and np.isfinite(pv).all() and (demand>=0).all() and pv.between(0,1.00001).all(),"Input values")
    req(load_pf in (.98,.95),"Qualified course PF scope")
    power=min(modules*2.24,port_kw)
    # reference_credit only enables the legacy export component. Explicitly remove its price
    # before model construction, then replace objective with physical lexicographic priorities.
    settings=model.Settings(transformer_kva=operating_kva,loading_pu=1.,load_pf=load_pf,
        max_panels=panels,fixed_panels=panels,max_battery_modules=modules,
        fixed_battery_modules=modules,max_battery_power_kw=max(power,.001),
        max_inverter_kva=operating_kva,export_policy="reference_credit" if export else "zero",
        objective="economic",discrete=False,allow_unserved=False)
    n=model.make_network(demand,pv,settings)
    if export:n.generators.loc["GRID_EXPORT","marginal_cost"]=0.
    n.optimize.create_model()
    model.add_investment_constraints(n,settings)
    lp=n.model
    inv=lp.variables["Link-p_nom"].sel(name="PV_INVERTER")
    bat=lp.variables["Link-p_nom"].sel(name="BAT_DISCHARGE")
    lp.add_constraints(model.ETA_INV*inv==operating_kva,name="course_fixed_operating_kva")
    lp.add_constraints(bat==power,name="course_fixed_port_kw")
    e=lp.variables["Store-e"].sel(name="BATTERY")
    floor=modules*max(0.,model.BATTERY_USABLE_KWH-.8*5.12)
    lp.add_constraints(e>=floor,name="course_physical_floor")
    req(bool(n.stores.at["BATTERY","e_cyclic"]),"Cyclic boundary")
    available=pv.to_numpy(float)*panels*model.PANEL_KW
    demand_np=demand.to_numpy(float)
    direct_target=np.minimum(demand_np,operating_kva)/model.ETA_INV
    surplus=np.maximum(available-direct_target,0)
    deficit=np.maximum(direct_target-available,0)
    def arr(values):return xr.DataArray(values,coords={"snapshot":n.snapshots},dims=["snapshot"])
    charge=lp.variables["Link-p"].sel(name="BAT_CHARGE")
    discharge=lp.variables["Link-p"].sel(name="BAT_DISCHARGE")
    imported=lp.variables["Generator-p"].sel(name="GRID_IMPORT")
    lp.add_constraints(charge<=arr(surplus),name="course_charge_only_PV_surplus")
    lp.add_constraints(model.ETA_BAT*discharge<=arr(deficit),name="course_discharge_only_local_deficit")
    lp.add_constraints(imported<=arr(np.maximum(demand_np-np.minimum(available*model.ETA_INV,operating_kva),0)),name="course_direct_PV_first")
    if export:
        exported=-lp.variables["Generator-p"].sel(name="GRID_EXPORT")
        lp.add_constraints(exported<=arr(np.maximum(np.minimum(available*model.ETA_INV,operating_kva)-demand_np,0)),name="course_export_only_PV_surplus")
    if night_bounds is not None:
        req(isinstance(night_bounds,pd.DataFrame) and night_bounds.index.equals(demand.index),"Bound chronology")
        lo=night_bounds["p_min_kw"].to_numpy(float);hi=night_bounds["p_max_kw"].to_numpy(float)
        req(np.isfinite(lo).all() and np.isfinite(hi).all() and (lo>=0).all() and (lo<=hi).all() and (hi<=operating_kva+1e-9).all(),"Bound range")
        active=(lo>1e-10)|(hi<operating_kva-1e-10)
        req((available[active]<=1e-9).all(),"Night bounds applied to PV hours")
        inverter=lp.variables["Link-p"].sel(name="PV_INVERTER")*model.ETA_INV
        lp.add_constraints(inverter>=arr(lo),name="course_electrical_lower_p")
        lp.add_constraints(inverter<=arr(hi),name="course_electrical_upper_p")
    lp.add_objective(imported.sum(),overwrite=True)
    s,c=n.optimize.solve_model(solver_name=settings.solver_name)
    if c=="infeasible":
        return None,{"status":"INFEASIBLE_ENERGY_SCREEN","solver_calls":1,"condition":str(c)}
    req(s=="ok" and c=="optimal","Phase 1 "+str((s,c)))
    best=float(n.generators_t.p["GRID_IMPORT"].sum())
    lp.add_constraints(imported.sum()<=best+1e-6,name="course_preserve_minimum_imports")
    lp.add_objective(-exported.sum() if export else charge.sum()+discharge.sum(),overwrite=True)
    s,c=n.optimize.solve_model(solver_name=settings.solver_name)
    req(s=="ok" and c=="optimal","Phase 2 "+str((s,c)))
    t=model.extract(n,settings,demand)
    tol=1e-5
    req(np.allclose(t.pcc_q_kvar_proxy,demand.to_numpy(float)*np.sqrt(1/load_pf**2-1),rtol=0,atol=tol),"Scalar PF identity")
    req(t.pcc_kva_proxy.max()<=operating_kva+1e-3,"Scalar apparent-power envelope")
    req(t.unserved_kw.abs().max()<=tol,"ENS")
    req(t.grid_import_kw.sum()<=best+tol,"Import priority")
    req((t.grid_import_kw*t.grid_export_kw).abs().max()<=tol,"Simultaneous import/export")
    req((t.battery_charge_dc_kw*t.battery_discharge_dc_kw).abs().max()<=tol,"Simultaneous charge/discharge")
    req((t.battery_discharge_dc_kw*t.grid_export_kw).abs().max()<=tol,"Battery export")
    req((t.battery_charge_dc_kw.to_numpy()-surplus).max()<=tol,"PV charge limit")
    req((t.battery_discharge_dc_kw.to_numpy()-deficit).max()<=tol,"Discharge deficit limit")
    req(t.battery_soc_usable_kwh.min()>=floor-tol and t.battery_soc_usable_kwh.max()<=modules*model.BATTERY_USABLE_KWH+tol,"SOC bounds")
    soc=t.battery_soc_usable_kwh.to_numpy(float)
    residual=soc-np.roll(soc,1)-model.ETA_BAT*t.battery_charge_dc_kw.to_numpy()+t.battery_discharge_dc_kw.to_numpy()/model.ETA_BAT
    req(np.max(np.abs(residual))<=tol,"Cyclic SOC closure")
    dc=t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV
    req(dc.abs().max()<=tol,"DC balance")
    req((t.inverter_ac_kw<=operating_kva+tol).all(),"Operating output cap")
    req((t.grid_export_kw.abs()<=tol).all() if not export else True,"Zero export")
    if night_bounds is not None:
        req((t.inverter_ac_kw.to_numpy()>=lo-tol).all() and (t.inverter_ac_kw.to_numpy()<=hi+tol).all(),"Electrical interval compliance")
    d=float(t.demand_kw.sum());i=float(t.grid_import_kw.sum())
    r={"status":"OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED","solver_calls":2,"demand_kwh":d,
       "imports_kwh":i,"exports_kwh":float(t.grid_export_kw.sum()),
       "pv_available_dc_kwh":float(t.pv_dc_available_kw.sum()),"spill_dc_kwh":float(t.curtailed_pv_dc_kw.sum()),
       "self_sufficiency_pct":100*(d-i)/d if d else None,"battery_port_bound_kw":power,
       "max_pcc_kva":float(t.pcc_kva_proxy.max()),"max_soc_residual_kwh":float(np.abs(residual).max()),
       "max_dc_residual_kw":float(dc.abs().max()),"economic_results":None}
    return t,r
