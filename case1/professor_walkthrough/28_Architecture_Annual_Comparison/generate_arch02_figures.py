"""ARCH02 qualified annual evidence only: figures 93–97; no solver."""
import argparse, base64, hashlib, io, json, zipfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

AUDIT="8e8fd14eb717841bfd68e9f86dac63cb176be1fc9309b6b760f295dfdb4cdde2"
PINS={
"MST_SEVERE_C":"dca2c0d5a80dcf273ea5e833b86582455f57d8f42cd28581060ea0ccbb420774",
"MST_SEVERE_K":"123d518c6554aad560973d577793bc980031c3644d363c07d405c07a94380482",
"MST_SEVERE_HA":"da42d587909d936dc92c68d8efe1f401ea0b32f22db25cc2ba1d7d83db078148",
"MST_SEVERE_HB":"cdaf7c0a679c7b9caf7093d7488d06c76f9582d44cbb787341846c636791e93b",
"MST_REFERENCE_C":"1a5b40fb3693a81585d582147ef6fc282f35aaef62ac7357b249a44ad3216cb6",
"MST_REFERENCE_K":"9b0926532cfd507b9aa85a1a4c52f2ebc9d7361ef67c8244bd8fb5f8250e55f8",
"STAR_SEVERE_C":"f634842b725338ef042d524cb4d092e62d11f82a3e5edf6f8323a774ba3bd15f",
"STAR_SEVERE_K":"070e029f35a4ad31e83389b083b08cb51bd5fbc5736d42bbdf5f0153ff636c81"}
GROUPS=[("MST_REFERENCE",["C","K"],"MST reference"),("MST_SEVERE",["C","K","HA","HB"],"MST severe"),("STAR_SEVERE",["C","K"],"STAR severe")]
LABEL={"C":"Central","K":"Clustered","HA":"Hybrid A","HB":"Hybrid B"}
COL={"C":"#3274a1","K":"#e1812c","HA":"#38916b","HB":"#8274a1"}
def sha(b):return hashlib.sha256(b).hexdigest()
def ck(v,m):
    if not v:raise ValueError(m)
def unpack(path,pin):
    b=path.read_bytes();ck(sha(b)==pin,"source SHA "+path.name)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        ck(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"CRC/unique members")
        return {k:z.read(k) for k in z.namelist()}
def run(root,out):
    d=root/"case1/studies/architecture_comparison/outputs/arch02_2026-12-04"
    a=unpack(d/"ARCH02_INDEPENDENT.zip",AUDIT)
    r=json.loads(a["receipt.json"])
    ck(r==json.loads((d/"INDEPENDENT_QUALIFICATION.json").read_bytes()),"receipt parity")
    ck(r["status"]=="ARCH02_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and r["annual_rows"]==70080 and r["sample_regressions"]==288 and r["max_sample_delta"]==0 and r["new_AC"]==r["new_LP"]==0,"audit scope")
    for k,h in r["output_sha256"].items():ck(sha(a[k])==h,"table SHA "+k)
    s=pd.read_csv(io.BytesIO(a["annual_summary.csv"])).set_index("option")
    c=pd.read_csv(io.BytesIO(a["matched_contrasts.csv"])).set_index("option")
    ev=pd.read_csv(io.BytesIO(a["matched_failure_events.csv"]))
    ck(set(s.index)==set(PINS) and s.index.is_unique and len(c)==5 and c.index.is_unique,"options")
    # Verify all plotting fields before creating any output.
    required_s=["failed_hours","peak_trafo_pct","annual_feeder_loss_kwh","annual_transformer_loss_kwh","annual_loss_kwh","annual_import_plus_equipment_usd"]
    required_c=["reference","rescued","both_fail","new_failures"]
    required_e=["option","hour_index","central_failed","alternative_failed"]
    ck(set(required_s)<=set(s.columns) and set(required_c)<=set(c.columns) and set(required_e)<=set(ev.columns),"plot schema")
    for row in r["cases"]:
        for k in required_s:ck(abs(float(s.loc[row["option"],k])-float(row[k]))<1e-8,"summary field "+k)
    for row in r["contrasts"]:
        opt=row["option"];ck(c.loc[opt,"reference"]==row["reference"] and row["reference"] in s.index,"contrast identity")
        for k in required_c[1:]:ck(int(c.loc[opt,k])==row[k],"contrast field "+k)
        e=ev[ev.option.eq(opt)]
        cf=e.central_failed.astype(str).str.lower()
        af=e.alternative_failed.astype(str).str.lower()
        ck(cf.isin(["true","false"]).all() and af.isin(["true","false"]).all(),"event booleans")
        ck(e.hour_index.is_unique and e.hour_index.between(0,8759).all(),"event clock")
        ck(int((cf.eq("true")&af.eq("false")).sum())==row["rescued"] and int((cf.eq("true")&af.eq("true")).sum())==row["both_fail"] and int((cf.eq("false")&af.eq("true")).sum())==row["new_failures"],"event reconciliation")
    data={}
    for opt,h in PINS.items():
        z=unpack(d/(opt+"_ARCH02.zip"),h);rec=json.loads(z["receipt.json"])
        for k,v in rec["output_sha256"].items():ck(sha(z[k])==v,"annual member SHA")
        f=pd.read_csv(io.BytesIO(z["annual_hourly.csv"]))
        ck(len(f)==8760 and np.array_equal(f.hour_index,np.arange(8760)),"chronology")
        ck(f.timestamp.is_unique and np.isfinite(f.min_lv_voltage_pu).all(),"voltage/clock")
        ck(abs(f.min_lv_voltage_pu.min()-s.loc[opt,"min_voltage_pu"])<1e-8,"voltage summary")
        ck(abs(f.loss_kw.sum()-s.loc[opt,"annual_loss_kwh"])<1e-7,"loss summary")
        data[opt]=f
    ck(all(data[k].timestamp.equals(data["MST_SEVERE_C"].timestamp) for k in data),"matched timestamps")
    ck(not out.exists() and out.is_relative_to(root/"remote-research"),"fresh output inside runner folder")
    out.mkdir(parents=True)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    generated=[]
    def save(fig,name):
        fig.tight_layout(rect=(0,0,1,.94))
        for ext in ("png","svg"):
            fn=out/(name+"."+ext);fig.savefig(fn,dpi=160,bbox_inches="tight");generated.append(fn.name)
        plt.close(fig)
    def grid(ax):ax.grid(alpha=.22);ax.set_axisbelow(True)
    # 93: full annual lower tail, plotted in ascending rank, not time.
    fig,axs=plt.subplots(1,3,figsize=(13,4.6),sharey=True)
    for ax,(pre,opts,title) in zip(axs,GROUPS):
        for k in opts:
            y=np.sort(data[pre+"_"+k].min_lv_voltage_pu.to_numpy())
            ax.plot(np.arange(1,401),y[:400],color=COL[k],label=LABEL[k],lw=1.6)
        ax.axhline(.95,color="#a23d40",ls="--",label="0.95 pu screen")
        ax.set_title(title);ax.set_xlabel("Lowest-voltage hourly rank");grid(ax);ax.legend(fontsize=8,loc="lower right")
    axs[0].set_ylabel("Minimum LV voltage (pu)")
    fig.suptitle("ARCH02 | Annual voltage lower tail (400 of 8,760 hours per case)")
    save(fig,"93_architecture_voltage_lower_tail")
    order=[pre+"_"+k for pre,opts,_ in GROUPS for k in opts]
    x=np.arange(len(order)); labels=[o.replace("REFERENCE","ref").replace("SEVERE","sev").replace("_"," ") for o in order]
    colors=[COL[o.rsplit("_",1)[1]] for o in order]
    # 94: strict screen count and transformer loading.
    fig,axs=plt.subplots(2,1,figsize=(11,6.8),sharex=True)
    vals=s.loc[order,"failed_hours"]
    axs[0].bar(x,vals,color=colors)
    for i,v in enumerate(vals):axs[0].annotate(str(int(v)),(i,v),xytext=(0,4),textcoords="offset points",ha="center")
    axs[0].set_ylim(0,max(vals)*1.2+1);axs[0].set_ylabel("Failed hours / 8,760")
    axs[1].scatter(x,s.loc[order,"peak_trafo_pct"],c=colors,s=46)
    axs[1].axhline(100,color="#a23d40",ls="--");axs[1].set_ylabel("Peak transformer loading (%)")
    axs[1].set_xticks(x,labels,rotation=25,ha="right")
    for ax in axs:grid(ax)
    fig.suptitle("ARCH02 | Matched hardware, fixed dispatch: electrical limits")
    save(fig,"94_architecture_electrical_limits")
    # 95: actual solved loss components.
    fig,ax=plt.subplots(figsize=(11,5.2))
    f=s.loc[order]
    ax.bar(x,f["annual_feeder_loss_kwh"],color="#3274a1",label="Feeder")
    ax.bar(x,f["annual_transformer_loss_kwh"],bottom=f["annual_feeder_loss_kwh"],color="#e1812c",label="Transformer")
    for i,v in enumerate(f.annual_loss_kwh):ax.annotate(f"{v:.1f}",(i,v),xytext=(0,4),textcoords="offset points",ha="center",fontsize=9)
    ax.set_ylim(0,max(f.annual_loss_kwh)*1.18);ax.set_xticks(x,labels,rotation=25,ha="right")
    ax.set_ylabel("Annual modeled losses (kWh)");ax.legend();grid(ax)
    fig.suptitle("ARCH02 | Loss decomposition depends on placement and topology")
    save(fig,"95_architecture_loss_components")
    # 96: exact matched-event chronology, classification not an outage.
    fig,ax=plt.subplots(figsize=(12,4.8))
    opts=["MST_SEVERE_K","MST_SEVERE_HA","MST_SEVERE_HB","MST_REFERENCE_K"]
    for i,opt in enumerate(opts):
        e=ev[ev.option.eq(opt)]
        cf=e.central_failed.astype(str).str.lower().eq("true")
        af=e.alternative_failed.astype(str).str.lower().eq("true")
        ck(int((cf&~af).sum())==c.loc[opt,"rescued"] and int((cf&af).sum())==c.loc[opt,"both_fail"] and int((~cf&af).sum())==c.loc[opt,"new_failures"],"event class")
        for mask,color,label,marker in [(cf&~af,"#38916b","Resolved","o"),(cf&af,"#a23d40","Both fail","|"),(~cf&af,"#8274a1","New failure","x")]:
            ax.scatter(e.loc[mask,"hour_index"],np.full(int(mask.sum()),i),color=color,marker=marker,s=25,label=label if i==0 else None)
    ax.set_yticks(range(len(opts)),[o.replace("_"," ") for o in opts]);ax.invert_yaxis()
    ax.set_xlim(0,8759);ax.set_xlabel("2025 hour index (zero-based)");ax.legend(loc="upper center",bbox_to_anchor=(.5,-.17),ncol=3,fontsize=9);grid(ax)
    fig.suptitle("ARCH02 | Same-hour transitions against centralized placement (not outage events)")
    save(fig,"96_architecture_matched_event_chronology")
    # 97: signed import savings; no new cost assumptions or infrastructure valuation.
    fig,ax=plt.subplots(figsize=(9,4.8))
    opts=list(c.index)
    v=[s.loc[c.loc[o,"reference"],"annual_import_plus_equipment_usd"]-s.loc[o,"annual_import_plus_equipment_usd"] for o in opts]
    y=np.arange(len(opts));ax.barh(y,v,color=["#38916b" if i>=0 else "#a23d40" for i in v])
    for i,val in enumerate(v):ax.annotate(f"{val:+.2f}",(val,i),xytext=(5 if val>=0 else -5,0),textcoords="offset points",ha="left" if val>=0 else "right",va="center")
    ax.set_xlim(min(v)-15,max(v)+15);ax.axvline(0,color="black",lw=.8);ax.set_yticks(y,[o.replace("_"," ") for o in opts]);ax.invert_yaxis()
    ax.set_xlabel("Modeled annual equipment + import savings vs central (USD/a)");grid(ax)
    fig.suptitle("ARCH02 | Historical price basis; infrastructure and site costs excluded")
    save(fig,"97_architecture_operating_cost_contrasts")
    ck(len(generated)==10,"five figure pairs")
    manifest=dict(status="PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW",new_AC=0,new_LP=0,source_sha256={"ARCH02_INDEPENDENT.zip":AUDIT,**PINS},script_sha256=sha(Path(__file__).read_bytes()),output_sha256={n:sha((out/n).read_bytes()) for n in generated})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("ARCH02_FIGURE_MANIFEST "+json.dumps(manifest),flush=True)
    for stem in sorted({Path(n).stem for n in generated}):
        dest=out/(stem+".zip")
        with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
            for ext in ("png","svg"):z.write(out/(stem+"."+ext),stem+"."+ext)
        with zipfile.ZipFile(dest) as z:ck(z.testzip() is None,"figure CRC")
        raw=dest.read_bytes();b64=base64.b64encode(raw).decode("ascii");chunks=[b64[i:i+4000] for i in range(0,len(b64),4000)]
        print(f"ARCH02_FIGURE_ARCHIVE {stem} {sha(raw)} {len(raw)}",flush=True)
        for i,b in enumerate(chunks):print(f"ARCH02_FIGURE_CHUNK {stem} {i+1}/{len(chunks)} {b}",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--out",type=Path,required=True)
    x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
