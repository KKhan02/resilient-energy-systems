"""Read-only recovery of four completed annual archives after timeout. No AC/LP."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa56 import inputs,resources,audit,BASE,load_manifest,archive
import numpy as np
def main():
    pipeline=gate();prefix="course_project/results/fa56_recovery_pipeline_"+pipeline+"/";files={};entries=[];audits=[]
    receipt=json.loads((ROOT/"course_project/models/corrected_v1/FA56_TIMEOUT_RECEIPT.json").read_text())
    require(receipt["source_job"]==18959291410 and len(receipt["cases"])==4,"original trace scope")
    spu,report,ref,profiles,frozen=inputs("SOURCE_LOW");available=resources();gm,gr=load_manifest(BASE);gs={x["case"]:x for x in gm["cases"]}
    out=ROOT/"course_project/outputs/fa56_recovered_timeout"
    require({x.name for x in out.iterdir()}=={s["archive"] for s in receipt["cases"]},"exact recovered inventory")
    for s in receipt["cases"]:
        key=tuple(s["geometry_case"].split("|"));n=ref[key];q=frozen[key]
        require(s["source_pu"]==spu and s["hours"]==s["converged"]==8760 and s["complete"],"annual identity")
        if s["kind"]=="BESS":require(s["modules"]==q["modules"] and s["reserve"]==q["selected_reserve_pct"]/100 and s["mode"]==q["selected_mode"],"fixed hardware")
        data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"original trace hash")
        with np.load(out/s["archive"],allow_pickle=False) as a:
            if s["kind"]=="BESS" and s["mode"]=="RELEASE":
                x=gs[s["geometry_case"]+"|SOURCE_LOW"];require(np.array_equal(a["base_flags"],archive(BASE,x,gr)["flags"]),"source grid flags")
            v=audit(a,s,n,profiles,available[n["kva"]]);v["status"]="PASS";audits.append(v)
        parts=[]
        for j,i in enumerate(range(0,len(data),8*1024*1024)):
            z=data[i:i+8*1024*1024];name=s["archive"]+f".part{j:03d}";files[prefix+name]=z;parts.append(dict(name=name,bytes=len(z),sha256=sha(z)))
        require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
        entries.append(dict(archive=s["archive"],bytes=len(data),sha256=sha(data),parts=parts))
    require(len(entries)==len(audits)==4,"scope")
    files[prefix+"manifest.json"]=canonical(dict(stage="FA5.6 timeout recovery",original=receipt,annual_states=35040,new_AC=0,new_LP=0,cases=receipt["cases"],audits=audits))
    files[prefix+"publication_manifest.json"]=canonical(dict(stage="FA5.6 recovery",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],source_pipeline=receipt["source_pipeline"],source_job=receipt["source_job"],annual_states=35040,new_AC=0,new_LP=0,independent_complete_pass=4,manifest_sha256=sha(files[prefix+"manifest.json"]),archives=entries))
    publish_exact(prefix,files,pipeline,stage="fa56_recovery")
if __name__=="__main__":main()
