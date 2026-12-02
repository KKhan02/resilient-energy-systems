"""Independent B48 evidence audit. No optimizer, AC solver or numerical replay."""
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "case1/studies/SEEDExchange_StudyB_Integration_v1"
DATA = STUDY / "outputs/b48_2026-12-02"
BASE = ROOT / "case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
OUT = ROOT / "remote-research/b48-independent-audit"
PRE = "8949e6bd657c115eaa3e89ccc2b7c3394cc8397ff35f909aea727a24faee1241"
CORE = "45d4ad3e25616d4a3a994d29d0a9c4af7e5a6ae8d5ce72477f0de0330421238c"
SOURCE = "6d0d8bf1ef9e1d8a9037bb3dbba303197460a83d"
# Original B48_ARCHIVE lines recovered from eight successful job traces.
ORIGINAL = """
6_homes 5 3c0b3f5323710165a1348b8058e37dfed33515d02a8654237bc9d8f38a563ccd 382402
6_homes 10 56a001fa96b0f7aec327e57109906da5716766fd5becddca8359fb94c4b69f67 382344
7_homes 5 303d60cb4841c23518c0a59f09382bf9d96bd6cbf1a24a7db188addddff3cd2c 387478
7_homes 10 93f92aebf59b52cb30a1765aac8077565020cc82531928529144c87a4cd85303 387444
8_homes_H01 5 55e1d4387c96d3e7d0745f125c0968762b46b25f2ac8968cc731532494830d1c 385197
8_homes_H01 10 6f43c368ad32c6224f86f2cfa6e6970b708f412f2b19a31f968fdb0f31af2442 385149
8_homes_H02 5 1552274f0ce5432cb62478b62b1c68f70a9edd1e255229393a693eee72adfae4 385165
8_homes_H02 10 79b0ef121054be5397cc69b45a16984cf9bdc95193c881ce45611884af6cd06b 385117
9_homes 5 cbe2a66700e5c1c3f6e575ce264d200e188f1b97e7c53149d5582c47cbc9bf7e 390664
9_homes 10 096fcb582b73976954b7d9e2404a16828be477499cbc3506cf33b404365c24a2 390607
11_homes 5 e2afacb7f4e661ea0e5e1420f2ac42ab641b892521a203e327b772b10aa6c0ba 391924
11_homes 10 10d37d4f4ed520476e6c2d428c09d63702436a570504f4a830dd43da6c344d54 391886
12_homes 5 6b10c7ae3cdcbb6f89a6686469a06e3a186a886146e0a6afa44a993708916087 392253
12_homes 10 1a7deac39aa9e0e0e65e4eb03fc2583f2cd99f1239584adb886301a5947a5409 391809
13_homes 5 7be1c68636200145b0094ec77b4243f165a342b7fcc486aeaf6453fc586646c2 391843
13_homes 10 90bf3919dd88b01045114f900115add210b034bbea763187bd1f50b415ea62eb 390400
14_homes 5 462a9cbbd5ba3eb036f8b6648b6960f0616ac91a2553af29df93a55118d3d556 393852
14_homes 10 3f05fc5ff59acd2a1c3969781df577df50a53589e2daf941ff657d6f7b4d4531 390666
"""
def check(ok, msg):
    if not ok:
        raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def rows(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline="")))
def number(x):
    v = float(x)
    check(math.isfinite(v), "Nonfinite numeric")
    return v
def close(a,b,tol=1e-5):
    return abs(number(a)-number(b)) <= tol
def flag(x):
    check(x in ("True","False"), "Invalid flag")
    return x=="True"
def text_source(path,expected):
    b=path.read_bytes()
    lf=b.replace(b"\r\n",b"\n")
    check(expected in (sha(b),sha(lf),sha(lf.replace(b"\n",b"\r\n"))),str(path)+" hash")
    return rows(b)
def write_table(path, data):
    with path.open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
def run():
    check(not OUT.exists(),"Fresh output only")
    profiles=text_source(BASE/"household_profiles_2025_excel_35.csv","74a66b2795769e564a41e859fab665fc3db65ae81dfdfc53e1addf6aa459dd8c")
    mapping=text_source(BASE/"fixed_house_to_profile_map.csv","81b736a29a1b2b3921663b58a267d8217d45e630881d215a182df7454e3471f9")
    pv=text_source(STUDY/"inputs/pv_availability_2025.csv","9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741")
    house={r["house"]:r["profile_column"] for r in mapping}
    clock=[datetime(2025,1,1)+timedelta(hours=i) for i in range(8760)]
    check(len(profiles)==len(pv)==8760 and len(house)==len(set(house.values()))==35,"Source shapes")
    for i in range(8760):
        check(datetime.fromisoformat(profiles[i]["timestamp"])==datetime.fromisoformat(pv[i]["timestamp_lst"])==clock[i],"Source chronology")
    pb=(STUDY/"outputs/b48_preflight_2026-12-02/B48_PREFLIGHT.zip").read_bytes()
    check(sha(pb)==PRE,"Preflight SHA")
    with zipfile.ZipFile(io.BytesIO(pb)) as z:
        check(z.testzip() is None,"Preflight CRC")
        pr=json.loads(z.read("receipt.json"))
        for k,h in pr["output_sha256"].items():
            check(sha(z.read(k))==h,"Preflight member SHA")
        plan={r["run_id"]:r for r in rows(z.read("plan.csv"))}
    check(len(plan)==18,"Plan coverage")
    expected={}
    for line in ORIGINAL.strip().splitlines():
        case,rating,h,size=line.split()
        expected[case+"_MIN_HIST_COST_PVBESS_"+rating+"kVA"]=(h,int(size))
    check(set(plan)==set(expected)=={p.stem for p in DATA.glob("*.zip")},"Archive identity")
    result=[];groups=[];failures=[];pairdata={};trajectory={}
    eta=math.sqrt(.95)
    for rid,(digest,size) in expected.items():
        raw=(DATA/(rid+".zip")).read_bytes()
        check((sha(raw),len(raw))==(digest,size),rid+" original ZIP SHA and bytes")
        names=[rid+s for s in ("_hourly.csv","_sampled_ac.csv","_sampled_hours.csv","_receipt.json")]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(sorted(z.namelist())==sorted(names) and z.testzip() is None,rid+" ZIP members")
            files={name:z.read(name) for name in names}
        r=json.loads(files[names[3]])
        ext=json.loads((DATA/(rid+"_RECEIPT.json")).read_text(encoding="utf-8-sig"))
        check(r==ext and r["run_id"]==rid and r["preflight_sha256"]==PRE and r["core_sha256"]==CORE,rid+" signed receipt")
        check(set(r["output_sha256"])==set(names[:3]),rid+" member set")
        for name in names[:3]:
            check(sha(files[name])==r["output_sha256"][name],rid+" member SHA "+name)
        c=r["configuration"]; s=r["summary"]
        for key in ("run_id","historical_case","site_id","group_id","members","equipment_id","task_key"):
            check(str(c[key])==plan[rid][key],rid+" plan "+key)
        for key in ("house_count","transformer_kva","panels","battery_modules","inverter_kva","battery_power_dc_kw","loading_pu","equipment_annual_usd","physical_dispatch_group"):
            check(close(c[key],plan[rid][key],1e-8),rid+" plan "+key)
        members=c["members"].split(";")
        check(len(members)==len(set(members))==c["house_count"] and set(members)<=set(house),rid+" cohort")
        t=rows(files[names[0]]);a=rows(files[names[1]]);h=rows(files[names[2]])
        check(len(t)==8760 and s["status"]=="LP_OPTIMAL" and s["trajectory_sha256"]==sha(files[names[0]]),rid+" trajectory")
        totals={key:0. for key in ("demand_kw","grid_import_kw","pv_dc_available_kw","curtailed_pv_dc_kw","battery_charge_dc_kw","battery_discharge_dc_kw")}
        cols=list(totals)+["pv_dc_generated_kw","inverter_ac_kw","battery_soc_usable_kwh","grid_export_kw","unserved_kw"]
        n=c["battery_modules"];lo=.229*n;hi=4.325*n
        prev=number(t[-1]["battery_soc_usable_kwh"]); soc=[]; maxdc=maxac=maxsoc=maxload=maxpv=0.
        tv=[]
        for i,row in enumerate(t):
            check(datetime.fromisoformat(row["timestamp_lst"])==clock[i],rid+" clock")
            v={k:number(row[k]) for k in cols}
            d=v["demand_kw"];p=v["inverter_ac_kw"];b=v["battery_soc_usable_kwh"]
            ch=v["battery_charge_dc_kw"];dis=v["battery_discharge_dc_kw"]
            avail=v["pv_dc_available_kw"];gen=v["pv_dc_generated_kw"];cur=v["curtailed_pv_dc_kw"]
            maxload=max(maxload,abs(d-sum(number(profiles[i][house[m]]) for m in members)))
            maxpv=max(maxpv,abs(avail-c["panels"]*.435*number(pv[i]["pv_dc_kw_per_kwp"])))
            ac=abs(p+v["grid_import_kw"]+v["unserved_kw"]-v["grid_export_kw"]-d)
            dc=abs(gen+dis-ch-p/.95); sr=abs(b-prev-eta*ch+dis/eta)
            maxac=max(maxac,ac);maxdc=max(maxdc,dc);maxsoc=max(maxsoc,sr)
            check(min(v.values())>=-1e-6 and abs(v["grid_export_kw"])<=1e-6 and abs(v["unserved_kw"])<=1e-6,rid+" zero export/ENS/nonnegative")
            check(p<=min(d,c["inverter_kva"])+1e-5 and ch<=c["battery_power_dc_kw"]+1e-5 and dis/eta<=c["battery_power_dc_kw"]+1e-5,rid+" port limit")
            check(not(ch>1e-6 and dis>1e-6) and lo-1e-5<=b<=hi+1e-5 and abs(avail-gen-cur)<=1e-5,rid+" storage/PV")
            prev=b;soc.append(b)
            for k in totals:totals[k]+=v[k]
            tv.append(tuple(v[k] for k in cols))
        check(maxload<1e-4 and maxpv<1e-5 and maxac<1e-3 and maxdc<1e-4 and maxsoc<1e-3,rid+" trajectory residuals")
        for k,j in (("demand_kw","demand_kwh"),("grid_import_kw","imports_kwh"),("pv_dc_available_kw","available_dc_kwh"),("curtailed_pv_dc_kw","curtailed_dc_kwh"),("battery_charge_dc_kw","charge_dc_kwh"),("battery_discharge_dc_kw","discharge_dc_kwh")):
            check(close(totals[k],s[j],1e-4),rid+" annual "+j)
        check(close(totals["demand_kw"],1898*c["house_count"],1e-4) and close(100*(1-totals["grid_import_kw"]/totals["demand_kw"]),s["self_sufficiency_pct"]) and close(totals["battery_discharge_dc_kw"]/eta/(4.096*n),s["physical_window_efc"]),rid+" KPIs")
        for v,k in ((min(soc),"min_physical_soc"),(max(soc),"max_physical_soc")):
            check(close((v+.795*n)/(5.12*n),s[k]),rid+" physical SOC")
        hours=[int(x["hour_index"]) for x in h]
        check(hours==sorted(set(hours)) and len(hours)<=40 and len(a)==4*len(hours),rid+" sample matrix")
        for x,i in zip(h,hours):
            check(x["run_id"]==rid and 0<=i<8760 and datetime.fromisoformat(x["timestamp"])==clock[i] and bool(x["reasons"]),rid+" hour manifest")
        combos={(top,cond,i) for top in ("STAR","MST") for cond in ("REFERENCE","SEVERE") for i in hours}
        found=set();passed=converged=0
        gd={}
        for x in a:
            i=int(x["hour_index"]);top=x["topology"];cond=x["condition"];key=(top,cond,i)
            check(key in combos and key not in found,rid+" duplicate/missing sample")
            found.add(key)
            check(x["run_id"]==rid and x["site_id"]==c["site_id"] and number(x["transformer_kva"])==c["transformer_kva"] and x["layout"]=="UNIFORM_AAC10",rid+" case identity")
            pf,route=(.98,1.) if cond=="REFERENCE" else (.95,1.6)
            check(number(x["pf"])==pf and number(x["route_factor"])==route and number(x["q_kvar"])==0.,rid+" operating condition")
            check(datetime.fromisoformat(x["timestamp"])==clock[i] and close(x["gross_kw"],t[i]["demand_kw"],1e-7) and close(x["inverter_p_kw"],t[i]["inverter_ac_kw"],1e-7),rid+" point trajectory")
            cv=flag(x["converged"]);converged+=cv
            if cv:
                lv=number(x["min_lv_voltage_pu"]);hv=number(x["max_lv_voltage_pu"])
                thermal=number(x["trafo_loading_pct"])>100+1e-6
                line=number(x["line_loading_pct"])>100+1e-6
                rev=number(x["pcc_p_kw"])< -1e-6
                residual=number(x["pcc_p_kw"])-number(x["gross_kw"])+number(x["inverter_p_kw"])-number(x["loss_kw"])
                check(abs(residual)<.002 and close(residual,x["balance_residual_kw"],1e-7),rid+" AC residual")
                under=lv<.95-1e-8;over=hv>1.05+1e-8
                ok=not(under or over or thermal or line or rev)
                hp=not(number(x["min_voltage_pu"])<.95-1e-8 or number(x["max_voltage_pu"])>1.05+1e-8 or thermal or line or rev)
                check(flag(x["screen_pass"])==hp,rid+" house flag")
            else:
                lv=hv=None;under=over=thermal=line=rev=False;ok=False
            check(flag(x["all_lv_pass"])==ok,rid+" all LV flag")
            passed+=ok
            g=gd.setdefault((top,cond),[])
            g.append((i,ok,lv,hv,number(x["trafo_loading_pct"]) if cv else None))
            if not ok:
                failures.append(dict(run_id=rid,topology=top,condition=cond,hour_index=i,undervoltage=under,overvoltage=over,transformer_overload=thermal,line_overload=line,reverse=rev,nonconvergence=not cv))
        check(found==combos and (len(a),converged,passed)==(r["sampled_AC_solves"],r["converged"],r["passed"]),rid+" receipt counts")
        for (top,cond),g in gd.items():
            groups.append(dict(run_id=rid,topology=top,condition=cond,points=len(g),passed=sum(x[1] for x in g),min_lv=min(x[2] for x in g if x[2] is not None),max_lv=max(x[3] for x in g if x[3] is not None),peak_trafo=max(x[4] for x in g if x[4] is not None)))
            pairdata[(c["historical_case"],c["transformer_kva"],top,cond)]={x[0]:x[1] for x in g}
        trajectory[rid]=tv
        result.append(dict(run_id=rid,zip_sha256=digest,zip_bytes=size,crc_members=4,member_sha_checks=3,hourly_rows=len(t),ac_rows=len(a),converged=converged,passed=passed,max_load_delta_kw=maxload,max_pv_delta_kw=maxpv,max_dc_residual_kw=maxdc,max_ac_residual_kw=maxac,max_cyclic_soc_residual_kwh=maxsoc,self_sufficiency_pct=s["self_sufficiency_pct"],curtailment_pct=100*s["curtailed_dc_kwh"]/s["available_dc_kwh"],annual_cost_per_house=s["annual_energy_equipment_usd"]/c["house_count"],physical_window_efc=s["physical_window_efc"]))
        print("B48_AUDIT_CASE "+json.dumps(result[-1],allow_nan=False),flush=True)
    contrasts=[]
    for case in sorted({k[0] for k in pairdata}):
        for top in ("STAR","MST"):
            for cond in ("REFERENCE","SEVERE"):
                a=pairdata[(case,5,top,cond)];b=pairdata[(case,10,top,cond)]
                common=set(a)&set(b)
                contrasts.append(dict(historical_case=case,topology=top,condition=cond,common_hours=len(common),only_5=len(set(a)-common),only_10=len(set(b)-common),rescued=sum(not a[i] and b[i] for i in common),lost=sum(a[i] and not b[i] for i in common),both_failed=sum(not a[i] and not b[i] for i in common)))
    # Check actual stored dispatch equivalence, not identical CSV file hashes.
    td=[]
    for case in sorted({k[0] for k in pairdata}):
        a,b=[trajectory[case+"_MIN_HIST_COST_PVBESS_"+str(k)+"kVA"] for k in (5,10)]
        td.append(dict(historical_case=case,max_hourly_numeric_delta=max(abs(x-y) for ra,rb in zip(a,b) for x,y in zip(ra,rb))))
    check(len(result)==18 and sum(x["hourly_rows"] for x in result)==157680 and sum(x["ac_rows"] for x in result)==1572 and sum(x["passed"] for x in result)==1538 and len(failures)==34,"Campaign coverage")
    OUT.mkdir(parents=True)
    for name,data in (("case_audit.csv",result),("condition_summary.csv",groups),("violations.csv",failures),("matched_rating_contrasts.csv",contrasts),("rating_dispatch_deltas.csv",td)):
        write_table(OUT/name,data)
    report=dict(status="B48_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS",archive_source=SOURCE,original_pipeline=3142620681,archives=18,crc_members=72,member_sha_checks=54,hourly_rows=157680,ac_rows=1572,passes=1538,violations=34,annual_ac_solves=0,new_lp=0,new_ac=0,causes={k:sum(x[k] for x in failures) for k in ("undervoltage","overvoltage","transformer_overload","line_overload","reverse","nonconvergence")},cases=result,matched_rating_contrasts=contrasts,dispatch_deltas=td,output_sha256={f.name:sha(f.read_bytes()) for f in OUT.glob("*.csv")})
    (OUT/"audit_receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B48_AUDIT_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
if __name__=="__main__":
    run()
