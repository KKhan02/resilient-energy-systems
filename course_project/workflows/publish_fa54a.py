"""Publish bounded stored-data synthesis, no simulation."""
import os,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
def main():
    pipeline=gate();out=ROOT/"course_project/outputs/fa54a";raw=(out/"manifest.json").read_bytes();m=json.loads(raw)
    require(m["stage"]=="FA5.4a archived decomposition and scalar battery screen" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["new_AC"]==m["new_LP"]==0,"identity")
    require(m["archives_read"]==60 and m["archived_states"]==525600 and m["screen_rows"]==400 and m["scalar_case_hours"]==3504000,"scope")
    prefix="course_project/results/fa54a_pipeline_"+pipeline+"/";files={prefix+"manifest.json":raw}
    require(set(m["files"])=={"voltage_decomposition.json","energy_screen.json"},"file scope")
    for n,h in m["files"].items():
        d=(out/n).read_bytes();require(sha(d)==h,"file hash");files[prefix+n]=d
    v=json.loads(files[prefix+"voltage_decomposition.json"]);s=json.loads(files[prefix+"energy_screen.json"])
    require(len(v["grid"])==20 and len(v["pv"])==40 and len(s["rows"])==400,"row scope")
    require(all(abs(x["soc_initial_kwh"]-x["soc_final_kwh"])<=1e-8 for x in s["rows"]),"cyclic SOC")
    receipt=dict(stage="FA5.4a",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],manifest_sha256=sha(raw),new_AC=0,new_LP=0,files=m["files"],screen_rows=400)
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline,stage="fa54a")
if __name__=="__main__":main()
