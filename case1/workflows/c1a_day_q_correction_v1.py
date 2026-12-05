"""C1a.4 exact annual daytime failures: compare legacy and all-LV Q selection at fixed P."""
import base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1a_matched_site_screen_v1 as c
from case1.workflows.c1a_pq_diagnosis_v1 import grid, REPLAY_METRICS
ROOT=c.ROOT
BASE=ROOT/"case1/studies/architecture_comparison/outputs/c1a_annual_fixed_dispatch_2026-12-05"
OUT=ROOT/"remote-research/c1a-day-q"
ARCHIVES={"PF98_L10":(18676015839,"052f573d96b440aedeb70cf51bc0f464c56da7f1f98354816ef4227c5a90e053"),
          "PF95_L16":(18676015840,"f61b7edda333edb47213a9fd0cd8ff491a53fd2005ec475631f6973bbc66c3b3")}
QUEUE_SHA="62cd901b1c80ea886b4be062b8b4a885aaf360d1487ff42bfcdb92c0dedf5955"
def test():
    c.selftest()
    c.require(len(grid(-2,2))==21,"Grid")
    c.require(not c.qualified(.96,1.051,50,20,1),"All LV guard")
    print("C1A4 contracts PASS",flush=True)
def main():
    test()
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner")
    OUT.mkdir(parents=True,exist_ok=False)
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
    from hil_voltvar import HILParams,capability_kvar
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    c.require(ids==c.HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name): return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(c.CASE+"_HEAD_RESERVE_8760.csv")
        sources={label:frame(c.CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv") for pf,lf,label in c.FACTORS}
    c.require(trace.index.equals(e.index) and len(e)==8760 and np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Demand identity")
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        graphs={label:z.read("graph_"+label+".json") for pf,lf,label in c.FACTORS}
    queuepath=BASE/"raw_audit/failure_events.csv"
    # Owner checkout may convert LF/CRLF; require exact authenticated normalized bytes.
    queue,_=c.normalized(queuepath.read_bytes(),QUEUE_SHA)
    d=pd.read_csv(io.BytesIO(queue),parse_dates=["timestamp"])
    keys=["label","conductor","new_route_factor","timestamp"]
    c.require(len(d)==893 and not d.duplicated(keys).any(),"Failure queue")
    fail=d[d.pv_available_kw>1e-9].copy()
    c.require(len(fail)==10 and fail.timestamp.nunique()==8 and fail.conductor.eq("AAC 4").all() and fail.new_route_factor.eq(1.6).all(),"Day event identity")
    rows=[]; replays=[]; summaries=[]
    for pf,lf,label in c.FACTORS:
        job,digest=ARCHIVES[label]
        b=(BASE/label/("ORIGINAL_JOB_"+str(job)+"_ARTIFACTS.zip")).read_bytes()
        c.require(c.sha(b)==digest,"Original annual bytes")
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            prefix="remote-research/c1a-annual-"+label+"/"
            rec=json.loads(z.read(prefix+"receipt.json"))
            for n,h in rec["output_sha256"].items():c.require(c.sha(z.read(prefix+n))==h,"Member "+n)
            annual=pd.read_csv(io.BytesIO(z.read(prefix+"AAC_4_R16_8760.csv")),parse_dates=["timestamp"]).set_index("timestamp")
        c.require(annual.index.equals(e.index) and annual.status.eq("CONVERGED").all(),"Annual identity")
        a=sources[label]
        c.require(a.index.equals(e.index),"Source chronology")
        terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
        g=c.graph_payload(terr);g["factor"]=lf
        c.require(nx.is_tree(terr.graph) and json.dumps(g,sort_keys=True,allow_nan=False).encode()==graphs[label],"Graph parity")
        net,meta=build_net(terr,"head")
        site,line,pars=c.add_site(net,meta,"4",1.6,pp,conductor_params,LV_V_KV)
        c.relocate(net,meta,site)
        for old in fail[fail.label==label].itertuples(index=False):
            t=old.timestamp
            p=float(e.at[t,"inverter_ac_kw"]);pv=float(e.at[t,"pv_dc_available_kw"]);q0=float(a.at[t,"q_selected_kvar"])
            c.require(abs(p-old.scheduled_p_kw)<=c.TOL and abs(pv-old.pv_available_kw)<=c.TOL and abs(q0-old.archived_q_kvar)<=c.TOL,"Frozen input")
            c.checks(p,q0,pv)
            source=annual.loc[t]
            val=c.fixed(net,meta,v6,trace.loc[t],pf,p,q0,pp,site,line)
            delta=max(abs(val[k]-float(source[k])) for k in REPLAY_METRICS)
            c.require(delta<=c.TOL and not val["full_lv_feasible"] and not bool(source.full_lv_feasible),"Annual source replay")
            identity=dict(event_id=len(summaries)+1,label=label,conductor="AAC 4",new_route_factor=1.6,timestamp=str(t),scheduled_p_kw=p,pv_available_kw=pv,archived_q_kvar=q0)
            replays.append(dict(**identity,max_delta=delta,**val))
            legacy=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,p,c.S,pv,c.Q_RATIO,9,"pvbess",pp)
            qlegacy=None
            if legacy["status"]=="CONVERGED":
                qlegacy=float(legacy["q_selected_kvar"])
                c.checks(p,qlegacy,pv)
                lv=c.read_state(net,meta,site,line)
                rows.append(dict(**identity,mode="LEGACY_LOCAL_Q",probe_q_kvar=qlegacy,status="CONVERGED",**lv))
            else:
                rows.append(dict(**identity,mode="LEGACY_LOCAL_Q",probe_q_kvar=None,status="AC_FAILURE",error=legacy["error"],full_lv_feasible=False))
            cap=capability_kvar(p,c.S,c.S,HILParams(q_ratio=c.Q_RATIO))
            qs=sorted(set(grid(-cap,cap)+[q0,0.]+([] if qlegacy is None else [qlegacy])))
            samples=[]
            for q in qs:
                c.checks(p,q,pv)
                try:
                    v=c.fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,site,line)
                    c.require(abs(v["actual_p_kw"]-p)<=c.TOL and abs(v["q_selected_kvar"]-q)<=c.TOL,"Probe command mismatch")
                    r=dict(**identity,mode="ALL_LV_Q_GRID",probe_q_kvar=q,status="CONVERGED",**v)
                except pp.LoadflowNotConverged as exc:
                    r=dict(**identity,mode="ALL_LV_Q_GRID",probe_q_kvar=q,status="AC_FAILURE",error=str(exc),full_lv_feasible=False)
                samples.append(r);rows.append(r)
            good=[r for r in samples if r["full_lv_feasible"]]
            best=min(good,key=lambda r:(abs(r["probe_q_kvar"]-q0),r["loss_kw"],abs(r["probe_q_kvar"]))) if good else None
            # Compare two distinct objectives; neither is a causal controller.
            lowloss=min(good,key=lambda r:(r["loss_kw"],abs(r["probe_q_kvar"]-q0))) if good else None
            summaries.append(dict(**identity,q_cap_kvar=cap,grid_count=len(samples),grid_pass=len(good),
                legacy_status=legacy["status"],legacy_q_kvar=qlegacy,legacy_feasible=bool(lv["full_lv_feasible"]) if qlegacy is not None else False,
                legacy_loss_kw=lv["loss_kw"] if qlegacy is not None else None,baseline_loss_kw=val["loss_kw"],baseline_site_v_pu=val["site_v_pu"],
                nearest_q_kvar=None if best is None else best["probe_q_kvar"],nearest_loss_kw=None if best is None else best["loss_kw"],
                nearest_site_v_pu=None if best is None else best["site_v_pu"],min_loss_q_kvar=None if lowloss is None else lowloss["probe_q_kvar"],
                min_loss_kw=None if lowloss is None else lowloss["loss_kw"],min_loss_site_v_pu=None if lowloss is None else lowloss["site_v_pu"]))
            pd.DataFrame(rows).to_csv(OUT/"probes.csv",index=False)
            pd.DataFrame(replays).to_csv(OUT/"replays.csv",index=False)
            pd.DataFrame(summaries).to_csv(OUT/"events.csv",index=False)
            print("C1A4 event",len(summaries),"complete",flush=True)
    c.require(len(summaries)==10 and len(replays)==10 and len(rows)<=250,"Bounded campaign")
    (OUT/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    receipt=dict(status="C1A4_DAY_Q_COMPLETE",events=10,distinct_timestamps=8,replays=10,probe_rows=len(rows),
        legacy_rescued=sum(x["legacy_feasible"] for x in summaries),all_lv_grid_rescued=sum(x["grid_pass"]>0 for x in summaries),
        new_LP=0,annual_claim=False,queue_sha256=c.sha(queue),source_sha256=c.sha(raw),preflight_sha256=c.sha(pre),
        original_annual_sha256={k:v[1] for k,v in ARCHIVES.items()},
        output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(OUT.iterdir())})
    (OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.iterdir()):z.writestr(f.name,f.read_bytes())
    b=buf.getvalue(); enc=base64.b64encode(b).decode("ascii");chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A4_RECEIPT "+json.dumps(receipt),flush=True)
    print("C1A4_ARCHIVE "+c.sha(b)+" "+str(len(b)),flush=True)
    for i,x in enumerate(chunks):print(f"C1A4_CHUNK {i+1}/{len(chunks)} {x}",flush=True)
if __name__=="__main__":
    if "--selftest" in sys.argv:test()
    else:main()
