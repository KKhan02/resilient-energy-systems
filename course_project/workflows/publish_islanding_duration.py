"""Guarded same-pipeline publication for independent duration and cost study."""
import json,os
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
D={"long_outage_portfolios.csv","long_outage_territories.csv","long_outage_months.csv","duration_comparison.csv","duration_comparison.svg"}
C={"literature_cost_cases.csv","literature_break_even_duration.csv","literature_cost_EPM_average_sensitivity.csv"}
def main():
    pipeline=gate();prefix="course_project/results/islanding_duration_pipeline_"+pipeline+"/"
    out=ROOT/"course_project/outputs";files={}
    dr=(out/"islanding_long_duration"/"receipt.json").read_bytes()
    cr=(out/"islanding_literature_cost"/"receipt.json").read_bytes()
    d=json.loads(dr);c=json.loads(cr)
    require(d["stage"]=="ISLANDING_DURATION_ENERGY" and c["stage"]=="ISLANDING_LITERATURE_COST","stage")
    require(d["status"]==c["status"]=="PASS" and c["duration_receipt_sha256"]==sha(dr) and c["prior_manifest_sha256"]==d["prior_manifest_sha256"],"same pipeline evidence")
    require(d["no_outage_records_required"] and d["new_duration_h"]==[12,48,72,168,336,672],"duration scope")
    for folder,label,r,raw,allowed in (("islanding_long_duration","duration",d,dr,D),("islanding_literature_cost","economics",c,cr,C)):
        require(str(r["pipeline_id"])==pipeline and r["source_commit"]==os.environ["CI_COMMIT_SHA"] and r["new_AC"]==r["new_LP"]==0,"receipt identity")
        path=out/folder
        require(set(r["files"])==allowed and {p.name for p in path.iterdir()}==allowed|{"receipt.json"},"exact output set")
        for n in sorted(allowed):
            b=(path/n).read_bytes();m=r["files"][n];require(len(b)==m["bytes"] and sha(b)==m["sha256"],"artifact hash "+n);files[prefix+label+"/"+n]=b
        files[prefix+label+"/receipt.json"]=raw
    m=dict(stage="ISLANDING_DURATION_AND_LITERATURE_COST",status="PASS",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],new_AC=0,new_LP=0,new_energy_events=d["logical_energy_events"],independent_scalar_witnesses=d["independent_scalar_witnesses"],files={n.removeprefix(prefix):{"sha256":sha(b),"bytes":len(b)} for n,b in files.items()})
    files[prefix+"publication_manifest.json"]=canonical(m)
    publish_exact(prefix,files,pipeline,stage="islanding_duration")
if __name__=="__main__":main()
