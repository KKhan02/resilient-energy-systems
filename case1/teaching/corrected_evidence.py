"""Read corrected authenticated annual summaries for teaching; no new scientific solver calls."""
from pathlib import Path
import hashlib,json,subprocess
import pandas as pd
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]
BASE="course_project/results/"
ROOTS={"grid":"fa51_pipeline_3190604982","pv":"fa53a_pipeline_3192101972","severe":"fa53b_pipeline_3192803067","hold":"fa54b_pipeline_3192981492","release":"fa54c_pipeline_3194763244","size":"fa54d_pipeline_3196093362"}
def raw(path):
    return subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)
def digest(b):return hashlib.sha256(b).hexdigest()
def get(stage):
    root=BASE+ROOTS[stage]+"/";pub=json.loads(raw(root+"publication_manifest.json"))
    if "batches" in pub:
        rows=[]
        for b in pub["batches"]:
            data=raw(root+b["batch"]+"/manifest.json")
            assert digest(data)==b["sha256"]
            m=json.loads(data);assert len(m["cases"])==len(m["audits"]) and all(a["status"]=="PASS" for a in m["audits"])
            for s in m["cases"]:
                assert any(a["archive"]==s["archive"] and a["batch"]==b["batch"] and a["sha256"]==s["sha256"] for a in pub["archives"])
            rows+=m["cases"]
        return rows
    data=raw(root+"manifest.json");assert digest(data)==pub["manifest_sha256"]
    return json.loads(data)["cases"]
def frame(stage):return pd.DataFrame(get(stage))

import io
import numpy as np
MODEL=ROOT/"course_project/models/corrected_v1"
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def annual(stage,case,condition=None):
    root=BASE+ROOTS[stage]+"/";pub=json.loads(raw(root+"publication_manifest.json"))
    matches=[]
    if "batches" in pub:
        for b in pub["batches"]:
            data=raw(root+b["batch"]+"/manifest.json");check(digest(data)==b["sha256"],"manifest hash")
            m=json.loads(data)
            for s in m["cases"]:
                if s["case"]==case and (condition is None or s["condition"]==condition):
                    rec=next(x for x in pub["archives"] if x["batch"]==b["batch"] and x["archive"]==s["archive"])
                    matches.append((s,rec))
    else:
        data=raw(root+"manifest.json");check(digest(data)==pub["manifest_sha256"],"manifest hash")
        for s in json.loads(data)["cases"]:
            if s["case"]==case:
                rec=next(x for x in pub["archives"] if x["archive"]==s["archive"]);matches.append((s,rec))
    check(len(matches)==1,"unique annual case")
    s,r=matches[0];parts=[]
    for part in r["parts"]:
        name=part["name"]
        if "batch" in r and not name.startswith(r["batch"]+"/"):name=r["batch"]+"/"+name
        b=raw(root+name);check(len(b)==part["bytes"] and digest(b)==part["sha256"],"archive part")
        parts.append(b)
    data=b"".join(parts);check(len(data)==r["bytes"] and digest(data)==r["sha256"]==s["sha256"],"archive hash")
    with np.load(io.BytesIO(data),allow_pickle=False) as a:return {k:a[k] for k in a.files}
def timebase(clock):
    idx=pd.DatetimeIndex(pd.to_datetime(clock))
    check(len(idx)>1 and idx.is_unique and idx.is_monotonic_increasing,"invalid clock")
    d=np.diff(idx.asi8)/3.6e12
    check((d>0).all() and np.all(d==d[0]),"nonuniform clock")
    return float(d[0])
def resource(kva):
    root=BASE+ROOTS["pv"]+"/";name=f"resource_{kva}.npz"
    receipt=json.loads(raw("course_project/models/corrected_v1/FA5_3A_RECEIPT.json"))
    data=raw(root+name);check(digest(data)==receipt["resources"][name],"PV resource hash")
    with np.load(io.BytesIO(data),allow_pickle=False) as a:return a["available_dc_kw"].copy()
def outage_rows():
    root=BASE+"fa55a_pipeline_3196497196/";p=json.loads(raw(root+"publication_manifest.json"))
    data=raw(root+"summary.json");check(digest(data)==p["summary_sha256"] and p["logical_battery_events"]==489272 and p["pv_only_events"]==174740,"outage receipt")
    f=pd.DataFrame(json.loads(data)["rows"]);check(len(f)==56,"outage rows");return f
def current_portfolio():
    p=json.loads(raw(BASE+"course_team_review_2026-12-14/connected_summary.json"));return pd.DataFrame(p["portfolio"])
def grid_case():
    return annual("grid","A0|94022|mapped|ID_ALTERNATE")
def battery_case():
    return annual("release","A0|94022|mapped|ID_ALTERNATE|SURPLUS_EXPORT","REFERENCE")
def plot_day(clock,series,title,ylabel):
    idx=pd.to_datetime(clock[:24]);f=pd.DataFrame({k:np.asarray(v)[:24] for k,v in series.items()},index=idx)
    f.plot(figsize=(10,4));plt.title(title);plt.ylabel(ylabel);plt.tight_layout();plt.show()

def source_sensitivity():
    root=BASE+"fa56_overnight_pipeline_3198482993/";p=json.loads(raw(root+"publication_manifest.json"))
    data=raw(root+"summary.json");check(digest(data)==p["summary_sha256"] and p["complete"] and p["independent_complete_pass"]==20 and p["annual_states"]==175200,"source campaign receipt")
    source=json.loads(data);check(len(source["rows"])==20 and not source["missing"] and not source["errors"],"complete source cases")
    f=pd.DataFrame(json.loads(raw(BASE+"course_team_review_2026-12-14/source_sensitivity.json"))["rows"])
    check(len(f)==15 and not f.duplicated(["geometry","source_pu"]).any(),"three-level table scope")
    for x in source["rows"]:
        row=f[(f.geometry==x["geometry_case"])&(f.source_pu==x["source_pu"])]
        check(len(row)==1 and int(row.iloc[0][x["kind"].lower()+"_hours"])==x["any_violation_hours"],"source table parity")
    return f
def island_recovery_rows():
    root=BASE+"fa55b_pipeline_3197009209/";p=json.loads(raw(root+"publication_manifest.json"))
    data=raw(root+"summary.json");check(digest(data)==p["summary_sha256"] and p["events"]==84 and p["island_hours"]==2016 and p["recovery_hours"]==6048,"island receipt")
    f=pd.DataFrame(json.loads(data)["rows"]);check(len(f)==84,"island rows")
    return f

def focused_resilience():
    root=BASE+"fa57_pipeline_3200642377/"
    p=json.loads(raw(root+"publication_manifest.json"))
    data=raw(root+"summary.json")
    check(digest(data)==p["summary_sha256"] and p["stage"]=="FA5.7" and p["hold_scalar_events"]==174740 and p["second_outage_qualified"]==168 and p["new_AC"]==p["new_LP"]==0,"focused resilience receipt")
    d=json.loads(data)
    for k,n in (("monthly",672),("portfolio",768),("reserve",20),("reserve_monthly",240),("repeated",168)):
        check(len(d[k])==n,"focused resilience scope "+k)
    return {k:pd.DataFrame(d[k]) for k in ("monthly","portfolio","reserve","reserve_monthly","repeated")}
