"""Compare regenerated CR04B2 evidence against original execution trace.
Do not claim original archive recovery; ZIP container metadata can differ.
"""
import json,math
from pathlib import Path
import pandas as pd
def compare(out,course,receipt,req):
    old=json.loads((course/"data/CR04B2_ORIGINAL_TRACE_RECEIPT.json").read_bytes())
    original=json.loads((course/"data/CR04B2_ORIGINAL_TRACE_SUMMARIES.json").read_bytes())
    req(old["original_pipeline"]==original["original_pipeline"]=="3166173082","Original trace identity")
    prior=old["trace_receipt"]
    counts=["geometry_cases","policy_cases","annual_policy_rows","prior_sample_rows_reused","identical_policy_rows_reused","new_AC","annual_new_AC","new_LP","source_files","prior_ac_rows_audited","failed_night_points","candidate_bands","corridor_new_AC","original_soc_shortfall_points"]
    for k in counts:req(receipt[k]==prior[k],"Original count mismatch "+k)
    f=pd.read_csv(out/"annual_ac_summary.csv")
    keys=["case","geometry","policy"]
    req(len(f)==10 and not f.duplicated(keys).any(),"Replay summary scope")
    index=f.set_index(keys)
    checks=0;max_delta=0.
    for oldrow in original["summaries"]:
        key=tuple(oldrow[k] for k in keys)
        row=index.loc[key]
        for k,value in oldrow.items():
            if k in keys:continue
            now=row[k]
            if isinstance(value,(float,int)) and not isinstance(value,bool):
                delta=abs(float(now)-float(value))
                if isinstance(value,int):req(delta==0,"Replay integer "+str(key)+" "+k)
                else:req(math.isclose(float(now),float(value),rel_tol=1e-10,abs_tol=1e-8),"Replay numeric "+str(key)+" "+k)
                max_delta=max(max_delta,delta)
            else:req(str(now)==str(value),"Replay identity "+str(key)+" "+k)
            checks+=1
    old_hashes=prior["output_sha256"];new_hashes=receipt["output_sha256"]
    req(set(old_hashes)==set(new_hashes),"Replay file set")
    matches={k:(old_hashes[k]==new_hashes[k]) for k in old_hashes}
    # Mismatching bytes are explicitly retained as new evidence, not silently equated.
    return {"original_pipeline":old["original_pipeline"],"original_job":old["original_job"],"original_archive_recovery":False,"replay":True,"trace_count_checks":len(counts),"trace_summary_checks":checks,"maximum_absolute_summary_delta":max_delta,"original_output_hash_matches":matches,"matching_output_hashes":sum(matches.values()),"original_output_hash_count":len(matches),"interpretation":"New replay evidence. Original trace aggregate comparison passes. Exact matching CSV hashes, if any, identify byte-identical reproduced content. ZIP hash differences do not demonstrate numerical differences; original inner-member hashes unavailable."}
