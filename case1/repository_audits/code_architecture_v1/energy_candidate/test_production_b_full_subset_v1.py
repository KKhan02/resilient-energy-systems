"""Replay the entire previously qualified B integrated subset through production.
No new study cases, annual AC, or optimization. Keep standalone Q0 independent.
"""
import argparse,base64,hashlib,io,json,sys,zipfile
from pathlib import Path
import pandas as pd
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.workflows.production_execution_v1 import execute,require,compare
from case1.workflows import production_plan_v1 as p
from test_production_plan_v1 import B
from case1.core.energy_interface import EnergyModel,load_checked

def run(b1,out):
    require(not out.exists(),"Output exists")
    rec=p.read_json(REPO,p.B42,p.PINNED[p.B42])
    with p.read_zip(p.digest_file(REPO,p.CONTROL_B,rec["archive"]["sha256"])) as z:
        raw=z.read("plan.csv")
        require(p.sha(raw)==rec["report"]["output_hashes"]["plan.csv"],"Signed plan")
        plan=pd.read_csv(io.BytesIO(raw))
    energy=EnergyModel(REPO);energy.a.repo_modules(REPO)
    b=load_checked("run_b42_control",REPO/p.STUDY_B/"run_b42_control.py")
    plan["day"]=plan.pv_dc_available_kw.gt(1e-6)
    picked=plan.sort_values(list(b.KEY)).groupby(["house_count","topology","condition","day"],sort=True).head(1)
    require(len(picked)==24 and not picked.duplicated(list(b.KEY)).any(),"Prior subset identity")
    require(len(picked.groupby(["house_count","topology","condition","day"]))==24,"Strata")
    out.mkdir(parents=True)
    records=[];deltas=[];control=[];q0=[];seen=set()
    for i,r in enumerate(picked.itertuples(index=False)):
        key=tuple(getattr(r,k) for k in b.KEY)
        sc={k:getattr(r,k) for k in ("run_id","case_id","condition","layout")}
        sc["transformer_kva"]=float(r.transformer_kva)
        for placement in ("head","middle","end"):
            scenario=dict(sc,placement=placement)
            require((key,placement) not in seen,"Duplicate point");seen.add((key,placement))
            results={}
            for policy in ("B42_CONTROL","B42_Q0"):
                request=dict(B,scenario=scenario,ac_policy=policy,hour_indices=[int(r.hour_index)],output_directory=f"remote-research/production-plans/fullB_{i:02d}_{placement}_{policy}")
                receipt,points=execute(REPO,request,bounded_regression=True,b1=b1)
                require(receipt["status"]=="PASS_BOUNDED_REGRESSION" and not receipt["annual_ac_qualified"] and not receipt["scientific_execution_authorized"] and receipt["new_LP_solves"]==receipt["new_annual_AC_solves"]==0,"Scope")
                require(len(points)==(5 if policy=="B42_CONTROL" else 1),"Policy row count")
                deltas.append(receipt["max_signed_delta"])
                results[policy]=points
                for row in points.to_dict("records"):
                    row.update(scenario,source_hour_index=int(r.hour_index),source_day=bool(r.day),route=policy)
                    (control if policy=="B42_CONTROL" else q0).append(row)
                records.append(dict(request=request,receipt=receipt))
            a=results["B42_CONTROL"];a=a[a.policy=="Q0"]
            require(len(a)==1,"Control Q0 uniqueness")
            aa=a.iloc[0].to_dict();bb=results["B42_Q0"].iloc[0].to_dict()
            delta=compare(bb,aa,set(bb))
            deltas.append(delta)
        print(f"FULL_B_PROGRESS {i+1}/24 selected configuration-hours",flush=True)
    require(len(seen)==72 and len(control)==360 and len(q0)==72 and len(records)==144,"Complete production subset")
    paths=[]
    for name,rows in [("control_points.csv",control),("standalone_q0.csv",q0)]:
        path=out/name;pd.DataFrame(rows).to_csv(path,index=False);paths.append(path)
    f=out/"requests.json";f.write_text(json.dumps(records,indent=2,allow_nan=False)+"\n",encoding="utf-8");paths.append(f)
    report=dict(status="PASS",archived_config_hours=24,network_placement_hours=72,control_policy_rows=360,standalone_q0_rows=72,requests=144,max_signed_or_q0_delta=max(deltas),absolute_tolerance=1e-7,new_LP_solves=0,new_annual_AC_solves=0,annual_ac_qualified=False,scientific_execution_authorized=False,output_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in paths},limitations=["Previously qualified 24 configuration-hours only; not all 171 B42 selections or annual operation.","Historical controller failure classifications retained; PASS refers to equivalence, not feasibility."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("FULL_B_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
    archive=out.parent/"FULL_B_PRODUCTION.zip"
    require(not archive.exists(),"Archive exists")
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.iterdir()):z.write(f,f.name)
    with zipfile.ZipFile(archive) as z:require(z.testzip() is None,"Archive CRC")
    raw=archive.read_bytes();encoded=base64.b64encode(raw).decode("ascii")
    print("FULL_B_ARCHIVE_SHA "+hashlib.sha256(raw).hexdigest()+" "+str(len(raw)),flush=True)
    require(len(encoded)<=400000,"Trace transport cap")
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,c in enumerate(chunks):print(f"FULL_B_CHUNK {i+1}/{len(chunks)} {c}")
    print("FULL_B_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.out.resolve())
