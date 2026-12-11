"""Reprice fixed archived dispatch. Usage: python reproduce_tariff_ranking.py INPUT.csv OUTPUT.csv"""
import csv, sys, math
from collections import defaultdict
rates={"E1":454.2/3517,"E2":567.75/3517,"E3":903.38/3517,"E4":1062.8/3517,"HIST":.29}
def f(x,k): return float(x[k])
groups=defaultdict(list)
with open(sys.argv[1],newline="",encoding="utf-8-sig") as src:
    allrows=list(csv.DictReader(src))
assert len(allrows)==6840
for x in allrows:
    if x["status"]=="OPTIMAL_ENERGY_SCREEN_ONLY_NO_AC_FEEDER": groups[x["case"]+"|"+x["kva"]].append(x)
assert len(groups)==60 and sum(map(len,groups.values()))==6820
out=[]
for group,rows in groups.items():
    for tariff,rate in rates.items():
        def cost(x): return f(x,"annual_equipment_usd")+rate*f(x,"grid_import_kwh")
        eligible=[x for x in rows if x["export_policy"]=="zero" and abs(f(x,"grid_export_kwh"))<1e-6 and abs(f(x,"unserved_kwh"))<1e-6 and math.isfinite(cost(x))]
        x=min(eligible,key=lambda x:(cost(x),x["task_key"]))
        grid=any(f(y,"pv_kwp")==f(y,"battery_modules_equivalent")==f(y,"inverter_ac_kva_assumed_unity_pf")==0 for y in eligible)
        out.append(dict(group=group,tariff=tariff,rate=rate,rows=len(eligible),pv=f(x,"panels_equivalent"),bat=f(x,"battery_modules_equivalent"),inv=f(x,"inverter_ac_kva_assumed_unity_pf"),import_=f(x,"grid_import_kwh"),cost=cost(x),saving=f(x,"demand_kwh")*rate-cost(x),grid_feasible=str(grid).lower(),task_key=x["task_key"]))
assert len(out)==300
for x in out: x["import"]=x.pop("import_")
fields=["group","tariff","rate","rows","pv","bat","inv","import","cost","saving","grid_feasible","task_key"]
with open(sys.argv[2],"w",newline="",encoding="utf-8") as dst:
    w=csv.DictWriter(dst,fieldnames=fields); w.writeheader(); w.writerows(out)
