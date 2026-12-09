"""Conditional island energy proxy; not dynamic, protection or islanded AC validation."""
from datetime import datetime,timedelta
from causal_cr05 import Hardware,step,ETA_INV,ETA_BAT,require
import math
def outage(clock,demand,pv,soc,hw,mode):
    require(mode in ("GFL","GFM"),"Mode")
    require(len(clock)==len(demand)==len(pv)==24,"24 hour event")
    require(all(b-a==timedelta(hours=1) for a,b in zip(clock,clock[1:])),"Clock")
    require(math.isfinite(soc) and hw.floor-1e-9<=soc<=hw.maximum+1e-9,"Actual initial SOC")
    rows=[]
    for t,d,g in zip(clock,demand,pv):
        d,g=float(d),float(g)
        require(math.isfinite(d) and math.isfinite(g) and d>=0 and 0<=g<=hw.panels*.435*1.00001,"Inputs")
        if mode=="GFM":
            x=step(d,g,soc,hw,.2,export=False,grid=False)
        else:
            x=dict(demand_kw=d,pv_dc_available_kw=g,soc_start_kwh=soc,soc_end_kwh=soc,
                local_supply_kw=0.,unserved_kw=d,grid_import_kw=0.,grid_export_kw=0.,
                direct_pv_ac_kw=0.,battery_charge_dc_kw=0.,battery_store_withdrawal_kw=0.,
                battery_discharge_dc_kw=0.,inverter_ac_kw=0.,curtailed_pv_dc_kw=g)
        x["timestamp_lst"]=t.isoformat(sep=" ");rows.append(x);soc=x["soc_end_kwh"]
    return rows

def selftest():
    clock=[datetime(2025,1,1)+timedelta(hours=i) for i in range(24)]
    checks=[]
    def eq(name,a,b):
        require(math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-8),name)
        checks.append(name)
    h=Hardware(1,5);eta=.95*math.sqrt(.95)
    def run(d,g,s,hw=h,mode="GFM"):
        r=outage(clock,d,g,s,hw,mode)
        for i,x in enumerate(r):
            eq("load balance",x["local_supply_kw"]+x["unserved_kw"],d[i])
            eq("no grid import",x["grid_import_kw"],0)
            eq("no grid export",x["grid_export_kw"],0)
            eq("chronological SOC",x["soc_start_kwh"],s if i==0 else r[i-1]["soc_end_kwh"])
            eq("SOC balance",x["soc_end_kwh"],x["soc_start_kwh"]+math.sqrt(.95)*x["battery_charge_dc_kw"]-x["battery_store_withdrawal_kw"])
            eq("PV balance",g[i],x["direct_pv_ac_kw"]/.95+x["battery_charge_dc_kw"]+x["curtailed_pv_dc_kw"])
            require(hw.floor-1e-8<=x["soc_end_kwh"]<=hw.maximum+1e-8 and 0<=x["inverter_ac_kw"]<=hw.kva+1e-8 and 0<=x["battery_store_withdrawal_kw"]<=hw.port+1e-8 and 0<=x["battery_charge_dc_kw"]<=hw.port+1e-8,"Bounds")
        return r
    r=run([1.]*24,[0.]*24,h.maximum)
    eq("zero PV total supply",sum(x["local_supply_kw"] for x in r),(h.maximum-h.floor)*eta)
    eq("physical floor",r[-1]["soc_end_kwh"],h.floor)
    eq("depleted actual start",run([1.]*24,[0.]*24,h.floor)[0]["local_supply_kw"],0)
    eq("battery port clip",run([5.]*24,[0.]*24,h.maximum)[0]["local_supply_kw"],2.24*eta)
    big=Hardware(4,3)
    eq("3 kVA inverter limit",run([5.]*24,[.5]*24,big.maximum,big)[0]["local_supply_kw"],3)
    b0=Hardware(0,5)
    eq("PV only daylight",run([2.]*24,[1.]*24,0,b0)[0]["local_supply_kw"],.95)
    eq("PV charging",run([0.]*24,[1.]*24,h.floor)[0]["soc_end_kwh"],h.floor+math.sqrt(.95))
    eq("GFL no intentional island",sum(x["unserved_kw"] for x in run([1.]*24,[2.]*24,h.maximum,h,"GFL")),24)
    require(r==outage(clock,[1.]*24,[0.]*24,h.maximum,h,"GFM"),"Independent event restart")
    require(r[:12]==outage(clock,[1.]*12+[5.]*12,[0.]*12+[2.]*12,h.maximum,h,"GFM")[:12],"Future prefix")
    checks+=["independent event restart","unchanged future prefix"]
    return dict(status="PASS",checks=len(checks),named_checks=sorted(set(checks)),new_AC=0,new_LP=0,annual_outage_events=0)
