"""Read-only bounded-consolidation acceptance gate; does not release the freeze."""
import argparse,base64,csv,hashlib,io,json,re,subprocess,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from urllib.parse import unquote
FROZEN="bdf020489d8205c35f5351feea60d91ecc8d1c8a"
BASE="699da4a3a8a745ef9edb6069f2825cb4989e1adc"
AUDIT="case1/repository_audits/consolidation_2026-11-29/"
SELF="case1/repository_audits/code_architecture_v1/final_acceptance_v1.py"
DOC=AUDIT+"FINAL_ACCEPTANCE_V1.md"
EXPECTED_MODIFIED={
"PROJECT_HANDOVER_LIVE.md","README.md","SEEDExchange_StudyA_9house_AnnualAC_Review.md",
"case1/repository_audits/code_architecture_v1/audit_code.py",
"case1/repository_audits/code_architecture_v1/test_audit_code.py",
"case1/studies/SEEDExchange_StudyA_A0_106039_Validated_2026-11-16/README.md",
"case1/studies/SEEDExchange_StudyA_A0_Sequenced_Redispatch_Pilot_v1/README.md",
"case1/studies/SEEDExchange_StudyA_Utilization_Pilot_Review_2026-11-17/README.md"}
CORE_ROOTS={"case1":("ACTIVE_RESEARCH","Research model, data, evidence and consolidation interfaces"),".gitignore":("REPOSITORY_CONTROL","Ignore rules"),".gitlab-ci.yml":("REPOSITORY_CONTROL","Research branch CI configuration; separate protected execution branch"),"Coordinates San Rafael":("SOURCE_INPUT","Original geographic source"),"PROJECT_HANDOVER_LIVE.md":("LIVE_DOCUMENTATION","Canonical current handover"),"README.md":("LIVE_DOCUMENTATION","Root navigation"),"REPOSITORY_CONSOLIDATION_FREEZE.md":("LIVE_POLICY","Owner-controlled scientific freeze")}
SPECIAL={"Energy Community - San Rafael":("ACTIVE_SOURCE","Signed historical resource inputs used by production integration"),
"StudyA_94022_Nov_DonorTarget_AC_Shift_v1":("DYNAMIC_VERSION_NAMESPACE","Original source allocates first absent vN; retain v1"),
"StudyA_94022_Nov_DonorTarget_AC_Shift_v2":("DYNAMIC_VERSION_NAMESPACE","Identical v1 copy; removing v2 reopens historical output number"),
"StudyA_94022_Physical_AnnualReference_v1":("UNIQUE_NUMERICAL_EVIDENCE","Historical 52560 AC case-hours; no annual/field certification"),
"SEEDExchange_Local_Validation_Audit":("HISTORICAL_AUDIT_TOOL","Archived WP1 validation planning and tests"),
"sample_results":("HISTORICAL_POSTPROCESS","Voltage-band reclassification evidence; no new AC"),
"$zip":("UNRESOLVED_PLACEHOLDER","1024 zero bytes, not a ZIP; keep untouched, purpose unverified"),
"SEEDExchange_StudyA_CRLF_Repair_v1.py":("HISTORICAL_RECOVERY_TOOL","Guarded CRLF recovery; not an active numerical engine"),
"SEEDExchange_StudyA_HistoricalProfile_Audit_v1.py":("HISTORICAL_INPUT_AUDIT","Historical HOMER profile comparison"),
"StudyA_106039_SOC_Extractor.py":("HISTORICAL_EXTRACTION_TOOL","Read-only signed SOC event extraction"),
"collect_studya_pvbess_results.py":("HISTORICAL_COLLECTION_TOOL","Read-only portfolio evidence collection")}
def check(ok,msg):
    if not ok:raise ValueError(msg)
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=120)
def tree(repo,ref):
    rows={}
    for item in git(repo,"ls-tree","-r","-l","-z",ref).split(b"\0"):
        if not item:continue
        meta,path=item.split(b"\t",1);mode,kind,oid,size=meta.decode().split()
        check(kind=="blob" and size.isdigit(),"Nonblob tree entry")
        rows[path.decode()]=(mode,oid,int(size))
    return rows
def raw(repo,ref,path):return git(repo,"show",ref+":"+path)
def sha(b):return hashlib.sha256(b).hexdigest()
def json_raw(repo,ref,path):return json.loads(raw(repo,ref,path))
def csv_rows(b):return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))
def zip_check(b,pin):
    check(sha(b)==pin,"Archive SHA")
    z=zipfile.ZipFile(io.BytesIO(b))
    check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"Archive CRC/member identity")
    return z
def receipt(repo,ref,name):return json_raw(repo,ref,AUDIT+name+".json")
def check_output_archive(repo,ref,rec):
    a=rec["archive"];b=raw(repo,ref,a["path"])
    check(len(b)==a["size"],"Archive size "+a["path"])
    with zip_check(b,a["sha256"]) as z:
        if "manifest.json" in z.namelist():
            m=json.loads(z.read("manifest.json"))
            check(set(m)==set(z.namelist())-{"manifest.json"},"Manifest coverage")
            for n,h in m.items():check(sha(z.read(n))==h,"Member "+n)
        if "receipt.json" in z.namelist():
            internal=json.loads(z.read("receipt.json"))
            check(internal==rec["report"],"Archived receipt differs")
            for n,h in internal.get("output_sha256",{}).items():check(sha(z.read(n))==h,"Output hash "+n)
        return len(z.namelist())
def main(repo,out):
    repo=repo.resolve();out=out.resolve();check(out.is_relative_to(repo/"remote-research") and out!=repo/"remote-research" and not out.exists(),"Fresh audit output required")
    ref=git(repo,"rev-parse","HEAD").decode().strip()
    check(("parent "+BASE+"\n").encode() in git(repo,"cat-file","-p",ref),"Candidate parent")
    a,b,c=tree(repo,FROZEN),tree(repo,BASE),tree(repo,ref)
    check(set(c)-set(b)=={SELF,DOC} and all(c[k]==v for k,v in b.items()),"Unexpected candidate changes")
    check(len(a)==5343 and len(b)==5427,"Frozen/current population")
    removed=set(a)-set(c);changed={k for k in set(a)&set(c) if a[k]!=c[k]}
    check(len(removed)==16 and changed==EXPECTED_MODIFIED,"Unexpected frozen delta")
    batch1=receipt(repo,ref,"BATCH01_PROMOTION_RECEIPT");batch2=receipt(repo,ref,"BATCH02_PROMOTION_RECEIPT");batch3=receipt(repo,ref,"BATCH03_PROMOTION_RECEIPT");batch4=receipt(repo,ref,"BATCH04_PROMOTION_RECEIPT")
    check(batch1["runner_receipt"]["status"]=="PASS" and batch1["promotion"]["exact_rename_identity"],"Batch01")
    for x in (batch2,batch3,batch4):check(x["report"]["status"]=="PASS" and x["promotion"]["pass"],"Archive batch")
    moved=batch1["runner_receipt"]["moved_files"]+[batch2["report"]["moved_file"]]+batch3["report"]["moved_files"]+batch4["report"]["moved_files"]
    check(len(moved)==16 and {x["old"] for x in moved}==removed,"Migration coverage")
    for x in moved:
        old,new=x["old"],x["new"]
        check(a[old]==c[new] and c[new][1]==x["oid"],"Migration blob/mode "+old)
        data=raw(repo,ref,new);check(sha(data)==x["sha256"] and len(data)==x["bytes"],"Migration byte identity "+old)
        if old.endswith(".zip"):
            with zip_check(data,x["sha256"]) as z:check(len(z.infolist())==x["zip_entries"],"Migration ZIP count")
    for path in changed:
        x=raw(repo,FROZEN,path);y=raw(repo,ref,path)
        if path=="PROJECT_HANDOVER_LIVE.md":check(y.endswith(x),"Historical handover not preserved")
        elif path=="README.md":check(x==raw(repo,ref,"case1/research_archive/root_upload_notes/README_2026-11-07.md"),"Original README")
        elif path.endswith(".md"):check(y.startswith(x),"Historical document modified "+path)
        else:check(path.startswith("case1/repository_audits/code_architecture_v1/"),"Unexpected code edit")
    check(b["REPOSITORY_CONSOLIDATION_FREEZE.md"]==c["REPOSITORY_CONSOLIDATION_FREEZE.md"],"Freeze changed")
    print("FINAL_STAGE frozen tree and migrations verified",flush=True)
    names=["ENERGY_INTERFACE_RECEIPT","AC_FIXTURE_RECEIPT","AC_ARCHIVED_A_RECEIPT","AC_ARCHIVED_B42_RECEIPT","INTEGRATION_RECEIPT","INTEGRATED_ARCHIVED_RECEIPT","INTEGRATED_A_RECEIPT","TEACHING_RECEIPT","PRODUCTION_PLAN_V1_RECEIPT","PRODUCTION_EXECUTION_V1_RECEIPT","DEPENDENCY_LEDGER_V1_RECEIPT","COMMON_REPORTING_V1_RECEIPT","PRODUCTION_B_FULL_SUBSET_V1_RECEIPT"]
    receipts={n:receipt(repo,ref,n) for n in names}
    statuses={"DEPENDENCY_LEDGER_V1_RECEIPT":"PASS_STATIC_TRIAGE_ONLY","COMMON_REPORTING_V1_RECEIPT":"PASS_ARCHIVED_REPORTING_ONLY"}
    for n,r in receipts.items():
        check(r["report"]["status"]==statuses.get(n,"PASS"),"Receipt status "+n)
        check(isinstance(r["pipeline"],int) and isinstance(r["job"],int),"Receipt provenance")
        for key in ("new_annual_AC_solves","new_annual_LP_solves"):
            check(r["report"].get(key,0)==0,"Unexpected annual solve "+n)
        for key in ("scientific_execution_authorized","annual_ac_qualified"):
            check(not r["report"].get(key,False),"Scope "+n)
        for x in r.get("candidate_paths",[]):
            data=raw(repo,ref,x["path"])
            check(c[x["path"]][1]==x["blob_id"] and len(data)==x["size"] and sha(data)==x["sha256"],"Promoted source identity "+x["path"])
    check(receipts["INTEGRATED_A_RECEIPT"]["report"]["paired_hours"]==14 and receipts["INTEGRATED_ARCHIVED_RECEIPT"]["report"]["policy_points"]==360,"Integrated scope")
    full=receipts["PRODUCTION_B_FULL_SUBSET_V1_RECEIPT"]["report"]
    check((full["archived_config_hours"],full["network_placement_hours"],full["control_policy_rows"],full["standalone_q0_rows"],full["requests"])==(24,72,360,72,144) and full["max_signed_or_q0_delta"]<=1e-7,"Production B parity")
    check(receipts["COMMON_REPORTING_V1_RECEIPT"]["report"]["counts"]=={"annual_energy_evidence.csv":21,"annual_ac_evidence.csv":3,"sampled_control_evidence.csv":60},"Reporting population")
    archive_members={}
    for name,file in (("RUNNER_RECEIPT","REPOSITORY_AUDIT.zip"),("RELOCATION_REVIEW_RECEIPT","RELOCATION_REVIEW.zip")):
        r=receipt(repo,ref,name);data=raw(repo,ref,AUDIT+file)
        check(len(data)==r["archive_bytes"],"Audit archive size")
        with zip_check(data,r["archive_sha256"]) as z:
            m=json.loads(z.read("manifest.json"))
            check(set(m)==set(z.namelist())-{"manifest.json"},"Audit manifest coverage")
            for n,h in m.items():check(sha(z.read(n))==h,"Audit member "+n)
            archive_members[file]=len(z.namelist())
    for name in ("DEPENDENCY_LEDGER_V1_RECEIPT","COMMON_REPORTING_V1_RECEIPT","PRODUCTION_B_FULL_SUBSET_V1_RECEIPT"):
        r=receipts[name];archive_members[r["archive"]["path"].split("/")[-1]]=check_output_archive(repo,ref,r)
    sys.path.insert(0,str(repo))
    from case1.workflows import production_plan_v1 as p
    p.digest_file(repo,p.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    registry=p.verify_registry(repo)
    for path,h in p.PINNED.items():p.digest_file(repo,path,h)
    # Original runner hashed Windows checkout text. Preserve exact original Git
    # blob identity as well as the signed text identity; only LF/CRLF variants.
    notebook_blobs={"01_PyPSA_Model.ipynb":"0a759435a0ff6b94add91b5a9fd3d0af26bed0b0","02_Pandapower_Model.ipynb":"e8a84e9420240d655a1609e7339495a484189407","03_Integrated_Model.ipynb":"d830202658b697b8314e7a7ac63b7a1d357625fe"}
    for n in receipts["TEACHING_RECEIPT"]["report"]["notebooks"]:
        path="case1/teaching/"+n["file"]
        data=raw(repo,ref,path);lf=data.replace(b"\r\n",b"\n")
        check(c[path][1]==notebook_blobs[n["file"]] and n["sha256"] in {sha(data),sha(lf),sha(lf.replace(b"\n",b"\r\n"))},"Notebook identity "+n["file"])
    print("FINAL_STAGE receipts, archives and source pins verified",flush=True)
    roots=defaultdict(list)
    for path in c:roots[path.split("/")[0]].append(path)
    dep=receipts["DEPENDENCY_LEDGER_V1_RECEIPT"]["archive"]
    with zip_check(raw(repo,ref,dep["path"]),dep["sha256"]) as z:old={r["root"]:r for r in csv_rows(z.read("root_ledger.csv"))}
    check(set(roots)==set(old) and len(roots)==105,"Root catalog coverage")
    v1="StudyA_94022_Nov_DonorTarget_AC_Shift_v1";v2=v1[:-1]+"2"
    check({x.split("/",1)[1]:c[x] for x in roots[v1]}=={x.split("/",1)[1]:c[x] for x in roots[v2]} and len(roots[v1])==5,"Version copies")
    source=raw(repo,ref,"case1/studies/SEEDExchange_StudyA_Synthesis_2026-11-22/matched16_94022_nov_soc_shift_ac.py").decode()
    check('OUT_PREFIX = "StudyA_94022_Nov_DonorTarget_AC_Shift_v"' in source and 'if not (repo/f"{OUT_PREFIX}{i}").exists()' in source,"Dynamic namespace evidence")
    check(raw(repo,ref,"$zip")==bytes(1024),"Placeholder changed")
    ledger=[]
    for name,paths in sorted(roots.items()):
        r=old[name];isdir=any("/" in x for x in paths)
        if name!="case1":check(len(paths)==int(r["files"]),"Root file coverage "+name)
        ext=Counter(PurePosixPath(x).suffix.lower() or "(none)" for x in paths)
        manifest=[]
        if isdir and name not in ("case1","Energy Community - San Rafael"):
            for path in paths:
                if path.count("/")!=1 or not path.lower().endswith(".json") or "manifest" not in path.lower() or c[path][2]>2_000_000:continue
                try:m=json_raw(repo,ref,path)
                except (ValueError,UnicodeError):manifest.append(PurePosixPath(path).name+":unparsed");continue
                manifest.append(PurePosixPath(path).name+":"+str(m.get("status","status not declared"))[:160])
        if name in CORE_ROOTS:role,why=CORE_ROOTS[name]
        elif name in SPECIAL:role,why=SPECIAL[name]
        elif not isdir and name.endswith(".zip"):role,why="TRANSFER_ARCHIVE","Retain historical transfer package and path; external references or archive consumers not fully resolved"
        elif not isdir and name.endswith(".json"):role,why="RECOVERY_EVIDENCE","Retain original recovery record"
        elif not isdir and name.endswith(".md"):role,why="HISTORICAL_DOCUMENTATION","Retain historical review/instruction path and context"
        elif isdir and name.startswith(("StudyA_","SEEDExchange_StudyA_")):
            role="STUDY_A_MIXED_PACKAGE" if ext.get(".py",0) else "STUDY_A_EVIDENCE_PACKAGE"
            why="Preserve complete historical package, version namespace and internal layout; no path migration approved"
        elif isdir:role,why="HISTORICAL_PACKAGE","Retain evidence and internal relative paths"
        else:role,why="UNRESOLVED_RETAIN","Purpose not established; no change"
        ledger.append(dict(root=name,type="directory" if isdir else "file",tracked_files=len(paths),logical_bytes=sum(c[x][2] for x in paths),file_types=";".join(f"{k}:{v}" for k,v in sorted(ext.items())),observed_manifest_status=";".join(manifest),role=role,functional_area="research control" if name in CORE_ROOTS else "resource provenance" if role=="ACTIVE_SOURCE" else "historical research/evidence",source_config_candidates=r["source_config_refs"],external_text_candidates=r["external_refs"],disposition="RETAIN_IN_PLACE",reason=why,move_authorized=False))
    check(sum(x["tracked_files"] for x in ledger)==len(c),"Root file census")
    # Validate current navigation links against tracked paths, including directories.
    links=0
    for doc in ("case1/REPOSITORY_NAVIGATION.md","README.md","case1/MODEL_ENTRY_POINTS.md"):
        text=raw(repo,ref,doc).decode("utf-8")
        for target in re.findall(r"\]\(([^)]+)\)",text):
            if "://" in target or target.startswith("#"):continue
            target=unquote(target.split("#",1)[0])
            parts=[]
            for x in (str(PurePosixPath(doc).parent)+"/"+target).split("/"):
                if x=="..":check(bool(parts),"Link escapes repo");parts.pop()
                elif x not in ("","."):parts.append(x)
            loc="/".join(parts)
            check(loc in c or any(k.startswith(loc+"/") for k in c),"Broken navigation link "+doc+" "+loc)
            links+=1
    check(not any(k in sys.modules for k in ("pypsa","pandapower","linopy")),"Numerical engine imported")
    out.mkdir(parents=True)
    f=out/"root_retention.csv"
    with f.open("w",encoding="utf-8",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(ledger[0]));w.writeheader();w.writerows(ledger)
    report=dict(status="PASS_BOUNDED_CONSOLIDATION_REVIEW_ONLY",frozen=FROZEN,source=ref,base=BASE,frozen_blobs=len(a),reviewed_blobs=len(c),unchanged_original=len(a)-len(removed)-len(changed),relocated_exact=len(moved),modified_reviewed=len(changed),unpreserved_original=0,root_items=len(ledger),root_retained=len(ledger),root_roles=dict(Counter(x["role"] for x in ledger)),move_authorized=0,receipts_checked=len(receipts)+4,archive_members=archive_members,registry_sources=len(registry["entries"]),core_sources=len(registry["core_sources"]),pinned_receipts=len(p.PINNED),notebooks=3,navigation_links_checked=links,root_retention_sha256=sha(f.read_bytes()),new_LP_solves=0,new_AC_solves=0,scientific_execution_authorized=False,freeze_release_authorized=False,limitations=["Root disposition is intentional retention, not complete dynamic dependency resolution or permission to move. 135 skipped text files and 255 individually unreviewed scripts from dependency scan remain outside active migration scope.","No full-year production AC, annual causal or investment orchestration, feedback migration, four-house investment or Study C qualification.","Only tracked Git objects verified, not untracked local files or external LFS payloads.","Earlier small A production job raw artifacts not independently retrieved; receipt and signed sources preserved.","Notebook code cells passed earlier; visual Jupyter rendering not checked."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("FINAL_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
    zpath=out.parent/"FINAL_ACCEPTANCE_V1.zip";check(not zpath.exists(),"Archive exists")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for path in sorted(out.iterdir()):z.write(path,path.name)
    data=zpath.read_bytes();encoded=base64.b64encode(data).decode("ascii");check(len(encoded)<=200000,"Trace cap")
    print("FINAL_ARCHIVE_SHA "+sha(data)+" "+str(len(data)),flush=True)
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,chunk in enumerate(chunks):print(f"FINAL_CHUNK {i+1}/{len(chunks)} {chunk}")
    print("FINAL_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();main(x.repo_root,x.out)
