"""Read-only retrieval of original same-project C1 parent artifacts, no solver."""
import base64,hashlib,io,json,os,urllib.request,urllib.error,urllib.parse,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"remote-research/c1-reference-recovery"
JOB=18413077541
PINS={
"A1_94022_min_cost_ref_HEAD_RESERVE_8760.csv":"db06f1f0dcb4ba6bc0f0f0a80c2b73d436585f6d61c9b29f5b5324bcd7abeb6b",
"A1_94022_min_cost_ref_RESERVE_PF98_L10_ANNUAL_AC.csv":"818a358c24e265c54484a213a79bbb449bf0fcfe67affcee855d801a429966d1",
"A1_94022_min_cost_ref_RESERVE_PF95_L16_ANNUAL_AC.csv":"20d29090477bad44ca9781a93a859557a5fe061b2c4cf2c5442dcb3094e73057"}
def sha(b):return hashlib.sha256(b).hexdigest()
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlparse(newurl)
        if u.scheme!="https" or not u.hostname:raise ValueError("Unsafe artifact redirect")
        # Never forward CI_JOB_TOKEN on a redirected request.
        return urllib.request.Request(newurl,method="GET")
def main():
    if OUT.exists():raise ValueError("Fresh output only")
    OUT.mkdir(parents=True)
    if os.environ.get("CI_PROJECT_ID")!="88036556" or os.environ.get("CI_COMMIT_REF_PROTECTED")!="true":raise ValueError("Project protection")
    source=ROOT/"case1/studies/SEEDExchange_StudyA_Battery_Closure_2026-11-24/A1_HEAD_RESERVE_ANNUAL_JOB_18413077541_REPORT.json"
    r=json.loads(source.read_bytes());case="A1_94022_min_cost_ref"
    e=next(x for x in r["energy_results"] if x["case"]==case)
    if e["corrected_energy_sha256"]!=PINS[case+"_HEAD_RESERVE_8760.csv"]:raise ValueError("Corrected source receipt")
    for x in r["annual_results"]:
        if x["case"]==case:
            name=case+"_RESERVE_PF"+str(round(x["pf"]*100))+"_L"+str(round(x["length_factor"]*10))+"_ANNUAL_AC.csv"
            if PINS[name]!=x["output_sha256"]:raise ValueError("AC source receipt")
    url="https://gitlab.com/api/v4/projects/88036556/jobs/18413077541/artifacts"
    token=os.environ.get("CI_JOB_TOKEN")
    if not token:raise ValueError("No job token available")
    try:
        req=urllib.request.Request(url,headers={"JOB-TOKEN":token},method="GET")
        with urllib.request.build_opener(SafeRedirect()).open(req,timeout=120) as response:
            b=response.read(25_000_001)
    except urllib.error.HTTPError as ex:
        # Do not log request URL, response body, headers, token or redirect URL.
        result=dict(status="C1_ORIGINAL_ARTIFACT_ACCESS_BLOCKED",source_job=JOB,http_status=ex.code,new_AC=0,new_LP=0)
        (OUT/"receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        print("C1_RECOVERY_RECEIPT "+json.dumps(result),flush=True);return 2
    if len(b)>25_000_000:raise ValueError("Artifact size cap")
    inventory=[]
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError("Duplicate ZIP entries")
        for name,h in PINS.items():
            matches=[p for p in names if p.replace("\\","/")=="remote-research/"+name]
            if len(matches)!=1:raise ValueError("Missing exact original artifact member "+name)
            entry=z.getinfo(matches[0])
            if entry.file_size>10_000_000:raise ValueError("Member size cap")
            raw=z.read(entry)
            if sha(raw)!=h:raise ValueError("Source byte SHA mismatch "+name)
            if len(raw.splitlines())!=8761:raise ValueError("Hourly row coverage "+name)
            (OUT/name).write_bytes(raw)
            dest=OUT/(name+".zip")
            with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as zz:zz.writestr(name,raw)
            arc=dest.read_bytes();s=base64.b64encode(arc).decode("ascii");chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
            if len(s)>2200000:raise ValueError("Trace transport cap")
            info=dict(name=name,original_sha256=h,original_bytes=len(raw),archive_sha256=sha(arc),archive_bytes=len(arc),chunks=len(chunks))
            inventory.append(info)
            print("C1_SOURCE_ARCHIVE "+name+" "+sha(arc)+" "+str(len(arc)),flush=True)
            for i,x in enumerate(chunks):print(f"C1_SOURCE_CHUNK {name} {i+1}/{len(chunks)} {x}",flush=True)
    result=dict(status="C1_EXACT_ORIGINAL_REFERENCE_RECOVERED",source_job=JOB,artifact_archive_sha256=sha(b),artifact_archive_bytes=len(b),members=inventory,new_AC=0,new_LP=0)
    (OUT/"receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("C1_RECOVERY_RECEIPT "+json.dumps(result),flush=True);return 0
if __name__=="__main__":raise SystemExit(main())
