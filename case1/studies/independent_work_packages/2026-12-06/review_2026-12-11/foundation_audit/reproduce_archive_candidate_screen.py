"""Read-only reproduction; no optimization."""
import csv,math
from pathlib import Path
src=Path("case1/studies/pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv")
caps={5:(6.5,120),6:(7.8,135),7.6:(9.88,190),8:(10.4,190)}
with src.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
assert len(rows)==6840
ok=[r for r in rows if r["status"]=="OPTIMAL_ENERGY_SCREEN_ONLY_NO_AC_FEEDER"]
assert len(ok)==6820
out=[]
for x in ok:
    b,inv,p,pv,n=(float(x[k]) for k in ("battery_modules_equivalent","inverter_ac_kva_assumed_unity_pf","battery_power_dc_kw","pv_kwp","panels_equivalent"))
    assert all(map(math.isfinite,(b,inv,p,pv,n))) and abs(b-round(b))<=1e-6 and abs(n-round(n))<=1e-6
    cap=caps.get(round(inv,5)); f1=p>2.24*b+1e-6; f2=p>2.88*b+1e-6
    f3=pv>cap[0]+1e-6 if cap else None; f4=p>cap[1]*.0448+1e-6 if cap else None
    status="NO_DER" if inv==0 else "NO_EXACT_SKU_MAPPING" if not cap else "FLAGGED" if f1 or f3 or f4 else "NOT_FLAGGED_BY_THREE_CHECKS"
    out.append(dict(zip(["case","transformer_kva","task_key","panels","pv_kwp","modules","battery_port_kw","inverter_model_kva","battery_gt_minV_continuous","battery_gt_maxV_continuous","candidate_sku","pv_gt_candidate_nameplate","port_gt_minV_continuous","candidate_screen_status"],(x["case"],x["kva"],x["task_key"],round(n),pv,round(b),p,inv,f1,f2,"SUN-"+format(round(inv,5),"g")+"K-SG01LP1-US" if cap else "NO_INVERTER" if inv==0 else "UNMAPPED",f3,f4,status))))
with Path("archive_candidate_screen_reproduced.csv").open("w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
print(len(out),sum(x["battery_gt_minV_continuous"] for x in out),sum(x["battery_gt_maxV_continuous"] for x in out),sum(x["pv_gt_candidate_nameplate"] is True for x in out),sum(x["port_gt_minV_continuous"] is True for x in out))
