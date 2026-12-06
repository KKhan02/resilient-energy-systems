"""C1b.6 selected AAC1/0 annual pair: 4 trajectories per condition, reuse 40 signed sampled rows."""
import argparse, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1b_matched_screen_v1 as c

ROOT=c.ROOT
ROUTES=(1.0,1.6)
SCREEN={
    1.0:(c.BASE+"outputs/c1b_matched_screen_2026-12-06/pipeline_3160195461/","5968f2da1242440838a314214e02aac39df068c074a21e0e9f6b73309cf55f40","c1b",153,140),
    1.6:(c.BASE+"outputs/c1b_route_stress_2026-12-06/pipeline_3160310558/","03b42eeac7f50673ec710f27e5618bcbb5486af4847c183ca18085b66bd7779a","c1b-route",120,120)}
PINS={"case1/workflows/c1b_matched_screen_v1.py":"563c328a4cae078903c916105432616d6a0b7b7d88a821671f11302fa47f2836",
"case1/workflows/c1b_route_stress_v1.py":"d15bb75d8aab1c0fb359faab600510ece35b466093e699554b138d3055d12a6c"}
METRICS=("min_v_pu","max_v_pu","all_lv_min_pu","all_lv_max_pu","site_v_pu","endpoint_v_pu","root_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_p_kw","pcc_q_kvar","pcc_kva","q_selected_kvar","actual_p_kw")+tuple("v_"+h for h in c.HOUSES)
def blob(path):
    return subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)

def screen(rf,pd):
    path,digest,mode,ac,count=SCREEN[rf]
    m=blob(path+"publication_manifest.json")
    c.require(c.sha(m)==digest,"Sample manifest SHA")
    manifest=json.loads(m);c.require(manifest["mode"]==mode,"Sample mode")
    files={}
    for rel,entry in manifest["files"].items():
        c.require(rel.startswith(path),"Sample path scope")
        data=blob(rel);c.require(c.sha(data)==entry["sha256"] and len(data)==entry["bytes"],"Sample member "+rel)
        files[rel[len(path):]]=data
    rec=json.loads(files["receipt.json"])
    c.require(rec["new_AC"]==ac and rec["converged"]==count,"Sample receipt")
    c.require(set(rec["output_sha256"])==set(files)-{"receipt.json"},"Sample receipt coverage")
    for n,d in rec["output_sha256"].items():c.require(c.sha(files[n])==d,"Sample member signature")
    return [pd.read_csv(io.BytesIO(files[n]),parse_dates=["timestamp"],float_precision="round_trip") for n in ("hourly.csv","lines.csv","nodes.csv")]

def name_for(rf,der):
    return ("FIXED_PQ" if der else "LOAD_ONLY")+"_R"+str(round(rf*10))+"_8760.csv"

def parts(lines):
    # All fields use the same normalized physical kW basis.
    upstream=[x for x in lines if not x["name"].startswith("proposed_c1b_")]
    trunk=[x for x in lines if x["name"].startswith("proposed_c1b_") and not x["name"].endswith("_DROP") and x["name"]!="proposed_c1b_U1_SPUR"]
    drops=[x for x in lines if x["name"].startswith("proposed_c1b_") and x["name"].endswith("_DROP")]
    spur=[x for x in lines if x["name"]=="proposed_c1b_U1_SPUR"]
    c.require(len(upstream)==20 and len(trunk)==4 and len(drops)==2 and len(spur)<=1,"Line partition")
    total=lambda a:sum(float(x["loss_kw"]) for x in a)
    return dict(retained_upstream_max_pct=max(float(x["loading_pct"]) for x in upstream),retained_loss_kw=total(upstream),shared_extension_loss_kw=total(trunk),service_drop_loss_kw=total(drops),spur_loss_kw=total(spur),spur_loading_pct=float(spur[0]["loading_pct"]) if spur else 0.,spur_current_a=float(spur[0]["i_a"]) if spur else 0.)

def main(label):
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner only")
    out=ROOT/"remote-research"/("c1b-annual-"+label);out.mkdir(parents=True,exist_ok=False)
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
    for rf in ROUTES:
        hs,ls,ns=screen(rf,pd)
        geo=geometry.copy()
        geo.loc[~geo.edge_id.str.endswith("_DROP"),"tangent_chord_m"]*=rf
        for der in (False,True):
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
    c.require(len(prepared)==4,"Annual configuration coverage")
    print("C1B_ANNUAL_PREFLIGHT_PASS",label,"4 models, 40 qualified sample rows, zero AC",flush=True)
    (out/"source_signatures.json").write_text(json.dumps(dict(historical=signatures,extra=c.EXTRA,workflows=PINS,screens={str(k):v[1] for k,v in SCREEN.items()}),indent=2),encoding="utf-8")
    summaries=[];new_ac=0;reused=0
    for (rf,der),(net,meta,site,line,samples) in prepared.items():
        rows=[]
        for i,t in enumerate(e.index):
            p=float(e.at[t,"inverter_ac_kw"]) if der else 0.;q=float(a.at[t,"q_selected_kvar"]) if der else 0.;pv=float(e.at[t,"pv_dc_available_kw"]);d=float(trace.loc[t].sum())
            base=dict(timestamp=str(t),source_kind="SIGNED_SAMPLE" if t in samples else "NEW_AC",demand_kw=d,scheduled_p_kw=p,archived_q_kvar=q,pv_available_kw=pv)
            if t in samples:
                val=samples[t];reused+=1
            else:
                new_ac+=1
                try:
                    v=c.fixed(net,meta,v6,trace.loc[t],pf,p,q,pp,site,line)
                    val={k:v[k] for k in METRICS}
                    vals=[dict(name=net.line.at[j,"name"],loss_kw=float(net.res_line.at[j,"pl_mw"])*1000/3,loading_pct=float(net.res_line.at[j,"loading_percent"]),i_a=float(net.res_line.at[j,"i_ka"])*1000) for j in meta["line_ids"]]
                    val.update(parts(vals))
                    vm={k:float(net.res_bus.at[j,"vm_pu"]) for k,j in meta["buses"].items()}
                    val.update(min_lv_node=min(vm,key=vm.get),max_lv_node=max(vm,key=vm.get))
                    val.update(status="CONVERGED",full_lv_feasible=v["full_lv_feasible"],house_feasible=v["house_feasible"])
                except pp.LoadflowNotConverged as exc:
                    val=dict(status="AC_FAILURE",error=str(exc),full_lv_feasible=False,house_feasible=False)
            if val["status"]=="CONVERGED":
                c.require(abs(val["actual_p_kw"]-p)<=c.TOL and abs(val["q_selected_kvar"]-q)<=c.TOL,"P/Q parity")
                c.require(abs(val["pcc_p_kw"]-(d-p+val["loss_kw"]))<1e-4,"PCC balance")
                c.require(c.qualified(val["all_lv_min_pu"],val["all_lv_max_pu"],val["max_trafo_pct"],val["max_line_pct"],val["pcc_p_kw"])==val["full_lv_feasible"],"Feasibility parity")
            rows.append(dict(**base,**val))
            if (i+1)%2000==0:print("C1B_ANNUAL_PROGRESS",label,name_for(rf,der),i+1,flush=True)
        df=pd.DataFrame(rows)
        c.require(len(df)==8760 and pd.to_datetime(df.timestamp).equals(pd.Series(e.index)) and int(df.source_kind.eq("SIGNED_SAMPLE").sum())==10,"Annual chronology")
        df.to_csv(out/name_for(rf,der),index=False)
        ok=df[df.status.eq("CONVERGED")];n=len(ok)
        def mx(col):return float(ok[col].max()) if n and col in ok and ok[col].notna().any() else None
        def mn(col):return float(ok[col].min()) if n and col in ok and ok[col].notna().any() else None
        def total(col):return float(ok[col].sum()) if n==8760 else None
        # Do not extrapolate energy or hide nonconvergent hours.
        if n:
            low=int((ok.all_lv_min_pu<.949999).sum());high=int((ok.all_lv_max_pu>1.050001).sum())
            strict=int(((ok.all_lv_min_pu<.969999)|(ok.all_lv_max_pu>1.030001)).sum())
            tr=int((ok.max_trafo_pct>100.0001).sum());li=int((ok.max_line_pct>100.0001).sum());ex=int((ok.pcc_p_kw< -1e-5).sum())
        else:low=high=strict=tr=li=ex=0
        summary=dict(label=label,route_factor=rf,mode="FIXED_PQ" if der else "LOAD_ONLY",hours=8760,reused=10,new_AC=8750,converged=n,passed=int(df.full_lv_feasible.sum()),nonconverged=8760-n,low_lv=low,high_lv=high,strict_lv_out=strict,trafo_over=tr,line_over=li,export=ex,min_lv=mn("all_lv_min_pu"),max_lv=mx("all_lv_max_pu"),min_h01=mn("v_H01"),min_h02=mn("v_H02"),max_site=mx("site_v_pu"),max_trafo_pct=mx("max_trafo_pct"),max_line_pct=mx("max_line_pct"),max_retained_pct=mx("retained_upstream_max_pct"),max_spur_pct=mx("spur_loading_pct"),loss_kwh=total("loss_kw"),retained_loss_kwh=total("retained_loss_kw"),extension_loss_kwh=total("shared_extension_loss_kw"),drop_loss_kwh=total("service_drop_loss_kw"),spur_loss_kwh=total("spur_loss_kw"),pcc_import_kwh=float(ok.pcc_p_kw.clip(lower=0).sum()) if n==8760 else None,pcc_export_kwh=float((-ok.pcc_p_kw).clip(lower=0).sum()) if n==8760 else None,demand_kwh=float(df.demand_kw.sum()),inverter_kwh=float(df.scheduled_p_kw.sum()))
        summaries.append(summary)
        pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
        print("C1B_ANNUAL_CONFIG "+json.dumps(summary,allow_nan=False),flush=True)
    c.require(new_ac==35000 and reused==40 and len(summaries)==4,"Annual exact scope")
    receipt=dict(status="C1B_SELECTED_ANNUAL_COMPLETE",label=label,configurations=4,annual_case_hours=35040,new_AC=new_ac,reused_sample_rows=reused,new_LP=0,converged=sum(x["converged"] for x in summaries),passed=sum(x["passed"] for x in summaries),source_archive_sha256=c.sha(raw),preflight_sha256=c.sha(pre),screens={str(k):v[1] for k,v in SCREEN.items()},output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(out.iterdir())})
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding="utf-8")
    print("C1B_ANNUAL_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--factor",required=True,choices=[x[2] for x in c.FACTORS])
    main(ap.parse_args().factor)
