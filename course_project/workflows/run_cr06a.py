"""CR06A bounded archive audit and deterministic fixtures. No AC/LP."""
from pathlib import Path
import os,sys,subprocess
import pandas as pd
from diagnose_cr05c2a import checked,sha,j,req,CLOCK
from audit_cr06a import audit_extension
from outage_cr06 import selftest
import publish_cr06a as pub
ROOT=Path(__file__).resolve().parents[2];COURSE=ROOT/"course_project";SNAP=COURSE/"source_snapshot/v1"
def main():
    pipeline=pub.gate();prefix="course_project/results/cr06a_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr06a_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    (out/"fixture.json").write_bytes(pub.canonical(selftest()))
    base=COURSE/"results/cr05b_pipeline_3171775693";screen=COURSE/"results/cr05c1_pipeline_3171856417";diag=COURSE/"results/cr05c2a_pipeline_3174072671"
    br=checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    sr=checked(screen,"3e0a0334701e4865a5bba11e81d032d4f13de867f3a97ea74a38b20c87e535d2","7f4a9f39a8f9eb778c2ee680a07e4f49fc6f51b1207175de3f5d4d6af0f65bd9")
    dr=checked(diag,"0ef6f660804e1d4310409a325d2ba436e43ba1d5f8e315bac16b6a06b75e8f61","921c424475e4401b1c1d2b521b4ba8cec8b8673d9e54234f5cb04aec4c2409d3")
    req(dr["sample_rows_audited"]==14136 and dr["failed_policy_rows"]==3918 and dr["source_sample_receipt_sha256"]==sha(screen/"receipt.json"),"Diagnosis gate")
    for path,digest in br["source_pins"].items():
        raw=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(raw)==digest,"Git source "+path)
        local=(COURSE/path).read_bytes()
        req(local==raw or (path.startswith(("config/","workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+path)
    ext=j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json");orig=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")
    records=orig["copies"]+ext["added_import_dependencies"];req(len(records)==41,"Source count")
    for x in records:req(sha(SNAP/x["source"])==x["sha256"],"Snapshot "+x["source"])
    plan=j(COURSE/"config/CR04E2_PLAN.json");cfg=j(COURSE/"config/course.json")
    b0dir=COURSE/"results/cr04d_pipeline_3168216553";checked(b0dir,plan["source_receipts"]["cr04d"])
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(vdir/"outputs/run_01/input_manifest_v6_2.json");groups=hist["groups"]
    req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"House mapping/clock")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(CLOCK),"PV clock")
    territories={x["id"]:x for x in cfg["territories"]}
    stats=audit_extension(out,profiles,mapping,groups,pv,plan,territories,screen)
    names=("extension_readback.csv","fixture.json")
    rec=dict(status="CR06A_ARCHIVE_AND_FIXTURES_PASS",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],source_extension_receipt_sha256=sha(COURSE/"results/cr05c2c_pipeline_3174510140/receipt.json"),annual_outage_events=0,**stats,output_sha256={n:sha(out/n) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr06a_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR06A_PASS",rec,flush=True)
if __name__=="__main__":main()
