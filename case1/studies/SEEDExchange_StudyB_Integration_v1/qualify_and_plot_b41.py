"""Independent B4.1 archive qualification and figures; no new AC or LP."""
from pathlib import Path
import argparse,base64,hashlib,json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from qualify_and_plot_b4 import load,parity,check,sha
HERE=Path(__file__).resolve().parent
def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);a.add_argument("--emit",action="store_true");x=a.parse_args()
    rec=json.loads((HERE/"B41_RUN_3129092070_RECEIPT.json").read_text(encoding="utf-8"));r=rec["report"]
    d=load(HERE/"outputs/b41_2026-11-29/B41_COMPACT.zip",rec["archive"]["sha256"],r)
    b=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"))
    check(r["source_sha256"]==b["archive"]["sha256"],"source identity")
    z=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",b["archive"]["sha256"],b["report"])["sampled_ac.csv"]
    p=d["placement_points.csv"];h=d["head_regression.csv"];loc=d["placement_locations.csv"]
    k=["run_id","case_id","condition","layout","transformer_kva","hour_index"];dims=k[:-1]
    check(len(z)==5432 and len(p)==10864 and len(h)==252 and len(loc)==504,"coverage")
    check(not p.duplicated(k+["placement"]).any() and not h.duplicated(dims).any() and not loc.duplicated(dims+["placement"]).any(),"keys")
    check(set(p.placement)=={"middle","end"} and p.groupby(k).size().eq(2).all(),"paired placements")
    cols=["site_id","topology","timestamp","inverter_p_kw","gross_kw","pf","route_factor","inverter_q_kvar","screen_pass","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","loss_kw","pcc_p_kw","pcc_q_kvar"]
    q=p.merge(z[k+cols],on=k,validate="many_to_one",suffixes=("","_head"))
    check(len(q)==len(p),"baseline coverage")
    for c in ["site_id","topology","timestamp"]:check(q[c].equals(q[c+"_head"]),"identity "+c)
    for c in ["inverter_p_kw","gross_kw","pf","route_factor","inverter_q_kvar"]:check(np.allclose(q[c],q[c+"_head"],atol=1e-10,rtol=0),"input "+c)
    check(q.head_pass.equals(q.screen_pass_head),"head class")
    h2=h.merge(z,on=k,validate="one_to_one",suffixes=("","_head"));check(len(h2)==252,"head regression keys")
    for c in ["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw"]:check(np.allclose(h2[c],h2[c+"_head"],atol=1e-7,rtol=0),"head regression "+c)
    check(p.converged.all(),"convergence")
    v=(p.min_voltage_pu<.95-1e-8)|(p.max_voltage_pu>1.05+1e-8)
    th=(p.trafo_loading_pct>100+1e-6)|(p.line_loading_pct>100+1e-6)
    rev=p.pcc_p_kw< -1e-6
    check((p.screen_pass==~(v|th|rev)).all(),"classification")
    allv=(p.min_lv_voltage_pu<.95-1e-8)|(p.max_lv_voltage_pu>1.05+1e-8)
    check((p.all_lv_pass==(p.screen_pass&~allv)).all(),"LV classification")
    bal=p.pcc_p_kw-p.gross_kw+p.inverter_p_kw-p.loss_kw
    check(bal.abs().max()<.002 and np.allclose(bal,p.balance_residual_kw,atol=1e-9,rtol=0),"balance")
    check((p.min_lv_voltage_pu<=p.min_voltage_pu+1e-9).all() and (p.max_lv_voltage_pu>=p.max_voltage_pu-1e-9).all(),"LV envelope")
    check((p.inverter_voltage_pu>=p.min_lv_voltage_pu-1e-9).all() and (p.inverter_voltage_pu<=p.max_lv_voltage_pu+1e-9).all(),"inverter envelope")
    q["outcome"]=np.select([q.screen_pass_head&q.screen_pass,~q.screen_pass_head&q.screen_pass,q.screen_pass_head&~q.screen_pass],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    check(q.outcome.equals(p.outcome),"outcome parity")
    dims2=["placement","topology","condition","layout","transformer_kva"]
    s=p.groupby(dims2).agg(points=("screen_pass","size"),converged=("converged","sum"),passed=("screen_pass","sum"),all_lv_pass=("all_lv_pass","sum")).reset_index()
    parity(s,d["placement_summary.csv"],dims2)
    o=q.groupby(["placement","topology","condition","outcome"]).size().unstack(fill_value=0).reset_index()
    parity(o,d["paired_summary.csv"],["placement","topology","condition"])
    q["under_voltage"]=p.min_lv_voltage_pu<.95-1e-8;q["over_voltage"]=p.max_lv_voltage_pu>1.05+1e-8
    q["trafo_overload"]=p.trafo_loading_pct>100+1e-6;q["line_overload"]=p.line_loading_pct>100+1e-6;q["reverse_export"]=rev
    for c in ["min_voltage_pu","max_voltage_pu","loss_kw","trafo_loading_pct","line_loading_pct"]:q["delta_"+c]=q[c]-q[c+"_head"]
    fcols=["under_voltage","over_voltage","trafo_overload","line_overload","reverse_export"]
    fs=q.groupby(["placement","topology","condition"])[fcols].sum().reset_index()
    x.out.mkdir(parents=True,exist_ok=False)
    for n,t in [("qualified_placement",q),("qualified_summary",s),("qualified_outcomes",o),("constraint_flags",fs)]:t.to_csv(x.out/(n+".csv"),index=False)
    plt.rcParams.update({"font.size":10,"svg.hashsalt":"B41","axes.spines.top":False,"axes.spines.right":False})
    files=[]
    def save(fig,name):
        for ext in ["png","svg"]:
            f=x.out/(name+"."+ext);fig.savefig(f,dpi=160,bbox_inches="tight",metadata={"Date":None} if ext=="svg" else None);files.append(dict(name=f.name,size=f.stat().st_size,sha256=sha(f.read_bytes())))
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5),layout="constrained")
    groups=[(t,c) for t in ["STAR","MST"] for c in ["REFERENCE","SEVERE"]]
    for i,place in enumerate(["head","middle","end"]):
        vals=[]
        for t,c in groups:
            u=z[(z.topology==t)&(z.condition==c)] if place=="head" else p[(p.topology==t)&(p.condition==c)&(p.placement==place)]
            vals.append(100*u.screen_pass.mean())
        ax.bar(np.arange(4)+(i-1)*.25,vals,.25,label=place.title())
    ax.set(xticks=range(4),xticklabels=[f"{t} | {c.title()}" for t,c in groups],ylabel="Sampled points passing (%)",ylim=(0,110));ax.legend();ax.set_title("B4.1 | Matched inverter placement; household-voltage criterion");save(fig,"68_placement_feasibility")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained",sharey=True)
    for ax,place in zip(axs,["middle","end"]):
        u=o[o.placement.eq(place)].set_index(["topology","condition"]).loc[groups];bot=np.zeros(4)
        for c in ["BOTH_PASS","RESCUED","LOST","NEITHER"]:
            vals=u[c].to_numpy() if c in u else np.zeros(4);ax.bar(range(4),vals,bottom=bot,label=c.replace("_"," ").title());bot+=vals
        ax.set(title=place.title(),xticks=range(4),xticklabels=[f"{t}\\n{c.title()}" for t,c in groups],ylabel="Matched points")
    axs[1].legend(fontsize=8);fig.suptitle("B4.1 | Recovered and lost operating points relative to head");save(fig,"69_placement_paired_outcomes")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained")
    for ax,place in zip(axs,["middle","end"]):
        u=fs[fs.placement.eq(place)].set_index(["topology","condition"]).loc[groups]
        for i,c in enumerate(fcols):ax.bar(np.arange(4)+(i-2)*.16,u[c],.16,label=c.replace("_"," ").title())
        ax.set(title=place.title(),xticks=range(4),xticklabels=[f"{t}\\n{c.title()}" for t,c in groups],ylabel="Violating sampled points")
    axs[1].legend(fontsize=8);fig.suptitle("B4.1 | Remaining constraints, overlapping flags; all LV buses");save(fig,"70_placement_constraint_flags")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained")
    for ax,place in zip(axs,["middle","end"]):
        u=q[q.placement.eq(place)]
        for t in ["STAR","MST"]:
            v=u[u.topology.eq(t)];ax.scatter(v.inverter_p_kw,v.inverter_voltage_pu,s=8,alpha=.25,label=t)
        ax.axhline(.95,color="gray",linestyle="--");ax.axhline(1.05,color="gray",linestyle="--");ax.set(title=place.title(),xlabel="Fixed inverter active power (kW)",ylabel="Inverter voltage (pu)");ax.legend()
    fig.suptitle("B4.1 | Inverter terminal voltage under fixed active power");save(fig,"71_inverter_terminal_voltage")
    report=dict(status="QUALIFIED_B41",source_sha256=rec["archive"]["sha256"],new_AC_solves=0,new_LP_solves=0,points=len(p),head_regressions=len(h),max_balance_residual_kw=float(bal.abs().max()),outcomes=o.to_dict("records"),constraint_flags=fs.to_dict("records"),placement_totals=p.groupby("placement")[["screen_pass","all_lv_pass"]].sum().reset_index().to_dict("records"),output_hashes={f.name:sha(f.read_bytes()) for f in x.out.glob("*.csv")},files=files)
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8");print("B41_QUAL_REPORT_JSON "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    if x.emit:
        for f in files:
            b=base64.b64encode((x.out/f["name"]).read_bytes()).decode();n=(len(b)+3999)//4000
            for i in range(n):print(f"B41_FIG_BYTES|{f['name']}|{i}|{n}|"+b[i*4000:(i+1)*4000],flush=True)
if __name__=="__main__":main()
