"""Independent ARCH01 stored evidence qualification. Standard library only, zero solves."""
import argparse,base64,io,json,math,zipfile
from pathlib import Path
from case1.workflows import b48_independent_archive_audit_v1 as a
ROOT=a.ROOT
DATA=ROOT/"case1/studies/architecture_comparison/outputs/arch01_2026-12-03"
PINS={"ARCH01_ENERGY":("e7ffcb8ac318da1178efe1003cc5e4888e343baef69c901effeca359d9f14f33",595659),"ARCH01_SAMPLED":("3696f4cb5202a96a0ac70b87ca9056b2d115983a443e2bba86429483e654f237",74180)}
A="H02 H03 H04 H24 H25 H26".split()
B="H01 H27 H28 H29 H34 H35".split()
PL={"C":["SUPPLY"],"K":["H04","H28"],"HA":["SUPPLY","H04"],"HB":["SUPPLY","H28"]}
check=a.check; sha=a.sha; num=a.number
def near(x,y,tol=1e-7):return abs(float(x)-float(y))<=tol
def js(b):return json.loads(b)
def run(out):
    check(out.is_relative_to(ROOT/"remote-research") and not out.exists(),"Fresh output")
    inv=js((DATA/"ORIGINAL_TRACE_ARCHIVE_INVENTORY.json").read_bytes())
    check(inv["pipeline"]==3149329159 and inv["job"]==18616416595 and inv["source_sha"]=="786feb5e0fcc8dc328a4f41c90e3598fd0ed7096","Source identity")
    E={}
    for k,(h,n) in PINS.items():
        raw=(DATA/(k+".zip")).read_bytes()
        check((sha(raw),len(raw))==(h,n),"Original archive")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"CRC/members")
            E[k]={f:z.read(f) for f in z.namelist()}
    e,s=E["ARCH01_ENERGY"],E["ARCH01_SAMPLED"]
    check(set(e)=={"energy_hourly.csv","per_site_proportional.csv","configuration.json","preflight.json","energy_receipt.json"} and set(s)=={"configuration.json","preflight.json","energy_receipt.json","sampled_ac.csv","sample_summary.csv","receipt.json"},"Exact members")
    for k in set(e)&set(s):check(e[k]==s[k],"Common member parity")
    er,rr,pre,cfg=map(js,[e["energy_receipt.json"],s["receipt.json"],e["preflight.json"],e["configuration.json"]])
    for k,r in [("PREFLIGHT",pre),("ENERGY",er),("RECEIPT",rr)]:check(r==js((DATA/(k+".json")).read_bytes()),"Trace receipt "+k)
    for files,r in [(e,er),(s,rr)]:
        check(set(r["output_sha256"])==set(files)-({"energy_receipt.json"} if files is e else {"receipt.json"}),"Hash coverage")
        for k,h in r["output_sha256"].items():check(sha(files[k])==h,"Member "+k)
    check(rr["status"]=="ARCH01_MATCHED_PLACEMENT_SAMPLED_ONLY" and rr["energy"]==er and rr["preflight_AC_solves"]==pre["regressions"]==28 and pre["max_abs_metric_delta"]<1e-7 and rr["annual_AC_solves"]==0 and rr["new_LP_attempts"]==1,"Execution gate")
    check(cfg["architecture"]==PL and pre["groups"]=={"A":A,"B":B} and cfg["panels"]==40 and cfg["battery_modules"]==8 and cfg["battery_power_dc_kw"]==cfg["inverter_kva"]==12 and cfg["transformer_kva"]==5 and cfg["energy_pf"]==.98 and cfg["loading_pu"]==.9 and cfg["physical_soc_min"]==.2,"Configuration")
    raw=a.text_source(a.BASE/"household_profiles_2025_excel_35.csv","74a66b2795769e564a41e859fab665fc3db65ae81dfdfc53e1addf6aa459dd8c")
    mapping=a.text_source(a.BASE/"fixed_house_to_profile_map.csv","81b736a29a1b2b3921663b58a267d8217d45e630881d215a182df7454e3471f9")
    pv=a.text_source(a.STUDY/"inputs/pv_availability_2025.csv","9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741")
    mp={x["house"]:x["profile_column"] for x in mapping}
    t,u=a.rows(e["energy_hourly.csv"]),a.rows(e["per_site_proportional.csv"])
    check(len(t)==len(u)==len(raw)==len(pv)==8760 and len(mp)==len(set(mp.values()))==35,"Chronology coverage")
    # Independently validate the original B48 parent and all four annual parent identities.
    rid="12_homes_MIN_HIST_COST_PVBESS_5kVA"
    parent=(a.DATA/(rid+".zip")).read_bytes()
    check(sha(parent)==cfg["original_41p_archive_sha256"]==pre["original_archive_sha256"]=="6b10c7ae3cdcbb6f89a6686469a06e3a186a886146e0a6afa44a993708916087","Original 41p archive")
    with zipfile.ZipFile(io.BytesIO(parent)) as z:
        check(z.testzip() is None,"Parent CRC")
        rec=js(z.read(rid+"_receipt.json"))
        for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"Parent member")
        old=a.rows(z.read(rid+"_hourly.csv"));original=a.rows(z.read(rid+"_sampled_ac.csv"))
    check(len(old)==8760 and len(original)==100 and set(rec["configuration"]["members"].split(";"))==set(A+B),"Original parent cohort")
    qual=js((a.STUDY/"B49_INDEPENDENT_QUALIFICATION_2026-12-02.json").read_bytes())
    check(qual["status"]=="B49_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS","Annual parents")
    q49={x["option"]:x for x in qual["cases"]};required={int(x["hour_index"]) for x in original}
    for opt,h in pre["original_annual_sha256"].items():
        b=(a.STUDY/"outputs/b49_2026-12-02"/(opt+"_B49_ANNUAL.zip")).read_bytes()
        check(sha(b)==h==q49[opt]["archive_sha256"],"Annual parent SHA")
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            check(z.testzip() is None,"Annual parent CRC")
            r=js(z.read("receipt.json"))
            for k,v in r["output_sha256"].items():check(sha(z.read(k))==v,"Annual parent member")
            rows=a.rows(z.read("annual_hourly.csv"))
        check(len(rows)==8760 and all(int(x["hour_index"])==i and a.flag(x["converged"]) for i,x in enumerate(rows)),"Annual parent rows")
        for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct"):
            required.update((min(range(8760),key=lambda i:num(rows[i][k])),max(range(8760),key=lambda i:num(rows[i][k]))))
    check(len(pre["original_annual_sha256"])==4,"Annual parent count")
    eta=math.sqrt(.95);mx={"dc":0.,"soc":0.,"ac":0.,"split":0.};tot={"annual_demand_kwh":0.,"annual_import_kwh":0.,"curtailment_dc_kwh":0.,"discharge":0.,"original_41p_import_kwh":0.,"group_A_net_surplus_hours":0,"group_B_net_surplus_hours":0}
    columns=["pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","curtailed_pv_dc_kw"]
    for i,(x,y) in enumerate(zip(t,u)):
        clock=a.datetime(2025,1,1)+a.timedelta(hours=i)
        check(all(a.datetime.fromisoformat(v)==clock for v in [x["timestamp_lst"],y["timestamp_lst"],raw[i]["timestamp"],pv[i]["timestamp_lst"],old[i]["timestamp_lst"]]),"Clock")
        da=sum(num(raw[i][mp[h]]) for h in A);db=sum(num(raw[i][mp[h]]) for h in B);d=da+db
        check(near(x["demand_kw"],d) and near(old[i]["demand_kw"],d),"Demand")
        for v,prev,n,pmax in [(x,t[i-1],8,12),(y,u[i-1],4,6)]:
            z={k:num(v[k]) for k in columns}
            check(all(w>=-1e-7 for w in z.values()),"Nonnegative device quantities")
            check(near(z["pv_dc_available_kw"],n*5*.435*num(pv[i]["pv_dc_kw_per_kwp"])) and near(z["pv_dc_generated_kw"]+z["curtailed_pv_dc_kw"],z["pv_dc_available_kw"]),"PV accounting")
            check(z["battery_charge_dc_kw"]<=pmax+1e-7 and z["battery_discharge_dc_kw"]/eta<=pmax+1e-7 and z["inverter_ac_kw"]<=pmax+1e-7,"Device port")
            check(n*.229-1e-7<=z["battery_soc_usable_kwh"]<=n*4.325+1e-7,"Physical SOC")
            dc=abs(z["pv_dc_generated_kw"]+z["battery_discharge_dc_kw"]-z["battery_charge_dc_kw"]-z["inverter_ac_kw"]/.95)
            soc=abs(z["battery_soc_usable_kwh"]-num(prev["battery_soc_usable_kwh"])-eta*z["battery_charge_dc_kw"]+z["battery_discharge_dc_kw"]/eta)
            check(max(dc,soc)<1e-5,"DC/SOC balance")
            mx["dc"]=max(mx["dc"],dc);mx["soc"]=max(mx["soc"],soc)
        for k in columns:mx["split"]=max(mx["split"],abs(num(x[k])-2*num(y[k])))
        ac=abs(num(x["inverter_ac_kw"])+num(x["grid_import_kw"])-d)
        check(ac<1e-5 and abs(num(x["grid_export_kw"]))<1e-7 and abs(num(x["unserved_kw"]))<1e-7 and num(x["grid_import_kw"])>=-1e-7,"AC energy-only balance")
        check(math.hypot(num(x["grid_import_kw"]),d*math.sqrt(1/.98**2-1))<=4.5+1e-5,"Energy transformer proxy")
        mx["ac"]=max(mx["ac"],ac)
        tot["annual_demand_kwh"]+=d;tot["annual_import_kwh"]+=num(x["grid_import_kw"]);tot["curtailment_dc_kwh"]+=num(x["curtailed_pv_dc_kw"]);tot["discharge"]+=num(x["battery_discharge_dc_kw"]);tot["original_41p_import_kwh"]+=num(old[i]["grid_import_kw"])
        tot["group_A_net_surplus_hours"]+=num(y["inverter_ac_kw"])>da+1e-7;tot["group_B_net_surplus_hours"]+=num(y["inverter_ac_kw"])>db+1e-7
    check(mx["split"]<1e-8,"Exact split")
    tot["physical_window_efc"]=tot.pop("discharge")/eta/(8*4.096)
    tot["self_sufficiency_pct"]=100*(1-tot["annual_import_kwh"]/tot["annual_demand_kwh"])
    for k,v in tot.items():check(near(v,er[k],1e-5),"Energy KPI "+k)
    check(near(er["annual_energy_equipment_usd"],er["annual_equipment_usd"]+.29*tot["annual_import_kwh"],1e-6),"Cost proxy")
    f=a.rows(s["sampled_ac.csv"]);summary=a.rows(s["sample_summary.csv"]);groups={};by={}
    for x in f:
        key=(x["topology"],x["condition"],x["architecture"]);i=int(x["hour_index"])
        check(key[0] in ("STAR","MST") and key[1] in ("REFERENCE","SEVERE") and key[2] in PL and 0<=i<8760,"Sample identity")
        check((key,i) not in by,"Duplicate row");by[key,i]=x;groups.setdefault(key,[]).append(x)
        check(a.datetime.fromisoformat(x["timestamp"])==a.datetime.fromisoformat(t[i]["timestamp_lst"]),"Sample clock")
        p=max(0.,num(t[i]["inverter_ac_kw"]));p1=num(x["site1_p_kw"]);p2=num(x["site2_p_kw"])
        check(near(x["total_p_kw"],p) and near(x["gross_kw"],t[i]["demand_kw"]) and near(p1+p2,p) and near(p1,p if key[2]=="C" else p/2) and near(p2,0 if key[2]=="C" else p/2),"Matched injections")
        check(a.flag(x["converged"]) and near(x["q_kvar"],0),"Converged Q0")
        mn,mxv,tf,ln,pp,ls,fl,tl=[num(x[k]) for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","loss_kw","feeder_loss_kw","transformer_loss_kw")]
        ok=mn>=.95-1e-8 and mxv<=1.05+1e-8 and tf<=100+1e-6 and ln<=100+1e-6 and pp>=-1e-6
        check(a.flag(x["all_lv_pass"])==ok and abs(pp-num(x["gross_kw"])+p-ls)<.002 and near(pp-num(x["gross_kw"])+p-ls,x["balance_residual_kw"],1e-8) and near(ls,fl+tl,1e-8) and min(fl,tl)>=-1e-8,"AC classification and loss balance")
        check(x["min_voltage_house"] in A+B and mn-1e-8<=num(x["site1_voltage_pu"])<=mxv+1e-8,"Site voltage")
        if key[2]=="C":check(x["site2_voltage_pu"]=="","Absent site")
        else:check(mn-1e-8<=num(x["site2_voltage_pu"])<=mxv+1e-8,"Second site voltage")
    ids=sorted({i for _,i in by})
    check(len(ids)==36 and required<=set(ids) and len(f)==576 and len(groups)==len(summary)==16,"Matrix and original sample inclusion")
    cases=[];contrasts=[];events=[]
    for key,rs in sorted(groups.items()):
        check(sorted(int(x["hour_index"]) for x in rs)==ids,"Identical hours")
        top,cond,label=key;geometry=next(x for x in pre["geometry"] if x["topology"]==top and x["condition"]==cond)
        check(all(near(x["route_m"],geometry["route_m"]) for x in rs),"Unchanged route")
        calc=dict(topology=top,condition=cond,architecture=label,points=len(rs),converged=len(rs),passed=sum(a.flag(x["all_lv_pass"]) for x in rs),min_lv_voltage_pu=min(num(x["min_lv_voltage_pu"]) for x in rs),max_lv_voltage_pu=max(num(x["max_lv_voltage_pu"]) for x in rs),peak_trafo_pct=max(num(x["trafo_loading_pct"]) for x in rs),peak_line_pct=max(num(x["line_loading_pct"]) for x in rs))
        for ref in [next(x for x in rr["cases"] if (x["topology"],x["condition"],x["architecture"])==key),next(x for x in summary if (x["topology"],x["condition"],x["architecture"])==key)]:
            for k,v in calc.items():check(v==ref[k] if isinstance(v,str) else near(v,ref[k]),"Summary "+k)
        cases.append(calc)
        if label=="C":continue
        rescued=lost=0;dv=[];dl=[];dt=[]
        for i in ids:
            x=by[(top,cond,"C"),i];y=by[key,i]
            c=a.flag(x["all_lv_pass"]);k=a.flag(y["all_lv_pass"])
            rescued+=not c and k;lost+=c and not k
            dv.append(num(y["min_lv_voltage_pu"])-num(x["min_lv_voltage_pu"]));dl.append(num(y["loss_kw"])-num(x["loss_kw"]));dt.append(num(y["trafo_loading_pct"])-num(x["trafo_loading_pct"]))
            events.append(dict(topology=top,condition=cond,architecture=label,hour_index=i,central_pass=c,alternative_pass=k,voltage_delta_pu=dv[-1],loss_delta_kw=dl[-1],trafo_delta_pct=dt[-1],central_min_house=x["min_voltage_house"],alternative_min_house=y["min_voltage_house"]))
        contrasts.append(dict(topology=top,condition=cond,architecture=label,points=len(ids),rescued=rescued,new_failures=lost,min_voltage_delta_pu=min(dv),max_voltage_delta_pu=max(dv),mean_sampled_loss_delta_kw=sum(dl)/len(dl),min_loss_delta_kw=min(dl),max_loss_delta_kw=max(dl),max_trafo_delta_pct=max(dt)))
    out.mkdir(parents=True)
    for name,rows in [("qualified_summary.csv",cases),("matched_contrasts.csv",contrasts),("matched_events.csv",events)]:a.write_table(out/name,rows)
    result=dict(status="ARCH01_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS",new_AC=0,new_LP=0,annual_aggregate_rows=len(t),annual_per_site_template_rows=len(u),sampled_ac_rows=len(f),distinct_hours=len(ids),original_required_hours=len(required),archives=2,crc_members=11,maximum_residuals=mx,energy=tot,cases=cases,contrasts=contrasts,output_sha256={k:sha((out/k).read_bytes()) for k in ("qualified_summary.csv","matched_contrasts.csv","matched_events.csv")})
    (out/"receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("ARCH01_AUDIT_RECEIPT "+json.dumps(result,allow_nan=False),flush=True)
    dest=out/"ARCH01_INDEPENDENT.zip"
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f!=dest:z.write(f,f.name)
    raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    print("ARCH01_AUDIT_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    for i,x in enumerate(chunks):print(f"ARCH01_AUDIT_CHUNK {i+1}/{len(chunks)} {x}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);run(p.parse_args().out.resolve())
