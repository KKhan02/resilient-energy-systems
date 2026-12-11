"""Retrospective alarm screen, no new dispatch or AC. Run from repository root."""
import csv, sys
from pathlib import Path
base=Path("case1/studies/independent_work_packages/2026-12-06")
out=[]
for factor in ("M1","M2","M3"):
    pipeline="3181186461" if factor=="M2" else "3185632574"
    folder=base/f"wp4_combined_local_bias_{factor.lower()}"/f"pipeline_{pipeline}"
    for mask in ("FULL","H01_LOST"):
        with (folder/f"{mask}_ZERO_annual.csv").open(newline="") as src:
            states=[r for r in csv.DictReader(src) if r["night"]=="True"]
        assert len(states)==4353
        for bias in (-.001,0.,.001):
            for threshold in (.95,.951):
                tp=fp=fn=tn=thermalMiss=0
                for r in states:
                    actual=float(r["pre_local_physical_min_v_pu"])<.95
                    alarm=float(r["pre_local_observed_min_v_pu"])+bias<threshold
                    tp+=actual and alarm
                    fp+=not actual and alarm
                    fn+=actual and not alarm
                    tn+=not actual and not alarm
                    thermalMiss+=not alarm and (float(r["pre_local_trafo_pct"])>100 or float(r["pre_local_line_pct"])>100)
                out.append(dict(factor=factor,mask=mask,bias=bias,threshold=threshold,tp=tp,fp=fp,fn=fn,tn=tn,thermalMiss=thermalMiss))
assert len(out)==36
writer=csv.DictWriter(sys.stdout,fieldnames=list(out[0]))
writer.writeheader()
writer.writerows(out)
