"""B411: four crossed N13/N14 MST annual replays; qualified B410 source, unchanged AC core."""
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
OPTIONS={f"N{n}_D{dr}_T{tr}_MST_SEVERE":(n,dr,tr,"MST","SEVERE")
         for n in (13,14) for dr,tr in ((5,10),(10,5))}
NATIVE=q.STUDY/"outputs/b410_2026-12-03"
MATERIAL={13:(121,77,8,101,69,9,8),14:(226,37,0,37,37,0,0)}

def materiality(n):
    check(n in MATERIAL,"Bounded cross cohort")
    qualification=json.loads((q.STUDY/"B410_INDEPENDENT_QUALIFICATION_2026-12-03.json").read_text(encoding="utf-8"))
    check(qualification["status"]=="B410_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and qualification["archives"]==7 and qualification["annual_rows"]==61320,"Native independent qualification")
    inventory=json.loads((NATIVE/"ORIGINAL_TRACE_ARCHIVE_INVENTORY.json").read_text(encoding="utf-8"))
    check(inventory["pipeline_id"]==3145523676 and inventory["execution_sha"]=="8d08420a4056bf3dc23c48f732f44ada59783a25","Native execution identity")
    expected={i["option"]:i for i in inventory["archives"]}
    accepted={i["option"]:i for i in qualification["cases"]}
    frames=[]
    for r in (5,10):
        opt=f"N{n}_D{r}_T{r}_MST_SEVERE"
        raw=(NATIVE/(opt+"_B410_ANNUAL.zip")).read_bytes()
        item=expected[opt]
        check((sha(raw),len(raw))==(item["sha256"],item["bytes"]) and sha(raw)==accepted[opt]["archive_sha256"],"Native signed archive")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None,"Native CRC")
            rec=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
            for k,h in rec["output_sha256"].items():check(sha(z.read(k))==h,"Native member "+k)
            check(cfg["house_count"]==n and cfg["dispatch_rating_kva"]==cfg["network_rating_kva"]==r and cfg["topology"]=="MST" and cfg["condition"]=="SEVERE","Native identity")
            f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
        check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all(),"Native rows")
        check(int((~f.all_lv_pass).sum())==accepted[opt]["failed_hours"],"Native classification count")
        frames.append(f)
    x,y=frames
    check(x.timestamp.equals(y.timestamp) and np.allclose(x.gross_kw,y.gross_kw,atol=1e-8,rtol=0),"Native matched hours")
    ch=(x.inverter_p_kw-y.inverter_p_kw).abs()>1e-7
    a,b=~x.all_lv_pass,~y.all_lv_pass
    vals=(int(ch.sum()),int((a&ch).sum()),int((b&ch).sum()),int((a&~b).sum()),int((a&~b&ch).sum()),int((a&b).sum()),int((a&b&ch).sum()))
    check(vals==MATERIAL[n] and not (~a&b).any(),"Independent materiality parity")
    return dict(house_count=n,changed_hours=vals[0],old_failed_changed=vals[1],new_failed_changed=vals[2],rescued=vals[3],rescued_changed=vals[4],both_failed=vals[5],both_failed_changed=vals[6],native_sha256={k:expected[k]["sha256"] for k in expected if k in (f"N{n}_D5_T5_MST_SEVERE",f"N{n}_D10_T10_MST_SEVERE")})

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
    check(option in OPTIONS,"Bounded B411 plan")
    out=d.safe_output(out)
    check(not out.exists(),"Fresh output only")
    n,dr,tr,top,cond=OPTIONS[option]
    mat=materiality(n)
    parents,profiles,g,delta=inputs(b1,n)
    check(dr!=tr and delta["inverter_ac_kw"]["hours_over_1e_7"]==mat["changed_hours"],"Cross materiality and signed parent parity")
    rec,t,points,archive=parents[dr]
    c=rec["configuration"]
    out.mkdir(parents=True)
    d.json_new(out/"dispatch_delta.json",delta)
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
    frames=[];solves=0;parity=0;loss_rows=[]
    root_factor=ac.ROOT_FACTOR
    nominal_iron=float(net.trafo.at[meta["trafo"],"pfe_kw"])/root_factor
    check(abs(nominal_iron-.03*tr/5.)<1e-12,"Existing assumed iron-loss scale")
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for i in ids:
                v=t.iloc[i];p=float(v.inverter_ac_kw)
                check(p>=-1e-8 and p<=min(float(c["inverter_kva"]),float(v.demand_kw))+1e-6,"P bound")
                point=ac.solve_point(net,meta,profiles.iloc[i],pf,max(0.,p),0.,exact_cohort=True)
                a=ac.legacy_b(point,ac.B42,0.)
                if point is None:
                    line_kw=trafo_kw=None
                else:
                    line_kw=float(net.res_line.pl_mw.sum())*1000./root_factor
                    trafo_kw=float(net.res_trafo.pl_mw.sum())*1000./root_factor
                    check(np.isfinite([line_kw,trafo_kw]).all() and abs(line_kw+trafo_kw-a["loss_kw"])<1e-8,"Component sum parity")
                loss_rows.append(dict(hour_index=i,timestamp=v.timestamp_lst,converged=point is not None,feeder_loss_kw=line_kw,transformer_loss_kw=trafo_kw,nominal_iron_loss_kw=nominal_iron))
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
        print(f"B411_ANNUAL_PROGRESS {option} {ids[-1]+1}/8760",flush=True)
    f=pd.concat(frames,ignore_index=True)
    check(solves==8760 and parity==(len(test) if dr==tr else 0) and f.hour_index.tolist()==list(range(8760)),"Full year and own-rating parity")
    check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Output chronology")
    q.write_new(out/"annual_hourly.csv",f.to_csv(index=False).encode())
    lc=pd.DataFrame(loss_rows)
    check(lc.hour_index.tolist()==list(range(8760)) and lc.converged.tolist()==f.converged.tolist(),"Component clock")
    q.write_new(out/"loss_components.csv",lc.to_csv(index=False).encode())
    complete=bool(lc.converged.all())
    components=dict(complete=complete,feeder_loss_kwh=float(lc.feeder_loss_kw.sum()) if complete else None,transformer_loss_kwh=float(lc.transformer_loss_kw.sum()) if complete else None,nominal_iron_loss_kw=nominal_iron,nominal_iron_energy_kwh=nominal_iron*8760,interpretation="Transformer total includes winding and excitation losses; nominal iron energy is a reference at rated voltage, not exact solved iron loss.")
    tariff=float(load_existing_pypsa_model(ROOT).IMPORT_USD_KWH)
    summary=q.summary(f,t,float(c["equipment_annual_usd"]),tariff)
    check(not complete or abs(components["feeder_loss_kwh"]+components["transformer_loss_kwh"]-summary["ac_loss_kwh"])<1e-6,"Annual component sum")
    report=dict(status="B411_ANNUAL_CROSSED_DISPATCH_COMPLETE",option=option,new_AC_solves=solves,new_LP_solves=0,signed_sample_parity=parity,summary=summary,dispatch_delta=delta,materiality=mat,loss_components=components,output_sha256={k:sha((out/k).read_bytes()) for k in ("configuration.json","annual_hourly.csv","dispatch_delta.json","loss_components.csv")},interpretation="Conditional annual Q0 AC replay; crossed ratings are counterfactual, not optimized or operational recommendations. Infrastructure costs excluded.")
    d.json_new(out/"receipt.json",report)
    dest=out/(option+"_B411_ANNUAL.zip")
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for k in ("configuration.json","annual_hourly.csv","dispatch_delta.json","loss_components.csv","receipt.json"):z.write(out/k,k)
    with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"Archive CRC")
    raw=dest.read_bytes();s=base64.b64encode(raw).decode("ascii")
    print("B411_ANNUAL_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B411_ANNUAL_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Transport cap; artifact retained")
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,chunk in enumerate(chunks):print(f"B411_ANNUAL_CHUNK {i+1}/{len(chunks)} {chunk}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--b1",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--option",choices=sorted(OPTIONS),required=True)
    x=a.parse_args();run(x.b1.resolve(),x.out.resolve(),x.option)
