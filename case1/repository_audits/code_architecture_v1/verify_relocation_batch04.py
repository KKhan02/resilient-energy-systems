"""Qualify batch04: three transfer ZIP moves with append-only documentation."""
import argparse,hashlib,io,json,subprocess,tempfile,zipfile
from pathlib import Path
BASE="d56383412afa3c414bdfb153707cfe21a89555f1"
CANDIDATE="9f4925eda4b35e4f961f9120667ff758303b409c"
FROZEN="bdf020489d8205c35f5351feea60d91ecc8d1c8a"
DIR="case1/research_archive/root_transfer_packages/"
AUDIT="case1/repository_audits/consolidation_2026-11-29/BATCH02_PROMOTION_RECEIPT.json"
SCREEN="case1/repository_audits/code_architecture_v1/verify_relocation_batch02.py"
TEXT=["*.py","*.md","*.json","*.yaml","*.yml","*.cmd","*.bat","*.ps1","*.sh","*.toml","*.ini","*.cfg","*.txt","*.ipynb","*.html","*.xml","*.csv",".gitignore",".gitlab-ci.yml"]
def check(ok,msg):
    if not ok:raise ValueError(msg)
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=120)
def tree(repo,ref):
    d={}
    for item in git(repo,"ls-tree","-r","-z",ref).split(b"\0"):
        if not item:continue
        meta,path=item.split(b"\t",1);d[path.decode("utf-8")]=tuple(meta.decode().split())
    return d
def sha(x):return hashlib.sha256(x).hexdigest()
def blob(repo,ref,path):return git(repo,"show",ref+":"+path)
def run(repo,out):
    check(not out.exists(),"Output exists")
    check(git(repo,"rev-parse",CANDIDATE+"^").decode().strip()==BASE,"Candidate parent")
    before,after,frozen=[tree(repo,r) for r in (BASE,CANDIDATE,FROZEN)]
    rec=json.loads(blob(repo,BASE,AUDIT))
    check(rec["report"]["status"]=="PASS" and rec["promotion"]["pass"],"Previous gate")
    prior={r["old"]:r for r in rec["report"]["transfer_preflight"]}
    m=json.loads(blob(repo,CANDIDATE,DIR+"BATCH04_MANIFEST.json"))
    check(m["baseline"]==BASE and m["frozen_source"]==FROZEN and len(m["files"])==3,"Manifest")
    check(len({f["old"] for f in m["files"]})==3,"Unique files")
    expected=before.copy();moved=[];allowed={};updated=[]
    for f in m["files"]:
        old,new=f["old"],f["new"];r=prior[old]
        check(new==DIR+old and r["proposed_target"]==new and new not in before,"Destination")
        check(r["source_config_refs"]==0 and f["reference_review"]==r["references"],"Prior refs")
        check(before[old]==frozen[old]==after[new] and before[old][2]==f["oid"]==r["oid"] and old not in after,"Blob identity")
        raw=blob(repo,BASE,old)
        check(raw==blob(repo,CANDIDATE,new) and sha(raw)==f["sha256"]==r["sha256"] and len(raw)==f["bytes"],"Byte identity")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None and len(z.infolist())==f["zip_entries"]==r["zip_entries"],"ZIP integrity")
        allowed[old]={x["path"] for x in r["references"]}|{AUDIT,SCREEN}
        moved.append(dict(old=old,new=new,oid=f["oid"],sha256=sha(raw),bytes=len(raw),zip_entries=f["zip_entries"]))
        expected[new]=expected.pop(old)
    check(len(m["documentation_additions"])==5,"Documentation coverage")
    for d in m["documentation_additions"]:
        path=d["path"];raw=blob(repo,BASE,path);new=blob(repo,CANDIDATE,path);append=d["append"].encode("utf-8")
        check(before[path][2]==d["old_blob"],"Original doc")
        check(new==raw+append,"Not an exact append "+path)
        check("root_transfer_packages" in d["append"] or path==DIR+"README.md","Archive link")
        updated.append(dict(path=path,original_sha256=sha(raw),updated_sha256=sha(new),appended_bytes=len(append)))
        expected[path]=after[path]
    mp=DIR+"BATCH04_MANIFEST.json";check(mp not in before and mp in after,"New manifest");expected[mp]=after[mp]
    check(expected==after,"Unexpected tree changes")
    print("BATCH04_STAGE exact tracked text reference screen",flush=True)
    with tempfile.TemporaryDirectory() as td:
        pf=Path(td)/"patterns.txt";pf.write_text("\n".join(sorted(allowed))+"\n",encoding="utf-8")
        r=subprocess.run(["git","-C",str(repo),"grep","--threads=2","-F","-i","-l","-z","-a","-f",str(pf),BASE,"--",*TEXT],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
        check(r.returncode in (0,1),"Git grep error "+r.stderr.decode(errors="replace")[:400])
    refs={n:[] for n in allowed}
    for item in r.stdout.split(b"\0"):
        if not item:continue
        prefix,path=item.decode("utf-8").split(":",1);check(prefix==BASE and path in before,"Grep identity")
        txt=blob(repo,BASE,path).decode("utf-8",errors="replace").casefold()
        for name in allowed:
            if name.casefold() in txt:
                check(path in allowed[name],"New reference "+name+" "+path)
                refs[name].append(path)
    for name in refs:
        check(set(refs[name])==allowed[name],"Reference coverage "+name)
    report=dict(status="PASS",baseline=BASE,candidate=CANDIDATE,frozen=FROZEN,moved_files=moved,updated_documents=updated,added_documents=[mp],unchanged_other_paths=len(before)-3-5,baseline_paths=len(before),candidate_paths=len(after),reference_hits=refs,
        limitations=["Exact recognized tracked text only, not constructed paths or binary/ZIP content.",
                     "Historical commands and evidence references preserved; append-only current links verified.",
                     "Original root paths available at pinned baseline; no scientific callsites changed."])
    out.mkdir(parents=True)
    (out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("BATCH04_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
