"""B410: bounded N11/N13/N14 annual fixed-dispatch replay; derived from qualified B49."""
import argparse, base64, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_annual_q0_qualification_v1 as q
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.workflows import b48_independent_archive_audit_v1 as audit
from case1.core import ac_point as ac
from fixed_hardware import load_existing_pypsa_model

ROOT=q.ROOT
check=q.check
sha=q.sha
TOL=1e-7
OPTIONS={f"N{n}_D{r}_T{r}_{top}_SEVERE":(n,r,r,top,"SEVERE")
         for n,ratings,tops in ((11,(5,),("MST",)),(13,(5,10),("MST",)),(14,(5,10),("STAR","MST"))) for r in ratings for top in tops}

def signed_parent(n, rating, expected):
    rid=f"{n}_homes_MIN_HIST_COST_PVBESS_{rating}kVA"
    raw=(audit.DATA/(rid+".zip")).read_bytes()
    item=expected[rid]
    check(sha(raw)==item["zip_sha256"] and len(raw)==item["zip_bytes"],"Original archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(z.testzip() is None,"Parent CRC")
        rec=json.loads(z.read(rid+"_receipt.json"))
        ext=json.loads((audit.DATA/(rid+"_RECEIPT.json")).read_text(encoding="utf-8-sig"))
        check(rec==ext and rec["status"]=="B48_FIXED_DISPATCH_AND_SAMPLED_AC_ONLY","Parent receipt")
        check(rec["core_sha256"]==audit.CORE and rec["preflight_sha256"]==audit.PRE,"Parent core/preflight")
        for name,h in rec["output_sha256"].items():
            check(sha(z.read(name))==h,"Parent member "+name)
        tb=z.read(rid+"_hourly.csv")
        check(sha(tb)==rec["summary"]["trajectory_sha256"],"Trajectory identity")
        t=pd.read_csv(io.BytesIO(tb))
        points=pd.read_csv(io.BytesIO(z.read(rid+"_sampled_ac.csv")))
    c=rec["configuration"]
    check(c["run_id"]==rid and c["house_count"]==n and c["transformer_kva"]==rating,"Parent identity")
    check(len(t)==8760 and len(points)==item["ac_rows"] and len(points)==item["converged"],"Parent coverage")
    return rec,t,points,item["zip_sha256"]

def inputs(b1,n):
    check(n in (11,13,14),"Bounded cohort")
    p=q.planner
    p.digest_file(ROOT,p.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    registry=p.verify_registry(ROOT)
    for path,h in p.PINNED.items():p.digest_file(ROOT,path,h)
    check(registry["core_sources"]["case1/core/ac_point.py"]==audit.CORE,"Core parity")
    qualified=json.loads((q.STUDY/"B48_INDEPENDENT_QUALIFICATION_2026-12-02.json").read_text(encoding="utf-8"))
    check(qualified["status"]=="B48_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and qualified["archives"]==18,"Audit receipt")
    expected={x["run_id"]:x for x in qualified["cases"]}
    # Cross-check independently recorded original trace hashes, not just generated receipt.
    original={case+"_MIN_HIST_COST_PVBESS_"+rating+"kVA":(h,int(size))
              for case,rating,h,size in (line.split() for line in audit.ORIGINAL.strip().splitlines())}
    check(all((x["zip_sha256"],x["zip_bytes"])==original[k] for k,x in expected.items()),"Original trace parity")
    parents={k:signed_parent(n,k,expected) for k in (5,10)}
    a,b=[parents[k][0]["configuration"] for k in (5,10)]
    for key in ("historical_case","site_id","group_id","members","equipment_id","task_key","panels","battery_modules","inverter_kva","battery_power_dc_kw","equipment_annual_usd"):
        check(a[key]==b[key],"Matched hardware/cohort "+key)
    # Verify original signed plan and membership independently.
    pb=(q.STUDY/"outputs/b48_preflight_2026-12-02/B48_PREFLIGHT.zip").read_bytes()
    check(sha(pb)==audit.PRE,"Preflight SHA")
    with zipfile.ZipFile(io.BytesIO(pb)) as z:
        check(z.testzip() is None,"Preflight CRC")
        pr=json.loads(z.read("receipt.json"))
        for k,h in pr["output_sha256"].items():check(sha(z.read(k))==h,"Preflight member "+k)
        plan=pd.read_csv(io.BytesIO(z.read("plan.csv"))).set_index("run_id")
    for c in (a,b):
        for k in ("site_id","group_id","members","equipment_id","task_key","house_count","transformer_kva","panels","battery_modules","inverter_kva","battery_power_dc_kw"):
            check(c[k]==plan.loc[c["run_id"],k],"Signed plan "+k)
    rows=audit.text_source(audit.BASE/"household_profiles_2025_excel_35.csv","74a66b2795769e564a41e859fab665fc3db65ae81dfdfc53e1addf6aa459dd8c")
    mapping=audit.text_source(audit.BASE/"fixed_house_to_profile_map.csv","81b736a29a1b2b3921663b58a267d8217d45e630881d215a182df7454e3471f9")
    pv=audit.text_source(q.STUDY/"inputs/pv_availability_2025.csv","9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741")
    raw=pd.DataFrame(rows)
    members=a["members"].split(";")
    profiles=pd.DataFrame({row["house"]:raw[row["profile_column"]].astype(float) for row in mapping})[members]
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    check(len(profiles)==8760 and len(members)==len(set(members))==n,"Profile coverage")
    check(pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).equals(clock),"Demand clock")
    check(pd.DatetimeIndex(pd.to_datetime([row["timestamp_lst"] for row in pv])).equals(clock),"PV clock")
    for k in (5,10):
        t=parents[k][1]
        check(pd.DatetimeIndex(pd.to_datetime(t.timestamp_lst)).equals(clock),"Parent chronology")
        check(np.allclose(profiles.sum(axis=1),t.demand_kw,atol=1e-8,rtol=0),"Hourly demand parity")
        check(np.allclose(t.pv_dc_available_kw,a["panels"]*.435*np.array([float(row["pv_dc_kw_per_kwp"]) for row in pv]),atol=1e-8,rtol=0),"Hourly PV parity")
    g=q.tables(b1,p.read_json(ROOT,p.B1,p.PINNED[p.B1]))
    cols=["demand_kw","grid_import_kw","pv_dc_available_kw","curtailed_pv_dc_kw","pv_dc_generated_kw","inverter_ac_kw","battery_charge_dc_kw","battery_discharge_dc_kw","battery_soc_usable_kwh","grid_export_kw","unserved_kw"]
    delta={}
    for col in cols:
        dv=(parents[5][1][col]-parents[10][1][col]).abs()
        delta[col]={"max_abs":float(dv.max()),"hours_over_1e_7":int((dv>TOL).sum())}
    return parents,profiles,g,delta

def run(b1,out,option):
    check(option in OPTIONS,"Bounded B410 plan")
    out=d.safe_output(out)
    check(not out.exists(),"Fresh output only")
    n,dr,tr,top,cond=OPTIONS[option]
    parents,profiles,g,delta=inputs(b1,n)
    rec,t,points,archive=parents[dr]
    c=rec["configuration"]
    out.mkdir(parents=True)
    d.json_new(out/"dispatch_delta.json",delta)
    if dr!=tr and delta["inverter_ac_kw"]["max_abs"]<=TOL:
        report=dict(status="B410_CROSSED_REPLAY_REDUNDANT",option=option,new_AC_solves=0,new_LP_solves=0,dispatch_delta=delta)
        d.json_new(out/"receipt.json",report)
        print("B410_ANNUAL_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
        return
    pf,rf=(.98,1.) if cond=="REFERENCE" else (.95,1.6)
    cases=g["network_cases"]
    sel=cases[cases.site_id.eq(c["site_id"])&cases.topology.eq(top)]
    check(len(sel)==1,"Exact signed site/topology")
    caseid=sel.iloc[0].case_id
    no=g["network_nodes"];no=no[no.case_id.eq(caseid)]
    en=g["network_branches"];en=en[en.case_id.eq(caseid)]
    terr,lengths,_=q.make_territory(no,en,rf,"UNIFORM_AAC10",tr)
    net,meta=q.net_for(terr,no,"head")
    check(set(meta["loads"])==set(c["members"].split(";")),"Exact network cohort")
    # Own-rating sample evidence is matched to its original dispatch only.
    test=points[points.topology.eq(top)&points.condition.eq(cond)].set_index("hour_index")
    expected_samples={(11,5):23,(13,5):25,(13,10):25,(14,5):31,(14,10):30}
    check(len(test)==expected_samples[n,dr] and test.index.is_unique and test.converged.all(),"Original signed samples")
    check(test.case_id.eq(caseid).all() and test.transformer_kva.eq(dr).all() and test.pf.eq(pf).all() and test.route_factor.eq(rf).all(),"Sample identity")
    cfg=dict(option=option,house_count=n,dispatch_rating_kva=dr,network_rating_kva=tr,case_id=caseid,site_id=c["site_id"],members=c["members"],equipment_id=c["equipment_id"],inverter_kva=c["inverter_kva"],condition=cond,topology=top,pf=pf,route_factor=rf,layout="UNIFORM_AAC10",policy="Q0",placement="head",route_m=float(sum(lengths.values())),trajectory_sha256=rec["summary"]["trajectory_sha256"],archive_sha256=archive,preflight_sha256=audit.PRE,core_sha256=audit.CORE,workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),counterfactual=dr!=tr)
    d.json_new(out/"configuration.json",cfg)
    cp=out/"checkpoints";cp.mkdir()
    frames=[];solves=0;parity=0
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for i in ids:
                v=t.iloc[i];p=float(v.inverter_ac_kw)
                check(p>=-1e-8 and p<=min(float(c["inverter_kva"]),float(v.demand_kw))+1e-6,"P bound")
                a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],pf,max(0.,p),0.,exact_cohort=True),ac.B42,0.)
                solves+=1
                ans.append(dict(hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return ans
        frame,reused=q.checkpoint(cp/f"block_{start:05d}.csv",ids,cfg,produce)
        check(not reused,"Fresh annual")
        if dr==tr:
            for a in frame.itertuples():
                if a.hour_index in test.index:
                    d.compare_baseline(a._asdict(),test.loc[a.hour_index]);parity+=1
        frames.append(frame)
        print(f"B410_ANNUAL_PROGRESS {option} {ids[-1]+1}/8760",flush=True)
    f=pd.concat(frames,ignore_index=True)
    check(solves==8760 and parity==(len(test) if dr==tr else 0) and f.hour_index.tolist()==list(range(8760)),"Full year and own-rating parity")
    check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Output chronology")
    q.write_new(out/"annual_hourly.csv",f.to_csv(index=False).encode())
    tariff=float(load_existing_pypsa_model(ROOT).IMPORT_USD_KWH)
    summary=q.summary(f,t,float(c["equipment_annual_usd"]),tariff)
    report=dict(status="B410_ANNUAL_FIXED_DISPATCH_COMPLETE",option=option,new_AC_solves=solves,new_LP_solves=0,signed_sample_parity=parity,summary=summary,dispatch_delta=delta,output_sha256={k:sha((out/k).read_bytes()) for k in ("configuration.json","annual_hourly.csv","dispatch_delta.json")},interpretation="Conditional annual Q0 AC replay; crossed ratings are counterfactual, not optimized or operational recommendations. Infrastructure costs excluded.")
    d.json_new(out/"receipt.json",report)
    dest=out/(option+"_B410_ANNUAL.zip")
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for k in ("configuration.json","annual_hourly.csv","dispatch_delta.json","receipt.json"):z.write(out/k,k)
    with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"Archive CRC")
    raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii")
    print("B410_ANNUAL_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B410_ANNUAL_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Transport cap; artifact retained")
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,chunk in enumerate(chunks):print(f"B410_ANNUAL_CHUNK {i+1}/{len(chunks)} {chunk}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--b1",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--option",choices=sorted(OPTIONS),required=True)
    x=a.parse_args();run(x.b1.resolve(),x.out.resolve(),x.option)
