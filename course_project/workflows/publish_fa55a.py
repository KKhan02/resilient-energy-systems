"""Guarded stored-event publication, independent replay/readback of each batch."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa55a import BATCHES,inventory,resources,case_arrays,K
import numpy as np
def main():
    pipeline=gate();prefix="course_project/results/fa55a_pipeline_"+pipeline+"/";files={};rows=[];entries=[];manifests=[];available=resources()
    for batch in BATCHES:
        condition,design=inventory(batch);out=ROOT/"course_project/outputs/fa55a"/batch
        raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
        require(m["stage"]=="FA5.5a conditional outage energy" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["batch"]==batch and m["condition"]==condition and m["new_AC"]==m["new_LP"]==0 and m["duration_hours"]==24,"batch identity")
        require(len(m["archives"])==len(design) and len(m["rows"])==2*len(design) and m["logical_battery_events"]==2*len(design)*K,"scope")
        require({x.name for x in out.iterdir()}=={"manifest.json"}|{x["archive"] for x in m["archives"]},"file scope")
        root=prefix+batch+"/";files[root+"manifest.json"]=raw;audits=0
        for a in m["archives"]:
            k=a["case"];kva,mods,pair=design[k]
            v,s,n,w,identical=case_arrays(pair,kva,mods,available,batch.endswith("fixed"))
            require(a["archive"]=="_".join(k.split("|"))+".npz" and a["independent_scalar_events"]==n and a["exact_policy_reuse"]==identical and a["max_error"]==w,"audit metadata")
            require(s==[r for r in m["rows"] if r["case"].rsplit("|",1)[0]==k],"summary parity")
            data=(out/a["archive"]).read_bytes();require(sha(data)==a["sha256"],"archive hash")
            with np.load(out/a["archive"],allow_pickle=False) as z:
                require(set(z.files)==set(v),"field inventory")
                for f,y in v.items():np.testing.assert_array_equal(z[f],y)
            name=batch+"/"+a["archive"];files[prefix+name]=data
            entries.append(dict(batch=batch,archive=a["archive"],name=name,sha256=sha(data),bytes=len(data),scalar_events=n))
            audits+=n
        require(audits==m["scalar_event_audits"],"audit count")
        rows.extend(m["rows"]);manifests.append(dict(batch=batch,sha256=sha(raw),logical_events=m["logical_battery_events"],scalar_event_audits=audits))
    require(len(entries)==28 and len(rows)==56 and sum(x["logical_events"] for x in manifests)==489272,"total scope")
    files[prefix+"summary.json"]=canonical(dict(rows=rows,method="Conditional ideal nominal-voltage unity-PF energy only; no island AC, transfer or protection approval. GFL no intentional supply. Fixed and candidate alternatives not additive."))
    receipt=dict(stage="FA5.5a",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],logical_battery_events=489272,pv_only_events=174740,independent_scalar_events=sum(x["scalar_event_audits"] for x in manifests),new_AC=0,new_LP=0,batches=manifests,archives=entries,summary_sha256=sha(files[prefix+"summary.json"]))
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa55a")
if __name__=="__main__":main()
