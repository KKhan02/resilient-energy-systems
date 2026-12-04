"""ARCH02 independent stored annual evidence audit; standard library, no AC/LP."""
import argparse,base64,io,json,zipfile
from pathlib import Path
from case1.workflows import b48_independent_archive_audit_v1 as a
ROOT=a.ROOT; check=a.check; sha=a.sha; num=a.number
BASE=ROOT/"case1/studies/architecture_comparison/outputs"
D=BASE/"arch02_2026-12-04"
P=BASE/"arch01_2026-12-03"
PINS={
"MST_SEVERE_C":"dca2c0d5a80dcf273ea5e833b86582455f57d8f42cd28581060ea0ccbb420774",
"MST_SEVERE_K":"123d518c6554aad560973d577793bc980031c3644d363c07d405c07a94380482",
"MST_SEVERE_HA":"da42d587909d936dc92c68d8efe1f401ea0b32f22db25cc2ba1d7d83db078148",
"MST_SEVERE_HB":"cdaf7c0a679c7b9caf7093d7488d06c76f9582d44cbb787341846c636791e93b",
"MST_REFERENCE_C":"1a5b40fb3693a81585d582147ef6fc282f35aaef62ac7357b249a44ad3216cb6",
"MST_REFERENCE_K":"9b0926532cfd507b9aa85a1a4c52f2ebc9d7361ef67c8244bd8fb5f8250e55f8",
"STAR_SEVERE_C":"f634842b725338ef042d524cb4d092e62d11f82a3e5edf6f8323a774ba3bd15f",
"STAR_SEVERE_K":"070e029f35a4ad31e83389b083b08cb51bd5fbc5736d42bbdf5f0153ff636c81"}
PL={"C":["SUPPLY"],"K":["H04","H28"],"HA":["SUPPLY","H04"],"HB":["SUPPLY","H28"]}
def near(x,y,tol=1e-7):return abs(float(x)-float(y))<=tol
def unpack(path,h):
    b=path.read_bytes();check(sha(b)==h,"Archive "+path.name)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"CRC")
        return {k:z.read(k) for k in z.namelist()}
def run(out):
    check(out.is_relative_to(ROOT/"remote-research") and not out.exists(),"Fresh output")
    inv=json.loads((D/"ORIGINAL_TRACE_ARCHIVE_INVENTORY.json").read_bytes())
    check(inv["status"]=="COMPLETE_ORIGINAL_TRACE_INVENTORY" and inv["pipeline"]==3150529153 and {x["option"]:x["sha256"] for x in inv["archives"]}==PINS,"Original inventory")
    qual=unpack(P/"ARCH01_INDEPENDENT.zip","af4b707009ad8df77fe85fddb3804b19197db01edddbd07082babe58baa01d99")
    q=json.loads(qual["receipt.json"]);check(q==json.loads((P/"INDEPENDENT_QUALIFICATION.json").read_bytes()) and q["status"]=="ARCH01_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS","Parent audit")
    for k,h in q["output_sha256"].items():check(sha(qual[k])==h,"Parent audit member")
    en=unpack(P/"ARCH01_ENERGY.zip","e7ffcb8ac318da1178efe1003cc5e4888e343baef69c901effeca359d9f14f33")
    sa=unpack(P/"ARCH01_SAMPLED.zip","3696f4cb5202a96a0ac70b87ca9056b2d115983a443e2bba86429483e654f237")
    for f,r in [(en,json.loads(en["energy_receipt.json"])),(sa,json.loads(sa["receipt.json"]))]:
        for k,h in r["output_sha256"].items():check(sha(f[k])==h,"Parent member")
    energy=a.rows(en["energy_hourly.csv"]);samples=a.rows(sa["sampled_ac.csv"])
    check(len(energy)==8760 and len(samples)==576,"Parent coverage")
    data={};summary=[];checks=0;worst=0.;balmax=0.;lossmax=0.
    for opt,h in PINS.items():
        f=unpack(D/(opt+"_ARCH02.zip"),h);check(set(f)=={"annual_hourly.csv","configuration.json","receipt.json"},"Members")
        r=json.loads(f["receipt.json"]);cfg=json.loads(f["configuration.json"])
        check(r==json.loads((D/(opt+"_ARCH02_RECEIPT.json")).read_bytes()) and r["configuration"]==cfg and r["option"]==opt and r["status"]=="ARCH02_ANNUAL_FIXED_DISPATCH_COMPLETE","Receipt")
        check(set(r["output_sha256"])==set(f)-{"receipt.json"},"Member hash coverage")
        for k,v in r["output_sha256"].items():check(sha(f[k])==v,"Member")
        top,cond,label=opt.split("_")
        check((cfg["topology"],cfg["condition"],cfg["architecture"])==(top,cond,label) and cfg["placement"]==PL[label] and (cfg["panels"],cfg["battery_modules"],cfg["battery_power_dc_kw"],cfg["inverter_kva"],cfg["transformer_kva"])==(40,8,12,12,5),"Config")
        check((cfg["pf"],cfg["route_factor"])==((.98,1.) if cond=="REFERENCE" else (.95,1.6)) and r["new_LP"]==0 and r["new_AC"]==8760,"Scope")
        sample={int(x["hour_index"]):x for x in samples if (x["topology"],x["condition"],x["architecture"])==(top,cond,label)}
        rows=a.rows(f["annual_hourly.csv"]);check(len(rows)==8760 and len(sample)==36,"Coverage")
        counts=dict(under_voltage_hours=0,over_voltage_hours=0,trafo_overload_hours=0,line_overload_hours=0,reverse_export_hours=0,optional_under_097_hours=0,failed_hours=0)
        sums=dict(annual_loss_kwh=0.,annual_feeder_loss_kwh=0.,annual_transformer_loss_kwh=0.,annual_pcc_import_kwh=0.,energy_only_import_kwh=0.)
        local=[]
        for i,x in enumerate(rows):
            e=energy[i];check(int(x["hour_index"])==i and a.datetime.fromisoformat(x["timestamp"])==a.datetime.fromisoformat(e["timestamp_lst"]) and a.flag(x["converged"]),"Clock/convergence")
            p=max(0.,num(e["inverter_ac_kw"]));gross=num(e["demand_kw"]);p1=num(x["site1_p_kw"]);p2=num(x["site2_p_kw"])
            check(near(x["gross_kw"],gross) and near(x["total_p_kw"],p) and near(p1,p if label=="C" else p/2) and near(p2,0 if label=="C" else p/2) and near(x["q_kvar"],0),"Matched injections")
            mn,mx,tf,ln,pp,ls,fl,tl=[num(x[k]) for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","loss_kw","feeder_loss_kw","transformer_loss_kw")]
            flags=[mn<.95-1e-8,mx>1.05+1e-8,tf>100+1e-6,ln>100+1e-6,pp< -1e-6]
            fail=any(flags);check(a.flag(x["all_lv_pass"])==(not fail),"AC classification")
            residual=pp-gross+p-ls;diff=abs(ls-fl-tl);check(abs(residual)<.002 and near(residual,x["balance_residual_kw"],1e-8) and diff<1e-8 and min(fl,tl)>=-1e-8,"AC balance")
            balmax=max(balmax,abs(residual));lossmax=max(lossmax,diff)
            check(mn-1e-8<=num(x["site1_voltage_pu"])<=mx+1e-8 and x["min_voltage_house"] in cfg["members"],"Site/house")
            if label=="C":check(x["site2_voltage_pu"]=="","Site2 absent")
            else:check(mn-1e-8<=num(x["site2_voltage_pu"])<=mx+1e-8,"Site2")
            for k,v in zip(list(counts)[:5],flags):counts[k]+=v
            counts["optional_under_097_hours"]+=mn<.97;counts["failed_hours"]+=fail
            for k,v in zip(sums,(ls,fl,tl,max(0.,pp),num(e["grid_import_kw"]))):sums[k]+=v
            if i in sample:
                y=sample[i]
                for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","feeder_loss_kw","transformer_loss_kw","site1_voltage_pu","inverter_voltage_pu"):
                    delta=abs(num(x[k])-num(y[k]));check(delta<1e-7,"Sample "+k);worst=max(worst,delta)
                check(x["all_lv_pass"]==y["all_lv_pass"] and x["min_voltage_house"]==y["min_voltage_house"],"Sample class/house")
                if label!="C":check(near(x["site2_voltage_pu"],y["site2_voltage_pu"]),"Sample site2")
                checks+=1
            local.append((fail,mn,mx,tf,ln,ls,fl,tl,pp,x["min_voltage_house"]))
        row=dict(option=opt,hours=8760,converged_hours=8760,**counts,**sums,min_voltage_pu=min(x[1] for x in local),max_voltage_pu=max(x[2] for x in local),peak_trafo_pct=max(x[3] for x in local),peak_line_pct=max(x[4] for x in local))
        for k,v in row.items():
            if k!="option":check(near(v,r[k],1e-5),"Receipt KPI "+k)
        check(r["pass_hours"]==8760-counts["failed_hours"] and r["nonconverged_hours"]==0 and r["sample_regressions"]==36 and r["complete_converged_energy_accounting"] and not r["physical_site_costs_included"],"Receipt scope")
        row["annual_equipment_usd"]=r["annual_equipment_usd"];row["annual_import_plus_equipment_usd"]=r["annual_equipment_usd"]+.29*sums["annual_pcc_import_kwh"]
        summary.append(row);data[opt]=local
    contrasts=[];events=[]
    for opt,x in data.items():
        if opt.endswith("_C"):continue
        parent=opt.rsplit("_",1)[0]+"_C";c=data[parent]
        delta=[y[5]-z[5] for z,y in zip(c,x)]
        dv=[y[1]-z[1] for z,y in zip(c,x)]
        rescued=sum(z[0] and not y[0] for z,y in zip(c,x));new=sum(not z[0] and y[0] for z,y in zip(c,x))
        contrasts.append(dict(option=opt,reference=parent,hours=8760,rescued=rescued,new_failures=new,both_fail=sum(z[0] and y[0] for z,y in zip(c,x)),annual_loss_delta_kwh=sum(delta),annual_feeder_loss_delta_kwh=sum(y[6]-z[6] for z,y in zip(c,x)),annual_transformer_loss_delta_kwh=sum(y[7]-z[7] for z,y in zip(c,x)),annual_import_delta_kwh=sum(y[8]-z[8] for z,y in zip(c,x)),min_hourly_voltage_delta_pu=min(dv),max_hourly_voltage_delta_pu=max(dv)))
        for i,(z,y) in enumerate(zip(c,x)):
            if z[0] or y[0]:events.append(dict(option=opt,hour_index=i,timestamp=energy[i]["timestamp_lst"],central_failed=z[0],alternative_failed=y[0],central_min_voltage=z[1],alternative_min_voltage=y[1],central_min_house=z[9],alternative_min_house=y[9]))
    check(checks==288 and len(contrasts)==5,"Audit coverage")
    out.mkdir(parents=True)
    for k,v in [("annual_summary.csv",summary),("matched_contrasts.csv",contrasts),("matched_failure_events.csv",events)]:a.write_table(out/k,v)
    r=dict(status="ARCH02_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS",annual_rows=70080,archives=8,crc_members=24,sample_regressions=checks,max_sample_delta=worst,max_balance_residual_kw=balmax,max_loss_component_residual_kw=lossmax,new_AC=0,new_LP=0,cases=summary,contrasts=contrasts,output_sha256={k:sha((out/k).read_bytes()) for k in ("annual_summary.csv","matched_contrasts.csv","matched_failure_events.csv")})
    (out/"receipt.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("ARCH02_AUDIT_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
    zpath=out/"ARCH02_INDEPENDENT.zip"
    with zipfile.ZipFile(zpath,"x",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f!=zpath:z.write(f,f.name)
    raw=zpath.read_bytes();s=base64.b64encode(raw).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    print("ARCH02_AUDIT_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    for i,x in enumerate(chunks):print(f"ARCH02_AUDIT_CHUNK {i+1}/{len(chunks)} {x}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);run(p.parse_args().out.resolve())
