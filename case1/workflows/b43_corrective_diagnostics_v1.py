"""Read-only B43 corrective AC diagnostics. No annual rerun or LP."""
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
    check(r.house_count in (10,15) and r.placement=="head" and r.policy=="Q0","N10/N15 diagnostic gate")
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


def annual(case_id, table):
    row=table.loc[case_id]
    path=ROOT/DIR/"outputs/b43_annual_2026-11-30"/(case_id+"_ANNUAL.zip")
    check(sha(path.read_bytes())==row.archive,"Annual ZIP hash")
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"Annual CRC")
        receipt=json.loads(z.read("receipt.json"))
        for n,h in receipt["output_sha256"].items():
            check(sha(z.read(n))==h,"Annual member "+n)
        config=json.loads(z.read("configuration.json"))
        f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
    check(config==receipt["config"] and config["case_year_id"]==case_id and config["trajectory_sha256"]==row.trajectory,"Archive identity")
    check(len(f)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all(),"Annual chronology/convergence")
    check(pd.DatetimeIndex(pd.to_datetime(f.timestamp)).as_unit("ns").equals(pd.date_range("2025-01-01",periods=8760,freq="h").as_unit("ns")),"Annual clock")
    check(int((~f.all_lv_pass).sum())==int(row.failed_hours),"Annual failure count")
    return config,f

def compare_baseline(a,b):
    for k in ("converged","screen_pass","all_lv_pass"):
        check(bool(a[k])==bool(b[k]),"Baseline classification "+k)
    for k in q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:
        check(abs(float(a[k])-float(b[k]))<1e-7,"Baseline metric "+k)

def run(b1,archive,out):
    out=safe_output(out);out.mkdir(parents=True,exist_ok=False)
    table=pd.read_csv(ROOT/DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    check(len(table)==24 and table.index.is_unique,"Signed annual matrix")
    rec,d=q.sources();plan=q.plan_cases(d["plan.csv"],d["sampled_ac.csv"]).set_index("case_year_id")
    rows=[];overlays=[];probes=[];solves=0
    for target in (13,14,15,16,21,22,23,24):
        cid=f"B43_Q0_{target:02d}"; donor=f"B43_Q0_{target-4:02d}"
        work=out/cid;work.mkdir()
        r,t,profiles,net,meta,signed,original,config,equip,tariff=prepare(b1,archive,work,cid)
        oldconfig,old=annual(cid,table); donorconfig,donorframe=annual(donor,table)
        for key in ("run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
            check(config[key]==oldconfig[key],"Target identity "+key)
        for key in ("case_id","site_id","condition","topology","layout","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
            # Case ID may be rating-specific; only matched geometry inputs and site are needed.
            if key=="case_id":continue
            check(config[key]==donorconfig[key],"Donor identity "+key)
        check(oldconfig["transformer_kva"]==5 and donorconfig["transformer_kva"]==10,"Rating direction")
        with zipfile.ZipFile(archive) as z:
            name=donorconfig["run_id"]+"_hourly.csv";raw=z.read(name)
        check(sha(raw)==donorconfig["trajectory_sha256"]==rec["report"]["output_hashes"][name],"Donor signed trajectory")
        other=pd.read_csv(io.BytesIO(raw))
        for f,source in ((old,t),(donorframe,other)):
            check(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(source.timestamp_lst).tolist(),"Clock matching")
            for key,src in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("pv_dc_available_kw","pv_dc_available_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh")):
                check(np.allclose(f[key],source[src],atol=1e-10,rtol=0),"Archived input "+key)
        for key in ("demand_kw","pv_dc_available_kw","battery_charge_dc_kw","curtailed_pv_dc_kw"):
            check(np.allclose(t[key],other[key],atol=1e-9,rtol=0),"Matched "+key)
        ids=np.flatnonzero(np.abs(t.inverter_ac_kw-other.inverter_ac_kw)>1e-9).tolist()
        check(len(ids)==(2 if target<20 else 24),"Signed changed-hour count")
        def point(i,p):
            nonlocal solves
            check(0<=p<=min(float(r.inverter_kva),float(t.iloc[i].demand_kw))+1e-8,"P bound")
            solves+=1
            return ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],r.pf,p,0.,exact_cohort=True),ac.B42,0.)
        overlay=old.copy()
        for i in ids:
            a=point(i,float(t.iloc[i].inverter_ac_kw));compare_baseline(a,old.iloc[i])
            b=point(i,float(other.iloc[i].inverter_ac_kw))
            rows.append(dict(case_year_id=cid,donor=donor,hour_index=i,timestamp=t.iloc[i].timestamp_lst,original_p_kw=float(t.iloc[i].inverter_ac_kw),counterfactual_p_kw=float(other.iloc[i].inverter_ac_kw),**b))
            for k in q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:
                overlay.loc[i,k]=b.get(k,np.nan)
            overlay.loc[i,"converged"]=b["converged"];overlay.loc[i,"all_lv_pass"]=b["all_lv_pass"]
        overlays.append(dict(case_year_id=cid,donor=donor,changed_hours=len(ids),original_failed_hours=int((~old.all_lv_pass).sum()),overlay_failed_hours=int((~overlay.all_lv_pass).sum()),overlay_nonconvergent_hours=int((~overlay.converged).sum()),original_min_voltage_pu=float(old.min_lv_voltage_pu.min()),overlay_min_voltage_pu=float(overlay.min_lv_voltage_pu.min()),original_peak_trafo_pct=float(old.trafo_loading_pct.max()),overlay_peak_trafo_pct=float(overlay.trafo_loading_pct.max()),overlay_loss_kwh=float(overlay.loss_kw.sum()) if overlay.converged.all() else None))
        if target in (14,24):
            i={14:6860,24:7940}[target];v=t.iloc[i];base=float(v.inverter_ac_kw);upper=min(float(r.inverter_kva),float(v.demand_kw))
            check(not bool(old.iloc[i].all_lv_pass),"Expected original violation")
            a=point(i,base);compare_baseline(a,old.iloc[i])
            for power in sorted(set([base,*np.linspace(0,upper,21).tolist()])):
                b=point(i,float(power));probes.append(dict(case_year_id=cid,hour_index=i,timestamp=v.timestamp_lst,original_p_kw=base,test_p_kw=float(power),gross_kw=float(v.demand_kw),pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**b))
        print("B43_CORRECTION_PROGRESS "+cid,flush=True)
    check(len(rows)==104 and len(overlays)==8 and solves<=254,"Bounded solve count")
    for name,data in (("changed_points.csv",rows),("common_dispatch_overlay.csv",overlays),("p_probes.csv",probes)):
        q.write_new(out/name,pd.DataFrame(data).to_csv(index=False).encode())
    report=dict(status="B43_DIAGNOSTIC_ONLY",counterfactual_points=len(rows),baseline_replays=106,new_AC_solves=solves,new_LP_solves=0,overlays=overlays,probe_points=len(probes),probe_pass_counts={c:sum(bool(x["all_lv_pass"]) for x in probes if x["case_year_id"]==c) for c in ("B43_Q0_14","B43_Q0_24")},output_sha256={f.name:sha(f.read_bytes()) for f in out.glob("*.csv")},interpretation="Counterfactual AC overlays and sampled instantaneous P feasibility only; no chronological dispatch or SOC feasibility claim.")
    json_new(out/"receipt.json",report)
    zpath=out.parent/"B43_CORRECTIVE_DIAGNOSTICS.zip"
    check(not zpath.exists(),"Fresh archive")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.glob("*.csv")):z.write(f,f.name)
        z.write(out/"receipt.json","receipt.json")
    data=zpath.read_bytes();enc=base64.b64encode(data).decode()
    check(len(enc)<=2200000,"Trace transport cap")
    print("B43_CORRECTION_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B43_CORRECTION_ARCHIVE_SHA "+sha(data)+" "+str(len(data)),flush=True)
    chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    for i,c in enumerate(chunks):print(f"B43_CORRECTION_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve())
