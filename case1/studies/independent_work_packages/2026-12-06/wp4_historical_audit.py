"""Independent exact-source audit of WP4.4 device/margin and WP4.5a observability.
Reads immutable Git blobs, not checkout-dependent newline bytes. No AC/LP.
"""
import csv
import hashlib
import importlib.util
import io
import json
import math
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
PREFIX = "case1/studies/independent_work_packages/2026-12-06/"
IMPL = BASE / "wp4_controller_implementation_2026-12-08"
OBS = BASE / "wp4_voltage_observability_2026-12-08"
MANIFEST = json.loads((IMPL / "source_manifest.json").read_text(encoding="utf-8"))
REF = MANIFEST["ref"]
PINS = MANIFEST["files"]
SEEN = set()
CAP = 6 * 5.12 * .7
POWER = 8.610383666211986
ETA = .95
EB = math.sqrt(.95)
INV = 8.
CLOCK = [(datetime(2025,1,1)+timedelta(hours=i)).strftime("%Y-%m-%d %H:%M:%S") for i in range(8760)]

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def pinned(rel):
    pin = PINS[rel]
    b = subprocess.check_output(["git","show",REF+":"+rel],cwd=ROOT)
    require(len(b)==pin["bytes"] and hashlib.sha256(b).hexdigest()==pin["sha256"], "Source byte mismatch: "+rel)
    SEEN.add(rel)
    records = list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
    require(all(None not in x and all(v is not None for v in x.values()) for x in records),"CSV width "+rel)
    return records

def table(path):
    with path.open(newline="",encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))

def f(row,key):
    v=float(row[key])
    require(math.isfinite(v),"Nonfinite "+key)
    return v

def directory(factor, reserve):
    if factor in ("M1","M3"):
        require(reserve=="40","Matched reserve")
        return "retention_network_causal_"+factor.lower()+"/pipeline_3169926652"
    require(factor=="M2","Factor")
    if reserve=="40":
        return "retention_network_causal/pipeline_3169666911"
    require(reserve in ("20","60"),"Reserve")
    return "retention_network_causal_r"+reserve+"/pipeline_3171450930"

def annual(factor,reserve,battery):
    a=pinned(PREFIX+directory(factor,reserve)+"/"+battery+"_annual.csv")
    require([r["timestamp_lst"] for r in a]==CLOCK,"Annual clock")
    return a

def compare(expected,got, label):
    require(set(expected)==set(got),"Column mismatch "+label)
    for k,v in got.items():
        e=expected[k]
        require(e==v if isinstance(v,str) else math.isclose(float(e),v,rel_tol=1e-10,abs_tol=1e-12),
                "Parity "+str((label,k,e,v)))

def envelope(e):
    fac,res,bat=e["factor"],e["reserve_pct"],e["battery"]
    a=annual(fac,res,bat)
    ch=[f(x,"battery_charge_dc_kw") for x in a]
    dis=[f(x,"battery_discharge_dc_kw") for x in a]
    p=[f(x,"inverter_ac_kw") for x in a]
    q=[abs(f(x,"q_selected_kvar")) for x in a]
    pv=[f(x,"pv_dc_generated_kw") for x in a]
    apparent=[math.hypot(x,y) for x,y in zip(p,q)]
    d=dict(factor=fac,reserve_pct=res,battery=bat,rows=len(a),peak_charge_kw=max(ch),
           peak_discharge_kw=max(dis),peak_ac_p_kw=max(p),peak_abs_q_kvar=max(q),
           peak_apparent_kva=max(apparent),peak_pv_generated_kw=max(pv),
           charge_gt_8_512_hours=sum(x>8.512 for x in ch),
           discharge_gt_8_512_hours=sum(x>8.512 for x in dis),
           apparent_gt_8_hours=sum(x>8 for x in apparent),
           pf_outside_0_8_hours=sum(y>.75*x+1e-10 for x,y in zip(p,q)),
           night_q_hours=sum(x<=1e-9 and y>1e-10 for x,y in zip(pv,q)),
           mandatory_hours=sum(x["decision"]=="MANDATORY_SUPPORT" for x in a),
           partial_hours=sum(x["decision"]=="PARTIAL_SUPPORT" for x in a),
           unavailable_hours=sum(x["decision"]=="SUPPORT_UNAVAILABLE" for x in a))
    compare(e,d,fac+"/"+res+"/"+bat)
    return d

def margin(e):
    fac=e["factor"]
    a=annual(fac,"40","B6")
    o=pinned(PREFIX+directory(fac,"40")+"/oracle.csv")
    bytime=defaultdict(list)
    for x in o:
        if x["status"]=="CONVERGED":
            bytime[x["timestamp_lst"]].append(x)
    mandatory=[x for x in a if x["decision"]=="MANDATORY_SUPPORT"]
    zero=[]
    for x in mandatory:
        z=[y for y in bytime[x["timestamp_lst"]] if abs(f(y,"request_p_kw"))<=1e-10]
        require(z and all(f(y,"min_v_pu")<.95 for y in z),"Direct-only witness")
        zero.append(f(z[0],"min_v_pu"))
    d=dict(factor=fac,battery="B6",reserve_pct="40",rows=len(a),mandatory_hours=len(mandatory),
           mandatory_pv_zero=sum(f(x,"pv_dc_generated_kw")==0 for x in mandatory),
           direct_only_fail=len(zero),direct_only_min_v=min(zero),
           minimum_mandatory_nominal_margin=min(f(x,"min_v_pu")-.95 for x in mandatory))
    for target,suffix in ((.951,"0951"),(.97,"097")):
        n=w=m=0
        for x in a:
            if f(x,"min_v_pu")>=target:
                continue
            n+=1
            load=f(x,"demand_kw"); pv=f(x,"pv_dc_available_kw")
            s=max(0.,(f(x,"start_physical_soc")-.2)*CAP)
            direct=min(pv,load/ETA,INV/ETA)
            charge=min(max(0.,pv-direct),POWER,max(0.,.8*CAP-s)/EB)
            limit=min(s,POWER,max(0.,load/ETA-direct)/EB,max(0.,INV/ETA-direct)/EB)
            if charge>1e-10:
                limit=0.
            lo=ETA*direct; hi=ETA*(direct+EB*limit)
            reachable=any(y["strict_nominal"]=="True" and f(y,"min_v_pu")>=target
                          and lo-1e-8<=f(y,"request_p_kw")<=hi+1e-8
                          for y in bytime[x["timestamp_lst"]])
            if reachable:
                w+=1
                m+=x["decision"]=="MANDATORY_SUPPORT"
        d.update({"below_"+suffix:n,"reachable_"+suffix:w,"without_archived_"+suffix:n-w,
                  "mandatory_reachable_"+suffix:m})
    compare(e,d,fac+" margin")
    return d

def main():
    require(len(PINS)==18 and REF=="0d37821f7077b4b8f272b032947acdfeb3a543e4","Source manifest scope")
    env=[envelope(e) for e in table(IMPL/"device_envelope.csv")]
    margins=[margin(e) for e in table(IMPL/"voltage_margin_summary.csv")]
    require(len(env)==15 and len(margins)==3,"WP4.4 table scope")
    spec=importlib.util.spec_from_file_location("legacy_observability",OBS/"verify_observability.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.read_pinned=pinned
    mod.main()
    require(SEEN==set(PINS),"Complete source coverage")
    receipt=dict(status="WP4_HISTORICAL_AUDIT_PASS",source_ref=REF,source_files=len(SEEN),
                 annual_device_rows=sum(x["rows"] for x in env),device_summary_rows=len(env),margin_summary_rows=len(margins),
                 observability_summary_rows=3,observability_annual_rows=26280,observability_oracle_rows=36741,
                 charge_exceptions=sum(x["charge_gt_8_512_hours"] for x in env),
                 pf_exceptions=sum(x["pf_outside_0_8_hours"] for x in env),
                 mandatory=sum(x["mandatory_hours"] for x in margins),
                 new_AC=0,new_LP=0,device=env,margin=margins)
    art=ROOT/"remote-research"/"wp4-historical-audit"
    art.mkdir(parents=True,exist_ok=False)
    (art/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("WP4_HISTORICAL_AUDIT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
