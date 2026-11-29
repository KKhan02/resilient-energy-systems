"""Single supported same-project CI_JOB_TOKEN artifact request; no credential expansion."""
import argparse,json,os
from pathlib import Path
from urllib.parse import urlparse
import requests
from recover_b4_annual_trajectories import recover,check
def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);x=a.parse_args()
    check(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","project/ref gate")
    check(os.environ.get("CI_API_V4_URL")=="https://gitlab.com/api/v4","GitLab endpoint gate")
    token=os.environ.get("CI_JOB_TOKEN");check(bool(token),"job token absent")
    url="https://gitlab.com/api/v4/projects/88036556/jobs/18455507142/artifacts"
    x.out.mkdir(parents=True,exist_ok=False)
    status=None
    # Never send the job token to redirected object storage.
    with requests.Session() as session:
        try:
            r=session.get(url,headers={"JOB-TOKEN":token},allow_redirects=False,stream=True,timeout=(15,120))
            for _ in range(3):
                if r.status_code not in (301,302,303,307,308):break
                location=r.headers.get("Location","");r.close()
                if urlparse(location).scheme!="https":
                    raise ValueError("non-HTTPS artifact redirect")
                r=session.get(location,allow_redirects=False,stream=True,timeout=(15,120))
            status=r.status_code
            if status in (401,403,404):
                r.close()
                result=dict(status="ARTIFACT_ACCESS_DENIED_OR_MISSING",http_status=status,source_job=18455507142,new_LP_solves=0,new_AC_solves=0)
            elif status!=200:
                r.close();raise ValueError("artifact HTTP status "+str(status))
            else:
                path=x.out/"original_job_artifacts.zip";n=0
                with r,path.open("xb") as f:
                    for part in r.iter_content(chunk_size=65536):
                        n+=len(part)
                        if n>30000000:raise ValueError("artifact size guard")
                        f.write(part)
                result=recover(path,x.out/"verified")
        except requests.RequestException:
            # Do not expose token-bearing headers or signed redirected URL in the trace.
            raise RuntimeError("artifact transport failed; use original user download") from None
    (x.out/"artifact_access_receipt.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B4_ARTIFACT_ACCESS_JSON "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":main()
