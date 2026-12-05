"""C1a approved matched-dispatch Site A branch screen. Not annual or field certification."""
import base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows.c1_head_baseline_preflight_v1 import (
    ROOT, DEST, verify, require, sha, PINS, normalized, CASE, HOUSES, FACTORS, FID, TOL
)

OUT = ROOT / "remote-research/c1a-matched-screen"
PRE = ROOT / "case1/studies/architecture_comparison/outputs/c1_head_preflight_2026-12-05/C1_HEAD_PREFLIGHT_ORIGINAL.zip"
PRE_SHA = "8acc4bda895777a1ac542238b196e0bb255391c46f9787e763bbf83882b4c781"
END = "N91732752"
SITE = "PROPOSED_C1A_SITE_A"
LENGTH = 191.851312
ROUTES = (1.0, 1.3, 1.6)
CONDUCTORS = ("1/0", "2", "4")
S = 8.0
Q_RATIO = .25
SCALE = 3.0
EXPORT_TOL_KW = 1e-5
MAX_HOURS = 16
METRICS = ("min_v_pu", "max_v_pu", "max_trafo_pct", "max_line_pct", "loss_kw", "pcc_kva")

def conditions():
    return [(pf, lf, label, c, rf) for pf, lf, label in FACTORS for c in CONDUCTORS for rf in ROUTES]

def checks(p, q, pv):
    require(all(math.isfinite(x) for x in (p,q,pv)), "Nonfinite input")
    require(-1e-7 <= p <= S+1e-7 and pv >= -1e-9, "P/PV bound")
    require(math.hypot(p,q)<=S+1e-6 and abs(q)<=Q_RATIO*S+1e-6, "Q capability")
    require(pv>1e-9 or abs(q)<=1e-9, "Night Q")

def qualified(vmin,vmax,trafo,line,pcc):
    return bool(vmin>=.95-1e-6 and vmax<=1.05+1e-6 and trafo<=100+1e-4
                and line<=100+1e-4 and pcc>=-EXPORT_TOL_KW)

def selftest():
    require(len(conditions())==18 and len(set(conditions()))==18,"Matrix")
    require(abs(LENGTH*1.6-306.9620992)<1e-8,"Route")
    checks(8.,0.,1.); checks(4.,0.,0.)
    for args in [(8.,1.,1.),(4.,.1,0.),(4.,2.1,1.)]:
        try: checks(*args)
        except ValueError: pass
        else: raise AssertionError("Invalid input accepted")
    require(qualified(.95,1.05,100,100,0),"Boundary")
    require(not qualified(.96,1.06,50,20,1),"Site overvoltage")
    require(not qualified(.96,1.04,50,20,-.01),"Export")
    print("C1A synthetic contract checks PASS",flush=True)

def graph_payload(terr):
    g=terr.graph
    lens={}; edges=[]
    for u,v,d in g.edges(data=True):
        x,y=sorted((u,v))
        edges.append(dict(u=x,v=y,kind=d["kind"],fid=str(d["source_fid"]),material=str(d["material"]),calibre=str(d["calibre"]),length_m=float(d["length_m"])))
        if d["kind"]=="gis_lv":
            k=str(d["source_fid"]); lens[k]=lens.get(k,0)+float(d["length_m"])
    require(set(lens)==set(FID),"Original six FIDs")
    graph=dict(factor=None,root=terr.root,endpoint=END,nodes=[dict(node=n,x=float(d["x"]),y=float(d["y"]),kind=d["type"]) for n,d in sorted(g.nodes(data=True))],edges=sorted(edges,key=lambda d:(d["u"],d["v"])),attachments=sorted(terr.attachments,key=lambda x:x["house"]),gis_lengths_m=lens)
    return graph

def add_site(net, meta, c, rf, pp, params, voltage):
    r,x,amp,known=params("AAC",c)
    require(known,"Unknown conductor")
    old_buses=set(net.bus.index); old_lines=set(net.line.index)
    bus=pp.create_bus(net,vn_kv=voltage,name=SITE)
    line=pp.create_line_from_parameters(net,meta["buses"][END],bus,length_km=LENGTH*rf/1000.,
        r_ohm_per_km=r,x_ohm_per_km=x,c_nf_per_km=0.,max_i_ka=amp,name="PROPOSED_C1A_DER_BRANCH")
    require(set(net.bus.index)-old_buses=={bus} and set(net.line.index)-old_lines=={line},"Single new branch")
    meta["buses"][SITE]=bus
    meta["line_ids"]=list(meta["line_ids"])+[line]
    return bus,line,(r,x,amp)

def relocate(net,meta,bus):
    net.sgen.at[meta["inv"],"bus"]=bus
    meta["inv_bus"]=bus
    meta["node"]=SITE
    require(len(net.sgen)==1 and int(net.sgen.at[meta["inv"],"bus"])==bus,"Single relocated inverter")

def measure(net,meta,pp,site=None,line=None):
    pp.runpp(net,algorithm="bfsw",init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8)
    return read_state(net,meta,site,line)

def read_state(net,meta,site=None,line=None):
    require(bool(net.converged),"AC not converged")
    vs={h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in HOUSES}
    pcc=float(net.res_ext_grid.p_mw.sum())*1000./SCALE
    qcc=float(net.res_ext_grid.q_mvar.sum())*1000./SCALE
    upstream=[i for i in meta["line_ids"] if i!=line]
    l=net.res_line.loc[meta["line_ids"]]
    site_v=None if site is None else float(net.res_bus.at[site,"vm_pu"])
    lv=[float(net.res_bus.at[i,"vm_pu"]) for i in meta["buses"].values()]
    result=dict(min_v_pu=min(vs.values()),max_v_pu=max(vs.values()),all_lv_min_pu=min(lv),all_lv_max_pu=max(lv),
        site_v_pu=site_v,endpoint_v_pu=float(net.res_bus.at[meta["buses"][END],"vm_pu"]),
        root_v_pu=float(net.res_bus.at[meta["buses"]["N90943730"],"vm_pu"]),
        max_trafo_pct=float(net.res_trafo.at[meta["trafo"],"loading_percent"]),
        max_line_pct=float(l.loading_percent.max()),
        upstream_line_pct=float(net.res_line.loc[upstream,"loading_percent"].max()),
        upstream_max_current_a=float(net.res_line.loc[upstream,"i_ka"].max())*1000.,
        loss_kw=(float(net.res_line.pl_mw.sum())+float(net.res_trafo.pl_mw.sum()))*1000./SCALE,
        pcc_p_kw=pcc,pcc_q_kvar=qcc,pcc_kva=math.hypot(pcc,qcc),
        q_selected_kvar=float(net.sgen.at[meta["inv"],"q_mvar"])*1000./SCALE,
        actual_p_kw=float(net.sgen.at[meta["inv"],"p_mw"])*1000./SCALE)
    result.update({"v_"+h:val for h,val in vs.items()})
    if line is not None:
        r=net.res_line.loc[line]
        result.update(branch_current_a=float(r.i_ka)*1000.,branch_loading_pct=float(r.loading_percent),
            branch_loss_kw=float(r.pl_mw)*1000./SCALE,
            branch_site_to_endpoint_kw=float(r.p_to_mw)*1000./SCALE,
            branch_site_to_endpoint_kvar=float(r.q_to_mvar)*1000./SCALE)
    require(all(v is None or math.isfinite(v) for v in result.values()),"Nonfinite AC")
    result["full_lv_feasible"]=qualified(min(lv),max(lv),result["max_trafo_pct"],result["max_line_pct"],pcc)
    result["house_feasible"]=qualified(min(vs.values()),max(vs.values()),result["max_trafo_pct"],result["max_line_pct"],pcc)
    return result

def fixed(net,meta,v6,loads,pf,p,q,pp,site=None,line=None):
    v6.inject_individual_loads(net,meta,loads,pf,SCALE)
    net.sgen.at[meta["inv"],"p_mw"]=p*SCALE/1000.
    net.sgen.at[meta["inv"],"q_mvar"]=q*SCALE/1000.
    return measure(net,meta,pp,site,line)

def main():
    selftest()
    require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner only")
    OUT.mkdir(parents=True,exist_ok=False)
    raw=verify(DEST)
    signatures=[]
    for rel,expected in PINS.items():
        path=ROOT/rel
        blob=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
        _,blob_mode=normalized(blob,expected)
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
    reasons={}
    def add(t,reason):
        reasons.setdefault(t,[]).append(reason)
    for row in replay.itertuples(): add(row.timestamp,row.label+":"+row.reasons)
    day=e.pv_dc_available_kw.gt(1e-9)
    add(e.pv_dc_available_kw.idxmax(),"peak_PV")
    add(e.loc[~day,"inverter_ac_kw"].idxmax(),"peak_night_P")
    add(e.loc[day,"inverter_ac_kw"].idxmax(),"peak_day_P")
    add(e.demand_kw.idxmax(),"peak_demand")
    add(e.demand_kw.idxmin(),"min_demand")
    for pf,lf,label in FACTORS:
        a=source[label]
        require(a.index.equals(e.index) and a.status.eq("CONVERGED").all(),"Signed annual AC")
        require(a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"Factors")
        add(a.q_selected_kvar.idxmin(),label+":min_Q")
        add(a.q_selected_kvar.idxmax(),label+":max_Q")
        for t in e.index: checks(float(e.at[t,"inverter_ac_kw"]),float(a.at[t,"q_selected_kvar"]),float(e.at[t,"pv_dc_available_kw"]))
    times=sorted(reasons)
    require(1<=len(times)<=MAX_HOURS,"Sample bound")
    pd.DataFrame([dict(timestamp=str(t),reasons=";".join(reasons[t])) for t in times]).to_csv(OUT/"sample.csv",index=False)
    rows=[]; passive=[]; head=[]; configurations=[]
    for pf,lf,label in FACTORS:
        terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
        require(nx.is_tree(terr.graph) and terr.graph.degree(END)==1 and terr.trafo["kva"]==5.,"Graph identity")
        g=graph_payload(terr);g["factor"]=lf
        require(json.dumps(g,sort_keys=True,allow_nan=False).encode()==graphs[label],"Exact qualified graph fingerprint")
        net,meta=build_net(terr,"head")
        a=source[label]
        for t in times:
            p=float(e.at[t,"inverter_ac_kw"]);q=float(a.at[t,"q_selected_kvar"])
            result=fixed(net,meta,v6,trace.loc[t],pf,p,q,pp)
            delta=max(abs(result[k]-float(a.at[t,k])) for k in METRICS)
            require(delta<=TOL and abs(result["q_selected_kvar"]-q)<=TOL,"Head fixed-Q regression "+str(t))
            head.append(dict(label=label,timestamp=str(t),max_delta=delta,**result))
        gt=e.demand_kw.idxmax()
        gross=fixed(net,meta,v6,trace.loc[gt],pf,0.,0.,pp)
        for c in CONDUCTORS:
            for rf in ROUTES:
                net,meta=build_net(terr,"head")
                site,line,pars=add_site(net,meta,c,rf,pp,conductor_params,LV_V_KV)
                config=dict(label=label,pf=pf,existing_service_factor=lf,conductor="AAC "+c,new_route_factor=rf,new_length_m=LENGTH*rf,r_loop_ohm_km=pars[0],x_ohm_km=pars[1],ampacity_a=pars[2]*1000.)
                configurations.append(config)
                trial=fixed(net,meta,v6,trace.loc[gt],pf,0.,0.,pp,site,line)
                fields=METRICS+("pcc_p_kw","pcc_q_kvar","root_v_pu","endpoint_v_pu")+tuple("v_"+h for h in HOUSES)
                delta=max(abs(trial[k]-gross[k]) for k in fields)
                require(delta<=TOL and abs(trial["site_v_pu"]-trial["endpoint_v_pu"])<=TOL and trial["branch_current_a"]<=1e-5,"Passive branch regression")
                passive.append(dict(**config,timestamp=str(gt),max_delta=delta,branch_current_a=trial["branch_current_a"]))
                relocate(net,meta,site)
                for t in times:
                    p=float(e.at[t,"inverter_ac_kw"]);q=float(a.at[t,"q_selected_kvar"]);pv=float(e.at[t,"pv_dc_available_kw"])
                    for mode in ("FIXED_HEAD_Q","LEGACY_LOCAL_Q"):
                        base=dict(**config,timestamp=str(t),mode=mode,demand_kw=float(trace.loc[t].sum()),scheduled_p_kw=p,archived_q_kvar=q,pv_available_kw=pv)
                        if mode=="FIXED_HEAD_Q":
                            try:
                                val=fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,site,line)
                                res=dict(status="CONVERGED",q_requested_kvar=q,q_controller_status="FIXED_ARCHIVED",**val)
                            except pp.LoadflowNotConverged as exc:
                                res=dict(status="AC_FAILURE",error=str(exc),full_lv_feasible=False,house_feasible=False)
                        else:
                            original=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,p,S,pv,Q_RATIO,9,"pvbess",pp)
                            if original["status"]=="CONVERGED":
                                val=read_state(net,meta,site,line)
                                res=dict(status="CONVERGED",q_requested_kvar=original["q_requested_kvar"],q_controller_status=original["q_controller_status"],legacy_controller_feasible=original["ac_feasible"],ac_evaluations=original["ac_evaluations"],**val)
                            else:
                                res=dict(status="AC_FAILURE",error=original["error"],full_lv_feasible=False,house_feasible=False)
                        if res["status"]=="CONVERGED":
                            checks(res["actual_p_kw"],res["q_selected_kvar"],pv)
                            require(abs(res["actual_p_kw"]-p)<=TOL,"Changed P")
                            if mode=="FIXED_HEAD_Q": require(abs(res["q_selected_kvar"]-q)<=TOL,"Changed fixed Q")
                        rows.append(dict(**base,**res))
                pd.DataFrame(rows).to_csv(OUT/"site_hourly.csv",index=False)
                print("C1A configuration",label,c,rf,"rows",len(rows),flush=True)
    require(len(configurations)==18 and len(passive)==18 and len(head)==2*len(times) and len(rows)==36*len(times),"Complete matrix")
    df=pd.DataFrame(rows)
    require(not df.duplicated(["label","conductor","new_route_factor","timestamp","mode"]).any(),"Duplicate row")
    summary=[]
    for keys,g in df.groupby(["label","conductor","new_route_factor","mode"],sort=True):
        ok=g[g.status.eq("CONVERGED")]
        summary.append(dict(zip(["label","conductor","new_route_factor","mode"],keys),hours=len(g),converged=len(ok),
            full_lv_pass=int(g.full_lv_feasible.sum()),house_pass=int(g.house_feasible.sum()),min_lv=float(ok.all_lv_min_pu.min()) if len(ok) else None,
            max_lv=float(ok.all_lv_max_pu.max()) if len(ok) else None,max_site_v=float(ok.site_v_pu.max()) if len(ok) else None,
            min_site_v=float(ok.site_v_pu.min()) if len(ok) else None,max_branch_loading=float(ok.branch_loading_pct.max()) if len(ok) else None,
            sample_loss_sum_kw=float(ok.loss_kw.sum()) if len(ok) else None))
    pd.DataFrame(head).to_csv(OUT/"head_regressions.csv",index=False)
    pd.DataFrame(passive).to_csv(OUT/"passive_regressions.csv",index=False)
    pd.DataFrame(configurations).to_csv(OUT/"configurations.csv",index=False)
    pd.DataFrame(summary).to_csv(OUT/"summary.csv",index=False)
    (OUT/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    receipt=dict(status="C1A_MATCHED_SCREEN_COMPLETE",sample_hours=len(times),configurations=18,control_groups=36,
        site_case_hours=len(rows),head_regressions=len(head),passive_regressions=len(passive),gross_reference_solves=2,
        source_archive_sha256=sha(raw),preflight_sha256=sha(pre),converged=int(df.status.eq("CONVERGED").sum()),
        full_lv_pass=int(df.full_lv_feasible.sum()),house_pass=int(df.house_feasible.sum()),new_LP=0,
        annual_claim=False,controller="unchanged legacy house-based coordination; Site A and all LV screened separately",
        output_sha256={f.name:sha(f.read_bytes()) for f in sorted(OUT.iterdir())})
    (OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.iterdir()): z.writestr(f.name,f.read_bytes())
    b=buf.getvalue(); enc=base64.b64encode(b).decode("ascii"); chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)
    print("C1A_ARCHIVE "+sha(b)+" "+str(len(b)),flush=True)
    for i,c in enumerate(chunks): print(f"C1A_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    if "--selftest" in sys.argv: selftest()
    else: main()
