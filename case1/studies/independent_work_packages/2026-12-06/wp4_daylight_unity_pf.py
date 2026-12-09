"""WP4.5d: exact same-P daylight unity-PF counterfactual, B6 R70 R40."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT, BASE, gate, require, sha, canonical, destination, publish_exact, prepare, raw
from wp2_retention_cross_annual import strict, CLOCK_STR
from wp4_voltage_sensor_placement import SOURCE, DIRS, compare

MODE = "wp4-daylight-unity-pf"
ART = ROOT / "remote-research" / MODE
NAMES = ("counterfactual.csv", "regressions.csv", "summary.csv", "receipt.json")
EXPECTED = {"M1":(5166,539,232), "M2":(5167,319,104), "M3":(5167,51,2)}
FIELDS = ("status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar")
def produce():
    pipeline = gate()
    pins = json.loads(raw("HEAD",BASE+"wp4_controller_implementation_2026-12-08/source_manifest.json"))
    require(pins["ref"]==SOURCE,"Source ref")
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    ART.mkdir(parents=True,exist_ok=False)
    results=[]; regressions=[]; summaries=[]; new=0; reused=0
    for fac,(folder,pf,length,_) in DIRS.items():
        tables=[]
        for n in ("B6_annual.csv","oracle.csv"):
            path=BASE+folder+n; blob=raw(SOURCE,path); pin=pins["files"][path]
            require(len(blob)==pin["bytes"] and sha(blob)==pin["sha256"],"Exact source "+path)
            tables.append(pd.read_csv(io.BytesIO(blob),float_precision="round_trip"))
        a,o=tables
        require(a.timestamp_lst.tolist()==CLOCK_STR and a.strict_nominal.all(),"Annual reference")
        day=a[a.pv_dc_available_kw.gt(1e-9)].set_index("timestamp_lst")
        require(len(day)==4407 and day.index.is_unique,"Daylight clock")
        require(np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Demand")
        probes=o[o.timestamp_lst.isin(day.index)].copy()
        probes["is_final"]=[abs(float(p)-float(day.at[t,"inverter_ac_kw"]))<=1e-10 for t,p in zip(probes.timestamp_lst,probes.request_p_kw)]
        require(probes.status.eq("CONVERGED").all() and probes.strict_nominal.all(),"Archived strict feasibility")
        require(not probes.duplicated(["timestamp_lst","request_p_kw"]).any(),"Duplicate requests")
        final=probes[probes.is_final]
        require(len(final)==4407 and final.timestamp_lst.is_unique,"Exact final coverage")
        require(all(abs(float(q)-float(day.at[t,"q_selected_kvar"]))<=1e-10 for t,q in zip(final.timestamp_lst,final.q_selected_kvar)),"Final Q parity")
        require((probes.q_selected_kvar>=0).all(),"Expected no absorption")
        nz=probes[probes.q_selected_kvar.ne(0.)]
        zero=probes[probes.q_selected_kvar.eq(0.)]
        require((len(probes),len(nz),int(nz.is_final.sum()))==EXPECTED[fac],"Exact scope")
        require(len(nz)+len(zero)==len(probes),"Q partition")
        terr=v6.new_territory(ROOT,"A0","94022",ids,length)
        net,meta=build_net(terr,"head")
        require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
        def solve(old,ratio):
            nonlocal new
            require(new<915,"Bounded AC scope")
            new+=1
            ts=old["timestamp_lst"]; t=pd.Timestamp(ts); p=float(old["request_p_kw"])
            w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,p,8.,float(day.at[ts,"pv_dc_available_kw"]),ratio,9,"pvbess",pp)
            require(abs(float(w["inverter_ac_kw"])-p)<=1e-8,"P identity")
            require(abs(float(w["gross_demand_kw"])-float(day.at[ts,"demand_kw"]))<1e-6,"Demand identity")
            return w
        # Independently reproduce a selected nonzero-Q point and a zero-Q archive point.
        for kind,old,ratio in (("SELECTED_Q",nz.sort_values("q_selected_kvar",ascending=False,kind="stable").iloc[0].to_dict(),.25),
                               ("ZERO_Q_REUSE",zero.sort_values("min_v_pu",kind="stable").iloc[0].to_dict(),0.)):
            w=solve(old,ratio); compare(w,old)
            regressions.append(dict(factor=fac,kind=kind,timestamp_lst=old["timestamp_lst"],p_kw=old["request_p_kw"],
                **{"old_"+k:old[k] for k in FIELDS},**{"new_"+k:w[k] for k in FIELDS}))
        start=len(results)
        for old in nz.to_dict("records"):
            w=solve(old,0.)
            require(w["status"]!="CONVERGED" or float(w["q_selected_kvar"])==0.,"Q off identity")
            if w["status"]=="CONVERGED":
                voltages={"v_PCC":float(net.res_bus.at[meta["inv_bus"],"vm_pu"]),
                    **{"v_"+h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ids}}
                require(np.isfinite(list(voltages.values())).all(),"Finite voltage")
                require(abs(min(voltages["v_"+h] for h in ids)-w["min_v_pu"])<1e-9,"Nodal extrema")
            else: voltages={"v_PCC":None,**{"v_"+h:None for h in ids}}
            ts=old["timestamp_lst"]
            results.append(dict(factor=fac,timestamp_lst=ts,p_kw=old["request_p_kw"],is_final=bool(old["is_final"]),
                demand_kw=float(day.at[ts,"demand_kw"]),pv_dc_available_kw=float(day.at[ts,"pv_dc_available_kw"]),
                strict_q0=strict(w),error=w.get("error",""),
                **{"old_"+k:old[k] for k in FIELDS},**{"q0_"+k:w[k] for k in FIELDS},**voltages))
        z=pd.DataFrame(results[start:]);good=z[z.q0_status.eq("CONVERGED")]
        fin=z[z.is_final];fingood=fin[fin.q0_status.eq("CONVERGED")]
        reused+=len(zero)
        summaries.append(dict(factor=fac,daylight_hours=len(day),probes=len(probes),zero_q_reused=len(zero),
            new_q0_probes=len(z),nonconverged=int((~z.q0_status.eq("CONVERGED")).sum()),
            q0_fail=int((~z.strict_q0).sum()),final_nonzero_q=len(fin),final_q0_fail=int((~fin.strict_q0).sum()),
            q0_min_v_pu=good.q0_min_v_pu.min(),q0_max_v_pu=good.q0_max_v_pu.max(),
            q0_peak_trafo_pct=good.q0_max_trafo_pct.max(),q0_peak_line_pct=good.q0_max_line_pct.max(),
            max_voltage_reduction_pu=(good.old_min_v_pu-good.q0_min_v_pu).max(),
            final_loss_delta_kwh=(fingood.q0_loss_kw-fingood.old_loss_kw).sum(),
            final_loss_delta_complete=len(fingood)==len(fin)))
        print("WP4_DAYLIGHT_FACTOR "+fac+" new="+str(len(z)),flush=True)
    require(len(results)==909 and len(regressions)==6 and new==915 and reused==14591,"Bounded totals")
    for n,rows in (("counterfactual.csv",results),("regressions.csv",regressions),("summary.csv",summaries)):
        pd.DataFrame(rows).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP4_DAYLIGHT_Q0_COMPLETE",pipeline_id=pipeline,source_commit=SOURCE,
        daylight_final_records=13221,daylight_probes=15500,zero_q_reused=reused,new_counterfactuals=909,
        regression_AC=6,new_AC_case_hours=new,new_LP=0,source_bytes_verified=6,
        output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_DAYLIGHT_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate(); prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES}; r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_DAYLIGHT_Q0_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==SOURCE
        and r["new_AC_case_hours"]==915 and r["new_counterfactuals"]==909 and r["regression_AC"]==6
        and r["zero_q_reused"]==14591 and r["daylight_final_records"]==13221 and r["daylight_probes"]==15500
        and r["source_bytes_verified"]==6 and r["new_LP"]==0,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,d in r["output_sha256"].items(): require(sha(files[n])==d,"Output hash")
    for n,c in (("counterfactual.csv",909),("regressions.csv",6),("summary.csv",3)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==c,"Output rows "+n)
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,
        pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=915,producer_LP_attempts=0,
        files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    produce() if sys.argv[1]=="produce" else publish()
