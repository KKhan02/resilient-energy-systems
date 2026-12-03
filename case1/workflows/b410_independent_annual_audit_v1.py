"""B410 independent stored annual evidence audit; standard library, zero AC/LP solves.
Requires original trace SHA/size manifest for all seven native jobs. Reject partial coverage.
"""
import argparse, csv, io, json, math, zipfile
from pathlib import Path
from case1.workflows import b48_independent_archive_audit_v1 as a

ROOT=a.ROOT
DATA=a.STUDY/"outputs/b410_2026-12-03"
check=a.check
sha=a.sha
OPTIONS={f"N{n}_D{r}_T{r}_{top}_SEVERE":(n,r,r,top,"SEVERE")
         for n,ratings,tops in ((11,(5,),("MST",)),(13,(5,10),("MST",)),(14,(5,10),("STAR","MST"))) for r in ratings for top in tops}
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
    check(m["pipeline_id"]==3145523676 and m["execution_sha"]=="8d08420a4056bf3dc23c48f732f44ada59783a25","Pipeline identity")
    items=m["archives"]; expected={v["option"]:v for v in items}
    check(len(items)==len(expected)==7 and set(expected)==set(OPTIONS),"All seven original archives required")
    check(len({v["job_id"] for v in items})==7,"Unique successful jobs")
    q=json.loads((a.STUDY/"B48_INDEPENDENT_QUALIFICATION_2026-12-02.json").read_text(encoding="utf-8"))
    check(q["status"]=="B48_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and q["archives"]==18,"Parent qualification")
    ex={v["run_id"]:v for v in q["cases"]}
    original={case+"_MIN_HIST_COST_PVBESS_"+rating+"kVA":(h,int(size)) for case,rating,h,size in (line.split() for line in a.ORIGINAL.strip().splitlines())}
    check(all((x["zip_sha256"],x["zip_bytes"])==original[k] for k,x in ex.items()),"Original parent trace parity")
    parents={n:{k:parent(n,k,ex) for k in (5,10)} for n in (11,13,14)}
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
    summary=[];annual={};violations=[]
    for option,(n,dr,tr,top,cond) in OPTIONS.items():
        delta=deltas[n]
        item=expected[option];raw=(DATA/(option+"_B410_ANNUAL.zip")).read_bytes()
        check((sha(raw),len(raw))==(item["sha256"],item["bytes"]),option+" original SHA/size")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(sorted(z.namelist())==sorted(["configuration.json","annual_hourly.csv","dispatch_delta.json","receipt.json"]) and z.testzip() is None,option+" CRC/members")
            rec=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
            for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,option+" member "+k)
            check(set(rec["output_sha256"])=={"configuration.json","annual_hourly.csv","dispatch_delta.json"},"Member coverage")
            stored_delta=json.loads(z.read("dispatch_delta.json"));rows=a.rows(z.read("annual_hourly.csv"))
        ext=json.loads((DATA/(option+"_RECEIPT.json")).read_text(encoding="utf-8-sig"))
        check(rec==ext and rec["option"]==option and rec["status"]=="B410_ANNUAL_FIXED_DISPATCH_COMPLETE" and rec["new_AC_solves"]==8760 and rec["new_LP_solves"]==0,option+" receipt")
        for col in DELTA:
            check(close(stored_delta[col]["max_abs"],delta[col]["max_abs"],1e-10) and stored_delta[col]["hours_over_1e_7"]==delta[col]["hours_over_1e_7"] and stored_delta[col]==rec["dispatch_delta"][col],"Dispatch delta "+col)
        pr,t,pts,parent_sha=parents[n][dr];c=pr["configuration"]
        pf,rf=(.98,1.) if cond=="REFERENCE" else (.95,1.6)
        identity=dict(option=option,house_count=n,dispatch_rating_kva=dr,network_rating_kva=tr,site_id=c["site_id"],members=c["members"],equipment_id=c["equipment_id"],inverter_kva=c["inverter_kva"],condition=cond,topology=top,pf=pf,route_factor=rf,layout="UNIFORM_AAC10",policy="Q0",placement="head",trajectory_sha256=pr["summary"]["trajectory_sha256"],archive_sha256=parent_sha,preflight_sha256=a.PRE,core_sha256=a.CORE,counterfactual=dr!=tr)
        check(all(cfg[k]==v for k,v in identity.items()),option+" configuration")
        samples={int(x["hour_index"]):x for x in pts if x["topology"]==top and x["condition"]==cond}
        check(len(samples)==SAMPLES[n,dr] and all(x["case_id"]==cfg["case_id"] and close(x["transformer_kva"],dr) and close(x["pf"],pf) and close(x["route_factor"],rf) for x in samples.values()),option+" sample geometry")
        check(close(cfg["route_m"],cfg["route_m"]) and float(cfg["route_m"])>0,"Finite route")
        check(cfg["workflow_sha256"]==sha((ROOT/"case1/workflows/b410_intermediate_annual_v1.py").read_bytes().replace(b"\r\n",b"\n")),"Workflow identity")
        check(len(rows)==8760,option+" annual length")
        flags=[];vals=[];parity=0;bad=0;loss=imports=0.;under=over=thermal=line=reverse=0
        for i,(x,y) in enumerate(zip(rows,t)):
            check(int(x["hour_index"])==i and a.datetime.fromisoformat(x["timestamp"])==a.datetime(2025,1,1)+a.timedelta(hours=i)==a.datetime.fromisoformat(y["timestamp_lst"]),option+" clock")
            for k,v in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
                check(close(x[k],y[v],1e-8),option+" signed input "+k)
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
        check(parity==rec["signed_sample_parity"]==SAMPLES[n,dr],option+" parity count")
        s=rec["summary"];complete=bad==0
        calc=dict(hours=8760,converged_hours=8760-bad,pass_hours=sum(flags),failed_hours=8760-sum(flags),nonconvergent_hours=bad,full_year_pass=all(flags),under_voltage_hours=under,over_voltage_hours=over,trafo_overload_hours=thermal,line_overload_hours=line,reverse_export_hours=reverse,min_voltage_pu=min((v["min_lv_voltage_pu"] for v in vals),default=None),max_voltage_pu=max((v["max_lv_voltage_pu"] for v in vals),default=None),peak_trafo_pct=max((v["trafo_loading_pct"] for v in vals),default=None),peak_line_pct=max((v["line_loading_pct"] for v in vals),default=None),max_balance_residual_kw=max((abs(v["balance_residual_kw"]) for v in vals),default=None),complete_converged_energy_accounting=complete,energy_only_import_kwh=sum(float(y["grid_import_kw"]) for y in t),ac_import_kwh=imports if complete else None,ac_loss_kwh=loss if complete else None,curtailment_dc_kwh=sum(float(y["curtailed_pv_dc_kw"]) for y in t),battery_discharge_dc_kwh=sum(float(y["battery_discharge_dc_kw"]) for y in t),annual_equipment_usd=c["equipment_annual_usd"],economically_feasible_design_claim=False)
        calc.update(energy_only_import_cost_usd=calc["energy_only_import_kwh"]*TARIFF,ac_import_cost_usd=imports*TARIFF if complete else None,ac_import_plus_der_equipment_usd=imports*TARIFF+c["equipment_annual_usd"] if complete else None)
        check(set(calc)==set(s) and all(eq(calc[k],s[k],1e-5) for k in calc),option+" independently recomputed summary")
        summary.append(dict(option=option,house_count=n,dispatch_rating_kva=dr,network_rating_kva=tr,topology=top,condition=cond,archive_sha256=item["sha256"],**calc))
        annual[option]=(flags,calc)
    contrasts=[]
    def contrast(label,old,new):
        x,s=annual[old];y,t=annual[new]
        contrasts.append(dict(contrast=label,old=old,new=new,hours=8760,rescued=sum(not i and j for i,j in zip(x,y)),lost=sum(i and not j for i,j in zip(x,y)),both_failed=sum(not i and not j for i,j in zip(x,y)),loss_delta_kwh=None if s["ac_loss_kwh"] is None or t["ac_loss_kwh"] is None else t["ac_loss_kwh"]-s["ac_loss_kwh"]))
    for r in (5,10):
        contrast("N14_fixed_rating_and_dispatch_topology",f"N14_D{r}_T{r}_STAR_SEVERE",f"N14_D{r}_T{r}_MST_SEVERE")
    for n,top in ((13,"MST"),(14,"STAR"),(14,"MST")):
        contrast("native_rating_and_dispatch_joint_change",f"N{n}_D5_T5_{top}_SEVERE",f"N{n}_D10_T10_{top}_SEVERE")
    out.mkdir(parents=True)
    for name,data in (("annual_summary.csv",summary),("contrasts.csv",contrasts),("violations.csv",violations)):
        if data:a.write_table(out/name,data)
    result=dict(status="B410_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS",archives=7,crc_members=28,member_sha_checks=21,annual_rows=61320,signed_sample_parity=195,new_LP=0,new_AC=0,dispatch_delta=deltas,cases=summary,contrasts=contrasts,output_sha256={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")})
    (out/"audit_receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B410_INDEPENDENT_RECEIPT "+json.dumps(result,allow_nan=False),flush=True)

def not_any(*args):return not any(args)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args();run(args.manifest.resolve(),args.out.resolve())
