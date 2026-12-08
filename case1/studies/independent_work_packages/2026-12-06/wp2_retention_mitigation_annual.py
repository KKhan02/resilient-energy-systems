"""WP2.4c.7c final fixed-schedule annual AC comparison; no new dispatch optimization."""
from __future__ import annotations
import json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,read_frame,signed,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_mitigation_night import L_REF,L_DIR,L_SHA,FACTORS
from wp2_retention_cross_annual import subset,strict,KEYS,CLOCK_STR
from wp2_retention_joint_correction import regression
from wp2_retained_dispatch import metrics,load_existing_pypsa_model
REF="7bb9b8c3e596f8f596a826fb334a3d211550835b"
PARENT=BASE+"retention_mitigation_night/pipeline_3168221136/"
MAN_SHA="90ec5ae9e9233c7f139f5b75db1eb2e715b583e727d7c064e0b12687f973362b"
MODE="wp2-retention-mitigation-annual"
ART=ROOT/"remote-research"/MODE
LABELS=("M1","M2","M3")
UNIQUE={"M1":9690,"M2":9691,"M3":9692}
def produce(label):
    pipeline=gate();require(label in LABELS,"Factor label")
    pf,length=FACTORS[LABELS.index(label)]
    v6,ids,trace,_,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw["B5"].battery_power_dc_kw for h in hw.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3168221136",6)
    lm=get_manifest(L_REF,L_DIR,L_SHA,"3166175018",7)
    a=frame(REF,PARENT,m,"hourly.csv");a=a[(a.pf==pf)&(a.length_factor==length)]
    probes=frame(REF,PARENT,m,"probes.csv");probes=probes[(probes.pf==pf)&(probes.length_factor==length)]
    parent=frame(REF,PARENT,m,"annual_energy_summary.csv");parent=parent[(parent.pf==pf)&(parent.length_factor==length)]
    require(len(a)==72 and a.final_strict.all() and not a.duplicated(["group","timestamp_lst"]).any() and len(parent)==3,"Qualified parent")
    energy={};overlay={};energy_summary={}
    for g in GROUPS:
        path=L_DIR+g+"_R70_hourly.csv";x=read_frame(signed(L_REF,path,lm["files"][path]["sha256"]))
        before,x=metrics(x,g,.7,hw[g],model,"PRIOR",0);y=x.copy();z=a[a.group==g]
        require(len(z)==24,"Night rows")
        for date,w in z.groupby(z.timestamp_lst.str.slice(0,10)):
            w=w.sort_values("timestamp_lst");t=pd.DatetimeIndex(pd.to_datetime(w.timestamp_lst))
            require(t.equals(pd.date_range(date+" 18:00:00",periods=6,freq="h")),"Window clock")
            dp=w.final_p_kw.to_numpy()-x.loc[t,"inverter_ac_kw"].to_numpy()
            require(np.max(np.abs(w.prior_p_kw.to_numpy()-x.loc[t,"inverter_ac_kw"].to_numpy()))<1e-9 and abs(dp.sum())<1e-8,"Prior P/energy")
            require(x.loc[t,"pv_dc_available_kw"].abs().max()<1e-9 and x.loc[t,"battery_charge_dc_kw"].abs().max()<1e-9,"Night only")
            for i,tt in enumerate(t):
                d=float(dp[i]);y.at[tt,"inverter_ac_kw"]+=d;y.at[tt,"battery_discharge_dc_kw"]+=d/model.ETA_INV
                y.at[tt,"grid_import_kw"]-=d;y.at[tt,"pcc_p_kw"]-=d
                y.at[tt,"pcc_kva_proxy"]=float(np.hypot(y.at[tt,"pcc_p_kw"],y.at[tt,"pcc_q_kvar_proxy"]))
                y.at[tt,"battery_soc_usable_kwh"]-=float(dp[:i+1].sum())/(model.ETA_INV*model.ETA_BAT)
                row=w.iloc[i];result={k:row["final_"+k] for k in KEYS if k not in ("timestamp_lst","inverter_ac_kw")}
                result.update(timestamp_lst=str(tt),inverter_ac_kw=float(row.final_p_kw))
                require(strict(result),"Signed final witness");overlay[g,str(tt)]=result
        met,y=metrics(y,g,.7,hw[g],model,"FINAL_FIXED",0,before)
        w=parent[parent.group==g].iloc[0]
        for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical"):
            require(abs(met[k]-before[k])<1e-6 and abs(met[k]-float(w[k]))<1e-6,"Annual energy parity "+k)
        require(int((abs(y.inverter_ac_kw-x.inverter_ac_kw)>1e-8).sum())==int(w.changed_p_hours),"Changed hour parity")
        require(np.max(np.abs(y.loc[pd.to_datetime(z.timestamp_lst),"physical_soc_fraction"].to_numpy()-z.final_soc.to_numpy()))<1e-7,"SOC parity")
        energy[g]=y;energy_summary[g]={k:met[k] for k in ("annual_import_kwh","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical")}
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    def solve(t,p):
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,float(energy["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"P identity")
        return subset(w)
    w=probes[(probes.timestamp_lst=="2025-09-24 19:00:00")&(probes.inverter_ac_kw.abs()<1e-10)]
    require(len(w)==1,"Regression zero");regression(solve(pd.Timestamp(w.iloc[0].timestamp_lst),0.),w.iloc[0].to_dict())
    w=a[(a.group=="B5")&(a.timestamp_lst=="2025-09-09 18:00:00")]
    require(len(w)==1,"Regression final");prior=overlay["B5","2025-09-09 18:00:00"];regression(solve(pd.Timestamp(prior["timestamp_lst"]),float(prior["inverter_ac_kw"])),prior)
    archive={}
    for w in probes.to_dict("records"):
        archive.setdefault(w["timestamp_lst"],[]).append((float(w["inverter_ac_kw"]),subset(w)))
    ART.mkdir(parents=True,exist_ok=False)
    rows=[];new=0;shared=0;reused=0;direct=0
    for i,t in enumerate(CLOCK):
        ts=str(t);cache=[]
        for g in GROUPS:
            x=energy[g];p=float(x.at[t,"inverter_ac_kw"])
            require(abs(float(x.at[t,"demand_kw"])-float(trace.loc[t].sum()))<1e-6 and abs(float(x.at[t,"pv_dc_available_kw"])-float(energy["B5"].at[t,"pv_dc_available_kw"]))<1e-8,"Matched inputs")
            matches=[q for q in cache if abs(q[0]-p)<=1e-10]
            if matches:
                _,v,source=matches[0];origin="REUSED_SHARED";shared+=1
            elif (g,ts) in overlay:
                v=overlay[g,ts];source=origin="SIGNED_NIGHT_FINAL";direct+=1
            else:
                z=next((q for q in archive.get(ts,[]) if abs(q[0]-p)<=1e-10),None)
                if z is not None:v=z[1];source=origin="SIGNED_NIGHT_PROBE";reused+=1
                else:
                    require(new<UNIQUE[label],"Unique new AC cap")
                    v=solve(t,p);source=origin="NEW_AC";new+=1
            require(abs(float(v["inverter_ac_kw"])-p)<=1e-8,"Exact P")
            if (g,ts) in overlay:
                w=overlay[g,ts];require(strict(v) and all(abs(float(v[k])-float(w[k]))<=1e-8 for k in ("min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar")),"Night final parity")
            if not matches:cache.append((p,v,source))
            rows.append(dict(strategy=label,pf=pf,length_factor=length,group=g,dispatch_p_kw=p,evidence_origin=origin,point_source=source,strict_nominal=strict(v),**v))
        if (i+1)%500==0:print("WP2_MITIGATION_ANNUAL_PROGRESS "+str((label,i+1,new,shared,reused,direct)),flush=True)
    require(len(rows)==26280==new+shared+reused+direct and new+reused+direct==UNIQUE[label],"Annual point budget")
    tab=pd.DataFrame(rows);require(not tab.duplicated(["group","timestamp_lst"]).any(),"Duplicate row")
    name="annual_"+label+".csv";tab.to_csv(ART/name,index=False,lineterminator="\n")
    receipt=dict(status="WP2_MITIGATION_ANNUAL_FACTOR_COMPLETE",pipeline_id=pipeline,strategy=label,pf=pf,length_factor=length,source_commit=REF,source_manifest_sha256=MAN_SHA,rows=len(rows),unique_points=UNIQUE[label],new_probes=new,reused_shared=shared,reused_archive=reused,reused_final=direct,regression_AC=2,new_AC_case_hours=new+2,new_LP=0,energy=energy_summary,output_sha256={name:sha((ART/name).read_bytes())})
    (ART/("receipt_"+label+".json")).write_bytes(canonical(receipt))
    print("WP2_MITIGATION_ANNUAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    expected={n for l in LABELS for n in ("annual_"+l+".csv","receipt_"+l+".json")}
    require(set(p.name for p in ART.iterdir())==expected,"Exact factor output set")
    files={n:(ART/n).read_bytes() for n in expected}
    summary=[];fail=[];counts=0;unique=0
    for label in LABELS:
        n="annual_"+label+".csv";r=json.loads(files["receipt_"+label+".json"])
        pf,length=FACTORS[LABELS.index(label)]
        require(r["status"]=="WP2_MITIGATION_ANNUAL_FACTOR_COMPLETE" and r["pipeline_id"]==pipeline and r["strategy"]==label and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and (r["pf"],r["length_factor"])==(pf,length),"Identity")
        require(r["rows"]==26280 and r["unique_points"]==UNIQUE[label]==r["new_probes"]+r["reused_archive"]+r["reused_final"] and r["rows"]==r["unique_points"]+r["reused_shared"] and r["new_LP"]==0 and r["regression_AC"]==2 and r["new_AC_case_hours"]==r["new_probes"]+2,"Scope")
        require(sha(files[n])==r["output_sha256"][n],"Output hash")
        a=pd.read_csv(ART/n,float_precision="round_trip")
        require(len(a)==26280 and not a.duplicated(["group","timestamp_lst"]).any(),"Rows")
        counts+=r["new_AC_case_hours"];unique+=r["unique_points"]
        for g in GROUPS:
            z=a[a.group==g];require(z.timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
            ok=z.status.eq("CONVERGED");nom=z.strict_nominal
            require(all(strict(w)==bool(w["strict_nominal"]) for w in z.to_dict("records")),"Strict flags")
            fail.extend(z[~nom].to_dict("records"))
            loss=float(z.loss_kw.sum()) if ok.all() else None
            met=r["energy"][g]
            summary.append(dict(strategy=label,pf=pf,length_factor=length,group=g,annual_rows=len(z),converged=int(ok.sum()),strict_pass=int(nom.sum()),strict_fail=int((~nom).sum()),below_095=int((z.min_v_pu<.95).sum()),below_097=int((z.min_v_pu<.97).sum()),above_105=int((z.max_v_pu>1.05).sum()),overload_trafo=int((z.max_trafo_pct>100).sum()),overload_line=int((z.max_line_pct>100).sum()),min_v_pu=z.min_v_pu.min(),max_v_pu=z.max_v_pu.max(),max_trafo_pct=z.max_trafo_pct.max(),max_line_pct=z.max_line_pct.max(),annual_loss_kwh=loss,**met,loss_adjusted_historical_cost_usd=met["annual_total_usd_historical"]+.29*loss if loss is not None else None))
    require(len(summary)==9 and unique==29073 and counts<=29079,"Aggregate scope")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    pd.DataFrame(fail,columns=a.columns).to_csv(ART/"failures.csv",index=False,lineterminator="\n")
    for n in ("summary.csv","failures.csv"):files[n]=(ART/n).read_bytes()
    receipt=dict(status="WP2_MITIGATION_ANNUAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,rows=78840,unique_points=unique,new_AC_case_hours=counts,new_LP=0,failures=len(fail),output_sha256={n:sha(v) for n,v in sorted(files.items())})
    files["receipt.json"]=canonical(receipt)
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=counts,producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)>=2,"Command")
    if sys.argv[1]=="produce":require(len(sys.argv)==3,"Factor");produce(sys.argv[2])
    else:require(sys.argv[1]=="publish" and len(sys.argv)==2,"Publisher");publish()
