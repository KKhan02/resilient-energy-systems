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
def lesson(chapter):
    if chapter==0:
        f=frame("grid");print("Corrected baseline cases:",len(f),"hours:",f.hours.sum());assert len(f)==10 and f.hours.sum()==87600
    elif chapter==1:
        f=frame("pv");print(f.groupby(f.case.str.contains("113699")).annual_pv_dc_kwh.agg(["min","max"]))
        print("Device DC availability, not raw irradiation or AC generation. True grouping = 3 kVA.")
    elif chapter==2:
        f=frame("pv");print(f[["case","annual_pv_dc_kwh","annual_ac_kwh","annual_import_kwh"]].to_string(index=False))
    elif chapter==3:
        f=frame("release");assert (abs(f.soc_initial_kwh-f.soc_final_kwh)<1e-8).all()
        print(f[["case","modules","soc_initial_kwh","soc_final_kwh","annual_charge_dc_kwh","annual_discharge_dc_kwh"]].to_string(index=False))
        print("Physical SOC = E/(5.12*n), not historical shifted coordinate.")
    elif chapter==4:
        f=frame("size");old=frame("release");t=f.merge(old,on=["condition","case"],suffixes=("_new","_old"))
        t["additional_import_savings"]=t.annual_import_kwh_old-t.annual_import_kwh_new
        print(t[["case","condition","modules_old","modules_new","additional_import_savings"]].to_string(index=False))
    elif chapter==5:
        print("Worked terminal-current example at unity PF: 1200 W / 120 V = 10 A; /240 V = 5 A.")
        assert 1200/120==10
        f=frame("grid");print(f[["case","min_house_v","max_half_a","max_neutral_a"]].to_string(index=False))
    elif chapter==6:
        f=frame("grid");t=f[f.case.str.startswith("SHARED|92395")];print(t[["case","min_house_v","any_violation_hours"]].to_string(index=False))
    elif chapter in (7,8,10):
        f=frame("release");h=frame("hold");t=f.merge(h,on=["condition","case"],suffixes=("_release","_hold"))
        t=t[(t.condition=="REFERENCE")&t.case.str.endswith("SURPLUS_EXPORT")]
        print(t[["case","any_violation_hours_hold","any_violation_hours_release","night_support_hours","below_reserve_support_hours"]].to_string(index=False))
        if chapter==7:
            t.set_index("case")[["any_violation_hours_hold","any_violation_hours_release"]].plot.bar(figsize=(10,4));plt.ylabel("Exceedance hours");plt.tight_layout();plt.show()
    elif chapter in (9,12):
        g=frame("grid");v=frame("pv");h=frame("hold");r=frame("release")
        m=pd.concat([h[~h.set_index(["condition","case"]).index.isin(r.set_index(["condition","case"]).index)],r])
        out=[]
        for a in ("A0","A1"):
            def pick(f,der):
                b=f.case.str.startswith(a+"|")|f.case.str.startswith("SHARED|92395|star|")
                if der:b=b&f.case.str.endswith("SURPLUS_EXPORT")
                if "condition" in f:b=b&(f.condition=="REFERENCE")
                t=f[b];assert len(t)==5
                return t.annual_import_kwh.sum()
            out.append([a,pick(g,False),pick(v,True),pick(m,True)])
        t=pd.DataFrame(out,columns=["Assignment","Grid only","PV only","Mixed BESS"]).set_index("Assignment")
        print(t);t.plot.bar(rot=0);plt.ylabel("Annual imported energy, kWh");plt.tight_layout();plt.show()
    elif chapter==11:
        e=5.12*.6;floor=5.12*.2;eta=.95**.5
        ac=(e-floor)*eta*.95
        print("At 60% physical SOC, one 5.12 kWh module, usable AC energy above 20% floor:",round(ac,4),"kWh before network loss.")
        print("GFL without local source supplies zero; ideal GFM energy adequacy is conditional. Corrected 24h results pending.")
    else:raise ValueError(chapter)
