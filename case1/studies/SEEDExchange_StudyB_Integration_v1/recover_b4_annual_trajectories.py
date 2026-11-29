"""Recover exact B4 annual trajectories from original GitLab job archive.
No optimization or AC calculations. Do not normalize CSV bytes.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
PREFIX = "remote-research/study-b-b4/"
def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def rows(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline="")))

def recover(artifact, out, receipt_path=HERE/"B4_RUN_3127281806_RECEIPT.json"):
    rec = json.loads(receipt_path.read_text(encoding="utf-8"))
    report = rec["report"]
    check(rec["pipeline"] == 3127281806 and rec["job"] == 18455507142, "wrong receipt")
    check(report["LP_optimal"] == report["LP_attempts"] == 18, "expected 18 original LPs")
    expected = report["output_hashes"]
    hourly = {k:v for k,v in expected.items() if k.endswith("_hourly.csv")}
    check(len(hourly)==18 and len(expected)==22, "signed file coverage")
    data = {}
    with ZipFile(artifact) as z:
        names = z.namelist()
        for name, digest in expected.items():
            path = PREFIX+name
            check(names.count(path)==1, "missing or duplicate member: "+path)
            b = z.read(path)
            check(sha(b)==digest, "byte hash mismatch: "+name)
            data[name]=b
        path = PREFIX+"manifest.json"
        check(names.count(path)==1, "missing or duplicate manifest")
        original_manifest = z.read(path)
        check(json.loads(original_manifest)==report, "original manifest mismatch")
    plan = {r["run_id"]:r for r in rows(data["plan.csv"])}
    summaries = {r["run_id"]:r for r in report["dispatch_summary"]}
    samples = rows(data["sampled_ac.csv"])
    check(len(plan)==len(summaries)==18 and len(samples)==5432, "plan/summary/sample coverage")
    start = datetime(2025,1,1)
    results = []
    aggregate = {"demand_kw":"demand_kwh", "grid_import_kw":"imports_kwh",
                 "pv_dc_available_kw":"available_dc_kwh",
                 "curtailed_pv_dc_kw":"curtailed_dc_kwh",
                 "battery_charge_dc_kw":"charge_dc_kwh",
                 "battery_discharge_dc_kw":"discharge_dc_kwh"}
    sample_count=0
    for name,digest in sorted(hourly.items()):
        run = name.removesuffix("_hourly.csv")
        check(run in plan and run in summaries, "run identity "+run)
        s = summaries[run]
        check(s["trajectory_sha256"]==digest, "trajectory receipt parity "+run)
        t = rows(data[name])
        check(len(t)==8760, "row count "+run)
        for i,r in enumerate(t):
            check(datetime.fromisoformat(r["timestamp_lst"])==start+timedelta(hours=i), "clock "+run)
            for c in list(aggregate)+["inverter_ac_kw","battery_soc_usable_kwh"]:
                check(math.isfinite(float(r[c])), "nonfinite "+run+" "+c)
        for c,k in aggregate.items():
            total=math.fsum(float(r[c]) for r in t)
            check(abs(total-float(s[k]))<=1e-5, "aggregate "+run+" "+c)
        for row in samples:
            if row["run_id"]!=run:
                continue
            i=int(row["hour_index"])
            check(0<=i<8760, "sample index")
            check(datetime.fromisoformat(row["timestamp"])==datetime.fromisoformat(t[i]["timestamp_lst"]), "sample clock "+run)
            check(abs(float(t[i]["inverter_ac_kw"])-float(row["inverter_p_kw"]))<=1e-8, "sample P "+run)
            check(abs(float(t[i]["demand_kw"])-float(row["gross_kw"]))<=1e-8, "sample demand "+run)
            sample_count+=1
        results.append({"name":name,"sha256":digest,"rows":len(t),"size":len(data[name])})
    check(sample_count==5432, "sample parity coverage")
    result={"status":"AUTHENTICATED_ORIGINAL_TRAJECTORIES","source_pipeline":rec["pipeline"],"source_job":rec["job"],
            "artifact_sha256":sha(artifact.read_bytes()),"files":results,"rows":157680,"sample_parity_points":sample_count,
            "all_signed_csv_hashes_passed":len(expected),"original_manifest_parity":True,
            "new_AC_solves":0,"new_LP_solves":0,
            "scope":"Byte provenance, chronology, aggregate and sampled P/demand parity; not new independent AC or full physical-SOC validation."}
    out.mkdir(parents=True,exist_ok=False)
    archive=out/"B4_VERIFIED_ANNUAL_TRAJECTORIES.zip"
    with ZipFile(archive,"w",compression=ZIP_DEFLATED) as z:
        for name in sorted(hourly):
            z.writestr(name,data[name])
        z.writestr("manifest.json",original_manifest)
        z.writestr("recovery_manifest.json",json.dumps(result,indent=2,allow_nan=False)+"\n")
    with ZipFile(archive) as z:
        check(all(sha(z.read(k))==v for k,v in hourly.items()), "archive readback")
    result["archive_sha256"]=sha(archive.read_bytes())
    result["archive_size"]=archive.stat().st_size
    (out/"RECOVERY_RECEIPT.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2,allow_nan=False))
    return result

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--artifact",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    args=a.parse_args()
    recover(args.artifact,args.out)
