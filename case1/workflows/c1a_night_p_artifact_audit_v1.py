"""Independent C1a.5 raw artifact audit. Standard library only, zero AC/LP."""
import argparse, csv, hashlib, io, json, math, shutil, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"case1/studies/architecture_comparison/outputs/c1a_night_p_region_2026-12-05"
ANNUAL=ROOT/"case1/studies/architecture_comparison/outputs/c1a_annual_fixed_dispatch_2026-12-05"
CONFIG={
"PF98_L10":(18677784588,3393732,518,13824,"cbb93ad644f7972297f173f70bfe42288573441f9b64f44904b9532f65a88235",18676015839,"052f573d96b440aedeb70cf51bc0f464c56da7f1f98354816ef4227c5a90e053"),
"PF95_L16":(18677784589,2501895,365,10191,"4ec632318d1fe4b3999b2f3471b578272f649be7224107ff85184ecb44de98b4",18676015840,"f61b7edda333edb47213a9fd0cd8ff491a53fd2005ec475631f6973bbc66c3b3")}
FIELDS=("min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_kva","site_v_pu","all_lv_min_pu","all_lv_max_pu","pcc_p_kw","pcc_q_kvar","branch_loss_kw","branch_current_a","root_v_pu","endpoint_v_pu","actual_p_kw","q_selected_kvar")
HOUSES=("H01","H02","H26","H27","H28","H29","H34","H35")
def req(x,m):
    if not x: raise ValueError(m)
def sha(x):return hashlib.sha256(x).hexdigest()
def rows(x):return list(csv.DictReader(io.StringIO(x.decode("utf-8-sig"))))
def f(r,k):
    x=float(r[k]);req(math.isfinite(x),"Nonfinite "+k);return x
def near(a,b,t=1e-8):return abs(float(a)-float(b))<=t
def flag(x):
    req(x in ("True","False"),"Boolean "+str(x));return x=="True"
def key(r):return r["label"],r["conductor"],float(r["new_route_factor"]),r["timestamp"]
def qualified(r,house=False):
    a,b=("min_v_pu","max_v_pu") if house else ("all_lv_min_pu","all_lv_max_pu")
    return f(r,a)>=.949999 and f(r,b)<=1.050001 and f(r,"max_trafo_pct")<=100.0001 and f(r,"max_line_pct")<=100.0001 and f(r,"pcc_p_kw")>=-1e-5
def good(r):return r["status"]=="CONVERGED" and flag(r["full_lv_feasible"])
def unique(rr):
    m={key(x):x for x in rr};req(len(m)==len(rr),"Duplicate key");return m
def load_queue():
    x=(ANNUAL/"raw_audit/failure_events.csv").read_bytes()
    target="62cd901b1c80ea886b4be062b8b4a885aaf360d1487ff42bfcdb92c0dedf5955"
    matches=[b for b in (x,x.replace(b"\r\n",b"\n"),x.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")) if sha(b)==target]
    req(matches,"Failure queue SHA");r=rows(matches[0]);req(len(r)==893,"Queue count")
    q=unique([v for v in r if f(v,"pv_available_kw")<=1e-9])
    req(len(q)==883,"Night queue");return q
def check_state(r,p,q):
    req(near(r["actual_p_kw"],p) and near(r["q_selected_kvar"],q),"Command parity")
    vs=[f(r,"v_"+h) for h in HOUSES]
    req(near(min(vs),r["min_v_pu"]) and near(max(vs),r["max_v_pu"]),"House extrema")
    req(f(r,"all_lv_min_pu")<=min(vs)+1e-8 and f(r,"all_lv_max_pu")>=max(vs)-1e-8,"LV includes houses")
    req(f(r,"all_lv_min_pu")-1e-8<=f(r,"site_v_pu")<=f(r,"all_lv_max_pu")+1e-8,"LV includes site")
    req(qualified(r)==flag(r["full_lv_feasible"]) and qualified(r,True)==flag(r["house_feasible"]),"Electrical flags")
    req(near(math.hypot(f(r,"pcc_p_kw"),f(r,"pcc_q_kvar")),r["pcc_kva"]),"PCC kVA")
    delta=abs(f(r,"pcc_p_kw")-(f(r,"demand_kw")-p+f(r,"loss_kw")))
    req(delta<=1e-4,"Active balance");return delta
def inspect(label,path,queue):
    job,size,n,np,compact_pin,annual_job,annual_pin=CONFIG[label]
    raw=path.read_bytes();req(len(raw)==size,"Original artifact size "+label)
    compact=(BASE/label/"C1A5_COMPACT_ORIGINAL.zip").read_bytes();req(sha(compact)==compact_pin,"Compact SHA")
    with zipfile.ZipFile(io.BytesIO(compact)) as cz:
        req(cz.testzip() is None,"Compact CRC")
        receipt_raw=cz.read("receipt.json");rec=json.loads(receipt_raw);pins=rec["output_sha256"]
        req(rec["label"]==label and rec["events"]==n and rec["probe_rows"]==np and len(pins)==5,"Receipt")
        prefix="remote-research/c1a-night-p-"+label+"/"
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=[k for k in z.namelist() if not k.endswith("/")]
            req(len(names)==len(set(names)) and set(names)=={prefix+k for k in set(pins)|{"receipt.json"}} and z.testzip() is None,"Raw members/CRC")
            req(z.read(prefix+"receipt.json")==receipt_raw,"Exact receipt")
            files={k:z.read(prefix+k) for k in pins}
            for k,v in files.items():req(sha(v)==pins[k],"Signed member "+k)
            for k in ("events.csv","components.csv","source_signatures.json"):req(files[k]==cz.read(k),"Exact compact member "+k)
    annual_path=ANNUAL/label/("ORIGINAL_JOB_"+str(annual_job)+"_ARTIFACTS.zip")
    ar=annual_path.read_bytes();req(sha(ar)==annual_pin==rec["original_annual_sha256"],"Annual source hash")
    aa={}
    with zipfile.ZipFile(io.BytesIO(ar)) as z:
        prefix="remote-research/c1a-annual-"+label+"/"
        for rf in (1.3,1.6):
            rr=rows(z.read(prefix+"AAC_4_R"+str(round(rf*10))+"_8760.csv"))
            req(len(rr)==8760,"Annual length")
            aa.update({(label,"AAC 4",rf,r["timestamp"]):r for r in rr})
    es,cs,rs=(unique(rows(files[k])) for k in ("events.csv","components.csv","replays.csv"))
    q={k:v for k,v in queue.items() if k[0]==label}
    req(set(es)==set(cs)==set(rs)==set(q) and len(es)==n,"All event keys")
    pr=rows(files["probes.csv"]);req(len(pr)==np,"Probe count")
    gp={k:[] for k in es}
    for r in pr:
        req(key(r) in gp,"Unexpected probe key");gp[key(r)].append(r)
    cap=float(rec["p_ceiling_kw"]);req(near(cap,min(8.,8.610383666211986*math.sqrt(.95)*.95)),"Hardware ceiling")
    max_delta=max_balance=max_bracket=0.;zero_fail=0;converged=0
    for k,e in es.items():
        c=cs[k];r=rs[k];a=aa[k];parent=q[k]
        g=sorted(gp[k],key=lambda x:f(x,"probe_p_kw"));p0=f(parent,"scheduled_p_kw")
        req(1<=len(g)<=64 and len(g)==int(e["probes"]) and len({round(f(x,"probe_p_kw"),12) for x in g})==len(g),"Probe uniqueness/count")
        req(near(g[0]["probe_p_kw"],0) and near(g[-1]["probe_p_kw"],cap),"Domain endpoints")
        for i in range(17):req(any(near(x["probe_p_kw"],cap*i/16) for x in g),"Initial grid coverage")
        for x in [e,c,r]+g:
            req(x["event_id"]==e["event_id"] and near(x["scheduled_p_kw"],p0) and near(x["archived_q_kvar"],0) and near(x["pv_available_kw"],parent["pv_available_kw"]) and near(x["demand_kw"],a["demand_kw"]) and near(x["ceiling_p_kw"],cap),"Frozen event identity")
        for x in g:
            p=f(x,"probe_p_kw");req(0<=p<=cap+1e-8 and near(x["probe_q_kvar"],0),"Night command")
            if x["status"]=="CONVERGED":
                converged+=1;max_balance=max(max_balance,check_state(x,p,0.))
            else:req(x["status"]=="AC_FAILURE" and not good(x),"Failed probe retained")
        replay=[x for x in g if x["phase"]=="ARCHIVED_REPLAY"]
        req(len(replay)==1 and near(replay[0]["probe_p_kw"],p0) and not good(replay[0]),"Archived replay")
        max_balance=max(max_balance,check_state(r,p0,0.))
        delta=max(abs(f(r,t)-f(a,t)) for t in FIELDS);max_delta=max(max_delta,delta)
        req(delta<=1e-7 and near(delta,r["max_delta"]) and not flag(r["full_lv_feasible"]),"Signed annual replay")
        req(all(near(r[t],replay[0][t]) for t in FIELDS),"Replay/probe parity")
        req(near(r["site_v_pu"],parent["site_v_pu"]) and near(r["site_v_pu"],e["original_site_v_pu"]) and near(r["loss_kw"],e["original_loss_kw"]),"Original summary")
        valid=[i for i,x in enumerate(g) if good(x)]
        req(valid and len(valid)==int(e["feasible_samples"]) and valid==list(range(valid[0],valid[-1]+1)),"Single contiguous sampled component")
        req(int(e["sampled_components"])==1 and int(e["unresolved_sample_boundaries"])==0 and int(c["component_id"])==1 and int(c["sample_count"])==len(valid),"Component count")
        lo,hi=valid[0],valid[-1]
        req(near(c["sample_min_p_kw"],g[lo]["probe_p_kw"]) and near(c["sample_max_p_kw"],g[hi]["probe_p_kw"]),"Sample extrema")
        for side,j,i in (("left",lo-1,lo),("right",hi+1,hi)):
            if j<0 or j>=len(g):req(c[side+"_status"]=="DOMAIN_EDGE" and c[side+"_width_kw"]=="","Domain edge")
            else:
                w=abs(f(g[j],"probe_p_kw")-f(g[i],"probe_p_kw"));max_bracket=max(max_bracket,w)
                req(g[j]["status"]=="CONVERGED" and not good(g[j]) and c[side+"_status"]=="INFEASIBLE" and w<=.001000000001 and near(c[side+"_p_kw"],g[j]["probe_p_kw"]) and near(c[side+"_width_kw"],w) and near(e[side+"_bracket_kw"],w),"Boundary bracket")
        best=min((g[i] for i in valid),key=lambda x:(abs(f(x,"probe_p_kw")-p0),f(x,"loss_kw"),f(x,"probe_p_kw")))
        req(near(e["selected_p_kw"],best["probe_p_kw"]) and near(e["selected_site_v_pu"],best["site_v_pu"]) and near(e["selected_loss_kw"],best["loss_kw"]) and near(e["p_adjustment_kw"],f(best,"probe_p_kw")-p0),"Independent witness selection")
        req(near(e["sample_min_p_kw"],c["sample_min_p_kw"]) and near(e["sample_max_p_kw"],c["sample_max_p_kw"]),"Event component parity")
        req(flag(e["zero_feasible"])==good(g[0]) and flag(e["ceiling_feasible"])==good(g[-1]) and e["zero_status"]==g[0]["status"] and e["ceiling_status"]==g[-1]["status"],"Endpoint flags")
        req(int(e["converged"])==sum(x["status"]=="CONVERGED" for x in g),"Event convergence")
        zero_fail+=not good(g[0])
    req(converged==np==rec["converged"] and rec["rescued"]==n and rec["components"]==n and rec["unresolved_sample_boundaries"]==0 and rec["new_LP"]==0,"Receipt aggregate")
    return dict(label=label,job_id=job,artifact_bytes=size,artifact_sha256=sha(raw),signed_members=5,events=n,probes=np,replays=n,zero_output_infeasible=zero_fail,max_replay_delta=max_delta,max_active_balance_kw=max_balance,max_bracket_kw=max_bracket)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference",type=Path,required=True)
    ap.add_argument("--severe",type=Path,required=True)
    ap.add_argument("--outdir",type=Path,required=True)
    ap.add_argument("--publish",action="store_true")
    args=ap.parse_args();req(not args.outdir.exists(),"Fresh output directory required")
    q=load_queue();paths={"PF98_L10":args.reference,"PF95_L16":args.severe}
    reports=[inspect(l,p,q) for l,p in paths.items()]
    req(sum(r["events"] for r in reports)==883 and sum(r["probes"] for r in reports)==24015 and sum(r["zero_output_infeasible"] for r in reports)==46,"Combined counts")
    args.outdir.mkdir(parents=True,exist_ok=False)
    audit=dict(status="C1A5_RAW_AUDIT_PASS",events=883,probes=24015,replays=883,zero_output_infeasible=46,new_AC=0,new_LP=0,jobs=reports)
    (args.outdir/"audit.json").write_text(json.dumps(audit,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if args.publish:
        for r in reports:
            dst=BASE/r["label"]/("ORIGINAL_JOB_"+str(r["job_id"])+"_ARTIFACTS.zip")
            if dst.exists():req(sha(dst.read_bytes())==r["artifact_sha256"],"Conflicting destination")
            else:
                with paths[r["label"]].open("rb") as src,dst.open("xb") as out:shutil.copyfileobj(src,out)
            req(sha(dst.read_bytes())==r["artifact_sha256"],"Publication readback")
    print("C1A5 RAW AUDIT PASS | 24015 probes | 883 replays | 46 zero-output infeasible | zero AC/LP")
if __name__=="__main__":main()
