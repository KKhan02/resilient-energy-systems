"""WP2 R70 fixed-hardware full-year constrained dispatch; reference sample replay only."""
from __future__ import annotations
import csv, gc, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,prepare,signed,gate,require,sha,canonical,destination,publish_exact
from wp2_retained_dispatch import CASES,ENERGY,EXTRA,bounds,metrics,fixed_settings,load_existing_pypsa_model
REF="fae1c2a2d2b6ce8204ea95b4b5f84bfe92838f02"
PARENT=BASE+"retention_night_regions/pipeline_3163213001/"
MAN_SHA="e8b482a523f6f03f89ead9d6d43777aef2c2bc29982d1ec9db6223fd8004f6e1"
SAMPLE_REF="6e998062372802b79bcddf275a4037c0c721593b"
SAMPLE=BASE+"retention_ac/pipeline_3161443286/sample.csv"
SAMPLE_SHA="a776796a5c2e81d9de5ab1f41896f77a277ef57bea6ab1a5991ec74855acc910"
MODE="wp2-retention-constrained"
ART=ROOT/"remote-research"/MODE
GROUPS=("B5","B6","B7")
ENERGY_NAMES=tuple(g+"_R70_hourly.csv" for g in GROUPS)
NAMES=ENERGY_NAMES+("sample.csv","constraints.csv","summary.csv","receipt.json")
def solve_constrained(ref,hw,model,corridors):
    # Same investment pins and retained SOC window as the qualified WP2 energy-only solve.
    demand=ref.demand_kw.copy();pv=(ref.pv_dc_available_kw/(hw.panels*model.PANEL_KW)).clip(0,1)
    require(np.max(np.abs(pv*hw.panels*model.PANEL_KW-ref.pv_dc_available_kw))<1e-7,"PV source rounding")
    settings=fixed_settings(model,hw)
    require(hw.battery_power_dc_kw<=hw.battery_modules*2.24+1e-6,"Legacy bank current screen")
    n=model.make_network(demand,pv,settings)
    n.optimize.create_model();model.add_investment_constraints(n,settings)
    lp=n.model
    lp.add_constraints(model.ETA_INV*lp.variables["Link-p_nom"].sel(name="PV_INVERTER")==hw.inverter_kva,name="fixed_reference_inverter_kva")
    lp.add_constraints(lp.variables["Link-p_nom"].sel(name="BAT_DISCHARGE")==hw.battery_power_dc_kw,name="fixed_reference_battery_dc_kw")
    low,high,_=bounds(hw,.7);e=lp.variables["Store-e"].sel(name="BATTERY")
    lp.add_constraints(e>=low,name="retained_SOC_floor");lp.add_constraints(e<=high,name="retained_SOC_ceiling")
    inv=lp.variables["Link-p"].sel(name="PV_INVERTER")
    for i,(ts,(lo,hi)) in enumerate(sorted(corridors.items())):
        require(ts in n.snapshots and 0<=lo<=hi<=hw.inverter_kva+1e-6,"Corridor domain")
        ac=model.ETA_INV*inv.sel(snapshot=ts)
        lp.add_constraints(ac>=lo,name="AC_P_LO_%02d"%i)
        lp.add_constraints(ac<=hi,name="AC_P_HI_%02d"%i)
    status,condition=n.optimize.solve_model(solver_name=settings.solver_name)
    if condition=="infeasible":return None,str(status)+"/"+str(condition)
    require(status=="ok" and condition=="optimal","Solver returned "+str(status)+"/"+str(condition))
    require(bool(n.stores.at["BATTERY","e_cyclic"]),"Cyclic Store")
    require(abs(float(n.stores.at["BATTERY","e_nom_opt"])-hw.battery_modules*model.BATTERY_USABLE_KWH)<1e-6,"Installed battery nameplate changed")
    f=model.extract(n,settings,demand);s=model.summarize(n,f,settings,"WP2_R70_CONSTRAINED")
    require(abs(float(s["annual_equipment_usd"])-hw.annual_equipment_usd)<1e-5,"Equipment cost changed")
    require(float((f.demand_kw-ref.demand_kw).abs().max())<=1e-8 and float((f.pv_dc_available_kw-ref.pv_dc_available_kw).abs().max())<=1e-7,"Changed source")
    for t,(lo,hi) in corridors.items():require(lo-1e-6<=float(f.at[t,"inverter_ac_kw"])<=hi+1e-6,"Solved corridor")
    return f,str(status)+"/"+str(condition)
def produce():
    pipeline=gate();plan,v6,ids,trace,frames,hws,sigs,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    model=load_existing_pypsa_model(ROOT)
    man=json.loads(signed(REF,PARENT+"publication_manifest.json",MAN_SHA))
    require(man["pipeline_id"]=="3163213001" and len(man["files"])==4,"Parent manifest")
    for path,info in man["files"].items():require(len(signed(REF,path,info["sha256"]))==info["bytes"],"Parent size")
    probes=pd.read_csv(io.BytesIO(signed(REF,PARENT+"probes.csv",man["files"][PARENT+"probes.csv"]["sha256"])),float_precision="round_trip")
    regions=pd.read_csv(io.BytesIO(signed(REF,PARENT+"summary.csv",man["files"][PARENT+"summary.csv"]["sha256"])),float_precision="round_trip")
    original=pd.read_csv(io.BytesIO(signed(SAMPLE_REF,SAMPLE,SAMPLE_SHA)),float_precision="round_trip")
    require(len(probes)==776 and len(regions)==30 and len(original)==960,"Parent scope")
    rr=regions[(regions.pf==.98)&(regions.length_factor==1.)]
    require(len(rr)==9 and rr.classification.eq("SAMPLED_FEASIBLE_WITNESS").all(),"Reference regions")
    corridors={};constraints=[]
    for w in rr.to_dict("records"):
        t=pd.Timestamp(w["timestamp_lst"])
        z=probes[(probes.pf==.98)&(probes.length_factor==1.)&(probes.timestamp_lst==str(t))&
                 probes.status.eq("CONVERGED")&probes.ac_feasible&
                 (probes.min_v_pu>=.95)&(probes.max_v_pu<=1.05)&(probes.max_trafo_pct<=100)&(probes.max_line_pct<=100)].sort_values("inverter_ac_kw")
        require(len(z)>0 and z.night_reactive_disabled.all() and z.q_selected_kvar.abs().max()<1e-10,"Nominal witness")
        lo=z.iloc[0];hi=z.iloc[-1];corridors[t]=(float(lo.inverter_ac_kw),float(hi.inverter_ac_kw))
        constraints.append(dict(timestamp_lst=str(t),p_min_kw=float(lo.inverter_ac_kw),p_max_kw=float(hi.inverter_ac_kw),
            low_witness_min_v_pu=float(lo.min_v_pu),high_witness_min_v_pu=float(hi.min_v_pu),
            nominal_witness_count=len(z),source_region_commit=REF,interpretation="PROVISIONAL_SAMPLED_CORRIDOR"))
    require(len(corridors)==9,"Unique constraint timestamps")
    ART.mkdir(parents=True,exist_ok=False)
    terr=v6.new_territory(ROOT,"A0","94022",ids,1.);net,meta=build_net(terr,"head")
    require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
    times=[pd.Timestamp(t) for t in plan["common_hours"]];require(len(times)==40 and set(corridors).issubset(times),"Sample coverage")
    ac=[];summ=[];new=0;reused=0;regression=0;outcomes={}
    for g in GROUPS:
        hw=hws[g];f=frames[g,70];base,_=metrics(f,g,.7,hw,model,"ORIGINAL",0)
        prior=original[(original.group==g)&(original.retention_pct==70)&(original.pf==.98)&(original.length_factor==1.)]
        require(len(prior)==40 and set(prior.timestamp_lst)==set(map(str,times)),"Sample source")
        def solve(t,p):
            return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],.98,float(p),hw.inverter_kva,float(f.at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        w=prior.sort_values(["min_v_pu","timestamp_lst"]).iloc[0]
        r=solve(pd.Timestamp(w.timestamp_lst),float(w.inverter_ac_kw));regression+=1
        require(r["status"]==w.status=="CONVERGED" and bool(r["ac_feasible"])==bool(w.ac_feasible),"Source witness class")
        for n,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
            require(abs(float(r[n])-float(w[n]))<=tol,"Regression "+n)
        print("WP2_CONSTRAINED_LP_START "+g,flush=True)
        x,solver=solve_constrained(f,hw,model,corridors)
        if x is None:
            (ART/(g+"_R70_hourly.csv")).write_bytes(("timestamp_lst,"+",".join(ENERGY+EXTRA)+"\n").encode())
            outcomes[g]="LP_INFEASIBLE_NO_TRAJECTORY"
            summ.append(dict(group=g,solver=solver,status=outcomes[g],annual_energy_hours=0,original_sample_failures=int((~prior.ac_feasible).sum()),sample_rows=0,annual_AC_verified=False))
            continue
        met,x=metrics(x,g,.7,hw,model,"OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY",1,base)
        require(met["annual_import_delta_kwh"]>=-1e-4,"Constrained optimum unexpectedly improves original")
        x.loc[:,list(ENERGY+EXTRA)].to_csv(ART/(g+"_R70_hourly.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        rows=[]
        for t in times:
            w=prior[prior.timestamp_lst==str(t)].iloc[0].to_dict()
            p=float(x.at[t,"inverter_ac_kw"]);op=float(w["inverter_ac_kw"])
            require(abs(op-float(f.at[t,"inverter_ac_kw"]))<1e-6,"Original P")
            if abs(p-op)<=1e-10:
                r={k:v for k,v in w.items() if k not in ("group","retention_pct","pf","length_factor","source_energy_sha256","evidence_origin")}
                origin="REUSED_EXACT_P";reused+=1
            else:
                r=solve(t,p);origin="NEW_AC";new+=1
            rows.append(dict(group=g,retention_pct=70,pf=.98,length_factor=1.,evidence_origin=origin,corrected_p_kw=p,
                original_p_kw=op,original_feasible=bool(w["ac_feasible"]),original_min_v_pu=float(w["min_v_pu"]),
                original_trafo_pct=float(w["max_trafo_pct"]),original_loss_kw=float(w["loss_kw"]),**r))
        ac.extend(rows);good=[r for r in rows if r["status"]=="CONVERGED"];passing=[r for r in good if r["ac_feasible"]]
        outcomes[g]="OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY"
        summ.append(dict(group=g,solver=solver,status=outcomes[g],annual_energy_hours=8760,original_sample_failures=int((~prior.ac_feasible).sum()),
            sample_rows=len(rows),converged=len(good),feasible=len(passing),rescued=sum(not r["original_feasible"] and r["ac_feasible"] for r in rows),
            new_failures=sum(r["original_feasible"] and not r["ac_feasible"] for r in rows),
            persistent_failures=sum(not r["original_feasible"] and not r["ac_feasible"] for r in rows),
            min_sample_v_pu=min(float(r["min_v_pu"]) for r in good) if good else None,
            max_sample_trafo_pct=max(float(r["max_trafo_pct"]) for r in good) if good else None,
            sample_loss_delta_kwh=sum(float(r["loss_kw"])-r["original_loss_kw"] for r in good) if len(good)==40 else None,
            original_import_kwh=base["annual_import_kwh"],corrected_import_kwh=met["annual_import_kwh"],import_delta_kwh=met["annual_import_delta_kwh"],
            original_self_sufficiency_pct=base["self_sufficiency_pct"],corrected_self_sufficiency_pct=met["self_sufficiency_pct"],
            original_curtailment_kwh=base["curtailment_kwh"],corrected_curtailment_kwh=met["curtailment_kwh"],
            original_throughput_kwh=base["store_throughput_kwh"],corrected_throughput_kwh=met["store_throughput_kwh"],
            original_annual_cost_usd=base["annual_total_usd_historical"],corrected_annual_cost_usd=met["annual_total_usd_historical"],
            min_physical_soc=met["min_soc_fraction"],max_physical_soc=met["max_soc_fraction"],max_store_residual_kwh=met["max_store_residual_kwh"],
            changed_p_hours=int((abs(x.inverter_ac_kw-f.inverter_ac_kw)>1e-6).sum()),annual_AC_verified=False))
        print("WP2_CONSTRAINED_RESULT "+json.dumps(summ[-1],sort_keys=True,allow_nan=False),flush=True)
        del x;gc.collect()
    optimal=sum(v=="OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY" for v in outcomes.values())
    require(len(summ)==len(outcomes)==3 and len(ac)==new+reused==40*optimal and regression==3 and new<=120,"Scope")
    if ac:pd.DataFrame(ac).to_csv(ART/"sample.csv",index=False,lineterminator="\n")
    else:(ART/"sample.csv").write_bytes(b"group,retention_pct,pf,length_factor,evidence_origin,timestamp_lst,status,ac_feasible\n")
    pd.DataFrame(constraints).to_csv(ART/"constraints.csv",index=False,lineterminator="\n")
    pd.DataFrame(summ).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_CONSTRAINED_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,original_sample_sha256=SAMPLE_SHA,
        retention_pct=70,factor="PF98_L10",constraints=9,new_LP=3,optimal_LP=optimal,outcomes=outcomes,annual_energy_rows=8760*optimal,
        sample_rows=len(ac),new_sample_AC=new,reused_sample_AC=reused,regression_checks=regression,new_AC_case_hours=new+regression,
        annual_AC_verified=False,continuous_region_certified=False,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_CONSTRAINED_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_CONSTRAINED_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA and r["original_sample_sha256"]==SAMPLE_SHA,"Identity")
    require(r["retention_pct"]==70 and r["factor"]=="PF98_L10" and r["constraints"]==9 and r["new_LP"]==3 and r["regression_checks"]==3 and r["sample_rows"]==40*r["optimal_LP"]==r["new_sample_AC"]+r["reused_sample_AC"] and r["new_AC_case_hours"]==r["new_sample_AC"]+3 and r["annual_energy_rows"]==8760*r["optimal_LP"] and not r["annual_AC_verified"] and not r["continuous_region_certified"],"Scope")
    require(set(r["outcomes"])==set(GROUPS) and sum(v=="OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY" for v in r["outcomes"].values())==r["optimal_LP"] and set(r["outcomes"].values()).issubset({"OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY","LP_INFEASIBLE_NO_TRAJECTORY"}),"Outcomes")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("sample.csv",r["sample_rows"]),("constraints.csv",9),("summary.csv",3)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    for g in GROUPS:
        rows=list(csv.DictReader(io.StringIO(files[g+"_R70_hourly.csv"].decode())))
        expected=8760 if r["outcomes"][g]=="OPTIMAL_CONSTRAINED_ENERGY_SAMPLE_ONLY" else 0
        require(len(rows)==expected,"Energy rows "+g)
        if expected:require([x["timestamp_lst"] for x in rows]==pd.date_range("2025-01-01",periods=8760,freq="h").strftime("%Y-%m-%d %H:%M:%S").tolist(),"Chronology "+g)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=3,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
