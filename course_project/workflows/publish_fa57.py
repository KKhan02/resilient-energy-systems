"""Run focused stored-evidence analysis and exact guarded publication in one checkout."""
import os,sys,json
from publish_fa51 import ROOT,gate,publish_exact,sha,canonical,require
sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
from fa57 import run
def main():
    pipeline=gate();prefix="course_project/results/fa57_pipeline_"+pipeline+"/"
    out=ROOT/"course_project/outputs/fa57";out.mkdir(parents=True,exist_ok=False)
    data=run();raw=canonical(data);(out/"summary.json").write_bytes(raw)
    reread=json.loads((out/"summary.json").read_bytes());require(reread==data,"output readback")
    receipt=dict(stage="FA5.7",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],new_AC=0,new_LP=0,monthly_territory_rows=len(data["monthly"]),monthly_portfolio_rows=len(data["portfolio"]),matched_reserve_cases=len(data["reserve"]),hold_scalar_events=data["hold_scalar_events"],hold_exact_reuse_events=data["hold_exact_reuse_events"],second_outage_rows=len(data["repeated"]),second_outage_qualified=sum(x["status"]=="QUALIFIED_ENERGY_ONLY" for x in data["repeated"]),summary_sha256=sha(raw))
    (out/"publication_manifest.json").write_bytes(canonical(receipt))
    files={prefix+"summary.json":raw,prefix+"publication_manifest.json":canonical(receipt)}
    publish_exact(prefix,files,pipeline,stage="fa57")
if __name__=="__main__":main()
