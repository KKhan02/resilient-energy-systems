"""Independent source-aware annual equation readback and guarded archive publication."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa56 import BATCHES,inputs,resources,audit,BASE,load_manifest,archive,POLICY
import numpy as np
def main():
    pipeline=gate();prefix="course_project/results/fa56_pipeline_"+pipeline+"/";files={};entries=[];manifests=[];available=resources();gm,gr=load_manifest(BASE);gs={x["case"]:x for x in gm["cases"]}
    for batch in BATCHES:
        spu,report,ref,profiles,frozen=inputs(batch);out=ROOT/"course_project/outputs/fa56"/batch
        raw=(out/"manifest.json").read_bytes();m=json.loads(raw);qa={x["case"]:x for x in m["audits"]}
        require(m["stage"]=="FA5.6 bounded DER source" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["batch"]==batch and m["source_pu"]==spu and m["source_hashes"]==41 and m["annual_states"]==87600 and len(m["witnesses"])==40 and all(x["status"]=="PASS" for x in m["witnesses"]),"batch")
        require(len(m["cases"])==len(qa)==10 and {s["case"] for s in m["cases"]}=={"|".join(k+(batch,kind,POLICY)) for k in ref for kind in ("PV","BESS")},"case scope")
        require({x.name for x in out.iterdir()}=={"manifest.json"}|{s["archive"] for s in m["cases"]},"file scope")
        root=prefix+batch+"/";files[root+"manifest.json"]=raw
        for s in m["cases"]:
            k=tuple(s["geometry_case"].split("|"));n=ref[k];q=frozen[k]
            require(s["source_pu"]==spu and s["complete"] and s["hours"]==8760 and s["archive"]==s["case"].replace("|","_")+".npz","summary")
            if s["kind"]=="BESS":require(s["modules"]==q["modules"] and s["mode"]==q["selected_mode"] and s["reserve"]==q["selected_reserve_pct"]/100,"hardware")
            with np.load(out/s["archive"],allow_pickle=False) as a:
                if s["kind"]=="BESS" and s["mode"]=="RELEASE":
                    x=gs[s["geometry_case"]+"|"+batch];require(np.array_equal(a["base_flags"],archive(BASE,x,gr)["flags"]),"source grid flags")
                v=audit(a,s,n,profiles,available[n["kva"]]);v["status"]="PASS";require(v==qa[s["case"]],"audit parity")
            data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"archive hash");parts=[]
            for j,i in enumerate(range(0,len(data),8*1024*1024)):
                z=data[i:i+8*1024*1024];name=batch+"/"+s["archive"]+f".part{j:03d}";files[prefix+name]=z;parts.append(dict(name=name,bytes=len(z),sha256=sha(z)))
            require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
            entries.append(dict(batch=batch,archive=s["archive"],bytes=len(data),sha256=sha(data),parts=parts))
        manifests.append(dict(batch=batch,sha256=sha(raw),annual_states=87600,new_AC_calls=m["new_AC_calls"]))
    require(len(entries)==20 and len(manifests)==2,"scope")
    files[prefix+"publication_manifest.json"]=canonical(dict(stage="FA5.6",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],annual_states=175200,new_AC_calls=sum(x["new_AC_calls"] for x in manifests),new_LP=0,independent_complete_pass=20,batches=manifests,archives=entries))
    publish_exact(prefix,files,pipeline,stage="fa56")
if __name__=="__main__":main()
