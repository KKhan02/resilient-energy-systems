"""WP4.5b: bounded night nodal readback on frozen AC operating points."""
from __future__ import annotations
import csv, io, itertools, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT, BASE, gate, require, sha, canonical, destination, publish_exact, prepare, raw
from wp2_retention_cross_annual import strict, CLOCK_STR

MODE="wp4-voltage-sensor-placement"
ART=ROOT/"remote-research"/MODE
SOURCE="0d37821f7077b4b8f272b032947acdfeb3a543e4"
DIRS={"M1":("retention_network_causal_m1/pipeline_3169926652/",.95,1.,72),
      "M2":("retention_network_causal/pipeline_3169666911/",.98,1.3,73),
      "M3":("retention_network_causal_m3/pipeline_3169926652/",1.,1.6,52)}
NAMES=("points.csv","subset_coverage.csv","node_summary.csv","receipt.json")
CUTOFF=3.4912169761
def inputs():
    pins=json.loads(raw("HEAD",BASE+"wp4_controller_implementation_2026-12-08/source_manifest.json"))
    require(pins["ref"]==SOURCE,"Source ref")
    out={}
    for fac,(folder,pf,length,count) in DIRS.items():
        tables=[]
        for n in ("B6_annual.csv","oracle.csv"):
            path=BASE+folder+n; b=raw(SOURCE,path); pin=pins["files"][path]
            require(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"Exact source "+path)
            tables.append(pd.read_csv(io.BytesIO(b),float_precision="round_trip"))
        a,o=tables
        require(a.timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
        require(o.status.eq("CONVERGED").all(),"Oracle convergence")
        zero=o[o.request_p_kw.eq(0.)]
        require(not zero.timestamp_lst.duplicated().any(),"Zero witness uniqueness")
        night=a[a.pv_dc_generated_kw.eq(0.)]
        require(len(night)==4353 and set(night.timestamp_lst)==set(zero.timestamp_lst),"Night witness coverage")
        mandatory=night[night.decision.eq("MANDATORY_SUPPORT")]
        require(len(mandatory)==count and set(mandatory.timestamp_lst)==set(zero[zero.min_v_pu<.95].timestamp_lst),"Mandatory evidence")
        s=night[night.demand_kw>=CUTOFF]
        require(len(s)==333 and s.pv_dc_available_kw.eq(0.).all() and set(mandatory.timestamp_lst)<=set(s.timestamp_lst),"Bounded sample")
        out[fac]=(s,o,zero.set_index("timestamp_lst"))
    return out

def compare(w,old):
    require(w["status"]==old["status"]=="CONVERGED" and strict(w)==bool(old["strict_nominal"]),"Archived classification")
    for k,tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("loss_kw",1e-8),("q_selected_kvar",1e-10)):
        require(abs(float(w[k])-float(old[k]))<=tol,"Archived parity "+k)

def summarize(tab,ids):
    rows=[]; nodes=[]
    labels=["ALL",*DIRS]
    for fac in labels:
        z=tab if fac=="ALL" else tab[tab.factor.eq(fac)]
        for state in ("ZERO","SUPPORTED"):
            s=z[z.state.eq(state)]
            for h in ["PCC",*ids]:
                v=s["v_"+h].to_numpy(float); actual=s.min_v_pu.to_numpy(float)
                nodes.append(dict(factor=fac,state=state,node=h,rows=len(s),
                    min_v_pu=float(v.min()),max_v_pu=float(v.max()),
                    weakest_count=int(np.sum(np.abs(v-actual)<=1e-10)),
                    max_blind_gap_pu=float(np.max(v-actual)),
                    below_095=int(np.sum(v<.95)),below_097=int(np.sum(v<.97))))
        for k in range(len(ids)+1):
            for subset in itertools.combinations(ids,k):
                cols=["v_PCC",*["v_"+h for h in subset]]
                s=z[z.state.eq("ZERO")]
                estimate=s[cols].min(axis=1).to_numpy(float)
                actual=s.min_v_pu.to_numpy(float)
                d=dict(factor=fac,remote_count=k,sensors="|".join(subset) or "PCC_ONLY",zero_rows=len(s),
                       max_zero_gap_pu=float(np.max(estimate-actual)))
                for split,mask in (("all",np.ones(len(s),dtype=bool)),("h1",s.timestamp_lst.str.slice(5,7).astype(int).to_numpy()<=6),("h2",s.timestamp_lst.str.slice(5,7).astype(int).to_numpy()>6)):
                    for key,v in (("095",.95),("097",.97)):
                        truth=actual< v; alarm=estimate<v
                        d[split+"_truth_"+key]=int(np.sum(mask&truth))
                        d[split+"_miss_"+key]=int(np.sum(mask&truth&~alarm))
                        d[split+"_false_"+key]=int(np.sum(mask&~truth&alarm))
                supp=z[z.state.eq("SUPPORTED")]
                d["supported_rows"]=len(supp)
                d["max_supported_gap_pu"]=float((supp[cols].min(axis=1)-supp.min_v_pu).max())
                rows.append(d)
    return pd.DataFrame(rows),pd.DataFrame(nodes)

def produce():
    pipeline=gate(); sources=inputs()
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    ids=sorted(ids); require(len(ids)==10,"Cohort")
    ART.mkdir(parents=True,exist_ok=False)
    rows=[]
    for fac,(_,pf,length,count) in DIRS.items():
        s,o,zero=sources[fac]
        terr=v6.new_territory(ROOT,"A0","94022",ids,length)
        net,meta=build_net(terr,"head")
        require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
        for a in s.to_dict("records"):
            ts=a["timestamp_lst"];t=pd.Timestamp(ts)
            require(abs(float(trace.loc[t].sum())-a["demand_kw"])<1e-6,"Gross demand")
            points=[("ZERO",0.,zero.loc[ts].to_dict())]
            if a["decision"]=="MANDATORY_SUPPORT":
                matches=o[(o.timestamp_lst.eq(ts))&(abs(o.request_p_kw-a["inverter_ac_kw"])<=1e-10)]
                require(len(matches)==1,"Exact supported oracle point")
                old=matches.iloc[0].to_dict()
                require(old["strict_nominal"] and old["q_selected_kvar"]==0.,"Supported night witness")
                points.append(("SUPPORTED",float(old["request_p_kw"]),old))
            for state,p,old in points:
                require(old["q_selected_kvar"]==0.,"Night Q")
                w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,p,8.,0.,.25,9,"pvbess",pp)
                compare(w,old)
                voltage={h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ids}
                head=float(net.res_bus.at[meta["inv_bus"],"vm_pu"])
                require(np.isfinite([head,*voltage.values()]).all(),"Finite nodal result")
                require(abs(min(voltage.values())-w["min_v_pu"])<1e-10 and abs(max(voltage.values())-w["max_v_pu"])<1e-10,"Nodal extrema parity")
                rows.append(dict(factor=fac,state=state,timestamp_lst=ts,demand_kw=a["demand_kw"],p_kw=p,
                    min_v_pu=w["min_v_pu"],max_v_pu=w["max_v_pu"],strict_nominal=strict(w),
                    max_trafo_pct=w["max_trafo_pct"],max_line_pct=w["max_line_pct"],loss_kw=w["loss_kw"],
                    weakest=min(voltage,key=voltage.get),v_PCC=head,**{"v_"+h:v for h,v in voltage.items()}))
        print("WP4_SENSOR_FACTOR "+fac+" rows="+str(len(rows)),flush=True)
    tab=pd.DataFrame(rows)
    require(len(tab)==1196 and not tab.duplicated(["factor","state","timestamp_lst"]).any(),"Scope")
    require(len(tab[tab.state.eq("ZERO")])==999 and len(tab[tab.state.eq("SUPPORTED")])==197,"State counts")
    require((tab[tab.state.eq("ZERO")].min_v_pu<.95).sum()==197 and tab[tab.state.eq("SUPPORTED")].strict_nominal.all(),"Nominal parity")
    sub,nodes=summarize(tab,ids)
    require(len(sub)==4096 and len(nodes)==88,"Summary scope")
    for name,x in (("points.csv",tab),("subset_coverage.csv",sub),("node_summary.csv",nodes)):
        x.to_csv(ART/name,index=False,lineterminator="\n")
    receipt=dict(status="WP4_SENSOR_SAMPLE_COMPLETE",pipeline_id=pipeline,source_commit=SOURCE,
                 rows=len(tab),zero_rows=999,supported_rows=197,subsets=len(sub),nodes=len(nodes),
                 new_AC_case_hours=len(tab),new_LP=0,source_bytes_verified=6,
                 source_sample="all zero-PV rows with retrospective demand cutoff, plus supported mandatory",
                 output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_SENSOR_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)

def publish():
    pipeline=gate(); prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES}; r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_SENSOR_SAMPLE_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==SOURCE and r["rows"]==1196 and r["new_AC_case_hours"]==1196 and r["new_LP"]==0 and r["source_bytes_verified"]==6,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,d in r["output_sha256"].items(): require(sha(files[n])==d,"Output hash")
    for n,c in (("points.csv",1196),("subset_coverage.csv",4096),("node_summary.csv",88)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==c,"Output rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=1196,producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    produce() if sys.argv[1]=="produce" else publish()
