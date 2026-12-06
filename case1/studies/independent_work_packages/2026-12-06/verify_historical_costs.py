"""Independent historical component-cost and dated cash-flow audit; no model imports."""
import csv, hashlib, io, json, math, subprocess
from pathlib import Path
BASE = "case1/studies/independent_work_packages/2026-12-06/"
CAT = "Research Data/Francisco/Reference_Release_v2/data/reference_case_catalog.csv"
PINS = {"wp2_historical_component_costs.csv":"9f527668caa0cbfbf780f4d59ec4c26bb0d3479fa5fe92dd920a7bfade6bb01a","wp2_historical_cashflows.csv":"4debe9fd75795492aaddd3d41b5bafb731ba3ee71d24a016bcc5047d441e91e6","wp2_historical_cost_reconciliation.csv":"69416e0270622dfd8062788440cf2300b1443762f682cb8417d58b0d3098be03"}
def require(ok, label):
    if not ok: raise RuntimeError(label)
def blob(ref, path, digest):
    b = subprocess.check_output(["git","show",ref+":"+path])
    require(hashlib.sha256(b).hexdigest()==digest,"source bytes "+path)
    return b
def read(b):
    r=list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
    require(all(None not in x and all(v is not None for v in x.values()) for x in r),"CSV shape")
    return r
def index(rows,keys,n):
    d={tuple(r[k] for k in keys):r for r in rows}
    require(len(rows)==len(d)==n,"unique population "+str(keys))
    return d
def run():
    cat=read(blob("91765f5ce6952dde81c66017cdaccd511acac92d",CAT,"7d742718edca4bbc88735ff474e38785a10918dc571d50401f0e76bd6c9eb4ec"))
    blob("HEAD","case1/studies/pypsa_joint_optimization_v1/model.py","4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab")
    blob("HEAD","case1/wp1_v3/model.py","c978f01b6844818aedd652021a3392ba351035a6d5188638f716dd74d1ca85ea")
    blob("HEAD","case1/data/SimulacionTampico1k(1).xml","9256d2afead9ac66a363f12b5f618a3bef6a3b422940dabb03dba138af7fa62a")
    blob("HEAD","case1/data/Proposal - Hackaton Medellin(1).pdf","3621538121ebb470b3735f088c36b2ec5b54103b0227761e82c49a3bc48d750a")
    tables={f:read(blob("HEAD",BASE+f,h)) for f,h in PINS.items()}
    co=index(tables["wp2_historical_component_costs.csv"],("case_id","component"),30)
    cf=index(tables["wp2_historical_cashflows.csv"],("case_id","year"),260)
    su=index(tables["wp2_historical_cost_reconciliation.csv"],("case_id",),10)
    require(len(cat)==len({r["case_id"] for r in cat})==10,"catalog")
    F=math.fsum(1.06**(-t) for t in range(1,26)); scale=11974.79/11956
    errors={}; count=0; max_cap=0.; max_annual=0.
    def compare(r,vals):
        nonlocal count
        for k,v in vals.items():
            w=float(r[k]); require(math.isfinite(v) and math.isfinite(w),"finite")
            e=abs(v-w); errors[k]=max(errors.get(k,0.),e); count+=1
            require(e<1e-8,"parity "+k)
    for r in cat:
        cid=r["case_id"]
        components=[("PV",float(r["pv_panels"]),3856/12,25,"panel"),("BATTERY",float(r["battery_modules"]),4770/4,20,"module"),("INVERTER",float(r["inverter_kva"]),3330/5,15,"kVA_model")]
        cap=0.; om=0.; reps={}; npvs=[]
        for name,q,unitcost,life,unit in components:
            initial=q*unitcost*scale; op=.02*initial
            rep=initial/1.06**life if life<25 else 0.
            n=initial+rep+op*F
            row=co[cid,name]
            require(row["unit"]==unit and row["replacement_year"]==(str(life) if life<25 else ""),"component label")
            compare(row,{"quantity":q,"initial_capex_usd":initial,"replacement_npv_usd":rep,"annual_om_usd":op,"om_npv_usd":op*F,"total_npv_usd":n,"annual_equivalent_usd":n/F})
            cap+=initial; om+=op; npvs.append(n)
            if life<25: reps[life]=initial
        discounted=[]
        for year in range(26):
            c=cap if year==0 else 0.; b=reps[20] if year==20 else 0.; i=reps[15] if year==15 else 0.; o=om if year>0 else 0.
            total=math.fsum([c,b,i,o]); disc=total*1.06**(-year); discounted.append(disc)
            compare(cf[cid,str(year)],{"initial_capex_usd":c,"battery_replacement_usd":b,"inverter_replacement_usd":i,"om_usd":o,"total_usd":total,"discounted_usd":disc})
        npv=math.fsum(discounted); annual=npv/F
        require(abs(npv-math.fsum(npvs))<1e-8,"component / dated NPV closure")
        dc=cap-float(r["model_capex_usd_ex_vat"]); da=annual-float(r["annual_model_equipment_usd"])
        max_cap=max(max_cap,abs(dc)); max_annual=max(max_annual,abs(da))
        require(abs(dc)<1e-8 and abs(da)<1e-8,"historical model closure")
        compare(su[cid,],{"initial_capex_usd":cap,"battery_replacement_npv_usd":reps[20]/1.06**20,"inverter_replacement_npv_usd":reps[15]/1.06**15,"annual_om_usd":om,"om_npv_usd":om*F,"total_equipment_npv_usd":npv,"annual_equipment_usd":annual,"capex_delta_usd":dc,"annual_delta_usd":da})
    result={"status":"PASS","cases":10,"component_rows":30,"dated_cashflows":260,"summary_rows":10,"numeric_comparisons":count,"max_delta":max(errors.values()),"max_capex_catalog_delta":max_cap,"max_annual_catalog_delta":max_annual,"table_sha256":PINS,"new_AC":0,"new_LP":0}
    out=Path("remote-research/wp2-historical-cost"); out.mkdir(parents=True,exist_ok=True)
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
    print("WP2_HISTORICAL_COST_RECEIPT "+json.dumps(result,sort_keys=True))
if __name__=="__main__": run()
