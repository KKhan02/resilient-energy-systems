"""Exact guarded publication of severe grid-only and PV-only archives."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa53b import inputs,POLICIES,get_resources
from audit_fa53b_grid import audit as audit_grid
from audit_fa53b_pv import audit
import numpy as np

def main():
    pipeline=gate();report,networks,profiles,p=inputs()
    out=ROOT/"course_project/outputs/fa53b"
    raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
    require(m["stage"]=="FA5.3b corrected severe grid/PV-only" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["source_hashes"]==41,"manifest identity")
    require(m["condition"]==dict(pf=.95,route_factor=1.6,source_pu=1.,tap=0),"condition")
    pv=m["cases"];grid=m["grid_cases"];qa={r["case"]:r for r in m["audits"]};qg={r["case"]:r for r in m["grid_audits"]}
    require(len(pv)==len(qa)==20 and len(grid)==len(qg)==10 and {s["case"] for s in pv}=={"|".join(k+(p,)) for k in networks for p in POLICIES} and {s["case"] for s in grid}=={"|".join(k) for k in networks},"case scope")
    require(m["annual_states"]==262800 and m["new_grid_AC"]==87600 and len(m["witnesses"])==40 and all(w["status"]=="PASS" for w in m["witnesses"]),"qualification")
    resources={f"resource_{k}.{ext}" for k in (3,5) for ext in ("json","npz")}
    require(set(m["resources"])==resources and m["resources"]==p["resources"] and {x.name for x in out.iterdir()}=={"manifest.json"}|resources|{s["archive"] for s in pv+grid},"file scope")
    prefix="course_project/results/fa53b_pipeline_"+pipeline+"/";files={prefix+"manifest.json":raw};entries=[];available=get_resources(p)
    for name in sorted(resources):
        data=(out/name).read_bytes();require(sha(data)==m["resources"][name],"resource hash")
        # Resource files already preserved on FA5.3a; no duplicate Git publication.
    for s in grid+pv:
        key=tuple(s["case"].split("|"));n=networks[key[:4]]
        require(s["archive"]=="_".join(key)+".npz" and s["hours"]==8760 and s["complete"],"archive identity")
        with np.load(out/s["archive"],allow_pickle=False) as a:
            if len(key)==4:
                q=audit_grid(a,s,n,profiles);q["status"]="PASS";require(q==qg[s["case"]],"grid audit parity")
            else:
                q=audit(a,s,n,profiles,available[n["kva"]],key[-1]);q["status"]="PASS";require(q==qa[s["case"]],"PV audit parity")
        data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"archive hash")
        parts=[]
        for j,i in enumerate(range(0,len(data),8*1024*1024)):
            chunk=data[i:i+8*1024*1024];name=s["archive"]+f".part{j:03d}";files[prefix+name]=chunk
            parts.append(dict(name=name,bytes=len(chunk),sha256=sha(chunk)))
        require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
        entries.append(dict(archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
    receipt=dict(stage="FA5.3b",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],annual_states=262800,
        new_grid_AC=87600,new_PV_AC_calls=m["new_PV_AC_calls"],new_LP=0,reused_zero_output_states=m["reused_zero_output_states"],archives=entries,
        manifest_sha256=sha(raw),source_hashes=41,independent_complete_pass=30,resources=m["resources"],resource_origin="course_project/results/fa53a_pipeline_3192101972/")
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa53b")
if __name__=="__main__":main()
