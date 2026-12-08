"""Bounded teaching default-cell qualification; no annual research solve."""
from pathlib import Path
import tempfile, subprocess, sys, os, json, zipfile, io, hashlib
import publish_teaching_qualification as pub
ROOT=Path(__file__).resolve().parents[2]
def req(c,m):pub.require(c,m)
def main():
    pipeline=pub.gate()
    teaching=ROOT/"case1/teaching"
    with tempfile.TemporaryDirectory(prefix="seed-teaching-") as tmp:
        folder=Path(tmp)/"qualification"
        script=teaching/"qualify_notebooks.py"
        run=subprocess.run([sys.executable,str(script),"--output",str(folder)],
            cwd=ROOT,env={**os.environ,"MPLBACKEND":"Agg","PYTHONDONTWRITEBYTECODE":"1"},
            timeout=1800,check=False)
        path=folder/"qualification.json"
        req(path.is_file(),"Missing qualification receipt")
        raw=path.read_bytes()
        report=json.loads(raw)
        req(len(report["notebooks"])==10 and sum(report["notebooks"].values())==32,"Notebook scope")
        req(all(pub.sha((teaching/n).read_bytes())==d for n,d in report["notebook_sha256"].items()),"Notebook source hash")
        req(pub.sha((teaching/"lesson_data.py").read_bytes())==report["source_helper_sha256"],"Helper source hash")
        passes=sum(r.get("detail",{}).get("status")=="PASS" for r in report["runs"])
        cells=sum(c["status"]=="PASS" for r in report["runs"] for c in r.get("detail",{}).get("cells",[]))
        figures=sum(r.get("detail",{}).get("figure_count",0) for r in report["runs"])
        ok=run.returncode==0 and report["status"]=="PASS_DEFAULT_CELLS"
        if ok:req(passes==10 and cells==32 and len(report["time_fixtures"])==6,"Full execution qualification scope")
        evidence=io.BytesIO()
        members={}
        with zipfile.ZipFile(evidence,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(folder.rglob("*")):
                if not p.is_file():continue
                name=p.relative_to(folder).as_posix()
                req(p.suffix in (".json",".log",".png") and not p.is_symlink(),"Unexpected evidence member")
                b=p.read_bytes()
                req(len(b)<=4*1024*1024,"Oversized evidence member")
                z.writestr(name,b);members[name]={"sha256":pub.sha(b),"bytes":len(b)}
        req(sum(n.endswith(".png") for n in members)==figures,"Figure inventory")
        receipt={"status":"TEACHING_QUALIFICATION_PASS" if ok else "TEACHING_QUALIFICATION_FAILED",
            "source_commit":os.environ["CI_COMMIT_SHA"],"pipeline_id":pipeline,
            "notebooks_passed":passes,"notebooks_expected":10,"code_cells_passed":cells,"code_cells_expected":32,
            "figures":figures,"new_AC":0,"new_LP":0,
            "count_semantics":"new_AC/new_LP refer exclusively to annual scientific production; introductory local LP and AC witness exercises are included in notebook test scope",
            "annual_production_runs":0,"time_fixtures":report.get("time_fixtures",[]),
            "harness_exit_code":run.returncode,"evidence_members":members,
            "harness_sha256":pub.sha(script.read_bytes()),
            "qualification_sha256":pub.sha(raw),"evidence_zip_sha256":pub.sha(evidence.getvalue())}
        prefix="course_project/results/teaching_qual_pipeline_"+pipeline+"/"
        files={prefix+"qualification.json":raw,prefix+"teaching_evidence.zip":evidence.getvalue(),
               prefix+"receipt.json":pub.canonical(receipt)}
        files[prefix+"publication_manifest.json"]=pub.canonical({"schema":"teaching_qualification_v1",
            "pipeline_id":pipeline,"execution_commit":os.environ["CI_COMMIT_SHA"],"destination":pub.DESTINATION,
            "files":{k:{"sha256":pub.sha(v),"bytes":len(v)} for k,v in files.items()}})
        pub.publish_exact(prefix,files,pipeline)
        print("TEACHING_QUALIFICATION "+json.dumps({k:v for k,v in receipt.items() if k!="evidence_members"}),flush=True)
        return 0 if ok else 1
if __name__=="__main__":raise SystemExit(main())
