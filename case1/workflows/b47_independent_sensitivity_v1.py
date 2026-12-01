"""B47 fixed-dispatch independent PF and route sensitivity. Sampled AC only."""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
q=d.q
ac=d.ac
check=d.check
sha=d.sha
ROOT=d.ROOT
VARIANTS=[("PF095",.95,1.),("PF100",1.,1.),("ROUTE13",.98,1.3),("ROUTE16",.98,1.6)]

def select_hours(ref,severe,t):
    # Union of both annual extrema, signed failure events and deterministic
    # distributed passing controls. Cap failure samples per parent to 12.
    ids=set()
    for f in (ref,severe):
        for k,fn in (("min_lv_voltage_pu","idxmin"),("max_lv_voltage_pu","idxmax"),("trafo_loading_pct","idxmax"),("line_loading_pct","idxmax"),("loss_kw","idxmax")):
            ids.add(int(getattr(f[k],fn)()))
        failed=f.index[~f.all_lv_pass].to_numpy()
        if len(failed):
            ids.update(int(failed[i]) for i in np.linspace(0,len(failed)-1,min(12,len(failed)),dtype=int))
    for k,fn in (("demand_kw","idxmax"),("inverter_ac_kw","idxmax"),("battery_soc_usable_kwh","idxmin")):
        ids.add(int(getattr(t[k],fn)()))
    night=t[t.pv_dc_available_kw<=1e-10]
    check(not night.empty,"Night hours")
    ids.add(int(night.demand_kw.idxmax()))
    passing=ref.index[ref.all_lv_pass&severe.all_lv_pass].to_numpy()
    if len(passing):
        ids.update(int(passing[i]) for i in np.linspace(0,len(passing)-1,min(12,len(passing)),dtype=int))
    return sorted(ids)

def run(b1,archive,out,n):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    check(n in (5,10,15),"Household count")
    q.planner.digest_file(ROOT,q.planner.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    registry=q.planner.verify_registry(ROOT)
    for path,h in q.planner.PINNED.items():q.planner.digest_file(ROOT,path,h)
    check(sha(archive.read_bytes())==q.ARCHIVE_SHA,"Signed annual archive")
    q.qualify(ROOT,archive,out/"source_qualification")
    qr=json.loads((out/"source_qualification/manifest.json").read_text(encoding="utf-8"))
    check(qr["status"]=="QUALIFIED_B4_ANNUAL_INPUTS_NOT_AC_VALIDATED" and qr["trajectories"]==18 and qr["hours"]==157680,"Annual qualification")
    q.verify(ROOT);q.read_archive()
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1]);g=q.tables(b1,r1)
    raw=pd.read_csv(ROOT/(q.BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(ROOT/(q.BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    rec,source=q.sources()
    plan=q.plan_cases(source["plan.csv"],source["sampled_ac.csv"])
    plan=plan[plan.house_count.eq(n)]
    check(len(plan)==8,"Parent count")
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Annual table")
    rows=[];configs=[];selected=[];parity=0;solves=0
    with zipfile.ZipFile(archive) as z:
        for (run_id,top),group in plan.groupby(["run_id","topology"],sort=True):
            check(len(group)==2,"Matched pair")
            r=next(group[group.condition.eq("REFERENCE")].itertuples(index=False))
            s=next(group[group.condition.eq("SEVERE")].itertuples(index=False))
            rc,rf=d.annual(r.case_year_id,table);sc,sf=d.annual(s.case_year_id,table)
            for k in ("run_id","site_id","topology","layout","transformer_kva","members","equipment_id","inverter_kva","trajectory_sha256","policy","placement"):
                check(rc[k]==sc[k],"Matched identity "+k)
            check(rc["pf"]==.98 and rc["route_factor"]==1 and sc["pf"]==.95 and sc["route_factor"]==1.6,"Parent conditions")
            name=run_id+"_hourly.csv";b=z.read(name)
            check(sha(b)==rc["trajectory_sha256"]==rec["report"]["output_hashes"][name],"Trajectory")
            t=pd.read_csv(io.BytesIO(b));members=r.members.split(";")
            check(len(members)==n and members==rc["members"],"Cohort")
            x=profiles[members]
            check(np.allclose(x.sum(axis=1),t.demand_kw,atol=1e-8,rtol=0),"Demand")
            for f in (rf,sf):
                check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Clock")
                for k,v in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
                    check(np.allclose(f[k],t[v],atol=1e-10,rtol=0),"Signed annual inputs "+k)
            ids=select_hours(rf,sf,t)
            check(0<len(ids)<=50,"Sample bound")
            pair=r.case_year_id
            selected.extend(dict(pair=pair,hour_index=i,timestamp=t.iloc[i].timestamp_lst,reference_pass=bool(rf.iloc[i].all_lv_pass),severe_pass=bool(sf.iloc[i].all_lv_pass)) for i in ids)
            for label,pf,factor,parent,baseline in [("REFERENCE",.98,1.,r,rf),("SEVERE",.95,1.6,s,sf)]+[(a,b,c,r,None) for a,b,c in VARIANTS]:
                no=g["network_nodes"];no=no[no.case_id.eq(parent.case_id)]
                en=g["network_branches"];en=en[en.case_id.eq(parent.case_id)]
                terr,lengths,_=q.make_territory(no,en,factor,parent.layout,parent.transformer_kva)
                net,meta=q.net_for(terr,no,"head");check(set(meta["loads"])==set(members),"Exact cohort")
                cfg=dict(pair=pair,variant=label,run_id=run_id,house_count=n,topology=top,transformer_kva=float(r.transformer_kva),pf=pf,route_factor=factor,case_id=parent.case_id,site_id=r.site_id,members=r.members,equipment_id=r.equipment_id,trajectory_sha256=rc["trajectory_sha256"],route_m=float(sum(lengths.values())),policy="B42_Q0",placement="head")
                configs.append(cfg)
                for i in ids:
                    v=t.iloc[i];power=float(v.inverter_ac_kw)
                    check(power>=-1e-8 and power<=min(float(r.inverter_kva),float(v.demand_kw))+1e-6,"Inverter P")
                    a=ac.legacy_b(ac.solve_point(net,meta,x.iloc[i],pf,max(0.,power),0.,exact_cohort=True),ac.B42,0.)
                    solves+=1
                    if baseline is not None:d.compare_baseline(a,baseline.iloc[i]);parity+=1
                    rows.append(dict(**cfg,hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=power,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            print("B47_PAIR_COMPLETE",pair,len(ids),flush=True)
    f=pd.DataFrame(rows);c=pd.DataFrame(configs);h=pd.DataFrame(selected)
    check(len(c)==24 and len(c[c.variant.isin([v[0] for v in VARIANTS])])==16,"Variant coverage")
    check(len(f)==6*len(h)==solves and parity==2*len(h),"Point count")
    check(not f.duplicated(["pair","variant","hour_index"]).any(),"Unique points")
    summaries=[]
    for (pair,label),a in f.groupby(["pair","variant"]):
        b=a[a.converged];ref=f[(f.pair==pair)&(f.variant=="REFERENCE")].set_index("hour_index")
        check(set(a.hour_index)==set(ref.index),"Matched hours")
        aa=a.set_index("hour_index");both=aa.converged&ref.converged
        summaries.append(dict(pair=pair,variant=label,points=len(a),converged=int(a.converged.sum()),passed=int(a.all_lv_pass.sum()),rescued=int((~ref.all_lv_pass&aa.all_lv_pass).sum()),lost=int((ref.all_lv_pass&~aa.all_lv_pass).sum()),min_voltage_pu=None if b.empty else float(b.min_lv_voltage_pu.min()),peak_trafo_pct=None if b.empty else float(b.trafo_loading_pct.max()),max_loss_kw=None if b.empty else float(b.loss_kw.max()),median_delta_voltage_pu=None if not both.any() else float((aa.min_lv_voltage_pu-ref.min_lv_voltage_pu)[both].median()),median_delta_trafo_pct=None if not both.any() else float((aa.trafo_loading_pct-ref.trafo_loading_pct)[both].median()),median_delta_loss_kw=None if not both.any() else float((aa.loss_kw-ref.loss_kw)[both].median())))
    for name,data in (("points.csv",f),("configurations.csv",c),("selected_hours.csv",h),("summary.csv",pd.DataFrame(summaries))):
        q.write_new(out/name,data.to_csv(index=False).encode())
    report=dict(status="B47_SAMPLED_FIXED_DISPATCH_ONLY",house_count=n,logical_configurations=len(c),new_configurations=16,selected_pair_hours=len(h),baseline_parity_solves=parity,new_variant_AC_solves=solves-parity,total_AC_solves=solves,new_LP_solves=0,new_annual_AC_solves=0,source_archive_sha256=q.ARCHIVE_SHA,core_sha256=registry["core_sources"]["case1/core/ac_point.py"],workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),output_sha256={p.name:sha(p.read_bytes()) for p in out.glob("*.csv")},summary=summaries,interpretation="Matched selected hours only. Failure sampling capped at 12 per parent, not annual rates. Original fixed dispatch, no hardware or control changes.")
    d.json_new(out/"receipt.json",report)
    dest=out.parent/("B47_N"+str(n)+".zip")
    check(not dest.exists(),"Fresh archive")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.glob("*.csv"))+[out/"receipt.json"]:z.write(p,p.name)
    with zipfile.ZipFile(dest) as z:check(z.testzip() is None,"CRC")
    b=dest.read_bytes();s=base64.b64encode(b).decode();check(len(s)<=2200000,"Transport cap")
    print("B47_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B47_ARCHIVE "+sha(b)+" "+str(len(b)),flush=True)
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,c in enumerate(chunks):print(f"B47_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--houses",type=int,choices=[5,10,15],required=True);v=a.parse_args();run(v.b1.resolve(),v.archive.resolve(),v.out.resolve(),v.houses)
