"""Read-only B4 compact evidence qualification and Python figures.
Full annual trajectory requalification requires the original job artifact.
"""
from pathlib import Path
import argparse,base64,hashlib,io,json,zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent
def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def load(path,digest,report,prefix="",exclude=()):
    check(sha(path.read_bytes())==digest,"archive hash "+path.name)
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"CRC")
        check(json.loads(z.read(prefix+"manifest.json"))==report,"manifest")
        d={}
        for n,h in report["output_hashes"].items():
            if n in exclude or n.endswith("_hourly.csv"):continue
            b=z.read(prefix+n);check(sha(b)==h,"table "+n);d[n]=pd.read_csv(io.BytesIO(b))
    return d
def parity(a,b,keys):
    m=a.merge(b,on=keys,suffixes=("_a","_b"),validate="one_to_one")
    check(len(m)==len(a)==len(b),"coverage")
    for c in set(a)&set(b)-set(keys):
        if c in keys:continue
        x,y=m[c+"_a"],m[c+"_b"]
        if pd.api.types.is_numeric_dtype(x) and not pd.api.types.is_bool_dtype(x):
            check(np.allclose(x,y,rtol=1e-10,atol=1e-8,equal_nan=True),"parity "+c)
        else:check(x.fillna("").astype(str).equals(y.fillna("").astype(str)),"parity "+c)
def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);a.add_argument("--emit",action="store_true");x=a.parse_args()
    receipt=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"));r=receipt["report"]
    d=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",receipt["archive"]["sha256"],r)
    plan=d["plan.csv"];s=d["dispatch_summary.csv"];z=d["sampled_ac.csv"];hours=d["sampled_hours.csv"]
    parity(plan,pd.DataFrame(receipt["preflight"]["plan"]),["run_id"]);parity(s,pd.DataFrame(r["dispatch_summary"]),["run_id"])
    check(len(plan)==len(s)==r["LP_attempts"]==r["LP_optimal"]==18 and len(z)==r["sampled_AC_solves"]==5432,"counts")
    check(set(plan.run_id)==set(s.run_id)==set(z.run_id)==set(hours.run_id),"run identity")
    check(not hours.duplicated(["run_id","hour_index"]).any() and len(hours)==388,"sample hours")
    key=["run_id","hour_index","topology","condition","layout"]
    check(not z.duplicated(key).any() and z.groupby(["run_id","hour_index"]).size().eq(14).all(),"matrix")
    check(set(map(tuple,z[["run_id","hour_index"]].drop_duplicates().to_numpy()))==set(map(tuple,hours[["run_id","hour_index"]].to_numpy())),"hour coverage")
    for col in ["gross_kw","inverter_p_kw","timestamp"]:
        check(z.groupby(["run_id","hour_index"])[col].nunique().eq(1).all(),"matched "+col)
    check(z.inverter_q_kvar.eq(0).all() and z.converged.all(),"Q and convergence")
    check(z.loc[z.condition.eq("REFERENCE"),"pf"].eq(.98).all() and z.loc[z.condition.eq("SEVERE"),"pf"].eq(.95).all(),"PF")
    check(z.loc[z.condition.eq("REFERENCE"),"route_factor"].eq(1).all() and z.loc[z.condition.eq("SEVERE"),"route_factor"].eq(1.6).all(),"route")
    v=(z.min_voltage_pu<.95-1e-8)|(z.max_voltage_pu>1.05+1e-8)
    th=(z.trafo_loading_pct>100+1e-6)|(z.line_loading_pct>100+1e-6)
    rev=z.pcc_p_kw< -1e-6
    check((z.screen_pass==~(v|th|rev)).all() and int(z.screen_pass.sum())==r["passed"],"screen")
    bal=z.pcc_p_kw-z.gross_kw+z.inverter_p_kw-z.loss_kw
    check(np.max(np.abs(bal))<.002 and np.allclose(bal,z.balance_residual_kw,atol=1e-9,rtol=0),"balance")
    check(np.isfinite(z[["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","loss_kw"]]).all().all(),"finite")
    z["voltage_violation"]=v;z["thermal_violation"]=th;z["reverse_violation"]=rev
    z["failure_class"]=np.select([rev,v&th,v,th],["REVERSE","BOTH","VOLTAGE_ONLY","THERMAL_ONLY"],default="PASS")
    # Annual summary checks, not a substitute for raw trajectory inspection.
    ds=plan.merge(s,on="run_id",validate="one_to_one")
    check(np.allclose(ds.demand_kwh,1898*ds.house_count) and np.allclose(ds.self_sufficiency_pct,100*(1-ds.imports_kwh/ds.demand_kwh)),"annual summary")
    check(np.allclose(ds.annual_energy_equipment_usd,ds.annual_equipment_usd+.29*ds.imports_kwh),"cost")
    check(np.allclose(ds.available_dc_kwh,ds.panels*.435*1214.311343047495),"PV availability")
    check(np.allclose(ds.discharge_dc_kwh,.95*ds.charge_dc_kwh,atol=1e-5,rtol=0),"annual cyclic energy")
    check(np.allclose(ds.physical_window_efc,ds.discharge_dc_kwh/np.sqrt(.95)/(4.096*ds.battery_modules)),"cycles")
    check(ds.min_physical_soc.ge(.2-1e-8).all() and ds.max_physical_soc.le(1+1e-8).all(),"SOC")
    for row in ds.itertuples():check(row.trajectory_sha256==r["output_hashes"][row.run_id+"_hourly.csv"],"trajectory receipt")
    # Recover B31 load-only points from original signed archives; no AC rerun.
    b31r=json.loads((HERE/"B31_RUN_3127147250_RECEIPT.json").read_text(encoding="utf-8"));r31=b31r["report"]
    b31=load(HERE/"outputs/b31_2026-11-28/B31_NUMERICAL_TABLES.zip",b31r["archive"]["sha256"],r31,exclude=("logical_screen.csv",))
    r3=json.loads((HERE/"B3_COMPLETE_3124340971_RECEIPT.json").read_text(encoding="utf-8"))["report"]
    b3=load(HERE/"outputs/b3_qualified_2026-11-27/B3_SIGNED_NUMERICAL_TABLES.zip",r31["source_archive_sha256"],r3,"b3/")
    old=b3["sampled_ac.csv"].copy();old["layout"]=old.conductor.map({"AAC 4":"UNIFORM_AAC4","AAC 1/0":"UNIFORM_AAC10"});old=old.drop(columns="conductor")
    gross=pd.concat([old,b31["new_ac.csv"]],ignore_index=True)
    gross=gross[~(gross.topology.eq("STAR")&gross.layout.eq("SHARED_AAC10_LEAF_AAC4"))]
    k=["site_id","case_id","topology","condition","layout","transformer_kva","hour_index"]
    check(not gross.duplicated(k).any(),"baseline keys")
    cols=["timestamp","gross_kw","converged","screen_pass","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","loss_kw"]
    paired=z.merge(gross[k+cols],on=k,how="inner",suffixes=("_der","_gross"),validate="many_to_one")
    expected=hours[hours.reasons.str.contains("B3_CRITICAL")][["run_id","hour_index"]]
    check(len(paired)==14*len(expected),"B3 matched coverage")
    check(np.allclose(paired.gross_kw_der,paired.gross_kw_gross,atol=1e-9,rtol=0),"load parity")
    check(pd.to_datetime(paired.timestamp_der).equals(pd.to_datetime(paired.timestamp_gross)),"clock parity")
    paired["outcome"]=np.select([paired.screen_pass_gross&paired.screen_pass_der,~paired.screen_pass_gross&paired.screen_pass_der,paired.screen_pass_gross&~paired.screen_pass_der],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    for c in ["min_voltage_pu","trafo_loading_pct","line_loading_pct","loss_kw"]:paired["delta_"+c]=(paired[c+"_der"]-paired[c+"_gross"]).where(paired.converged_gross&paired.converged_der)
    dims=["run_id","topology","condition","layout","transformer_kva"]
    summ=z.groupby(dims).agg(points=("screen_pass","size"),passes=("screen_pass","sum"),voltage=("voltage_violation","sum"),thermal=("thermal_violation","sum"),reverse=("reverse_violation","sum"),min_v=("min_voltage_pu","min"),peak_trafo=("trafo_loading_pct","max"),peak_line=("line_loading_pct","max")).reset_index()
    summ["all_pass"]=summ.points.eq(summ.passes)
    ps=paired.groupby(dims+["outcome"]).size().unstack(fill_value=0).reset_index()
    # Rating isolation on common hours; exact same instantaneous P only.
    j=["site_id","case_id","topology","condition","layout","hour_index"]
    zz=z.merge(plan[["run_id","role","house_count"]],on="run_id",validate="many_to_one")
    j+=["role","house_count"]
    rating=zz[zz.transformer_kva.eq(5)].merge(zz[zz.transformer_kva.eq(10)],on=j,suffixes=("_5","_10"),validate="one_to_one")
    rating["same_p"]=np.isclose(rating.inverter_p_kw_5,rating.inverter_p_kw_10,atol=1e-9,rtol=0)
    # Figures from independently checked tables, not invented data.
    x.out.mkdir(parents=True,exist_ok=False)
    for n,t in [("annual_summary",ds),("sampled_summary",summ),("matched_gross_der",paired),("matched_summary",ps),("rating_common_hours",rating)]:t.to_csv(x.out/(n+".csv"),index=False)
    plt.rcParams.update({"font.size":10,"svg.hashsalt":"B4Q","axes.spines.top":False,"axes.spines.right":False})
    files=[]
    def save(fig,name):
        for ext in ["png","svg"]:
            f=x.out/(name+"."+ext);fig.savefig(f,dpi=160,bbox_inches="tight",metadata={"Date":None} if ext=="svg" else None);files.append(dict(name=f.name,size=f.stat().st_size,sha256=sha(f.read_bytes())))
        plt.close(fig)
    roles=["MIN_HIST_COST_PVBESS","HIGH_HIST_SS_PVBESS","BATTERY_ALTERNATIVE"];labels=["Cost reference","High SS","Battery alternative"]
    a=ds[ds.transformer_kva.eq(5)]
    fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for ax,n in zip(axs,[5,10,15]):
        t=a[a.house_count.eq(n)]
        for role,label in zip(roles,labels):
            q=t[t.role.eq(role)];ax.scatter(q.self_sufficiency_pct,q.annual_energy_equipment_usd,s=55,label=label)
        ax.set(title=f"{n} households",xlabel="Self-sufficiency (%)",ylabel="Annual equipment + imports (USD)")
    axs[0].legend(fontsize=8);fig.suptitle("B4 | Initial energy-only trade-offs; no AC loss or network cost");save(fig,"64_initial_energy_cost_tradeoff")
    fig,axs=plt.subplots(1,2,figsize=(11,4.8),layout="constrained")
    for i,(role,label) in enumerate(zip(roles,labels)):
        t=a[a.role.eq(role)].sort_values("house_count");xx=np.arange(3)+(i-1)*.25
        axs[0].bar(xx,100*t.curtailed_dc_kwh/t.available_dc_kwh,.25,label=label)
        axs[1].bar(xx,t.physical_window_efc,.25,label=label)
    for ax,y in zip(axs,["DC curtailment (% available)","Physical-window equivalent full cycles"]):ax.set(xticks=range(3),xticklabels=[5,10,15],xlabel="Households",ylabel=y)
    axs[0].legend(fontsize=8);fig.suptitle("B4 | Battery use and curtailment, annual energy model");save(fig,"65_battery_use_and_curtailment")
    t=zz.groupby(["topology","condition","transformer_kva","layout"]).screen_pass.agg(["sum","size"]).reset_index()
    fig,axs=plt.subplots(2,2,figsize=(11,7),layout="constrained",sharey=True)
    for ax,(tp,c) in zip(axs.flat,[(tp,c) for tp in ["STAR","MST"] for c in ["REFERENCE","SEVERE"]]):
        sub=t[(t.topology==tp)&(t.condition==c)];ls=["UNIFORM_AAC4","UNIFORM_AAC2","UNIFORM_AAC10"]+(["SHARED_AAC10_LEAF_AAC4"] if tp=="MST" else [])
        for i,kva in enumerate([5,10]):
            q=sub[sub.transformer_kva.eq(kva)].set_index("layout").loc[ls];ax.bar(np.arange(len(ls))+(i-.5)*.35,100*q["sum"]/q["size"],.35,label=f"{kva} kVA")
        ax.set(title=f"{tp} | {c.title()}",xticks=range(len(ls)),xticklabels=["AAC 4","AAC 2","AAC 1/0"]+(["Mixed"] if tp=="MST" else []),ylabel="Sampled points passing (%)",ylim=(0,105));ax.legend()
    fig.suptitle("B4 | Sampled DER-enabled feasibility; schedules can differ across ratings");save(fig,"66_sampled_der_feasibility")
    fig,axs=plt.subplots(1,2,figsize=(10,4.8),layout="constrained",sharey=True)
    for ax,c in zip(axs,["REFERENCE","SEVERE"]):
        q=paired[paired.condition.eq(c)].groupby(["topology","outcome"]).size().unstack(fill_value=0).reindex(["STAR","MST"])
        bot=np.zeros(2)
        for k in ["BOTH_PASS","RESCUED","LOST","NEITHER"]:
            vals=q[k].to_numpy() if k in q else np.zeros(2);ax.bar([0,1],vals,bottom=bot,label=k.replace("_"," ").title());bot+=vals
        ax.set(xticks=[0,1],xticklabels=["STAR","MST"],title=c.title(),ylabel="Matched sampled points")
    axs[1].legend(fontsize=8);fig.suptitle("B4 | Same site/hour load-only versus PV/BESS");save(fig,"67_matched_gross_der_outcomes")
    report=dict(status="QUALIFIED_B4_COMPACT_ONLY",annual_trajectory_files_independently_read=0,logical_runs=len(ds),sampled_ac=len(z),passed=int(z.screen_pass.sum()),failure_counts={str(k):int(v) for k,v in z.failure_class.value_counts().items()},matched_gross_points=len(paired),matched_outcomes={str(k):int(v) for k,v in paired.outcome.value_counts().items()},matched_by_topology=[dict(topology=tp,condition=c,points=len(t),outcomes={str(k):int(v) for k,v in t.outcome.value_counts().items()}) for (tp,c),t in paired.groupby(["topology","condition"])],rating_common_points=len(rating),rating_exact_p_points=int(rating.same_p.sum()),max_balance_residual_kw=float(np.max(np.abs(bal))),all_sampled_pass_configs=int(summ.all_pass.sum()),sampled_configs=len(summ),new_AC_solves=0,new_LP_solves=0,source_archive_sha256=receipt["archive"]["sha256"],output_hashes={p.name:sha(p.read_bytes()) for p in x.out.glob("*.csv")},files=files)
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8");print("B4_QUAL_REPORT_JSON "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    if x.emit:
        for f in files:
            b=base64.b64encode((x.out/f["name"]).read_bytes()).decode();n=(len(b)+3999)//4000
            for i in range(n):print(f"B4_FIG_BYTES|{f['name']}|{i}|{n}|"+b[i*4000:(i+1)*4000],flush=True)
if __name__=="__main__":main()
