"""P2.3 N14 matched D5/T10 physical uncertainty screen. No redispatch or LP."""
import io,json,os,sys,zipfile
import numpy as np
import pandas as pd
from case1.workflows import b411_crossed_annual_v1 as b
from case1.workflows.p2_physical_n12_screen_v1 import scenarios,apply,KEYS
from case1.workflows.runner_signed_publication_v1 import gate,destination,publish_exact,canonical,sha,require
ROOT=b.ROOT;q=b.q;ac=b.ac
MODE="p2-physical-n14-screen"
OUT=ROOT/"remote-research/p2-physical-n14"
NAMES=("points.csv","summary.csv","selected_hours.csv","receipt.json")
OPTION="N14_D5_T10_MST_SEVERE"
PIN="6b95b7d964854679fe46a9300d184b661100caf157061f83d9a6cca3674d121f"
FIELDS=("min_voltage_pu","max_voltage_pu","min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw")
def produce():
    pipe=gate();require(not OUT.exists(),"fresh output");OUT.mkdir(parents=True)
    folder=q.STUDY/"outputs/b411_2026-12-03"
    raw=(folder/(OPTION+"_B411_ANNUAL.zip")).read_bytes()
    require(sha(raw)==PIN,"parent archive SHA")
    qualification=json.loads((q.STUDY/"B411_INDEPENDENT_QUALIFICATION_2026-12-03.json").read_text(encoding="utf-8"))
    item=next(x for x in qualification["cases"] if x["option"]==OPTION)
    require(qualification["status"]=="B411_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS" and item["archive_sha256"]==PIN and item["pass_hours"]==8760,"qualified parent")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.testzip() is None,"parent CRC")
        rec=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
        for k,d in rec["output_sha256"].items():require(sha(z.read(k))==d,"member "+k)
        f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
    require(rec["status"]=="B411_ANNUAL_CROSSED_DISPATCH_COMPLETE" and cfg["option"]==OPTION and (cfg["house_count"],cfg["dispatch_rating_kva"],cfg["network_rating_kva"],cfg["pf"],cfg["route_factor"],cfg["layout"],cfg["policy"],cfg["placement"])==(14,5,10,.95,1.6,"UNIFORM_AAC10","Q0","head"),"reference configuration")
    parents,profiles,g,delta=b.inputs(ROOT/"remote-research/integration-b1",14)
    par,t,points,archive=parents[5];c=par["configuration"]
    require(cfg["archive_sha256"]==archive and cfg["trajectory_sha256"]==par["summary"]["trajectory_sha256"] and cfg["members"]==c["members"] and cfg["site_id"]==c["site_id"],"dispatch source")
    require(len(f)==len(t)==len(profiles)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all() and f.all_lv_pass.all(),"annual coverage")
    require(pd.to_datetime(f.timestamp).tolist()==pd.to_datetime(t.timestamp_lst).tolist() and np.allclose(f.inverter_p_kw,t.inverter_ac_kw,atol=1e-8,rtol=0) and np.allclose(f.gross_kw,profiles.sum(axis=1),atol=1e-7,rtol=0),"input chronology")
    no=g["network_nodes"];no=no[no.case_id.eq(cfg["case_id"])]
    en=g["network_branches"];en=en[en.case_id.eq(cfg["case_id"])]
    def network(factors):
        terr,lengths,_=q.make_territory(no,en,1.6,"UNIFORM_AAC10",10)
        net,meta=q.net_for(terr,no,"head")
        require(set(meta["loads"])==set(cfg["members"].split(";")) and abs(sum(lengths.values())-cfg["route_m"])<1e-7,"network identity")
        apply(net,meta,factors)
        return net,meta
    def solve(args,i,p,zero=False):
        net,meta=args
        point=ac.solve_point(net,meta,profiles.iloc[i]*(0 if zero else 1),.95,p,0.,exact_cohort=True)
        return point,ac.legacy_b(point,ac.B42,0.)
    # Same six extrema and monthly boundary selection as N12/C1b.
    ids=set(np.flatnonzero(~f.all_lv_pass).tolist())
    for k,asc in (("min_lv_voltage_pu",True),("max_lv_voltage_pu",False),("trafo_loading_pct",False),("gross_kw",False),("inverter_p_kw",False),("pcc_p_kw",True)):
        ids.update(f.sort_values([k,"hour_index"],ascending=[asc,True]).head(10).hour_index.tolist())
    clock=pd.DatetimeIndex(pd.to_datetime(f.timestamp));ids.update(np.flatnonzero((clock.day==1)&(clock.hour==0)).tolist())
    ids=sorted(ids);require(1<=len(ids)<=74,"bounded sample")
    f.loc[ids,["hour_index","timestamp","gross_kw","inverter_p_kw","min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct"]].to_csv(OUT/"selected_hours.csv",index=False,lineterminator="\n")
    tapcheck={}
    for pos in (-1,0,1):
        a=network((1.,pos,1.,1.));point,r=solve(a,0,0.,True)
        require(point is not None,"tap convergence")
        tapcheck[str(pos)]=float(a[0].res_bus.at[int(a[0].trafo.iloc[0].lv_bus),"vm_pu"])
    require(tapcheck["-1"]>tapcheck["0"]>tapcheck["1"] and abs(tapcheck["-1"]/tapcheck["0"]-1/.975)<.003 and abs(tapcheck["1"]/tapcheck["0"]-1/1.025)<.003,"tap fixture")
    rows=[];regmax=0.
    for name,factors in scenarios():
        args=network(factors)
        for i in ids:
            for dispatch in ("SIGNED","DER_OFF"):
                p=max(0.,float(f.at[i,"inverter_p_kw"])) if dispatch=="SIGNED" else 0.
                point,r=solve(args,i,p)
                if name=="BASE" and dispatch=="SIGNED":
                    require(point is not None,"baseline convergence")
                    diff=max(abs(float(r[k])-float(f.at[i,k])) for k in FIELDS)
                    require(diff<1e-7,"baseline regression")
                    regmax=max(regmax,diff)
                if point is not None:require(abs(point.residual_kw)<.002,"balance")
                rows.append(dict(scenario=name,**dict(zip(KEYS,factors)),dispatch=dispatch,hour_index=i,timestamp=str(f.at[i,"timestamp"]),gross_kw=float(f.at[i,"gross_kw"]),p_kw=p,**r))
        print("P2_N14_PROGRESS",name,len(rows),flush=True)
    df=pd.DataFrame(rows);require(len(df)==50*len(ids),"coverage")
    df.to_csv(OUT/"points.csv",index=False,lineterminator="\n")
    sums=[]
    for (name,dispatch),v in df.groupby(["scenario","dispatch"],sort=False):
        a=v[v.converged];require(len(v)==len(ids),"sample coverage")
        def ext(k,method):return float(getattr(a[k],method)()) if len(a) else None
        sums.append(dict(scenario=name,dispatch=dispatch,**{k:v[k].iloc[0] for k in KEYS},sample_hours=len(v),nonconverged=len(v)-len(a),
          min_house_v=ext("min_voltage_pu","min"),max_house_v=ext("max_voltage_pu","max"),min_lv_v=ext("min_lv_voltage_pu","min"),max_lv_v=ext("max_lv_voltage_pu","max"),
          below_095=int((a.min_voltage_pu<.95).sum()),above_105=int((a.max_voltage_pu>1.05).sum()),below_090=int((a.min_voltage_pu<.9).sum()),above_110=int((a.max_voltage_pu>1.1).sum()),
          peak_trafo_pct=ext("trafo_loading_pct","max"),peak_line_pct=ext("line_loading_pct","max"),trafo_exceed=int((a.trafo_loading_pct>100).sum()),line_exceed=int((a.line_loading_pct>100).sum()),reverse_export=int((a.pcc_p_kw< -1e-6).sum())))
    pd.DataFrame(sums).to_csv(OUT/"summary.csv",index=False,lineterminator="\n")
    r=dict(status="P2_N14_SCREEN_COMPLETE",pipeline_id=pipe,parent_sha=PIN,option=OPTION,sample_hours=len(ids),scenarios=25,dispatch_modes=2,points=len(df),new_AC=len(df)+3,new_LP=0,baseline_regression_max=regmax,tap_fixture_secondary_pu=tapcheck,nonconverged=int((~df.converged).sum()),output_sha256={n:sha((OUT/n).read_bytes()) for n in NAMES[:-1]})
    (OUT/"receipt.json").write_bytes(canonical(r))
    print("P2_N14_RECEIPT "+json.dumps(r,sort_keys=True),flush=True)
def publish():
    pipe=gate();prefix=destination(MODE,pipe)
    require(set(p.name for p in OUT.iterdir())==set(NAMES),"exact output set")
    files={n:(OUT/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="P2_N14_SCREEN_COMPLETE" and r["pipeline_id"]==pipe and r["parent_sha"]==PIN and r["option"]==OPTION and r["new_LP"]==0 and r["points"]==50*r["sample_hours"] and r["new_AC"]==r["points"]+3 and 1<=r["sample_hours"]<=74,"scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"hash coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipe,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipe)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"command")
    (produce if sys.argv[1]=="produce" else publish)()
