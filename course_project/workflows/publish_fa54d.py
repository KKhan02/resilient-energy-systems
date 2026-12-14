"""Publish all four independently predefined HOLD batches in one guarded push."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa54d import BATCHES,inputs,resources,POLICIES
from fa54a import BASES,load_manifest,archive
from audit_fa54c import audit
import numpy as np

def main():
    pipeline=gate();prefix="course_project/results/fa54d_pipeline_"+pipeline+"/";files={};entries=[];manifests=[]
    available=resources()
    for batch in BATCHES:
        condition,report,networks,profiles,frozen=inputs(batch);pf=.98 if condition=="REFERENCE" else .95
        out=ROOT/"course_project/outputs/fa54d"/batch
        raw=(out/"manifest.json").read_bytes();m=json.loads(raw);qa={r["case"]:r for r in m["audits"]}
        require(m["stage"]=="FA5.4d candidate RELEASE" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["batch"]==batch and m["condition"]==condition and m["source_hashes"]==41,"batch identity")
        require(m["annual_states"]==70080 and len(m["witnesses"])==32 and all(w["status"]=="PASS" for w in m["witnesses"]),"qualification")
        gb,_=BASES[condition];gm,gr=load_manifest(gb)
        gs={x["case"]:x for x in (gm["cases"] if condition=="REFERENCE" else gm["grid_cases"])}
        gridflags={}
        cases=m["cases"]
        require(len(cases)==len(qa)==8 and {s["case"] for s in cases}=={"|".join(k+(p,)) for k in networks for p in POLICIES},"case scope")
        require({x.name for x in out.iterdir()}=={"manifest.json"}|{s["archive"] for s in cases},"file scope")
        root=prefix+batch+"/";files[root+"manifest.json"]=raw
        manifests.append(dict(batch=batch,sha256=sha(raw),annual_states=m["annual_states"],new_AC_calls=m["new_AC_calls"]))
        for s in cases:
            k=tuple(s["case"].split("|"));n=networks[k[:4]];q=frozen[k[:4]]
            require(s["archive"]=="_".join(k)+".npz" and s["hours"]==8760 and s["complete"] and s["modules"]==q["modules"] and s["reserve"]==q["selected_reserve_pct"]/100 and s["mode"]=="RELEASE","archive/fixed design")
            with np.load(out/s["archive"],allow_pickle=False) as a:
                ident="|".join(k[:4])
                if ident not in gridflags:gridflags[ident]=archive(gb,gs[ident],gr)["flags"]
                require(np.array_equal(a["base_flags"],gridflags[ident]),"authenticated grid classification")
                v=audit(a,s,n,profiles,available[n["kva"]],k[-1],s["modules"],s["reserve"],pf);v["status"]="PASS"
                require(v==qa[s["case"]],"independent audit parity")
            data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"archive hash")
            parts=[]
            for j,i in enumerate(range(0,len(data),8*1024*1024)):
                chunk=data[i:i+8*1024*1024];name=batch+"/"+s["archive"]+f".part{j:03d}";files[prefix+name]=chunk
                parts.append(dict(name=name,bytes=len(chunk),sha256=sha(chunk)))
            require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
            entries.append(dict(batch=batch,archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
    require(len(entries)==16 and len(manifests)==2 and sum(x["annual_states"] for x in manifests)==140160,"total scope")
    receipt=dict(stage="FA5.4d",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],annual_states=140160,new_AC_calls=sum(x["new_AC_calls"] for x in manifests),new_LP=0,independent_complete_pass=16,batches=manifests,archives=entries)
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa54d")
if __name__=="__main__":main()
