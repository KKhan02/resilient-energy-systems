"""Native CI handoff. Verify exact completed predecessor, no numerical input dependency."""
import json,os,sys
from pathlib import Path
from audit_fa53 import git_bytes,sha
ROOT=Path(__file__).resolve().parents[3]
BASE="course_project/results/fa54a_pipeline_3192940671/"
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def verify():
    receipt=json.loads((Path(__file__).parent/"FA5_4A_RECEIPT.json").read_text())
    check(receipt["pipeline_id"]=="3192940671" and receipt["publication_commit"]=="e0fa2ba3","predecessor identity")
    raw=git_bytes(BASE+"manifest.json");praw=git_bytes(BASE+"publication_manifest.json")
    p=json.loads(praw);m=json.loads(raw)
    check(sha(raw)==receipt["manifest_sha256"]==p["manifest_sha256"],"manifest hash")
    check(p["pipeline_id"]==receipt["pipeline_id"] and p["source_commit"]==receipt["source_commit"],"pipeline receipt")
    check(m["commit"]==p["source_commit"] and m["archives_read"]==60 and m["archived_states"]==525600 and m["screen_rows"]==400 and m["new_AC"]==m["new_LP"]==0,"scope")
    check(m["files"]==p["files"]==receipt["files"],"inventory")
    for name,h in receipt["files"].items():check(sha(git_bytes(BASE+name))==h,"predecessor file hash: "+name)
    check(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_RUNNER_ID")=="60033802" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true" and os.environ.get("CI_PIPELINE_SOURCE")=="api" and os.environ.get("CI_COMMIT_BRANCH")=="course/transformer-constrained-2026-12-07","execution identity")
    return dict(status="OVERNIGHT_HANDOFF_PASS",predecessor_pipeline=receipt["pipeline_id"],predecessor_publication_commit=receipt["publication_commit"],manifest_sha256=receipt["manifest_sha256"],scientific_inputs_from_predecessor=False,execution_sha=os.environ["CI_COMMIT_SHA"])
if __name__=="__main__":
    proof=verify();path=ROOT/"course_project/outputs/fa54b_handoff.json";path.parent.mkdir(parents=True,exist_ok=True)
    check(not path.exists(),"no overwrite")
    path.write_text(json.dumps(proof,indent=2)+"\n",encoding="utf-8")
    print("FA54B_HANDOFF "+json.dumps(proof),flush=True)
