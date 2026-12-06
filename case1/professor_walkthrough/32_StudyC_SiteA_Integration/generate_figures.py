"""Stage 32: matched C1 evidence only. No AC/LP. Generate PNG/SVG and signed manifest."""
import hashlib, io, json, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[3]
BASE="case1/studies/architecture_comparison/"
COST=BASE+"c1_selected_cost_gate_2026-12-06/"
CHRON=BASE+"outputs/c1b_chronology_2026-12-06/pipeline_3160554848/"
PINS={
 COST+"matched_final_comparison.csv":"948173aa67c678e0d1144cf745ff773411a66bbbfeabb8a2b2e03acec098c185",
 COST+"route_quantity_comparison.csv":"08a058142a736f661b4704aacbfa569f808778974ae99c46c87267b5036f2498",
 CHRON+"change_ledger.csv":"71ab18f9cd78b5b47cbdb26e44289c94fc4fe0b52d359a8a6498647df38f55a4",
 CHRON+"summary.json":"7f79e5afc4c78e9b1e372abeec9285fa2fd237da46f45e8825284e2f7ea17d5f",
}
STEMS=("112_matched_voltage_envelopes","113_matched_energy_impacts","114_chronological_correction","115_infrastructure_cost_boundaries")
NAMES=tuple(s+"."+e for s in STEMS for e in ("png","svg"))
def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def source():
    raw={k:subprocess.check_output(["git","show","HEAD:"+k],cwd=ROOT) for k in PINS}
    for k,b in raw.items(): require(sha(b)==PINS[k],"Source SHA "+k)
    return raw
def run():
    raw=source()
    m=pd.read_csv(io.BytesIO(raw[COST+"matched_final_comparison.csv"]))
    r=pd.read_csv(io.BytesIO(raw[COST+"route_quantity_comparison.csv"]))
    l=pd.read_csv(io.BytesIO(raw[CHRON+"change_ledger.csv"]),parse_dates=["timestamp"])
    s=json.loads(raw[CHRON+"summary.json"])
    require(list(zip(m.condition,m.route))==[("PF98_L10",1.),("PF98_L10",1.6),("PF95_L16",1.),("PF95_L16",1.6)],"Matched scope")
    require((m["pass"]==8760).all() and len(r)==2 and len(l)==4,"Coverage")
    require(s["new_AC"]==s["new_LP"]==0 and s["reused_annual"]==8758 and s["reused_witness"]==2,"Closure evidence")
    require(s["old"]["pass_hours"]==8758 and s["corrected"]["pass_hours"]==8760 and s["soc_changed_hours"]==30,"Closure scope")
    require(np.allclose(m.c1b_import-m.c1a_import,m.delta_import,atol=1e-8,rtol=0),"Import identity")
    require(np.allclose(m.pv_penalty/m.spur_saving_m,m.spur_only_break_even_usd_per_m,atol=1e-8,rtol=0),"Break-even identity")
    require(np.allclose(r.c1b_spur_m+r.c1b_shared_extension_m+r.c1b_drops_m,r.c1b_full_m,atol=1e-7,rtol=0),"Route identity")
    require(abs(m.iloc[1].c1b_max-s["corrected"]["max_lv"])<1e-10,"Corrected maximum")
    require(np.allclose(m.c1b_loss-m.c1a_loss,m.delta_import,atol=0.1,rtol=0),"Loss/import comparison")
    out=ROOT/"remote-research"/"c1-figures"
    out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    labels=["Ref R1","Ref R1.6","Severe R1","Severe R1.6"]; x=np.arange(4); a="#63778a"; b="#278a80"; c="#d18b3b"
    def save(fig,name):
        fig.tight_layout(rect=(0,.04,1,.93))
        for e in ("png","svg"): fig.savefig(out/(name+"."+e),dpi=170,bbox_inches="tight")
        plt.close(fig)
    def grid(ax):
        ax.grid(axis="y",alpha=.22);ax.set_axisbelow(True)
    fig,ax=plt.subplots(1,2,figsize=(11,4.7),gridspec_kw={"width_ratios":[1.45,1]})
    for j,k,col in [(0,"c1a",a),(1,"c1b",b)]:
        yy=x+(j-.5)*.24
        ax[0].hlines(yy,m[k+"_min"],m[k+"_max"],color=col,lw=3,label=k.upper())
        ax[0].scatter(m[k+"_min"],yy,color=col,s=20);ax[0].scatter(m[k+"_max"],yy,color=col,s=20)
    for v in (.95,1.05):ax[0].axvline(v,color="#a23d40",ls="--",lw=1)
    for v in (.97,1.03):ax[0].axvline(v,color="gray",ls=":",lw=1)
    ax[0].set(yticks=x,yticklabels=labels,xlabel="Annual LV voltage envelope (pu)",xlim=(.945,1.055));ax[0].invert_yaxis();ax[0].legend(loc="lower center",fontsize=9)
    ax[1].bar(x,m.strict_out,color=b);ax[1].set(xticks=x,xticklabels=labels,ylabel="C1b hours outside 0.97–1.03 pu",ylim=(0,1500));ax[1].tick_params(axis="x",rotation=22);grid(ax[1])
    for i,v in enumerate(m.strict_out):ax[1].text(i,v+25,str(v),ha="center",fontsize=9)
    fig.suptitle("C1 | Matched annual voltage envelopes and strict-band sensitivity")
    fig.text(.5,.015,"Same eight homes, 27 panels, five battery modules, 8 kVA inverter; AAC 1/0. Selected planning cases only.",ha="center",fontsize=9)
    save(fig,STEMS[0])
    fig,ax=plt.subplots(1,3,figsize=(13,4.8))
    for j,key,lab in [(0,"import","Physical imports (kWh/year)"),(1,"loss","Network losses (kWh/year)")]:
        ax[j].bar(x-.18,m["c1a_"+key],.36,color=a,label="C1a");ax[j].bar(x+.18,m["c1b_"+key],.36,color=b,label="C1b")
        ax[j].set(ylabel=lab,xticks=x,xticklabels=labels);grid(ax[j]);ax[j].tick_params(axis="x",rotation=28)
    ax[0].legend(fontsize=9)
    ax[2].bar(x,m.reduction_pct,color=b);ax[2].set(ylim=(0,100),ylabel="C1b import reduction vs own load-only (%)",xticks=x,xticklabels=labels);ax[2].tick_params(axis="x",rotation=28);grid(ax[2])
    for i,v in enumerate(m.reduction_pct):ax[2].text(i,v+2,f"{v:.1f}",ha="center",fontsize=8)
    fig.suptitle("C1 | Physical imports, network losses and local generation benefit")
    fig.text(.5,.015,"Import reduction is not tariff savings or the energy-only self-sufficiency metric.",ha="center",fontsize=9)
    save(fig,STEMS[1])
    fig,ax=plt.subplots(1,2,figsize=(11,4.5))
    for j in range(2):
        u=l.iloc[j*2:j*2+2];h=(u.timestamp.iloc[1]-u.timestamp.iloc[0]).total_seconds()/3600
        y=u.soc_offset_kwh.iloc[0]*1000
        ax[0].step([-1,0,h,h+1],[0,y,0,0],where="post",label=u.timestamp.iloc[0].strftime("%d %b"),color=[a,b][j],lw=2)
        ax[1].bar(j-.18,-u.delta_ac_kw.iloc[0]*1000,.36,color=a,label="Night AC discharge reduction" if j==0 else None)
        ax[1].bar(j+.18,-u.delta_charge_dc_kw.iloc[1]*1000,.36,color=c,label="Later DC charge reduction" if j==0 else None)
    ax[0].set(xlabel="Hours after discharge adjustment",ylabel="Incremental stored energy (Wh)",ylim=(0,45));ax[0].legend();grid(ax[0])
    ax[1].set(xticks=[0,1],xticklabels=["11–12 May","1–2 Nov"],ylabel="Power reduction (W)",ylim=(0,50));ax[1].legend(fontsize=8);grid(ax[1])
    fig.suptitle("C1b.8 | Minimal chronological correction, 4 dispatch records")
    fig.text(.5,.015,"SOC offset reconstructed from signed change ledger; 2 exact AC witnesses replace 2 annual rows. Zero new AC/LP.",ha="center",fontsize=9)
    save(fig,STEMS[2])
    fig,ax=plt.subplots(1,2,figsize=(11,4.8))
    z=np.arange(2)
    ax[0].bar(z-.18,r.c1a_spur_m,.36,color=a,label="C1a spur")
    ax[0].bar(z+.18,r.c1b_spur_m,.36,color=b,label="C1b spur")
    ax[0].bar(z+.18,r.c1b_shared_extension_m,.36,bottom=r.c1b_spur_m,color=c,label="Proposed extension")
    ax[0].bar(z+.18,r.c1b_drops_m,.36,bottom=r.c1b_spur_m+r.c1b_shared_extension_m,color="#b7a89b",label="Household drops")
    ax[0].set(xticks=z,xticklabels=["Nominal","Stressed"],ylabel="Proposed route metres");ax[0].legend(fontsize=8);grid(ax[0])
    ax[1].bar(x,m.spur_only_break_even_usd_per_m,color=b)
    for i,v in enumerate(m.spur_only_break_even_usd_per_m):ax[1].text(i,v+.05,f"{v:.2f}",ha="center",fontsize=9)
    ax[1].set(xticks=x,xticklabels=labels,ylabel="Conditional break-even (USD/route m)",ylim=(0,3.6));ax[1].tick_params(axis="x",rotation=20);grid(ax[1])
    fig.suptitle("C1 | Full infrastructure versus incremental DER-only boundary")
    fig.text(.5,.015,"DER-only threshold assumes independently funded extensions, identical spur rates, historical $0.29/kWh, 25 years, 6%. Not installed prices.",ha="center",fontsize=8)
    save(fig,STEMS[3])
    rec={"status":"C1_FIGURES_GENERATED_PENDING_VISUAL_REVIEW","new_AC":0,"new_LP":0,"source_sha256":PINS,"script_sha256":sha(Path(__file__).read_bytes()),"output_sha256":{n:sha((out/n).read_bytes()) for n in NAMES}}
    (out/"figure_manifest.json").write_text(json.dumps(rec,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("C1_FIGURE_MANIFEST "+json.dumps(rec),flush=True)
if __name__=="__main__":run()
