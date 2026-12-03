"""Layout-only revisions of 87, 91 and 92; same pinned qualified data, zero AC/LP.
Preserve original generator and outputs. Render only the three revised pairs.
"""
import argparse, base64, hashlib, io, json, zipfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PINS={
"B46_INDEPENDENT_QUALIFICATION_2026-12-01.json":"f440b7ce15736f4467587874c9baf125a217057720251d0fe4f9c7566b085eac",
"outputs/b47_annual_2026-12-01/B47_FACTORIAL_CONTRASTS.csv":"9e4a5b6420c93d37a2b9bbd9f01961684acb02cf996e776300ef05d899eae0c9",
"B48_INDEPENDENT_QUALIFICATION_2026-12-02.json":"e8df31efd3a7018180bce6f22200395768a2bde722d18ebfec619323ec23742e",
"B49_INDEPENDENT_QUALIFICATION_2026-12-02.json":"bda4417f5eb5430bb533890b28e13088ce3f2f4645d6ce95df4cd7007d5af65e",
"B410_INDEPENDENT_QUALIFICATION_2026-12-03.json":"5c7c6f9adec6e56bd3780aea74b9948dbcb3b439b1af496d1a6a72dcc9ef8394",
"B411_INDEPENDENT_QUALIFICATION_2026-12-03.json":"51afbbce7fbc47058bd2386d6eac1d81b5312973ab13f74941bae90e4db78140",
"outputs/b411_2026-12-03/B411_INDEPENDENT_AUDIT.zip":"1cf9572b696a3afa540edd0f571c498fc3e327fa240896bb0fc4819a8f821481"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ck(v,m):
    if not v:raise ValueError(m)
def run(root,out):
    d=root/"case1/studies/SEEDExchange_StudyB_Integration_v1"
    sources={}
    def read(rel):
        raw=(d/rel).read_bytes();lf=raw.replace(b"\r\n",b"\n")
        ck(PINS[rel] in ({sha(raw),sha(lf),sha(lf.replace(b"\n",b"\r\n"))} if not rel.endswith(".zip") else {sha(raw)}),"Pinned source "+rel)
        sources[str((d/rel).relative_to(root))]={"checkout_sha256":sha(raw),"git_sha256":PINS[rel]}
        return raw
    def load(prefix):
        rel=next(k for k in PINS if k.startswith(prefix+"_") and k.endswith(".json"))
        return json.loads(read(rel))
    b46,b48,b49,b410,b411=[load(x) for x in ("B46","B48","B49","B410","B411")]
    b47=pd.read_csv(io.BytesIO(read("outputs/b47_annual_2026-12-01/B47_FACTORIAL_CONTRASTS.csv")))
    ck(b46["annual_records_verified"]==17520 and b46["changed_dispatch_hours"]==[7938,7939,7940],"B46 coverage")
    ck(len(b47)==12 and not b47.duplicated(["pair","metric"]).any(),"B47 factorial coverage")
    ck(b48["archives"]==18 and b48["hourly_rows"]==157680 and b48["ac_rows"]==1572 and b48["violations"]==34,"B48 coverage")
    for j,k,n in [(b49,"B49",87600),(b410,"B410",61320),(b411,"B411",35040)]:
        ck(j["status"]==k+"_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and j["annual_rows"]==n,"Annual qualification "+k)
        ck(j["new_AC"]==j["new_LP"]==0 and len(j["cases"])*8760==n,"Audit only "+k)
    with zipfile.ZipFile(io.BytesIO(read("outputs/b411_2026-12-03/B411_INDEPENDENT_AUDIT.zip"))) as z:
        ck(z.testzip() is None,"Audit ZIP CRC")
        ck(json.loads(z.read("audit_receipt.json"))==b411,"Archive receipt equality")
        for k,h in b411["output_sha256"].items():ck(sha(z.read(k))==h,"Audit table hash "+k)
    ck(not out.exists(),"Fresh output only");out.mkdir(parents=True)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"figure.dpi":150,"svg.fonttype":"none"})
    blue,orange,green,grey,red="#3274a1","#e1812c","#38916b","#8a9299","#a23d40"
    generated=[]
    def save(fig,name):
        if name[:2] not in {"87","91","92"}:
            plt.close(fig);return
        fig.tight_layout(rect=(0,0,1,.95))
        for ext in ("png","svg"):
            fn=out/(name+"."+ext);fig.savefig(fn,dpi=160,bbox_inches="tight");generated.append(fn.name)
        plt.close(fig)
    def grid(ax):
        ax.grid(axis="y",alpha=.22);ax.set_axisbelow(True)
    # 85: chronological correction; distinct reinforced alternatives.
    fig,ax=plt.subplots(1,2,figsize=(11,4.7))
    c=b46["cases"]
    for a,r in zip(ax,c):
        xx=np.arange(3)
        a.plot(xx,r["original_p_kw"],"o--",color=grey,label="Original dispatch")
        a.plot(xx,r["corrected_p_kw"],"o-",color=blue,label="Corrected dispatch")
        a.set_xticks(xx,["7938","7939","7940"]);a.set_xlabel("2025 hour index (zero-based)")
        a.set_title(r["option"]+" | severe N15 MST")
        a.text(.03,.04,f'Annual failures: {r["failed_hours"]}/8760\nVmin {r["min_voltage_pu"]:.5f} pu\nPeak transformer {r["peak_trafo_pct"]:.3f}%',transform=a.transAxes,va="bottom",fontsize=9,bbox=dict(facecolor="white",edgecolor="none",alpha=.95))
        a.set_ylim(0,5.6);grid(a)
    ax[0].set_ylabel("Inverter active power (kW)");ax[0].legend(loc="upper right",fontsize=8)
    fig.suptitle("B4.6 | Three-hour chronological correction after conditional reinforcement")
    save(fig,"85_reinforced_chronological_reserve")
    # 86: three selected factor strata, physical extrema not same hour.
    fig,axs=plt.subplots(1,3,figsize=(13,4.9))
    labels=["Reference","PF only","Route only","Combined"]
    for a,metric,ylabel in zip(axs,["failed_hours","min_voltage_pu","peak_trafo_pct"],["Failed hours / 8,760","Minimum LV voltage (pu)","Peak transformer loading (%)"]):
        for pair,label,col in [(13,"N10 MST",blue),(21,"N15 MST",orange),(23,"N15 STAR",green)]:
            row=b47[(b47.pair==pair)&(b47.metric==metric)].iloc[0]
            a.plot(range(4),row[["reference","pf","route","severe"]].astype(float),"o-",label=label,color=col)
        a.set_xticks(range(4),labels,rotation=25,ha="right");a.set_ylabel(ylabel);grid(a)
        if metric=="min_voltage_pu":a.axhline(.95,color=red,ls=":")
        if metric=="peak_trafo_pct":a.axhline(100,color=red,ls=":")
    axs[0].legend(fontsize=8,loc="upper left")
    fig.suptitle("B4.7 | Isolated power-factor and route-length sensitivities (fixed dispatch)")
    save(fig,"86_pf_route_factorial")
    # 87-88: selected sampled cases, energy-only outcomes separately.
    frame=pd.DataFrame(b48["cases"])
    frame["label"]=frame.run_id.str.split("_MIN_HIST_COST_PVBESS_").str[0].str.replace("_homes","",regex=False).str.replace("_"," ",regex=False)
    frame["rating"]=frame.run_id.str.extract(r"_(\d+)kVA$")[0].astype(int)
    names=list(dict.fromkeys(frame.label));xx=np.arange(len(names));width=.36
    fig,ax=plt.subplots(figsize=(11,5.4))
    for k,color,offset in [(5,blue,-width/2),(10,orange,width/2)]:
        f=frame[frame.rating.eq(k)].set_index("label").loc[names]
        y=100*f.passed/f.ac_rows
        ax.bar(xx+offset,y,width,color=color,label=f"{k} kVA")
        for j,(pct,pa,n) in enumerate(zip(y,f.passed,f.ac_rows)):ax.text(j+offset,pct+1,f"{pa}/{n}",ha="center",rotation=90,fontsize=8)
    ax.set_xticks(xx,names);ax.set_xlabel("Historical household configuration");ax.set_ylabel("Sampled AC points passing (%)");ax.set_ylim(0,124);ax.set_yticks(range(0,101,20));ax.legend(loc="lower center",bbox_to_anchor=(.5,1.01),ncol=2,frameon=False);grid(ax)
    fig.suptitle("B4.8 | Intermediate cohorts: sampled checks only, not annual AC feasibility")
    save(fig,"87_intermediate_sampled_ac")
    fig,axs=plt.subplots(2,2,figsize=(11,7.3),sharex=True)
    for a,metric,label in zip(axs.flat,["self_sufficiency_pct","curtailment_pct","annual_cost_per_house","physical_window_efc"],["Self-sufficiency (%)","DC curtailment (%)","Annual cost per household (USD)","Physical-window equivalent full cycles"]):
        for k,col,mark in [(5,blue,"o"),(10,orange,"x")]:
            f=frame[frame.rating.eq(k)].set_index("label").loc[names]
            a.scatter(xx,f[metric],color=col,marker=mark,label=f"{k} kVA")
        a.set_ylabel(label);grid(a);a.set_xticks(xx,names)
    axs[0,0].legend(loc="best",fontsize=8)
    fig.suptitle("B4.8 | Annual energy-only operation, selected fixed hardware; no infrastructure costs")
    save(fig,"88_intermediate_energy_operation")
    # 89: N12 all 10 cases, three metrics with clear shared labels.
    f=pd.DataFrame(b49["cases"])
    order=[f"D{d}_T{t}_{top}_{cond}" for d,t,top,cond in [(5,5,"STAR","REFERENCE"),(5,5,"STAR","SEVERE"),(5,5,"MST","REFERENCE"),(5,5,"MST","SEVERE"),(5,10,"MST","SEVERE"),(10,5,"MST","SEVERE"),(10,10,"STAR","REFERENCE"),(10,10,"STAR","SEVERE"),(10,10,"MST","REFERENCE"),(10,10,"MST","SEVERE")]]
    ck(set(order)==set(f.option),"N12 matrix")
    f=f.set_index("option").loc[order]
    def metrics(fig,axs,f,labels):
        x=np.arange(len(f));cols=[blue if n==5 else orange for n in f.network_rating_kva]
        for a,k,label in zip(axs,["failed_hours","min_voltage_pu","peak_trafo_pct"],["Failed hours","Min. LV voltage (pu)","Peak transformer (%)"]):
            if k=="failed_hours":
                a.bar(x,f[k],color=cols)
                for i,v in enumerate(f[k]):a.annotate(str(int(v)),(i,v),xytext=(0,3),textcoords="offset points",ha="center",fontsize=8)
                a.set_ylim(0,max(1,float(f[k].max()))*1.25+1)
            else:
                a.scatter(x,f[k],c=cols)
                a.axhline(.95 if k=="min_voltage_pu" else 100,color=red,ls=":")
            a.set_ylabel(label);grid(a);a.set_xticks(x,labels,rotation=32,ha="right")
        axs[-1].set_xlabel("D: dispatch-source rating; T: network rating (kVA)")
    fig,axs=plt.subplots(3,1,figsize=(12,8.5),sharex=True)
    metrics(fig,axs,f,[k.replace("_","\n",2).replace("_"," ") for k in order])
    fig.suptitle("B4.9 | N12: native and crossed annual cases; blue T5, orange T10")
    save(fig,"89_n12_annual_matrix")
    # 90: all native/crossed N11/13/14 severe cases; N14 STAR reference retained.
    f=pd.DataFrame(b410["cases"]+b411["cases"])
    order=[f"N{n}_D{d}_T{t}_{top}_SEVERE" for n,d,t,top in [(11,5,5,"MST"),(13,5,5,"MST"),(13,5,10,"MST"),(13,10,5,"MST"),(13,10,10,"MST"),(14,5,5,"STAR"),(14,10,10,"STAR"),(14,5,5,"MST"),(14,5,10,"MST"),(14,10,5,"MST"),(14,10,10,"MST")]]
    ck(set(order)==set(f.option),"N11/13/14 matrix")
    f=f.set_index("option").loc[order]
    fig,axs=plt.subplots(3,1,figsize=(13,8.5),sharex=True)
    metrics(fig,axs,f,[k.replace("_SEVERE","").replace("_","\n",2).replace("_"," ") for k in order])
    fig.suptitle("B4.10–B4.11 | Severe annual native and crossed cases; blue T5, orange T10")
    save(fig,"90_intermediate_annual_matrix")
    # 91: classification transitions; same-hour matching, exclude confounded native joint.
    f=pd.DataFrame(b411["contrasts"]);f=f[f.contrast.ne("native_joint_change")].copy()
    ck(len(f)==8,"Matched independent contrasts")
    fig,axs=plt.subplots(1,2,figsize=(12,5.4),sharex=True)
    for a,kind,title in zip(axs,["fixed_dispatch_rating","fixed_rating_dispatch"],["T5 to T10, fixed dispatch","D5 to D10, fixed rating"]):
        g=f[f.contrast.eq(kind)];y=np.arange(len(g))
        lab=[x.split("_")[0]+" | "+x.split("_")[1 if kind=="fixed_dispatch_rating" else 2] for x in g.old]
        a.barh(y,g.rescued,color=green,label="Rescued");a.barh(y,-g.lost,color=red,label="New failures")
        for i,(r,l) in enumerate(zip(g.rescued,g.lost)):
            a.text(r+2,i,str(r),va="center",fontsize=9)
            if l:a.text(-l-2,i,str(l),va="center",ha="right",fontsize=9)
        a.set_yticks(y,lab);a.invert_yaxis();a.axvline(0,color="black",lw=.8);a.set_title(title);a.set_xlim(-104,134);a.set_xlabel("Matched hours (new failures left)")
    axs[0].legend(loc="upper left",fontsize=8,framealpha=1)
    fig.suptitle("B4.11 | Separating transformer rating and dispatch effects")
    save(fig,"91_matched_hour_transitions")
    # 92: separate the nominal reference from actual solved totals.
    f=pd.DataFrame(b411["loss_components"]);x=np.arange(4)
    fig,axs=plt.subplots(1,2,figsize=(12,5.4),gridspec_kw={"width_ratios":[1.6,1]})
    a,b=axs
    a.bar(x,f.feeder_loss_kwh,color=blue,label="Feeder total")
    a.bar(x,f.transformer_loss_kwh,bottom=f.feeder_loss_kwh,color=orange,label="Transformer total")
    for i,v in enumerate(f.total_loss_kwh):a.text(i,v+18,f"{v:.1f}",ha="center",fontsize=9)
    labels=[v.replace("_MST_SEVERE","").replace("_"," ",1).replace("_","/") for v in f.option]
    a.set_xticks(x,labels,rotation=25,ha="right");a.set_ylabel("Annual energy (kWh)")
    a.set_title("Solved network loss components");a.set_ylim(0,1100)
    a.legend(loc="upper right",fontsize=8,framealpha=1);grid(a)
    refs=[262.8,525.6]
    b.bar([0,1],refs,color=grey,width=.52)
    for i,v in enumerate(refs):b.text(i,v+18,f"{v:.1f}",ha="center",fontsize=9)
    b.set_xticks([0,1],["T5 (30 W)","T10 (60 W)"])
    b.set_title("Nominal iron-loss reference")
    b.set_ylim(0,1100);b.set_ylabel("Rated-voltage reference (kWh/year)")
    b.text(.5,.91,"Not additive to solved totals",transform=b.transAxes,ha="center",fontsize=9)
    grid(b)
    fig.suptitle("B4.11 | Crossed cases: solved losses versus assumed nominal iron reference")
    save(fig,"92_crossed_loss_components")
    ck(len(generated)==6,"Expected three revised pairs")
    manifest={"status":"PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW","new_AC":0,"new_LP":0,"source_sha256":sources,"script_sha256":sha(Path(__file__).read_bytes()),"output_sha256":{n:sha((out/n).read_bytes()) for n in generated}}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("B_CLOSURE_FIGURE_MANIFEST "+json.dumps(manifest),flush=True)
    # Individual pair archives retain exact generated bytes and bounded trace transport.
    for stem in sorted({Path(n).stem for n in generated}):
        dest=out/(stem+".zip")
        with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
            for ext in ("png","svg"):z.write(out/(stem+"."+ext),stem+"."+ext)
        with zipfile.ZipFile(dest) as z:ck(z.testzip() is None,"Figure ZIP CRC")
        raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
        print(f"B_CLOSURE_FIGURE_ARCHIVE {stem} {sha(raw)} {len(raw)}",flush=True)
        for i,chunk in enumerate(chunks):print(f"B_CLOSURE_FIGURE_CHUNK {stem} {i+1}/{len(chunks)} {chunk}",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
