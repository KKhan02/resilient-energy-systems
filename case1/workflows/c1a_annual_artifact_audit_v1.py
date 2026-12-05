"""Read-only, zero-AC independent audit of original C1a.3 full job artifacts.

Run from repository root with --reference and --severe pointing to original
GitLab artifact ZIPs, not the compact trace archives.
"""
import argparse, csv, datetime as dt, hashlib, io, json, math, shutil, zipfile
from pathlib import Path
from case1.workflows.c1_reference_user_artifact_v1 import ROOT, DEST, verify
BASE=ROOT/"case1/studies/architecture_comparison/outputs/c1a_annual_fixed_dispatch_2026-12-05"
JOBS={"PF98_L10":(18676015839,14670761,"f7a59656472e277eec8c82ed52270eb7efade9ba4fe55a914b49d644a329be36"),
      "PF95_L16":(18676015840,14681565,"58d32670c3649fa12dd139cd650620b79c61aebd36fafd9a72e594b7b97783d8")}
SAMPLE=ROOT/"case1/studies/architecture_comparison/outputs/c1a_matched_screen_2026-12-05/C1A_ORIGINAL.zip"
SAMPLE_SHA="b03e253a29800cb23529efafaeda09d16201fc7deb40c232057b1e66e0980bc7"
HOUSES=("H01","H02","H26","H27","H28","H29","H34","H35")
CASE="A1_94022_min_cost_ref"
CLOCK=[(dt.datetime(2025,1,1)+dt.timedelta(hours=i)).isoformat(sep=" ") for i in range(8760)]
def req(v,msg):
    if not v: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def rows(b): return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"),newline="")))
def f(row,k):
    x=float(row[k]);req(math.isfinite(x),"Nonfinite "+k);return x
def yes(x):
    req(x in ("True","False"),"Boolean "+str(x));return x=="True"
def eq(a,b,tol=1e-7): return abs(a-b)<=tol
def inspect(label,path,source,sample):
    job,size,compact_sha=JOBS[label]
    req(path.stat().st_size==size,"Artifact length mismatch: "+label)
    compact=(BASE/label/"C1A3_COMPACT_ORIGINAL.zip").read_bytes()
    req(sha(compact)==compact_sha,"Compact archive SHA")
    with zipfile.ZipFile(io.BytesIO(compact)) as cz:
        req(cz.testzip() is None,"Compact CRC")
        receipt_raw=cz.read("receipt.json")
    receipt=json.loads(receipt_raw);pins=receipt["output_sha256"]
    req(receipt["label"]==label and len(pins)==11 and len(receipt["annual_files"])==7,"Receipt coverage")
    prefix="remote-research/c1a-annual-"+label+"/"
    head=rows(source.read("remote-research/"+CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv"))
    e=rows(source.read("remote-research/"+CASE+"_HEAD_RESERVE_8760.csv"))
    req([r["timestamp_lst"] for r in e]==CLOCK and [r["timestamp_lst"] for r in head]==CLOCK,"Original chronology")
    stats=[];failure_rows=[]
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        req(len(names)==len(set(names)) and z.testzip() is None,"Artifact CRC/uniqueness")
        req({n for n in names if not n.endswith("/")}=={prefix+n for n in set(pins)|{"receipt.json"}},"Artifact members")
        req(z.read(prefix+"receipt.json")==receipt_raw,"Exact original receipt")
        for n,d in pins.items():req(sha(z.read(prefix+n))==d,"Output SHA "+n)
        summaries=rows(z.read(prefix+"summary.csv"))
        regress=rows(z.read(prefix+"sample_regressions.csv"))
        req(len(summaries)==7 and len(regress)==70,"Summary/regression coverage")
        for s in summaries:
            cond=s["conductor"];rf=f(s,"new_route_factor")
            name="AAC_"+cond.split(" ",1)[1].replace("/","_")+"_R"+str(round(rf*10))+"_8760.csv"
            req(name in receipt["annual_files"],"Annual file identity")
            rr=rows(z.read(prefix+name))
            req(len(rr)==8760 and [r["timestamp"] for r in rr]==CLOCK,"Annual clock "+name)
            selected={r["timestamp"]:r for r in sample if r["label"]==label and r["conductor"]==cond and float(r["new_route_factor"])==rf and r["mode"]=="FIXED_HEAD_Q"}
            req(len(selected)==10,"Sample coverage")
            values=[]; max_balance=0.; max_pq=0.; max_sample=0.;fail=night=day=0
            for r,er,hr in zip(rr,e,head):
                req(r["status"]=="CONVERGED","Unexpected nonconvergence")
                p=f(r,"actual_p_kw");q=f(r,"q_selected_kvar");pv=f(r,"pv_available_kw")
                errors=[abs(p-f(er,"inverter_ac_kw")),abs(q-f(hr,"q_selected_kvar")),abs(p-f(r,"scheduled_p_kw")),abs(q-f(r,"archived_q_kvar")),abs(pv-f(er,"pv_dc_available_kw")),abs(f(r,"demand_kw")-f(er,"demand_kw")),abs(f(r,"head_loss_kw")-f(hr,"loss_kw"))]
                max_pq=max(max_pq,*errors);req(max(errors)<=1e-7,"Frozen source parity")
                req(math.hypot(p,q)<=8.000001 and abs(q)<=2.000001 and (pv>1e-9 or abs(q)<=1e-9),"Capability/night")
                hv=[f(r,"v_"+h) for h in HOUSES]
                req(eq(min(hv),f(r,"min_v_pu"),1e-12) and eq(max(hv),f(r,"max_v_pu"),1e-12),"House voltage extrema")
                vmin=f(r,"all_lv_min_pu");vmax=f(r,"all_lv_max_pu");site=f(r,"site_v_pu")
                req(vmin<=min(hv+[site,f(r,"root_v_pu"),f(r,"endpoint_v_pu")])+1e-12 and vmax>=max(hv+[site,f(r,"root_v_pu"),f(r,"endpoint_v_pu")])-1e-12,"All LV envelope")
                trafo=f(r,"max_trafo_pct");line=f(r,"max_line_pct");pcc=f(r,"pcc_p_kw")
                therm=trafo<=100.0001 and line<=100.0001 and pcc>=-1e-5
                good=vmin>=.949999 and vmax<=1.050001 and therm
                house=min(hv)>=.949999 and max(hv)<=1.050001 and therm
                req(good==yes(r["full_lv_feasible"]) and house==yes(r["house_feasible"]),"Flag parity")
                if not good:
                    fail+=1;night+=pv<=1e-9;day+=pv>1e-9
                    failure_rows.append(dict(label=label,conductor=cond,new_route_factor=rf,timestamp=r["timestamp"],scheduled_p_kw=p,archived_q_kvar=q,pv_available_kw=pv,site_v_pu=site,all_lv_min_pu=vmin,all_lv_max_pu=vmax))
                max_balance=max(max_balance,abs(pcc-(f(r,"demand_kw")-p+f(r,"loss_kw"))))
                req(eq(f(r,"pcc_kva"),math.hypot(pcc,f(r,"pcc_q_kvar")),1e-10),"PCC kVA")
                if r["timestamp"] in selected:
                    old=selected[r["timestamp"]]
                    fields=("min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_kva","site_v_pu","all_lv_min_pu","all_lv_max_pu","pcc_p_kw","pcc_q_kvar","branch_loss_kw","branch_current_a","root_v_pu","endpoint_v_pu","actual_p_kw","q_selected_kvar")
                    max_sample=max(max_sample,*(abs(f(r,k)-f(old,k)) for k in fields))
                    req(good==yes(old["full_lv_feasible"]),"Sample flag")
                values.append((vmin,vmax,site,trafo,line,pcc,f(r,"loss_kw"),f(r,"branch_loss_kw"),house,f(r,"branch_loading_pct"),f(r,"head_loss_kw"),f(r,"demand_kw"),p))
            req(max_sample<=1e-7 and max_balance<=1e-4,"Numerical replay or balance")
            def col(i):return [v[i] for v in values]
            computed=dict(hours=8760,converged=8760,nonconverged=0,full_lv_pass=8760-fail,house_pass=sum(col(8)),
                low_lv=sum(x<.949999 for x in col(0)),high_lv=sum(x>1.050001 for x in col(1)),
                low_site=sum(x<.949999 for x in col(2)),high_site=sum(x>1.050001 for x in col(2)),
                strict_lv_out=sum(v[0]<.969999 or v[1]>1.030001 for v in values),
                trafo_over=sum(x>100.0001 for x in col(3)),line_over=sum(x>100.0001 for x in col(4)),export=sum(x< -1e-5 for x in col(5)),
                failed_night=night,failed_day=day,min_lv=min(col(0)),max_lv=max(col(1)),min_site=min(col(2)),max_site=max(col(2)),
                max_trafo_pct=max(col(3)),max_line_pct=max(col(4)),max_branch_pct=max(col(9)),min_pcc_kw=min(col(5)),
                site_loss_kwh=math.fsum(col(6)),head_loss_kwh=math.fsum(col(10)),branch_loss_kwh=math.fsum(col(7)),
                pcc_import_kwh=math.fsum(max(0,x) for x in col(5)),pcc_export_kwh=math.fsum(max(0,-x) for x in col(5)),
                demand_kwh=math.fsum(col(11)),inverter_kwh=math.fsum(col(12)))
            computed["delta_loss_kwh"]=computed["site_loss_kwh"]-computed["head_loss_kwh"]
            computed["source_head_energy_plus_ac_loss_kwh"]=computed["demand_kwh"]-computed["inverter_kwh"]+computed["head_loss_kwh"]
            for k,v in computed.items():req(eq(v,f(s,k),1e-7),"Summary mismatch "+name+" "+k)
            stats.append(dict(label=label,conductor=cond,new_route_factor=rf,failures=fail,night=night,day=day,max_balance_kw=max_balance,max_frozen_source_delta=max_pq,max_sample_delta=max_sample))
    req(sum(8760-r["failures"] for r in stats)==receipt["full_lv_pass"],"Receipt annual counts")
    return dict(job_id=job,label=label,artifact_bytes=size,artifact_sha256=sha(path.read_bytes()),signed_members=11,annual_rows=61320,configurations=stats),failure_rows
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference",type=Path,required=True)
    ap.add_argument("--severe",type=Path,required=True)
    ap.add_argument("--outdir",type=Path,required=True)
    ap.add_argument("--publish",action="store_true",help="Copy original ZIPs into repository after both audits pass, never overwrite")
    a=ap.parse_args()
    req(not a.outdir.exists(),"Fresh output directory required")
    raw=verify(DEST)
    sb=SAMPLE.read_bytes();req(sha(sb)==SAMPLE_SHA,"Sample SHA")
    with zipfile.ZipFile(io.BytesIO(sb)) as z:sample=rows(z.read("site_hourly.csv"))
    reports=[];fail=[]
    paths={"PF98_L10":a.reference,"PF95_L16":a.severe}
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        for label,path in paths.items():
            report,failed=inspect(label,path,source,sample);reports.append(report);fail.extend(failed)
    req(len(fail)==893,"Combined failure count")
    a.outdir.mkdir(parents=True,exist_ok=False)
    (a.outdir/"audit.json").write_text(json.dumps(dict(status="C1A3_RAW_ANNUAL_AUDIT_PASS",annual_rows=122640,failed_rows=len(fail),jobs=reports),indent=2,allow_nan=False),encoding="utf-8")
    with (a.outdir/"failure_events.csv").open("w",newline="",encoding="utf-8") as fobj:
        w=csv.DictWriter(fobj,fieldnames=list(fail[0]));w.writeheader();w.writerows(fail)
    if a.publish:
        for report in reports:
            label=report["label"];src=paths[label];dst=BASE/label/("ORIGINAL_JOB_"+str(report["job_id"])+"_ARTIFACTS.zip")
            if dst.exists(): req(sha(dst.read_bytes())==report["artifact_sha256"],"Existing artifact conflict")
            else:
                with src.open("rb") as fi,dst.open("xb") as fo:shutil.copyfileobj(fi,fo)
            req(sha(dst.read_bytes())==report["artifact_sha256"],"Publication readback")
    print("C1A3 RAW AUDIT PASS | 122640 annual rows | 893 failures | zero AC/LP")
if __name__=="__main__":main()
