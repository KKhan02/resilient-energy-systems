"""C1.2: bounded original-head baseline reproduction, no Site A or new conductor."""
import hashlib, io, json, os, subprocess, sys, zipfile, base64
from pathlib import Path
from case1.workflows.c1_reference_user_artifact_v1 import ROOT, DEST, verify, require, sha

OUT = ROOT / "remote-research/c1-head-preflight"
PINS = {
    "case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/input_manifest_v6_2.json": "2ff7eb9c1f28f12efc11aca9b366e5277da72a62f6d7709f47dc3841b6e71d69",
    "case1/studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py": "7c0ecb05230807c4ed206f0fea36fc6af68b9d4744cec7adb18f3ce6109f95c8",
    "case1/studies/ac_aware_redispatch_v1/fixed_hardware.py": "126ecaf3127814abde12ec287f280af3e653c1f22bfd096b9c39c6d48afeebd4",
    "case1/studies/pypsa_joint_optimization_v1/model.py": "4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab",
    "case1/studies/epm_gis_pandapower_v1/run_epm_validation.py": "f7358f23de8d5c499e6c89efd40edccdff2ed2c64463273de8e522f29c66356e",
    "case1/studies/epm_gis_pandapower_v1/epm_topology.py": "0f25b37dd5cfba71c872701ab6c301da636805b303ed9744dec5e2dbcd0821d7",
    "case1/studies/epm_gis_pandapower_v1/hil_voltvar.py": "9a63bd182b7c1ac29e15afdfbe7fe6f67d5402a9ad655b6dcd8a4bddefe70b5c",
    "case1/studies/epm_gis_pandapower_v1/coordinated_q_control.py": "10560af0fedfa9a92f72621ac775273be59eca0493fdf2eed4b4ec8d26504325",
    "case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/fixed_house_to_profile_map.csv": "6a158461213a834247eaf9fc351a41708cd883e981536a71f997c3707d1363ac",
    "case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/household_profiles_2025_excel_35.csv": "0c55b8dbe534c083d1ffeb39d41c52dd95a2c1f8013d72eb284e5ffa91ccbfd3",
    "case1/studies/epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson": "adfa33a8a01b0b33ee449c69924515fed05ad49665868e8c1ae8ba5d047c1bab",
    "case1/studies/epm_gis_pandapower_v1/data/houses_candidate_associations.csv": "ad830d00739180d41755605b79d3091abbd9d4e3804779d526f8b33012cf50b9"
}
CASE = "A1_94022_min_cost_ref"
HOUSES = ["H01","H02","H26","H27","H28","H29","H34","H35"]
FACTORS = [(0.98,1.0,"PF98_L10"),(0.95,1.6,"PF95_L16")]
FID = {"47053070":67,"47053086":86,"47053100":50,"47053118":29,"47053143":29,"47053144":27}
METRICS = ["gross_demand_kw","inverter_ac_kw","q_selected_kvar","q_requested_kvar","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","pcc_kva"]
TOL = 1e-7

def normalized(raw, expected):
    options = [(raw,"EXACT")]
    if b"\r" not in raw:
        options.append((raw.replace(b"\n",b"\r\n"),"LF_TO_CRLF"))
    elif b"\r" not in raw.replace(b"\r\n",b"") and b"\n" not in raw.replace(b"\r\n",b""):
        options.append((raw.replace(b"\r\n",b"\n"),"CRLF_TO_LF"))
    for data,mode in options:
        if sha(data)==expected:
            return data,mode
    raise ValueError("Signed bytes cannot be reproduced")

def main():
    require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner only")
    OUT.mkdir(parents=True,exist_ok=False)
    raw = verify(DEST)
    signatures = []
    for rel,expected in PINS.items():
        path=ROOT/rel
        blob=subprocess.check_output(["git","show","HEAD:"+rel],cwd=ROOT)
        _,blob_mode=normalized(blob,expected)
        before=path.read_bytes()
        exact,mode=normalized(before,expected)
        if before!=exact:
            path.write_bytes(exact)
        require(sha(path.read_bytes())==expected,"Checkout hash "+rel)
        signatures.append(dict(path=rel,expected=expected,git_blob_sha256=sha(blob),blob_mode=blob_mode,checkout_mode=mode))
    (OUT/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    import numpy as np
    import pandas as pd
    import pandapower as pp
    import networkx as nx
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    require(ids==HOUSES and abs(float(trace.sum().sum())-15184)<1e-5,"Cohort/demand")
    from run_epm_validation import build_net
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name):
            return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(CASE+"_HEAD_RESERVE_8760.csv")
        require(trace.index.equals(e.index),"Dispatch chronology")
        require(np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"Hourly load identity")
        rows=[];graphs=[];reports=[]
        for pf,lf,label in FACTORS:
            a=frame(CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv")
            require(a.index.equals(e.index) and a.status.eq("CONVERGED").all(),"AC chronology/status")
            require(a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"AC factors")
            terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
            net,meta=build_net(terr,"head")
            g=terr.graph
            require(terr.root=="N90943730" and "N91732752" in g and nx.is_tree(g),"Original endpoint/tree")
            require(terr.line_count==6 and float(terr.trafo["kva"])==5.0 and set(meta["loads"])==set(ids),"Graph/house/rating")
            require(meta["node"]==terr.root and meta["inv_bus"]==meta["buses"][terr.root],"Head inverter")
            lens={}
            edges=[]
            for u,v,d in g.edges(data=True):
                x,y=sorted((u,v))
                edges.append(dict(u=x,v=y,kind=d["kind"],fid=str(d["source_fid"]),material=str(d["material"]),calibre=str(d["calibre"]),length_m=float(d["length_m"])))
                if d["kind"]=="gis_lv":
                    k=str(d["source_fid"]);lens[k]=lens.get(k,0)+float(d["length_m"])
            require(set(lens)==set(FID) and all(abs(lens[k]-FID[k])<.02 for k in FID),"Six original GIS lengths")
            require(any(d["kind"]=="gis_lv" and str(d["source_fid"])=="47053144" for _,_,d in g.edges("N91732752",data=True)),"Endpoint FID identity")
            graph=dict(factor=lf,root=terr.root,endpoint="N91732752",nodes=[dict(node=n,x=float(d["x"]),y=float(d["y"]),kind=d["type"]) for n,d in sorted(g.nodes(data=True))],edges=sorted(edges,key=lambda d:(d["u"],d["v"])),attachments=sorted(terr.attachments,key=lambda x:x["house"]),gis_lengths_m=lens)
            payload=json.dumps(graph,sort_keys=True,allow_nan=False).encode()
            (OUT/("graph_"+label+".json")).write_bytes(payload)
            graphs.append(dict(label=label,sha256=sha(payload),nodes=len(g),edges=g.number_of_edges(),gis_length_m=sum(lens.values()),service_length_m=sum(d["length_m"] for d in edges if d["kind"]=="assumed_service"),endpoint_degree=g.degree("N91732752")))
            selected={}
            def add(t,reason):
                selected.setdefault(t,[]).append(reason)
            for col,method in [("min_v_pu","idxmin"),("max_v_pu","idxmax"),("max_trafo_pct","idxmax"),("max_line_pct","idxmax"),("loss_kw","idxmax")]:
                add(getattr(a[col],method)(),col+"_"+method)
            add(e.demand_kw.idxmax(),"peak_load")
            add(e.inverter_ac_kw.idxmax(),"peak_inverter")
            add(a.q_selected_kvar.abs().idxmax(),"peak_abs_Q")
            day=e.pv_dc_available_kw.gt(1e-9)
            require(day.any() and (~day).any(),"Day/night availability")
            add(e.index[day][0],"day_control")
            add(e.index[~day][0],"night_control")
            require(len(selected)<=10,"Bounded sample")
            for t,reasons in sorted(selected.items()):
                actual=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(e.at[t,"inverter_ac_kw"]),8.,float(e.at[t,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
                expected=a.loc[t]
                require(actual["status"]=="CONVERGED","Baseline nonconvergence")
                require(actual["night_reactive_disabled"]==bool(expected.night_reactive_disabled),"Night Q mismatch")
                require(bool(actual["ac_feasible"])==bool(expected.ac_feasible),"Feasibility mismatch")
                delta={k:abs(float(actual[k])-float(expected[k])) for k in METRICS}
                require(all(np.isfinite(list(delta.values()))) and max(delta.values())<=TOL,"AC parity "+str(t)+" "+str(delta))
                row=dict(label=label,timestamp=str(t),reasons=";".join(reasons),**{"actual_"+k:float(actual[k]) for k in METRICS},**{"stored_"+k:float(expected[k]) for k in METRICS},max_delta=max(delta.values()))
                rows.append(row)
                pd.DataFrame(rows).to_csv(OUT/"baseline_replay.csv",index=False)
            reports.append(dict(label=label,hours=len(selected),max_delta=max(x["max_delta"] for x in rows if x["label"]==label)))
    result=dict(status="C1_HEAD_BASELINE_PREFLIGHT_PASS",source_archive_sha256=sha(raw),source_hashes=len(signatures),graphs=graphs,regressions=reports,new_AC_case_hours=len(rows),new_LP=0,new_site_branches=0)
    (OUT/"receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.iterdir()):
            z.writestr(path.name,path.read_bytes())
    b=archive.getvalue()
    encoded=base64.b64encode(b).decode("ascii");chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    print("C1_PREFLIGHT_RECEIPT "+json.dumps(result,allow_nan=False),flush=True)
    print("C1_PREFLIGHT_ARCHIVE "+sha(b)+" "+str(len(b)),flush=True)
    for i,c in enumerate(chunks):
        print(f"C1_PREFLIGHT_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":
    main()
