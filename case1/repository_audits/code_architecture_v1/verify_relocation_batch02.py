"""Qualify isolated evidence relocation; screen nine transfer ZIPs before moving.

No model imports, no simulation, no automatic relocation or deletion.
"""
import argparse,csv,hashlib,io,json,subprocess,tempfile,zipfile
from pathlib import Path
BASE="c4c0feecac06f6d132139eb2980f600713e2f060"
CANDIDATE="455d6211460bd3483df8ff958e99e98890630c97"
FROZEN="bdf020489d8205c35f5351feea60d91ecc8d1c8a"
OLD="SEEDExchange_WP1_94022_AC_feedback_result_audit_2026-11-04.md"
DIR="case1/research_archive/root_upload_notes/"
REVIEW="case1/repository_audits/consolidation_2026-11-29/RELOCATION_REVIEW.zip"
REVIEW_SHA="69dfe9ed5c55d1821074aff0b2ee7758d488a572002058f6ce689f21e242be8c"
ZIPS=(
"SEEDExchange_StudyA_106039_SOC_Shift_Trial_v1.zip",
"SEEDExchange_StudyA_ACAware_106039_Validated_2026-11-16.zip",
"SEEDExchange_StudyA_AnnualFinalAudit_v2.zip",
"SEEDExchange_StudyA_FinalIndependentReview_2026-11-16.zip",
"SEEDExchange_StudyA_PVBESS_AnnualPortfolio_v1.zip",
"SEEDExchange_StudyA_Stage12_13_Figure_Package_v1.zip",
"StudyA_A0_106039_Sequenced_Trial_v1.zip",
"StudyA_A1_106039_Frontier_AC_stress_v1.zip",
"nine_house_results.zip",
)
TEXT=["*.py","*.md","*.json","*.yaml","*.yml","*.cmd","*.bat","*.ps1","*.sh","*.toml","*.ini","*.cfg","*.txt","*.ipynb","*.html","*.xml","*.csv",".gitignore",".gitlab-ci.yml"]
CODE={".py",".yaml",".yml",".cmd",".bat",".ps1",".sh",".toml",".ini",".cfg",".ipynb"}
def check(ok,msg):
    if not ok:raise ValueError(msg)
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=120)
def tree(repo,ref):
    d={}
    for item in git(repo,"ls-tree","-r","-z",ref).split(b"\0"):
        if not item:continue
        meta,path=item.split(b"\t",1)
        d[path.decode("utf-8")]=tuple(meta.decode().split())
    return d
def sha(x):return hashlib.sha256(x).hexdigest()
def blob(repo,ref,path):return git(repo,"show",ref+":"+path)
def run(repo,out):
    check(not out.exists(),"Output exists")
    check(git(repo,"rev-parse",CANDIDATE+"^").decode().strip()==BASE,"Candidate parent")
    before,after,frozen=[tree(repo,r) for r in (BASE,CANDIDATE,FROZEN)]
    review=blob(repo,BASE,REVIEW)
    check(sha(review)==REVIEW_SHA,"Review ZIP hash")
    with zipfile.ZipFile(io.BytesIO(review)) as z:
        check(z.testzip() is None,"Review CRC")
        manifest=json.loads(z.read("manifest.json"))
        for n,h in manifest.items():check(sha(z.read(n))==h,"Review member hash")
        rows={r["root"]:r for r in csv.DictReader(io.StringIO(z.read("root_relocation_candidates.csv").decode()))}
    new=DIR+OLD;mp=DIR+"BATCH02_MANIFEST.json"
    migration=json.loads(blob(repo,CANDIDATE,mp))
    f=migration["files"][0]
    check(migration["baseline"]==BASE and migration["frozen_source"]==FROZEN and len(migration["files"])==1,"Migration identity")
    check(f["old"]==OLD and f["new"]==new,"Manifest paths")
    check(before[OLD]==frozen[OLD]==(f["mode"],"blob",f["oid"])==after[new] and OLD not in after,"Moved blob")
    check(new not in before and mp not in before,"Destination collision")
    expected=before.copy();expected[new]=expected.pop(OLD);expected[mp]=after[mp]
    check(expected==after,"Unexpected changes")
    original=blob(repo,BASE,OLD);check(original==blob(repo,CANDIDATE,new),"Moved bytes")
    names=[OLD,*ZIPS]
    for name in names:
        check(before[name]==frozen[name],"Original blob changed "+name)
        check(rows[name]["external_source_config_referrers"]=="0","Frozen source refs "+name)
    print("BATCH02_STAGE current exact-reference screen",flush=True)
    with tempfile.TemporaryDirectory() as td:
        pf=Path(td)/"patterns.txt";pf.write_text("\n".join(names)+"\n",encoding="utf-8")
        r=subprocess.run(["git","-C",str(repo),"grep","--threads=2","-F","-i","-l","-z","-a","-f",str(pf),BASE,"--",*TEXT],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
        check(r.returncode in (0,1),"Git grep error "+r.stderr.decode(errors="replace")[:400])
    refs={n:[] for n in names}
    for item in r.stdout.split(b"\0"):
        if not item:continue
        prefix,path=item.decode("utf-8").split(":",1);check(prefix==BASE and path in before,"Grep identity")
        text=blob(repo,BASE,path).decode("utf-8",errors="replace").casefold()
        for name in names:
            if path==name:continue
            if name.casefold() in text:
                refs[name].append(dict(path=path,source_or_config=Path(path).suffix.lower() in CODE or path in (".gitignore",".gitlab-ci.yml"),
                    occurrences=text.count(name.casefold())))
    check(not refs[OLD],"Moved audit has incoming references "+repr(refs[OLD]))
    transfer=[]
    for name in ZIPS:
        target="case1/research_archive/root_transfer_packages/"+name
        check(target not in before,"Destination collision "+name)
        # Review original ZIP without extracting or running any content.
        raw=blob(repo,BASE,name)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None,"Transfer ZIP CRC "+name)
            entries=len(z.infolist())
        hits=refs[name]
        transfer.append(dict(old=name,proposed_target=target,oid=before[name][2],sha256=sha(raw),bytes=len(raw),zip_entries=entries,
            references=hits,source_config_refs=sum(x["source_or_config"] for x in hits),
            decision="HOLD_REFERENCE_REVIEW" if hits else "CANDIDATE_NO_EXACT_REFERENCE"))
        print("BATCH02_TRANSFER_REVIEW "+name+" "+str(len(hits)),flush=True)
    result=dict(status="PASS",baseline=BASE,candidate=CANDIDATE,frozen=FROZEN,
        moved_file=dict(old=OLD,new=new,oid=f["oid"],sha256=sha(original),bytes=len(original)),
        unchanged_other_paths=len(before)-1,baseline_paths=len(before),candidate_paths=len(after),
        external_reference_hits=refs[OLD],transfer_preflight=transfer,
        limitations=["Recognized tracked text, exact case-insensitive filenames only; dynamic references and embedded archive/binary content not resolved.",
                     "Transfer ZIPs are inspected but not moved. Review all historical references and link context before approval.",
                     "The relocated audit retains exact bytes. Original relative-link context remains pinned to the original commit."])
    out.mkdir(parents=True)
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("BATCH02_RECEIPT "+json.dumps(result,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root.resolve(),x.out.resolve())
