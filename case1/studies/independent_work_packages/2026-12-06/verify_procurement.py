"""Independent procurement arithmetic and ledger consistency audit; no model imports."""
import csv, hashlib, io, json, math, subprocess
from pathlib import Path
BASE = "case1/studies/independent_work_packages/2026-12-06/"
PINS = {"wp2_household_ownership_screen.csv":"4719c3f0f5f38236cd7916a124850094d6873b84181d028b6f93d71ad2830204","wp2_historical_cost_reconciliation.csv":"69416e0270622dfd8062788440cf2300b1443762f682cb8417d58b0d3098be03","wp2_procurement_ceiling_cop.csv":"1642d9e7e2ecf3eb0f5ba84f527ef2dc763a6bbac7852820053efaef50c22ab7","wp2_colombian_market_evidence.csv":"ef68dbfccedce3cbde494421a41826d684c3927284763e877519ae65d181ec87","wp2_installed_cost_scope.csv":"36e5efcb757c356bb29ade49425b8943e36f73b1f67d021d4e170eeaf43cf9d9"}
KEY = ("case_id","households","ownership","cs","estrato","allocation")
def require(ok, label):
    if not ok: raise RuntimeError(label)
def read(name):
    raw = subprocess.check_output(["git","show","HEAD:"+BASE+name])
    require(hashlib.sha256(raw).hexdigest()==PINS[name],"source bytes "+name)
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline="")))
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows),"CSV shape "+name)
    return rows
def index(rows,keys,n):
    d={tuple(r[k] for k in keys):r for r in rows}
    require(len(rows)==len(d)==n,"unique population "+str(keys))
    return d
def run():
    a=index(read("wp2_household_ownership_screen.csv"),KEY,600)
    b=index(read("wp2_historical_cost_reconciliation.csv"),("case_id",),10)
    c=index(read("wp2_procurement_ceiling_cop.csv"),KEY,600)
    m=index(read("wp2_colombian_market_evidence.csv"),("id",),7)
    s=index(read("wp2_installed_cost_scope.csv"),("item",),23)
    require(a.keys()==c.keys(),"scenario parity")
    F=math.fsum(1.06**(-t) for t in range(1,26)); errors={}; n=0
    for k,r in a.items():
        cost=b[k[0],]
        annual=int(r["households"])*float(r["min_house_saving_cop"])
        life=annual*F
        future=(float(cost["total_equipment_npv_usd"])-float(cost["initial_capex_usd"]))*4000
        require(annual>0 and future>=0,"domain")
        vals={"annual_equal_fee_ceiling_cop":annual,"full_lifecycle_ceiling_cop_npv":life,"illustrative_fx_cop_per_usd":4000,"historical_noninitial_cost_cop_npv":future,"conditional_initial_capex_ceiling_cop":life-future}
        for col,v in vals.items():
            w=float(c[k][col]); require(math.isfinite(v) and math.isfinite(w),"finite")
            e=abs(v-w); errors[col]=max(errors.get(col,0.),e); n+=1
            require(e<1e-5,"numeric parity "+col)
    require(all(r["adopted"]=="NO" for r in m.values()),"no price adoption")
    def num(row,k): return float(row[k])
    for key in ("TEC_2026","VL_858_25","AS_15_118"):
        r=m[key,]
        require(abs(num(r,"displayed_ex_tax_or_subtotal")+num(r,"tax_amount_or_implied_difference")-num(r,"displayed_total"))<1e-6,"price arithmetic "+key)
    deltas=[]
    for base,withbat in (("EM_5_0","EM_5_2"),("EM_625_0","EM_625_2")):
        x,y=m[base,],m[withbat,]
        require(x["pv_kwp"]==y["pv_kwp"] and x["inverter_kw_or_model_kva"]==y["inverter_kw_or_model_kva"] and x["boundary"]==y["boundary"]=="REPORTED_INSTALLED","paired price scope")
        delta=num(y,"displayed_total")-num(x,"displayed_total")
        cap=num(y,"battery_nominal_kwh")-num(x,"battery_nominal_kwh")
        require(cap>0 and delta>0,"increment")
        deltas.append({"pair":withbat,"increment_cop":delta,"increment_cop_per_nominal_kwh":delta/cap})
    result={"status":"PASS","scenarios":600,"numeric_comparisons":n,"max_abs_error_cop":max(errors.values()),"column_errors":errors,"scope_items":len(s),"market_records":len(m),"paired_battery_costs":deltas,"table_sha256":PINS,"new_AC":0,"new_LP":0,"limitation":"Commercial source assertions transcribed; audit verifies arithmetic, not supplier quote authenticity or suitability."}
    out=Path("remote-research/wp2-procurement"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_PROCUREMENT_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
