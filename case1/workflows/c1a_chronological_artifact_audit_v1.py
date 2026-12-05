"""Independent C1a.6 stored-evidence audit; standard library, zero AC/LP."""
import argparse, csv, datetime as dt, io, json, math, shutil, zipfile
from pathlib import Path
from case1.workflows.c1a_night_p_artifact_audit_v1 import req, sha, rows, f, flag, qualified, check_state, FIELDS
from case1.workflows.c1_reference_user_artifact_v1 import DEST as HEAD, ARCHIVE_SHA256 as HEAD_SHA
ROOT=Path(__file__).resolve().parents[2]
STUDY=ROOT/"case1/studies/architecture_comparison/outputs"
BASE=STUDY/"c1a_chronological_redispatch_2026-12-05"
ANNUAL=STUDY/"c1a_annual_fixed_dispatch_2026-12-05"
NIGHT=STUDY/"c1a_night_p_region_2026-12-05"
DAY=STUDY/"c1a_day_q_correction_2026-12-05/C1A4_ORIGINAL.zip"
CASE="A1_94022_min_cost_ref"
CLOCK=[(dt.datetime(2025,1,1)+dt.timedelta(hours=i)).isoformat(sep=" ") for i in range(8760)]
CFG={
"PF98_L10":(18678264128,5177514,"5bb648c4ab22dbc57ab6b5f4a14538d15fb43faafa3477c31087259f09079dcd",18676015839,"052f573d96b440aedeb70cf51bc0f464c56da7f1f98354816ef4227c5a90e053",18677784588,"67c5fbbf8b26c1853d07e262e27cad1624cd8540b3606346f679e5dacb594edd"),
"PF95_L16":(18678264129,5172749,"359aed1e1083ddb22b041148e8f7e3d0708584e55bbea9657e0adf4e5a6702db",18676015840,"f61b7edda333edb47213a9fd0cd8ff491a53fd2005ec475631f6973bbc66c3b3",18677784589,"6c934549a1dc5da2f986b8e79ab716a33950598b09801e9eb570c636064e6e38")}
ETA=math.sqrt(.95)
INV=.95
BAT=8.610383666211986

def eq(a,b,t=1e-7,msg="Numeric parity"):
    req(abs(float(a)-float(b))<=t,msg)

def pin(path,digest):
    b=path.read_bytes();req(sha(b)==digest,"SHA "+str(path));return b

def signed(raw,prefix):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[k for k in z.namelist() if not k.endswith("/")]
        req(len(names)==len(set(names)) and z.testzip() is None,"CRC and unique members")
        rb=z.read(prefix+"receipt.json");r=json.loads(rb)
        req(set(names)=={prefix+k for k in set(r["output_sha256"])|{"receipt.json"}},"Archive members")
        d={k:z.read(prefix+k) for k in r["output_sha256"]}
        for k,b in d.items():req(sha(b)==r["output_sha256"][k],"Signed "+k)
    return rb,r,d

def year(data,key):
    r=rows(data);req([x[key] for x in r]==CLOCK,"Complete 2025 chronology "+key);return r

def index(data,key="timestamp"):
    r=rows(data);m={x[key]:x for x in r};req(len(m)==len(r),"Duplicate timestamp");return m

def total(rr,k):return math.fsum(f(r,k) for r in rr)

def audit_case(label,rf,src,head_ac,old,e,a,targets,night,day,failures,s):
    req(set(targets)=={r["timestamp"] for r in old if not flag(r["full_lv_feasible"])},"Original failure keys")
    req(set(targets)==set(night)|set(day) and not set(night)&set(day),"Target source keys")
    for ts,r in targets.items():
        p=f(r,"original_p_kw")
        if ts in night:
            x=night[ts];req(r["kind"]=="SAMPLED_NIGHT_P","Night target kind")
            eq(r["lo_kw"],x["sample_min_p_kw"],1e-10);eq(r["hi_kw"],x["sample_max_p_kw"],1e-10)
            eq(p,x["scheduled_p_kw"]);req(r["day_q_kvar"]=="","Night Q field")
        else:
            x=day[ts];req(r["kind"]=="EXACT_DAY_P_Q_WITNESS","Day target kind")
            eq(p,x["scheduled_p_kw"]);eq(r["lo_kw"],p);eq(r["hi_kw"],p);eq(r["day_q_kvar"],x["nearest_q_kvar"])
    max_ac=max_dc=max_soc=max_pf=max_replay=0.
    replay=changed_p=changed_q=rescued=old_fail=new_fail=house_pass=full_pass=0
    failed=[]
    for i,(orig,h,b,x,y) in enumerate(zip(src,head_ac,old,e,a)):
        ts=CLOCK[i];dem=f(x,"demand_kw");pv=f(x,"pv_dc_available_kw");p=f(x,"inverter_ac_kw")
        q=f(y,"scheduled_q_kvar");p0=f(orig,"inverter_ac_kw");q0=f(h,"q_selected_kvar")
        for r in (orig,b,y):eq(dem,r["demand_kw"])
        eq(pv,orig["pv_dc_available_kw"]);eq(pv,b["pv_available_kw"]);eq(pv,y["pv_available_kw"])
        eq(p,y["scheduled_p_kw"]);eq(p0,y["original_p_kw"]);eq(p0,b["scheduled_p_kw"]);eq(q0,b["archived_q_kvar"]);eq(q0,y["original_q_kvar"])
        eq(x["unserved_kw"],0,1e-6);eq(x["grid_export_kw"],0,1e-6)
        imp=f(x,"grid_import_kw");gen=f(x,"pv_dc_generated_kw");ch=f(x,"battery_charge_dc_kw");dis=f(x,"battery_discharge_dc_kw");soc=f(x,"battery_soc_usable_kwh")
        req(imp>=-1e-6 and 0-1e-7<=p<=8+1e-7 and -1e-6<=gen<=pv+1e-6,"Energy bounds")
        req(-1e-6<=ch<=BAT+1e-5 and -1e-6<=dis<=BAT*ETA+1e-5 and not(ch>1e-6 and dis>1e-6) and ch<=gen+1e-6,"Battery power/no grid charge")
        req(1.145-1e-5<=soc<=21.625+1e-5,"Physical SOC")
        ra=abs(p+imp+f(x,"unserved_kw")-f(x,"grid_export_kw")-dem)
        rd=abs(gen+dis-ch-p/INV)
        rs=abs(soc-f(e[i-1],"battery_soc_usable_kwh")-ETA*ch+dis/ETA)
        req(max(ra,rd,rs)<=1e-5,"Energy balances")
        max_ac=max(max_ac,ra);max_dc=max(max_dc,rd);max_soc=max(max_soc,rs)
        eq(x["curtailed_pv_dc_kw"],max(0.,pv-gen),1e-7)
        req(math.hypot(imp,dem*math.sqrt(1/.98**2-1))<=5.001,"Original energy transformer proxy")
        target=targets.get(ts);req(flag(y["target"])==bool(target),"Target flag")
        if target:
            eq(p0,target["original_p_kw"])
            req(f(target,"lo_kw")-1e-6<=p<=f(target,"hi_kw")+1e-6,"Chronological P corridor")
        cap=min(2.,math.sqrt(max(0.,64-p*p)))
        expq=0. if pv<=1e-9 else (f(target,"day_q_kvar") if target and target["kind"]=="EXACT_DAY_P_Q_WITNESS" else max(-cap,min(cap,q0)))
        eq(q,expq,1e-7,"Q convention")
        req(abs(q)<=2.000001 and math.hypot(p,q)<=8.000001 and (pv>1e-9 or abs(q)<=1e-9),"Inverter capability")
        req(y["status"]==b["status"]=="CONVERGED","Converged original/corrected")
        max_pf=max(max_pf,check_state(y,p,q))
        old_ok=flag(b["full_lv_feasible"]);new_ok=flag(y["full_lv_feasible"])
        req(old_ok==qualified(b) and flag(y["original_full_lv_feasible"])==old_ok,"Baseline flag")
        full_pass+=new_ok;house_pass+=flag(y["house_feasible"]);old_fail+=not old_ok
        rescued+=(not old_ok and new_ok);new_fail+=(old_ok and not new_ok)
        changed_p+=abs(p-p0)>1e-6;changed_q+=abs(q-q0)>1e-6
        if not new_ok:failed.append(y)
        same=abs(p-f(b,"scheduled_p_kw"))<=1e-9 and abs(q-f(b,"archived_q_kvar"))<=1e-9
        req(flag(y["unchanged_replay"])==same,"Replay key")
        if same:
            delta=max(abs(f(y,k)-f(b,k)) for k in FIELDS)
            eq(delta,y["replay_delta"],1e-12);req(delta<=1e-7 and new_ok==old_ok,"Unchanged AC replay")
            replay+=1;max_replay=max(max_replay,delta)
        else:req(y["replay_delta"]=="","Non-replay delta")
    req(failed==failures,"Exact failure rows")
    for k,v in dict(converged=8760,full_lv_pass=full_pass,house_pass=house_pass,old_failures=old_fail,rescued=rescued,new_failures=new_fail,unresolved_targets=sum(flag(r["target"]) for r in failed),changed_p_hours=changed_p,changed_q_hours=changed_q,unchanged_replays=replay).items():
        req(s[k]==v,"Summary count "+k)
    for k,col,fn in [("min_lv","all_lv_min_pu",min),("max_lv","all_lv_max_pu",max),("min_site","site_v_pu",min),("max_site","site_v_pu",max),("max_trafo","max_trafo_pct",max),("max_line","max_line_pct",max),("min_pcc_kw","pcc_p_kw",min)]:
        eq(s[k],fn(f(r,col) for r in a))
    for k,v in dict(losses_kwh=total(a,"loss_kw"),baseline_losses_kwh=total(old,"loss_kw"),pcc_import_kwh=math.fsum(max(0.,f(r,"pcc_p_kw")) for r in a),baseline_pcc_import_kwh=math.fsum(max(0.,f(r,"pcc_p_kw")) for r in old)).items():eq(s[k],v,1e-6,k)
    for r,key in ((src,"baseline_energy"),(e,"redispatch_energy")):
        k=s[key]
        for akey,col in (("import_kwh","grid_import_kw"),("curtail_dc_kwh","curtailed_pv_dc_kw"),("battery_charge_dc_kwh","battery_charge_dc_kw"),("battery_discharge_dc_kwh","battery_discharge_dc_kw")):eq(k[akey],total(r,col),1e-6,akey)
        eq(k["soc_min_kwh"],min(f(z,"battery_soc_usable_kwh") for z in r));eq(k["soc_max_kwh"],max(f(z,"battery_soc_usable_kwh") for z in r))
        eq(k["self_sufficiency_pct"],100*(1-total(r,"grid_import_kw")/total(r,"demand_kw")))
    eq(s["max_replay_delta"],max_replay,1e-12);eq(s["max_ac_balance_kw"],max_pf,1e-9)
    eq(s["ac_residual_kw"],max_ac,1e-10);eq(s["dc_residual_kw"],max_dc,1e-10);eq(s["soc_residual_kwh"],max_soc,1e-10)
    eq(s["energy_annual_total_usd"],s["energy_annual_equipment_usd"]+.29*total(e,"grid_import_kw"),1e-6)
    return dict(label=label,route_factor=rf,energy_rows=8760,ac_rows=8760,targets=len(targets),rescued=rescued,new_failures=new_fail,house_pass=house_pass,full_lv_pass=full_pass,unchanged_replays=replay,max_replay_delta=max_replay,max_active_balance_kw=max_pf,max_energy_ac_kw=max_ac,max_energy_dc_kw=max_dc,max_soc_kwh=max_soc)

def inspect(label,path,head,day_all):
    job,size,compact_sha,old_job,old_sha,night_job,night_sha=CFG[label]
    raw=path.read_bytes();req(len(raw)==size,"Original job byte size")
    compact=pin(BASE/label/"C1A6_COMPACT_ORIGINAL.zip",compact_sha)
    with zipfile.ZipFile(io.BytesIO(compact)) as cz:
        req(cz.testzip() is None,"Compact CRC")
        rb0=cz.read("receipt.json")
        rb,rec,files=signed(raw,"remote-research/c1a-redispatch-"+label+"/")
        req(rb==rb0 and rec["label"]==label and len(files)==11 and len(rec["raw_files"])==4,"Receipt/member identity")
        for k in cz.namelist():
            if k!="receipt.json":req(cz.read(k)==files[k],"Exact compact member "+k)
    req(rec["new_AC"]==17520 and rec["new_LP"]==2 and rec["source_sha256"]==HEAD_SHA and rec["annual_sha256"]==old_sha and rec["night_sha256"]==night_sha,"Source identity")
    _,_,olds=signed(pin(ANNUAL/label/("ORIGINAL_JOB_"+str(old_job)+"_ARTIFACTS.zip"),old_sha),"remote-research/c1a-annual-"+label+"/")
    _,_,nights=signed(pin(NIGHT/label/("ORIGINAL_JOB_"+str(night_job)+"_ARTIFACTS.zip"),night_sha),"remote-research/c1a-night-p-"+label+"/")
    with zipfile.ZipFile(io.BytesIO(head)) as hz:
        src=year(hz.read("remote-research/"+CASE+"_HEAD_RESERVE_8760.csv"),"timestamp_lst")
        ha=year(hz.read("remote-research/"+CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv"),"timestamp_lst")
    reports=[]
    for s in rec["summaries"]:
        rf=s["new_route_factor"];name="AAC_4_R"+str(round(rf*10))
        old=year(olds[name+"_8760.csv"],"timestamp");e=year(files[name+"_energy.csv"],"timestamp_lst");a=year(files[name+"_ac.csv"],"timestamp")
        t=index(files[name+"_targets.csv"])
        n={r["timestamp"]:r for r in rows(nights["events.csv"]) if f(r,"new_route_factor")==rf}
        d={r["timestamp"]:r for r in day_all if r["label"]==label and f(r,"new_route_factor")==rf}
        reports.append(audit_case(label,rf,src,ha,old,e,a,t,n,d,rows(files[name+"_failures.csv"]),s))
    req(len(reports)==2,"Config count")
    return dict(label=label,job_id=job,artifact_bytes=size,artifact_sha256=sha(raw),signed_members=11,configurations=reports)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference",type=Path,required=True);ap.add_argument("--severe",type=Path,required=True)
    ap.add_argument("--outdir",type=Path,required=True);ap.add_argument("--publish",action="store_true")
    args=ap.parse_args();req(not args.outdir.exists(),"Fresh output directory")
    head=pin(HEAD,HEAD_SHA)
    with zipfile.ZipFile(io.BytesIO(pin(DAY,"34a923a44176bb45b62e0e94da3bb70a205d9c391a2b1e82bc8c4300a2b33afc"))) as dz:
        day=rows(dz.read("events.csv"))
    paths={"PF98_L10":args.reference,"PF95_L16":args.severe}
    jobs=[inspect(l,p,head,day) for l,p in paths.items()]
    rr=[r for j in jobs for r in j["configurations"]]
    result=dict(status="C1A6_RAW_AUDIT_PASS",energy_rows=sum(r["energy_rows"] for r in rr),ac_rows=sum(r["ac_rows"] for r in rr),targets=sum(r["targets"] for r in rr),rescued=sum(r["rescued"] for r in rr),new_failures=sum(r["new_failures"] for r in rr),new_AC=0,new_LP=0,jobs=jobs)
    req(result["energy_rows"]==result["ac_rows"]==35040 and result["targets"]==result["rescued"]==893 and result["new_failures"]==33,"Combined totals")
    args.outdir.mkdir(parents=True,exist_ok=False)
    (args.outdir/"audit.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if args.publish:
        for j in jobs:
            dst=BASE/j["label"]/("ORIGINAL_JOB_"+str(j["job_id"])+"_ARTIFACTS.zip")
            if dst.exists():req(sha(dst.read_bytes())==j["artifact_sha256"],"Conflicting destination")
            else:
                with paths[j["label"]].open("rb") as src,dst.open("xb") as out:shutil.copyfileobj(src,out)
            req(sha(dst.read_bytes())==j["artifact_sha256"],"Exact publication")
    print("C1A6 RAW AUDIT PASS | 35040 energy rows | 35040 AC rows | 893 rescued | 33 new failures | zero AC/LP")
if __name__=="__main__":main()
