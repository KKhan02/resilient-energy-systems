"""Independent ARCH05b stored audit and Stage31 figures. No new AC/LP."""
import argparse,base64,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from case1.workflows import arch05b_inverter_timing_v1 as m
a=m.a;x=m.x;w=m.w;d=m.d;check=m.check;sha=m.sha
DIR=a.ROOT/"case1/studies/architecture_comparison/outputs/arch05b_2026-12-04"
PIN="b0244abc19d8c74982d643652daa38a002fa9e89318b1e28fd394729e1dea147"
APIN="cc8e2601c503987afd47475e141a83603798f5e8ade9a841532c374d7a4627f1"
TOL=1e-7
def source(kind,pin):
    z=x.unpack(DIR/(kind+".zip"),pin);r=json.loads(z["receipt.json"])
    check(r==json.loads((DIR/(kind+"_RECEIPT.json")).read_bytes()),"receipt")
    check(set(z)==set(r["output_sha256"])|{"receipt.json"},"members")
    for k,h in r["output_sha256"].items():check(sha(z[k])==h,"member "+k)
    return z,r
def near(u,v,tol=TOL):return abs(float(u)-float(v))<=tol
def eq(u,v,label):check(np.allclose(u,v,atol=TOL,rtol=0),label)
def compare(row,saved):
    for k,v in row.items():
        if isinstance(v,str):check(v==saved[k],"text "+k)
        else:check(near(v,saved[k]),"metric "+k)
def run(out,figout):
    z,r=source("ARCH05B_TIMING_SENSITIVITY",PIN);az,ar=source("ARCH05A_INDEPENDENT_AUDIT",APIN)
    check(r["status"]=="ARCH05B_MATCHED_TIMING_SENSITIVITY_COMPLETE" and r["matched_starts"]==128 and r["unique_hours"]==210 and r["event_windows"]==1024 and r["hourly_records"]==1680 and r["new_AC"]==824 and r["new_LP"]==0 and r["preflight_regressions"]==8 and r["max_preflight_delta"]<TOL,"scope")
    check(ar["status"]=="ARCH05A_INDEPENDENT_STORED_AUDIT_PASS" and ar["source_sha256"]==m.PIN and ar["event_rows"]==16 and r["audit_output_sha256"]==ar["output_sha256"],"pilot audit")
    pz,pr,cfg,base,clock,p,load,parents,configs=m.source()
    check(r["source_pilot_sha256"]==m.PIN and r["source_stress_sha256"]==w.PIN and r["source_stress_audit_sha256"]==m.CPIN and r["core_sources"]==cfg["core_sources"],"sources")
    sz,sr=w.source("ARCH04C_TARGETED_AC",w.PIN)
    cz=x.unpack(m.m.DIR/"ARCH04C_INDEPENDENT_AUDIT.zip",m.CPIN);cr=json.loads(cz["receipt.json"])
    check(cr==json.loads((m.m.DIR/"ARCH04C_INDEPENDENT_AUDIT_RECEIPT.json").read_bytes()) and cr["status"]=="ARCH04C_INDEPENDENT_STORED_AC_AUDIT_PASS" and cr["source_sha256"]==w.PIN,"stress qualification")
    for k,h in cr["output_sha256"].items():check(sha(cz[k])==h,"stress member")
    stress=m.read(sz,"selection.csv")
    starts=sorted({int(j) for j in stress.hour_index if 0<=j<8759}|{cfg["event_start_index"]})
    ids=sorted({j for i in starts for j in (i,i+1)})
    sel=m.read(z,"selected_starts.csv");v=m.read(z,"unique_hourly_ac.csv");ev=m.read(z,"matched_event_windows.csv");sm=m.read(z,"summary.csv");ct=m.read(z,"site_loss_contrasts.csv");pilot=m.read(pz,"event_ac.csv")
    check(len(starts)==128 and len(ids)==210 and sel.start_index.tolist()==starts and pd.DatetimeIndex(pd.to_datetime(sel.timestamp)).equals(clock[starts]),"selection")
    check(len(v)==1680 and not v.duplicated(["condition","scenario","hour_index"]).any() and v.converged.all(),"hourly coverage")
    check(len(ev)==1024 and not ev.duplicated(["condition","scenario","start_index"]).any(),"event coverage")
    counts={"NEW":0,"PILOT":0,"ZERO_P_PARENT":0};maxbal=0.;maxloss=0.;maxreuse=0.;fullparity=0.;summary=[];contrast=[];house=[];windows=[]
    for cond in m.CONDS:
        frames={}
        for case,(lab,cap) in m.CASES.items():
            u=v[v.condition.eq(cond)&v.scenario.eq(case)].reset_index(drop=True)
            pa=parents["MST_"+cond+"_"+lab].iloc[ids].reset_index(drop=True)
            check(u.hour_index.tolist()==ids and pd.DatetimeIndex(pd.to_datetime(u.timestamp)).equals(clock[ids]) and u.architecture.eq(lab).all(),"chronology")
            normal=p[ids];total=normal/2 if cap else np.zeros(len(ids))
            for k,y in (("normal_total_p_kw",normal),("gross_kw",load[ids]),("total_p_kw",total),("site1_p_kw",total if case=="K_H28_LOSS" else 0),("site2_p_kw",total if case=="K_H04_LOSS" else 0),("lost_local_p_kw",normal-total),("remaining_inverter_rating_kva",cap),("q_kvar",0),("baseline_min_v_pu",pa.min_lv_voltage_pu),("baseline_trafo_pct",pa.trafo_loading_pct),("baseline_pcc_p_kw",pa.pcc_p_kw),("baseline_loss_kw",pa.loss_kw)):
                eq(u[k],y,"operating point "+k)
            check((u.baseline_pass==pa.all_lv_pass).all() and (total<=cap+TOL).all(),"baseline/rating")
            fields=[k for k in w.FIELDS if lab=="K" or k!="site2_voltage_pu"]
            check(np.isfinite(u[fields+["balance_residual_kw","extra_pcc_import_kw","delta_loss_kw"]]).all().all(),"finite AC")
            flag=(u.min_lv_voltage_pu<.95-1e-8)|(u.max_lv_voltage_pu>1.05+1e-8)|(u.trafo_loading_pct>100+1e-6)|(u.line_loading_pct>100+1e-6)|(u.pcc_p_kw< -1e-6)
            check((flag==~u.all_lv_pass).all(),"classification")
            bal=u.pcc_p_kw-u.gross_kw+u.total_p_kw-u.loss_kw;loss=u.loss_kw-u.feeder_loss_kw-u.transformer_loss_kw
            check(bal.abs().max()<.002 and np.allclose(bal,u.balance_residual_kw,atol=1e-8,rtol=0) and loss.abs().max()<1e-8,"balance")
            maxbal=max(maxbal,float(bal.abs().max()));maxloss=max(maxloss,float(loss.abs().max()))
            eq(u.extra_pcc_import_kw,u.pcc_p_kw-pa.pcc_p_kw,"incremental import");eq(u.delta_loss_kw,u.loss_kw-pa.loss_kw,"incremental loss")
            check((u.extra_pcc_import_kw-u.lost_local_p_kw-u.delta_loss_kw).abs().max()<.004,"incremental balance")
            check(set(u.min_voltage_house)<=set(a.MEMBERS),"minimum house")
            for j,i in enumerate(ids):
                hit=pilot[pilot.condition.eq(cond)&pilot.scenario.eq(case)&pilot.hour_index.eq(i)]
                src="PILOT" if len(hit)==1 else "ZERO_P_PARENT" if p[i]<=1e-9 else "NEW"
                check(u.source.iloc[j]==src,"reuse source");counts[src]+=1
                if src!="NEW":
                    original=hit.iloc[0] if src=="PILOT" else pa.iloc[j]
                    delta=max(abs(float(u.at[j,k])-float(original[k])) for k in fields)
                    check(delta<TOL and bool(u.all_lv_pass.iloc[j])==bool(original.all_lv_pass) and u.min_voltage_house.iloc[j]==original.min_voltage_house,"reuse parity");maxreuse=max(maxreuse,delta)
            frames[case]=u.set_index("hour_index")
            group=[];saved=ev[ev.condition.eq(cond)&ev.scenario.eq(case)]
            check(saved.start_index.tolist()==starts and pd.DatetimeIndex(pd.to_datetime(saved.timestamp)).equals(clock[starts]),"window order")
            for j,i in enumerate(starts):
                t=frames[case].loc[[i,i+1]]
                row=dict(condition=cond,scenario=case,architecture=lab,event_hours=2,remaining_inverter_rating_kva=cap,lost_local_energy_kwh=float(t.lost_local_p_kw.sum()),failed_hours=int((~t.all_lv_pass).sum()),baseline_failed_hours=int((~t.baseline_pass).sum()),new_failure_hours=int((t.baseline_pass&~t.all_lv_pass).sum()),converged_hours=2,min_voltage_pu=float(t.min_lv_voltage_pu.min()),peak_trafo_pct=float(t.trafo_loading_pct.max()),extra_pcc_import_kwh=float(t.extra_pcc_import_kw.sum()),incremental_import_cost_usd=.29*float(t.extra_pcc_import_kw.sum()),start_index=i,timestamp=str(clock[i]),normal_local_energy_kwh=float(p[i:i+2].sum()))
                compare(row,saved.iloc[j]);group.append(row);windows.append(row)
            q=pd.DataFrame(group)
            row=dict(condition=cond,scenario=case,windows=len(q),windows_with_failure=int((q.failed_hours>0).sum()),windows_with_new_failure=int((q.new_failure_hours>0).sum()),windows_with_nonconvergence=0,min_voltage_pu=float(q.min_voltage_pu.min()),peak_trafo_pct=float(q.peak_trafo_pct.max()),mean_lost_local_energy_kwh=float(q.lost_local_energy_kwh.mean()),mean_extra_pcc_import_kwh=float(q.extra_pcc_import_kwh.mean()))
            compare(row,r["summary"][len(summary)]);compare(row,sm.iloc[len(summary)])
            summary.append({**row,"baseline_all_pass_windows":int((q.baseline_failed_hours==0).sum()),"baseline_all_pass_to_failed_windows":int(((q.baseline_failed_hours==0)&(q.failed_hours>0)).sum())})
            for h,n in u.loc[flag,"min_voltage_house"].value_counts().items():house.append(dict(condition=cond,scenario=case,min_voltage_house=h,failed_unique_hours=int(n)))
        f=frames["C_INVERTER_LOSS"];q=frames["K_COMMON_MODE_LOSS"]
        keys=["min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw"]
        delta=float((f[keys]-q[keys]).abs().max().max());check(delta<TOL and (f.all_lv_pass==q.all_lv_pass).all() and (f.min_voltage_house==q.min_voltage_house).all(),"full-loss physical parity");fullparity=max(fullparity,delta)
        win=pd.DataFrame(windows);u=win[win.condition.eq(cond)].pivot(index="start_index",columns="scenario",values="failed_hours")
        one=u.K_H04_LOSS>0;two=u.K_H28_LOSS>0
        row=dict(condition=cond,h04_loss_only_failed=int((one&~two).sum()),h28_loss_only_failed=int((~one&two).sum()),both_single_loss_failed=int((one&two).sum()),both_single_loss_passed=int((~one&~two).sum()))
        compare(row,r["site_loss_contrasts"][len(contrast)]);compare(row,ct.iloc[len(contrast)]);contrast.append(row)
    check(counts==r["source_counts"] and counts["NEW"]+8==824,"source counts")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    tables={"qualified_summary.csv":pd.DataFrame(summary),"qualified_site_contrasts.csv":pd.DataFrame(contrast),"minimum_voltage_house_counts.csv":pd.DataFrame(house)}
    for k,t in tables.items():a.q.write_new(out/k,t.to_csv(index=False).encode())
    rec=dict(status="ARCH05B_INDEPENDENT_STORED_AUDIT_PASS",source_sha256=PIN,matched_starts=128,unique_hours=210,hourly_records=1680,event_windows=1024,source_counts=counts,max_balance_residual_kw=maxbal,max_loss_reconciliation_kw=maxloss,max_reuse_metric_delta=maxreuse,max_full_loss_placement_delta=fullparity,summary=summary,site_loss_contrasts=contrast,minimum_voltage_house_counts=house,new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in tables})
    d.json_new(out/"receipt.json",rec);print("ARCH05B_AUDIT_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True);a.transport(out,list(tables)+["receipt.json"],"ARCH05B_INDEPENDENT_AUDIT")
    figures(figout,rec,pd.DataFrame(windows),v)
def figures(out,rec,ev,v):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none"})
    labels=["Central lost","H04 lost","H28 lost","Both lost"];ix=np.arange(4);colors=["#63778a","#3274a1","#d18b3b","#a23d40"];files=[]
    s=pd.DataFrame(rec["summary"])
    def grid(ax):ax.grid(alpha=.22);ax.set_axisbelow(True)
    def save(fig,name):
        fig.tight_layout(rect=(0,0,1,.94))
        for ext in ("png","svg"):
            fn=out/(name+"."+ext);fig.savefig(fn,dpi=150,bbox_inches="tight");files.append(fn.name)
        plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(11,4.7))
    for j,key in enumerate(["windows_with_failure","windows_with_new_failure"]):
        for i,cond in enumerate(m.CONDS):
            y=s[s.condition.eq(cond)][key].to_numpy();ax[j].bar(ix+(i-.5)*.36,y,width=.36,label=cond,color=["#63778a","#d18b3b"][i])
            for k,val in enumerate(y):ax[j].annotate(str(val),(k+(i-.5)*.36,val),xytext=(0,3),textcoords="offset points",ha="center",fontsize=8)
        ax[j].set(xticks=ix,xticklabels=labels,ylim=(0,145),ylabel="Selected windows / 128");grid(ax[j])
    ax[0].set_title("Any electrical violation");ax[1].set_title("At least one new violation hour");ax[0].legend()
    fig.suptitle("ARCH05 | Matched two-hour injection-loss timing sensitivity")
    save(fig,"108_inverter_loss_window_counts")
    fig,ax=plt.subplots(figsize=(9,4.4))
    ct=pd.DataFrame(rec["site_loss_contrasts"]);left=np.zeros(2)
    for k,name,col in [("both_single_loss_passed","Both pass","#38916b"),("h04_loss_only_failed","Only H04 loss fails","#d18b3b"),("h28_loss_only_failed","Only H28 loss fails","#3274a1"),("both_single_loss_failed","Both fail","#a23d40")]:
        y=ct[k].to_numpy();ax.barh([0,1],y,left=left,label=name,color=col)
        for i,val in enumerate(y):
            if val>=3:ax.text(left[i]+val/2,i,str(val),ha="center",va="center",color="white",fontweight="bold")
        left+=y
    ax.set(yticks=[0,1],yticklabels=list(m.CONDS),xlim=(0,128),xlabel="Matched selected windows");ax.legend(loc="upper center",bbox_to_anchor=(.5,-.17),ncol=2,fontsize=9);grid(ax)
    fig.suptitle("ARCH05 | Location-dependent single-inverter loss outcomes")
    save(fig,"109_inverter_site_loss_asymmetry")
    fig,ax=plt.subplots(1,2,figsize=(11,4.7))
    for case,label,col in zip(m.CASES,labels,colors):
        u=v[v.condition.eq("SEVERE")&v.scenario.eq(case)]
        ax[0].plot(np.arange(1,len(u)+1),np.sort(u.min_lv_voltage_pu),label=label,color=col)
        ax[1].plot(np.arange(1,len(u)+1),np.sort(u.trafo_loading_pct)[::-1],label=label,color=col)
    ax[0].axhline(.95,ls="--",color="#a23d40");ax[1].axhline(100,ls="--",color="#a23d40")
    ax[0].set(xlabel="Selected-hour voltage rank",ylabel="Minimum LV voltage (pu)");ax[1].set(xlabel="Selected-hour loading rank",ylabel="Transformer loading (%)");ax[0].legend(fontsize=8)
    for u in ax:grid(u)
    fig.suptitle("ARCH05 | Severe MST electrical tails, 210 unique selected hours")
    save(fig,"110_inverter_loss_electrical_tails")
    fig,ax=plt.subplots(1,2,figsize=(11,4.7))
    for j,cond in enumerate(m.CONDS):
        u=s[s.condition.eq(cond)];ax[j].bar(ix-.18,u.mean_lost_local_energy_kwh,width=.36,color="#63778a",label="Lost local energy");ax[j].bar(ix+.18,u.mean_extra_pcc_import_kwh,width=.36,color="#3274a1",label="Additional PCC imports")
        ax[j].set(xticks=ix,xticklabels=labels,ylabel="Mean kWh / selected two-hour window",ylim=(0,2.7),title=cond);grid(ax[j])
    ax[0].legend(fontsize=8);fig.suptitle("ARCH05 | Lost injection and compensating modeled grid imports")
    save(fig,"111_inverter_loss_energy_impact")
    manifest=dict(status="PLOT_GENERATION_ONLY_PENDING_VISUAL_REVIEW",source_sha256={"ARCH05B_TIMING_SENSITIVITY":PIN,"ARCH05A_INDEPENDENT_AUDIT":APIN,"ARCH05A_INVERTER_LOSS":m.PIN,"ARCH04C_TARGETED_AC":w.PIN,"ARCH04C_INDEPENDENT_AUDIT":m.CPIN},audit_output_sha256=rec["output_sha256"],script_sha256=sha(Path(__file__).read_bytes()),new_AC=0,new_LP=0,output_sha256={k:sha((out/k).read_bytes()) for k in files})
    check(len(files)==8,"four pairs");d.json_new(out/"manifest.json",manifest);print("ARCH05_FIGURE_MANIFEST "+json.dumps(manifest),flush=True)
    for stem in sorted({Path(k).stem for k in files}):
        dest=out/(stem+".zip")
        with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as zz:
            for ext in ("png","svg"):zz.write(out/(stem+"."+ext),stem+"."+ext)
        with zipfile.ZipFile(dest) as zz:check(zz.testzip() is None,"figure CRC")
        raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
        print(f"ARCH05_FIGURE_ARCHIVE {stem} {sha(raw)} {len(raw)}",flush=True)
        for i,k in enumerate(chunks):print(f"ARCH05_FIGURE_CHUNK {stem} {i+1}/{len(chunks)} {k}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--figures",type=Path,required=True);args=p.parse_args();run(args.out.resolve(),args.figures.resolve())
