"""C1a.5: sampled full-LV nighttime P regions at exact failed annual keys. No LP."""
import argparse, base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1a_matched_site_screen_v1 as c
from case1.workflows.c1a_pq_diagnosis_v1 import grid, REPLAY_METRICS
from case1.workflows.c1a_day_q_correction_v1 import BASE, ARCHIVES, QUEUE_SHA
ROOT=c.ROOT
DAY=ROOT/"case1/studies/architecture_comparison/outputs/c1a_day_q_correction_2026-12-05"
DAY_SHA="34a923a44176bb45b62e0e94da3bb70a205d9c391a2b1e82bc8c4300a2b33afc"
AUDIT_SHA="726cab23ea6d818261b5279fd05c243a4fbb833461592612e9b63e798468cd12"
EXPECTED={"PF98_L10":{1.3:66,1.6:452},"PF95_L16":{1.3:33,1.6:332}}
N=17
EPS=.001
LIMIT=64

def good(r):
    return r["status"]=="CONVERGED" and bool(r["full_lv_feasible"])

def regions(points):
    """Contiguous runs of successful sampled witnesses, NOT continuous certificates."""
    seq=sorted(points,key=lambda r:r["probe_p_kw"])
    out=[]
    i=0
    while i<len(seq):
        if not good(seq[i]):
            i+=1
            continue
        j=i
        while j+1<len(seq) and good(seq[j+1]):
            j+=1
        left=seq[i-1] if i>0 else None
        right=seq[j+1] if j+1<len(seq) else None
        a,b=seq[i],seq[j]
        def edge(r):
            return "DOMAIN_EDGE" if r is None else ("NONCONVERGENT" if r["status"]!="CONVERGED" else "INFEASIBLE")
        out.append(dict(sample_min_p_kw=a["probe_p_kw"],sample_max_p_kw=b["probe_p_kw"],sample_count=j-i+1,
            left_p_kw=None if left is None else left["probe_p_kw"],left_status=edge(left),
            left_width_kw=None if left is None else a["probe_p_kw"]-left["probe_p_kw"],
            right_p_kw=None if right is None else right["probe_p_kw"],right_status=edge(right),
            right_width_kw=None if right is None else right["probe_p_kw"]-b["probe_p_kw"]))
        i=j+1
    return out

def test():
    c.selftest()
    c.require(len(grid(0.,8.,N))==17 and LIMIT==64,"Probe contract")
    x=[dict(probe_p_kw=float(i),status="CONVERGED",full_lv_feasible=i in (1,2,4)) for i in range(6)]
    rr=regions(x)
    c.require(len(rr)==2 and rr[0]["sample_min_p_kw"]==1 and rr[0]["sample_max_p_kw"]==2 and rr[1]["sample_min_p_kw"]==4,"Disjoint sample region test")
    c.require(rr[0]["left_status"]=="INFEASIBLE" and rr[1]["right_status"]=="INFEASIBLE","Two boundary test")
    x[3]["status"]="AC_FAILURE"
    c.require(regions(x)[0]["right_status"]=="NONCONVERGENT","Nonconvergence retained")
    c.require(not regions([x[0]]) and regions([x[1]])[0]["left_status"]=="DOMAIN_EDGE","Empty/edge region")
    print("C1A5 contracts PASS",flush=True)

def main(label):
    test()
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner")
    OUT=ROOT/"remote-research"/("c1a-night-p-"+label)
    OUT.mkdir(parents=True,exist_ok=False)
    pf,lf,_=next(x for x in c.FACTORS if x[2]==label)
    raw=c.verify(c.DEST)
    signatures=[]
    for rel,expected in c.PINS.items():
        path=ROOT/rel
        blob=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
        _,bm=c.normalized(blob,expected)
        before=path.read_bytes()
        exact,mode=c.normalized(before,expected)
        if before!=exact: path.write_bytes(exact)
        c.require(c.sha(path.read_bytes())==expected,"Source pin "+rel)
        signatures.append(dict(path=rel,expected=expected,blob_mode=bm,checkout_mode=mode))
    pre=c.PRE.read_bytes();c.require(c.sha(pre)==c.PRE_SHA,"Baseline archive")
    import numpy as np
    import pandas as pd
    import networkx as nx
    import pandapower as pp
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    # Initialize the signed legacy module context before importing its network helpers.
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net,LV_V_KV
    from epm_topology import conductor_params
    import model
    c.require(str(ROOT/"case1/studies/pypsa_joint_optimization_v1/model.py").lower()==str(__import__('pathlib').Path(model.__file__).resolve()).lower(),"Signed efficiency module")
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    c.require(ids==c.HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name): return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(c.CASE+"_HEAD_RESERVE_8760.csv")
        sources={label:frame(c.CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv") for pf,lf,label in c.FACTORS}
    c.require(trace.index.equals(e.index) and len(e)==8760 and np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Demand identity")
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        graphs={label:z.read("graph_"+label+".json") for pf,lf,label in c.FACTORS}

    day=DAY/"C1A4_ORIGINAL.zip"
    c.require(c.sha(day.read_bytes())==DAY_SHA,"Qualified daytime archive")
    ab,_=c.normalized((DAY/"audit.json").read_bytes(),AUDIT_SHA)
    audit=json.loads(ab)
    c.require(audit["status"]=="PASS" and audit["archive_sha256"]==DAY_SHA and audit["legacy_rescued"]==10 and audit["site_aware_rescued"]==10,"Daytime audit gate")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        report=json.loads(z.read("remote-research/A1_HEAD_RESERVE_ANNUAL_REPORT.json"))
    hw=[x for x in report["energy_results"] if x["case"]==c.CASE]
    c.require(len(hw)==1,"Exact fixed hardware")
    hw=hw[0]
    bat=float(hw["battery_power_dc_kw"]);inv=float(hw["inverter_kva"])
    c.require(hw["pv_panels"]==27 and hw["battery_modules"]==5 and inv==c.S and abs(bat-8.610383666211986)<c.TOL,"Fixed hardware identity")
    # BAT_DISCHARGE p_nom is storage-side input; DC output includes ETA_BAT.
    ceiling=min(inv,bat*float(model.ETA_BAT)*float(model.ETA_INV))
    c.require(0<ceiling<=c.S and abs(float(model.ETA_BAT)-math.sqrt(.95))<1e-12 and abs(float(model.ETA_INV)-.95)<1e-12,"Signed conversion limits")
    queue,_=c.normalized((BASE/"raw_audit/failure_events.csv").read_bytes(),QUEUE_SHA)
    d=pd.read_csv(io.BytesIO(queue),parse_dates=["timestamp"])
    keys=["label","conductor","new_route_factor","timestamp"]
    c.require(len(d)==893 and not d.duplicated(keys).any(),"Failure queue")
    fail=d[d.pv_available_kw<=1e-9].copy()
    c.require(len(fail)==883 and fail.timestamp.nunique()==452 and fail.conductor.eq("AAC 4").all() and fail.archived_q_kvar.abs().max()<=1e-9,"Night event identity")
    c.require(fail.timestamp.dt.hour.isin([18,19,20,21]).all(),"Frozen night times")
    subset=fail[fail.label==label]
    c.require(subset.groupby("new_route_factor").size().to_dict()==EXPECTED[label],"Configuration coverage")
    a=sources[label]
    c.require(a.index.equals(e.index) and a.status.eq("CONVERGED").all(),"Source chronology")
    terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
    g=c.graph_payload(terr);g["factor"]=lf
    c.require(nx.is_tree(terr.graph) and json.dumps(g,sort_keys=True,allow_nan=False).encode()==graphs[label],"Graph parity")
    job,digest=ARCHIVES[label]
    raw_annual=(BASE/label/("ORIGINAL_JOB_"+str(job)+"_ARTIFACTS.zip")).read_bytes()
    c.require(c.sha(raw_annual)==digest,"Original annual bytes")
    annuals={}
    with zipfile.ZipFile(io.BytesIO(raw_annual)) as z:
        prefix="remote-research/c1a-annual-"+label+"/"
        c.require(z.testzip() is None,"Annual CRC")
        rec=json.loads(z.read(prefix+"receipt.json"))
        for n,h in rec["output_sha256"].items():
            c.require(c.sha(z.read(prefix+n))==h,"Member "+n)
        for rf in EXPECTED[label]:
            annual=pd.read_csv(io.BytesIO(z.read(prefix+"AAC_4_R"+str(round(rf*10))+"_8760.csv")),parse_dates=["timestamp"]).set_index("timestamp")
            c.require(annual.index.equals(e.index) and annual.status.eq("CONVERGED").all(),"Annual identity")
            annuals[rf]=annual
    rows=[]; replays=[]; summaries=[]; components=[]
    for rf in EXPECTED[label]:
        net,meta=build_net(terr,"head")
        site,line,pars=c.add_site(net,meta,"4",rf,pp,conductor_params,LV_V_KV)
        c.relocate(net,meta,site)
        for old in subset[subset.new_route_factor==rf].itertuples(index=False):
            t=old.timestamp
            p0=float(e.at[t,"inverter_ac_kw"]);pv=float(e.at[t,"pv_dc_available_kw"]);q0=float(a.at[t,"q_selected_kvar"])
            c.require(abs(p0-old.scheduled_p_kw)<=c.TOL and abs(pv-old.pv_available_kw)<=c.TOL and abs(q0-old.archived_q_kvar)<=c.TOL and abs(q0)<=1e-9 and pv<=1e-9 and 0<=p0<=ceiling+c.TOL,"Frozen input and ceiling")
            source=annuals[rf].loc[t]
            val=c.fixed(net,meta,v6,trace.loc[t],pf,p0,q0,pp,site,line)
            delta=max(abs(val[k]-float(source[k])) for k in REPLAY_METRICS)
            c.require(delta<=c.TOL and not val["full_lv_feasible"] and not bool(source.full_lv_feasible),"Annual source replay")
            identity=dict(event_id=len(summaries)+1,label=label,conductor="AAC 4",new_route_factor=rf,timestamp=str(t),scheduled_p_kw=p0,pv_available_kw=pv,archived_q_kvar=q0,demand_kw=float(trace.loc[t].sum()),ceiling_p_kw=ceiling)
            replays.append(dict(**identity,max_delta=delta,**val))
            first=dict(**identity,phase="ARCHIVED_REPLAY",probe_p_kw=p0,probe_q_kvar=q0,status="CONVERGED",**val)
            cache={round(p0,12):first}
            rows.append(first)
            def evaluate(p,phase):
                k=round(float(p),12)
                if k in cache: return cache[k]
                if len(cache)>=LIMIT: return None
                c.require(0<=p<=ceiling+c.TOL,"Physical P ceiling")
                c.checks(p,0.,pv)
                try:
                    v=c.fixed(net,meta,v6,trace.loc[t],pf,p,0.,pp,site,line)
                    c.require(abs(v["actual_p_kw"]-p)<=c.TOL and abs(v["q_selected_kvar"])<=c.TOL,"Probe command mismatch")
                    r=dict(**identity,phase=phase,probe_p_kw=p,probe_q_kvar=0.,status="CONVERGED",**v)
                except pp.LoadflowNotConverged as exc:
                    r=dict(**identity,phase=phase,probe_p_kw=p,probe_q_kvar=0.,status="AC_FAILURE",error=str(exc),full_lv_feasible=False,house_feasible=False)
                cache[k]=r;rows.append(r)
                return r
            for p in grid(0.,ceiling,N): evaluate(p,"P_GRID")
            initial=sorted(cache.values(),key=lambda r:r["probe_p_kw"])
            for left,right in zip(initial,initial[1:]):
                if left["status"]!="CONVERGED" or right["status"]!="CONVERGED" or good(left)==good(right): continue
                while right["probe_p_kw"]-left["probe_p_kw"]>EPS:
                    mid=evaluate((left["probe_p_kw"]+right["probe_p_kw"])/2,"P_BOUNDARY")
                    if mid is None or mid["status"]!="CONVERGED": break
                    if good(mid)==good(left): left=mid
                    else: right=mid
            rr=regions(cache.values())
            for i,r in enumerate(rr,1):
                components.append(dict(**identity,component_id=i,**r))
            candidates=[r for r in cache.values() if good(r)]
            best=min(candidates,key=lambda r:(abs(r["probe_p_kw"]-p0),r["loss_kw"],r["probe_p_kw"])) if candidates else None
            chosen=next((r for r in rr if r["sample_min_p_kw"]<=best["probe_p_kw"]<=r["sample_max_p_kw"]),None) if best is not None else None
            unresolved=sum(1 for r in rr for side in ("left","right") if r[side+"_status"]=="NONCONVERGENT" or (r[side+"_width_kw"] is not None and r[side+"_width_kw"]>EPS+1e-12))
            zero=cache[0.]
            top=cache[round(ceiling,12)]
            summaries.append(dict(**identity,probes=len(cache),converged=sum(r["status"]=="CONVERGED" for r in cache.values()),feasible_samples=len(candidates),
                sampled_components=len(rr),unresolved_sample_boundaries=unresolved,zero_status=zero["status"],zero_feasible=good(zero),ceiling_status=top["status"],ceiling_feasible=good(top),
                original_site_v_pu=val["site_v_pu"],original_loss_kw=val["loss_kw"],
                selected_p_kw=None if best is None else best["probe_p_kw"],p_adjustment_kw=None if best is None else best["probe_p_kw"]-p0,
                selected_site_v_pu=None if best is None else best["site_v_pu"],selected_loss_kw=None if best is None else best["loss_kw"],
                sample_min_p_kw=None if chosen is None else chosen["sample_min_p_kw"],sample_max_p_kw=None if chosen is None else chosen["sample_max_p_kw"],
                left_bracket_kw=None if chosen is None else chosen["left_width_kw"],right_bracket_kw=None if chosen is None else chosen["right_width_kw"]))
            if len(summaries)%25==0 or len(summaries)==len(subset):
                pd.DataFrame(rows).to_csv(OUT/"probes.csv",index=False)
                pd.DataFrame(replays).to_csv(OUT/"replays.csv",index=False)
                pd.DataFrame(summaries).to_csv(OUT/"events.csv",index=False)
                pd.DataFrame(components,columns=list(identity)+["component_id","sample_min_p_kw","sample_max_p_kw","sample_count","left_p_kw","left_status","left_width_kw","right_p_kw","right_status","right_width_kw"]).to_csv(OUT/"components.csv",index=False)
                print("C1A5 progress",label,len(summaries),len(subset),len(rows),flush=True)
    c.require(len(summaries)==len(subset)==len(replays) and len(rows)<=LIMIT*len(subset),"Bounded campaign")
    (OUT/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    receipt=dict(status="C1A5_NIGHT_P_COMPLETE",label=label,events=len(summaries),replays=len(replays),probe_rows=len(rows),converged=sum(r["status"]=="CONVERGED" for r in rows),
        rescued=sum(x["feasible_samples"]>0 for x in summaries),no_feasible_sample=sum(x["feasible_samples"]==0 for x in summaries),
        unresolved_sample_boundaries=sum(x["unresolved_sample_boundaries"] for x in summaries),components=len(components),
        hardware=hw["case"],battery_power_dc_kw=bat,inverter_kva=inv,eta_bat=float(model.ETA_BAT),eta_inv=float(model.ETA_INV),p_ceiling_kw=ceiling,
        new_LP=0,annual_claim=False,continuous_interval_claim=False,queue_sha256=c.sha(queue),source_sha256=c.sha(raw),preflight_sha256=c.sha(pre),
        original_annual_sha256=digest,day_archive_sha256=DAY_SHA,day_audit_sha256=AUDIT_SHA,
        output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(OUT.iterdir())})
    (OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    # Compact trace evidence is not a substitute for complete signed original job artifacts.
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for n in ("events.csv","components.csv","receipt.json","source_signatures.json"): z.writestr(n,(OUT/n).read_bytes())
    b=buf.getvalue();enc=base64.b64encode(b).decode("ascii");chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A5_RECEIPT "+json.dumps(receipt),flush=True)
    print("C1A5_ARCHIVE "+c.sha(b)+" "+str(len(b)),flush=True)
    for i,x in enumerate(chunks): print(f"C1A5_CHUNK {i+1}/{len(chunks)} {x}",flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label",choices=list(EXPECTED))
    parser.add_argument("--selftest",action="store_true")
    args=parser.parse_args()
    if args.selftest: test()
    else:
        if args.label is None: parser.error("--label required")
        main(args.label)
