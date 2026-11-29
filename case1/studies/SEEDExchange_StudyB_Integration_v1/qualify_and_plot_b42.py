"""Independent B4.2 compact qualification; no AC solves or LP.
Raw search probes remain in original job artifacts and are not independently replayed.
"""
import argparse,base64,json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from qualify_and_plot_b4 import HERE,load,parity,check,sha
KEY=["run_id","case_id","condition","layout","transformer_kva","hour_index"]
K=KEY+["placement"]
POL=["policy","q_ratio"]
D=["topology","condition","placement"]+POL
POLICIES=[("Q0",0.),("LOCAL_VOLT_VAR",.25),("LOCAL_VOLT_VAR",.48),("COORDINATED_Q",.25),("COORDINATED_Q",.48)]
LABELS=["Unity PF","Local .25","Local .48","Coordinated .25","Coordinated .48"]
PLACES=["head","middle","end"]
MET=["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw"]

def read_receipt(name):
    return json.loads((HERE/name).read_text(encoding="utf-8"))
def close(a,b,tol,msg):
    check(np.allclose(a,b,rtol=0,atol=tol,equal_nan=False),msg)
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--emit",action="store_true")
    x=a.parse_args()
    rec=read_receipt("B42_RUN_3129293138_RECEIPT.json")
    r=rec["report"]
    r4=read_receipt("B4_RUN_3127281806_RECEIPT.json")
    r41=read_receipt("B41_RUN_3129092070_RECEIPT.json")
    check(r["source_b4"]==r4["archive"]["sha256"] and r["source_b41"]==r41["archive"]["sha256"],"source linkage")
    check(r["output_hashes"]["plan.csv"]==rec["preflight"]["output_hashes"]["plan.csv"],"preflight signed plan")
    d=load(HERE/"outputs/b42_2026-11-29/B42_COMPACT.zip",rec["archive"]["sha256"],r,exclude=("q_probes.csv",))
    b4=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",r["source_b4"],r4["report"])
    b41=load(HERE/"outputs/b41_2026-11-29/B41_COMPACT.zip",r["source_b41"],r41["report"])
    p=d["plan.csv"];z=d["control_points.csv"];b=z[z.policy.eq("Q0")].copy()
    check(len(p)==171 and len(z)==2565 and len(b)==513,"counts")
    check(not p.duplicated(KEY).any() and not z.duplicated(K+POL).any(),"keys")
    check(z.groupby(K).size().eq(5).all() and b.groupby(KEY).placement.nunique().eq(3).all(),"paired coverage")
    check(set(map(tuple,z[POL].drop_duplicates().to_numpy()))==set(POLICIES),"policy coverage")
    check(p.groupby(KEY[:-1]).ngroups==72 and p.groupby(KEY[:-1]).size().le(4).all(),"bounded matrix")
    check(p.layout.eq("UNIFORM_AAC10").all(),"layout")
    h=b4["sampled_ac.csv"]
    source_cols=["topology","site_id","timestamp","inverter_p_kw","gross_kw","pf","route_factor"]
    m=p.merge(h[KEY+source_cols],on=KEY,validate="one_to_one",suffixes=("","_src"))
    check(len(m)==len(p),"signed head plan coverage")
    for c in ["topology","site_id","timestamp"]:check(m[c].equals(m[c+"_src"]),"plan "+c)
    for c in ["inverter_p_kw","gross_kw","pf","route_factor"]:close(m[c],m[c+"_src"],1e-10,"plan "+c)
    hw=b4["plan.csv"]
    m=p.merge(hw[["run_id","house_count","inverter_kva","panels"]],on="run_id",validate="many_to_one",suffixes=("","_src"))
    for c in ["house_count","inverter_kva"]:close(m[c],m[c+"_src"],1e-10,"hardware "+c)
    pvfile=HERE/"inputs/pv_availability_2025.csv"
    check(sha(pvfile.read_bytes())=="9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741","PV hash")
    pv=pd.read_csv(pvfile)
    ix=m.hour_index.to_numpy(int)
    close(m.pv_dc_available_kw,pv.pv_dc_kw_per_kwp.to_numpy()[ix]*m.panels*.435,1e-8,"PV hour")
    check(pd.to_datetime(m.timestamp).reset_index(drop=True).equals(pd.to_datetime(pv.timestamp_lst.iloc[ix]).reset_index(drop=True)),"PV clock")
    plan_cols=[c for c in p.columns if c not in KEY]
    m=z.merge(p,on=KEY,validate="many_to_one",suffixes=("","_src"))
    check(len(m)==len(z),"policy plan coverage")
    for c in plan_cols:
        if pd.api.types.is_numeric_dtype(m[c]):close(m[c],m[c+"_src"],1e-10,"policy "+c)
        else:check(m[c].equals(m[c+"_src"]),"policy "+c)
    h=h.copy();h["placement"]="head"
    remote=b41["placement_points.csv"]
    src=pd.concat([h,remote],ignore_index=True)
    m=b.merge(src[K+MET+["screen_pass","min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","all_lv_pass"]],on=K,validate="one_to_one",suffixes=("","_src"))
    check(len(m)==513 and b.converged.all(),"Q0 regression coverage")
    for c in MET:close(m[c],m[c+"_src"],1e-7,"Q0 "+c)
    check(m.screen_pass.astype(bool).equals(m.screen_pass_src.astype(bool)),"Q0 household parity")
    rr=m[m.placement.ne("head")]
    for c in ["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:close(rr[c],rr[c+"_src"],1e-7,"Q0 remote "+c)
    check(rr.all_lv_pass.astype(bool).equals(rr.all_lv_pass_src.astype(bool)),"Q0 remote classification")
    check(b.q_kvar.eq(0.).all(),"Q0")
    conv=z.converged
    v=z[conv]
    metric=MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","q_kvar"]
    check(np.isfinite(v[metric].to_numpy(float)).all(),"finite AC results")
    check((v.min_lv_voltage_pu<=v.min_voltage_pu+1e-9).all() and (v.max_lv_voltage_pu>=v.max_voltage_pu-1e-9).all(),"LV envelope")
    check((v.inverter_voltage_pu>=v.min_lv_voltage_pu-1e-9).all() and (v.inverter_voltage_pu<=v.max_lv_voltage_pu+1e-9).all(),"inverter envelope")
    def classify(low,high):
        return conv & (low>=.95-1e-8)&(high<=1.05+1e-8)&(z.trafo_loading_pct<=100+1e-6)&(z.line_loading_pct<=100+1e-6)&(z.pcc_p_kw>=-1e-6)
    electrical=classify(z.min_lv_voltage_pu,z.max_lv_voltage_pu)
    check(electrical.equals(z.all_lv_pass),"strict electrical classification")
    check(classify(v.min_voltage_pu.reindex(z.index),v.max_voltage_pu.reindex(z.index))[conv].equals(z.loc[conv,"screen_pass"].astype(bool)),"household classification")
    bal=v.pcc_p_kw-v.gross_kw+v.inverter_p_kw-v.loss_kw
    check(bal.abs().max()<.002,"balance")
    close(bal,v.balance_residual_kw,1e-9,"balance receipt")
    cap=np.minimum(z.q_ratio*z.inverter_kva,np.sqrt(np.maximum(0,z.inverter_kva**2-z.inverter_p_kw**2)))
    cap=np.where(z.pv_dc_available_kw<=1e-6,0.,cap)
    close(cap,z.q_capability_kvar,1e-8,"capability")
    measured=z[z.q_kvar.notna()]
    check((measured.q_kvar.abs()<=measured.q_capability_kvar+1e-7).all(),"Q ratio")
    check(((measured.inverter_p_kw**2+measured.q_kvar**2)<=measured.inverter_kva**2+1e-6).all(),"S circle")
    check(z.loc[z.pv_dc_available_kw.le(1e-6),"q_kvar"].abs().le(1e-9).all(),"zero solar Q off")
    policy=electrical & (~z.policy.eq("LOCAL_VOLT_VAR") | z.controller_complete)
    check(policy.equals(z.policy_pass),"policy classification")
    # Independent local equilibrium residual on successful, positive-capability points.
    local=z[z.policy.eq("LOCAL_VOLT_VAR")&z.controller_complete&z.q_capability_kvar.gt(1e-9)]
    u=local.inverter_voltage_pu.to_numpy(float);c=local.q_capability_kvar.to_numpy(float)
    target=np.select([u<=.96,u<.99,u<=1.01,u<1.04],[c,c*(.99-u)/.03,0.,-c*(u-1.01)/.03],default=-c)
    check(np.max(np.abs(target-local.q_kvar.to_numpy(float)))<=.003+1e-8,"local Q(U) residual")
    m=z.merge(b[K+["all_lv_pass"]],on=K,validate="many_to_one",suffixes=("","_base"))
    check(len(m)==len(z) and m.baseline_all_lv_pass.equals(m.all_lv_pass_base),"baseline linkage")
    out=np.select([z.baseline_all_lv_pass&policy,~z.baseline_all_lv_pass&policy,z.baseline_all_lv_pass&~policy],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    check(np.array_equal(out,z.outcome),"outcome")
    check(not ((z.policy.eq("COORDINATED_Q"))&(z.outcome.eq("LOST"))).any(),"coordinated Q0 retention")
    summary=z.groupby(D).agg(points=("all_lv_pass","size"),passes=("policy_pass","sum"),electrical_passes=("all_lv_pass","sum"),converged=("converged","sum"),controller_complete=("controller_complete","sum")).reset_index()
    outcomes=z.groupby(D+["outcome"]).size().rename("points").reset_index()
    parity(summary,d["control_summary.csv"],D);parity(summary,pd.DataFrame(r["summary"]),D)
    parity(outcomes,d["paired_outcomes.csv"],D+["outcome"]);parity(outcomes,pd.DataFrame(r["outcomes"]),D+["outcome"])
    z=z.copy()
    z["solar_state"]=np.where(z.pv_dc_available_kw>1e-6,"Positive solar","Zero solar")
    flags=["under_voltage","over_voltage","trafo_overload","line_overload","reverse_export","ac_or_controller_failure"]
    for c,expr in zip(flags,[z.min_lv_voltage_pu<.95-1e-8,z.max_lv_voltage_pu>1.05+1e-8,z.trafo_loading_pct>100+1e-6,z.line_loading_pct>100+1e-6,z.pcc_p_kw< -1e-6,~z.converged| (z.policy.eq("LOCAL_VOLT_VAR")&~z.controller_complete)]):z[c]=expr
    failures=z.groupby(POL+["solar_state","placement"])[flags].sum().reset_index()
    status=z.groupby(POL+["controller_status"]).size().rename("points").reset_index()
    ratios=z[z.policy.eq("COORDINATED_Q")].pivot(index=K,columns="q_ratio",values="policy_pass")
    check(len(ratios)==513 and not ratios.isna().any().any(),"Q ratio paired coverage")
    comparison=dict(both=int((ratios[.25]&ratios[.48]).sum()),only_025=int((ratios[.25]&~ratios[.48]).sum()),only_048=int((~ratios[.25]&ratios[.48]).sum()),neither=int((~ratios[.25]&~ratios[.48]).sum()))
    totals=z.groupby(POL).agg(points=("policy_pass","size"),passes=("policy_pass","sum"),converged=("converged","sum"),controller_complete=("controller_complete","sum")).reset_index()
    solar=z.groupby(POL+["solar_state"]).agg(points=("policy_pass","size"),passes=("policy_pass","sum")).reset_index()
    x.out.mkdir(parents=True,exist_ok=False)
    for name,obj in [("qualified_summary",summary),("qualified_outcomes",outcomes),("constraint_flags",failures),("controller_status",status),("solar_state_summary",solar)]:obj.to_csv(x.out/(name+".csv"),index=False)
    plt.rcParams.update({"font.size":10,"svg.hashsalt":"B42","axes.spines.top":False,"axes.spines.right":False})
    files=[]
    def save(fig,name):
        for ext in ["png","svg"]:
            f=x.out/(name+"."+ext);fig.savefig(f,dpi=160,bbox_inches="tight",metadata={"Date":None} if ext=="svg" else None);files.append(dict(name=f.name,size=f.stat().st_size,sha256=sha(f.read_bytes())))
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5),layout="constrained")
    for i,place in enumerate(PLACES):
        v=z[z.placement.eq(place)].groupby(POL).policy_pass.mean()
        ax.bar(np.arange(5)+(i-1)*.25,[100*v.loc[k] for k in POLICIES],.25,label=place.title())
    ax.set(xticks=range(5),xticklabels=LABELS,ylabel="Successful sampled points (%)",ylim=(0,110));ax.legend()
    ax.set_title("B4.2 | Fixed-P control effectiveness by inverter placement")
    save(fig,"72_control_feasibility")
    fig,ax=plt.subplots(figsize=(10,5),layout="constrained")
    w=z.groupby(POL+["outcome"]).size().unstack(fill_value=0);bot=np.zeros(5)
    for c,color in [("BOTH_PASS","#4477AA"),("RESCUED","#228833"),("LOST","#CC6677"),("NEITHER","#999999")]:
        vals=np.array([w.loc[k,c] if c in w else 0 for k in POLICIES]);ax.bar(range(5),vals,bottom=bot,label=c.replace("_"," ").title(),color=color);bot+=vals
    ax.set(xticks=range(5),xticklabels=LABELS,ylabel="Matched operating points");ax.legend(loc="upper left",bbox_to_anchor=(1,1))
    ax.set_title("B4.2 | Paired outcomes relative to Q=0")
    save(fig,"73_control_paired_outcomes")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained",sharey=True)
    for ax,state in zip(axs,["Positive solar","Zero solar"]):
        u=solar[solar.solar_state.eq(state)].set_index(POL)
        ax.bar(range(5),[u.loc[k,"points"]-u.loc[k,"passes"] for k in POLICIES])
        ax.set(title=state,xticks=range(5),xticklabels=LABELS,ylabel="Failed policy points");ax.tick_params(axis="x",labelrotation=25)
    fig.suptitle("B4.2 | Remaining sampled failures by solar-availability state")
    save(fig,"74_control_solar_state_failures")
    fig,axs=plt.subplots(1,2,figsize=(11,4.7),layout="constrained",sharey=True)
    for ax,ratio in zip(axs,[.25,.48]):
        u=z[z.q_ratio.eq(ratio)&z.policy.eq("COORDINATED_Q")&z.pv_dc_available_kw.gt(1e-6)]
        for place in PLACES:
            q=u[u.placement.eq(place)];ax.scatter(q.inverter_p_kw,q.q_kvar,s=18,alpha=.55,label=place.title())
        ax.axhline(0,color="gray",linewidth=.8)
        ax.set(title=f"Q ratio {ratio}",xlabel="Fixed inverter active power (kW)",ylabel="Selected reactive power (kVAr)")
    axs[1].legend();fig.suptitle("B4.2 | Coordinated Q effort at positive solar availability")
    save(fig,"75_control_q_effort")
    report=dict(status="QUALIFIED_B42_COMPACT_ONLY",source_sha256=rec["archive"]["sha256"],points=len(z),baseline_replays=len(b),new_AC_solves=0,new_LP_solves=0,raw_probe_rows_independently_read=0,raw_probe_rows_reported=r["recorded_nonzero_probe_attempts"],max_balance_residual_kw=float(bal.abs().max()),max_local_residual_kvar=float(np.max(np.abs(target-local.q_kvar.to_numpy(float)))),totals=totals.to_dict("records"),solar_state=solar.to_dict("records"),ratio_overlap=comparison,status_counts=status.to_dict("records"),outcomes=outcomes.to_dict("records"),constraint_flags=failures.to_dict("records"),output_hashes={f.name:sha(f.read_bytes()) for f in x.out.glob("*.csv")},files=files)
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B42_QUAL_REPORT_JSON "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    if x.emit:
        for f in files:
            b=base64.b64encode((x.out/f["name"]).read_bytes()).decode();n=(len(b)+3999)//4000
            for i in range(n):print(f"B42_FIG_BYTES|{f['name']}|{i}|{n}|"+b[i*4000:(i+1)*4000],flush=True)

if __name__=="__main__":main()
