"""C1a.2 bounded instantaneous P/Q diagnosis at exact six failed fixed-Q events."""
import base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1a_matched_site_screen_v1 as c
ROOT=c.ROOT
OUT=ROOT/"remote-research/c1a-pq-diagnosis"
SCREEN=ROOT/"case1/studies/architecture_comparison/outputs/c1a_matched_screen_2026-12-05/C1A_ORIGINAL.zip"
SCREEN_SHA="b03e253a29800cb23529efafaeda09d16201fc7deb40c232057b1e66e0980bc7"
REPLAY_METRICS=c.METRICS+("site_v_pu","all_lv_min_pu","all_lv_max_pu","pcc_p_kw","pcc_q_kvar","branch_loss_kw","branch_current_a","root_v_pu","endpoint_v_pu","actual_p_kw","q_selected_kvar")
def grid(a,b,n=21):
    return [a+(b-a)*i/(n-1) for i in range(n)]
def test():
    assert len(grid(0,4))==21 and grid(0,4)[-1]==4
    assert len(grid(-2,2))==21 and abs(grid(-2,2)[10])<1e-12
    assert c.qualified(.95,1.05,100,100,0)
    assert not c.qualified(.97,1.06,50,10,1)
    print("C1A2 synthetic contracts PASS",flush=True)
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
    screen=SCREEN.read_bytes();c.require(c.sha(screen)==SCREEN_SHA,"Sample archive")
    import numpy as np
    import pandas as pd
    import networkx as nx
    import pandapower as pp
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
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
    with zipfile.ZipFile(io.BytesIO(screen)) as z:
        c.require(z.testzip() is None,"Sample CRC")
        rec=json.loads(z.read("receipt.json"))
        for n,h in rec["output_sha256"].items(): c.require(c.sha(z.read(n))==h,"Member "+n)
        d=pd.read_csv(io.BytesIO(z.read("site_hourly.csv")),parse_dates=["timestamp"])
    keys=["label","conductor","new_route_factor","timestamp"]
    c.require(len(d)==360 and not d.duplicated(keys+["mode"]).any() and d.status.eq("CONVERGED").all(),"Sample matrix")
    fail=d[(d["mode"]=="FIXED_HEAD_Q") & (~d.full_lv_feasible)].copy()
    c.require(len(fail)==6 and (~d.full_lv_feasible).sum()==10 and (fail.pv_available_kw<=1e-9).sum()==4,"Failure identity")
    rows=[]; replays=[]; summaries=[]
    for event_id,old in enumerate(fail.itertuples(index=False),1):
        pf,lf,label=next(x for x in c.FACTORS if x[2]==old.label)
        t=old.timestamp
        cond=old.conductor.split(" ",1)[1]
        rf=float(old.new_route_factor)
        p0=float(e.at[t,"inverter_ac_kw"]);pv=float(e.at[t,"pv_dc_available_kw"])
        c.require(abs(p0-old.scheduled_p_kw)<=c.TOL and abs(pv-old.pv_available_kw)<=c.TOL,"Source dispatch identity")
        a=sources[label]
        c.require(a.index.equals(e.index) and abs(float(a.at[t,"q_selected_kvar"])-old.archived_q_kvar)<=c.TOL,"Source Q identity")
        terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
        g=c.graph_payload(terr);g["factor"]=lf
        c.require(nx.is_tree(terr.graph) and json.dumps(g,sort_keys=True,allow_nan=False).encode()==graphs[label],"Graph parity")
        net,meta=build_net(terr,"head")
        site,line,pars=c.add_site(net,meta,cond,rf,pp,conductor_params,LV_V_KV)
        c.relocate(net,meta,site)
        identity=dict(event_id=event_id,label=label,conductor=old.conductor,new_route_factor=rf,timestamp=str(t),scheduled_p_kw=p0,pv_available_kw=pv)
        matched=d[(d.label==label)&(d.conductor==old.conductor)&(d.new_route_factor==rf)&(d.timestamp==t)]
        c.require(len(matched)==2,"Source pair")
        for r in matched.itertuples(index=False):
            val=c.fixed(net,meta,v6,trace.loc[t],pf,p0,float(r.q_selected_kvar),pp,site,line)
            delta=max(abs(val[k]-float(getattr(r,k))) for k in REPLAY_METRICS)
            c.require(delta<=c.TOL and bool(val["full_lv_feasible"])==bool(r.full_lv_feasible),"Source replay")
            replays.append(dict(**identity,mode=r.mode,max_delta=delta,**val))
        cache={}
        def evaluate(p,q,phase):
            k=(round(p,12),round(q,12))
            if k in cache: return cache[k]
            c.checks(p,q,pv)
            try:
                val=c.fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,site,line)
                c.require(abs(val["actual_p_kw"]-p)<=c.TOL and abs(val["q_selected_kvar"]-q)<=c.TOL,"Probe command mismatch")
                res=dict(status="CONVERGED",**val)
            except pp.LoadflowNotConverged as exc:
                res=dict(status="AC_FAILURE",error=str(exc),full_lv_feasible=False)
            row=dict(**identity,phase=phase,probe_p_kw=p,probe_q_kvar=q,**res)
            rows.append(row);cache[k]=row
            return row
        if pv<=1e-9:
            points=[evaluate(p,0.,"NIGHT_P_GRID") for p in grid(0.,p0)]
            good=[r for r in points if r["full_lv_feasible"]]
            best=max(good,key=lambda r:r["probe_p_kw"]) if good else None
            above=None
            if best is not None:
                higher=[r for r in points if r["probe_p_kw"]>best["probe_p_kw"]]
                if higher:
                    hi=min(higher,key=lambda r:r["probe_p_kw"])
                    if hi["status"]=="CONVERGED" and not hi["full_lv_feasible"]:
                        for _ in range(12):
                            if hi["probe_p_kw"]-best["probe_p_kw"]<=.001: break
                            mid=evaluate((hi["probe_p_kw"]+best["probe_p_kw"])/2,0.,"NIGHT_P_BOUNDARY")
                            if mid["status"]!="CONVERGED": break
                            if mid["full_lv_feasible"]: best=mid
                            else: hi=mid
                        above=hi
            summaries.append(dict(**identity,axis="P",grid_pass=len(good),grid_count=len(points),
                max_tested_feasible_p_kw=None if best is None else best["probe_p_kw"],
                scheduled_p_reduction_kw=None if best is None else p0-best["probe_p_kw"],
                feasible_site_v_pu=None if best is None else best["site_v_pu"],
                adjacent_infeasible_p_kw=None if above is None else above["probe_p_kw"],
                adjacent_infeasible_site_v_pu=None if above is None else above["site_v_pu"],
                bracket_width_kw=None if above is None else above["probe_p_kw"]-best["probe_p_kw"]))
        else:
            cap=capability_kvar(p0,c.S,c.S,HILParams(q_ratio=c.Q_RATIO))
            legacy=float(matched[matched["mode"]=="LEGACY_LOCAL_Q"].iloc[0].q_selected_kvar)
            qs=sorted(set(grid(-cap,cap)+[legacy,float(old.archived_q_kvar),0.]))
            points=[evaluate(p0,q,"DAY_Q_GRID") for q in qs]
            good=[r for r in points if r["full_lv_feasible"]]
            best=min(good,key=lambda r:abs(r["probe_q_kvar"]-float(old.archived_q_kvar))) if good else None
            summaries.append(dict(**identity,axis="Q",grid_pass=len(good),grid_count=len(points),
                q_cap_kvar=cap,legacy_q_kvar=legacy,
                min_tested_feasible_q_kvar=min(r["probe_q_kvar"] for r in good) if good else None,
                max_tested_feasible_q_kvar=max(r["probe_q_kvar"] for r in good) if good else None,
                nearest_sampled_feasible_q_kvar=None if best is None else best["probe_q_kvar"],
                feasible_site_v_pu=None if best is None else best["site_v_pu"]))
        pd.DataFrame(rows).to_csv(OUT/"probes.csv",index=False)
        pd.DataFrame(replays).to_csv(OUT/"replays.csv",index=False)
        pd.DataFrame(summaries).to_csv(OUT/"events.csv",index=False)
        print("C1A2 event",event_id,"complete",len(cache),"probes",flush=True)
    c.require(len(replays)==12 and len(summaries)==6 and len(rows)<=180,"Bounded campaign")
    (OUT/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    receipt=dict(status="C1A2_DIAGNOSIS_COMPLETE",events=6,night_events=4,day_events=2,replay_case_hours=12,
        probe_case_hours=len(rows),converged_probes=sum(r["status"]=="CONVERGED" for r in rows),
        feasible_probes=sum(bool(r["full_lv_feasible"]) for r in rows),new_LP=0,annual_claim=False,
        sample_sha256=c.sha(screen),source_sha256=c.sha(raw),preflight_sha256=c.sha(pre),
        output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(OUT.iterdir())})
    (OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.iterdir()): z.writestr(f.name,f.read_bytes())
    b=buf.getvalue(); enc=base64.b64encode(b).decode("ascii"); chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A2_RECEIPT "+json.dumps(receipt),flush=True)
    print("C1A2_ARCHIVE "+c.sha(b)+" "+str(len(b)),flush=True)
    for i,x in enumerate(chunks): print(f"C1A2_CHUNK {i+1}/{len(chunks)} {x}",flush=True)
if __name__=="__main__":
    if "--selftest" in sys.argv: test()
    else: main()
