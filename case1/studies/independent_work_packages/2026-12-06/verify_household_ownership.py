"""Independent replay of 600 fixed monthly household billing scenarios; no AC/LP."""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

SOURCE = "91765f5ce6952dde81c66017cdaccd511acac92d"
PREFIX = "Research Data/Francisco/Reference_Release_v2/data/"
OUTPUT = "case1/studies/independent_work_packages/2026-12-06/wp2_household_ownership_screen.csv"
PINS = {
    "household_demand_2025.csv":"7b589c6531014b83a825417a751fe7d81ba668303345f0e52d4899732e95da1a",
    "monthly_reference_energy.csv":"cc94c231a1dbded5a3bc744664cbecad85bda495d94b58f88c6d3ebd288524cf",
    "reference_case_catalog.csv":"7d742718edca4bbc88735ff474e38785a10918dc571d50401f0e76bd6c9eb4ec",
}
EXPECTED_SHA = "4719c3f0f5f38236cd7916a124850094d6873b84181d028b6f93d71ad2830204"
def require(ok, label):
    if not ok: raise RuntimeError(label)
def blob(ref, path):
    return subprocess.check_output(["git","show",ref+":"+path])
def sha(b): return hashlib.sha256(b).hexdigest()
def rows(b): return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
def run():
    data = {}
    for name,digest in PINS.items():
        b=blob(SOURCE,PREFIX+name)
        require(sha(b)==digest,"Source hash "+name)
        data[name]=rows(b)
    expected=blob("HEAD",OUTPUT)
    require(sha(expected)==EXPECTED_SHA,"Expected table hash")
    refrows=rows(expected)
    demand=data["household_demand_2025.csv"]
    monthly=data["monthly_reference_energy.csv"]
    cat=data["reference_case_catalog.csv"]
    require(len(demand)==8760 and len(monthly)==120 and len(cat)==10 and len(refrows)==600,"Population")
    ids=tuple(f"H{i:02}" for i in range(1,36))
    sums=defaultdict(list)
    for i,r in enumerate(demand):
        stamp=dt.datetime(2025,1,1)+dt.timedelta(hours=i)
        require(r["timestamp_lst"]==stamp.isoformat(sep=" "),"Hourly chronology")
        require(set(r)==set(ids)|{"timestamp_lst"},"Demand fields")
        for h in ids:
            v=float(r[h]); require(math.isfinite(v) and v>=0,"Demand value")
            sums[(stamp.strftime("%Y-%m"),h)].append(v)
    agg={k:math.fsum(v) for k,v in sums.items()}
    for h in ids:
        require(abs(math.fsum(v for (m,k),v in agg.items() if k==h)-1898)<1e-8,"Annual demand")
    rates = {
        "EPM":((454.2,1062.8),(567.75,1062.8),(903.38,1062.8),(1062.8,1062.8),(1275.36,1275.36)),
        "SHARED":((440.63,1031.04),(550.79,1031.04),(876.38,1031.04),(1031.04,1031.04),(1237.24,1237.24)),
        "CUSTOMER":((427.06,999.28),(533.82,999.28),(849.39,999.28),(999.28,999.28),(1199.13,1199.13)),
    }
    categories=("E1","E2","E3","E4","E5_E6")
    by_case={r["case_id"]:r for r in cat}
    require(len(by_case)==10,"Unique cases")
    seen=set(); max_delta=0.; demand_delta=0.; alloc_delta=0.
    for r in refrows:
        key=tuple(r[k] for k in ("case_id","ownership","cs","estrato","allocation"))
        require(key not in seen,"Duplicate case"); seen.add(key)
        cid,owner,cs,catlabel,allocation=key
        require(int(cs) in (130,173) and allocation in ("equal_import","demand_share"),"Scenario labels")
        c=by_case[cid]; houses=c["house_ids"].split(";"); n=len(houses)
        require(n==int(c["households"])==int(r["households"]) and len(set(houses))==n,"Membership")
        months=[m for m in monthly if m["case_id"]==cid]
        require(len(months)==12 and len({m["month"] for m in months})==12,"Months")
        require(abs(math.fsum(float(m["grid_import_kwh"]) for m in months)-float(c["annual_import_kwh"]))<1e-5,"Annual imports")
        low,high=rates[owner][categories.index(catlabel)]
        def bill(kwh): return low*min(kwh,int(cs))+high*max(0,kwh-int(cs))
        prior=defaultdict(list); after=defaultdict(list); over=0
        for m in months:
            hh=[agg[m["month"],h] for h in houses]
            total=math.fsum(hh); imports=float(m["grid_import_kwh"])
            demand_delta=max(demand_delta,abs(total-float(m["demand_kwh"])))
            require(abs(total-float(m["demand_kwh"]))<1e-5 and 0<=imports<=total+1e-8,"Monthly reconciliation")
            ii=[imports/n if allocation=="equal_import" else imports*d/total for d in hh]
            alloc_delta=max(alloc_delta,abs(math.fsum(ii)-imports))
            require(abs(math.fsum(ii)-imports)<1e-8,"Allocation conservation")
            over+=sum(i>d+1e-8 for d,i in zip(hh,ii))
            for h,d,i in zip(houses,hh,ii):
                prior[h].append(bill(d)); after[h].append(bill(i))
        a=[math.fsum(prior[h]) for h in houses]; b=[math.fsum(after[h]) for h in houses]
        aa=math.fsum(a); bb=math.fsum(b); savings=aa-bb; hh_saving=[x-y for x,y in zip(a,b)]
        equip=float(c["annual_model_equipment_usd"])
        vals={"baseline_cop_year":aa,"der_cop_year":bb,"saving_cop_year":savings,"min_house_saving_cop":min(hh_saving),"max_house_saving_cop":max(hh_saving),"annual_model_equipment_usd":equip,"break_even_fx_cop_per_usd":savings/equip,"over_demand_house_months":over}
        for k,v in vals.items():
            error=abs(v-float(r[k])); max_delta=max(max_delta,error)
            require(math.isclose(v,float(r[k]),rel_tol=0,abs_tol=1e-6),"Numerical parity "+str(key)+" "+k)
    require(len(seen)==600,"Scenario population")
    result={"status":"PASS","records":len(seen),"source_hashes":PINS,"expected_sha256":EXPECTED_SHA,"max_numeric_delta":max_delta,"max_monthly_demand_delta":demand_delta,"max_allocation_delta":alloc_delta,"new_AC":0,"new_LP":0}
    out=Path("remote-research/wp2-household-ownership"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_HOUSEHOLD_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
