"""B45 N15 head-Q0 equivalent branch impedance sensitivity.
Parallel equal branches are a mathematical sensitivity, not installed cable advice.
"""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.core import ac_point as ac
from run_b3_load_only_pilot import conductor_params

q=d.q
ROOT=d.ROOT
check=d.check
sha=d.sha
B44_SHA="3f6623a1c6bed13f4523b83f8d4677d5eae3a5b080cc03179ce7cd5d74ec0d40"
LAYOUTS=[("BASE",1)]+[(s,n) for s in ("SHARED","ALL") for n in (2,3,4)]

def source():
    path=ROOT/d.DIR/"outputs/b44_2026-12-01/B44_TARGETED_PLACEMENT.zip"
    check(sha(path.read_bytes())==B44_SHA,"B44 archive")
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"B44 CRC")
        rec=json.loads(z.read("receipt.json"))
        for n,h in rec["output_sha256"].items():check(sha(z.read(n))==h,"B44 member "+n)
        plan=pd.read_csv(io.BytesIO(z.read("selected_hours.csv")))
    check(len(plan)==28 and not plan.duplicated(["mst_case","hour_index"]).any(),"B44 selection")
    return plan

def run(b1,archive,out):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    plan=source()
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Annual matrix")
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1])
    g=q.tables(b1,r1)
    check(conductor_params("AAC","1/0")== (1.312,.16,.18,True),"Conductor registry")
    rows=[];branches=[];summaries=[];solves=0
    for m in (17,18,21,22):
        cid=f"B43_Q0_{m:02d}"
        work=out/cid;work.mkdir()
        r,t,profiles,head,hm,signed,original,cfg,equip,tariff=d.prepare(b1,archive,work,cid)
        oldconfig,old=d.annual(cid,table)
        for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
            check(cfg[k]==oldconfig[k],"Original identity "+k)
        check(r.topology=="MST" and r.layout=="UNIFORM_AAC10","Scope")
        for key,source_col in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
            check(np.allclose(old[key],t[source_col],atol=1e-10,rtol=0),"Original source "+key)
        check(pd.to_datetime(old.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist(),"Original clock")
        picks=plan[plan.mst_case.eq(cid)]
        check(len(picks)>0,"Selected points")
        no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
        en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
        for scope,mult in LAYOUTS:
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
            for row in picks.itertuples():
                i=int(row.hour_index);v=t.iloc[i];p=float(v.inverter_ac_kw)
                check(pd.Timestamp(row.timestamp)==pd.Timestamp(v.timestamp_lst),"Selection clock")
                check(0<=p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-8,"P bound")
                z=ac.solve_point(net,meta,profiles.iloc[i],r.pf,p,0.,exact_cohort=True)
                a=ac.legacy_b(z,ac.B42,0.);solves+=1
                if scope=="BASE":d.compare_baseline(a,old.iloc[i])
                rows.append(dict(case_year_id=cid,condition=r.condition,transformer_kva=float(r.transformer_kva),scope=scope,multiplier=mult,hour_index=i,timestamp=v.timestamp_lst,reasons=row.reasons,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),head_pass=bool(old.iloc[i].all_lv_pass),extra_circuit_m=length_extra,min_voltage_house=None if z is None else z.min_house,**a))
        print("B45_PROGRESS "+cid,flush=True)
    f=pd.DataFrame(rows)
    check(solves==len(f)==196 and not f.duplicated(["case_year_id","scope","multiplier","hour_index"]).any(),"Point coverage")
    check(f.groupby(["case_year_id","hour_index"]).size().eq(7).all(),"Matched options")
    for (cid,scope,n),t in f.groupby(["case_year_id","scope","multiplier"]):
        c=t[t.converged]
        summaries.append(dict(case_year_id=cid,scope=scope,multiplier=int(n),points=len(t),converged=int(t.converged.sum()),passed=int(t.all_lv_pass.sum()),rescued=int((~t.head_pass&t.all_lv_pass).sum()),lost=int((t.head_pass&~t.all_lv_pass).sum()),min_voltage_pu=None if c.empty else float(c.min_lv_voltage_pu.min()),max_voltage_pu=None if c.empty else float(c.max_lv_voltage_pu.max()),peak_trafo_pct=None if c.empty else float(c.trafo_loading_pct.max()),peak_line_pct=None if c.empty else float(c.line_loading_pct.max()),extra_circuit_m=float(t.extra_circuit_m.iloc[0])))
    for name,obj in (("impedance_points.csv",f),("branch_inventory.csv",pd.DataFrame(branches)),("impedance_summary.csv",pd.DataFrame(summaries)),("selected_hours.csv",plan)):
        q.write_new(out/name,obj.to_csv(index=False).encode())
    report=dict(status="B45_EQUIVALENT_IMPEDANCE_DIAGNOSTIC_ONLY",source_b44_sha256=B44_SHA,selected_hours=len(plan),new_AC_solves=solves,baseline_parity=28,alternative_points=168,new_LP_solves=0,new_annual_AC_solves=0,summary=summaries,output_sha256={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")},interpretation="Ideal equal uncoupled parallel circuits as sensitivity only; not surveyed route, cable design, installation recommendation or annual feasibility.")
    d.json_new(out/"receipt.json",report)
    path=out.parent/"B45_IMPEDANCE_DIAGNOSTICS.zip";check(not path.exists(),"Fresh archive")
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.glob("*.csv")):z.write(f,f.name)
        z.write(out/"receipt.json","receipt.json")
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"Archive CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode()
    check(len(s)<=2200000,"Trace transport cap")
    print("B45_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B45_ARCHIVE_SHA "+sha(raw)+" "+str(len(raw)),flush=True)
    chunks=[s[j:j+4000] for j in range(0,len(s),4000)]
    for j,c in enumerate(chunks):print(f"B45_CHUNK {j+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve())
