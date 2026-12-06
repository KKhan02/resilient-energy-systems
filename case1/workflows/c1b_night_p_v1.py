"""C1b.7: reproduce and probe only two signed nighttime failures; no dispatch modification."""
import io, json, math, os, sys, zipfile
from case1.workflows.c1b_annual_selected_v1 import c, ROOT, PINS, METRICS, blob, screen, parts
PARENT=c.BASE+"outputs/c1b_selected_annual_2026-12-06/pipeline_3160388033/"
PARENT_SHA="707100c6d0d86cfbb9317c22c9b55696b691bb7db06b560e49b1dc08adf5bf97"
TIMES=("2025-05-11 19:00:00","2025-11-01 19:00:00")
def main():
    label='PF98_L10'
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner only")
    out=ROOT/"remote-research"/"c1b-night-p";out.mkdir(parents=True,exist_ok=False)
    pf,lf,_=next(x for x in c.FACTORS if x[2]==label)
    raw=c.verify(c.DEST);signatures=[]
    for rel,expected in c.PINS.items():
        path=ROOT/rel
        _,bm=c.normalized(blob(rel),expected)
        before=path.read_bytes();exact,cm=c.normalized(before,expected)
        if before!=exact:path.write_bytes(exact)
        c.require(c.sha(path.read_bytes())==expected,"Historical source pin")
        signatures.append(dict(path=rel,expected=expected,blob_mode=bm,checkout_mode=cm))
    for rel,d in PINS.items():c.require(c.sha(blob(rel))==d,"Workflow pin "+rel)
    c.require(c.sha(c.signed_blob("case1/workflows/c1a_matched_site_screen_v1.py"))==c.EXTRA["case1/workflows/c1a_matched_site_screen_v1.py"],"Shared solver pin")
    pre=c.PRE.read_bytes();c.require(c.sha(pre)==c.PRE_SHA,"Original graph archive")
    import numpy as np
    import pandas as pd
    import networkx as nx
    import pandapower as pp
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net
    from epm_topology import TO_M
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    c.require(ids==c.HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name):return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(c.CASE+"_HEAD_RESERVE_8760.csv")
        a=frame(c.CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv")
    c.require(len(e)==8760 and trace.index.equals(e.index) and a.index.equals(e.index) and np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Demand chronology")
    c.require(a.status.eq("CONVERGED").all() and a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"Signed annual AC")
    for t in e.index:c.checks(float(e.at[t,"inverter_ac_kw"]),float(a.at[t,"q_selected_kvar"]),float(e.at[t,"pv_dc_available_kw"]))
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        c.require(z.testzip() is None,"Graph archive CRC")
        graph=z.read("graph_"+label+".json")
    terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
    gp=c.graph_payload(terr);gp["factor"]=lf
    c.require(json.dumps(gp,sort_keys=True,allow_nan=False).encode()==graph,"Exact original graph")
    geometry=pd.read_csv(io.BytesIO(c.signed_blob(c.GEOM)))
    ledger=pd.read_csv(io.BytesIO(c.signed_blob(c.LEDGER)))
    times=pd.read_csv(io.BytesIO(c.signed_blob(c.SAMPLE)),parse_dates=["timestamp"]).timestamp
    c.require(len(times)==10 and times.is_unique,"Sample clock")
    prepared={}
    for rf in (1.6,):
        hs,ls,ns=screen(rf,pd)
        geo=geometry.copy()
        geo.loc[~geo.edge_id.str.endswith("_DROP"),"tangent_chord_m"]*=rf
        for der in (True,):
            mode="C1B_FIXED_PQ" if der else "C1B_LOAD_ONLY";spur="1/0" if der else "NONE"
            t0=c.candidate(terr,geo,ledger,"1/0","1/0" if der else None,nx,TO_M,lf)
            net,meta=build_net(t0,"head")
            c.require(not meta["fallback_conductors"] and set(meta["loads"])==set(ids) and len(net.line)==(27 if der else 26) and len(net.sgen)==len(net.trafo)==1,"Candidate elements")
            site=meta["buses"].get("U1");sp=[i for i in meta["line_ids"] if net.line.at[i,"name"]=="proposed_c1b_U1_SPUR"]
            c.require(len(sp)==int(der),"Spur identity")
            if der:
                net.sgen.at[meta["inv"],"bus"]=site;meta["inv_bus"]=site;meta["node"]="U1"
            def group(df):return df[(df.label==label)&(df["mode"]==mode)&(df.trunk=="1/0")&(df.spur==spur)]
            h=group(hs).set_index("timestamp");l=group(ls);n=group(ns)
            c.require(len(h)==10 and h.index.is_unique and set(h.index)==set(times) and h.status.eq("CONVERGED").all() and h.full_lv_feasible.all(),"Selected sample coverage")
            busnames={i:k for k,i in meta["buses"].items()}
            samples={}
            for t in times:
                old=h.loc[t];ll=l[l.timestamp.eq(t)];nn=n[n.timestamp.eq(t)]
                c.require(len(ll)==len(net.line) and len(nn)==len(meta["buses"]) and nn.node.is_unique and ll.line_id.is_unique,"Detailed sample coverage")
                c.require(set(nn.node)==set(meta["buses"]),"Sample node identity")
                for i in meta["line_ids"]:
                    z=net.line.loc[i];r=ll.loc[ll.line_id.eq(i)].iloc[0]
                    c.require(r["name"]==z["name"] and set((r.u,r.v))==set((busnames[int(z.from_bus)],busnames[int(z.to_bus)])) and abs(float(r.length_m)-float(z.length_km)*1000)<1e-7 and abs(float(r.r_ohm_km)-float(z.r_ohm_per_km))<c.TOL,"Sample line parity")
                p=float(e.at[t,"inverter_ac_kw"]) if der else 0.;q=float(a.at[t,"q_selected_kvar"]) if der else 0.
                c.require(abs(float(old.scheduled_p_kw)-p)<=c.TOL and abs(float(old.archived_q_kvar)-q)<=c.TOL and abs(float(old.demand_kw)-float(trace.loc[t].sum()))<=c.TOL,"Sample input parity")
                val={k:(float(old[k]) if pd.notna(old[k]) else None) for k in METRICS}
                val.update(parts(ll.to_dict("records")))
                val.update(min_lv_node=str(nn.loc[nn.vm_pu.idxmin(),"node"]),max_lv_node=str(nn.loc[nn.vm_pu.idxmax(),"node"]))
                c.require(abs(float(nn.vm_pu.min())-val["all_lv_min_pu"])<c.TOL and abs(float(nn.vm_pu.max())-val["all_lv_max_pu"])<c.TOL,"Sample extrema")
                val.update(status="CONVERGED",full_lv_feasible=bool(old.full_lv_feasible),house_feasible=bool(old.house_feasible))
                samples[t]=val
            prepared[rf,der]=(net,meta,site,sp[0] if sp else None,samples)
    c.require(len(prepared)==1,"Annual configuration coverage")

    c.require(c.sha(blob("case1/workflows/c1b_annual_selected_v1.py"))=="c87da8f590bb9fee9caa93e60e2590e2b149418c3455ed284dde3aa0327c2432","Annual method pin")
    mb=blob(PARENT+"publication_manifest.json")
    c.require(c.sha(mb)==PARENT_SHA,"Annual manifest pin")
    manifest=json.loads(mb)
    c.require(manifest["mode"]=="c1b-annual" and manifest["pipeline_id"]=="3160388033" and len(manifest["files"])==14,"Annual manifest identity")
    files={}
    for rel,item in manifest["files"].items():
        c.require(rel.startswith(PARENT),"Parent path scope")
        b=blob(rel)
        c.require(c.sha(b)==item["sha256"] and len(b)==item["bytes"],"Parent member "+rel)
        files[rel[len(PARENT):]]=b
    for lab in ("PF98_L10","PF95_L16"):
        rec=json.loads(files[lab+"/receipt.json"])
        c.require(rec["annual_case_hours"]==rec["converged"]==35040 and rec["new_AC"]==35000 and rec["new_LP"]==0,"Parent receipt")
        c.require(set(rec["output_sha256"])=={k.split("/",1)[1] for k in files if k.startswith(lab+"/") and not k.endswith("/receipt.json")},"Parent receipt coverage")
        for n,d in rec["output_sha256"].items():
            c.require(c.sha(files[lab+"/"+n])==d,"Parent producer signature")
    parent=pd.read_csv(io.BytesIO(files[label+"/FIXED_PQ_R16_8760.csv"]),parse_dates=["timestamp"],float_precision="round_trip").set_index("timestamp")
    c.require(parent.index.equals(e.index) and parent.status.eq("CONVERGED").all(),"Exact annual clock")
    failed=parent[~parent.full_lv_feasible]
    c.require(tuple(map(str,failed.index))==TIMES,"Exact failure coverage")
    net,meta,site,line,samples=prepared[1.6,True]
    for t,old in failed.iterrows():
        c.require(t not in samples and old.max_lv_node=="U1" and old.site_v_pu>1.05 and old.pv_available_kw==old.archived_q_kvar==0,"Night failure")
        c.require(abs(float(e.at[t,"inverter_ac_kw"])-old.scheduled_p_kw)<c.TOL and abs(float(trace.loc[t].sum())-old.demand_kw)<c.TOL and float(a.at[t,"q_selected_kvar"])==0 and float(e.at[t,"pv_dc_available_kw"])==0,"Signed input parity")
    print("C1B7_PREFLIGHT_PASS: 14 signed annual files, two failure hours, one model, zero AC",flush=True)
    (out/"source_signatures.json").write_text(json.dumps(dict(parent_manifest_sha256=PARENT_SHA,historical=signatures,extra=c.EXTRA,workflows=PINS),indent=2),encoding="utf-8")
    rows=[];summaries=[]
    for t,old in failed.iterrows():
        original=float(old.scheduled_p_kw);demand=float(old.demand_kw);cache={}
        def probe(p,kind):
            p=float(p)
            if p in cache:return cache[p]
            c.checks(p,0.,0.)
            row=dict(timestamp=str(t),probe_kind=kind,p_kw=p,q_kvar=0.,pv_available_kw=0.,demand_kw=demand)
            try:
                v=c.fixed(net,meta,v6,trace.loc[t],pf,p,0.,pp,site,line)
                row.update(v)
                c.require(abs(v["actual_p_kw"]-p)<=c.TOL and abs(v["q_selected_kvar"])<=c.TOL and abs(v["pcc_p_kw"]-(demand-p+v["loss_kw"]))<1e-4,"Probe balance/PQ")
                row.update(status="CONVERGED",exact_voltage_feasible=bool(v["full_lv_feasible"] and v["all_lv_max_pu"]<=1.05 and v["all_lv_min_pu"]>=.95))
            except pp.LoadflowNotConverged as exc:
                row.update(status="AC_FAILURE",error=str(exc),full_lv_feasible=False,exact_voltage_feasible=False)
            cache[p]=row;rows.append(row)
            pd.DataFrame(rows).to_csv(out/"probes.csv",index=False)
            return row
        replay=probe(original,"ORIGINAL_REPLAY")
        c.require(replay["status"]=="CONVERGED" and not replay["full_lv_feasible"],"Original failure reproduced")
        delta=max(abs(float(replay[k])-float(old[k])) for k in METRICS)
        c.require(delta<1e-8,"Annual replay metrics")
        zero=probe(0.,"ZERO_P")
        for i in range(1,20):probe(original*i/20,"GRID")
        ordered=sorted(cache.values(),key=lambda x:x["p_kw"])
        # A sampled feasible component is not a continuous feasibility proof.
        runs=sum(x["exact_voltage_feasible"] and (i==0 or not ordered[i-1]["exact_voltage_feasible"]) for i,x in enumerate(ordered))
        good=[x for x in ordered if x["exact_voltage_feasible"]]
        lo=hi=None
        if good:
            lo=max(x["p_kw"] for x in good)
            hi=min(x["p_kw"] for x in ordered if x["p_kw"]>lo)
            for _ in range(12):
                if hi-lo<=.001:break
                mid=(lo+hi)/2
                if probe(mid,"BOUNDARY")["exact_voltage_feasible"]:lo=mid
                else:hi=mid
        chosen=cache[lo] if lo is not None else None
        summaries.append(dict(timestamp=str(t),original_p_kw=original,replay_max_delta=delta,zero_status=zero["status"],zero_feasible=zero["exact_voltage_feasible"],sampled_components=runs,probes=len(cache),converged=sum(x["status"]=="CONVERGED" for x in cache.values()),selected_p_kw=lo,upper_infeasible_p_kw=hi,bracket_kw=None if lo is None else hi-lo,reduction_kw=None if lo is None else original-lo,selected_site_v_pu=None if chosen is None else chosen["site_v_pu"],selected_min_lv_pu=None if chosen is None else chosen["all_lv_min_pu"],selected_pcc_kw=None if chosen is None else chosen["pcc_p_kw"],selected_loss_kw=None if chosen is None else chosen["loss_kw"]))
        pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
        print("C1B7_EVENT "+json.dumps(summaries[-1],allow_nan=False),flush=True)
    c.require(42<=len(rows)<=66 and len(summaries)==2,"Bounded probe scope")
    rec=dict(status="C1B7_DIAGNOSTIC_COMPLETE",events=2,new_AC=len(rows),new_LP=0,parent_manifest_sha256=PARENT_SHA,converged=sum(x["status"]=="CONVERGED" for x in rows),output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(out.iterdir())})
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False),encoding="utf-8")
    print("C1B7_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True)

if __name__=="__main__":
    main()
