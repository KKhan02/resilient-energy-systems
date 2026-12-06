"""Independently reproduce six WP result tables from immutable Git blobs. No AC/LP.
Run from repository with pinned source commits available (see source_manifest.json).
The output receipt is fresh; original tables are never overwritten.
"""
import csv, datetime as dt, hashlib, io, json, math, subprocess
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
PREFIX=HERE.relative_to(ROOT).as_posix()+"/"
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def blob(ref,path):
    return subprocess.check_output(["git","show",ref+":"+path],cwd=ROOT)
def sha(b):return hashlib.sha256(b).hexdigest()
def rows(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
def eq(a,b,tol=1e-7):return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=tol)
def run():
    manifest=json.loads(blob("HEAD",PREFIX+"source_manifest.json"))
    sources={}
    for n,p in manifest["source_pins"].items():
        b=blob(p["ref"],p["path"])
        require(sha(b)==p["sha"],"Source SHA "+n)
        sources[n]=b
    actual={}
    rr=[line.split("|")[1:-1] for line in sources["reserve"].decode("utf-8-sig").splitlines() if line.startswith(("| R20 |","| R40 |","| R60 |"))]
    rr=[[v.strip() for v in x] for x in rr]
    require([x[0] for x in rr]==["R20","R40","R60"],"Reserve labels")
    r=[]
    for i,j in [(0,1),(0,2),(1,2)]:
        a,b=rr[i],rr[j];en=float(a[1])-float(b[1]);cost=float(b[7])-float(a[7])
        r.append(dict(zip(("from","to","mean_conditional_ens_avoided_kwh_event","additional_annual_cost_usd","break_even_event_frequency_times_voll","additional_annual_failed_hours"),(a[0],b[0],en,cost,cost/en,int(b[3])-int(a[3])))))
    actual["wp1_reserve_tradeoffs.csv"]=r
    m,c=rows(sources["monthly"]),rows(sources["catalog"])
    require(len(m)==120 and len(c)==10,"Billing scope")
    rates=[("E1",454.2,1062.8),("E2",567.75,1062.8),("E3",903.38,1062.8),("E4",1062.8,1062.8)]
    bills=[]
    for u in c:
        n=int(u["households"]);v=[x for x in m if x["case_id"]==u["case_id"]]
        require(len(v)==12 and len({x["month"] for x in v})==12,"Months")
        require(eq(math.fsum(float(x["demand_kwh"]) for x in v),u["annual_demand_kwh"],1e-5) and eq(math.fsum(float(x["grid_import_kwh"]) for x in v),u["annual_import_kwh"],1e-5),"Annual totals")
        for cs in (130,173):
            for lab,low,high in rates:
                def bill(x):return min(x,cs)*low+max(0,x-cs)*high
                base=math.fsum(bill(float(x["demand_kwh"])/n) for x in v);der=math.fsum(bill(float(x["grid_import_kwh"])/n) for x in v)
                bills.append(dict(case_id=u["case_id"],households=n,threshold_kwh_per_month=cs,estrato=lab,rate_low_cop=low,rate_high_cop=high,baseline_cop_per_house_year=base,der_cop_per_house_year=der,savings_cop_per_house_year=base-der))
    actual["wp2_tariff_sensitivity.csv"]=bills
    cs=[next(x for x in c if x["case_id"]==k) for k in ("A1_94022_min_cost_to_A0","94022_B6","94022_B7")]
    bb=[]
    for a,b in zip(cs,cs[1:]):
        saved=float(a["annual_import_kwh"])-float(b["annual_import_kwh"]);extra=float(b["annual_model_equipment_usd"])-float(a["annual_model_equipment_usd"])
        bb.append(dict(zip(("from","to","avoided_import_kwh_year","extra_equipment_usd_year","break_even_usd_per_kwh"),(a["case_id"],b["case_id"],saved,extra,extra/saved))))
    actual["wp2_marginal_battery.csv"]=bb
    names=["PVGIS_U1_PV_kW/kWp","NASA_PV_calc_kW/kWp","NSRDB_PV_calc_kW/kWp"]
    d=defaultdict(list);count=0
    for x in csv.DictReader(io.StringIO(sources["resource"].decode("utf-8-sig"),newline="")):
        count+=1
        t=dt.datetime.fromisoformat(x["time_local_start (UTC-5)"])
        utc=dt.datetime.fromisoformat(x["time_utc_start"])
        require(utc-t==dt.timedelta(hours=5),"Local UTC relation")
        if 2014<=t.year<=2022:
            vv=[float(x[n]) for n in names]
            require(all(math.isfinite(v) and v>=0 for v in vv),"PV values")
            d[t.date()].append((t.hour,vv))
    require(count==87648 and len(d)==3287,"Resource coverage")
    dates=sorted(d);require(dates[0]==dt.date(2014,1,1) and dates[-1]==dt.date(2022,12,31),"Calendar boundaries")
    require(all((b-a).days==1 for a,b in zip(dates,dates[1:])),"Calendar continuity")
    require(all(sorted(h for h,_ in d[k])==list(range(24)) for k in dates),"24 unique hours/day")
    vals=[[math.fsum(v[j] for _,v in d[k]) for j in range(3)] for k in dates]
    annual=[]
    for j,n in enumerate(names):
        for y in range(2014,2023):
            annual.append(dict(source=n,year=y,yield_kwh_per_kwp=math.fsum(v[j] for k,v in zip(dates,vals) if k.year==y)))
    actual["wp3_annual_yield.csv"]=annual
    roll=[]
    for w in (1,3,7,14):
        wins=[(dates[i],dates[i+w-1],[math.fsum(v[j] for v in vals[i:i+w])/w for j in range(3)]) for i in range(len(dates)-w+1)]
        for j,n in enumerate(names):
            sort=sorted(wins,key=lambda x:x[2][j]);a,b,v=sort[0];nn=len(sort)
            roll.append(dict(source=n,window_days=w,windows=nn,start=a.isoformat(),end=b.isoformat(),minimum_kwh_per_kwp_day=v[j],p05_order_statistic=sort[int(.05*(nn-1))][2][j],median_order_statistic=sort[int(.5*(nn-1))][2][j],pvgis_same_window=v[0],nasa_same_window=v[1],nsrdb_same_window=v[2]))
    actual["wp3_rolling_yield.csv"]=roll
    e=rows(sources["energy"]);clock=[(dt.datetime(2025,1,1)+dt.timedelta(hours=i)).isoformat(sep=" ") for i in range(8760)]
    require([x["timestamp_lst"] for x in e]==clock,"C1 calendar")
    sc=[]
    for key,limit in (("pv_dc_generated_kw",10.4),("pv_dc_available_kw",10.4),("battery_charge_dc_kw",8.512),("battery_discharge_dc_kw",8.512),("inverter_ac_kw",8)):
        vs=[float(x[key]) for x in e];require(all(math.isfinite(v) and v>=-1e-9 for v in vs),"C1 finite nonnegative")
        mx=max(vs);sc.append(dict(field=key,illustrative_limit_kw=limit,max_kw=mx,max_timestamp=e[vs.index(mx)]["timestamp_lst"],above_limit_hours=sum(v>limit+1e-9 for v in vs),excess_kwh=math.fsum(max(0,v-limit) for v in vs)))
    actual["wp4_c1_device_envelope.csv"]=sc
    table_hashes={};counts={};max_delta=0.
    for name,data in actual.items():
        b=blob("HEAD",PREFIX+name);expected=rows(b);require(len(expected)==len(data),"Row count "+name)
        for a,b0 in zip(data,expected):
            require(set(a)==set(b0),"Fields "+name)
            for k,v in a.items():
                if isinstance(v,str):require(v==b0[k],"Text parity "+name+" "+k)
                else:
                    require(eq(v,b0[k]),"Numerical parity "+name+" "+k)
                    max_delta=max(max_delta,abs(float(v)-float(b0[k])))
        table_hashes[PREFIX+name]=sha(b);counts[name]=len(data)
    receipt=dict(status="INDEPENDENT_WP_REPRODUCTION_PASS",new_AC=0,new_LP=0,source_sha256={k:p["sha"] for k,p in manifest["source_pins"].items()},table_sha256=table_hashes,rows=counts,max_absolute_numeric_delta=max_delta,script_sha256=sha(Path(__file__).read_bytes()))
    dest=ROOT/"remote-research"/"c1-layout"/"wp_reproduction_receipt.json"
    with dest.open("x",encoding="utf-8") as f:json.dump(receipt,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print("WP_REPRODUCTION_PASS "+json.dumps(receipt),flush=True)
if __name__=="__main__":run()
