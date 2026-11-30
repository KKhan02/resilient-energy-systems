"""Common energy-model interface candidate; no automatic execution.

Preserves the original PyPSA/Linopy equations, fixed-hardware constraints,
physical SOC convention and separate causal sensitivity. Not a new solver.
"""
from pathlib import Path
import hashlib
import importlib
import sys
import numpy as np
import pandas as pd

SOURCES={
 "model":("case1/studies/pypsa_joint_optimization_v1/model.py","4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab"),
 "fixed_hardware":("case1/studies/ac_aware_redispatch_v1/fixed_hardware.py","126ecaf3127814abde12ec287f280af3e653c1f22bfd096b9c39c6d48afeebd4"),
 "validate_annual_ac":("case1/studies/ac_aware_redispatch_v1/validate_annual_ac.py","03909ae1b9357d1db192cf895a12d4cf8116c4e22437dafee150eb2ed377a7f4"),
 "seed_study_a_v6":("case1/studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py","dd52ba805c67526a36ce88d55d62860f836ac22ccb0284d3343009296c0f6a8b"),
}
def sha(b):return hashlib.sha256(b).hexdigest()
def authenticate(path,expected):
    raw=path.read_bytes();lf=raw.replace(b"\r\n",b"\n")
    if expected not in {sha(raw),sha(lf),sha(lf.replace(b"\n",b"\r\n"))}:
        raise ValueError("Source identity mismatch "+str(path))
    return sha(raw)
def load_checked(name,path):
    present=sys.modules.get(name)
    if present is not None and Path(present.__file__).resolve()!=path.resolve():
        raise ImportError("Conflicting module already loaded: "+name)
    sys.path.insert(0,str(path.parent))
    try: mod=importlib.import_module(name)
    finally: sys.path.pop(0)
    if Path(mod.__file__).resolve()!=path.resolve():raise ImportError("Wrong module "+name)
    return mod
def check_series(demand,pv,fixture=False):
    if not isinstance(demand,pd.Series) or not isinstance(pv,pd.Series):
        raise TypeError("Demand and PV must be Series")
    if not isinstance(demand.index,pd.DatetimeIndex) or not demand.index.equals(pv.index):
        raise ValueError("Hourly chronology mismatch")
    if demand.index.tz is not None:raise ValueError("Use source local standard time without timezone")
    if not fixture and not demand.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")):
        raise ValueError("Research requires complete 2025 hourly series")
    if fixture and not 2<=len(demand)<=48:raise ValueError("Fixture limited to 2–48 hours")
    if not np.all(np.diff(demand.index.as_unit("ns").asi8)==3600_000_000_000):
        raise ValueError("Nonconsecutive hourly series")
    d=demand.to_numpy(float);p=pv.to_numpy(float)
    if not np.isfinite(d).all() or not np.isfinite(p).all() or (d<0).any() or (p<0).any() or (p>1.00001).any():
        raise ValueError("Invalid demand or PV availability")

class EnergyModel:
    def __init__(self,repo):
        self.repo=Path(repo).resolve()
        self.source_hashes={rel:authenticate(self.repo/rel,h) for rel,h in SOURCES.values()}
        self.model=load_checked("model",self.repo/SOURCES["model"][0])
        self.fixed_module=load_checked("fixed_hardware",self.repo/SOURCES["fixed_hardware"][0])
        self.a=load_checked("seed_study_a_v6",self.repo/SOURCES["seed_study_a_v6"][0])
        self.validator=load_checked("validate_annual_ac",self.repo/SOURCES["validate_annual_ac"][0])
    def fixed(self,hardware,demand,pv,corridors=None,min_physical_soc=.20,*,fixture=False):
        check_series(demand,pv,fixture)
        if not isinstance(hardware,self.fixed_module.Hardware):raise TypeError("Expected original Hardware")
        hourly,summary=self.fixed_module.solve_fixed(self.repo,hardware,demand,pv,corridors,min_physical_soc)
        return hourly,summary
    def investment(self,settings,demand,pv,*,fixture=False):
        check_series(demand,pv,fixture)
        if not isinstance(settings,self.model.Settings):raise TypeError("Expected original Settings")
        network=self.model.solve(demand,pv,settings)
        hourly=self.model.extract(network,settings,demand)
        summary=self.model.summarize(network,hourly,settings,"COMMON_INVESTMENT")
        return hourly,summary
    def causal(self,hardware,demand,pv,initial_store_kwh,*,fixture=False):
        check_series(demand,pv,fixture)
        if not isinstance(hardware,self.fixed_module.Hardware):raise TypeError("Expected original Hardware")
        result=self.a.causal_pv_first_dispatch(demand.to_numpy(float),
             pv.to_numpy(float)*hardware.panels*self.model.PANEL_KW,initial_store_kwh,
             hardware.panels,hardware.battery_modules,hardware.inverter_kva,hardware.battery_power_dc_kw)
        result.index=demand.index;result.index.name="timestamp_lst"
        return result
    def validate_annual(self,hourly,demand,hardware,min_physical_soc=.20,source_name="annual"):
        if not isinstance(hardware,self.fixed_module.Hardware):raise TypeError("Expected original Hardware")
        if not demand.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")):
            raise ValueError("Expected complete ordered demand")
        table=hourly.copy()
        if "timestamp_lst" not in table:
            table.index.name="timestamp_lst";table=table.reset_index()
        else:table=table.reset_index(drop=True)
        self.validator.validate_trajectory(table,demand,hardware,min_physical_soc,source_name)
    def metrics(self,hourly,modules):
        return self.a.metrics_for_dispatch(hourly,modules)
