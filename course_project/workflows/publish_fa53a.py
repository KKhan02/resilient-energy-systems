"""Guarded exact publication of corrected reference PV-only cases."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa53a import inputs,POLICIES
from audit_fa53 import audit
import numpy as np

def main():
    pipeline=gate();report,networks,profiles=inputs()
    out=ROOT/"course_project/outputs/fa53a"
    raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
    require(m["stage"]=="FA5.3a corrected PV-only reference" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["source_hashes"]==41,"manifest identity")
    cases=m["cases"];qa={r["case"]:r for r in m["audits"]}
    require(len(cases)==len(qa)==20 and {s["case"] for s in cases}=={"|".join(k+(p,)) for k in networks for p in POLICIES},"case scope")
    require(m["annual_states"]==175200 and len(m["witnesses"])==40 and all(w["status"]=="PASS" for w in m["witnesses"]),"qualification")
    expected_resources={f"resource_{k}.{ext}" for k in (3,5) for ext in ("json","npz")}
    require(set(m["resources"])==expected_resources and {x.name for x in out.iterdir()}=={"manifest.json"}|expected_resources|{s["archive"] for s in cases},"file scope")
    prefix="course_project/results/fa53a_pipeline_"+pipeline+"/";files={prefix+"manifest.json":raw};entries=[];available={}
    for name in sorted(expected_resources):
        data=(out/name).read_bytes();require(sha(data)==m["resources"][name],"resource hash")
        files[prefix+name]=data
    for kva in (3,5):
        with np.load(out/f"resource_{kva}.npz",allow_pickle=False) as a:available[kva]=a["available_dc_kw"].copy()
    for s in cases:
        key=tuple(s["case"].split("|"));n=networks[key[:4]]
        require(s["archive"]=="_".join(key)+".npz" and s["hours"]==8760 and s["complete"],"archive identity")
        with np.load(out/s["archive"],allow_pickle=False) as a:
            q=audit(a,s,n,profiles,available[n["kva"]],key[-1]);q["status"]="PASS"
            require(q==qa[s["case"]],"independent audit parity")
        data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"archive hash")
        parts=[]
        for j,i in enumerate(range(0,len(data),8*1024*1024)):
            chunk=data[i:i+8*1024*1024];name=s["archive"]+f".part{j:03d}";files[prefix+name]=chunk
            parts.append(dict(name=name,bytes=len(chunk),sha256=sha(chunk)))
        require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
        entries.append(dict(archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
    receipt=dict(stage="FA5.3a",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],annual_states=175200,
        new_AC_calls=m["new_AC_calls"],new_LP=0,reused_zero_output_states=m["reused_zero_output_states"],archives=entries,
        manifest_sha256=sha(raw),source_hashes=41,independent_complete_pass=20,resources=m["resources"])
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa53a")
if __name__=="__main__":main()
