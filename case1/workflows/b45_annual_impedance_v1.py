"""B45 annual validation of decision-relevant equivalent impedance alternatives.
Original signed annual P, original hardware, no new LP, no baseline annual rerun.
"""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.workflows import b45_n15_impedance_v1 as b45
from case1.core import ac_point as ac
q=d.q
ROOT=d.ROOT
check=d.check
sha=d.sha
B45_SHA="8868926398559b23e3033ece18c3c24139cdd74ca67731bb5dd3d809ff4c9a24"
PLAN={"17_SHARED2":(17,"SHARED",2),"21_SHARED2":(21,"SHARED",2),
      "18_ALL2":(18,"ALL",2),"18_SHARED3":(18,"SHARED",3),
      "22_ALL3":(22,"ALL",3),"22_SHARED4":(22,"SHARED",4)}

def source():
    path=ROOT/d.DIR/"outputs/b45_2026-12-01/B45_IMPEDANCE_DIAGNOSTICS.zip"
    check(sha(path.read_bytes())==B45_SHA,"B45 evidence")
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"B45 CRC")
        rec=json.loads(z.read("receipt.json"))
        for n,h in rec["output_sha256"].items():check(sha(z.read(n))==h,"B45 member "+n)
        pts=pd.read_csv(io.BytesIO(z.read("impedance_points.csv")))
        inv=pd.read_csv(io.BytesIO(z.read("branch_inventory.csv")))
    check(len(pts)==196 and len(inv)==420,"B45 coverage")
    return pts,inv

def run(b1,archive,out,option):
    check(option in PLAN,"Approved six alternatives")
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    m,scope,mult=PLAN[option];cid=f"B43_Q0_{m:02d}"
    pts,inv=source()
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Annual matrix")
    r,t,profiles,head,hm,signed,original,cfg,equip,tariff=d.prepare(b1,archive,out,cid)
    oldconfig,old=d.annual(cid,table)
    for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
        check(cfg[k]==oldconfig[k],"Original identity "+k)
    check(r.topology=="MST" and r.layout=="UNIFORM_AAC10","Scope")
    for key,source_col in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
        check(np.allclose(old[key],t[source_col],atol=1e-10,rtol=0),"Original source "+key)
    check(pd.to_datetime(old.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Original clock")
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1])
    g=q.tables(b1,r1)
    no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
    en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
    branches=[]
    terr,lengths,shared=q.make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
    net,meta=q.net_for(terr,no,"head")
    check(set(meta["loads"])==set(r.members.split(";")),"Cohort")
    ids=meta["line_ids"]
    expected={"proposed_branch_"+str(x.branch_id):float(x.base_length_m)*r.route_factor/1000 for x in en.itertuples()}
    check(len(ids)==len(expected) and set(net.line.loc[ids,"name"])==set(expected),"Branch identity")
    check(net.line.loc[ids,"name"].is_unique and net.line.loc[ids,"parallel"].eq(1).all(),"Original circuits")
    check(np.allclose(net.line.loc[ids,"r_ohm_per_km"],1.312,atol=1e-12,rtol=0) and np.allclose(net.line.loc[ids,"x_ohm_per_km"],.16,atol=1e-12,rtol=0) and np.allclose(net.line.loc[ids,"max_i_ka"],.18,atol=1e-12,rtol=0),"Original line parameters")
    selected=[j for j in ids if scope=="ALL" or scope=="SHARED" and net.line.at[j,"name"].removeprefix("proposed_branch_") in shared]
    check(scope=="BASE" and not selected or scope=="ALL" and len(selected)==len(ids) or scope=="SHARED" and 0<len(selected)<len(ids),"Branch scope")
    # pandapower's parallel parameter applies equal uncoupled circuits:
    # series impedance / n; aggregate ampacity * n. No mutual coupling model.
    net.line.loc[selected,"parallel"]=mult
    check(net.line.loc[ids,"parallel"].isin([1,mult]).all(),"Parallel assignment")
    length_extra=0.
    for j in ids:
        name=str(net.line.at[j,"name"]);length=float(net.line.at[j,"length_km"])
        check(abs(length-expected[name])<1e-9,"Length unchanged")
        n=int(net.line.at[j,"parallel"]);length_extra+=(n-1)*length*1000
        branches.append(dict(case_year_id=cid,scope=scope,multiplier=mult,branch_id=name.removeprefix("proposed_branch_"),length_m=length*1000,circuits=n,equivalent_r_ohm_per_km=1.312/n,equivalent_x_ohm_per_km=.16/n,aggregate_ampacity_a=180*n,extra_circuit_m=(n-1)*length*1000))

    inventory=pd.DataFrame(branches).sort_values("branch_id").reset_index(drop=True)
    refinv=inv[inv.case_year_id.eq(cid)&inv.scope.eq(scope)&inv.multiplier.eq(mult)].sort_values("branch_id").reset_index(drop=True)
    check(len(inventory)==len(refinv)==15 and inventory.branch_id.equals(refinv.branch_id),"Inventory identity")
    for c in ("length_m","circuits","equivalent_r_ohm_per_km","equivalent_x_ohm_per_km","aggregate_ampacity_a","extra_circuit_m"):
        check(np.allclose(inventory[c],refinv[c],atol=1e-9,rtol=0),"B45 inventory "+c)
    test=pts[pts.case_year_id.eq(cid)&pts.scope.eq(scope)&pts.multiplier.eq(mult)].set_index("hour_index")
    check(len(test)>0 and test.index.is_unique and test.converged.all(),"B45 points")
    # Original head replay independent of alternative annual calculation.
    for i in sorted(test.index):
        a=ac.legacy_b(ac.solve_point(head,hm,profiles.iloc[i],r.pf,float(t.inverter_ac_kw.iloc[i]),0.,exact_cohort=True),ac.B42,0.)
        d.compare_baseline(a,old.iloc[i])
    star=f"B43_Q0_{m+2:02d}"
    starcfg,starframe=d.annual(star,table)
    check(starcfg["trajectory_sha256"]==cfg["trajectory_sha256"] and starcfg["members"]==cfg["members"] and starcfg["topology"]=="STAR" and starcfg["route_factor"]==cfg["route_factor"],"STAR identity")
    sn=g["network_nodes"];sn=sn[sn.case_id.eq(starcfg["case_id"])]
    se=g["network_branches"];se=se[se.case_id.eq(starcfg["case_id"])]
    check(len(se)==15 and len(sn)==16,"STAR geometry")
    base_route=float(inventory.length_m.sum())
    star_route=float(se.base_length_m.sum())*float(r.route_factor)
    cfg.update(option=option,reinforcement_scope=scope,parallel_multiplier=mult,source_b45_sha256=B45_SHA,original_annual_archive_sha256=str(table.loc[cid,"archive"]),base_route_m=base_route,extra_circuit_m=length_extra,total_equivalent_circuit_m=base_route+length_extra,matched_star_route_m=star_route,workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")))
    d.json_new(out/"configuration.json",cfg)
    q.write_new(out/"branch_inventory.csv",inventory.to_csv(index=False).encode())
    cp=out/"checkpoints";cp.mkdir();frames=[];solves=0;parity=0
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for i in ids:
                v=t.iloc[i];p=float(v.inverter_ac_kw)
                check(0<=p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-8,"P bound")
                a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],r.pf,p,0.,exact_cohort=True),ac.B42,0.);solves+=1
                ans.append(dict(hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return ans
        frame,reused=q.checkpoint(cp/f"block_{start:05d}.csv",ids,cfg,produce)
        check(not reused,"Fresh annual")
        for a in frame.itertuples():
            i=a.hour_index
            if i in test.index:
                d.compare_baseline(a._asdict(),test.loc[i]);parity+=1
        frames.append(frame)
        print(f"B45_ANNUAL_PROGRESS {option} {ids[-1]+1}/8760",flush=True)
    frame=pd.concat(frames,ignore_index=True)
    check(solves==8760 and parity==len(test) and frame.hour_index.tolist()==list(range(8760)),"Full year and signed parity")
    q.write_new(out/"annual_hourly.csv",frame.to_csv(index=False).encode())
    summary=q.summary(frame,t,equip,tariff)
    report=dict(status="B45_EQUIVALENT_IMPEDANCE_ANNUAL_COMPLETE",option=option,case_year_id=cid,new_AC_solves=solves,original_parity_AC_solves=len(test),alternative_signed_parity=parity,new_LP_solves=0,original_failed_hours=int(table.loc[cid,"failed_hours"]),original_ac_loss_kwh=float(table.loc[cid,"ac_loss_kwh"]),matched_star_case=star,matched_star_failed_hours=int(table.loc[star,"failed_hours"]),matched_star_ac_loss_kwh=float(table.loc[star,"ac_loss_kwh"]),base_route_m=base_route,extra_circuit_m=length_extra,total_equivalent_circuit_m=base_route+length_extra,matched_star_route_m=star_route,summary=summary,output_sha256={n:sha((out/n).read_bytes()) for n in ("configuration.json","branch_inventory.csv","annual_hourly.csv")},interpretation="Fixed original signed dispatch Q0, ideal equal uncoupled circuits, conditional annual electrical screen; no cable design, field approval, or infrastructure-cost optimization.")
    d.json_new(out/"receipt.json",report)
    path=out.parent/(option+"_B45_ANNUAL.zip");check(not path.exists(),"Fresh archive")
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in ("configuration.json","branch_inventory.csv","annual_hourly.csv","receipt.json"):z.write(out/name,name)
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode()
    print("B45_ANNUAL_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B45_ANNUAL_ARCHIVE_SHA "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Trace transport cap; artifact retained")
    chunks=[s[j:j+4000] for j in range(0,len(s),4000)]
    for j,c in enumerate(chunks):print(f"B45_ANNUAL_CHUNK {j+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--option",choices=sorted(PLAN),required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve(),x.option)
