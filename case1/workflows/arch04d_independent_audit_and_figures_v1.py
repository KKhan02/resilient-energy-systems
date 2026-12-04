"""Independent ARCH04d ledger reconstruction and Stage30 plots. No AC/LP."""
import argparse,base64,json,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from case1.workflows import arch04d_annual_causal_ac_v1 as w
c=w.c;a=w.a;x=w.x;arch=w.arch;check=w.check;sha=w.sha
DIR=a.ROOT/"case1/studies/architecture_comparison/outputs/arch04d_2026-12-04"
PIN="cd33fc4b6874c985294b9f29e3e54716bd23e6ab6c6d45a708fc0c8a6b034dfa"
APIN="84b59384c74242b4ec778b957d906abff92502204a7a1b92b07d1724e42e9413"
TOL=1e-7;PTOL=1e-9
def source(kind,pin):
    z=x.unpack(DIR/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/(kind+"_RECEIPT.json")).read_bytes()),"receipt parity")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def run(out,figout):
    z,r=source("ARCH04D_ANNUAL_CAUSAL_AC",PIN);az,ar=source("ARCH04C_INDEPENDENT_AUDIT",APIN)
    check(r["status"]=="ARCH04D_MATCHED_ANNUAL_CAUSAL_AC_COMPLETE" and r["annual_rows"]==26280 and r["unique_new_solves"]==2071 and r["new_AC"]==2077 and r["new_LP"]==0,"scope")
    check(ar["status"]=="ARCH04C_INDEPENDENT_STORED_AC_AUDIT_PASS" and ar["source_sha256"]==w.PIN and ar["rows"]==381,"screen qualification")
    sz,sr=w.source("ARCH04C_TARGETED_AC",w.PIN);bz,br=w.source("ARCH04B_INDEPENDENT_AUDIT",w.APIN)
    check(br["status"]=="ARCH04B_INDEPENDENT_STORED_AUDIT_PASS" and br["source_sha256"]==c.PIN and br["independent_event_replays"]==26211,"energy qualification")
    cfg=json.loads(z["configuration.json"])
    check(cfg["source_energy_sha256"]==c.PIN and cfg["source_screen_sha256"]==w.PIN and cfg["source_screen_audit_sha256"]==ar["output_sha256"] and cfg["source_baseline_sha256"]==x.PIN and cfg["source_final_sha256"]==c.FPIN and cfg["core_sources"]==sr["core_sources"] and near(cfg["route_m"],sr["route_m"]) and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["placement"],cfg["reuse_tolerance_kw"])==(.95,1.6,5,["H04","H28"],PTOL),"identity")
    nz,nr=c.source();n=a.b.table(nz,"normal_hourly.csv");events=a.b.table(nz,"matched_24h_events.csv")
    fz=x.unpack(x.D/"MST_SEVERE_K_ARCH02.zip",x.PIN);qz=x.unpack(c.FD/"ARCH03F_ANNUAL_AC.zip",c.FPIN)
    f=a.b.table(fz,"annual_hourly.csv");q=a.b.table(qz,"annual_hourly.csv");s=a.b.table(sz,"matched_ac.csv")
    fc=json.loads(fz["configuration.json"]);qc=json.loads(qz["configuration.json"])
    check(fc["core_sources"]==qc["source_core"]==cfg["core_sources"] and near(fc["route_m"],cfg["route_m"]) and near(qc["route_m"],cfg["route_m"]),"parent graph")
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    check(n.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(n.timestamp_lst)).equals(clock),"energy clock")
    for u in (f,q):
        check(u.hour_index.tolist()==list(range(8760)) and pd.DatetimeIndex(pd.to_datetime(u.timestamp)).equals(clock) and u.converged.all(),"parent clock")
        c.eq(u.gross_kw,n.demand_kw,"parent demand")
    new=a.b.table(z,"unique_new_ac.csv");led=a.b.table(z,"reconstruction_ledger.csv");saved=a.b.table(z,"annual_summary.csv");ev=a.b.table(z,"matched_failure_events.csv")
    check(len(new)==2071 and new.solve_id.tolist()==list(range(len(new))) and len(led)==26280 and not led.duplicated(["case","hour_index"]).any(),"ledger coverage")
    check(new.converged.all(),"new convergence")
    lookup=[[] for _ in range(8760)]
    for name,u in [("ARCH02",f),("ARCH03F",q)]+[("SCREEN_"+k,s[s.case.eq(k)]) for k in c.LABELS]:
        for row in u.to_dict("records"):
            i=int(row["hour_index"]);lookup[i].append((name,i,row))
    fresh=new.to_dict("records");cursor=0;counts=Counter();frames={k:[] for k in c.LABELS};maxdelta=0.
    # Independently replay the minimum-distance selection rule and source-row identity.
    for j,row in enumerate(led.itertuples(index=False)):
        i=j//3;k=c.LABELS[j%3];p=max(0.,float(n[k+"_inverter_ac_kw"].iloc[i]))
        check(row.case==k and row.hour_index==i and near(row.requested_p_kw,p,1e-10),"request identity")
        matches=[h for h in lookup[i] if abs(float(h[2]["total_p_kw"])-p)<=PTOL]
        if matches:
            src,idx,result=min(matches,key=lambda h:abs(float(h[2]["total_p_kw"])-p))
        else:
            check(cursor<len(fresh),"new coverage")
            src,idx,result="NEW",cursor,fresh[cursor]
            check(result["solve_id"]==cursor and near(result["total_p_kw"],p,1e-10),"new solve")
            lookup[i].append((src,idx,result));cursor+=1
        check(row.source==src and row.source_row==idx and result["hour_index"]==i and pd.Timestamp(result["timestamp"])==clock[i],"source identity")
        actual=float(result["total_p_kw"]);delta=abs(actual-p)
        check(delta<=PTOL and near(row.evaluated_p_kw,actual,1e-10) and near(result["gross_kw"],n.demand_kw.iloc[i]) and near(result["site1_p_kw"],actual/2) and near(result["site2_p_kw"],actual/2) and near(result["q_kvar"],0),"operating point")
        maxdelta=max(maxdelta,delta);counts[src]+=1;frames[k].append(result)
    check(cursor==2071 and dict(counts)==r["ledger_source_counts"] and near(maxdelta,r["max_reuse_p_delta_kw"],1e-12),"reuse accounting")
    tables={k:pd.DataFrame(v) for k,v in frames.items()}
    summary=[];masks={};maxbal=0.;maxloss=0.
    for j,(k,v) in enumerate(tables.items()):
        check(v.converged.all() and v.hour_index.tolist()==list(range(8760)) and set(v.min_voltage_house)<=set(arch.MEMBERS),"annual rows")
        check(np.isfinite(v[w.FIELDS+["gross_kw","total_p_kw","balance_residual_kw"]]).all().all(),"finite")
        flag=(v.min_lv_voltage_pu<.95-1e-8)|(v.max_lv_voltage_pu>1.05+1e-8)|(v.trafo_loading_pct>100+1e-6)|(v.line_loading_pct>100+1e-6)|(v.pcc_p_kw< -1e-6)
        check((flag==~v.all_lv_pass).all(),"classification");masks[k]=flag
        bal=v.pcc_p_kw-v.gross_kw+v.total_p_kw-v.loss_kw;loss=v.loss_kw-v.feeder_loss_kw-v.transformer_loss_kw
        check(bal.abs().max()<.002 and np.allclose(bal,v.balance_residual_kw,atol=1e-8,rtol=0) and loss.abs().max()<1e-8 and v[["feeder_loss_kw","transformer_loss_kw"]].min().min()>=-1e-8,"balance")
        maxbal=max(maxbal,float(bal.abs().max()));maxloss=max(maxloss,float(loss.abs().max()))
        m=dict(case=k,hours=8760,converged_hours=8760,failed_hours=int(flag.sum()),under_voltage_hours=int((v.min_lv_voltage_pu<.95-1e-8).sum()),over_voltage_hours=int((v.max_lv_voltage_pu>1.05+1e-8).sum()),trafo_overload_hours=int((v.trafo_loading_pct>100+1e-6).sum()),line_overload_hours=int((v.line_loading_pct>100+1e-6).sum()),reverse_export_hours=int((v.pcc_p_kw< -1e-6).sum()),optional_under_097_hours=int((v.min_lv_voltage_pu<.97).sum()),min_voltage_pu=float(v.min_lv_voltage_pu.min()),max_voltage_pu=float(v.max_lv_voltage_pu.max()),peak_trafo_pct=float(v.trafo_loading_pct.max()),peak_line_pct=float(v.line_loading_pct.max()),annual_loss_kwh=float(v.loss_kw.sum()),annual_feeder_loss_kwh=float(v.feeder_loss_kw.sum()),annual_transformer_loss_kwh=float(v.transformer_loss_kw.sum()),annual_pcc_import_kwh=float(v.pcc_p_kw.clip(lower=0).sum()))
        m["annual_equipment_plus_actual_import_usd"]=3483.681537318088+.29*m["annual_pcc_import_kwh"]
        c.compare(m,r["summary"][j],saved.iloc[j]);summary.append(m)
    base=masks["R20"];contrasts={}
    for k,v in masks.items():
        tr=dict(resolved=int((base&~v).sum()),new_failures=int((~base&v).sum()),both_fail=int((base&v).sum()),both_pass=int((~base&~v).sum()))
        check(tr==r["vs_R20"][k],"transition");contrasts[k]=tr
    allframes={"ARCH02":f,"ARCH03F":q,**tables}
    ids=np.flatnonzero(np.logical_or.reduce([~v.all_lv_pass.to_numpy() for v in allframes.values()]))
    check(ev.hour_index.tolist()==ids.tolist() and pd.DatetimeIndex(pd.to_datetime(ev.timestamp)).equals(clock[ids]),"failure chronology")
    for k,v in allframes.items():
        check((ev[k+"_failed"].to_numpy()==~v.all_lv_pass.iloc[ids].to_numpy()).all(),"event class")
        c.eq(ev[k+"_min_v_pu"],v.min_lv_voltage_pu.iloc[ids],"event voltage");c.eq(ev[k+"_trafo_pct"],v.trafo_loading_pct.iloc[ids],"event loading")
    check(len(events)==8737 and events.hour_index.tolist()==list(range(8737)),"event rows")
    combined=[]
    for j,k in enumerate(c.LABELS):
        row={**summary[j],**{key:val for key,val in br["annual"][j].items() if key!="case"},**{key:val for key,val in br["events"][j].items() if key!="case"}}
        row["incremental_pcc_cost_usd"]=summary[j]["annual_equipment_plus_actual_import_usd"]-summary[0]["annual_equipment_plus_actual_import_usd"]
        row["mean_ens_reduction_pct"]=100*(1-br["events"][j]["mean_ens_kwh"]/br["events"][0]["mean_ens_kwh"])
        combined.append(row)
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    arch.q.write_new(out/"qualified_combined_summary.csv",pd.DataFrame(combined).to_csv(index=False).encode())
    arch.q.write_new(out/"matched_failure_events.csv",z["matched_failure_events.csv"])
    names=["qualified_combined_summary.csv","matched_failure_events.csv"]
    rec=dict(status="ARCH04D_INDEPENDENT_LEDGER_AUDIT_PASS",source_sha256=PIN,annual_rows=26280,unique_new_solves=cursor,ledger_source_counts=dict(counts),max_reuse_p_delta_kw=maxdelta,max_balance_residual_kw=maxbal,max_loss_reconciliation_kw=maxloss,summary=combined,vs_R20=contrasts,union_failure_hours=len(ids),new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in names})
    a.d.json_new(out/"receipt.json",rec);print("ARCH04D_AUDIT_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);arch.transport(out,names+["receipt.json"],"ARCH04D_INDEPENDENT_AUDIT")
    figures(figout,tables,q,n,events,combined,rec)
def figures(out,tables,q,n,events,summary,rec):
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    labels=list(c.LABELS);colors=["#63778a","#3274a1","#d18b3b"];s=pd.DataFrame(summary);ix=np.arange(3);files=[]
    def grid(ax):ax.grid(alpha=.22);ax.set_axisbelow(True)
    def save(fig,name):
        fig.tight_layout(rect=(0,0,1,.94))
        for ext in ("png","svg"):
            fn=out/(name+"."+ext);fig.savefig(fn,dpi=150,bbox_inches="tight");files.append(fn.name)
        plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(10,4.6))
    for k,col in zip(labels,colors):
        y=np.sort(events[k+"_ens"].to_numpy());ax[0].plot(np.arange(len(y))/len(y)*100,y,label=k,color=col)
    ax[0].set(xlabel="Empirical event percentile (%)",ylabel="Conditional 24-hour ENS (kWh)");ax[0].legend()
    ax[1].bar(ix,s.full_service_events/8737*100,color=colors)
    for i,y in enumerate(s.full_service_events/8737*100):ax[1].annotate(f"{y:.1f}%",(i,y),xytext=(0,4),textcoords="offset points",ha="center")
    ax[1].set(xticks=ix,xticklabels=labels,ylabel="Fully supplied windows (%)",ylim=(0,30))
    for u in ax:grid(u)
    fig.suptitle("ARCH04 | Conditional backup adequacy, 8,737 matched 24-hour starts")
    save(fig,"103_conditional_ens_distribution")
    fig,ax=plt.subplots(1,2,figsize=(10,4.6))
    for k,col,row in zip(labels,colors,summary):
        ax[0].scatter(row["incremental_pcc_cost_usd"],row["mean_ens_kwh"],s=65,color=col,label=k)
    ax[0].plot(s.incremental_pcc_cost_usd,s.mean_ens_kwh,color="#63778a",alpha=.7)
    ax[0].set(xlabel="Additional annual PCC import cost (USD/a)",ylabel="Mean conditional ENS (kWh/event)");ax[0].legend()
    ax[1].scatter(s.failed_hours,s.mean_ens_kwh,c=colors,s=65)
    for i,k in enumerate(labels):ax[1].annotate(k,(s.failed_hours.iloc[i],s.mean_ens_kwh.iloc[i]),xytext=(7,5),textcoords="offset points")
    ax[1].set(xlabel="Annual electrical violation hours",ylabel="Mean conditional ENS (kWh/event)",xlim=(70,165))
    for u in ax:grid(u)
    fig.suptitle("ARCH04 | Cost, electrical feasibility and conditional resilience")
    save(fig,"104_cost_resilience_tradeoff")
    fig,ax=plt.subplots(1,2,figsize=(10,4.6))
    for key,col,v in [("ARCH03f","#38916b",q)]+[(k,col,tables[k]) for k,col in zip(labels,colors)]:
        ax[0].plot(np.arange(1,1501),np.sort(v.min_lv_voltage_pu)[:1500],label=key,color=col)
        ax[1].plot(np.arange(1,101),np.sort(v.trafo_loading_pct)[::-1][:100],label=key,color=col)
    ax[0].axhline(.95,ls="--",color="#a23d40");ax[0].axhline(.97,ls=":",color="#a23d40");ax[1].axhline(100,ls="--",color="#a23d40")
    ax[0].set(xlabel="Lowest-voltage hourly rank",ylabel="Minimum LV voltage (pu)");ax[1].set(xlabel="Highest-loading hourly rank",ylabel="Transformer loading (%)");ax[0].legend(fontsize=8)
    for u in ax:grid(u)
    fig.suptitle("ARCH04 | Annual electrical stress: causal vs perfect foresight")
    save(fig,"105_causal_electrical_lower_tail")
    fig,ax=plt.subplots(2,2,figsize=(10,7))
    for u,(key,label) in zip(ax.flat,[("annual_pcc_import_kwh","PCC imports (kWh)"),("annual_curtailment_dc_kwh","PV curtailment (kWh DC)"),("physical_window_efc","Physical-window equivalent full cycles"),("annual_loss_kwh","Network losses (kWh)")]):
        u.bar(ix,s[key],color=colors);u.set(xticks=ix,xticklabels=labels,ylabel=label,ylim=(0,max(s[key])*1.2));grid(u)
        for i,y in enumerate(s[key]):u.annotate(f"{y:,.1f}",(i,y),xytext=(0,3),textcoords="offset points",ha="center",fontsize=9)
    fig.suptitle("ARCH04 | Annual energy and battery utilization")
    save(fig,"106_causal_energy_utilization")
    fig,ax=plt.subplots(2,1,figsize=(11,6),sharex=True)
    for j,(key,col,v) in enumerate([("ARCH03f","#38916b",q)]+[(k,col,tables[k]) for k,col in zip(labels,colors)]):
        for u,mask in zip(ax,[~v.all_lv_pass,v.trafo_loading_pct>100+1e-6]):
            ids=np.flatnonzero(mask);u.scatter(ids,np.full(len(ids),j),marker="|",s=75,color=col);u.text(8830,j,str(len(ids)),va="center",fontsize=9)
    for u,label in zip(ax,["Any electrical failure","Transformer overload"]):u.set(yticks=np.arange(4),yticklabels=["ARCH03f"]+labels,xlim=(0,9250),title=label);u.invert_yaxis();grid(u)
    ax[1].set_xlabel("2025 hour index (zero-based)")
    fig.suptitle("ARCH04 | Matched annual violation chronology, not outages")
    save(fig,"107_causal_failure_chronology")
    manifest=dict(status="PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW",new_AC=0,new_LP=0,source_sha256={"ARCH04D_ANNUAL_CAUSAL_AC":PIN,"ARCH04C_INDEPENDENT_AUDIT":APIN,"ARCH04C_TARGETED_AC":w.PIN,"ARCH04B_INDEPENDENT_AUDIT":w.APIN,"ARCH04B_CAUSAL_RESERVE":c.PIN,"ARCH02_CLUSTERED":x.PIN,"ARCH03F_ANNUAL_AC":c.FPIN},audit_output_sha256=rec["output_sha256"],script_sha256=sha(Path(__file__).read_bytes()),output_sha256={k:sha((out/k).read_bytes()) for k in files})
    check(len(files)==10,"five pairs");a.d.json_new(out/"manifest.json",manifest);print("ARCH04_FIGURE_MANIFEST "+json.dumps(manifest),flush=True)
    for stem in sorted({Path(k).stem for k in files}):
        dest=out/(stem+".zip")
        with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
            for ext in ("png","svg"):z.write(out/(stem+"."+ext),stem+"."+ext)
        with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"figure CRC")
        raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
        print(f"ARCH04_FIGURE_ARCHIVE {stem} {sha(raw)} {len(raw)}",flush=True)
        for i,k in enumerate(chunks):print(f"ARCH04_FIGURE_CHUNK {stem} {i+1}/{len(chunks)} {k}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--figures",type=Path,required=True);args=p.parse_args();run(args.out.resolve(),args.figures.resolve())
