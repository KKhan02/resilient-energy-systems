"""Stage 26: N5 completed annual evidence; no AC or LP."""
import argparse,base64,hashlib,io,json,zipfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
def sha(x):return hashlib.sha256(x).hexdigest()
def ck(v,m):
    if not v:raise ValueError(m)
def run(root,out):
    d=root/"case1/studies/SEEDExchange_StudyB_Integration_v1"
    ck(not out.exists(),"Fresh output only")
    out.mkdir(parents=True)
    records=[];frames={};sources={}
    for i in range(1,9):
        n=f"B43_Q0_{i:02d}";rp=d/(n+"_ANNUAL_RECEIPT.json")
        raw=rp.read_bytes();r=json.loads(raw);p=root/r["archive"]["path"]
        b=p.read_bytes();ck(sha(b)==r["archive"]["sha256"] and len(b)==r["archive"]["size"],"Archive identity "+n)
        sources[str(p.relative_to(root))]=sha(b);sources[str(rp.relative_to(root))]=sha(raw)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            ck(z.testzip() is None,"CRC"); rr=json.loads(z.read("receipt.json"));s=rr["summary"]
            ck(all(rr[k]==v for k,v in r["report"].items()),"Receipt parity "+n)
            for k,v in rr["output_sha256"].items():ck(sha(z.read(k))==v,"Member SHA "+k)
            f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
        ck(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Clock "+n)
        ck(f.converged.all() and f.all_lv_pass.all() and s["failed_hours"]==0,"Annual pass "+n)
        ck(abs(f.min_lv_voltage_pu.min()-s["min_voltage_pu"])<1e-7 and abs(f.loss_kw.sum()-s["ac_loss_kwh"])<1e-7 and abs(f.pcc_p_kw.clip(lower=0).sum()-s["ac_import_kwh"])<1e-7,"Summary "+n)
        ck(rr["config"]["trajectory_sha256"]=="63ea31041ed0879bbe78c1245bbf55ff17986c91bc7636731219ca4bd558136a","Trajectory")
        frames[n]=f;records.append(s)
    x=pd.DataFrame(records);ck(len(x)==8 and x.groupby(["transformer_kva","topology","condition"]).size().eq(1).all(),"Matrix")
    t=pd.read_csv(d/"B43_N5_TOPOLOGY_CONTRASTS.csv");ck(len(t)==4,"Topology pairs")
    # Reopen original geometry archive, verify bytes and member.
    gp=d/"outputs/b31_2026-11-28/B31_NUMERICAL_TABLES.zip";g=gp.read_bytes()
    ck(sha(g)=="e6e3eee673e0436c46916df1cfbe0384ffbb72444ed4088530c79c96f681f606","Geometry archive")
    sources[str(gp.relative_to(root))]=sha(g)
    with zipfile.ZipFile(io.BytesIO(g)) as z:
        gl=z.read("conductor_lengths.csv")
        ck(sha(gl)=="fa74d26ccedd4aaaa5efc6c57eff571fff90efb67b2a1c6ad676a0f81d540c56","Geometry member")
        g=pd.read_csv(io.BytesIO(gl))
    g=g[(g.site_id=="B_G0033_S3")&(g.layout=="UNIFORM_AAC10")]
    for row in t.itertuples():
        a=x[(x.transformer_kva==row.rating)&(x.condition==row.condition)].set_index("topology")
        l=g[(g.transformer_kva==row.rating)&(g.condition==row.condition)].set_index("topology")
        m=l.loc["STAR","aac10_m"]-l.loc["MST","aac10_m"]
        c=a.loc["MST","ac_import_plus_der_equipment_usd"]-a.loc["STAR","ac_import_plus_der_equipment_usd"]
        ck(abs(m-row.saved_m)<1e-7 and abs(c-row.mst_extra_cost)<1e-7 and abs(c/m-row.break_even)<1e-7,"Contrast")
    sources[str((d/"B43_N5_TOPOLOGY_CONTRASTS.csv").relative_to(root))]=sha((d/"B43_N5_TOPOLOGY_CONTRASTS.csv").read_bytes())
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150,"svg.fonttype":"none"})
    colors={"STAR":"#3274a1","MST":"#e1812c"}; groups=[(5,"REFERENCE"),(5,"SEVERE"),(10,"REFERENCE"),(10,"SEVERE")]
    labels=["5 kVA\nReference","5 kVA\nSevere","10 kVA\nReference","10 kVA\nSevere"]
    def save(fig,name):
        fig.tight_layout()
        for ext in ("png","svg"):fig.savefig(out/(name+"."+ext),dpi=170,bbox_inches="tight")
        plt.close(fig)
    def bars(ax,col,yl):
        for j,k in enumerate(("STAR","MST")):
            vals=[float(x[(x.transformer_kva==r)&(x.condition==c)&(x.topology==k)][col].iloc[0]) for r,c in groups]
            ax.bar(np.arange(4)+(j-.5)*.34,vals,.34,label=k,color=colors[k])
        ax.set_xticks(range(4),labels);ax.set_ylabel(yl);ax.grid(axis="y",alpha=.22);ax.legend(frameon=False)
    fig,ax=plt.subplots(1,2,figsize=(11,4.6))
    # Use points instead of truncated-baseline bars for voltage.
    for j,k in enumerate(("STAR","MST")):
        vals=[float(x[(x.transformer_kva==r)&(x.condition==c)&(x.topology==k)].min_voltage_pu.iloc[0]) for r,c in groups]
        ax[0].plot(np.arange(4)+(j-.5)*.24,vals,linestyle="none",marker="o",markersize=7,label=k,color=colors[k])
    ax[0].set_xticks(range(4),labels);ax[0].set_ylabel("Minimum all-LV voltage (pu)");ax[0].grid(axis="y",alpha=.22)
    ax[0].set_ylim(.94,1.005);ax[0].axhline(.95,color="firebrick",ls="--",lw=1,label="0.95 pu floor");ax[0].legend(frameon=True,loc="center right",facecolor="white",framealpha=1)
    bars(ax[1],"peak_trafo_pct","Peak transformer loading (%)");ax[1].axhline(100,color="firebrick",ls="--",lw=1,label="100% limit");ax[1].set_ylim(0,105);ax[1].legend(frameon=True,loc="center right",facecolor="white",framealpha=1)
    fig.suptitle("N5 | Annual voltage and transformer acceptance (8,760 h per case)");save(fig,"76_n5_annual_electrical_limits")
    fig,ax=plt.subplots(1,2,figsize=(11,4.6));bars(ax[0],"ac_loss_kwh","Combined network losses (kWh/year)");bars(ax[1],"ac_import_plus_der_equipment_usd","DER + grid imports (USD/year)")
    for a in ax:
        a.set_ylim(0,a.get_ylim()[1]*1.18);a.legend(frameon=False,loc="upper left",ncol=2)
    fig.suptitle("N5 | Annual losses and modeled DER + import costs (infrastructure excluded)");save(fig,"77_n5_annual_loss_and_cost")
    fig,ax=plt.subplots(1,2,figsize=(11,4.6),sharey=True)
    for i,r in enumerate((5,10)):
        for top in ("STAR","MST"):
            for cond,ls in (("REFERENCE","-"),("SEVERE","--")):
                n=x[(x.transformer_kva==r)&(x.topology==top)&(x.condition==cond)].case_year_id.iloc[0]
                v=np.sort(frames[n].min_lv_voltage_pu.to_numpy())
                ax[i].plot(np.arange(1,len(v)+1)/len(v)*100,v,color=colors[top],ls=ls,label=top+" "+cond.lower())
        ax[i].axhline(.95,color="firebrick",ls=":",lw=1);ax[i].set_title(f"{r} kVA");ax[i].set_xlabel("Hours at or below voltage (%)");ax[i].grid(alpha=.22);ax[i].legend(fontsize=8,frameon=False)
    ax[0].set_ylabel("Minimum all-LV voltage (pu)");fig.suptitle("N5 | Annual voltage duration");save(fig,"78_n5_voltage_duration")
    fig,ax=plt.subplots(1,2,figsize=(11,4.6))
    for j,k in enumerate(("STAR","MST")):
        vals=[float(g[(g.transformer_kva==5)&(g.condition==c)&(g.topology==k)].aac10_m.iloc[0]) for c in ("REFERENCE","SEVERE")]
        ax[0].bar(np.arange(2)+(j-.5)*.34,vals,.34,color=colors[k],label=k)
    ax[0].set_xticks(range(2),["Reference","Severe"]);ax[0].set_ylabel("Modeled conductor length (m)");ax[0].set_ylim(0,ax[0].get_ylim()[1]*1.18);ax[0].legend(frameon=False,loc="upper left",ncol=2)
    for j,r in enumerate((5,10)):
        v=[float(t[(t.rating==r)&(t.condition==c)].break_even.iloc[0]) for c in ("REFERENCE","SEVERE")]
        ax[1].bar(np.arange(2)+(j-.5)*.34,v,.34,label=f"{r} kVA")
    ax[1].set_xticks(range(2),["Reference","Severe"]);ax[1].set_ylabel("Break-even annualized cost (USD/m/year)");ax[1].set_ylim(0,ax[1].get_ylim()[1]*1.18);ax[1].legend(frameon=False,loc="upper left",ncol=2)
    for a in ax:a.grid(axis="y",alpha=.22)
    fig.suptitle("N5 | Cable savings and conditional infrastructure break-even");save(fig,"79_n5_cable_break_even")
    files=sorted(out.glob("*.png"))+sorted(out.glob("*.svg"))
    ck(len(files)==8,"Figure count")
    manifest=dict(status="N5_STAGE26_GENERATED_PENDING_VISUAL_REVIEW",annual_cases=8,annual_case_hours=70080,new_AC_solves=0,new_LP_solves=0,source_sha256=sources,script_sha256=sha(Path(__file__).read_bytes()),output_sha256={f.name:sha(f.read_bytes()) for f in files})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    zpath=out.parent/"B43_N5_STAGE26_FIGURES.zip"
    ck(not zpath.exists(),"ZIP exists")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in files+[out/"manifest.json"]:z.write(f,f.name)
    b=zpath.read_bytes();enc=base64.b64encode(b).decode("ascii");ck(len(enc)<2200000,"Transport cap")
    print("B43_STAGE26_MANIFEST "+json.dumps(manifest,separators=(",",":")),flush=True)
    print("B43_STAGE26_ARCHIVE_SHA "+sha(b)+" "+str(len(b)),flush=True)
    chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    for i,c in enumerate(chunks):print(f"B43_STAGE26_CHUNK {i+1}/{len(chunks)} {c}")
    print("B43_STAGE26_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
