"""Read-only current-tree dependency triage. No study imports, moves or solves."""
import argparse, ast, base64, csv, hashlib, json, re, subprocess, tempfile, zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from audit_code import analyze, write_csv, dotted
from audit_repository import inventory
from qualify_and_plan import classification, TEXT_EXT, CAP

def check(ok,msg):
    if not ok: raise ValueError(msg)

def role(path,curated,tree,imports,calls):
    if path in curated:return "CURATED_"+curated[path]
    name=PurePosixPath(path).name.lower()
    parts=PurePosixPath(path).parts
    if "tests" in parts or name.startswith("test_"):return "TEST_CANDIDATE"
    if re.search(r"(^|_)(plot|figure|figures|visualize|report|synthesis|summarize)(_|\\.|$)",name):return "REPORTING_CANDIDATE"
    if re.search(r"(^|_)(repair|recover|recovery|hotfix|longpath)(_|\\.|$)",name):return "RECOVERY_CANDIDATE"
    if re.search(r"(^|_)(audit|verify|qualify|validate|validation|check|preflight)(_|\\.|$)",name):return "VALIDATION_CANDIDATE"
    if any(c["call"].endswith((".runpp",".create_model",".solve_model",".add_constraints",".create_empty_network")) or c["call"] in ("solve_fixed","build_net","measure") for c in calls):return "NUMERICAL_OR_NETWORK_CANDIDATE"
    if re.search(r"(^|_)(build|prepare|generate|select|map|inputs)(_|\\.|$)",name):return "INPUT_OR_SCENARIO_CANDIDATE"
    main=any(isinstance(n,ast.If) and "__name__" in ast.unparse(n.test) and "__main__" in ast.unparse(n.test) for n in tree.body)
    return "EXPERIMENT_ENTRY_CANDIDATE" if main else "SUPPORT_MODULE_CANDIDATE"

def read_blob(repo,oid):
    return subprocess.check_output(["git","-C",str(repo),"cat-file","blob",oid],timeout=45)

def run(repo,ref,out):
    repo=repo.resolve()
    check(not out.exists(),"Output exists")
    sha,tree=inventory(repo,ref)
    check(sha==ref,"Use exact full source SHA")
    bypath={r["path"]:r for r in tree}
    check(len(bypath)==len(tree),"Duplicate tree path")
    _,files,imports,funcs,calls,duplicates=analyze(repo,sha,"all")
    check(all(f["status"]=="OK" for f in files),"AST parse errors")
    reg=json.loads(read_blob(repo,bypath["case1/workflows/production_entrypoints_v1.json"]["oid"]))
    curated={r["path"]:r["role"] for r in reg["entries"]}
    check(len(curated)==9,"Registry coverage")
    imp_by=defaultdict(list);call_by=defaultdict(list);reverse=defaultdict(set)
    for x in imports:
        imp_by[x["path"]].append(x)
        for c in x["candidates"].split(";"):
            if c and c!=x["path"]:reverse[c].add(x["path"])
    for x in calls:call_by[x["path"]].append(x)
    rows=[]
    for f in files:
        p=f["path"]
        if not p.startswith("case1/studies/"):continue
        t=ast.parse(read_blob(repo,bypath[p]["oid"]))
        main=any(isinstance(n,ast.If) and "__name__" in ast.unparse(n.test) and "__main__" in ast.unparse(n.test) for n in t.body)
        dynamic=sorted({dotted(n.func) for n in ast.walk(t) if isinstance(n,ast.Call) and (dotted(n.func).endswith((".import_module",".spec_from_file_location",".path.insert",".path.append",".run_path",".glob",".rglob")) or dotted(n.func) in ("__import__","exec","eval"))})
        rows.append(dict(path=p,sha256=f["sha256"],role=role(p,curated,t,imp_by[p],call_by[p]),main_guard=main,model_call_sites=len(call_by[p]),candidate_import_referrers=len(reverse[p]),ambiguous_imports=sum(x["resolution"]=="AMBIGUOUS" for x in imp_by[p]),unresolved_or_external_imports=sum(x["resolution"]=="EXTERNAL_OR_UNRESOLVED" for x in imp_by[p]),dynamic_markers=";".join(dynamic),decision="KEEP_CURATED" if p in curated else "HOLD_REVIEW_NO_REWRITE"))
    check(len(rows)==264 and sum(r["decision"]=="KEEP_CURATED" for r in rows)==9,"Study script coverage changed")
    roots=defaultdict(list)
    for x in tree:roots[x["path"].split("/")[0]].append(x)
    subjects=sorted(k for k in roots if k!="case1")
    check(len(set(k.casefold() for k in subjects))==len(subjects),"Case collision")
    eligible=[r for r in tree if (r["extension"] in TEXT_EXT or r["path"] in (".gitignore",".gitlab-ci.yml")) and r["bytes"]<=CAP]
    skipped=[dict(path=r["path"],bytes=r["bytes"],reason="SIZE_CAP") for r in tree if r["extension"] in TEXT_EXT and r["bytes"]>CAP]
    matches=set()
    with tempfile.TemporaryDirectory() as td:
        patterns=Path(td)/"patterns.txt";patterns.write_text("\n".join(subjects)+"\n",encoding="utf-8")
        batches=[];batch=[];chars=0
        for r in eligible:
            spec=":(literal)"+r["path"]
            if batch and (len(batch)>=40 or chars+len(spec)>12000):batches.append(batch);batch=[];chars=0
            batch.append(spec);chars+=len(spec)+3
        if batch:batches.append(batch)
        for i,batch in enumerate(batches):
            g=subprocess.run(["git","-C",str(repo),"grep","--threads=2","-F","-i","-l","-z","-a","-f",str(patterns),sha,"--",*batch],capture_output=True,timeout=60)
            check(g.returncode in (0,1),"grep failure "+g.stderr.decode(errors="replace")[:200])
            for item in g.stdout.split(b"\0"):
                if not item:continue
                prefix,path=item.decode("utf-8").split(":",1)
                check(prefix==sha and path in bypath,"Unexpected grep path")
                matches.add(path)
            if i%20==0:print("DEPENDENCY_GREP",i+1,len(batches),flush=True)
    refs=[];byroot=defaultdict(list)
    source_ext={".py",".yml",".yaml",".cmd",".bat",".ps1",".sh",".toml",".ini",".cfg",".ipynb"}
    for path in sorted(matches):
        r=bypath[path];raw=read_blob(repo,r["oid"])
        try:s=raw.decode("utf-8-sig").casefold()
        except UnicodeDecodeError:
            skipped.append(dict(path=path,bytes=r["bytes"],reason="MATCHED_NOT_UTF8"));continue
        for name in subjects:
            if path==name or path.startswith(name+"/"):continue
            n=s.count(name.casefold())
            if n:
                row=dict(root=name,referrer=path,count=n,kind="SOURCE_OR_CONFIG" if r["extension"] in source_ext else "TEXT_OR_EVIDENCE")
                refs.append(row);byroot[name].append(row)
    ledger=[]
    for name,items in sorted(roots.items()):
        isdir=any("/" in r["path"] for r in items)
        label,target=classification(name,isdir)
        if name=="REPOSITORY_CONSOLIDATION_FREEZE.md":label,target="KEEP_POLICY",""
        code=sum(x["kind"]=="SOURCE_OR_CONFIG" for x in byroot[name])
        collision=bool(target and (target in bypath or any(x.startswith(target+"/") for x in bypath)))
        ledger.append(dict(root=name,type="directory" if isdir else "file",files=len(items),bytes=sum(r["bytes"] for r in items),category=label,target=target,external_refs=len(byroot[name]),source_config_refs=code,target_collision=collision,decision="KEEP" if label.startswith("KEEP") else "HOLD_FOR_REVIEW"))
    check(sum(r["files"] for r in ledger)==len(tree),"Root tree coverage")
    out.mkdir(parents=True)
    for name,table,fields in [
        ("study_script_ledger.csv",rows,list(rows[0])),
        ("import_candidates.csv",imports,["path","line","module","relative_level","candidates","resolution"]),
        ("model_call_candidates.csv",calls,["path","line","call"]),
        ("root_ledger.csv",ledger,list(ledger[0])),
        ("root_external_reference_candidates.csv",refs,["root","referrer","count","kind"]),
        ("skipped_text.csv",skipped,["path","bytes","reason"])]:
        write_csv(out/name,table,fields)
    summary=dict(status="PASS_STATIC_TRIAGE_ONLY",source=sha,tracked_tree_entries=len(tree),all_python_files=len(files),study_python_files=len(rows),curated=9,unreviewed_individually=255,role_candidates=dict(Counter(r["role"] for r in rows)),study_dynamic_markers=sum(bool(r["dynamic_markers"]) for r in rows),study_ambiguous_imports=sum(r["ambiguous_imports"]>0 for r in rows),root_items=len(ledger),root_directories=sum(r["type"]=="directory" for r in ledger),root_zip_files=sum(r["root"].lower().endswith(".zip") and r["type"]=="file" for r in ledger),root_held=sum(r["decision"]=="HOLD_FOR_REVIEW" for r in ledger),held_with_source_refs=sum(r["decision"]=="HOLD_FOR_REVIEW" and r["source_config_refs"]>0 for r in ledger),held_with_any_refs=sum(r["decision"]=="HOLD_FOR_REVIEW" and r["external_refs"]>0 for r in ledger),destination_collisions=sum(r["target_collision"] for r in ledger),screened_text=len(eligible),matched_text=len(matches),skipped_text=len(skipped),new_LP_solves=0,new_AC_solves=0,relocations=0,limitations=["Heuristic roles are triage, not individual active/historical classification or deletion approval.","Import basename candidates do not prove runtime imports. Dynamic paths, nested archives, binary/large files and relative links require further review.","No model imports; no scientific outputs changed."])
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    manifest={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.iterdir())}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    zpath=out.parent/"DEPENDENCY_LEDGER.zip"
    check(not zpath.exists(),"Archive exists")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.iterdir()):z.write(f,f.name)
    raw=zpath.read_bytes();encoded=base64.b64encode(raw).decode("ascii")
    print("DEPENDENCY_REPORT "+json.dumps(summary,separators=(",",":")),flush=True)
    print("DEPENDENCY_ARCHIVE_SHA "+hashlib.sha256(raw).hexdigest()+" "+str(len(raw)),flush=True)
    # Durable trace transport only within size cap; artifact always uploaded.
    if len(encoded)<=400000:
        chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
        for i,c in enumerate(chunks):print(f"DEPENDENCY_CHUNK {i+1}/{len(chunks)} {c}")
    else:print("DEPENDENCY_TRACE_TRANSPORT_SKIPPED_SIZE")
    print("DEPENDENCY_COMPLETE",flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--ref",required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.repo_root,x.ref,x.out.resolve())
