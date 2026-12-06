"""Approved C1b joint extension/spur R1.6 stress; exact nominal evidence reused, no baseline reruns."""
import base64, copy, io, json, math, os, subprocess, sys, zipfile
from case1.workflows.c1_head_baseline_preflight_v1 import ROOT, DEST, verify, require, sha, PINS, normalized, CASE, HOUSES, FACTORS, TOL
from case1.workflows.c1a_matched_site_screen_v1 import PRE, PRE_SHA, graph_payload, checks, fixed, METRICS, qualified
OUT=ROOT/"remote-research/c1b-route-stress"
BASE="case1/studies/architecture_comparison/"
GEOM=BASE+"c1b_geometry_cost_gate_2026-12-05/c1b_candidate_geometry.csv"
LEDGER=BASE+"c1b_geometry_cost_gate_2026-12-05/c1b2_edge_replacement_ledger.csv"
SAMPLE=BASE+"outputs/c1a_matched_screen_2026-12-05/sample.csv"
C1A=BASE+"outputs/c1a_matched_screen_2026-12-05/site_hourly.csv"
EXTRA={GEOM:"49f5befc419af09ea93544dec8e3383d69a1ccde80e8b3c7059d26cfcff6e79c",
LEDGER:"119deac48bfef57477eb9c5e70bacdc4fb0978c6d0eca67afdbf4c2ff19950e8",
SAMPLE:"075fe5b7f6256256a0e2b0b22a438e968f90ad389eb38e2bb0425944dba1d410",
C1A:"931ca6dbe5801271b3a9d88e51e449b22e08b4cf753acacbc6174524acf0b70e",
"case1/workflows/c1a_matched_site_screen_v1.py":"4fb57bd588b594daeaba89e3a2ba6252cd0288f02da8fe980e6e230a8b0d33ce"}
NOMINAL=BASE+"outputs/c1b_matched_screen_2026-12-06/pipeline_3160195461/"
NOMINAL_MANIFEST_SHA="5968f2da1242440838a314214e02aac39df068c074a21e0e9f6b73309cf55f40"
NOMINAL_WORKFLOW="case1/workflows/c1b_matched_screen_v1.py"
EXTRA[NOMINAL_WORKFLOW]="563c328a4cae078903c916105432616d6a0b7b7d88a821671f11302fa47f2836"
ROUTE_FACTOR=1.6
OLD=(("HOUSE_H01","T_47053144_0"),("HOUSE_H02","T_47053143_0"))
IDS=("H02_EXTENSION","H01_A","H01_B","H01_C","U1_SPUR","H01_DROP","H02_DROP")
ANCHOR="N91732714"
CS=("2","1/0")
def signed_blob(rel):
    data=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
    require(sha(data)==EXTRA[rel],"Exact source "+rel)
    return data

def candidate(terr,geometry,ledger,trunk,spur,nx,to_m,lf):
    t=copy.deepcopy(terr);g=t.graph
    require(len(g)==23 and g.number_of_edges()==22,"Original graph size")
    for h,tap in OLD:
        d=g.edges[h,tap]
        require(d["kind"]=="assumed_service" and str(d["calibre"])=="4","Old service")
        r=ledger.loc[ledger.edge_id.eq(h+"_OLD")].iloc[0]
        require(abs(float(d["length_m"])-float(r.reference_m if lf==1.0 else r.severe_m))<1e-7,"Old service length")
        g.remove_edge(h,tap)
    retained={(tuple(sorted((u,v))),json.dumps(d,sort_keys=True)) for u,v,d in g.edges(data=True)}
    require(len(retained)==20,"Retained edge count")
    for row in geometry.itertuples():
        if row.edge_id=="U1_SPUR" and spur is None:continue
        u=ANCHOR if row.from_candidate=="SOURCE_END_FID_47053143" else row.from_candidate
        v="HOUSE_"+row.to_candidate if row.to_candidate in ("H01","H02") else row.to_candidate
        for n,lon,lat in ((u,row.from_lon,row.from_lat),(v,row.to_lon,row.to_lat)):
            x,y=to_m(lon,lat)
            if n not in g:g.add_node(n,x=float(x),y=float(y),type="proposed_c1b")
            else:require(math.hypot(g.nodes[n]["x"]-x,g.nodes[n]["y"]-y)<.1,"Coordinate identity "+n)
        c="4" if row.edge_id.endswith("_DROP") else spur if row.edge_id=="U1_SPUR" else trunk
        require(not g.has_edge(u,v),"Duplicate branch")
        g.add_edge(u,v,kind="proposed_c1b",source_fid=row.edge_id,material="AAC",calibre=c,length_m=float(row.tangent_chord_m)*(1.0 if row.edge_id.endswith("_DROP") else ROUTE_FACTOR))
    require(retained.issubset({(tuple(sorted((u,v))),json.dumps(d,sort_keys=True)) for u,v,d in g.edges(data=True)}),"Retained edges changed")
    require(nx.is_tree(g) and len(g)==(27 if spur is None else 28) and all(g.degree("HOUSE_"+h)==1 for h in HOUSES),"Candidate topology")
    return t

def main():
    require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner only")
    OUT.mkdir(parents=True,exist_ok=False)
    raw=verify(DEST)
    signatures=[]
    for rel,expected in PINS.items():
        path=ROOT/rel
        source_bytes=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
        _,blob_mode=normalized(source_bytes,expected)
        before=path.read_bytes()
        exact,mode=normalized(before,expected)
        if before!=exact: path.write_bytes(exact)
        require(sha(path.read_bytes())==expected,"Checkout hash "+rel)
        signatures.append(dict(path=rel,expected=expected,blob_mode=blob_mode,checkout_mode=mode))
    pre=PRE.read_bytes(); require(sha(pre)==PRE_SHA,"C1.2 archive hash")
    import numpy as np
    import pandas as pd
    import pandapower as pp
    import networkx as nx
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net, LV_V_KV
    from epm_topology import conductor_params
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    require(ids==HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name):
            return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(CASE+"_HEAD_RESERVE_8760.csv")
        source={label:frame(CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv") for pf,lf,label in FACTORS}
    require(trace.index.equals(e.index) and len(e)==8760,"Chronology")
    require(np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Demand parity")
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        require(z.testzip() is None,"C1.2 CRC")
        replay=pd.read_csv(io.BytesIO(z.read("baseline_replay.csv")),parse_dates=["timestamp"])
        graphs={label:z.read("graph_"+label+".json") for pf,lf,label in FACTORS}

    from epm_topology import TO_M
    geometry=pd.read_csv(io.BytesIO(signed_blob(GEOM)))
    ledger=pd.read_csv(io.BytesIO(signed_blob(LEDGER)))
    require(tuple(geometry.edge_id)==IDS and len(ledger)==9,"Ledger coverage")
    sample=pd.read_csv(io.BytesIO(signed_blob(SAMPLE)),parse_dates=["timestamp"])
    times=sorted(sample.timestamp)
    require(len(times)==len(set(times))==10,"Exact sample scope")
    prior=pd.read_csv(io.BytesIO(signed_blob(C1A)),parse_dates=["timestamp"])
    require(len(prior)==360,"C1a source size")
    # Reuse actual qualified nominal results and verify original bytes without re-solving.
    nominal_manifest_bytes=subprocess.check_output(["git","show","HEAD:"+NOMINAL+"publication_manifest.json"],cwd=ROOT)
    require(sha(nominal_manifest_bytes)==NOMINAL_MANIFEST_SHA,"Nominal publication manifest hash")
    nominal_manifest=json.loads(nominal_manifest_bytes)
    require(nominal_manifest["pipeline_id"]=="3160195461" and nominal_manifest["mode"]=="c1b","Nominal publication identity")
    nominal_files={}
    for rel,entry in nominal_manifest["files"].items():
        require(rel.startswith(NOMINAL),"Nominal path scope")
        data=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
        require(len(data)==entry["bytes"] and sha(data)==entry["sha256"],"Nominal member "+rel)
        nominal_files[rel[len(NOMINAL):]]=data
    require(set(nominal_files)=={"hourly.csv","lines.csv","nodes.csv","head_regressions.csv","configurations.csv","summary.csv","source_signatures.json","receipt.json"},"Nominal member coverage")
    nominal_receipt=json.loads(nominal_files["receipt.json"])
    require(nominal_receipt["new_AC"]==153 and nominal_receipt["converged"]==140 and nominal_receipt["passed"]==137,"Nominal receipt")
    require(set(nominal_receipt["output_sha256"])==set(nominal_files)-{"receipt.json"},"Nominal receipt coverage")
    for name,digest in nominal_receipt["output_sha256"].items():
        require(sha(nominal_files[name])==digest,"Nominal producer signature "+name)
    nominal=pd.read_csv(io.BytesIO(nominal_files["hourly.csv"]),parse_dates=["timestamp"])
    nominal_lines=pd.read_csv(io.BytesIO(nominal_files["lines.csv"]),parse_dates=["timestamp"])
    nominal=nominal[nominal["mode"].isin(["C1B_LOAD_ONLY","C1B_FIXED_PQ"])]
    require(len(nominal)==120 and nominal.full_lv_feasible.all() and nominal.status.eq("CONVERGED").all(),"Nominal candidate scope")
    require(not nominal.duplicated(["label","timestamp","mode","trunk","spur"]).any(),"Nominal case identity")
    require(sha(signed_blob(NOMINAL_WORKFLOW))==EXTRA[NOMINAL_WORKFLOW],"Qualified nominal workflow")
    # Complete structural and signed input preflight before any AC calculation.
    require(sha(signed_blob("case1/workflows/c1a_matched_site_screen_v1.py"))==EXTRA["case1/workflows/c1a_matched_site_screen_v1.py"],"Shared solver source")
    prepared={}
    for pf,lf,label in FACTORS:
        terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
        payload=graph_payload(terr);payload["factor"]=lf
        require(json.dumps(payload,sort_keys=True,allow_nan=False).encode()==graphs[label],"Exact qualified graph fingerprint")
        a=source[label]
        require(a.index.equals(e.index) and a.status.eq("CONVERGED").all() and a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"Signed annual AC")
        require(set(times).issubset(e.index),"Sample chronology")
        for t in times:
            p=float(e.at[t,"inverter_ac_kw"]);q=float(a.at[t,"q_selected_kvar"])
            checks(p,q,float(e.at[t,"pv_dc_available_kw"]))
            match=prior[(prior.label==label)&(prior.timestamp==t)&(prior["mode"]=="FIXED_HEAD_Q")]
            require(len(match)==9 and np.allclose(match.scheduled_p_kw,p,atol=TOL,rtol=0) and np.allclose(match.archived_q_kvar,q,atol=TOL,rtol=0),"C1a fixed source parity")
        for trunk in CS:
            for spur in (None,*CS):
                t0=candidate(terr,geometry,ledger,trunk,spur,nx,TO_M,lf)
                n,m0=build_net(t0,"head")
                require(not m0["fallback_conductors"] and set(m0["loads"])==set(HOUSES),"Conductor/house coverage")
                require(len(n.line)==(26 if spur is None else 27) and len(n.sgen)==1 and len(n.trafo)==1,"Electrical element coverage")
                if spur is not None:
                    n.sgen.at[m0["inv"],"bus"]=m0["buses"]["U1"]
                    m0["inv_bus"]=m0["buses"]["U1"];m0["node"]="U1"
                mode="C1B_LOAD_ONLY" if spur is None else "C1B_FIXED_PQ"
                spur_label=spur or "NONE"
                group=nominal[(nominal.label==label)&(nominal["mode"]==mode)&(nominal.trunk==trunk)&(nominal.spur==spur_label)]
                require(len(group)==10 and set(group.timestamp)==set(times),"Nominal group clock")
                for t in times:
                    row=group.loc[group.timestamp.eq(t)].iloc[0]
                    p=0. if spur is None else float(e.at[t,"inverter_ac_kw"])
                    q=0. if spur is None else float(a.at[t,"q_selected_kvar"])
                    require(abs(float(row.scheduled_p_kw)-p)<=TOL and abs(float(row.archived_q_kvar)-q)<=TOL and abs(float(row.demand_kw)-float(trace.loc[t].sum()))<=TOL,"Nominal matched P/Q/demand")
                nl=nominal_lines[(nominal_lines.label==label)&(nominal_lines["mode"]==mode)&(nominal_lines.trunk==trunk)&(nominal_lines.spur==spur_label)&(nominal_lines.timestamp==times[0])]
                require(len(nl)==len(n.line),"Nominal branch coverage")
                names={i:name for name,i in m0["buses"].items()}
                for i in m0["line_ids"]:
                    z=n.line.loc[i]
                    match=nl.loc[(nl.line_id==i)&(nl.name==z["name"])]
                    require(len(match)==1,"Exact line identifier")
                    old=match.iloc[0]
                    require(set((old.u,old.v))==set((names[int(z.from_bus)],names[int(z.to_bus)])),"Branch endpoint identity")
                    factor=ROUTE_FACTOR if z["name"].startswith("proposed_c1b_") and not z["name"].endswith("_DROP") else 1.0
                    require(abs(float(z.length_km)*1000-float(old.length_m)*factor)<1e-7 and abs(float(z.r_ohm_per_km)-float(old.r_ohm_km))<TOL,"Only approved branch lengths change")
                prepared[label,trunk,spur]=(t0,n,m0)
    require(len(prepared)==12,"All candidate models prepared")
    print("C1B_ROUTE_PREFLIGHT_PASS: signed inputs, exact nominal evidence, 12 candidate models, 20 matched timestamps; zero AC",flush=True)
    rows=[];lines=[];nodes=[];config=[]
    def solve(net,meta,label,pf,lf,t,mode,trunk,spur,p,q):
        key=dict(label=label,timestamp=str(t),mode=mode,trunk=trunk,spur=spur)
        demand=float(trace.loc[t].sum())
        rec=dict(**key,pf=pf,retained_service_factor=lf,new_route_factor=ROUTE_FACTOR,demand_kw=demand,scheduled_p_kw=p,archived_q_kvar=q)
        try:
            spur_lines=[i for i in meta["line_ids"] if net.line.at[i,"name"]=="proposed_c1b_U1_SPUR"]
            require(len(spur_lines)==(1 if mode=="C1B_FIXED_PQ" else 0),"Spur identity")
            val=fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,meta["buses"].get("U1"),spur_lines[0] if spur_lines else None)
            retained=[i for i in meta["line_ids"] if not str(net.line.at[i,"name"]).startswith("proposed_c1b_")]
            require(len(retained)==20,"Retained branch scope")
            val["retained_upstream_max_pct"]=float(net.res_line.loc[retained,"loading_percent"].max())
        except pp.LoadflowNotConverged as exc:
            rows.append(dict(**rec,status="AC_FAILURE",error=str(exc),full_lv_feasible=False,house_feasible=False))
            return
        require(abs(val["actual_p_kw"]-p)<=TOL and abs(val["q_selected_kvar"]-q)<=TOL,"Fixed injection parity")
        require(abs(val["pcc_p_kw"]-(demand-p+val["loss_kw"]))<1e-4,"PCC balance")
        rows.append(dict(**rec,status="CONVERGED",**val))
        for name,i in sorted(meta["buses"].items()):
            nodes.append(dict(**key,node=name,vm_pu=float(net.res_bus.at[i,"vm_pu"])))
        names={i:n for n,i in meta["buses"].items()}
        for i in meta["line_ids"]:
            a=net.line.loc[i];b=net.res_line.loc[i]
            lines.append(dict(**key,line_id=int(i),name=a["name"],u=names[int(a.from_bus)],v=names[int(a.to_bus)],length_m=float(a.length_km)*1000,r_ohm_km=float(a.r_ohm_per_km),i_a=float(b.i_ka)*1000,loading_pct=float(b.loading_percent),loss_kw=float(b.pl_mw)*1000/3))
    for pf,lf,label in FACTORS:
        a=source[label]
        for trunk in CS:
            for spur in (None,*CS):
                t0,n,m0=prepared[label,trunk,spur]
                mode="C1B_LOAD_ONLY" if spur is None else "C1B_FIXED_PQ"
                config.append(dict(label=label,mode=mode,trunk=trunk,spur=spur or "NONE",new_route_factor=ROUTE_FACTOR,nodes=len(t0.graph),edges=t0.graph.number_of_edges()))
                for t in times:
                    p=0. if spur is None else float(e.at[t,"inverter_ac_kw"])
                    q=0. if spur is None else float(a.at[t,"q_selected_kvar"])
                    checks(p,q,float(e.at[t,"pv_dc_available_kw"]))
                    solve(n,m0,label,pf,lf,t,mode,trunk,spur or "NONE",p,q)
                for name,data in (("hourly",rows),("lines",lines),("nodes",nodes),("configurations",config)):
                    pd.DataFrame(data).to_csv(OUT/(name+".csv"),index=False)
                print("C1B_ROUTE_GROUP_COMPLETE",label,mode,trunk,spur,"rows",len(rows),flush=True)
    df=pd.DataFrame(rows);require(len(df)==120 and len(config)==12,"Complete scope")
    require(not df.duplicated(["label","timestamp","mode","trunk","spur"]).any(),"Duplicate row")
    summary=[]
    for keys,g in df.groupby(["label","mode","trunk","spur"],sort=True):
        ok=g[g.status.eq("CONVERGED")]
        vals={k:(float(ok[k].min()) if len(ok) else None) for k in ("all_lv_min_pu","v_H01","v_H02")}
        vals.update({k:(float(ok[k].max()) if len(ok) else None) for k in ("all_lv_max_pu","max_trafo_pct","max_line_pct")})
        summary.append(dict(zip(["label","mode","trunk","spur"],keys),hours=len(g),converged=len(ok),passed=int(g.full_lv_feasible.sum()),**vals))
    for name,data in (("hourly",rows),("lines",lines),("nodes",nodes),("configurations",config),("summary",summary)):
        pd.DataFrame(data).to_csv(OUT/(name+".csv"),index=False)
    (OUT/"source_signatures.json").write_text(json.dumps(dict(historical=signatures,extra=EXTRA),indent=2),encoding="utf-8")
    receipt=dict(status="C1B_ROUTE_STRESS_COMPLETE",new_AC=120,new_LP=0,original_load_only=0,candidate_load_only=40,candidate_fixed=80,head_regressions=0,new_route_factor=ROUTE_FACTOR,nominal_manifest_sha256=NOMINAL_MANIFEST_SHA,converged=int(df.status.eq("CONVERGED").sum()),passed=int(df.full_lv_feasible.sum()),source_archive_sha256=sha(raw),preflight_sha256=sha(pre),output_sha256={f.name:sha(f.read_bytes()) for f in sorted(OUT.iterdir())})
    (OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    print("C1B_ROUTE_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)

if __name__=="__main__":main()
