"""Shared B43 annual head-Q0 replay with versioned blocks and cross-job seed.
Uses the original signed 2025 schedules, geometry, and consolidated AC core.
The seed is a real first-week block, not a synthetic scientific result.
"""
import argparse,base64,io,json,sys,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_annual_q0_qualification_v1 as q
from case1.core import ac_point as ac
from fixed_hardware import load_existing_pypsa_model

ROOT=q.ROOT
STUDY=q.STUDY
DIR="case1/studies/SEEDExchange_StudyB_Integration_v1/"
QUAL_ZIP=DIR+"outputs/b43_shared_qualification_2026-11-30/B43_SHARED_QUALIFICATION.zip"
QUAL_SHA="939b4b405aa8b55b6ba0ab290be437393dfee41a394e767d879dfcdeeb993ce1"
BLOCK=168
check=q.check
sha=q.sha

def json_new(path,obj):
    q.write_new(path,(json.dumps(obj,indent=2,allow_nan=False)+"\n").encode())
def safe_output(path):
    path=path.resolve()
    check(path.is_relative_to(ROOT/"remote-research") and path!=ROOT/"remote-research","Unsafe output")
    return path

def prepare(b1,archive,out,case_id):
    p=q.planner
    p.digest_file(ROOT,p.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    reg=p.verify_registry(ROOT)
    for path,h in p.PINNED.items():p.digest_file(ROOT,path,h)
    check(sha(archive.read_bytes())==q.ARCHIVE_SHA,"Annual archive SHA")
    with p.read_zip(p.digest_file(ROOT,QUAL_ZIP,QUAL_SHA)) as z:
        qual=json.loads(z.read("receipt.json"))
        check(qual["status"]=="PASS_B43_SHARED_SAMPLE_AND_CHECKPOINT_QUALIFICATION_ONLY" and qual["signed_sample_regressions"]==512,"Qualification scope")
        for n,h in qual["output_sha256"].items():check(sha(z.read(n))==h,"Qualified member "+n)
        signed=pd.read_csv(io.BytesIO(z.read("signed_sample_replay.csv")))
    rec,d=q.sources();plan=q.plan_cases(d["plan.csv"],d["sampled_ac.csv"])
    check(len(plan)==24 and int(plan.hours.sum())==210240,"Plan")
    rows=plan[plan.case_year_id.eq(case_id)];check(len(rows)==1,"Case identity")
    r=next(rows.itertuples(index=False))
    check(r.house_count in (5,15) and r.placement=="head" and r.policy=="Q0","Historical N5 seed or signed N15 gate")
    q.qualify(ROOT,archive,out/"source_qualification")
    qr=json.loads((out/"source_qualification/manifest.json").read_text(encoding="utf-8"))
    check(qr["status"]=="QUALIFIED_B4_ANNUAL_INPUTS_NOT_AC_VALIDATED" and qr["archive_sha256"]==q.ARCHIVE_SHA and qr["trajectories"]==18 and qr["hours"]==157680,"Annual input qualification")
    q.verify(ROOT);q.read_archive()
    r1=p.read_json(ROOT,p.B1,p.PINNED[p.B1]);g=q.tables(b1,r1)
    raw=pd.read_csv(ROOT/(q.BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(ROOT/(q.BASE+"fixed_house_to_profile_map.csv"))
    members=r.members.split(";")
    profiles=pd.DataFrame({row.house:raw[row.profile_column] for row in m.itertuples()})[members]
    with zipfile.ZipFile(archive) as z:
        name=r.run_id+"_hourly.csv";rawbytes=z.read(name)
    trajectory_hash=rec["report"]["output_hashes"][name]
    check(sha(rawbytes)==trajectory_hash,"Trajectory hash")
    t=pd.read_csv(io.BytesIO(rawbytes))
    clock=pd.DatetimeIndex(pd.to_datetime(t.timestamp_lst)).as_unit("ns")
    check(clock.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and clock.equals(pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")),"Clock")
    check(np.allclose(profiles.sum(axis=1),t.demand_kw,atol=1e-8,rtol=0),"Demand")
    no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
    en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
    terr,_,_=q.make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
    net,meta=q.net_for(terr,no,"head");check(set(meta["loads"])==set(members),"Network cohort")
    signed=signed[signed.case_year_id.eq(case_id)].set_index("hour_index")
    check(len(signed)>0 and signed.index.is_unique and signed.converged.all(),"Qualified points")
    if r.house_count==15:check(len(signed)==29,"N15 signed sample coverage")
    original=d["sampled_ac.csv"]
    for k in q.KEY:original=original[original[k].eq(getattr(r,k))]
    check(set(original.hour_index)==set(signed.index),"Exact sample population")
    original=original.set_index("hour_index")
    config=dict(case_year_id=case_id,run_id=r.run_id,case_id=r.case_id,site_id=r.site_id,condition=r.condition,topology=r.topology,layout=r.layout,transformer_kva=float(r.transformer_kva),pf=float(r.pf),route_factor=float(r.route_factor),members=members,equipment_id=r.equipment_id,inverter_kva=float(r.inverter_kva),policy="B42_Q0",placement="head",trajectory_sha256=trajectory_hash,source_archive_sha256=q.ARCHIVE_SHA,qualification_sha256=QUAL_SHA,geometry_receipt_sha256=p.PINNED[p.B1],core_sha256=reg["core_sources"]["case1/core/ac_point.py"],workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),block_hours=BLOCK)
    annual_equipment=float(next(s for s in rec["report"]["dispatch_summary"] if s["run_id"]==r.run_id)["annual_equipment_usd"])
    tariff=float(load_existing_pypsa_model(ROOT).IMPORT_USD_KWH)
    return r,t,profiles,net,meta,signed,original,config,annual_equipment,tariff

def validate_block(frame,ids,t,signed,original):
    q.validate_rows(frame,ids)
    selected=t.iloc[ids]
    check(pd.to_datetime(frame.timestamp).tolist()==pd.to_datetime(selected.timestamp_lst).tolist(),"Persisted timestamps")
    for key,source in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
        check(np.allclose(frame[key],selected[source],atol=1e-10,rtol=0),"Persisted source "+key)
    n=0;delta=0.
    for row in frame.itertuples(index=False):
        if row.hour_index not in signed.index:continue
        s=signed.loc[row.hour_index];o=original.loc[row.hour_index]
        check(bool(row.converged) and bool(row.screen_pass)==bool(o.screen_pass) and bool(row.all_lv_pass)==bool(s.all_lv_pass),"Signed classification")
        for col in q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:
            val=abs(float(getattr(row,col))-float(s[col]));check(val<1e-7,"Qualified sample "+col);delta=max(delta,val)
        for col in q.MET:
            val=abs(float(getattr(row,col))-float(o[col]));check(val<1e-7,"Original sample "+col);delta=max(delta,val)
        n+=1
    return n,delta

def run(b1,archive,out,case_id,mode,seed=None):
    out=safe_output(out);check(not out.exists(),"Fresh output required")
    if mode=="full":check(case_id in {f"B43_Q0_{i:02d}" for i in range(17,25)},"N15 only; do not repeat completed N5/N10")
    else:check(case_id=="B43_Q0_06","Historical seed/finish scope only")
    if mode=="finish":check(seed is not None and safe_output(seed).is_dir() and seed.resolve()!=out,"Seed required")
    else:check(seed is None,"Seed unexpected")
    out.mkdir(parents=True)
    r,t,profiles,net,meta,signed,original,config,equip,tariff=prepare(b1,archive,out,case_id)
    cp=out/"checkpoints";cp.mkdir()
    json_new(out/"configuration.json",config)
    all_blocks=[list(range(start,min(start+BLOCK,8760))) for start in range(0,8760,BLOCK)]
    selected=all_blocks[:1] if mode=="seed" else all_blocks
    frames=[];ledger=[];solves=0;reused_rows=0;regressions=0;max_delta=0.
    if mode=="finish":
        prior=json.loads((seed/"receipt.json").read_text(encoding="utf-8"))
        check(prior["status"]=="B43_SEED_BLOCK_COMPLETE" and prior["config_sha256"]==q.identity(config) and prior["new_AC_solves"]==BLOCK and prior["annual_hours"]==0,"Seed receipt identity")
        check(json.loads((seed/"configuration.json").read_text(encoding="utf-8"))==config,"Seed config")
        check(sha((seed/"checkpoints/block_00000.csv").read_bytes())==prior["blocks"][0]["csv_sha256"],"Seed CSV provenance")
        check(sha((seed/"checkpoints/block_00000.json").read_bytes())==prior["blocks"][0]["sidecar_sha256"],"Seed sidecar provenance")
    for ids in selected:
        stem=f"block_{ids[0]:05d}";path=cp/(stem+".csv")
        if mode=="finish" and ids[0]==0:
            src=seed/"checkpoints"/path.name
            q.write_new(path,src.read_bytes());q.write_new(path.with_suffix(".json"),src.with_suffix(".json").read_bytes())
        def produce():
            nonlocal solves
            result=[]
            for i in ids:
                v=t.iloc[i];values=profiles.iloc[i];p=float(v.inverter_ac_kw)
                a=ac.legacy_b(ac.solve_point(net,meta,values,r.pf,p,0.,exact_cohort=True),ac.B42,0.)
                solves+=1
                result.append(dict(hour_index=i,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return result
        def forbidden():raise AssertionError("Seed must not be solved again")
        expected_reuse=(mode=="finish" and ids[0]==0)
        frame,reused=q.checkpoint(path,ids,config,forbidden if expected_reuse else produce)
        check(reused==expected_reuse,"Unexpected reuse")
        n,delta=validate_block(frame,ids,t,signed,original);regressions+=n;max_delta=max(max_delta,delta)
        reused_rows+=len(frame) if reused else 0
        ledger.append(dict(first=ids[0],last=ids[-1],rows=len(frame),csv_sha256=sha(path.read_bytes()),sidecar_sha256=sha(path.with_suffix(".json").read_bytes()),reused=reused,signed_regressions=n))
        frames.append(frame)
        print(f"B43_ANNUAL_PROGRESS {case_id} {ids[-1]+1}/8760 hours; solved {solves}; reused {reused_rows}",flush=True)
    frame=pd.concat(frames,ignore_index=True);check(frame.hour_index.tolist()==list(range(len(frame))),"Chronology")
    report=dict(status="B43_SEED_BLOCK_COMPLETE" if mode=="seed" else "B43_SINGLE_CASE_ANNUAL_COMPLETE",config=config,config_sha256=q.identity(config),mode=mode,case_year_id=case_id,annual_hours=0 if mode=="seed" else len(frame),processed_hours=len(frame),new_AC_solves=solves,reused_AC_rows=reused_rows,new_LP_solves=0,signed_sample_regressions=regressions,max_signed_delta=max_delta,absolute_tolerance=1e-7,blocks=ledger)
    if mode in ("finish","full"):
        expected_solves=8592 if mode=="finish" else 8760
        expected_reuse=168 if mode=="finish" else 0
        check(len(frame)==8760 and len(ledger)==53 and solves==expected_solves and reused_rows==expected_reuse and regressions==len(signed),"Annual coverage")
        summary=q.summary(frame,t,equip,tariff)
        # Separate signed energy schedule accounting from AC network results.
        summary.update(case_year_id=case_id,run_id=r.run_id,topology=r.topology,condition=r.condition,transformer_kva=float(r.transformer_kva),pf=float(r.pf),route_factor=float(r.route_factor),demand_kwh=float(t.demand_kw.sum()),available_pv_dc_kwh=float(t.pv_dc_available_kw.sum()),battery_charge_dc_kwh=float(t.battery_charge_dc_kw.sum()),self_sufficiency_pct=float(100*(t.demand_kw.sum()-t.grid_import_kw.sum())/t.demand_kw.sum()))
        report["summary"]=summary
        report["annual_execution_qualified_for_case"]=True
        q.write_new(out/"annual_hourly.csv",frame.to_csv(index=False).encode("utf-8"))
        json_new(out/"annual_summary.json",summary)
        report["output_sha256"]={n:sha((out/n).read_bytes()) for n in ("annual_hourly.csv","annual_summary.json","configuration.json")}
    json_new(out/"receipt.json",report)
    compact={k:v for k,v in report.items() if k!="blocks"}
    print("B43_ANNUAL_RECEIPT "+json.dumps(compact,separators=(",",":"),allow_nan=False),flush=True)
    if mode in ("finish","full"):
        zpath=out.parent/("B43_"+case_id+"_ANNUAL.zip");check(not zpath.exists(),"Archive exists")
        with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for n in ["annual_hourly.csv","annual_summary.json","configuration.json","receipt.json"]:z.write(out/n,n)
            for n in ["manifest.json","qualified_annual_inputs.csv"]:z.write(out/"source_qualification"/n,"source_qualification/"+n)
        data=zpath.read_bytes()
        with zipfile.ZipFile(zpath) as z:check(z.testzip() is None,"Annual archive CRC")
        enc=base64.b64encode(data).decode("ascii");check(len(enc)<=2200000,"Trace transport cap; artifact retained")
        print("B43_ANNUAL_ARCHIVE_SHA "+sha(data)+" "+str(len(data)),flush=True)
        chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
        for i,c in enumerate(chunks):print(f"B43_ANNUAL_CHUNK {i+1}/{len(chunks)} {c}")
        print("B43_ANNUAL_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--case",required=True);a.add_argument("--mode",choices=["seed","finish","full"],required=True);a.add_argument("--seed",type=Path);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve(),x.case,x.mode,x.seed.resolve() if x.seed else None)
