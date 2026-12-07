"""CR00 source-only preflight. Never launches a solver or alters original paths."""
import argparse, csv, hashlib, json, subprocess
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def check(repo,out):
    course=repo/"course_project"
    manifest=json.loads((course/"SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    cfg=json.loads((course/"config/course.json").read_text(encoding="utf-8"))
    ref=manifest["source_commit"]
    if out.exists(): raise FileExistsError(out)
    if not out.resolve().is_relative_to((course/"results").resolve()):
        raise ValueError("Output must be a fresh course_project/results directory")
    if git(repo,"rev-parse",ref).decode().strip()!=ref: raise ValueError("Source commit mismatch")
    for e in manifest["committed_exact_copies"]:
        orig=git(repo,"show",ref+":"+e["source"])
        current=(repo/e["destination"]).read_bytes()
        if sha(orig)!=e["sha256"] or current!=orig or len(orig)!=e["bytes"]:
            raise ValueError("Committed source copy mismatch: "+e["source"])
    with (course/"data/paired_house_transformer_assignments.csv").open(newline="",encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    populations={}
    for s,src in (("A0","A0_original"),("A1","A1_nearest_point")):
        selected=[r for r in rows if r["scenario"]==src and r["house"]!=cfg["excluded_support_house"]]
        ids={r["house"] for r in selected}
        if len(selected)!=34 or len(ids)!=34: raise ValueError("Population count")
        for t in cfg["territories"]:
            if sum(r["transformer"]==t["id"] for r in selected)!=t[s]: raise ValueError("Cohort mismatch")
        populations[s]=ids
    if populations["A0"]!=populations["A1"]: raise ValueError("Population mismatch")
    if sum(t["panels"] for t in cfg["territories"])!=55 or sum(t["inverter_operating_kva"] for t in cfg["territories"])!=23: raise ValueError("Capacity mismatch")
    out.mkdir(parents=True)
    records=[]
    for src in manifest["materialize_preserving_repo_relative_paths"]:
        b=git(repo,"show",ref+":"+src)
        blob=git(repo,"rev-parse",ref+":"+src).decode().strip()
        dest=out/"workspace"/src
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b)
        if dest.read_bytes()!=b: raise ValueError("Copy readback mismatch")
        records.append({"source":src,"blob":blob,"sha256":sha(b),"bytes":len(b)})
    result={"status":"SOURCE_COPY_PASS_NOT_NUMERICAL_QUALIFICATION","source_commit":ref,"copies":records,"committed_copies":len(manifest["committed_exact_copies"]),"households":34,"pv_kwp":23.925,"new_lp":0,"new_ac":0}
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="copies"}))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo-root",type=Path,default=Path("."))
    p.add_argument("--outdir",type=Path,required=True)
    a=p.parse_args()
    check(a.repo_root.resolve(),a.outdir.resolve())
