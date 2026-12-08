"""Recover original CR04E2 job artifact bytes; never run power flow or LP."""
import io,json,os,zipfile,math
from pathlib import Path
import pandas as pd
import publish_cr04e2 as pub
ROOT=Path(__file__).resolve().parents[2]
def req(c,m):pub.require(c,m)
def main():
    current=pub.gate()
    ev=json.loads((ROOT/"course_project/data/CR04E2_ORIGINAL_TRACE_RECEIPT.json").read_bytes())
    original=ev["original_pipeline"];job=ev["original_job"]
    req(original=="3168508763" and job=="18750010661","Recovery identity")
    names={"receipt.json",*ev["trace_receipt"]["output_sha256"]}
    folder="course_project/results/cr04e2_job_"+original+"/"
    # Use the documented Job Artifacts API job_token parameter on the
    # exact original job. No token in logs, no credential escalation.
    from urllib.parse import urlparse,urljoin
    import requests
    token=os.environ.get("CI_JOB_TOKEN","")
    req(bool(token),"Missing CI job token")
    url="https://gitlab.com/api/v4/projects/88036556/jobs/"+job+"/artifacts"
    try:
        r=requests.get(url,params={"job_token":token},allow_redirects=False,
                       stream=True,timeout=120)
        for _ in range(4):
            if r.status_code not in (301,302,303,307,308):break
            dest=urljoin(r.url,r.headers["Location"]);r.close()
            req(urlparse(dest).scheme=="https","Non-HTTPS redirect")
            req(token not in dest,"Refuse to forward job token to redirect")
            r=requests.get(dest,allow_redirects=False,stream=True,timeout=120)
        req(r.status_code==200,"Original artifact API HTTP "+str(r.status_code))
        chunks=[];size=0
        for c in r.iter_content(1024*1024):
            size+=len(c);req(size<=13736637,"Artifact byte limit");chunks.append(c)
        r.close()
        raw_zip=b"".join(chunks)
    except requests.RequestException:
        raise RuntimeError("Original artifact API request failed; no replay") from None
    req(len(raw_zip)==13736637,"Original outer ZIP byte count")
    req(pub.sha(raw_zip)=="2f7df6aed60beb9f5f01c7e3624006ce878b187e2f56b2040529bc8dd4a32383","Original outer ZIP SHA256")
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        members=[n for n in z.namelist() if not n.endswith("/")]
        req(set(members)=={folder+n for n in names} and len(members)==len(names),"Original artifact member set")
        req(sum(x.file_size for x in z.infolist())<=128*1024*1024,"Expanded artifact exceeds limit")
        req(z.testzip() is None,"Artifact CRC")
        raw={n:z.read(folder+n) for n in names}
    r=json.loads(raw["receipt.json"]);req(r==ev["trace_receipt"],"Trace receipt equality")
    for n,d in r["output_sha256"].items():req(pub.sha(raw[n])==d,"Original member hash "+n)
    summary=pd.read_csv(io.BytesIO(raw["annual_stress_summary.csv"]))
    req(len(summary)==20 and not summary.duplicated(["cohort","geometry","policy"]).any(),"Summary scope")
    count=0
    for name in sorted(names):
        if not name.endswith(".zip"):continue
        with zipfile.ZipFile(io.BytesIO(raw[name])) as z:
            req(set(z.namelist())=={"annual_ac.csv","case_manifest.json"} and z.testzip() is None,"Inner ZIP")
            cm=json.loads(z.read("case_manifest.json"));b=z.read("annual_ac.csv")
            req(pub.sha(b)==cm["annual_ac_sha256"],"Inner member SHA")
        f=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"])
        req(len(f)==17520 and not f.duplicated(["timestamp_lst","policy"]).any() and f.status.eq("CONVERGED").all(),"Annual scope")
        bad_clocks=[]
        req(set(f.policy)=={"SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"},"Policy coverage")
        for policy,gg in f.groupby("policy"):
            req(pd.DatetimeIndex(gg.timestamp_lst).equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"Annual clock")
            req(gg.pf.eq(.95).all() and gg.length_factor.eq(1.6).all() and gg.q_selected_kvar.eq(0.).all(),"Stress factor")
            req(gg.cohort.eq(cm["cohort"]).all() and gg.geometry.eq(cm["geometry"]).all(),"Annual identity")
            ok=(gg.min_v_pu>=.95-1e-6)&(gg.max_v_pu<=1.05+1e-6)&(gg.lv_min_pu>=.95-1e-6)&(gg.lv_max_pu<=1.05+1e-6)&(gg.max_trafo_pct<=100+1e-4)&(gg.max_line_pct<=100+1e-4)
            req((ok==gg.all_lv_feasible).all(),"Electrical classification")
            sr=summary[(summary.cohort==cm["cohort"])&(summary.geometry==cm["geometry"])&(summary.policy==policy)].iloc[0]
            req(int((~ok).sum())==sr.failed_points and int(((~ok)&(gg.pv_dc_available_kw<=1e-9)).sum())==sr.night_failed_points,"Annual failed counts")
            req(gg.balance_residual_kw.abs().max()<.002,"AC balance")
            req(int((~gg.headroom_pass).sum())==sr.headroom_failed_points,"Headroom parity")
            longest=run=0
            for failed in (~ok).to_numpy():
                run=run+1 if failed else 0
                longest=max(longest,run)
            req(longest==sr.longest_consecutive_violation_hours,"Consecutive violation parity")
            bad_clocks.append(set(gg.loc[~ok,"timestamp_lst"]))
            for x,y in [(gg.lv_min_pu.min(),sr.min_lv_v),(gg.max_trafo_pct.max(),sr.peak_trafo_pct),(gg.ac_import_kw.sum(),sr.annual_converged_import_kwh),(gg.ac_export_kw.sum(),sr.annual_converged_export_kwh),(gg.loss_kw.sum(),sr.annual_converged_loss_kwh)]:
                req(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-7),"Annual summary parity")
            count+=len(gg)
        req(bad_clocks[0]==bad_clocks[1],"Exact failed-clock policy parity")
    req(count==175200,"Total annual rows")
    for row in ev["trace_surplus_export_summaries"]:
        sr=summary[(summary.cohort==row["cohort"])&(summary.geometry==row["geometry"])&(summary.policy==row["policy"])].iloc[0]
        for k,v in row.items():
            if isinstance(v,(int,float)):req(math.isclose(float(sr[k]),v,rel_tol=1e-10,abs_tol=1e-8),"Trace summary parity "+k)
            else:req(str(sr[k])==str(v),"Trace identity "+k)
    prefix="course_project/results/cr04e2_pipeline_"+original+"/"
    files={prefix+n:v for n,v in raw.items()}
    files[prefix+"publication_manifest.json"]=pub.canonical({"schema":"course_cr04e2_recovery_v1","pipeline_id":original,"execution_commit":ev["original_execution_commit"],"recovery_pipeline_id":current,"recovery_execution_commit":os.environ["CI_COMMIT_SHA"],"destination":pub.DESTINATION,"new_AC":r["new_AC"],"new_LP":0,"recovery_new_AC":0,"recovery_new_LP":0,"original_artifact_sha256":pub.sha(raw_zip),"recovery_method":"documented_job_token_query_exact_zip","files":{k:{"bytes":len(v),"sha256":pub.sha(v)} for k,v in files.items()}})
    pub.publish_exact(prefix,files,original)
    print("CR04E2_RECOVERY_PASS "+json.dumps({"original_pipeline":original,"recovery_pipeline":current,"audited_rows":count,"recovery_new_AC":0,"recovery_new_LP":0}),flush=True)
if __name__=="__main__":main()
