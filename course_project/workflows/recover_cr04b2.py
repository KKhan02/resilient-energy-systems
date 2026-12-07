"""Recovery-only publication. No simulation. Preserve original bytes and original pipeline identity."""
import json,os,hashlib,zipfile
from pathlib import Path
import publish_cr04b2 as pub
ROOT=Path(__file__).resolve().parents[2]
def req(c,m):
    if not c:raise RuntimeError(m)
def main():
    current=pub.gate()
    evidence=json.loads((ROOT/"course_project/data/CR04B2_ORIGINAL_TRACE_RECEIPT.json").read_bytes())
    original=evidence["original_pipeline"]
    source=Path(os.environ["TEMP"])/("seed-cr04b2-recovery-"+current)
    receipt=(source/"receipt.json").read_bytes()
    r=json.loads(receipt)
    req(r==evidence["trace_receipt"],"Original terminal receipt differs from trace")
    names={"receipt.json",*r["output_sha256"]}
    req({x.name for x in source.iterdir()}==names,"Original file membership")
    raw={}
    for n in names:
        f=source/n
        req(f.is_file() and not f.is_symlink(),"Unsafe recovery member")
        data=f.read_bytes()
        if n!="receipt.json":req(pub.sha(data)==r["output_sha256"][n],"Original SHA "+n)
        if n.endswith(".zip"):
            with zipfile.ZipFile(f) as z:
                req(z.testzip() is None and set(z.namelist())=={"ac_hourly.csv","case_manifest.json"},"Original ZIP "+n)
                cm=json.loads(z.read("case_manifest.json"))
                req(pub.sha(z.read("ac_hourly.csv"))==cm["ac_hourly_sha256"],"Original inner member "+n)
        raw[n]=data
    prefix="course_project/results/cr04b2_pipeline_"+original+"/"
    files={prefix+n:v for n,v in raw.items()}
    manifest={"schema":"course_cr04b2_recovered_publication_v1","pipeline_id":original,"execution_commit":evidence["original_execution_commit"],"recovery_pipeline_id":current,"recovery_execution_commit":os.environ["CI_COMMIT_SHA"],"destination":pub.DESTINATION,"new_LP":r["new_LP"],"new_AC":r["new_AC"],"recovery_new_LP":0,"recovery_new_AC":0,"files":{k:{"bytes":len(v),"sha256":pub.sha(v)} for k,v in files.items()}}
    files[prefix+"publication_manifest.json"]=pub.canonical(manifest)
    pub.publish_exact(prefix,files,original)
    print("CR04B2_RECOVERY_PASS "+json.dumps({"original_pipeline":original,"recovery_pipeline":current,"new_AC":0,"new_LP":0,"original_files":len(raw),"preserved_temp":str(source.name)},sort_keys=True),flush=True)
if __name__=="__main__":main()
