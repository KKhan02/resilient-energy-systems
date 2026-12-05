"""C1a.6: one chronological fixed-hardware LP per affected case, then annual nonlinear replay.
Sampled P corridors are hypotheses, not continuous certificates. No new equipment or costs.
"""
import argparse, base64, io, json, math, os, subprocess, sys, zipfile
from case1.workflows import c1a_matched_site_screen_v1 as c
from case1.workflows import c1a_night_p_region_v1 as n
from case1.workflows import c1a_night_p_artifact_audit_v1 as audit
from case1.workflows.c1a_day_q_correction_v1 import ARCHIVES, BASE, QUEUE_SHA
ROOT=c.ROOT
NIGHT=audit.BASE
AUDIT_SHA="0a6f9d1ed2a9032ead93f880a72bff15d15b38772f145627396d6af0b2577738"
NIGHT_SHA={"PF98_L10":"67c5fbbf8b26c1853d07e262e27cad1624cd8540b3606346f679e5dacb594edd",
           "PF95_L16":"6c934549a1dc5da2f986b8e79ab716a33950598b09801e9eb570c636064e6e38"}
DAY_COUNTS={"PF98_L10":{1.3:0,1.6:8},"PF95_L16":{1.3:0,1.6:2}}
BAT=8.610383666211986
REPLAY_TOL=1e-7

def choose_q(p,pv,q0,day_q=None):
    if pv<=1e-9:
        c.require(day_q is None,"Day witness at night")
        return 0.
    cap=min(c.Q_RATIO*c.S,math.sqrt(max(0.,c.S**2-p**2)))
    if day_q is not None:
        c.require(abs(day_q)<=cap+1e-6,"Day witness capability")
        return day_q
    return max(-cap,min(cap,q0))

def test():
    c.selftest()
    c.require(choose_q(4.,0.,1.)==0. and choose_q(8.,1.,-2.)==0.,"Night and capability")
    c.require(choose_q(3.,1.,0.,-1.2)==-1.2 and choose_q(3.,1.,1.)==1.,"Day policy")
    c.require(sum(sum(v.values()) for v in n.EXPECTED.values())==883,"Night coverage")
    c.require(sum(sum(v.values()) for v in DAY_COUNTS.values())==10,"Day coverage")
    print("C1A6 contracts PASS",flush=True)

def signed_zip(raw,prefix):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[k for k in z.namelist() if not k.endswith("/")]
        c.require(len(names)==len(set(names)) and z.testzip() is None,"Archive CRC/member identity")
        r=json.loads(z.read(prefix+"receipt.json"))
        c.require(set(names)=={prefix+k for k in set(r["output_sha256"])|{"receipt.json"}},"Archive membership")
        f={k:z.read(prefix+k) for k in r["output_sha256"]}
        for k,b in f.items():c.require(c.sha(b)==r["output_sha256"][k],"Member "+k)
    return r,f

def main(label):
    test()
    c.require(os.environ.get("CI_PROJECT_ID")=="88036556" and os.environ.get("CI_COMMIT_REF_PROTECTED")=="true","Protected runner")
    out=ROOT/"remote-research"/("c1a-redispatch-"+label)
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
        if before!=exact:path.write_bytes(exact)
        c.require(c.sha(path.read_bytes())==expected,"Source pin "+rel)
        signatures.append(dict(path=rel,expected=expected,blob_mode=bm,checkout_mode=mode))
    pre=c.PRE.read_bytes()
    c.require(c.sha(pre)==c.PRE_SHA,"Graph archive")
    ab,_=c.normalized((NIGHT/"raw_audit/audit.json").read_bytes(),AUDIT_SHA)
    ar=json.loads(ab)
    c.require(ar["status"]=="C1A5_RAW_AUDIT_PASS" and ar["events"]==883 and ar["probes"]==24015 and ar["replays"]==883 and all(j["max_replay_delta"]==0 for j in ar["jobs"]),"C1a.5 closed")
    job=audit.CONFIG[label][0]
    nr=(NIGHT/label/("ORIGINAL_JOB_"+str(job)+"_ARTIFACTS.zip")).read_bytes()
    c.require(c.sha(nr)==NIGHT_SHA[label],"Night original SHA")
    receipt,night=signed_zip(nr,"remote-research/c1a-night-p-"+label+"/")
    c.require(receipt["label"]==label and receipt["events"]==sum(n.EXPECTED[label].values()) and receipt["unresolved_sample_boundaries"]==0 and receipt["rescued"]==receipt["events"],"Night gate")
    day=(n.DAY/"C1A4_ORIGINAL.zip").read_bytes()
    c.require(c.sha(day)==n.DAY_SHA,"Day SHA")
    dr,dfiles=signed_zip(day,"")
    c.require(dr["events"]==10,"Day gate")
    da,_=c.normalized((n.DAY/"audit.json").read_bytes(),n.AUDIT_SHA)
    dcheck=json.loads(da)
    c.require(dcheck["status"]=="PASS" and dcheck["site_aware_rescued"]==10,"Day audit")
    aj,ah=ARCHIVES[label]
    annual=(BASE/label/("ORIGINAL_JOB_"+str(aj)+"_ARTIFACTS.zip")).read_bytes()
    c.require(c.sha(annual)==ah,"Annual source SHA")
    aa,afiles=signed_zip(annual,"remote-research/c1a-annual-"+label+"/")
    qb,_=c.normalized((BASE/"raw_audit/failure_events.csv").read_bytes(),QUEUE_SHA)
    import numpy as np
    import pandas as pd
    import networkx as nx
    import pandapower as pp
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net,LV_V_KV
    from epm_topology import conductor_params
    sys.path.insert(0,str(ROOT/"case1/studies/ac_aware_redispatch_v1"))
    from fixed_hardware import Hardware,solve_fixed,physical_soc_floor_usable_kwh
    import fixed_hardware as fh
    import model
    c.require(__import__("pathlib").Path(fh.__file__).resolve()==ROOT/"case1/studies/ac_aware_redispatch_v1/fixed_hardware.py","Fixed solver module identity")
    c.require(__import__("pathlib").Path(model.__file__).resolve()==ROOT/"case1/studies/pypsa_joint_optimization_v1/model.py","Energy module identity")
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def frame(name):return pd.read_csv(io.BytesIO(z.read("remote-research/"+name)),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        e=frame(c.CASE+"_HEAD_RESERVE_8760.csv")
        a=frame(c.CASE+"_RESERVE_"+label+"_ANNUAL_AC.csv")
        report=json.loads(z.read("remote-research/A1_HEAD_RESERVE_ANNUAL_REPORT.json"))
    hw0=[x for x in report["energy_results"] if x["case"]==c.CASE]
    c.require(len(hw0)==1,"Hardware source")
    hw0=hw0[0]
    c.require(hw0["pv_panels"]==27 and hw0["battery_modules"]==5 and abs(float(hw0["battery_power_dc_kw"])-BAT)<c.TOL and float(hw0["inverter_kva"])==8.,"Exact hardware")
    dem=trace.sum(axis=1)
    c.require(ids==c.HOUSES and dem.index.equals(e.index) and a.index.equals(e.index) and e.index.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and np.allclose(dem,e.demand_kw,atol=c.TOL,rtol=0) and abs(float(dem.sum())-15184)<1e-5,"Chronology/demand")
    c.require(a.status.eq("CONVERGED").all() and a.load_pf.eq(pf).all() and a.length_factor.eq(lf).all(),"AC factors")
    # Same energy settings as the original signed head reserve source (8114e85).
    hw=Hardware(27,5,BAT,8.,5.,1.,.98,"zero",0.,0.)
    pv=e.pv_dc_available_kw/(hw.panels*model.PANEL_KW)
    c.require(np.isfinite(pv).all() and pv.min()>=0 and pv.max()<=1.00001,"PV normalization")
    c.require(abs(model.ETA_INV-.95)<1e-12 and abs(model.ETA_BAT-math.sqrt(.95))<1e-12,"Conversion identity")
    terr=v6.new_territory(ROOT,"A1","94022",ids,lf)
    g=c.graph_payload(terr);g["factor"]=lf
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        c.require(nx.is_tree(terr.graph) and terr.trafo["kva"]==5. and json.dumps(g,sort_keys=True,allow_nan=False).encode()==z.read("graph_"+label+".json"),"Original graph")
    ev=pd.read_csv(io.BytesIO(night["events.csv"]),parse_dates=["timestamp"])
    comp=pd.read_csv(io.BytesIO(night["components.csv"]),parse_dates=["timestamp"])
    dy=pd.read_csv(io.BytesIO(dfiles["events.csv"]),parse_dates=["timestamp"])
    queue=pd.read_csv(io.BytesIO(qb),parse_dates=["timestamp"])
    c.require(len(queue)==893 and len(dy)==10,"Failure universe")
    c.require(len(ev)==len(comp) and ev.sampled_components.eq(1).all() and ev.unresolved_sample_boundaries.eq(0).all(),"One sampled region per event")
    (out/"source_signatures.json").write_text(json.dumps(signatures,indent=2),encoding="utf-8")
    summaries=[]; rawfiles=[]
    def check_energy(t,cor):
        c.require(t.index.equals(e.index) and len(t)==8760 and np.isfinite(t.select_dtypes(include="number").to_numpy()).all(),"Energy rows")
        c.require(np.allclose(t.demand_kw,dem,atol=c.TOL,rtol=0) and np.allclose(t.pv_dc_available_kw,e.pv_dc_available_kw,atol=c.TOL,rtol=0),"Frozen inputs")
        c.require(t.unserved_kw.abs().max()<=1e-6 and t.grid_export_kw.abs().max()<=1e-6,"ENS/export")
        c.require(t.battery_soc_usable_kwh.min()>=physical_soc_floor_usable_kwh(5,.20)-1e-5 and t.battery_soc_usable_kwh.max()<=5*(17.3/4)+1e-5,"SOC")
        charge=t.battery_charge_dc_kw;dis=t.battery_discharge_dc_kw
        c.require(charge.min()>=-1e-6 and dis.min()>=-1e-6 and charge.max()<=BAT+1e-5 and dis.max()<=BAT*model.ETA_BAT+1e-5,"Battery power")
        c.require(not ((charge>1e-6)&(dis>1e-6)).any(),"Simultaneous battery operation")
        dc=t.pv_dc_generated_kw+dis-charge-t.inverter_ac_kw/model.ETA_INV
        ac=t.inverter_ac_kw+t.grid_import_kw+t.unserved_kw-t.grid_export_kw-t.demand_kw
        soc=t.battery_soc_usable_kwh.to_numpy()
        sb=soc-np.roll(soc,1)-model.ETA_BAT*charge.to_numpy()+dis.to_numpy()/model.ETA_BAT
        c.require(max(float(dc.abs().max()),float(ac.abs().max()),float(np.abs(sb).max()))<=1e-5,"AC/DC/cyclic SOC balance")
        c.require((charge<=t.pv_dc_generated_kw+1e-6).all(),"No grid charging")
        c.require(t.inverter_ac_kw.min()>=-1e-7 and t.inverter_ac_kw.max()<=8.+1e-7,"Inverter rating")
        for ts,(lo,hi) in cor.items():c.require(lo-1e-6<=float(t.at[ts,"inverter_ac_kw"])<=hi+1e-6,"P corridor")
        return dict(ac_residual_kw=float(ac.abs().max()),dc_residual_kw=float(dc.abs().max()),soc_residual_kwh=float(np.abs(sb).max()))
    check_energy(e,{})
    for rf in (1.3,1.6):
        name="AAC_4_R"+str(round(rf*10))
        old=pd.read_csv(io.BytesIO(afiles[name+"_8760.csv"]),parse_dates=["timestamp"]).set_index("timestamp")
        c.require(old.index.equals(e.index) and old.status.eq("CONVERGED").all(),"Annual baseline")
        x=ev[ev.new_route_factor==rf].set_index("timestamp")
        xc=comp[comp.new_route_factor==rf].set_index("timestamp")
        y=dy[(dy.label==label)&(dy.new_route_factor==rf)].set_index("timestamp")
        qx=queue[(queue.label==label)&(queue.new_route_factor==rf)].set_index("timestamp")
        c.require(x.index.is_unique and xc.index.is_unique and y.index.is_unique and len(x)==n.EXPECTED[label][rf] and len(y)==DAY_COUNTS[label][rf],"Exact event counts")
        c.require(set(x.index)==set(xc.index) and set(x.index).isdisjoint(y.index) and set(qx.index)==set(x.index)|set(y.index) and set(old.index[~old.full_lv_feasible])==set(qx.index),"Exact event key parity")
        corridors={}; targets=[]
        for ts,row in x.iterrows():
            lo,hi=float(row.sample_min_p_kw),float(row.sample_max_p_kw)
            cc=xc.loc[ts]
            c.require(0<=lo<=float(row.selected_p_kw)<=hi<=8. and abs(lo-cc.sample_min_p_kw)<1e-10 and abs(hi-cc.sample_max_p_kw)<1e-10 and float(e.at[ts,"pv_dc_available_kw"])<=1e-9,"Sampled corridor")
            c.require(abs(float(row.scheduled_p_kw)-float(e.at[ts,"inverter_ac_kw"]))<c.TOL,"Night source P")
            corridors[ts]=(lo,hi)
            targets.append(dict(timestamp=str(ts),kind="SAMPLED_NIGHT_P",lo_kw=lo,hi_kw=hi,original_p_kw=float(row.scheduled_p_kw),day_q_kvar=None))
        for ts,row in y.iterrows():
            p=float(e.at[ts,"inverter_ac_kw"]);q=float(row.nearest_q_kvar)
            c.require(abs(p-row.scheduled_p_kw)<c.TOL and e.at[ts,"pv_dc_available_kw"]>1e-9 and math.isfinite(q),"Day witness")
            c.checks(p,q,float(e.at[ts,"pv_dc_available_kw"]))
            corridors[ts]=(p,p)
            targets.append(dict(timestamp=str(ts),kind="EXACT_DAY_P_Q_WITNESS",lo_kw=p,hi_kw=p,original_p_kw=p,day_q_kvar=q))
        pd.DataFrame(targets).to_csv(out/(name+"_targets.csv"),index=False)
        config=dict(label=label,conductor="AAC 4",new_route_factor=rf,pf=pf,existing_service_factor=lf,night_targets=len(x),day_targets=len(y))
        try:
            t,sm=solve_fixed(ROOT,hw,dem,pv,corridors,.20)
        except RuntimeError as err:
            if "Fixed hardware P corridor solve" not in str(err):raise
            summaries.append(dict(**config,status="LP_NOT_OPTIMAL",reason=str(err),new_LP=1,new_AC=0))
            pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
            print("C1A6_CONFIG "+json.dumps(summaries[-1]),flush=True)
            continue
        residual=check_energy(t,corridors)
        ep=out/(name+"_energy.csv")
        t.to_csv(ep,index=True,float_format="%.10f")
        t=pd.read_csv(ep,parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        residual=check_energy(t,corridors)
        rawfiles.append(ep.name)
        net,meta=build_net(terr,"head")
        site,line,pars=c.add_site(net,meta,"4",rf,pp,conductor_params,LV_V_KV)
        c.relocate(net,meta,site)
        rows=[]
        for i,ts in enumerate(e.index):
            p=max(0.,float(t.at[ts,"inverter_ac_kw"]))
            pvkw=float(t.at[ts,"pv_dc_available_kw"])
            q0=float(a.at[ts,"q_selected_kvar"])
            dq=None
            if ts in y.index:
                c.require(abs(p-float(y.at[ts,"scheduled_p_kw"]))<=1e-6,"Exact day P")
                dq=float(y.at[ts,"nearest_q_kvar"])
            q=choose_q(p,pvkw,q0,dq)
            c.checks(p,q,pvkw)
            base=dict(timestamp=str(ts),demand_kw=float(dem.at[ts]),scheduled_p_kw=p,scheduled_q_kvar=q,pv_available_kw=pvkw,original_p_kw=float(e.at[ts,"inverter_ac_kw"]),original_q_kvar=q0,
                original_full_lv_feasible=bool(old.at[ts,"full_lv_feasible"]),target=ts in corridors)
            try:
                v=c.fixed(net,meta,v6,trace.loc[ts],pf,p,q,pp,site,line)
                c.require(abs(v["actual_p_kw"]-p)<=c.TOL and abs(v["q_selected_kvar"]-q)<=c.TOL,"AC injection parity")
                balance=abs(v["pcc_p_kw"]-(float(dem.at[ts])-p+v["loss_kw"]))
                c.require(balance<=1e-4,"AC balance")
                # Unchanged commands must reproduce the archived annual case.
                same=abs(p-float(old.at[ts,"scheduled_p_kw"]))<=1e-9 and abs(q-float(old.at[ts,"archived_q_kvar"]))<=1e-9
                delta=max(abs(v[k]-float(old.at[ts,k])) for k in audit.FIELDS) if same else None
                if same:c.require(delta<=REPLAY_TOL and bool(v["full_lv_feasible"])==bool(old.at[ts,"full_lv_feasible"]),"Unchanged annual replay")
                row=dict(status="CONVERGED",unchanged_replay=same,replay_delta=delta,active_balance_residual_kw=balance,**v)
            except pp.LoadflowNotConverged as err:
                row=dict(status="AC_FAILURE",error=str(err),full_lv_feasible=False,house_feasible=False,unchanged_replay=False)
            rows.append(dict(**base,**row))
            if (i+1)%2000==0:print("C1A6 annual",label,name,i+1,flush=True)
        d=pd.DataFrame(rows)
        c.require(len(d)==8760 and pd.to_datetime(d.timestamp).equals(pd.Series(e.index)),"AC chronology")
        ap=out/(name+"_ac.csv");d.to_csv(ap,index=False);rawfiles.append(ap.name)
        ok=d[d.status.eq("CONVERGED")];bad=d[~d.full_lv_feasible]
        d.loc[~d.full_lv_feasible].to_csv(out/(name+"_failures.csv"),index=False)
        c.require(len(ok)>0,"No AC convergence")
        annual_complete=len(ok)==8760
        def kpi(z):
            return dict(import_kwh=float(z.grid_import_kw.sum()),curtail_dc_kwh=float(z.curtailed_pv_dc_kw.sum()),battery_charge_dc_kwh=float(z.battery_charge_dc_kw.sum()),battery_discharge_dc_kwh=float(z.battery_discharge_dc_kw.sum()),soc_min_kwh=float(z.battery_soc_usable_kwh.min()),soc_max_kwh=float(z.battery_soc_usable_kwh.max()),self_sufficiency_pct=float(100*(1-z.grid_import_kw.sum()/dem.sum())))
        summary=dict(**config,status="ANNUAL_AC_COMPLETE",new_LP=1,new_AC=8760,converged=len(ok),full_lv_pass=int(d.full_lv_feasible.sum()),house_pass=int(d.house_feasible.sum()),old_failures=int((~d.original_full_lv_feasible).sum()),rescued=int((~d.original_full_lv_feasible&d.full_lv_feasible).sum()),new_failures=int((d.original_full_lv_feasible&~d.full_lv_feasible).sum()),unresolved_targets=int((d.target&~d.full_lv_feasible).sum()),unchanged_replays=int(d.unchanged_replay.sum()),max_replay_delta=float(ok.replay_delta.dropna().max()) if ok.replay_delta.notna().any() else None,
            changed_p_hours=int((abs(t.inverter_ac_kw-e.inverter_ac_kw)>1e-6).sum()),changed_q_hours=int((abs(d.scheduled_q_kvar-d.original_q_kvar)>1e-6).sum()),min_lv=float(ok.all_lv_min_pu.min()),max_lv=float(ok.all_lv_max_pu.max()),min_site=float(ok.site_v_pu.min()),max_site=float(ok.site_v_pu.max()),max_trafo=float(ok.max_trafo_pct.max()),max_line=float(ok.max_line_pct.max()),min_pcc_kw=float(ok.pcc_p_kw.min()),max_ac_balance_kw=float(ok.active_balance_residual_kw.max()),
            losses_kwh=float(ok.loss_kw.sum()) if annual_complete else None,baseline_losses_kwh=float(old.loss_kw.sum()),pcc_import_kwh=float(ok.pcc_p_kw.clip(lower=0).sum()) if annual_complete else None,baseline_pcc_import_kwh=float(old.pcc_p_kw.clip(lower=0).sum()),
            baseline_energy=kpi(e),redispatch_energy=kpi(t),energy_annual_equipment_usd=float(sm["annual_equipment_usd"]),energy_annual_total_usd=float(sm["annual_total_usd"]),**residual)
        summaries.append(summary)
        pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
        print("C1A6_CONFIG "+json.dumps(summary,allow_nan=False),flush=True)
    c.require(len(summaries)==2,"Configuration completeness")
    (out/"summary.json").write_text(json.dumps(summaries,indent=2,allow_nan=False),encoding="utf-8")
    rec=dict(status="C1A6_CHRONOLOGICAL_COMPLETE",label=label,configurations=2,night_targets=sum(n.EXPECTED[label].values()),day_targets=sum(DAY_COUNTS[label].values()),new_LP=sum(x["new_LP"] for x in summaries),new_AC=sum(x["new_AC"] for x in summaries),summaries=summaries,raw_files=rawfiles,source_sha256=c.sha(raw),annual_sha256=ah,night_sha256=c.sha(nr),day_sha256=c.sha(day),raw_audit_sha256=AUDIT_SHA,energy_pf=.98,energy_loading_pu=1.,continuous_interval_claim=False,causal_claim=False,output_sha256={f.name:c.sha(f.read_bytes()) for f in sorted(out.iterdir())})
    (out/"receipt.json").write_text(json.dumps(rec,indent=2,allow_nan=False),encoding="utf-8")
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.name not in rawfiles:z.writestr(f.name,f.read_bytes())
    b=buf.getvalue();enc=base64.b64encode(b).decode("ascii");chunks=[enc[i:i+4000] for i in range(0,len(enc),4000)]
    print("C1A6_RECEIPT "+json.dumps(rec,allow_nan=False),flush=True)
    print("C1A6_ARCHIVE "+c.sha(b)+" "+str(len(b)),flush=True)
    for i,x in enumerate(chunks):print(f"C1A6_CHUNK {i+1}/{len(chunks)} {x}",flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label",choices=list(n.EXPECTED))
    ap.add_argument("--selftest",action="store_true")
    args=ap.parse_args()
    if args.selftest:test()
    elif args.label:main(args.label)
    else:ap.error("--label required")
