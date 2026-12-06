"""Independent fixed-dispatch battery lifecycle audit; no model imports or solves."""
import csv, datetime as dt, hashlib, io, json, math, subprocess
from pathlib import Path
BASE = "case1/studies/independent_work_packages/2026-12-06/"
MAIN = "91765f5ce6952dde81c66017cdaccd511acac92d"
PREFIX = "Research Data/Francisco/Reference_Release_v2/data/"
PINS = {"wp2_battery_throughput_lifecycle.csv":"2370242144e40d31592da206ec7e96f8102deedfa8f59b816c747c769c4f1ea3","wp2_battery_replacement_sensitivity.csv":"c329e5a9de93e0ff1d74fbd6d56afb36f6eda9e72dcbed785a44d6687b044e16"}
def require(ok, label):
    if not ok: raise RuntimeError(label)
def read(ref,path,digest):
    raw=subprocess.check_output(["git","show",ref+":"+path])
    require(hashlib.sha256(raw).hexdigest()==digest,"source bytes "+path)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline="")))
def index(rows,keys,n):
    d={tuple(r[k] for k in keys):r for r in rows}
    require(len(rows)==len(d)==n,"unique population "+str(keys))
    return d
def run():
    cat=index(read(MAIN,PREFIX+"reference_case_catalog.csv","7d742718edca4bbc88735ff474e38785a10918dc571d50401f0e76bd6c9eb4ec"),("case_id",),10)
    tables={f:read("HEAD",BASE+f,h) for f,h in PINS.items()}
    a=index(tables["wp2_battery_throughput_lifecycle.csv"],("case_id",),10)
    b=index(tables["wp2_battery_replacement_sensitivity.csv"],("case_id","interval_years"),30)
    require(a.keys()==cat.keys(),"case population")
    eta=math.sqrt(.95); F=math.fsum(1.06**(-t) for t in range(1,26)); scale=11974.79/11956
    errors={}; count=0; residual=0.; hours=0; shorter=0
    def compare(r,vals):
        nonlocal count
        for k,v in vals.items():
            w=float(r[k]); require(math.isfinite(v) and math.isfinite(w),"finite "+k)
            e=abs(v-w); errors[k]=max(errors.get(k,0.),e); count+=1
            require(e<1e-7,"numeric parity "+k)
    for (cid,),r in a.items():
        cr=cat[cid,]; n=int(cr["battery_modules"])
        require(r["export_blob_sha256"]==cr["energy_source_sha256"],"export/source hash")
        hourly=read(MAIN,PREFIX+"reference_cases/"+cid+"/energy_hourly_2025.csv",cr["energy_source_sha256"])
        require(len(hourly)==8760,"hour population")
        hours+=len(hourly)
        q=[]; d=[]; states=[]
        prev=float(hourly[-1]["battery_soc_usable_kwh"])
        for j,h in enumerate(hourly):
            stamp=dt.datetime(2025,1,1)+dt.timedelta(hours=j)
            require(h["timestamp_lst"]==stamp.isoformat(sep=" "),"chronology")
            c=float(h["battery_charge_dc_kw"]); v=float(h["battery_discharge_dc_kw"]); s=float(h["battery_soc_usable_kwh"])
            require(all(map(math.isfinite,(c,v,s))) and c>=-1e-8 and v>=-1e-8,"hour domain")
            require(n*.229-1e-8<=s<=n*4.325+1e-8,"physical SOC coordinate")
            err=abs(s-prev-eta*c+v/eta); residual=max(residual,err)
            require(err<1e-8,"cyclic Store balance")
            q.append(c); d.append(v); states.append(s); prev=s
        qsum=math.fsum(q); dsum=math.fsum(d)
        ext=(qsum+dsum)/2; internal=(eta*qsum+dsum/eta)/2
        cyc=internal/(n*4.096); life=min(20.,n*23660/ext); cap=n*4770/4*scale
        old=cap*1.06**(-20)
        def replacement(l):
            years=[j*l for j in range(1,math.ceil(25/l)+1) if j*l<25-1e-9]
            return math.fsum(cap*1.06**(-y) for y in years),len(years)
        val,k=replacement(life)
        shorter+=life<20.
        compare(r,{"modules":n,"charge_input_kwh":qsum,"discharge_output_kwh":dsum,"legacy_port_throughput_kwh":ext,"store_throughput_kwh":internal,"usable_window_equivalent_cycles":cyc,"nominal_equivalent_cycles":internal/(n*5.12),"store_min_kwh":min(states),"store_max_kwh":max(states),"legacy_life_years":life,"cycle_test_arithmetic_years":6000/cyc,"legacy_replacement_npv_usd":val,"fixed20_replacement_npv_usd":old,"annual_cost_delta_usd":(val-old)/F,"replacement_count":k})
        for l in (10,15,20):
            val,k=replacement(l)
            compare(b[cid,str(l)],{"replacement_count":k,"replacement_npv_usd":val,"annual_increment_vs_fixed20_usd":(val-old)/F})
    require(hours==87600 and shorter==1,"aggregate result")
    result={"status":"PASS","cases":10,"hourly_rows":hours,"interval_rows":30,"numeric_comparisons":count,"max_delta":max(errors.values()),"max_store_residual_kwh":residual,"shorter_than_20_years":shorter,"table_sha256":PINS,"new_AC":0,"new_LP":0}
    out=Path("remote-research/wp2-battery-lifecycle"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_BATTERY_LIFECYCLE_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
