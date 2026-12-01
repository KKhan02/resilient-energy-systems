"""B44: targeted N15 placement diagnosis on signed annual schedules.
No LP or annual AC. Reuse shared AC core and B41 geometry.
"""
import argparse,base64,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.core import ac_point as ac
q=d.q
ROOT=d.ROOT
check=d.check
sha=d.sha

def select(mst,star,severe):
    """Deterministic extrema in failure strata, with passing controls."""
    choices={}
    def pick(f,col,ascending,label):
        if len(f):
            i=int(f.sort_values([col,"hour_index"],ascending=[ascending,True]).iloc[0].hour_index)
            choices.setdefault(i,set()).add(label)
    bad=mst[~mst.all_lv_pass]
    good=mst[mst.all_lv_pass]
    night=bad[bad.pv_dc_available_kw<=1e-6]
    day=bad[bad.pv_dc_available_kw>1e-6]
    pick(bad,"min_lv_voltage_pu",True,"MST_WORST_V")
    pick(bad,"hour_index",True,"MST_FIRST_FAIL")
    pick(night,"min_lv_voltage_pu",True,"ZERO_PV_WORST_V")
    pick(day,"min_lv_voltage_pu",True,"DAY_WORST_V")
    pick(bad,"battery_soc_usable_kwh",True,"FAIL_LOWEST_SOC")
    pick(bad,"battery_soc_usable_kwh",False,"FAIL_HIGHEST_SOC")
    pick(bad,"gross_kw",False,"FAIL_MAX_DEMAND")
    pick(bad,"trafo_loading_pct",False,"FAIL_MAX_TRAFO")
    pick(good,"min_lv_voltage_pu",True,"MST_PASS_NEAR_LIMIT")
    pick(good,"inverter_p_kw",False,"MST_PASS_MAX_P")
    pick(star,"trafo_loading_pct",False,"STAR_MAX_TRAFO")
    if severe:
        for i in (6092,7940):choices.setdefault(i,set()).add("SEVERE_REFERENCE_EVENT")
    check(choices and len(choices)<=13,"Bounded selection")
    return choices

def run(b1,archive,out):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Annual matrix")
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1])
    g=q.tables(b1,r1)
    rows=[];sites=[];plan=[];counts=[];solves=0
    for m,s in ((17,19),(18,20),(21,23),(22,24)):
        mid,sid=(f"B43_Q0_{j:02d}" for j in (m,s))
        cm,fm=d.annual(mid,table);cs,fs=d.annual(sid,table)
        for key in ("run_id","site_id","condition","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","trajectory_sha256"):
            check(cm[key]==cs[key],"Matched pair "+key)
        for col in ("hour_index","timestamp","gross_kw","inverter_p_kw","pv_dc_available_kw","battery_soc_usable_kwh"):
            check(fm[col].equals(fs[col]),"Matched annual inputs "+col)
        picks=select(fm,fs,cm["condition"]=="SEVERE")
        for i,reasons in sorted(picks.items()):
            plan.append(dict(mst_case=mid,star_case=sid,hour_index=i,timestamp=fm.iloc[i].timestamp,reasons=";".join(sorted(reasons))))
        for cid,oldconfig,old in ((mid,cm,fm),(sid,cs,fs)):
            work=out/cid;work.mkdir()
            r,t,profiles,head,hm,signed,original,cfg,equip,tariff=d.prepare(b1,archive,work,cid)
            for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
                check(cfg[k]==oldconfig[k],"Original identity "+k)
            for key,source in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
                check(np.allclose(old[key],t[source],atol=1e-10,rtol=0),"Original source "+key)
            check(pd.to_datetime(old.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Original clock")
            no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
            en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
            for place in ("head","middle","end"):
                # Reconstruct each hypothetical network independently using B41.
                terr,_,_=q.make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
                net,meta=q.net_for(terr,no,place)
                check(set(meta["loads"])==set(r.members.split(";")),"Cohort")
                node=meta["node"];coord=meta["graph"].nodes[node]
                sites.append(dict(case_year_id=cid,placement=place,node=node,longitude=float(coord["x"]),latitude=float(coord["y"]),root_distance_m=float(meta["dist"][node]),hypothetical=True))
                for i,reasons in sorted(picks.items()):
                    v=t.iloc[i];p=float(v.inverter_ac_kw)
                    check(0<=p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-8,"P bound")
                    z=ac.solve_point(net,meta,profiles.iloc[i],r.pf,p,0.,exact_cohort=True)
                    a=ac.legacy_b(z,ac.B42,0.);solves+=1
                    if place=="head":d.compare_baseline(a,old.iloc[i])
                    rows.append(dict(case_year_id=cid,paired_mst=mid,topology=r.topology,condition=r.condition,transformer_kva=float(r.transformer_kva),placement=place,hour_index=i,timestamp=v.timestamp_lst,reasons=";".join(sorted(reasons)),gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),head_pass=bool(old.iloc[i].all_lv_pass),min_voltage_house=None if z is None else z.min_house,**a))
            print("B44_PROGRESS "+cid,flush=True)
    f=pd.DataFrame(rows);pl=pd.DataFrame(plan)
    check(len(f)==6*len(pl)==solves and solves<=312 and not f.duplicated(["case_year_id","placement","hour_index"]).any(),"Exact paired coverage")
    check(f.groupby(["paired_mst","hour_index"]).size().eq(6).all(),"Matched strata")
    f["outcome"]=np.select([f.head_pass&f.all_lv_pass,~f.head_pass&f.all_lv_pass,f.head_pass&~f.all_lv_pass],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    for (cid,place),t in f.groupby(["case_year_id","placement"]):
        good=t[t.converged]
        counts.append(dict(case_year_id=cid,placement=place,points=len(t),converged=int(t.converged.sum()),passed=int(t.all_lv_pass.sum()),rescued=int(t.outcome.eq("RESCUED").sum()),lost=int(t.outcome.eq("LOST").sum()),minimum_voltage_pu=None if good.empty else float(good.min_lv_voltage_pu.min()),maximum_voltage_pu=None if good.empty else float(good.max_lv_voltage_pu.max()),peak_trafo_pct=None if good.empty else float(good.trafo_loading_pct.max()),peak_line_pct=None if good.empty else float(good.line_loading_pct.max())))
    for name,obj in (("selected_hours.csv",pl),("placement_points.csv",f),("placement_sites.csv",pd.DataFrame(sites)),("placement_summary.csv",pd.DataFrame(counts))):
        q.write_new(out/name,obj.to_csv(index=False).encode())
    report=dict(status="B44_TARGETED_PLACEMENT_ONLY",paired_hours=len(pl),new_AC_solves=solves,head_parity_solves=2*len(pl),remote_placement_solves=4*len(pl),new_LP_solves=0,new_annual_AC_solves=0,summary=counts,output_sha256={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")},interpretation="Fixed original signed P/Q0, intentionally selected diagnostic strata not annual frequency; hypothetical topology-relative positions, not land or route approval.")
    d.json_new(out/"receipt.json",report)
    path=out.parent/"B44_TARGETED_PLACEMENT.zip";check(not path.exists(),"Fresh archive")
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.glob("*.csv")):z.write(f,f.name)
        z.write(out/"receipt.json","receipt.json")
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"Archive CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode()
    check(len(s)<=2200000,"Trace transport cap")
    print("B44_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B44_ARCHIVE_SHA "+sha(raw)+" "+str(len(raw)),flush=True)
    chunks=[s[j:j+4000] for j in range(0,len(s),4000)]
    for j,c in enumerate(chunks):print(f"B44_CHUNK {j+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve())
