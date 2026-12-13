"""Publish exact FA5.2b1 binary archives, independent readbacks, and matched summaries."""
import os,sys,json
from pathlib import Path
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa52b1 import inputs,SOURCES
from qualify_grid_io import readback
from audit_fa52b import audit
import numpy as np
import pandas as pd

def main():
    pipeline=gate();report,all_networks,networks,profiles=inputs()
    out=ROOT/"course_project/outputs/fa52b1"
    raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
    require(m["stage"]=="FA5.2b1 source voltage sensitivity" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["source_hashes"]==41,"manifest identity")
    cases=m["cases"];qa={r["case"]:r for r in m["audits"]}
    require(len(cases)==len(qa)==20 and {s["case"] for s in cases}=={"|".join(k+(label,)) for k in networks for label in SOURCES} and sum(s["hours"] for s in cases)==175200,"scope")
    require({x.name for x in out.iterdir()}=={"manifest.json","baseline_margins.json"}|{s["archive"] for s in cases},"file scope")
    prefix="course_project/results/fa52b1_pipeline_"+pipeline+"/"
    margin=(out/"baseline_margins.json").read_bytes()
    require(sha(margin)==m["baseline_margins_sha256"] and len(json.loads(margin)["rows"])==30,"baseline margin evidence")
    require(len(m["witnesses"])==20 and all(w["status"]=="PASS" for w in m["witnesses"]),"witness receipt")
    files={prefix+"manifest.json":raw,prefix+"baseline_margins.json":margin};entries=[]
    for s in cases:
        k=tuple(s["case"].split("|"));n=networks[k[:4]];spu=SOURCES[k[4]]
        require(s["source_pu"]==spu and s["tap"]==0,"source/tap identity")
        require(s["archive"]=="_".join(k)+".npz" and not s["fixture"] and s["hours"]==8760,"archive case")
        readback(s,out)
        with np.load(out/s["archive"],allow_pickle=False) as a:
            h=sorted(n["house_terminals"]);ids=[n["house_terminals"][x][2] for x in h]
            require(a["houses"].tolist()==h and a["house_legs"].tolist()==[n["house_terminals"][x][1] for x in h] and a["profile_index"].tolist()==ids,"terminal binding")
            require(pd.DatetimeIndex(pd.to_datetime(a["timestamp"])).equals(profiles.index),"clock")
            np.testing.assert_array_equal(a["demand_kw"],profiles[ids].to_numpy())
            if s["complete"]:
                q=audit(a,s,n,profiles,source_pu=spu,tap=0);q["status"]="PASS"
                require(q==qa[s["case"]],"independent audit parity")
            else:
                require(qa[s["case"]]["status"]=="INCOMPLETE_RETAINED" and not s["annual_feasible"],"unresolved classification")
        data=(out/s["archive"]).read_bytes()
        require(sha(data)==s["sha256"],"archive hash")
        parts=[]
        for j,i in enumerate(range(0,len(data),8*1024*1024)):
            chunk=data[i:i+8*1024*1024];name=s["archive"]+f".part{j:03d}"
            files[prefix+name]=chunk
            parts.append(dict(name=name,bytes=len(chunk),sha256=sha(chunk)))
        require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
        entries.append(dict(archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
    receipt=dict(stage="FA5.2b1",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],new_AC=175200,new_LP=0,converged=sum(s["converged"] for s in cases),unresolved=sum(s["unresolved"] for s in cases),archives=entries,manifest_sha256=sha(raw),source_hashes=41,independent_complete_pass=sum(q["status"]=="PASS" for q in qa.values()))
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa52b1")

if __name__=="__main__":main()
