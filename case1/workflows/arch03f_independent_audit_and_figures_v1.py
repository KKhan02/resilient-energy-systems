"""Independent stored ARCH03f audit and Stage29 figures; zero AC/LP."""
import argparse,base64,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from case1.workflows import arch03f_final_annual_ac_v1 as h
e=h.e;w=h.w;c=h.c;b=h.b;x=h.x;a=h.a;d=h.d
ROOT=h.ROOT;check=h.check;sha=h.sha
DIR=ROOT/"case1/studies/architecture_comparison/outputs/arch03f_2026-12-04"
PIN="d9b9aed28512faa8a35f3484ca52b84650c187b6fb428a5567fd5eb970ee7531"
APIN="b779fc4d9508058dd752d871af8a1736285483d1421826d0cb3f13775bdcbcd4"
CENTRAL="dca2c0d5a80dcf273ea5e833b86582455f57d8f42cd28581060ea0ccbb420774"
TOL=1e-7
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def source(folder,kind,pin):
    z=x.unpack(folder/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((folder/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity "+kind)
    if "output_sha256" in r:
        check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members "+kind)
        for k,v in r["output_sha256"].items():check(sha(z[k])==v,"member "+k)
    else:check(set(z)=={"receipt.json"},"audit-only archive")
    return z,r
def run(out,figout):
    z,r=source(DIR,"ARCH03F_ANNUAL_AC",PIN)
    az,ar=source(DIR,"ARCH03E_INDEPENDENT_AUDIT",APIN)
    check(r["status"]=="ARCH03F_FINAL_BOUNDED_ANNUAL_AC_COMPLETE" and r["new_AC"]==8760 and r["new_LP"]==0,"final status")
    check(ar["status"]=="ARCH03E_INDEPENDENT_STORED_ENERGY_AUDIT_PASS" and ar["source_sha256"]==h.PIN and ar["hours"]==8760 and ar["targets"]==93,"energy qualification")
    ez,er=h.source("ARCH03E_BOUNDED_FOLLOWUP",h.PIN)
    t=b.table(ez,"energy_hourly.csv");targets=b.table(ez,"exact_targets.csv")
    cz,cr=w.source("ARCH03C_CHRONOLOGICAL",w.CPIN);prior=b.table(cz,"energy_hourly.csv")
    base,_,_=x.parent.inputs()
    fz,fr=source(x.D,"MST_SEVERE_K_ARCH02",x.PIN)
    dz,dr=source(e.DIR,"ARCH03D_ANNUAL_AC",e.PIN)
    centralz,centralr=source(x.D,"MST_SEVERE_C_ARCH02",CENTRAL)
    f,q,v,central=[b.table(k,"annual_hourly.csv") for k in (fz,dz,z,centralz)]
    cfg=json.loads(z["configuration.json"]);fcfg=json.loads(fz["configuration.json"])
    check(cfg["baseline_annual_sha256"]==x.PIN and cfg["prior_annual_sha256"]==e.PIN and cfg["energy_sha256"]==h.PIN and cfg["source_core"]==fcfg["core_sources"] and near(cfg["route_m"],fcfg["route_m"]),"source/graph")
    check(cfg["members"]==a.MEMBERS and cfg["placement"]==list(a.PLACEMENTS["K"]) and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["panels"],cfg["battery_modules"],cfg["battery_power_dc_kw"],cfg["inverter_kva"],cfg["q_kvar"])==(.95,1.6,5,40,8,12,12,0),"case identity")
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    def validate(ac,en,expected,clustered=True):
        check(len(ac)==len(en)==8760 and ac.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(ac.timestamp)).equals(clock) and pd.DatetimeIndex(pd.to_datetime(en.timestamp_lst)).equals(clock),"clock")
        check(ac.converged.all(),"convergence")
        fields=["gross_kw","total_p_kw","site1_p_kw","site2_p_kw","min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","loss_kw","feeder_loss_kw","transformer_loss_kw","balance_residual_kw","q_kvar","site1_voltage_pu"]
        check(np.isfinite(ac[fields]).all().all(),"finite AC fields")
        p=en.inverter_ac_kw.clip(lower=0).to_numpy(float)
        for k,y in (("gross_kw",en.demand_kw),("total_p_kw",p),("site1_p_kw",p/2 if clustered else p),("site2_p_kw",p/2 if clustered else 0),("q_kvar",0)):
            check(np.allclose(ac[k],y,atol=TOL,rtol=0),"injections "+k)
        flags=dict(under_voltage_hours=ac.min_lv_voltage_pu<.95-1e-8,over_voltage_hours=ac.max_lv_voltage_pu>1.05+1e-8,trafo_overload_hours=ac.trafo_loading_pct>100+1e-6,line_overload_hours=ac.line_loading_pct>100+1e-6,reverse_export_hours=ac.pcc_p_kw< -1e-6)
        fail=pd.DataFrame(flags).any(axis=1);check((fail==~ac.all_lv_pass).all(),"classification")
        residual=ac.pcc_p_kw-ac.gross_kw+ac.total_p_kw-ac.loss_kw
        loss=ac.loss_kw-ac.feeder_loss_kw-ac.transformer_loss_kw
        check(residual.abs().max()<.002 and np.allclose(residual,ac.balance_residual_kw,atol=1e-8,rtol=0) and loss.abs().max()<1e-8 and ac[["feeder_loss_kw","transformer_loss_kw"]].min().min()>=-1e-8,"balance")
        for k in (["site1_voltage_pu","site2_voltage_pu"] if clustered else ["site1_voltage_pu"]):
            check(((ac[k]>=ac.min_lv_voltage_pu-1e-8)&(ac[k]<=ac.max_lv_voltage_pu+1e-8)).all(),"site voltage")
        check(set(ac.min_voltage_house)<=set(a.MEMBERS),"house identity")
        result=dict(hours=8760,converged_hours=8760,failed_hours=int(fail.sum()),**{k:int(y.sum()) for k,y in flags.items()},optional_under_097_hours=int((ac.min_lv_voltage_pu<.97).sum()),min_voltage_pu=float(ac.min_lv_voltage_pu.min()),max_voltage_pu=float(ac.max_lv_voltage_pu.max()),peak_trafo_pct=float(ac.trafo_loading_pct.max()),peak_line_pct=float(ac.line_loading_pct.max()))
        for k in ("loss_kw","feeder_loss_kw","transformer_loss_kw"):result["annual_"+k.replace("_kw","_kwh")]=float(ac[k].sum())
        result["annual_pcc_import_kwh"]=float(ac.pcc_p_kw.clip(lower=0).sum());result["annual_equipment_plus_actual_import_usd"]=3483.681537318088+.29*result["annual_pcc_import_kwh"]
        for k,y in result.items():
            if k=="annual_equipment_plus_actual_import_usd" and not clustered:continue
            check(near(y,expected[k],1e-5),"KPI "+k)
        return fail,result,float(residual.abs().max()),float(loss.abs().max())
    cases=[central,f,q,v];ens=[base,base,prior,t];keys=["central","baseline","prior","final"]
    masks=[];summary=[];balance=[];lossres=[]
    for label,ac,en,expected in zip(keys,cases,ens,[centralr,r["baseline"],r["prior"],r["final"]]):
        fail,k,bal,ls=validate(ac,en,expected,label!="central")
        masks.append(fail);summary.append(dict(case=label,**k));balance.append(bal);lossres.append(ls)
    old,pre,new=masks[1:]
    fields=["min_lv_voltage_pu","max_lv_voltage_pu","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw","inverter_voltage_pu","site1_voltage_pu","site2_voltage_pu"]
    checks={}
    for label,ac,mask in (("baseline",f,old),("prior",q,pre)):
        same=(v.total_p_kw-ac.total_p_kw).abs()<=1e-9
        delta=float((v.loc[same,fields]-ac.loc[same,fields]).abs().max().max())
        check(int(same.sum())==r["unchanged_vs_"+label+"_regressions"] and delta<TOL and (v.loc[same,"min_voltage_house"]==ac.loc[same,"min_voltage_house"]).all() and (new[same]==mask[same]).all(),"unchanged parity "+label)
        checks[label]=dict(rows=int(same.sum()),max_delta=delta)
    first=np.flatnonzero(old).tolist();second=np.flatnonzero(pre).tolist()
    check(len(first)==81 and len(second)==12 and not set(first)&set(second) and targets.hour_index.tolist()==sorted(first+second),"target union")
    bz,br=c.source("ARCH03B_RESERVE_DIAGNOSTIC",c.BPIN);probes=b.table(bz,"reserve_probes.csv")
    max_target=0.
    for target in targets.itertuples(index=False):
        i=int(target.hour_index);p=float(target.target_p_kw)
        if i in first:
            hit=probes[probes.hour_index.eq(i)&probes.equal_split&probes.all_lv_pass&(probes.total_p_kw-p).abs().le(1e-10)]
            check(len(hit)==1 and target.origin=="ARCH03B_SIGNED_PASS","signed target");y=hit.iloc[0]
        else:
            check(target.origin=="ARCH02_SIGNED_PASS" and f.all_lv_pass.iloc[i] and near(p,f.total_p_kw.iloc[i]),"restored target");y=f.iloc[i]
        delta=max(abs(float(v.at[i,k])-float(y[k])) for k in fields)
        check(delta<TOL and not new.iloc[i] and near(v.total_p_kw.iloc[i],p) and v.at[i,"min_voltage_house"]==y.min_voltage_house,"target parity");max_target=max(max_target,delta)
    def transition(p,n):return dict(resolved=int((p&~n).sum()),new_failures=int((~p&n).sum()),both_fail=int((p&n).sum()),both_pass=int((~p&~n).sum()))
    tr0=transition(old,new);tr1=transition(pre,new)
    check(tr0==r["vs_baseline"] and tr1==r["vs_prior"] and int(new.sum())==2 and int(masks[0].sum())==115,"transitions")
    ev=b.table(z,"matched_failure_events.csv")
    check(ev.hour_index.tolist()==np.flatnonzero(old|pre|new).tolist() and len(ev)==95,"events")
    rows=[]
    for row in ev.itertuples(index=False):
        i=int(row.hour_index)
        check(pd.Timestamp(row.timestamp)==clock[i] and b.flag(row.target)==(i in first+second) and near(row.pv_available_kw,t.pv_dc_available_kw.iloc[i]),"event identity")
        for label,ac,en,mask in zip(("baseline","prior","final"),cases[1:],ens[1:],masks[1:]):
            check(b.flag(getattr(row,label+"_failed"))==bool(mask.iloc[i]),"event class")
            for key,y in (("p_kw",ac.total_p_kw.iloc[i]),("min_v_pu",ac.min_lv_voltage_pu.iloc[i]),("trafo_pct",ac.trafo_loading_pct.iloc[i]),("start_soc_usable_kwh",en.battery_soc_usable_kwh.iloc[(i-1)%8760])):
                check(near(getattr(row,label+"_"+key),y),"event "+label+" "+key)
        if new.iloc[i]:
            rows.append(dict(hour_index=i,timestamp=str(clock[i]),min_house=v.min_voltage_house.iloc[i],min_v_pu=float(v.min_lv_voltage_pu.iloc[i]),shortfall_pu=float(.95-v.min_lv_voltage_pu.iloc[i]),baseline_p_kw=float(f.total_p_kw.iloc[i]),prior_p_kw=float(q.total_p_kw.iloc[i]),final_p_kw=float(v.total_p_kw.iloc[i]),pv_available_kw=float(t.pv_dc_available_kw.iloc[i]),final_start_reserve_each_kwh=float(t.battery_soc_usable_kwh.iloc[(i-1)%8760]/2-b.FLOOR)))
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.q.write_new(out/"annual_summary.csv",pd.DataFrame(summary).to_csv(index=False).encode())
    a.q.write_new(out/"residual_events.csv",pd.DataFrame(rows).to_csv(index=False).encode())
    a.q.write_new(out/"matched_failure_events.csv",z["matched_failure_events.csv"])
    names=["annual_summary.csv","residual_events.csv","matched_failure_events.csv"]
    rec=dict(status="ARCH03F_INDEPENDENT_STORED_AC_AUDIT_PASS",source_sha256=PIN,annual_rows=8760,comparison_rows=35040,unchanged_regressions=checks,target_regressions=93,max_target_delta=max_target,max_balance_residual_kw=max(balance),max_loss_reconciliation_kw=max(lossres),vs_baseline=tr0,vs_prior=tr1,residual_events=rows,cases=summary,new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in names})
    d.json_new(out/"receipt.json",rec);print("ARCH03F_AUDIT_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.transport(out,names+["receipt.json"],"ARCH03F_INDEPENDENT_AUDIT")
    figures(figout,cases,ens,masks,summary,ar,rec,clock)
def figures(out,cases,ens,masks,summary,ar,rec,clock):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    labels=["Central\nARCH02","Clustered\nARCH02","First reserve\nARCH03d","Final reserve\nARCH03f"];colors=["#63778a","#e1812c","#3274a1","#38916b"]
    generated=[]
    def grid(ax):ax.grid(alpha=.22);ax.set_axisbelow(True)
    def save(fig,name):
        fig.tight_layout(rect=(0,0,1,.94))
        for ext in ("png","svg"):
            fn=out/(name+"."+ext);fig.savefig(fn,dpi=150,bbox_inches="tight");generated.append(fn.name)
        plt.close(fig)
    s=pd.DataFrame(summary);ix=np.arange(4)
    fig,ax=plt.subplots(1,2,figsize=(11,4.7))
    for j,key in enumerate(["failed_hours","peak_trafo_pct"]):
        y=s[key];ax[j].bar(ix,y,color=colors)
        for i,k in enumerate(y):ax[j].annotate(str(int(k)) if j==0 else f"{k:.2f}",(i,k),xytext=(0,4),textcoords="offset points",ha="center")
        ax[j].set_xticks(ix,labels);ax[j].set_ylim(0,max(y)*1.18);grid(ax[j])
    ax[0].set_ylabel("Failed hours / 8,760");ax[1].set_ylabel("Peak transformer loading (%)");ax[1].axhline(100,ls="--",color="#a23d40")
    fig.suptitle("ARCH03 | Placement and chronological reserve: severe MST, matched hardware")
    save(fig,"98_reserve_electrical_progression")
    fig,ax=plt.subplots(1,2,figsize=(11,4.6))
    for j,n in enumerate([150,1000]):
        for i,ac in enumerate(cases):ax[j].plot(np.arange(1,n+1),np.sort(ac.min_lv_voltage_pu.to_numpy())[:n],color=colors[i],label=labels[i].replace("\n"," "),lw=1.5)
        for lim in [.95,.97]:ax[j].axhline(lim,ls="--",color="#a23d40",lw=.9)
        ax[j].set_xlabel("Lowest-voltage hourly rank");grid(ax[j])
    ax[0].set_ylabel("Minimum LV voltage (pu)");ax[1].legend(fontsize=8,loc="lower right");fig.suptitle("ARCH03 | Lower-tail voltage and tighter 0.97 pu sensitivity")
    save(fig,"99_reserve_voltage_lower_tail")
    # Deterministic windows around worst original and final residual hour, local standard time.
    ids=[int(cases[1].min_lv_voltage_pu.idxmin()),int(cases[3].min_lv_voltage_pu.idxmin())]
    fig,ax=plt.subplots(3,2,figsize=(12,8),sharex="col")
    for j,i in enumerate(ids):
        indexes=np.arange(max(0,i-24),min(8760,i+25));rel=indexes-i
        for k in range(1,4):
            en=ens[k];ac=cases[k];soc=100*(.2+(en.battery_soc_usable_kwh.iloc[(indexes-1)%8760].to_numpy()-2*b.FLOOR)/(8*5.12))
            for z,y in enumerate([soc,en.inverter_ac_kw.iloc[indexes],ac.min_lv_voltage_pu.iloc[indexes]]):
                ax[z,j].plot(rel,y,color=colors[k],label=labels[k].replace("\n"," "))
        ax[0,j].axhline(20,color="#a23d40",ls="--",lw=.8);ax[2,j].axhline(.95,color="#a23d40",ls="--",lw=.8)
        ax[0,j].set_title(("Worst original" if j==0 else "Worst final residual")+" | "+str(clock[i]))
        for z in range(3):ax[z,j].axvline(0,color="gray",ls=":",lw=.8);grid(ax[z,j])
        ax[2,j].set_xlabel("Hours relative to selected event (LST)")
    for z,label in enumerate(["Start physical SOC (%)","Aggregate inverter P (kW)","Minimum LV voltage (pu)"]):ax[z,0].set_ylabel(label)
    ax[0,0].legend(fontsize=8);fig.suptitle("ARCH03 | Reserve chronology: same hours, different schedules")
    save(fig,"100_reserve_event_windows")
    fig,ax=plt.subplots(figsize=(11,4.8))
    # Rows are actual failure sets, not event duration or outage counts.
    for i,mask in enumerate(masks):
        ids=np.flatnonzero(mask);ax.scatter(ids,np.full(len(ids),i),marker="|",s=85,color=colors[i])
        ax.text(8790,i,str(len(ids)),va="center",fontsize=9)
    ax.set_yticks(ix,[l.replace("\n"," ") for l in labels]);ax.invert_yaxis();ax.set_xlim(0,9200);ax.set_xlabel("2025 hour index (zero-based)");grid(ax)
    fig.suptitle("ARCH03 | Annual failure chronology (electrical screen, not outage events)")
    save(fig,"101_reserve_failure_chronology")
    fig,ax=plt.subplots(2,2,figsize=(11,7))
    energykeys=["baseline","baseline","prior","corrected"]
    for j,(key,label) in enumerate([("import_kwh","Energy-only imports (kWh)"),("curtailment_dc_kwh","PV curtailment (kWh DC)"),("physical_window_efc","Physical-window equivalent full cycles")]):
        y=[ar["kpis"][k][key] for k in energykeys];u=ax.flat[j];u.bar(ix,y,color=colors);u.set_ylim(0,max(y)*1.2);u.set_ylabel(label)
        for i,val in enumerate(y):u.annotate(f"{val:,.1f}",(i,val),xytext=(0,4),textcoords="offset points",ha="center",fontsize=8)
    y=s.annual_equipment_plus_actual_import_usd;u=ax.flat[3];delta=y-y.iloc[0];u.bar(ix,delta,color=colors);u.set_ylabel("Annual equipment + PCC import\ncost change vs central (USD/a)")
    u.set_ylim(min(delta)*1.25,8)
    for i,val in enumerate(delta):u.annotate(f"{val:+.2f}",(i,val),xytext=(0,-12 if val<0 else 4),textcoords="offset points",ha="center",fontsize=8)
    for u in ax.flat:u.set_xticks(ix,labels,fontsize=8);grid(u)
    fig.suptitle("ARCH03 | Annual energy KPIs and historical cost comparison; site costs excluded")
    save(fig,"102_reserve_energy_economics")
    manifest=dict(status="PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW",new_AC=0,new_LP=0,source_sha256={"ARCH03F_ANNUAL_AC":PIN,"ARCH03E_INDEPENDENT_AUDIT":APIN,"ARCH02_CENTRAL":CENTRAL,"ARCH02_CLUSTERED":x.PIN,"ARCH03D_ANNUAL_AC":e.PIN,"ARCH03E_BOUNDED_FOLLOWUP":h.PIN,"ARCH03C_CHRONOLOGICAL":w.CPIN},audit_output_sha256=rec["output_sha256"],script_sha256=sha(Path(__file__).read_bytes()),output_sha256={k:sha((out/k).read_bytes()) for k in generated})
    check(len(generated)==10,"five figure pairs")
    d.json_new(out/"manifest.json",manifest);print("ARCH03_FIGURE_MANIFEST "+json.dumps(manifest),flush=True)
    for stem in sorted({Path(k).stem for k in generated}):
        dest=out/(stem+".zip")
        with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
            for ext in ("png","svg"):z.write(out/(stem+"."+ext),stem+"."+ext)
        with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"figure CRC")
        raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
        print(f"ARCH03_FIGURE_ARCHIVE {stem} {sha(raw)} {len(raw)}",flush=True)
        for i,k in enumerate(chunks):print(f"ARCH03_FIGURE_CHUNK {stem} {i+1}/{len(chunks)} {k}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--figures",type=Path,required=True);args=p.parse_args()
    run(args.out.resolve(),args.figures.resolve())
