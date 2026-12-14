"""Publish independently audited completed cases, including partial success; never rerun AC."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa56_overnight import PAIRS,pair_inputs,recovered_receipt,resources,audit,BASE,load_manifest,archive,POLICY,RECOVERED
import numpy as np
def main():
    pipeline=gate();prefix="course_project/results/fa56_overnight_pipeline_"+pipeline+"/";files={};entries=[];manifests=[];available=resources();gm,gr=load_manifest(BASE);gs={x["case"]:x for x in gm["cases"]}
    rp,rm,rr=recovered_receipt()
    recovered=[dict(case=s["case"],archive=s["archive"],sha256=s["sha256"],root=RECOVERED) for s in rm["cases"]]
    allrows=list(rm["cases"]);missing=[];errors=[]
    for pair in PAIRS:
        batch,key,spu,report,n,profiles,q=pair_inputs(pair);out=ROOT/"course_project/outputs/fa56_overnight"/pair
        cases=[];audits=[];w=[]
        try:
            witness=json.loads((out/"witnesses.json").read_bytes());w=witness["witnesses"]
            require(witness["pair"]==pair and witness["batch"]==batch and witness["source_commit"]==os.environ["CI_COMMIT_SHA"] and len(w)==8 and all(x["status"]=="PASS" for x in w),"witness receipt")
            files[prefix+pair+"/witnesses.json"]=canonical(witness)
        except Exception as exc:
            errors.append(dict(pair=pair,kind="witnesses",error=str(exc)));w=[]
        for kind in ("PV","BESS"):
            ident="|".join(key+(batch,kind,POLICY))
            try:
                require(len(w)==8,"qualified witnesses missing")
                receipt=json.loads((out/(kind+"_qualified.json")).read_bytes());s=receipt["case"]
                require(receipt["source_commit"]==os.environ["CI_COMMIT_SHA"] and receipt["batch"]==batch and receipt["geometry_case"]=="|".join(key) and s["case"]==ident and s["kind"]==kind and s["source_pu"]==spu and s["complete"] and s["hours"]==s["converged"]==8760 and s["archive"]==ident.replace("|","_")+".npz","case receipt")
                if kind=="BESS":require(s["modules"]==q["modules"] and s["mode"]==q["selected_mode"] and s["reserve"]==q["selected_reserve_pct"]/100,"hardware")
                data=(out/s["archive"]).read_bytes();require(sha(data)==s["sha256"],"archive hash")
                with np.load(out/s["archive"],allow_pickle=False) as a:
                    if kind=="BESS" and s["mode"]=="RELEASE":
                        x=gs[s["geometry_case"]+"|"+batch];require(np.array_equal(a["base_flags"],archive(BASE,x,gr)["flags"]),"source grid flags")
                    v=audit(a,s,n,profiles,available[n["kva"]]);v["status"]="PASS";require(v==receipt["audit"],"audit parity")
                parts=[]
                for j,i in enumerate(range(0,len(data),8*1024*1024)):
                    z=data[i:i+8*1024*1024];name=pair+"/"+s["archive"]+f".part{j:03d}";files[prefix+name]=z;parts.append(dict(name=name,bytes=len(z),sha256=sha(z)))
                require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"reassembly")
                entries.append(dict(pair=pair,archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
                cases.append(s);audits.append(v);allrows.append(s)
            except Exception as exc:
                missing.append(ident);errors.append(dict(pair=pair,kind=kind,error=str(exc)))
        m=dict(pair=pair,batch=batch,source_pu=spu,cases=cases,audits=audits,qualified_witnesses=len(w),annual_states=8760*len(cases))
        for name in ("manifest.json","budget_stop.json","failure.json"):
            if (out/name).is_file():files[prefix+pair+"/producer_"+name]=(out/name).read_bytes()
        files[prefix+pair+"/manifest.json"]=canonical(m);manifests.append(dict(pair=pair,sha256=sha(files[prefix+pair+"/manifest.json"]),annual_states=m["annual_states"]))
    require(len(entries)+len(missing)==16 and len(allrows)==4+len(entries) and len({x["case"] for x in allrows})==len(allrows),"campaign inventory")
    files[prefix+"summary.json"]=canonical(dict(rows=allrows,missing=missing,errors=errors,recovered=recovered))
    files[prefix+"publication_manifest.json"]=canonical(dict(stage="FA5.6 overnight completion",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],annual_states=8760*len(allrows),new_annual_states=8760*len(entries),independent_complete_pass=len(allrows),recovered_pipeline=3198348104,recovered_publication_sha256=json.loads((ROOT/"course_project/models/corrected_v1/FA56_RECOVERY_RECEIPT.json").read_text())["publication_sha256"],complete=len(allrows)==20,batches=manifests,archives=entries,missing=missing,summary_sha256=sha(files[prefix+"summary.json"])))
    publish_exact(prefix,files,pipeline,stage="fa56_overnight")
    require(len(allrows)==20,"Partial evidence preserved; outstanding cases remain: "+str(missing))
if __name__=="__main__":main()
