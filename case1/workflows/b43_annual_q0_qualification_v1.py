"""B4.3 annual workflow entry qualification. Shared AC core, original signed schedules.
This entry point performs only the signed B4 sample replay and checkpoint tests.
Full-year execution requires a later explicit qualified entry point.
"""
import argparse,base64,hashlib,io,json,sys,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
STUDY=ROOT/"case1/studies/SEEDExchange_StudyB_Integration_v1"
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(STUDY))
from run_b43_head_q0_annual import sources,plan_cases,summary,KEY,MET
from run_b4_exact_cohort_pilot import verify,tables,read_archive,make_territory,BASE
from run_b42_control import net_for
from qualify_b4_annual_inputs import qualify
from case1.workflows import production_plan_v1 as planner
from case1.core import ac_point as ac

ARCHIVE_SHA="2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef"
FIELDS=["hour_index","timestamp","gross_kw","inverter_p_kw","pv_dc_available_kw","battery_soc_usable_kwh","converged","all_lv_pass","screen_pass","q_kvar",*MET,"min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]

def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def identity(x):return sha(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def write_new(path,b):
    # Fail closed: never replace an existing result. A partial write is rejected
    # by the hash/sidecar check, not silently considered complete.
    with path.open("xb") as f:f.write(b)
def validate_rows(frame,ids):
    check(list(frame.columns)==FIELDS,"Checkpoint schema")
    check(frame.hour_index.tolist()==list(ids),"Checkpoint chronology")
    check(frame.converged.isin([True,False]).all() and frame.all_lv_pass.isin([True,False]).all(),"Checkpoint status")
    failed=~frame.converged.astype(bool)
    check(not frame.loc[failed,"all_lv_pass"].astype(bool).any(),"Nonconvergent false pass")
    check(frame.loc[failed,MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]].isna().all().all(),"Nonconvergent metrics must remain missing")
    check(frame.q_kvar.eq(0.).all(),"Q0")
    check(np.isfinite(frame.loc[~failed,MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]].to_numpy(float)).all(),"Finite convergence")
def checkpoint(path,ids,config,producer):
    side=path.with_suffix(".json")
    if path.exists() or side.exists():
        check(path.is_file() and side.is_file(),"Incomplete checkpoint pair; retain and inspect")
        meta=json.loads(side.read_text(encoding="utf-8"));raw=path.read_bytes()
        check(meta==dict(config_sha256=identity(config),ids=list(ids),csv_sha256=sha(raw)),"Checkpoint identity/hash")
        frame=pd.read_csv(io.BytesIO(raw));validate_rows(frame,ids)
        return frame,True
    frame=pd.DataFrame(producer()).reindex(columns=FIELDS)
    validate_rows(frame,ids)
    raw=frame.to_csv(index=False).encode("utf-8")
    write_new(path,raw)
    write_new(side,(json.dumps(dict(config_sha256=identity(config),ids=list(ids),csv_sha256=sha(raw)),indent=2)+"\n").encode())
    # Parse persisted bytes, not in-memory floats, to qualify restart boundary.
    frame=pd.read_csv(io.BytesIO(raw));validate_rows(frame,ids)
    return frame,False

def fixture(out):
    out.mkdir()
    f=out/"fixture.csv";ids=[0,1];cfg={"fixture":True}
    base=dict(timestamp="2025-01-01 00:00:00",gross_kw=1.,inverter_p_kw=0.,pv_dc_available_kw=0.,battery_soc_usable_kwh=1.,q_kvar=0.)
    a=dict(base,hour_index=0,converged=True,all_lv_pass=True,screen_pass=True,**{k:1. for k in MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]})
    b=dict(base,hour_index=1,converged=False,all_lv_pass=False)
    frame,reused=checkpoint(f,ids,cfg,lambda:[a,b]);check(not reused and len(frame)==2,"Fixture initial")
    def forbidden():raise AssertionError("Resume must not solve")
    frame,reused=checkpoint(f,ids,cfg,forbidden);check(reused and not bool(frame.iloc[1].converged),"Resume/failure retention")
    for path,ii,cc in ((f,ids,{"fixture":False}),(f,[1,0],cfg)):
        try:checkpoint(path,ii,cc,forbidden)
        except ValueError:pass
        else:raise AssertionError("Bad checkpoint accepted")
    f.write_bytes(f.read_bytes()+b"\n")
    try:checkpoint(f,ids,cfg,forbidden)
    except ValueError:pass
    else:raise AssertionError("Corruption accepted")
    partial=out/"partial.csv";write_new(partial,b"incomplete")
    try:checkpoint(partial,ids,cfg,forbidden)
    except ValueError:pass
    else:raise AssertionError("Incomplete checkpoint accepted")
    print("B43_CHECKPOINT_FIXTURE_PASS valid reuse, nonconvergence, four rejected invalid states",flush=True)

def run(root,b1,archive,out):
    check(root==ROOT and out.is_relative_to(root/"remote-research") and not out.exists(),"Fresh project-contained output")
    planner.digest_file(root,planner.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    registry=planner.verify_registry(root)
    for path,h in planner.PINNED.items():planner.digest_file(root,path,h)
    check(sha(archive.read_bytes())==ARCHIVE_SHA,"Exact original annual archive")
    rec,d=sources();plan=plan_cases(d["plan.csv"],d["sampled_ac.csv"])
    check(len(plan)==24 and int(plan.hours.sum())==210240,"Annual plan coverage")
    out.mkdir(parents=True)
    qualify(root,archive,out/"source_qualification")
    qr=json.loads((out/"source_qualification/manifest.json").read_text(encoding="utf-8"))
    check(qr["status"]=="QUALIFIED_B4_ANNUAL_INPUTS_NOT_AC_VALIDATED" and qr["archive_sha256"]==ARCHIVE_SHA and qr["trajectories"]==18 and qr["hours"]==157680 and qr["sample_points"]==5432,"Source qualification")
    verify(root);read_archive()
    r1=planner.read_json(root,planner.B1,planner.PINNED[planner.B1]);g=tables(b1,r1)
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    check(profiles.shape==(8760,35),"Population")
    plan.to_csv(out/"plan.csv",index=False)
    fixture(out/"checkpoint_fixture")
    cp=out/"checkpoints";cp.mkdir()
    frames=[];reports=[];max_delta=0.;solves=0;reused_rows=0
    base=d["sampled_ac.csv"]
    with zipfile.ZipFile(archive) as z:
        for r in plan.itertuples(index=False):
            name=r.run_id+"_hourly.csv";raw=z.read(name)
            trajectory_hash=rec["report"]["output_hashes"][name]
            check(sha(raw)==trajectory_hash,"Trajectory hash")
            t=pd.read_csv(io.BytesIO(raw))
            check(len(t)==8760,"Annual trajectory length")
            members=r.members.split(";")
            no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
            en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
            terr,_,_=make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
            net,meta=net_for(terr,no,"head");check(set(meta["loads"])==set(members),"Exact network cohort")
            sample=base.copy()
            for k in KEY:sample=sample[sample[k].eq(getattr(r,k))]
            check(len(sample)>0 and sample.hour_index.is_unique and sample.converged.all(),"Signed sample population")
            sidx=sample.set_index("hour_index");ids=sorted(int(i) for i in sidx.index)
            config=dict(case_year_id=r.case_year_id,run_id=r.run_id,case_id=r.case_id,condition=r.condition,layout=r.layout,transformer_kva=float(r.transformer_kva),pf=float(r.pf),route_factor=float(r.route_factor),members=members,policy="B42_Q0",placement="head",trajectory_sha256=trajectory_hash,archive_sha256=ARCHIVE_SHA,core_sha256=registry["core_sources"]["case1/core/ac_point.py"])
            def produce():
                nonlocal solves,max_delta
                result=[]
                for i in ids:
                    v=t.iloc[i];values=profiles.iloc[i][members];p=float(v.inverter_ac_kw)
                    check(abs(float(values.sum())-v.demand_kw)<1e-8,"Hourly gross demand")
                    a=ac.legacy_b(ac.solve_point(net,meta,values,r.pf,p,0.,exact_cohort=True),ac.B42,0.)
                    solves+=1
                    old=sidx.loc[i];check(a["converged"] and a["screen_pass"]==bool(old.screen_pass),"Signed household screen")
                    for col in MET:
                        delta=abs(a[col]-float(old[col]));check(delta<1e-7,"Signed sample "+col);max_delta=max(max_delta,delta)
                    result.append(dict(hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
                return result
            path=cp/(r.case_year_id+".csv")
            frame,reused=checkpoint(path,ids,config,produce);check(not reused,"Fresh qualification")
            def forbidden():raise AssertionError("Checkpoint restart invoked solver")
            replayed,reused=checkpoint(path,ids,config,forbidden);check(reused and frame.equals(replayed),"Checkpoint replay")
            reused_rows+=len(replayed)
            check(pd.to_datetime(frame.timestamp).tolist()==pd.to_datetime(t.iloc[ids].timestamp_lst).tolist(),"Persisted timestamp parity")
            frames.append(frame.assign(case_year_id=r.case_year_id,run_id=r.run_id))
            reports.append(dict(case_year_id=r.case_year_id,run_id=r.run_id,sampled_hours=len(ids),trajectory_sha256=trajectory_hash,checkpoint_sha256=sha(path.read_bytes()),all_lv_pass_hours=int(frame.all_lv_pass.sum())))
            print(f"B43_SHARED_PROGRESS {len(reports)}/24 cases; {solves} signed samples",flush=True)
    check(len(reports)==24 and solves==sum(x["sampled_hours"] for x in reports)==reused_rows,"Complete sample/restart coverage")
    pd.concat(frames,ignore_index=True).to_csv(out/"signed_sample_replay.csv",index=False)
    pd.DataFrame(reports).to_csv(out/"sample_case_receipts.csv",index=False)
    files=["plan.csv","signed_sample_replay.csv","sample_case_receipts.csv"]
    report=dict(status="PASS_B43_SHARED_SAMPLE_AND_CHECKPOINT_QUALIFICATION_ONLY",source_archive_sha256=ARCHIVE_SHA,annual_input_trajectories=18,annual_input_hours=157680,planned_case_years=24,planned_annual_AC_hours=210240,signed_sample_regressions=solves,checkpoint_rows_reused_without_solve=reused_rows,max_signed_delta=max_delta,absolute_tolerance=1e-7,checkpoint_fixture_pass=True,new_LP_solves=0,new_annual_AC_solves=0,annual_execution_qualified=False,output_sha256={n:sha((out/n).read_bytes()) for n in files},limitations=["Sample-only qualification, not annual execution or feasibility. Legacy B4 household screen compared to signed source; stricter all-LV preserved separately.","Per-case checkpoint format qualified with readback, failure retention and invalid-state rejection; cross-job persistence and complete annual orchestration remain to be implemented/qualified.","No new hardware, dispatch, topology or optimization."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B43_SHARED_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
    archive_out=out.parent/"B43_SHARED_QUALIFICATION.zip"
    check(not archive_out.exists(),"Archive exists")
    with zipfile.ZipFile(archive_out,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n in files+["receipt.json"]:z.write(out/n,n)
        for f in sorted(cp.iterdir()):z.write(f,"checkpoints/"+f.name)
        for n in ["manifest.json","qualified_annual_inputs.csv"]:z.write(out/"source_qualification"/n,"source_qualification/"+n)
    data=archive_out.read_bytes()
    with zipfile.ZipFile(archive_out) as z:check(z.testzip() is None,"Qualification archive CRC")
    encoded=base64.b64encode(data).decode("ascii");check(len(encoded)<=800000,"Trace cap")
    print("B43_SHARED_ARCHIVE_SHA "+sha(data)+" "+str(len(data)),flush=True)
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,c in enumerate(chunks):print(f"B43_SHARED_CHUNK {i+1}/{len(chunks)} {c}")
    print("B43_SHARED_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.b1.resolve(),x.archive.resolve(),x.out.resolve())
