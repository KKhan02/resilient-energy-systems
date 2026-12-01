"""Stage26 complete annual matrix and Stage27 corrective diagnostics.
Figures 80-84, original numeric evidence only; no AC or LP.
Run from repo root; do not activate until verified and visually reviewed.
"""
import argparse,hashlib,io,json,zipfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PINS={
"B43_COMPLETE_ANNUAL_SUMMARY.csv":"caf8635cbb9bc7f886cfef5974709ce9324f8c4252fd214b2c179d388df6ca0a",
"outputs/b43_reserve_2026-12-01/B43_Q0_14_QUALIFICATION.json":"6864c2bf602f7e0533ee839ce7ac781ab6f5d29b2cbb796182e5175631213338",
"outputs/b43_reserve_2026-12-01/B43_Q0_24_QUALIFICATION.json":"21c22ffc89f24aeafe728ff167f0cf5bd12be1637b29963765afd22ee4086a5f",
"outputs/b44_2026-12-01/B44_TARGETED_PLACEMENT.zip":"3f6623a1c6bed13f4523b83f8d4677d5eae3a5b080cc03179ce7cd5d74ec0d40",
"outputs/b45_2026-12-01/B45_IMPEDANCE_DIAGNOSTICS.zip":"8868926398559b23e3033ece18c3c24139cdd74ca67731bb5dd3d809ff4c9a24"}
def sha(b):return hashlib.sha256(b).hexdigest()
def ck(v,m):
    if not v:raise ValueError(m)
def run(root,out):
    d=root/"case1/studies/SEEDExchange_StudyB_Integration_v1"
    sources={}
    def read(rel):
        raw=(d/rel).read_bytes()
        lf=raw.replace(b"\r\n",b"\n")
        ck(PINS[rel] in ({sha(raw),sha(lf),sha(lf.replace(b"\n",b"\r\n"))} if not rel.endswith(".zip") else {sha(raw)}),"Pinned source "+rel)
        sources[str((d/rel).relative_to(root))]=sha(raw)
        return raw
    x=pd.read_csv(io.BytesIO(read("B43_COMPLETE_ANNUAL_SUMMARY.csv")))
    ck(len(x)==24 and x.case_year_id.is_unique and x.hours.eq(8760).all() and x.converged_hours.eq(8760).all() and x.failed_hours.sum()==2954,"Original annual matrix")
    x["houses"]=x.run_id.str.extract(r"^N(\d+)_")[0].astype(int)
    ck(x.groupby(["houses","transformer_kva","condition","topology"]).size().eq(1).all() and x.groupby("houses").size().eq(8).all(),"Matched annual strata")
    for r in x.itertuples():
        rel="outputs/b43_annual_2026-11-30/"+r.case_year_id+"_ANNUAL.zip"
        raw=(d/rel).read_bytes();ck(sha(raw)==r.archive,"Original archive "+r.case_year_id)
        sources[str((d/rel).relative_to(root))]=sha(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            ck(z.testzip() is None,"CRC");rec=json.loads(z.read("receipt.json"))
            for k,v in rec["output_sha256"].items():ck(sha(z.read(k))==v,"Member "+k)
            f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
        ck(f.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Clock")
        ck(int((~f.all_lv_pass).sum())==r.failed_hours,"Failure count")
        for a,b in [(f.min_lv_voltage_pu.min(),r.min_voltage_pu),(f.trafo_loading_pct.max(),r.peak_trafo_pct),(f.loss_kw.sum(),r.ac_loss_kwh)]:ck(abs(a-b)<1e-7,"Summary parity")
    corrections=[]
    for case in ("14","24"):
        rel=f"outputs/b43_reserve_2026-12-01/B43_Q0_{case}_QUALIFICATION.json"
        a=json.loads(read(rel));r=a["receipt"]
        ck(r["summary"]["failed_hours"]==0 and a["hourly_rows_verified"]==8760,"Corrected year")
        for v in a["archives"]:
            raw=(root/v["path"]).read_bytes();ck(sha(raw)==v["sha"] and len(raw)==v["size"],"Corrected archive")
            sources[v["path"]]=sha(raw)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                ck(z.testzip() is None,"Corrected CRC")
                for name in z.namelist():
                    if name in r["output_sha256"]:ck(sha(z.read(name))==r["output_sha256"][name],"Corrected member")
        corrections.append(r)
    def zipped(rel,name,n):
        with zipfile.ZipFile(io.BytesIO(read(rel))) as z:
            ck(z.testzip() is None,"Diagnostic CRC")
            rec=json.loads(z.read("receipt.json"));raw=z.read(name)
            ck(sha(raw)==rec["output_sha256"][name],"Diagnostic table")
            f=pd.read_csv(io.BytesIO(raw));ck(len(f)==n,"Diagnostic count")
        return f
    place=zipped("outputs/b44_2026-12-01/B44_TARGETED_PLACEMENT.zip","placement_points.csv",168)
    imp=zipped("outputs/b45_2026-12-01/B45_IMPEDANCE_DIAGNOSTICS.zip","impedance_summary.csv",28)
    ck(not out.exists(),"Fresh output only");out.mkdir(parents=True)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150,"svg.fonttype":"none"})
    colors={"STAR":"#3274a1","MST":"#e1812c"}
    def save(fig,name):
        fig.tight_layout()
        for ext in ("png","svg"):fig.savefig(out/(name+"."+ext),dpi=170,bbox_inches="tight")
        plt.close(fig)
    groups=[(r,c,t) for r in (5,10) for c in ("REFERENCE","SEVERE") for t in ("STAR","MST")]
    labels=[f"{r} kVA\n{c.title()}\n{t}" for r,c,t in groups]
    def vals(n,col):
        return [float(x[(x.houses==n)&(x.transformer_kva==r)&(x.condition==c)&(x.topology==t)][col].iloc[0]) for r,c,t in groups]
    fig,ax=plt.subplots(1,3,figsize=(15,5.6),sharey=True)
    for a,n in zip(ax,(5,10,15)):
        v=vals(n,"failed_hours");a.barh(range(8),v,color=[colors[t] for r,c,t in groups]);a.set_yticks(range(8),labels);a.invert_yaxis() if a is ax[0] else None
        a.set_xlim(0,2000);a.set_title(f"N{n}");a.grid(axis="x",alpha=.22)
        for i,k in enumerate(v):a.text(k+25,i,str(int(k)),va="center",fontsize=9)
        a.set_xlabel("Failed hours / 8,760")
    fig.suptitle("B4.3 | Original annual electrical violations");save(fig,"80_all_annual_failed_hours")
    fig,ax=plt.subplots(2,3,figsize=(15,8.2),sharex=True)
    for j,n in enumerate((5,10,15)):
        for i,(r,c,t) in enumerate(groups):
            ax[0,j].scatter(i,vals(n,"min_voltage_pu")[i],color=colors[t],s=45)
            ax[1,j].scatter(i,vals(n,"peak_trafo_pct")[i],color=colors[t],s=45)
        ax[0,j].set_ylim(.89,1.005);ax[0,j].axhline(.95,color="firebrick",ls="--");ax[0,j].set_title(f"N{n}")
        ax[1,j].set_ylim(0,115);ax[1,j].axhline(100,color="firebrick",ls="--")
        ax[1,j].set_xticks(range(8),labels,rotation=35,ha="right",fontsize=8)
        for a in ax[:,j]:a.grid(axis="y",alpha=.22)
    ax[0,0].set_ylabel("Minimum all-LV voltage (pu)");ax[1,0].set_ylabel("Peak transformer loading (%)")
    fig.suptitle("B4.3 | Voltage and thermal constraints, original annual cases");save(fig,"81_all_annual_electrical_limits")
    fig,ax=plt.subplots(1,2,figsize=(10,4.6))
    for j,r in enumerate(corrections):
        e=r["energy"];old=e["original"];new=e["redispatched"]
        ax[j].bar(["Original","Corrected"],[old["target_soc_before_kwh"],new["target_soc_before_kwh"]],color=["#999999","#3274a1"])
        ax[j].set_title(["N10 MST, 5 kVA","N15 STAR, 5 kVA"][j]);ax[j].set_ylabel("Pre-event usable Store energy (kWh)")
        ax[j].set_ylim(0,max(old["target_soc_before_kwh"],new["target_soc_before_kwh"])*1.25)
        ax[j].text(.5,.94,"Annual failures: 1 to 0",transform=ax[j].transAxes,ha="center",va="top")
    fig.suptitle("B4.3 | Chronological battery reserve correction");save(fig,"82_chronological_reserve")
    fig,ax=plt.subplots(1,2,figsize=(10,4.4),sharey=True)
    for a,top in zip(ax,("MST","STAR")):
        v=place[place.topology.eq(top)].groupby("placement").all_lv_pass.sum().reindex(["head","middle","end"])
        a.bar(v.index,v,color=["#3274a1","#55a868","#e1812c"]);a.set_title(top);a.set_ylim(0,30)
        for i,k in enumerate(v):a.text(i,k+.5,f"{int(k)}/28",ha="center")
    ax[0].set_ylabel("Passing selected diagnostic points")
    fig.suptitle("B4.4 | Fixed-P inverter placement, selected hours only");save(fig,"83_n15_targeted_placement")
    fig,ax=plt.subplots(1,2,figsize=(11,4.8),sharex=True)
    for cid,label,color in [("B43_Q0_18","10 kVA","#3274a1"),("B43_Q0_22","5 kVA","#e1812c")]:
        b=imp[imp.case_year_id.eq(cid)&imp.scope.eq("BASE")]
        for scope,ls in [("ALL","-"),("SHARED","--")]:
            f=pd.concat([b,imp[imp.case_year_id.eq(cid)&imp.scope.eq(scope)]]).sort_values("multiplier")
            ax[0].plot(f.extra_circuit_m/1000,f.min_voltage_pu,marker="o",ls=ls,color=color,label=f"{label}, {scope.lower()}")
            ax[1].plot(f.extra_circuit_m/1000,f.peak_trafo_pct,marker="o",ls=ls,color=color)
    ax[0].axhline(.95,color="firebrick",ls=":");ax[1].axhline(100,color="firebrick",ls=":")
    ax[0].set_ylabel("Minimum all-LV voltage (pu)");ax[1].set_ylabel("Peak transformer loading (%)")
    for a in ax:a.set_xlabel("Additional equivalent circuit length (km)");a.grid(alpha=.22)
    ax[0].legend(frameon=False,loc="lower right",fontsize=8)
    fig.suptitle("B4.5 | Severe N15 MST: ideal impedance sensitivity, selected hours");save(fig,"84_n15_impedance_tradeoff")
    manifest={"status":"PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW","source_sha256":sources,"script_sha256":sha(Path(__file__).read_bytes()),"output_sha256":{f.name:sha(f.read_bytes()) for f in out.glob("*")}}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
