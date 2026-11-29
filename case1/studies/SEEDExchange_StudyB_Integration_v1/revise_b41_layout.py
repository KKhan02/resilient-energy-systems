"""Layout-only repair of B4.1 figures 69/70 from the signed numerical archive."""
import argparse,base64,json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from qualify_and_plot_b4 import load, parity, check, sha
HERE=Path(__file__).resolve().parent

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--emit",action="store_true")
    x=a.parse_args()
    rec=json.loads((HERE/"B41_RUN_3129092070_RECEIPT.json").read_text(encoding="utf-8"))
    d=load(HERE/"outputs/b41_2026-11-29/B41_COMPACT.zip",rec["archive"]["sha256"],rec["report"])
    old=json.loads((HERE.parent.parent/"professor_walkthrough/STUDY_B_B41_FIGURES_68_71_VERIFIED_MANIFEST.json").read_text(encoding="utf-8"))
    check(old["source_sha256"]==rec["archive"]["sha256"] and old["status"]=="QUALIFIED_B41","source receipt")
    p=d["placement_points.csv"]
    check(len(p)==10864 and p.converged.all(),"point coverage")
    keys=["placement","topology","condition"]
    o=p.groupby(keys+["outcome"]).size().unstack(fill_value=0).reset_index()
    parity(o,d["paired_summary.csv"],keys)
    parity(o,pd.DataFrame(old["outcomes"]),keys)
    for name,value in {
        "under_voltage":p.min_lv_voltage_pu<.95-1e-8,
        "over_voltage":p.max_lv_voltage_pu>1.05+1e-8,
        "trafo_overload":p.trafo_loading_pct>100+1e-6,
        "line_overload":p.line_loading_pct>100+1e-6,
        "reverse_export":p.pcc_p_kw< -1e-6
    }.items():p[name]=value
    flags=["under_voltage","over_voltage","trafo_overload","line_overload","reverse_export"]
    fs=p.groupby(keys)[flags].sum().reset_index()
    parity(fs,pd.DataFrame(old["constraint_flags"]),keys)
    x.out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({"font.size":10,"svg.hashsalt":"B41_LAYOUT_R1","axes.spines.top":False,"axes.spines.right":False})
    files=[]
    groups=[(t,c) for t in ["STAR","MST"] for c in ["REFERENCE","SEVERE"]]
    labels=[f"{t}\n{c.title()}" for t,c in groups]
    def save(fig,name):
        for ext in ["png","svg"]:
            f=x.out/(name+"."+ext)
            fig.savefig(f,dpi=160,bbox_inches="tight",metadata={"Date":None} if ext=="svg" else None)
            files.append(dict(name=f.name,size=f.stat().st_size,sha256=sha(f.read_bytes())))
        plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained",sharey=True)
    colors={"BOTH_PASS":"#4477AA","RESCUED":"#228833","LOST":"#CC6677","NEITHER":"#999999"}
    for ax,place in zip(axs,["middle","end"]):
        u=o[o.placement.eq(place)].set_index(["topology","condition"]).loc[groups]
        bot=np.zeros(4)
        for c in ["BOTH_PASS","RESCUED","LOST","NEITHER"]:
            vals=u[c].to_numpy()
            ax.bar(range(4),vals,bottom=bot,label=c.replace("_"," ").title(),color=colors[c]);bot+=vals
        ax.set(title=place.title(),xticks=range(4),xticklabels=labels,ylabel="Matched points")
    axs[1].legend(fontsize=8,loc="upper left")
    fig.suptitle("B4.1 | Recovered and lost operating points relative to head")
    save(fig,"69_placement_paired_outcomes")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained",sharey=True)
    for ax,place in zip(axs,["middle","end"]):
        u=fs[fs.placement.eq(place)].set_index(["topology","condition"]).loc[groups]
        for i,c in enumerate(flags):
            ax.bar(np.arange(4)+(i-2)*.16,u[c],.16,label=c.replace("_"," ").title())
        ax.set(title=place.title(),xticks=range(4),xticklabels=labels,ylabel="Violating sampled points",ylim=(0,1200))
    axs[0].legend(fontsize=8,loc="upper left")
    fig.suptitle("B4.1 | Remaining constraints, overlapping flags; all LV buses")
    save(fig,"70_placement_constraint_flags")
    report=dict(status="LAYOUT_ONLY_B41",source_sha256=rec["archive"]["sha256"],qualified_report_parity=True,new_AC_solves=0,new_LP_solves=0,files=files)
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B41_LAYOUT_REPORT_JSON "+json.dumps(report,separators=(",",":")),flush=True)
    if x.emit:
        for f in files:
            b=base64.b64encode((x.out/f["name"]).read_bytes()).decode();n=(len(b)+3999)//4000
            for i in range(n):print(f"B41_LAYOUT_BYTES|{f['name']}|{i}|{n}|"+b[i*4000:(i+1)*4000],flush=True)

if __name__=="__main__":main()
