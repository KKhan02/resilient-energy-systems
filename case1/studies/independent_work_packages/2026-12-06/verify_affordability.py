"""Independent affordability and lifecycle boundary audit, no AC/LP."""
import csv, hashlib, io, json, math, subprocess
from collections import Counter
from pathlib import Path
BASE = "case1/studies/independent_work_packages/2026-12-06/"
PINS = {"wp2_household_ownership_screen.csv":"4719c3f0f5f38236cd7916a124850094d6873b84181d028b6f93d71ad2830204","wp2_affordability_boundaries.csv":"3e045a669202a81166a92a41a8a614b8880f931b398c2a73f11504a48fee13ad"}
KEY = ("case_id","households","ownership","cs","estrato","allocation")
X = 4000.0
F = math.fsum(1.06**(-t) for t in range(1,26))
def require(ok, label):
    if not ok: raise RuntimeError(label)
def read(name, pin=None):
    raw = subprocess.check_output(["git","show","HEAD:"+BASE+name])
    digest = hashlib.sha256(raw).hexdigest()
    if pin: require(digest == pin, "source hash "+name)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    result = {tuple(r[k] for k in KEY):r for r in rows}
    require(len(rows)==len(result)==600, "unique population "+name)
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows),"malformed CSV")
    return result,digest
def run():
    a,_=read("wp2_household_ownership_screen.csv",PINS["wp2_household_ownership_screen.csv"])
    b,_=read("wp2_affordability_boundaries.csv",PINS["wp2_affordability_boundaries.csv"])
    c,sha_c=read("wp2_lifecycle_headroom_fx4000.csv")
    require(a.keys()==b.keys()==c.keys(),"matched keys")
    require(len({k[0] for k in a})==10,"case count")
    expected={(o,cs,e,al) for o in ("EPM","SHARED","CUSTOMER") for cs in ("130","173") for e in ("E1","E2","E3","E4","E5_E6") for al in ("equal_import","demand_share")}
    for cid in {k[0] for k in a}:
        require({k[2:] for k in a if k[0]==cid}==expected,"factorial "+cid)
    errors={}; counts=Counter(); passed=Counter()
    def compare(row, vals):
        for k,v in vals.items():
            w=float(row[k]); require(math.isfinite(v) and math.isfinite(w),"finite "+k)
            errors[k]=max(errors.get(k,0.),abs(v-w))
            require(math.isclose(v,w,rel_tol=0,abs_tol=1e-8),"parity "+k)
    for k,r in a.items():
        n=int(r["households"]); s=float(r["saving_cop_year"]); l=float(r["min_house_saving_cop"]); A=float(r["annual_model_equipment_usd"])
        require(n>0 and s>0 and 0<=l<=s/n+1e-8 and A>0,"domain")
        compare(b[k],{"collective_break_even_fx":s/A,"equal_fee_break_even_fx":n*l/A,"max_equal_monthly_fee_cop":l/12,"threshold_reduction_pct":100*(s-n*l)/s,"annual_equipment_usd":A,"min_annual_saving_cop":l})
        annual=n*l/X-A
        compare(c[k],{"illustrative_fx_cop_per_usd":X,"annual_community_headroom_usd":s/X-A,"annual_equal_fee_headroom_usd":annual,"pv_equal_fee_headroom_usd":annual*F,"minimum_equipment_support_fraction":max(0.,-annual/A)})
        counts[k[4]]+=1
        if annual>=0: passed[k[4]]+=1
    require(all(v==120 for v in counts.values()),"category count")
    result={"status":"PASS","records":len(a),"source_hashes":PINS,"headroom_sha256":sha_c,"max_abs_error":errors,"equal_fee_pass_at_illustrative_fx":{e:passed[e] for e in counts},"annuity_factor":F,"new_AC":0,"new_LP":0}
    out=Path("remote-research/wp2-affordability"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_AFFORDABILITY_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
