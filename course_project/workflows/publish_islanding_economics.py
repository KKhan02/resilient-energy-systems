"""Publish only the same-pipeline qualified economics and short-outage artifacts.
Reuse the existing guarded exact-byte, non-force, course-only publisher.
"""
import json,os
from pathlib import Path
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
EU={"outage_24h_readback.csv","reliability_bounds.csv","reliability_cost_thresholds.csv","islanding_economic_sensitivity.csv","break_even_24h_events.csv","islanding_economic_sensitivity.svg","islanding_economic_sensitivity.png","islanding_24h_sensitivity.svg"}
SHORT={"short_outage_portfolios.csv","short_outage_territories.csv","short_outage_economics.csv","short_outage_service.svg"}
def main():
    pipeline=gate();prefix="course_project/results/islanding_economics_pipeline_"+pipeline+"/"
    out=ROOT/"course_project/outputs";files={}
    er=(out/"islanding_economics"/"receipt.json").read_bytes()
    econ=json.loads(er);require(econ["status"]=="PASS" and econ["execution_mode"]=="CI_GIT_BLOBS","economics pass")
    sr=(out/"islanding_short_outage"/"receipt.json").read_bytes();short=json.loads(sr)
    actual=short["status"]=="PASS"
    require(actual==econ["short_outage_gate"]["run_conditional_energy_sensitivity"] and short["status"] in ("PASS","SKIPPED_BY_ECONOMIC_GATE"),"short outage gate")
    require(short["economics_sha256"]==sha(er),"same economics receipt")
    for folder,label,r,raw,allowed in (("islanding_economics","economics",econ,er,EU),("islanding_short_outage","short_outage",short,sr,SHORT if actual else set())):
        require(str(r["pipeline_id"])==pipeline and r["source_commit"]==os.environ["CI_COMMIT_SHA"] and r["new_AC"]==r["new_LP"]==0,"receipt identity")
        path=out/folder
        require(set(r["files"])==allowed and {p.name for p in path.iterdir()}==allowed|{"receipt.json"},"exact artifact scope")
        for n in sorted(allowed):
            b=(path/n).read_bytes();meta=r["files"][n];require(len(b)==meta["bytes"] and sha(b)==meta["sha256"],"artifact hash "+n)
            files[prefix+label+"/"+n]=b
        files[prefix+label+"/receipt.json"]=raw
    manifest=dict(stage="ISLANDING_ECONOMICS_R3",status="PASS",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],new_AC=0,new_LP=0,new_energy_events=short["new_energy_events"],short_outage_status=short["status"],files={n.removeprefix(prefix):{"sha256":sha(b),"bytes":len(b)} for n,b in files.items()})
    files[prefix+"publication_manifest.json"]=canonical(manifest)
    publish_exact(prefix,files,pipeline,stage="islanding_economics")
if __name__=="__main__":main()
