"""Verify exact stored FA5.5b witnesses and publish without repeating AC."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa55b import BATCHES,predecessor,event_source,inventory,validate_event
def main():
    pipeline=gate();prefix="course_project/results/fa55b_pipeline_"+pipeline+"/";files={};rows=[];batches=[];p,_=predecessor()
    for batch in BATCHES:
        cond,design=inventory(batch);out=ROOT/"course_project/outputs/fa55b"/batch
        raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
        require(m["stage"]=="FA5.5b conditional island and recovery" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["batch"]==batch and m["condition"]==cond and m["new_annual_AC"]==m["new_LP"]==0,"manifest")
        require(set(x["case"] for x in m["entries"])==set(design) and len(m["entries"])==len(design),"coverage")
        require({x.name for x in out.iterdir()}=={"manifest.json"}|{x["name"] for x in m["entries"]},"file scope")
        files[prefix+batch+"/manifest.json"]=raw
        for a in m["entries"]:
            key=a["case"];kva,mods,pair=design[key];s=pair[0][1]
            data=(out/a["name"]).read_bytes();require(sha(data)==a["sha256"],"trace hash")
            z=json.loads(data);require(z["case"]==key and z["condition"]==cond and z["kva"]==kva and z["modules"]==mods and z["annual_source_sha256"]==s["sha256"],"trace identity")
            selected,h=event_source(batch,key,p);require(len(z["events"])==3,"event count")
            for e,(label,j,ens,end,clock) in zip(z["events"],selected):
                q=e["summary"];require(q["selection"]==label and q["start_hour"]==j and q["start_timestamp"]==clock and q["energy_only_ens_kwh"]==ens and q["energy_only_end_soc_kwh"]==end and q["source_sha256"]==h,"exact event identity")
                validate_event(e,s,kva,mods);rows.append(q)
            files[prefix+batch+"/"+a["name"]]=data
        require(m["events"]==3*len(design) and m["island_hours"]==24*m["events"] and m["recovery_hours"]==72*m["events"],"scope")
        batches.append(dict(batch=batch,sha256=sha(raw),events=m["events"],island_hours=m["island_hours"],recovery_hours=m["recovery_hours"]))
    require(len(rows)==84 and sum(x["island_hours"] for x in batches)==2016 and sum(x["recovery_hours"] for x in batches)==6048,"total")
    files[prefix+"summary.json"]=canonical(dict(rows=rows,method="Conditional ideal three-wire source, full-load service until first failed state, latch off thereafter; 72h causal grid-connected recovery; selected low/median/high energy-only ENS starts, not a population estimate."))
    files[prefix+"publication_manifest.json"]=canonical(dict(stage="FA5.5b",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],events=84,island_hours=2016,recovery_hours=6048,new_annual_AC=0,new_LP=0,batches=batches,summary_sha256=sha(files[prefix+"summary.json"]),files={k.removeprefix(prefix):sha(v) for k,v in files.items()}))
    publish_exact(prefix,files,pipeline,stage="fa55b")
if __name__=="__main__":main()
