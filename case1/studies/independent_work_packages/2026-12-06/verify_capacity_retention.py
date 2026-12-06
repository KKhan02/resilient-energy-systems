"""Independent fixed-dispatch retention and SOC exposure audit; no solves."""
import csv, datetime as dt, hashlib, io, json, math, subprocess
from pathlib import Path
BASE = "case1/studies/independent_work_packages/2026-12-06/"
MAIN = "91765f5ce6952dde81c66017cdaccd511acac92d"
PREFIX = "Research Data/Francisco/Reference_Release_v2/data/"
PINS = {"wp2_soc_exposure.csv":"4bd1ed0e181a55647813be88a3d9fd46715d35f4643c74a19066e261902ffe66","wp2_fixed_dispatch_retention.csv":"4c0b7ea7330442b5aedcdacf04ec80d2b80da8f1045645a2c66a261d98c791a5"}
def require(ok, label):
    if not ok: raise RuntimeError(label)
def read(ref,path,digest):
    raw=subprocess.check_output(["git","show",ref+":"+path])
    require(hashlib.sha256(raw).hexdigest()==digest,"source bytes "+path)
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline="")))
    require(all(None not in row and all(v is not None for v in row.values()) for row in rows),"CSV shape")
    return rows
def index(rows,keys,n):
    d={tuple(r[k] for k in keys):r for r in rows}
    require(len(rows)==len(d)==n,"unique population")
    return d
def run():
    cat=index(read(MAIN,PREFIX+"reference_case_catalog.csv","7d742718edca4bbc88735ff474e38785a10918dc571d50401f0e76bd6c9eb4ec"),("case_id",),10)
    a=index(read("HEAD",BASE+"wp2_soc_exposure.csv",PINS["wp2_soc_exposure.csv"]),("case_id",),10)
    b=index(read("HEAD",BASE+"wp2_fixed_dispatch_retention.csv",PINS["wp2_fixed_dispatch_retention.csv"]),("case_id","retention"),50)
    require(a.keys()==cat.keys(),"case population")
    errors={}; comparisons=0; hours=0; residual=0.; totals={}; passes=0
    def compare(row,vals):
        nonlocal comparisons
        for k,v in vals.items():
            w=float(row[k]); require(math.isfinite(v) and math.isfinite(w),"finite "+k)
            err=abs(v-w); errors[k]=max(errors.get(k,0.),err); comparisons+=1
            require(err<1e-8,"numeric parity "+k)
    for (cid,),r in a.items():
        cr=cat[cid,]; n=int(cr["battery_modules"]); C=5.12*n
        hourly=read(MAIN,PREFIX+"reference_cases/"+cid+"/energy_hourly_2025.csv",cr["energy_source_sha256"])
        require(len(hourly)==8760,"hour population")
        hours+=len(hourly)
        eta=math.sqrt(.95); prev=float(hourly[-1]["battery_soc_usable_kwh"]); values=[]
        for j,h in enumerate(hourly):
            require(h["timestamp_lst"]==(dt.datetime(2025,1,1)+dt.timedelta(hours=j)).isoformat(sep=" "),"chronology")
            e=float(h["battery_soc_usable_kwh"]); c=float(h["battery_charge_dc_kw"]); d=float(h["battery_discharge_dc_kw"])
            require(all(map(math.isfinite,(e,c,d))) and c>=-1e-8 and d>=-1e-8,"domain")
            err=abs(e-prev-eta*c+d/eta); residual=max(residual,err)
            require(err<1e-8,"cyclic balance")
            values.append((e+.795*n)/C); prev=e
        lo=min(values); hi=max(values); span=(hi-lo)*C
        require(lo>=.2-1e-8 and hi<=1+1e-8,"SOC limits")
        bins=[0]*4
        for x in values: bins[min(3,max(0,math.floor((x-.2+1e-10)/.2)))]+=1
        compare(r,{"modules":n,"hours":len(values),"mean_soc_fraction":math.fsum(values)/len(values),"min_soc_fraction":lo,"max_soc_fraction":hi,"hours_at_floor":sum(x<=.2+1e-8 for x in values),"hours_at_ceiling":sum(x>=1-1e-8 for x in values),"hours_20_to_lt40":bins[0],"hours_40_to_lt60":bins[1],"hours_60_to_lt80":bins[2],"hours_80_to100":bins[3],"minimum_exact_schedule_retention":span/(.8*C)})
        for label in ("1","0.95","0.9","0.8","0.7"):
            R=float(label); avail=.8*R*C
            upper=sum(x>R+1e-8 for x in values); lower=sum(x<.2*R-1e-8 for x in values)
            # Independent offset interval test on absolute physical energy.
            shift_low=.2*R*C-lo*C; shift_high=R*C-hi*C
            feasible=shift_low<=shift_high+1e-8
            required=math.ceil(span/(.8*R*5.12)-1e-8)
            row=b[cid,label]
            require(row["exact_schedule_feasible_with_offset"]==str(feasible).lower(),"offset feasibility")
            require(feasible==(R==1.),"full-span finding")
            compare(row,{"modules":n,"retention":R,"available_usable_kwh":avail,"required_schedule_span_kwh":span,"usable_span_shortfall_kwh":max(0.,span-avail),"unshifted_upper_exceedance_hours":upper,"unshifted_lower_exceedance_hours":lower,"minimum_total_modules_energy_only":required,"additional_modules_energy_only":required-n})
            totals[label]=totals.get(label,0)+upper
            passes+=feasible
    require(hours==87600 and passes==10,"aggregate population")
    result={"status":"PASS","cases":10,"hourly_rows":hours,"retention_rows":50,"numeric_comparisons":comparisons,"max_delta":max(errors.values()),"max_store_residual_kwh":residual,"exact_schedule_passes":passes,"unshifted_upper_counts":totals,"table_sha256":PINS,"new_AC":0,"new_LP":0}
    out=Path("remote-research/wp2-capacity-retention"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_CAPACITY_RETENTION_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
