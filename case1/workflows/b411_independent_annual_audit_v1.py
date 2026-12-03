"""B411 independent stored evidence audit, zero AC/LP. Reuses B410 classification and accounting checks; adds signed crossed parents, loss components and matched contrasts.
"""
import argparse, csv, io, json, math, zipfile
from pathlib import Path
from case1.workflows import b48_independent_archive_audit_v1 as a

ROOT=a.ROOT
DATA=a.STUDY/"outputs/b411_2026-12-03"
NATIVE=a.STUDY/"outputs/b410_2026-12-03"
check=a.check
sha=a.sha
OPTIONS={f"N{n}_D{dr}_T{tr}_MST_SEVERE":(n,dr,tr,"MST","SEVERE") for n in (13,14) for dr,tr in ((5,10),(10,5))}
SAMPLES={(11,5):23,(13,5):25,(13,10):25,(14,5):31,(14,10):30}
MET=["min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw","min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]
DELTA=["demand_kw","grid_import_kw","pv_dc_available_kw","curtailed_pv_dc_kw","pv_dc_generated_kw","inverter_ac_kw","battery_charge_dc_kw","battery_discharge_dc_kw","battery_soc_usable_kwh","grid_export_kw","unserved_kw"]
TARIFF=.29 # Existing B48/B49 historical import tariff, not a new local tariff.

def close(x,y,tol=1e-7):
    return abs(float(x)-float(y))<=tol
def eq(x,y,tol=1e-7):
    if x is None or y is None:return x is y
    if isinstance(x,bool) or isinstance(y,bool):return type(x)==type(y) and x==y
    return close(x,y,tol)

def parent(n,rating,expected):
    rid=f"{n}_homes_MIN_HIST_COST_PVBESS_{rating}kVA"
    raw=(a.DATA/(rid+".zip")).read_bytes()
    item=expected[rid]
    check((sha(raw),len(raw))==(item["zip_sha256"],item["zip_bytes"]),"Parent original archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(z.testzip() is None,"Parent CRC")
        rec=json.loads(z.read(rid+"_receipt.json"))
        ext=json.loads((a.DATA/(rid+"_RECEIPT.json")).read_text(encoding="utf-8-sig"))
        check(rec==ext and rec["status"]=="B48_FIXED_DISPATCH_AND_SAMPLED_AC_ONLY","Parent receipt")
        check(rec["core_sha256"]==a.CORE and rec["preflight_sha256"]==a.PRE,"Parent core/preflight")
        for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"Parent member")
        tb=z.read(rid+"_hourly.csv");check(sha(tb)==rec["summary"]["trajectory_sha256"],"Parent trajectory")
        t=a.rows(tb);points=a.rows(z.read(rid+"_sampled_ac.csv"))
    check(len(t)==8760 and len(points)==item["ac_rows"]==item["converged"] and rec["configuration"]["house_count"]==n and rec["configuration"]["transformer_kva"]==rating,"Parent coverage")
    return rec,t,points,item["zip_sha256"]

def run(manifest,out):
    check(not out.exists() and out.is_relative_to(ROOT/"remote-research"),"Fresh output")
    m=json.loads(manifest.read_text(encoding="utf-8-sig"))
    check(m["pipeline_id"]==3147962440 and m["execution_sha"]=="9527de05a5759fbce41a8f9160e89d9bf50d2712" and m["source_sha"]=="0c86eafab654df8fc8d213f1cc63621d658f58b6","Pipeline identity")
    items=m["archives"]; expected={v["option"]:v for v in items}
    check(len(items)==len(expected)==4 and set(expected)==set(OPTIONS),"All four original archives required")
    check(len({v["job_id"] for v in items})==4,"Unique successful jobs")
    q=json.loads((a.STUDY/"B48_INDEPENDENT_QUALIFICATION_2026-12-02.json").read_text(encoding="utf-8"))
    check(q["status"]=="B48_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and q["archives"]==18,"Parent qualification")
    ex={v["run_id"]:v for v in q["cases"]}
    original={case+"_MIN_HIST_COST_PVBESS_"+rating+"kVA":(h,int(size)) for case,rating,h,size in (line.split() for line in a.ORIGINAL.strip().splitlines())}
    check(all((x["zip_sha256"],x["zip_bytes"])==original[k] for k,x in ex.items()),"Original parent trace parity")
    parents={n:{k:parent(n,k,ex) for k in (5,10)} for n in (13,14)}
    deltas={}
    for n,pa in parents.items():
        c5,c10=[pa[k][0]["configuration"] for k in (5,10)]
        for k in ("historical_case","site_id","group_id","members","equipment_id","task_key","panels","battery_modules","inverter_kva","battery_power_dc_kw","equipment_annual_usd"):
            check(c5[k]==c10[k],"Matched hardware/cohort "+k)
        delta={}
        for col in DELTA:
            ds=[abs(a.number(x[col])-a.number(y[col])) for x,y in zip(pa[5][1],pa[10][1])]
            delta[col]={"max_abs":max(ds),"hours_over_1e_7":sum(v>1e-7 for v in ds)}
        deltas[n]=delta
    summary=[];annual={};violations=[]; loss_summary=[]; hourly={} 
    for option,(n,dr,tr,top,cond) in OPTIONS.items():
        delta=deltas[n]
        item=expected[option];raw=(DATA/(option+"_B411_ANNUAL.zip")).read_bytes()
        check((sha(raw),len(raw))==(item["sha256"],item["bytes"]),option+" original SHA/size")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(sorted(z.namelist())==sorted(["configuration.json","annual_hourly.csv","dispatch_delta.json","loss_components.csv","receipt.json"]) and z.testzip() is None,option+" CRC/members")
            rec=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
            for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,option+" member "+k)
            check(set(rec["output_sha256"])=={"configuration.json","annual_hourly.csv","dispatch_delta.json","loss_components.csv"},"Member coverage")
            stored_delta=json.loads(z.read("dispatch_delta.json"));rows=a.rows(z.read("annual_hourly.csv")); components=a.rows(z.read("loss_components.csv"))
        ext=json.loads((DATA/(option+"_RECEIPT.json")).read_text(encoding="utf-8-sig"))
        check(rec==ext and rec["option"]==option and rec["status"]=="B411_ANNUAL_CROSSED_DISPATCH_COMPLETE" and rec["new_AC_solves"]==8760 and rec["new_LP_solves"]==0,option+" receipt")
        for col in DELTA:
            check(close(stored_delta[col]["max_abs"],delta[col]["max_abs"],1e-10) and stored_delta[col]["hours_over_1e_7"]==delta[col]["hours_over_1e_7"] and stored_delta[col]==rec["dispatch_delta"][col],"Dispatch delta "+col)
        pr,t,pts,parent_sha=parents[n][dr];c=pr["configuration"]
        pf,rf=(.98,1.) if cond=="REFERENCE" else (.95,1.6)
        identity=dict(option=option,house_count=n,dispatch_rating_kva=dr,network_rating_kva=tr,site_id=c["site_id"],members=c["members"],equipment_id=c["equipment_id"],inverter_kva=c["inverter_kva"],condition=cond,topology=top,pf=pf,route_factor=rf,layout="UNIFORM_AAC10",policy="Q0",placement="head",trajectory_sha256=pr["summary"]["trajectory_sha256"],archive_sha256=parent_sha,preflight_sha256=a.PRE,core_sha256=a.CORE,counterfactual=dr!=tr)
        check(all(cfg[k]==v for k,v in identity.items()),option+" configuration")
        samples={int(x["hour_index"]):x for x in pts if x["topology"]==top and x["condition"]==cond}
        check(len(samples)==SAMPLES[n,dr] and all(x["case_id"]==cfg["case_id"] and close(x["transformer_kva"],dr) and close(x["pf"],pf) and close(x["route_factor"],rf) for x in samples.values()),option+" sample geometry")
        check(close(cfg["route_m"],cfg["route_m"]) and float(cfg["route_m"])>0,"Finite route")
        check(cfg["workflow_sha256"]==sha((ROOT/"case1/workflows/b411_crossed_annual_v1.py").read_bytes().replace(b"\r\n",b"\n")),"Workflow identity")
        check(len(rows)==len(components)==8760,option+" annual length")
        feeder=transformer=0.; nominal=.03*tr/5; max_component_residual=0.
        flags=[];vals=[];parity=0;bad=0;loss=imports=0.;under=over=thermal=line=reverse=0
        for i,(x,y) in enumerate(zip(rows,t)):
            check(int(x["hour_index"])==i and a.datetime.fromisoformat(x["timestamp"])==a.datetime(2025,1,1)+a.timedelta(hours=i)==a.datetime.fromisoformat(y["timestamp_lst"]),option+" clock")
            for k,v in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
                check(close(x[k],y[v],1e-8),option+" signed input "+k)
            lc=components[i]
            check(int(lc["hour_index"])==i and a.datetime.fromisoformat(lc["timestamp"])==a.datetime.fromisoformat(x["timestamp"]) and a.flag(lc["converged"])==a.flag(x["converged"]),option+" component clock")
            check(close(lc["nominal_iron_loss_kw"],nominal,1e-12),"Nominal iron reference")
            check(a.flag(x["converged"]),option+" original convergence")
            fl,tl=a.number(lc["feeder_loss_kw"]),a.number(lc["transformer_loss_kw"])
            residual_l=abs(fl+tl-a.number(x["loss_kw"]))
            check(fl>=-1e-8 and tl>=-1e-8 and residual_l<1e-8,option+" component sum")
            feeder+=fl;transformer+=tl;max_component_residual=max(max_component_residual,residual_l)
            cv=a.flag(x["converged"]);ok=a.flag(x["all_lv_pass"]);hp=a.flag(x["screen_pass"]) if cv else False;check(float(x["q_kvar"])==0.,"Q0")
            if cv:
                v={k:a.number(x[k]) for k in MET}
                u=v["min_lv_voltage_pu"]<.95-1e-8;o=v["max_lv_voltage_pu"]>1.05+1e-8
                th=v["trafo_loading_pct"]>100+1e-6;ln=v["line_loading_pct"]>100+1e-6;rv=v["pcc_p_kw"]< -1e-6
                check(ok==not_any(u,o,th,ln,rv) and hp==not_any(v["min_voltage_pu"]<.95-1e-8,v["max_voltage_pu"]>1.05+1e-8,th,ln,rv),option+" classification")
                residual=v["pcc_p_kw"]-float(x["gross_kw"])+float(x["inverter_p_kw"])-v["loss_kw"]
                check(abs(residual)<.002 and close(residual,v["balance_residual_kw"]),option+" PCC balance")
                under+=u;over+=o;thermal+=th;line+=ln;reverse+=rv
                loss+=v["loss_kw"];imports+=max(0.,v["pcc_p_kw"]);vals.append(v)
            else:
                check(not ok and x["screen_pass"] in ("","False") and all(x[k]=="" for k in MET),option+" nonconvergence")
                bad+=1;u=o=th=ln=rv=False
            if not ok:violations.append(dict(option=option,hour_index=i,timestamp=x["timestamp"],undervoltage=u,overvoltage=o,transformer_overload=th,line_overload=ln,reverse=rv,nonconvergence=not cv))
            if dr==tr and i in samples:
                s=samples[i]
                check(all(x[k]==s[k] for k in ("converged","screen_pass","all_lv_pass")) and all(close(x[k],s[k]) for k in MET),option+" signed sample parity")
                parity+=1
            flags.append(ok)
        check(parity==rec["signed_sample_parity"]==0 and dr!=tr,option+" parity count")
        s=rec["summary"];complete=bad==0
        calc=dict(hours=8760,converged_hours=8760-bad,pass_hours=sum(flags),failed_hours=8760-sum(flags),nonconvergent_hours=bad,full_year_pass=all(flags),under_voltage_hours=under,over_voltage_hours=over,trafo_overload_hours=thermal,line_overload_hours=line,reverse_export_hours=reverse,min_voltage_pu=min((v["min_lv_voltage_pu"] for v in vals),default=None),max_voltage_pu=max((v["max_lv_voltage_pu"] for v in vals),default=None),peak_trafo_pct=max((v["trafo_loading_pct"] for v in vals),default=None),peak_line_pct=max((v["line_loading_pct"] for v in vals),default=None),max_balance_residual_kw=max((abs(v["balance_residual_kw"]) for v in vals),default=None),complete_converged_energy_accounting=complete,energy_only_import_kwh=sum(float(y["grid_import_kw"]) for y in t),ac_import_kwh=imports if complete else None,ac_loss_kwh=loss if complete else None,curtailment_dc_kwh=sum(float(y["curtailed_pv_dc_kw"]) for y in t),battery_discharge_dc_kwh=sum(float(y["battery_discharge_dc_kw"]) for y in t),annual_equipment_usd=c["equipment_annual_usd"],economically_feasible_design_claim=False)
        calc.update(energy_only_import_cost_usd=calc["energy_only_import_kwh"]*TARIFF,ac_import_cost_usd=imports*TARIFF if complete else None,ac_import_plus_der_equipment_usd=imports*TARIFF+c["equipment_annual_usd"] if complete else None)
        check(set(calc)==set(s) and all(eq(calc[k],s[k],1e-5) for k in calc),option+" independently recomputed summary")
        summary.append(dict(option=option,house_count=n,dispatch_rating_kva=dr,network_rating_kva=tr,topology=top,condition=cond,archive_sha256=item["sha256"],**calc))
        annual[option]=(flags,calc)
        hourly[option]=(cfg,rows)
        lc=rec["loss_components"]
        check(lc["complete"] is True and close(feeder,lc["feeder_loss_kwh"],1e-6) and close(transformer,lc["transformer_loss_kwh"],1e-6) and close(feeder+transformer,calc["ac_loss_kwh"],1e-6) and close(nominal,lc["nominal_iron_loss_kw"],1e-12) and close(nominal*8760,lc["nominal_iron_energy_kwh"],1e-8),option+" annual loss component parity")
        loss_summary.append(dict(option=option,feeder_loss_kwh=feeder,transformer_loss_kwh=transformer,total_loss_kwh=feeder+transformer,nominal_iron_reference_kwh=nominal*8760,max_hourly_component_residual_kw=max_component_residual))
    # Reopen independently qualified native parents. Match geometry and hourly
    # input fields against the crossed rows; do not claim new native AC parity.
    ni=json.loads((NATIVE/"ORIGINAL_TRACE_ARCHIVE_INVENTORY.json").read_text(encoding="utf-8-sig"))
    nq=json.loads((a.STUDY/"B410_INDEPENDENT_QUALIFICATION_2026-12-03.json").read_text(encoding="utf-8-sig"))
    check(ni["pipeline_id"]==3145523676 and nq["status"]=="B410_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and nq["annual_rows"]==61320,"Native qualification")
    native={x["option"]:x for x in ni["archives"]}; qualified={x["option"]:x for x in nq["cases"]}
    for n in (13,14):
        for r in (5,10):
            opt=f"N{n}_D{r}_T{r}_MST_SEVERE"; item=native[opt]
            raw=(NATIVE/(opt+"_B410_ANNUAL.zip")).read_bytes()
            check((sha(raw),len(raw))==(item["sha256"],item["bytes"]) and sha(raw)==qualified[opt]["archive_sha256"],"Native original identity")
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                check(z.testzip() is None,"Native CRC")
                rec=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
                for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"Native member hash")
                rows=a.rows(z.read("annual_hourly.csv"))
            check(len(rows)==8760 and all(int(x["hour_index"])==i and a.flag(x["converged"]) for i,x in enumerate(rows)),"Native coverage")
            flags=[a.flag(x["all_lv_pass"]) for x in rows]
            check(8760-sum(flags)==qualified[opt]["failed_hours"],"Native classified rows")
            annual[opt]=(flags,qualified[opt]);hourly[opt]=(cfg,rows)
    contrasts=[]; events=[]
    def contrast(label,old,new):
        x,s=annual[old];y,t=annual[new]
        c0,r0=hourly[old];c1,r1=hourly[new]
        for k in ("case_id","site_id","members","equipment_id","inverter_kva","pf","route_factor","layout","policy","placement","route_m"):
            check(c0[k]==c1[k],"Matched case "+k)
        same_dispatch=c0["dispatch_rating_kva"]==c1["dispatch_rating_kva"]
        changed=0; rescued_changed=0; lost_changed=0
        for i,(u,v) in enumerate(zip(r0,r1)):
            check(u["timestamp"]==v["timestamp"] and close(u["gross_kw"],v["gross_kw"],1e-8) and close(u["pv_dc_available_kw"],v["pv_dc_available_kw"],1e-8),"Matched hourly clock/load/PV")
            ch=not close(u["inverter_p_kw"],v["inverter_p_kw"])
            changed+=ch
            if same_dispatch:
                check(not ch and close(u["battery_soc_usable_kwh"],v["battery_soc_usable_kwh"],1e-8) and c0["trajectory_sha256"]==c1["trajectory_sha256"],"Fixed dispatch identity")
            rescued_changed+=bool(not x[i] and y[i] and ch);lost_changed+=bool(x[i] and not y[i] and ch)
            if not x[i] or not y[i]:
                events.append(dict(contrast=label,old=old,new=new,hour_index=i,timestamp=u["timestamp"],old_pass=x[i],new_pass=y[i],dispatch_changed=ch,old_vmin_pu=u["min_lv_voltage_pu"],new_vmin_pu=v["min_lv_voltage_pu"],old_trafo_pct=u["trafo_loading_pct"],new_trafo_pct=v["trafo_loading_pct"]))
        rescued=sum(not i and j for i,j in zip(x,y));lost=sum(i and not j for i,j in zip(x,y))
        check(s["failed_hours"]-t["failed_hours"]==rescued-lost,"Matched classification conservation")
        contrasts.append(dict(contrast=label,old=old,new=new,hours=8760,rescued=rescued,lost=lost,both_failed=sum(not i and not j for i,j in zip(x,y)),both_passed=sum(i and j for i,j in zip(x,y)),dispatch_changed_hours=changed,rescued_changed=rescued_changed,lost_changed=lost_changed,loss_delta_kwh=t["ac_loss_kwh"]-s["ac_loss_kwh"]))
    for n in (13,14):
        def opt(d,t):return f"N{n}_D{d}_T{t}_MST_SEVERE"
        for d in (5,10):contrast("fixed_dispatch_rating",opt(d,5),opt(d,10))
        for t in (5,10):contrast("fixed_rating_dispatch",opt(5,t),opt(10,t))
        contrast("native_joint_change",opt(5,5),opt(10,10))
    out.mkdir(parents=True)
    for name,data in (("annual_summary.csv",summary),("contrasts.csv",contrasts),("violations.csv",violations),("loss_components_summary.csv",loss_summary),("matched_events.csv",events)):
        if data:a.write_table(out/name,data)
    result=dict(status="B411_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS",archives=4,crc_members=20,member_sha_checks=16,annual_rows=35040,native_comparison_rows=35040,signed_sample_parity=0,new_LP=0,new_AC=0,dispatch_delta=deltas,cases=summary,contrasts=contrasts,loss_components=loss_summary,output_sha256={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")})
    (out/"audit_receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B411_INDEPENDENT_RECEIPT "+json.dumps(result,allow_nan=False),flush=True)
    import base64
    dest=out/"B411_INDEPENDENT_AUDIT.zip"
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f!=dest:z.write(f,f.name)
    raw=dest.read_bytes(); encoded=base64.b64encode(raw).decode("ascii")
    print("B411_AUDIT_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,chunk in enumerate(chunks):print(f"B411_AUDIT_CHUNK {i+1}/{len(chunks)} {chunk}",flush=True)

def not_any(*args):return not any(args)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args();run(args.manifest.resolve(),args.out.resolve())
