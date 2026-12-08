"""Read-only reproduction of WP4.5a. No AC/LP. Run from repository root."""
import csv, hashlib, io, json, math
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]
BASE = Path(__file__).resolve().parent
PINS = json.loads((BASE.parent / "wp4_controller_implementation_2026-12-08/source_manifest.json").read_text())["files"]
DIRS = {"M1":"retention_network_causal_m1/pipeline_3169926652","M2":"retention_network_causal/pipeline_3169666911","M3":"retention_network_causal_m3/pipeline_3169926652"}
PREFIX = "case1/studies/independent_work_packages/2026-12-06/"
def require(ok, msg):
    if not ok: raise RuntimeError(msg)
def read_pinned(rel):
    b = (ROOT / rel).read_bytes()
    pin = PINS[rel]
    require(len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"], rel+" source bytes")
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline="")))
def f(row,key):
    v=float(row[key]); require(math.isfinite(v),key); return v
def trio(values):
    v=sorted(values)
    return [v[0],v[(len(v)-1)//2],v[-1]]
def main():
    expected = list(csv.DictReader((BASE/"observability_summary.csv").open(newline="", encoding="utf-8")))
    results = []
    for fac, sub in DIRS.items():
        a = read_pinned(PREFIX+sub+"/B6_annual.csv")
        o = read_pinned(PREFIX+sub+"/oracle.csv")
        require(len(a)==8760,fac+" chronology length")
        for i,x in enumerate(a):
            require(datetime.fromisoformat(x["timestamp_lst"])==datetime(2025,1,1)+timedelta(hours=i),fac+" chronology")
        zero={}
        for x in o:
            if f(x,"request_p_kw")==0 and x["status"]=="CONVERGED":
                t=x["timestamp_lst"]; v=f(x,"min_v_pu")
                require(t not in zero or zero[t]==v,fac+" duplicate zero witness")
                zero[t]=v
        night=[(i,x) for i,x in enumerate(a) if f(x,"pv_dc_generated_kw")==0]
        require(all(x["timestamp_lst"] in zero for _,x in night),fac+" missing witness")
        unsafe=[(i,x) for i,x in night if zero[x["timestamp_lst"]]<.95]
        safe=[(i,x) for i,x in night if zero[x["timestamp_lst"]]>=.95]
        m=[(i,x) for i,x in unsafe if x["strict_nominal"]=="True" and f(x,"inverter_ac_kw")>0]
        require(len(m)==len(unsafe) and all(x["decision"]=="MANDATORY_SUPPORT" and i>0 for i,x in m),fac+" support coverage")
        ids={i for i,_ in m}
        d={"factor":fac,"annual_rows":len(a),"oracle_rows":len(o),"night_rows":len(night),"mandatory":len(m),"episodes":sum(i-1 not in ids for i in ids)}
        for h in range(18,23): d["h"+str(h)]=sum(int(x["timestamp_lst"][11:13])==h for _,x in m)
        require(sum(d["h"+str(h)] for h in range(18,23))==len(m),fac+" hour coverage")
        for k,v in [("095",.95),("0951",.951),("097",.97)]:
            d["lag"+k+"_hits"]=sum(f(a[i-1],"min_v_pu")<v for i,_ in m)
            d["lag"+k+"_flags"]=sum(f(x,"min_v_pu")<v for x in a[:-1])
        for name, vals in [
            ("secant",[(f(x,"min_v_pu")-zero[x["timestamp_lst"]])/f(x,"inverter_ac_kw") for _,x in m]),
            ("support_p",[f(x,"inverter_ac_kw") for _,x in m]),
            ("margin",[f(x,"min_v_pu")-.95 for _,x in m])]:
            for suffix,value in zip(("min","median_lower","max"),trio(vals)): d[name+"_"+suffix]=value
        cutoff=min(f(x,"demand_kw") for _,x in unsafe)
        d.update(night_safe=len(safe),night_unsafe=len(unsafe),min_unsafe_demand=cutoff,max_safe_demand=max(f(x,"demand_kw") for _,x in safe))
        d["cutoff_tp"]=sum(f(x,"demand_kw")>=cutoff for _,x in unsafe)
        d["cutoff_fp"]=sum(f(x,"demand_kw")>=cutoff for _,x in safe)
        d["cutoff_fn"]=len(unsafe)-d["cutoff_tp"]
        d["cutoff_tn"]=len(safe)-d["cutoff_fp"]
        results.append(d)
    require(len(expected)==len(results),"row count")
    for e,r in zip(expected,results):
        require(set(e)==set(r),"columns")
        for k,v in r.items():
            require(e[k]==v if isinstance(v,str) else math.isclose(float(e[k]),v,rel_tol=1e-10,abs_tol=1e-12),str((r["factor"],k,e[k],v)))
    print(json.dumps({"status":"PASS","sources":6,"rows":sum(x["annual_rows"] for x in results),"oracle_rows":sum(x["oracle_rows"] for x in results),"summary_rows":len(results),"new_ac":0,"new_lp":0}))
if __name__=="__main__": main()
