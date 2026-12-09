"""WP4.5g matched M1/M3 fixed-P local Q(U) comparison; qualified M2 method."""
from __future__ import annotations
import csv, io, json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT, BASE, gate, require, sha, canonical, destination, publish_exact, prepare, raw
from wp4_voltage_sensor_placement import SOURCE, DIRS, compare
from wp2_retention_cross_annual import CLOCK_STR
from wp4_daylight_unity_pf import FIELDS
FACTORS={"M1":(5166,539,4627,232),"M3":(5167,51,5116,2)}
FACTOR=None
MODE=None
ART=None
NPROBE=NNZ=NZERO=NFINALNZ=0
def configure(factor):
    global FACTOR,MODE,ART,NPROBE,NNZ,NZERO,NFINALNZ
    require(factor in FACTORS,"Matched factor")
    FACTOR=factor
    NPROBE,NNZ,NZERO,NFINALNZ=FACTORS[factor]
    MODE="wp4-daylight-local-voltvar-"+factor.lower()
    ART=ROOT/"remote-research"/MODE
NAMES=("points.csv","regressions.csv","summary.csv","receipt.json")
Q0_REF="ab4435b1c547236ee826f8f15b371f4cfb94ab4b"
Q0_PREFIX=BASE+"wp4_daylight_unity_pf/pipeline_3174568565/"
Q0_SHA="b95bcde19d65cf1dfe151410a772e5699d0f96651366d7d7f6013cb3c11a09fa"
Q0_MAN_SHA="3e59c305add7ec232c3baab6cbac7172b07eb764a1d0e7ed52af3e0e4654eaa4"
def strict(w):
    return w["status"]=="CONVERGED" and w["min_v_pu"]>=.95 and w["max_v_pu"]<=1.05 and w["max_trafo_pct"]<=100. and w["max_line_pct"]<=100.
def produce():
    pipeline=gate()
    pins=json.loads(raw("HEAD",BASE+"wp4_controller_implementation_2026-12-08/source_manifest.json"))
    require(pins["ref"]==SOURCE,"Source ref")
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    from hil_voltvar import HILParams, solve_q, q_command, capability_kvar
    params=HILParams(q_ratio=.25)
    require((params.u1,params.u2,params.u3,params.u4)==(.96,.99,1.01,1.04),"Historical local settings")
    folder,pf,length,_=DIRS[FACTOR]
    tabs=[]
    for n in ("B6_annual.csv","oracle.csv"):
        path=BASE+folder+n; b=raw(SOURCE,path); pin=pins["files"][path]
        require(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"Exact source "+path)
        tabs.append(pd.read_csv(io.BytesIO(b),float_precision="round_trip"))
    a,o=tabs
    require(a.timestamp_lst.tolist()==CLOCK_STR and a.strict_nominal.all(),"Annual reference")
    day=a[a.pv_dc_available_kw.gt(1e-9)].set_index("timestamp_lst")
    require(len(day)==4407 and day.index.is_unique,"Daylight clock")
    require(np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Demand")
    probes=o[o.timestamp_lst.isin(day.index)].copy()
    probes["is_final"]=[abs(float(p)-float(day.at[t,"inverter_ac_kw"]))<=1e-10 for t,p in zip(probes.timestamp_lst,probes.request_p_kw)]
    require(len(probes)==NPROBE and probes.status.eq("CONVERGED").all() and probes.strict_nominal.all() and not probes.duplicated(["timestamp_lst","request_p_kw"]).any(),"Probe scope")
    final=probes[probes.is_final]
    require(len(final)==4407 and final.timestamp_lst.is_unique and all(abs(float(q)-float(day.at[t,"q_selected_kvar"]))<=1e-10 for t,q in zip(final.timestamp_lst,final.q_selected_kvar)),"Final parity")
    require((probes.q_selected_kvar>=0).all(),"Q direction")
    nz=probes[probes.q_selected_kvar.ne(0.)]; zero=probes[probes.q_selected_kvar.eq(0.)]
    require(len(nz)==NNZ and len(zero)==NZERO and int(nz.is_final.sum())==NFINALNZ,"Q partition")
    mb=raw(Q0_REF,Q0_PREFIX+"publication_manifest.json")
    require(sha(mb)==Q0_MAN_SHA,"Q0 publication identity")
    qm=json.loads(mb)
    b=raw(Q0_REF,Q0_PREFIX+"counterfactual.csv")
    require(sha(b)==Q0_SHA and qm["files"][Q0_PREFIX+"counterfactual.csv"]["sha256"]==Q0_SHA and len(b)==qm["files"][Q0_PREFIX+"counterfactual.csv"]["bytes"],"Q0 exact bytes")
    q0=pd.read_csv(io.BytesIO(b),float_precision="round_trip"); q0=q0[q0.factor.eq(FACTOR)]
    require(len(q0)==NNZ and q0.strict_q0.all() and q0.q0_status.eq("CONVERGED").all() and q0.q0_q_selected_kvar.eq(0.).all(),"Q0 evidence scope")
    qmap={(str(x["timestamp_lst"]),float(x["p_kw"])):x for x in q0.to_dict("records")}
    require(len(qmap)==NNZ,"Q0 unique")
    terr=v6.new_territory(ROOT,"A0","94022",ids,length); net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
    ART.mkdir(parents=True,exist_ok=False)
    root_factor=3.
    rows=[]; regressions=[]
    checks={}
    for kind,old in (("SELECTED_Q",nz.sort_values("q_selected_kvar",ascending=False,kind="stable").iloc[0].to_dict()),("ZERO_SELECTED_Q",zero.sort_values("min_v_pu",kind="stable").iloc[0].to_dict())):
        ts=old["timestamp_lst"]; t=pd.Timestamp(ts); p=float(old["request_p_kw"])
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,p,8.,float(day.at[ts,"pv_dc_available_kw"]),.25,9,"pvbess",pp)
        compare(w,old)
        checks[(ts,p)]=(kind,w)
    for old in probes.to_dict("records"):
        ts=old["timestamp_lst"]; t=pd.Timestamp(ts); p=float(old["request_p_kw"])
        require(0<=p<=8.+1e-9,"P bounds")
        if float(old["q_selected_kvar"])!=0.:
            witness=qmap.pop((ts,p))
            for k in FIELDS[2:]:
                require(abs(float(old[k])-float(witness["old_"+k]))<=1e-12,"Q0 source parity "+k)
            require(bool(old["is_final"])==bool(witness["is_final"]),"Q0 final parity")
            q0fields={k:witness["q0_"+k] for k in FIELDS}
        else:
            q0fields={k:old[k] for k in FIELDS}
        require(strict(q0fields),"Qualified Q0")
        local=dict(status="AC_FAILURE",ac_feasible=False,min_v_pu=None,max_v_pu=None,max_trafo_pct=None,max_line_pct=None,loss_kw=None,q_selected_kvar=None)
        v_pcc=None; iterations=None; residual=None; error=""
        voltages={"v_"+h:None for h in ids}
        v6.inject_individual_loads(net,meta,trace.loc[t],pf,root_factor)
        net.sgen.at[meta["inv"],"p_mw"]=p*root_factor/1000.
        require(abs(float(trace.loc[t].sum())-float(day.at[ts,"demand_kw"]))<1e-6,"Point demand")
        try:
            q,v_pcc,iterations=solve_q(net,meta["inv"],meta["inv_bus"],p,8.,8.,"volt_var",params,root_factor)
            voltages={"v_"+h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ids}
            local=dict(status="CONVERGED",min_v_pu=min(voltages.values()),max_v_pu=max(voltages.values()),
                max_trafo_pct=float(net.res_trafo.at[meta["trafo"],"loading_percent"]),
                max_line_pct=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max()),
                loss_kw=(float(net.res_line.pl_mw.sum())+float(net.res_trafo.pl_mw.sum()))*1000./root_factor,
                q_selected_kvar=float(q))
            if not all(math.isfinite(local[k]) for k in FIELDS[2:]) or not math.isfinite(v_pcc): raise ValueError("Nonfinite local state")
            if not (abs(q)<=capability_kvar(p,8.,8.,params)+1e-9 and 1<=iterations<=50): raise ValueError("Local capability/iterations")
            residual=float(q_command(v_pcc,p,8.,8.,params=params)-q)
            local["ac_feasible"]=strict(local)
        except (RuntimeError,pp.LoadflowNotConverged) as e:
            local=dict(status="AC_FAILURE",ac_feasible=False,min_v_pu=None,max_v_pu=None,max_trafo_pct=None,max_line_pct=None,loss_kw=None,q_selected_kvar=None)
            v_pcc=None; iterations=None; residual=None; voltages={"v_"+h:None for h in ids}; error=str(e)[:300]
        if (ts,p) in checks:
            kind,w=checks.pop((ts,p))
            require(local["status"]=="CONVERGED" and abs(local["q_selected_kvar"]-float(w["q_requested_kvar"]))<=1e-10,"Native local Q regression")
            regressions.append(dict(kind=kind,timestamp_lst=ts,p_kw=p,archived_q=old["q_selected_kvar"],replayed_coordinated_q=w["q_selected_kvar"],replayed_request_q=w["q_requested_kvar"],local_q=local["q_selected_kvar"]))
        rows.append(dict(factor=FACTOR,timestamp_lst=ts,p_kw=p,is_final=bool(old["is_final"]),demand_kw=float(day.at[ts,"demand_kw"]),
            pv_dc_available_kw=float(day.at[ts,"pv_dc_available_kw"]),strict_local=strict(local),local_v_pcc=v_pcc,local_iterations=iterations,local_target_residual_kvar=residual,error=error,
            **{"old_"+k:old[k] for k in FIELDS},**{"q0_"+k:q0fields[k] for k in FIELDS},**{"local_"+k:local[k] for k in FIELDS},**voltages))
        if len(rows)%500==0: print("WP4_LOCAL_"+FACTOR+" "+str(len(rows)),flush=True)
    require(len(rows)==NPROBE and len(regressions)==2 and not checks and not qmap,"Exact scope")
    table=pd.DataFrame(rows); summaries=[]
    for label,z in (("ALL_PROBES",table),("FINAL",table[table.is_final])):
        for policy in ("old","q0","local"):
            good=z[z[policy+"_status"].eq("CONVERGED")]
            ok=good[policy+"_min_v_pu"].ge(.95)&good[policy+"_max_v_pu"].le(1.05)&good[policy+"_max_trafo_pct"].le(100)&good[policy+"_max_line_pct"].le(100)
            summaries.append(dict(scope=label,policy=policy,rows=len(z),nonconverged=len(z)-len(good),nominal_fail=len(z)-int(ok.sum()),
                min_v_pu=good[policy+"_min_v_pu"].min(),max_v_pu=good[policy+"_max_v_pu"].max(),peak_trafo_pct=good[policy+"_max_trafo_pct"].max(),peak_line_pct=good[policy+"_max_line_pct"].max(),
                below_097=int(good[policy+"_min_v_pu"].lt(.97).sum()),loss_sum_kw=good[policy+"_loss_kw"].sum(),sum_complete=len(good)==len(z)))
    for n,df in (("points.csv",table),("regressions.csv",pd.DataFrame(regressions)),("summary.csv",pd.DataFrame(summaries))):
        df.to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP4_LOCAL_MATCHED_COMPLETE",factor=FACTOR,pipeline_id=pipeline,source_commit=SOURCE,q0_commit=Q0_REF,new_local_operating_points=NPROBE,regression_AC=2,new_AC_case_hours=NPROBE+2,new_LP=0,final_rows=4407,output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print( "WP4_LOCAL_MATCHED_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate(); prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES}; r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_LOCAL_MATCHED_COMPLETE" and r["factor"]==FACTOR and r["pipeline_id"]==pipeline and r["source_commit"]==SOURCE and r["q0_commit"]==Q0_REF and r["new_AC_case_hours"]==NPROBE+2 and r["new_local_operating_points"]==NPROBE and r["regression_AC"]==2 and r["final_rows"]==4407 and r["new_LP"]==0,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,d in r["output_sha256"].items(): require(sha(files[n])==d,"Output hash")
    for n,c in (("points.csv",NPROBE),("regressions.csv",2),("summary.csv",6)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==c,"Output rows "+n)
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=NPROBE+2,producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ("produce","publish"),"Command")
    configure(sys.argv[2])
    produce() if sys.argv[1]=="produce" else publish()
