"""CR05 causal hourly energy controller, conditional hardware, not AC qualification."""
from dataclasses import dataclass
from datetime import timedelta
import math

ETA_INV = .95
ETA_BAT = math.sqrt(.95)
MODULE_NOMINAL = 5.12
STORE_MAX = 4.325
FLOOR = STORE_MAX - .8 * MODULE_NOMINAL
DEVICE_PORT = {3: 3., 5: 5.376}
RESERVES = (.2, .4, .6)
TOL = 1e-9

def require(ok, message):
    if not ok:
        raise ValueError(message)

@dataclass(frozen=True)
class Hardware:
    modules: int
    kva: int
    def __post_init__(self):
        require(type(self.modules) is int and 0 <= self.modules <= 16, "module count")
        require(type(self.kva) is int and self.kva in DEVICE_PORT, "operating kVA")
    @property
    def panels(self):
        return 7 if self.kva == 3 else 12
    @property
    def port(self):
        return min(2.24 * self.modules, DEVICE_PORT[self.kva])
    @property
    def maximum(self):
        return self.modules * STORE_MAX
    @property
    def floor(self):
        return self.modules * FLOOR
    def reserve(self, r):
        require(r in RESERVES, "reserve level")
        return self.modules * max(FLOOR, STORE_MAX - (1-r)*MODULE_NOMINAL)

def step(demand, pv_dc, soc, hw, reserve=.2, *, export=True, grid=True):
    """One hour, current measurements only. SOC is legacy Store coordinate.
    grid=False assumes a functioning island voltage source, not a GFL island.
    No grid charging; no intentional battery export; unity-PF inverter energy proxy.
    """
    require(type(export) is bool and type(grid) is bool, "boolean mode")
    require(all(math.isfinite(x) for x in (demand,pv_dc,soc)), "finite inputs")
    require(demand >= 0 and 0 <= pv_dc <= hw.panels*.435*1.00001, "input range")
    require(hw.floor-TOL <= soc <= hw.maximum+TOL, "SOC range")
    normal_floor = hw.reserve(reserve)
    active_floor = normal_floor if grid else hw.floor
    # After an outage, SOC can be below the normal reserve. Do not invent energy.
    direct_dc = min(pv_dc, min(demand,hw.kva)/ETA_INV)
    direct_ac = direct_dc*ETA_INV
    surplus = max(0.,pv_dc-direct_dc)
    charge = min(surplus,hw.port,max(0.,hw.maximum-soc)/ETA_BAT)
    deficit_ac = max(0.,min(demand,hw.kva)-direct_ac)
    withdrawal = min(hw.port,max(0.,soc-active_floor),deficit_ac/(ETA_INV*ETA_BAT))
    discharge_dc = withdrawal*ETA_BAT
    local_ac = direct_ac+discharge_dc*ETA_INV
    remaining_pv = max(0.,surplus-charge)
    exported = min(remaining_pv*ETA_INV,max(0.,hw.kva-local_ac)) if grid and export else 0.
    spill = max(0.,remaining_pv-exported/ETA_INV)
    deficit = max(0.,demand-local_ac)
    imported = deficit if grid else 0.
    ens = 0. if grid else deficit
    next_soc = soc+charge*ETA_BAT-withdrawal
    if abs(next_soc-hw.floor)<=TOL: next_soc=hw.floor
    if abs(next_soc-hw.maximum)<=TOL: next_soc=hw.maximum
    return dict(demand_kw=demand,pv_dc_available_kw=pv_dc,soc_start_kwh=soc,
                soc_end_kwh=next_soc,active_floor_kwh=active_floor,normal_reserve_kwh=normal_floor,
                direct_pv_ac_kw=direct_ac,battery_charge_dc_kw=charge,
                battery_store_withdrawal_kw=withdrawal,battery_discharge_dc_kw=discharge_dc,
                local_supply_kw=local_ac,inverter_ac_kw=local_ac+exported,
                grid_import_kw=imported,grid_export_kw=exported,curtailed_pv_dc_kw=spill,
                unserved_kw=ens,grid_available=grid,export_enabled=export)

def trajectory(clock, demand, pv, soc, hw, reserve=.2, *, export=True, grid=True):
    require(len(clock)==len(demand)==len(pv) and len(clock)>0, "input lengths")
    require(all(b-a==timedelta(hours=1) for a,b in zip(clock,clock[1:])), "hourly clock")
    rows=[]
    for t,d,g in zip(clock,demand,pv):
        row=step(float(d),float(g),soc,hw,reserve,export=export,grid=grid)
        row["timestamp_lst"]=t.isoformat(sep=" ")
        rows.append(row)
        soc=row["soc_end_kwh"]
    return rows

def periodic(clock,demand,pv,hw,reserve=.2,*,export=True):
    """Repeated-year boundary from full; convergence must be demonstrated."""
    start=hw.maximum
    for iteration in range(1,31):
        rows=trajectory(clock,demand,pv,start,hw,reserve,export=export)
        end=rows[-1]["soc_end_kwh"]
        if abs(end-start)<=TOL:
            return rows,iteration
        start=end
    raise RuntimeError("Periodic SOC failed to converge in 30 passes")
