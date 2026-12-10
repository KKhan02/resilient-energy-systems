"""Reproduce the signed zero-command voltage observability screen; no AC or LP."""
import csv, hashlib, io, itertools, subprocess
from pathlib import Path
REF="511cfd7040500ef34d2205cd6450e6f849f90cb3"
PATH="case1/studies/independent_work_packages/2026-12-06/wp4_zero_command_chronological_m2/pipeline_3180840257/ZERO_COMMAND_annual.csv"
SHA="436078fab4e2d2ef7ae4c5b4268a3f28c28a88e49e427cd5e474a340ff4c3b69"
root=Path(__file__).resolve().parents[4]
raw=subprocess.check_output(["git","show",f"{REF}:{PATH}"],cwd=root)
assert len(raw)==4335514 and hashlib.sha256(raw).hexdigest()==SHA
rows=list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
assert len(rows)==8760
night=[r for r in rows if r["night"]=="True"]
assert len(night)==4353
assert sum(float(r["min_v_pu"])<.95 for r in night)==73
sensors=("PCC","H01","H06")
out=io.StringIO(newline="")
writer=csv.writer(out,lineterminator="\n")
writer.writerow(("sensors","detected_uv","missed_uv","false_alarms","missed_uv_with_thermal","missed_below_0951"))
for mask in range(1,8):
    ss=[s for i,s in enumerate(sensors) if mask&(1<<i)]
    counts=[0]*5
    for r in night:
        v=min(float(r["v_"+s]) for s in ss)
        low=float(r["min_v_pu"])<.95
        counts[0]+=low and v<.95
        counts[1]+=low and v>=.95
        counts[2]+=not low and v<.95
        counts[3]+=low and v>=.95 and float(r["max_trafo_pct"])>100
        counts[4]+=float(r["min_v_pu"])<.951 and v>=.951
    writer.writerow(("+".join(ss),*counts))
expected=Path(__file__).with_name("SENSOR_LOSS_SCREEN.csv").read_text(encoding="ascii")
assert out.getvalue()==expected
print("SENSOR_LOSS_SCREEN_PASS | 4353 night rows | 7 subsets | zero new AC/LP")
