"""C1a.3 matched annual fixed P/head Q comparison; no new LP or causal controller claim."""
import argparse, base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1a_matched_site_screen_v1 as c
ROOT=c.ROOT
SCREEN=ROOT/"case1/studies/architecture_comparison/outputs/c1a_matched_screen_2026-12-05/C1A_ORIGINAL.zip"
SCREEN_SHA="b03e253a29800cb23529efafaeda09d16201fc7deb40c232057b1e66e0980bc7"
DIAG=ROOT/"case1/studies/architecture_comparison/outputs/c1a_pq_diagnosis_2026-12-05/C1A2_ORIGINAL.zip"
DIAG_SHA="e5f32c0d1485eba39bf83fae6d19d60eb74d73213d7ce5c505ae21de10edce17"
DESIGNS=tuple((cond,rf) for cond in c.CONDUCTORS for rf in c.ROUTES if cond=="4" or rf!=1.3)
REPLAY_METRICS=c.METRICS+("site_v_pu","all_lv_min_pu","all_lv_max_pu","pcc_p_kw","pcc_q_kvar","branch_loss_kw","branch_current_a","root_v_pu","endpoint_v_pu","actual_p_kw","q_selected_kvar")
def test():
    c.selftest()
    c.require(len(DESIGNS)==7 and len(set(DESIGNS))==7 and ("4",1.3) in DESIGNS,"Design coverage")
    c.require(all((cond,rf) in DESIGNS for cond in c.CONDUCTORS for rf in (1.,1.6)),"Endpoint coverage")
    print("C1A3 synthetic contracts PASS",flush=True)
def main(label):
    test()
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner")
    out=ROOT/"remote-research"/("c1a-annual-"+label)
    out.mkdir(parents=True,exist_ok=False)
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
    screen=SCREEN.read_bytes();c.require(c.sha(screen)==SCREEN_SHA,"Sample archive")
    diag=DIAG.read_bytes();c.require(c.sha(diag)==DIAG_SHA,"Diagnosis archive")
    import numpy as np
    import pandas as pd
    import networkx as nx
    import pandapower as pp
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net,LV_V_KV
    from epm_topology import conductor_params
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    c.require(ids==c.HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name): return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(c.CASE+"_HEAD_RESERVE_8760.csv")
        a=frame(c.CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv")
    c.require(trace.index.equals(e.index) and a.index.equals(e.index) and len(e)==8760 and np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Demand/clock identity")
    c.require(a.status.eq("CONVERGED").all() and a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"Head source")
    for t in e.index: c.checks(float(e.at[t,"inverter_ac_kw"]),float(a.at[t,"q_selected_kvar"]),float(e.at[t,"pv_dc_available_kw"]))
    with zipfile.ZipFile(io.BytesIO(pre)) as z: graph=z.read("graph_"+label+".json")
    with zipfile.ZipFile(io.BytesIO(screen)) as z:
        c.require(z.testzip() is None,"Sample CRC")
        rec=json.loads(z.read("receipt.json"))
        for n,h in rec["output_sha256"].items(): c.require(c.sha(z.read(n))==h,"Member "+n)
        d=pd.read_csv(io.BytesIO(z.read("site_hourly.csv")),parse_dates=["timestamp"])
    terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
    g=c.graph_payload(terr);g["factor"]=lf
    c.require(nx.is_tree(terr.graph) and json.dumps(g,sort_keys=True,allow_nan=False).encode()==graph,"Exact original graph")
    (out/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    summaries=[]; regression=[]; fail_sample=[]; all_files=[]
    for cond,rf in DESIGNS:
        net,meta=build_net(terr,"head")
        site,line,pars=c.add_site(net,meta,cond,rf,pp,conductor_params,LV_V_KV)
        c.relocate(net,meta,site)
        name="AAC_"+cond.replace("/","_")+"_R"+str(round(rf*10))
        config=dict(label=label,pf=pf,existing_service_factor=lf,conductor="AAC "+cond,new_route_factor=rf,new_length_m=c.LENGTH*rf,r_loop_ohm_km=pars[0],x_ohm_km=pars[1],ampacity_a=pars[2]*1000.)
        sample=d[(d.label==label)&(d.conductor=="AAC "+cond)&(d.new_route_factor==rf)&(d["mode"]=="FIXED_HEAD_Q")].set_index("timestamp")
        c.require(len(sample)==10 and sample.index.is_unique,"Sample source")
        rows=[]
        for i,t in enumerate(e.index):
            p=float(e.at[t,"inverter_ac_kw"]);q=float(a.at[t,"q_selected_kvar"]);pv=float(e.at[t,"pv_dc_available_kw"])
            demand=float(trace.loc[t].sum())
            base=dict(timestamp=str(t),demand_kw=demand,scheduled_p_kw=p,archived_q_kvar=q,pv_available_kw=pv,head_loss_kw=float(a.at[t,"loss_kw"]))
            try:
                val=c.fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,site,line)
                c.require(abs(val["actual_p_kw"]-p)<=c.TOL and abs(val["q_selected_kvar"]-q)<=c.TOL,"Fixed injection")
                c.checks(val["actual_p_kw"],val["q_selected_kvar"],pv)
                res=dict(status="CONVERGED",**val)
            except pp.LoadflowNotConverged as exc:
                res=dict(status="AC_FAILURE",error=str(exc),full_lv_feasible=False,house_feasible=False)
            if t in sample.index:
                old=sample.loc[t]
                c.require(res["status"]=="CONVERGED","Sample replay nonconvergent")
                delta=max(abs(res[k]-float(old[k])) for k in REPLAY_METRICS)
                c.require(delta<=c.TOL and bool(res["full_lv_feasible"])==bool(old.full_lv_feasible),"Sample regression")
                regression.append(dict(**config,timestamp=str(t),max_delta=delta,full_lv_feasible=res["full_lv_feasible"]))
            rows.append(dict(**base,**res))
            if (i+1)%2000==0: print("C1A3 progress",label,name,i+1,flush=True)
        df=pd.DataFrame(rows)
        c.require(len(df)==8760 and pd.to_datetime(df.timestamp).equals(pd.Series(e.index)),"Complete annual chronology")
        path=out/(name+"_8760.csv")
        df.to_csv(path,index=False);all_files.append(path.name)
        ok=df[df.status.eq("CONVERGED")]
        bad=df[~df.full_lv_feasible]
        n=len(ok)
        def mx(col): return float(ok[col].max()) if n else None
        def mn(col): return float(ok[col].min()) if n else None
        # Annual sums only when every hour converged, with no extrapolation.
        def total(col): return float(ok[col].sum()) if n==8760 else None
        site_loss=total("loss_kw")
        head_loss=float(a.loss_kw.sum())
        summary=dict(**config,hours=8760,converged=n,full_lv_pass=int(df.full_lv_feasible.sum()),house_pass=int(df.house_feasible.sum()),
            nonconverged=8760-n,low_lv=int((ok.all_lv_min_pu<.949999).sum()),high_lv=int((ok.all_lv_max_pu>1.050001).sum()),
            low_site=int((ok.site_v_pu<.949999).sum()),high_site=int((ok.site_v_pu>1.050001).sum()),
            strict_lv_out=int(((ok.all_lv_min_pu<.969999)|(ok.all_lv_max_pu>1.030001)).sum()),
            trafo_over=int((ok.max_trafo_pct>100.0001).sum()),line_over=int((ok.max_line_pct>100.0001).sum()),export=int((ok.pcc_p_kw< -c.EXPORT_TOL_KW).sum()),
            failed_night=int((bad.pv_available_kw<=1e-9).sum()),failed_day=int((bad.pv_available_kw>1e-9).sum()),
            min_lv=mn("all_lv_min_pu"),max_lv=mx("all_lv_max_pu"),min_site=mn("site_v_pu"),max_site=mx("site_v_pu"),
            max_trafo_pct=mx("max_trafo_pct"),max_line_pct=mx("max_line_pct"),max_branch_pct=mx("branch_loading_pct"),min_pcc_kw=mn("pcc_p_kw"),
            site_loss_kwh=site_loss,head_loss_kwh=head_loss,delta_loss_kwh=None if site_loss is None else site_loss-head_loss,
            branch_loss_kwh=total("branch_loss_kw"),
            pcc_import_kwh=float(ok.pcc_p_kw.clip(lower=0).sum()) if n==8760 else None,
            pcc_export_kwh=float((-ok.pcc_p_kw).clip(lower=0).sum()) if n==8760 else None,
            demand_kwh=float(df.demand_kw.sum()),inverter_kwh=float(df.scheduled_p_kw.sum()),
            source_head_energy_plus_ac_loss_kwh=float((e.demand_kw-e.inverter_ac_kw+a.loss_kw).sum()))
        summaries.append(summary)
        # Entire annual data is preserved; compact evidence includes extrema and first/last failure only.
        picks=set()
        if n:
            for k,fun in (("all_lv_min_pu","idxmin"),("all_lv_max_pu","idxmax"),("site_v_pu","idxmin"),("site_v_pu","idxmax"),("max_trafo_pct","idxmax"),("max_line_pct","idxmax"),("branch_loading_pct","idxmax"),("pcc_p_kw","idxmin")):
                picks.add(getattr(ok[k],fun)())
        if len(bad): picks.update([bad.index[0],bad.index[-1]])
        for i in sorted(picks): fail_sample.append(dict(**config,**df.loc[i].to_dict()))
        pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
        pd.DataFrame(regression).to_csv(out/"sample_regressions.csv",index=False)
        print("C1A3_CONFIG "+json.dumps(summary,allow_nan=False),flush=True)
    c.require(len(summaries)==7 and len(regression)==70,"Matrix complete")
    pd.DataFrame(fail_sample).to_csv(out/"extrema_failure_examples.csv",index=False)
    hashes={f.name:c.sha(f.read_bytes()) for f in sorted(out.iterdir())}
    receipt=dict(status="C1A3_ANNUAL_FIXED_DISPATCH_COMPLETE",label=label,configurations=7,annual_case_hours=7*8760,
        converged=sum(s["converged"] for s in summaries),full_lv_pass=sum(s["full_lv_pass"] for s in summaries),
        source_regressions=70,new_LP=0,mode="FIXED_HEAD_Q",source_sha256=c.sha(raw),preflight_sha256=c.sha(pre),
        sample_sha256=c.sha(screen),diagnosis_sha256=c.sha(diag),output_sha256=hashes,annual_files=all_files,
        note="full annual CSV artifacts retained; compact trace ZIP excludes large annual CSVs")
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.name not in all_files: z.writestr(f.name,f.read_bytes())
    b=buf.getvalue(); enc=base64.b64encode(b).decode("ascii"); chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A3_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)
    print("C1A3_COMPACT_ARCHIVE "+c.sha(b)+" "+str(len(b)),flush=True)
    for i,x in enumerate(chunks): print(f"C1A3_CHUNK {i+1}/{len(chunks)} {x}",flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--factor",choices=[x[2] for x in c.FACTORS])
    ap.add_argument("--selftest",action="store_true")
    args=ap.parse_args()
    if args.selftest: test()
    else:
        ap.error("--factor required") if args.factor is None else main(args.factor)
