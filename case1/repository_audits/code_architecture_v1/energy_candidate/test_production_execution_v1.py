"""Run only selected, previously qualified A/B points via production adapter."""
import argparse,json,sys,hashlib
from pathlib import Path
import pandas as pd
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.workflows.production_execution_v1 import execute,require
from case1.workflows import production_plan_v1 as p
from test_production_plan_v1 import A,B

def run(b1,out):
    require(not out.exists(),"Output exists")
    q,none=execute(REPO,A)
    require(q["status"]=="PLAN_ONLY_FROZEN" and none is None,"Default must not solve")
    requests=[]
    for case in sorted(p.A_CASES):
        ep=p.PV_A+"energy_"+case.split("_mapped_")[0]+"/"
        ap=p.PV_A+"annual_ac_replays_v1/"+case+"/"
        sm=p.read_json(REPO,ap+"ac_summary.json",p.A_SUMMARY_HASHES[case])
        em=p.read_json(REPO,ep+"energy_manifest.json",sm["energy_manifest_sha256"])
        e=pd.read_csv(REPO/ep/"energy_hourly_2025.csv",parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        a=pd.read_csv(REPO/ap/"ac_hourly.csv",parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        day=e.pv_dc_available_kw.gt(1e-9)
        chosen=sorted({a.min_v_pu.idxmin(),a.max_trafo_pct.idxmax(),e.inverter_ac_kw.idxmax(),a.loc[day,"q_selected_kvar"].abs().idxmax(),e.loc[~day,"demand_kw"].idxmax(),a.index[0]})
        requests.append(dict(A,scenario={"case_id":case},hour_indices=[int(e.index.get_loc(t)) for t in chosen],output_directory="remote-research/production-plans/A_"+case.split("_mapped_")[0]))
    rec=p.read_json(REPO,p.B42,p.PINNED[p.B42])
    import io
    with p.read_zip(p.digest_file(REPO,p.CONTROL_B,rec["archive"]["sha256"])) as z:
        plan=pd.read_csv(io.BytesIO(z.read("plan.csv")))
    from case1.core.energy_interface import EnergyModel,load_checked
    energy=EnergyModel(REPO);energy.a.repo_modules(REPO)
    b=load_checked("run_b42_control",REPO/p.STUDY_B/"run_b42_control.py")
    plan["day"]=plan.pv_dc_available_kw.gt(1e-6)
    picked=plan.sort_values(list(b.KEY)).groupby(["house_count","topology","condition","day"],sort=True).head(1)
    require(len(picked)==24,"B selected coverage")
    for day in (False,True):
        r=picked[picked.day.eq(day)].iloc[0]
        sc={k:r[k] for k in ("run_id","case_id","condition","layout")}
        sc.update(transformer_kva=float(r.transformer_kva),placement="head" if day else "end")
        for policy in ("B42_CONTROL","B42_Q0"):
            requests.append(dict(B,scenario=sc,ac_policy=policy,hour_indices=[int(r.hour_index)],output_directory="remote-research/production-plans/B_"+str(int(day))+"_"+policy))
    out.mkdir(parents=True)
    reports=[]
    for i,req in enumerate(requests):
        receipt,points=execute(REPO,req,bounded_regression=True,b1=b1)
        f=out/f"points_{i:02d}.csv";points.to_csv(f,index=False)
        receipt["output_sha256"]=hashlib.sha256(f.read_bytes()).hexdigest()
        reports.append(receipt)
        print("EXECUTION_CASE "+str(i)+" "+str(len(points)),flush=True)
    require(sum(r["policy_rows"] for r in reports[:3])==14,"A expected 14 points")
    require(sum(r["policy_rows"] for r in reports[3:])==12,"B expected 12 policy rows")
    report=dict(status="PASS",requests=len(reports),a_points=14,b_policy_rows=12,max_signed_delta=max(r["max_signed_delta"] for r in reports),new_LP_solves=0,new_annual_AC_solves=0,scientific_execution_authorized=False,annual_ac_qualified=False,cases=reports)
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("PRODUCTION_EXECUTION_RECEIPT "+json.dumps({k:v for k,v in report.items() if k!="cases"},allow_nan=False),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.out.resolve())
