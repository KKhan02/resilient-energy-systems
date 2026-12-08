"""WP2.5a: causal PV-first current-hour policy, R70; exact annual AC delta only."""
from __future__ import annotations
import json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,read_frame,signed,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS,CLOCK
from wp2_retention_mitigation_annual import LABELS,FACTORS
from wp2_retention_mitigation_night import L_REF,L_DIR,L_SHA
from wp2_retention_cross_annual import subset,strict,KEYS,CLOCK_STR
from wp2_retention_joint_correction import regression
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA
REF="63eef120a9e8a641ec0aa38798cf1cce9849fdad"
PARENT=BASE+"retention_mitigation_annual/pipeline_3168525858/"
MAN_SHA="6f945e147b9b984f1c7ef1b69b48fafe8708421001e5e70e2374d717e26c4fa3"
MODE="wp2-retention-causal"
ART=ROOT/"remote-research"/MODE
NAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)+("delta_ac.csv","summary.csv","energy_summary.csv","receipt.json")
EXPECTED={"M1":(836,324,122,390),"M2":(836,324,122,390),"M3":(835,323,124,388)}
def year(f,hw,model,initial,window):
    eta,eb=model.ETA_INV,model.ETA_BAT
    s=initial;rows=[]
    for l,pv in zip(f.demand_kw,f.pv_dc_available_kw):
        direct=min(pv,l/eta,hw.inverter_kva/eta)
        ch=min(max(0.,pv-direct),hw.battery_power_dc_kw,max(0.,window-s)/eb)
        withdrawal=min(max(0.,s),hw.battery_power_dc_kw,max(0.,l/eta-direct)/eb,max(0.,hw.inverter_kva/eta-direct)/eb)
        dis=withdrawal*eb;s+=eb*ch-withdrawal
        supply=eta*(direct+dis);imp=max(0.,l-supply);spill=pv-direct-ch
        rows.append((s,direct+ch,ch,dis,supply,imp,spill))
    return np.asarray(rows,float)
def causal(f,hw,model):
    low,high,cap=bounds(hw,.7);window=high-low
    initial=window
    for it in range(1,31):
        a=year(f,hw,model,initial,window)
        if abs(a[-1,0]-initial)<=1e-7:break
        initial=float(a[-1,0])
    else:raise RuntimeError("Cyclic warm-up failed")
    y=f.copy()
    for k,i in (("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):
        y[k]=a[:,i]
    y["battery_soc_usable_kwh"]=low+a[:,0]
    y["grid_export_kw"]=0.;y["unserved_kw"]=0.
    y["pcc_p_kw"]=y.grid_import_kw
    y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
    require(np.max(np.abs(y.pcc_q_kvar_proxy-y.demand_kw*np.sqrt(1/.98**2-1)))<1e-8,"Reference proxy")
    require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
    return y,it,initial,float(a[-1,0])
def produce():
    pipeline=gate();v6,ids,trace,_,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT);hw={g:reference(g)[1] for g in GROUPS}
    require(all(h.inverter_kva==8 and h.battery_power_dc_kw==hw["B5"].battery_power_dc_kw for h in hw.values()),"Shared hardware")
    m=get_manifest(REF,PARENT,MAN_SHA,"3168525858",9)
    lm=get_manifest(L_REF,L_DIR,L_SHA,"3166175018",7)
    ART.mkdir(parents=True,exist_ok=False)
    energy={};em={};es=[]
    for g in GROUPS:
        path=L_DIR+g+"_R70_hourly.csv";x=read_frame(signed(L_REF,path,lm["files"][path]["sha256"]))
        before,x=metrics(x,g,.7,hw[g],model,"PRIOR",0)
        y,it,st,en=causal(x,hw[g],model)
        met,y=metrics(y,g,.7,hw[g],model,"CAUSAL_PV_FIRST",0,before)
        require(it==2 and abs(st-en)<1e-7,"Periodic benchmark")
        require(float((y.demand_kw-x.demand_kw).abs().max())<1e-10 and float((y.pv_dc_available_kw-x.pv_dc_available_kw).abs().max())<1e-10,"Input parity")
        row=dict(group=g,cyclic_iterations=it,initial_above_floor_kwh=st,final_above_floor_kwh=en,**{k:met[k] for k in ("annual_demand_kwh","annual_import_kwh","annual_import_delta_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","max_store_residual_kwh","max_ac_energy_residual_kw","max_dc_energy_residual_kw","min_soc_fraction","max_soc_fraction","max_pcc_kva_proxy")})
        for pf in (.95,.98,1.):
            proxy=np.hypot(y.grid_import_kw,y.demand_kw*np.sqrt(1/pf**2-1))
            row["max_proxy_pf"+str(pf)]=float(proxy.max());row["proxy_fail_pf"+str(pf)]=int((proxy>5+1e-7).sum())
        energy[g]=y;em[g]=row;es.append(row)
        y.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
    import pandapower as pp
    from run_epm_validation import build_net
    delta=[];summary=[];count=0;counts={}
    for label,(pf,length) in zip(LABELS,FACTORS):
        a=frame(REF,PARENT,m,"annual_"+label+".csv")
        require(len(a)==26280 and a.strict_nominal.all() and not a.duplicated(["group","timestamp_lst"]).any(),"Qualified annual baseline")
        prior={g:a[a.group==g].set_index("timestamp_lst",drop=False) for g in GROUPS}
        require(all(z.index.tolist()==CLOCK_STR for z in prior.values()),"Annual clock")
        terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
        require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
        def solve(t,p):
            w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),8.,float(energy["B5"].at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
            require(abs(float(w["inverter_ac_kw"])-p)<1e-8,"P identity")
            return subset(w)
        for ts in ("2025-09-09 18:00:00","2025-09-09 12:00:00"):
            w=prior["B5"].loc[ts].to_dict();regression(solve(pd.Timestamp(ts),float(w["dispatch_p_kw"])),w);count+=1
        new=0;reused=0;shared=0;changed=0
        acc={g:[] for g in GROUPS}
        for t in CLOCK:
            ts=str(t);old={g:prior[g].loc[ts].to_dict() for g in GROUPS};fresh=[]
            for g in GROUPS:
                p=float(energy[g].at[t,"inverter_ac_kw"]);w=old[g];op=float(w["dispatch_p_kw"])
                if abs(p-op)<=1e-10:
                    v=subset(w)
                else:
                    changed+=1
                    match=next((x for x in old.values() if abs(float(x["dispatch_p_kw"])-p)<=1e-10),None)
                    if match is not None:
                        v=subset(match);origin="SIGNED_ANNUAL";reused+=1
                    else:
                        q=next((x for x in fresh if abs(x[0]-p)<=1e-10),None)
                        if q is not None:v=q[1];origin="REUSED_CAUSAL_SHARED";shared+=1
                        else:
                            require(new<EXPECTED[label][0],"AC cap")
                            v=solve(t,p);fresh.append((p,v));origin="NEW_AC";new+=1
                    require(abs(float(v["inverter_ac_kw"])-p)<1e-8,"Exact changed P")
                    delta.append(dict(strategy=label,pf=pf,length_factor=length,group=g,prior_p_kw=op,dispatch_p_kw=p,evidence_origin=origin,prior_strict_nominal=bool(w["strict_nominal"]),strict_nominal=strict(v),**v))
                acc[g].append(dict(strict_nominal=strict(v),**v))
        require((changed,new,reused,shared)==EXPECTED[label],"Independent pre-screen point counts")
        count+=new;counts[label]=dict(changed=changed,new_AC=new,reused_annual=reused,reused_shared=shared,regression_AC=2)
        for g in GROUPS:
            z=pd.DataFrame(acc[g]);ok=z.status.eq("CONVERGED");nom=z.strict_nominal
            loss=float(z.loss_kw.sum()) if ok.all() else None
            row=dict(strategy=label,pf=pf,length_factor=length,group=g,annual_rows=len(z),converged=int(ok.sum()),strict_pass=int(nom.sum()),strict_fail=int((~nom).sum()),below_095=int((z.min_v_pu<.95).sum()),below_097=int((z.min_v_pu<.97).sum()),above_105=int((z.max_v_pu>1.05).sum()),overload_trafo=int((z.max_trafo_pct>100).sum()),overload_line=int((z.max_line_pct>100).sum()),min_v_pu=float(z.min_v_pu.min()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),annual_loss_kwh=loss,annual_import_kwh=em[g]["annual_import_kwh"],annual_total_usd_historical=em[g]["annual_total_usd_historical"],loss_adjusted_historical_cost_usd=em[g]["annual_total_usd_historical"]+.29*loss if loss is not None else None)
            require(len(z)==8760,"Annual coverage");summary.append(row)
        print("WP2_CAUSAL_PROGRESS "+str((label,counts[label])),flush=True)
    require(len(delta)==2507 and count==977 and len(summary)==9 and len(es)==3,"Bounded point scope")
    pd.DataFrame(delta).to_csv(ART/"delta_ac.csv",index=False,lineterminator="\n")
    pd.DataFrame(summary).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    pd.DataFrame(es).to_csv(ART/"energy_summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_CAUSAL_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,policy="CURRENT_HOUR_PV_FIRST_R20_CYCLIC",energy_rows=26280,annual_overlay_rows=78840,changed_rows=len(delta),new_AC_case_hours=count,new_LP=0,counts=counts,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt));print("WP2_CAUSAL_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_CAUSAL_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["energy_rows"]==26280 and r["annual_overlay_rows"]==78840 and r["changed_rows"]==2507 and r["new_AC_case_hours"]==977 and r["new_LP"]==0,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for g in GROUPS:require(len(read_frame(files[g+"_R70_hourly.csv"]))==8760,"Energy clock")
    for n,k in (("delta_ac.csv",2507),("summary.csv",9),("energy_summary.csv",3)):
        require(len(pd.read_csv(ART/n))==k,"Table scope")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
