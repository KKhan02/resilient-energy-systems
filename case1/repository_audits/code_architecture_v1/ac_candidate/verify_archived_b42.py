"""Bounded archived operating-point and controller-equivalence gate.
No new geometry selection, dispatch optimization or annual AC.
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import ac_point as c

REPO=Path(__file__).resolve().parents[4]
STUDY=REPO/"case1/studies/SEEDExchange_StudyB_Integration_v1"
sys.path.insert(0,str(STUDY))
import run_b42_control as b
from qualify_and_plot_b4 import load
from qualify_b4_annual_inputs import qualify

SHA42="de756a943b9371c12c77edb2468a52c8b1be75dfa7fc955cf4c61e163b074973"
SHA_ANNUAL="2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef"
KEY=list(b.KEY)
MET=list(b.METRICS)+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu","q_kvar"]
PLACEMENTS=("head","middle","end")
RATIOS=(.25,.48)
STATS=dict(fixed_pairs=0,controller_calls=0,controller_policy_pairs=0,fresh_probe_pairs=0,
           signed_fixed_comparisons=0,signed_control_comparisons=0,max_pair_delta=0.,max_signed_delta=0.)
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def compare_value(x,y,*,signed=False,key=""):
    if x is None or pd.isna(x):
        check(y is None or pd.isna(y),"Missing mismatch "+key)
        return
    check(y is not None and not pd.isna(y),"Unexpected missing "+key)
    if isinstance(x,(bool,np.bool_,str)):
        check(x==y,"Class/status mismatch "+key)
        return
    delta=abs(float(x)-float(y))
    limit=1e-7 if signed else 1e-10
    check(math.isfinite(delta) and delta<=limit,"Numeric mismatch "+key+" "+str(delta))
    k="max_signed_delta" if signed else "max_pair_delta"
    STATS[k]=max(STATS[k],delta)
def compare(a,z):
    check(set(a)==set(z),"Schema mismatch")
    for k in a:compare_value(a[k],z[k],key=k)
def signed_point(a,r):
    for k in ("converged","all_lv_pass","q_kvar"):
        compare_value(a.get(k),r[k],signed=True,key=k)
    if a["converged"]:
        for k in ["screen_pass",*MET]:compare_value(a[k],r[k],signed=True,key=k)
def candidate_measure(net,meta,values,pf,p,q):
    return c.legacy_b(c.solve_point(net,meta,values,pf,p,q,exact_cohort=False),c.B42,q)
def pick(plan):
    # Deterministic bounded selection from existing signed rows, not optimization.
    p=plan.copy()
    p["day"]=p.pv_dc_available_kw.gt(1e-6)
    picked=p.sort_values(KEY).groupby(["house_count","topology","condition","day"],sort=True).head(1)
    check(12<=len(picked)<=24,"Fixed fixture count")
    check(set(picked.house_count)=={5,10,15} and set(picked.topology)=={"STAR","MST"}
          and set(picked.condition)=={"REFERENCE","SEVERE"} and set(picked.day)=={True,False},"Fixed strata")
    # Up to eight cases for control replays; preserve both day and night.
    cp=picked.sort_values(KEY).groupby(["topology","condition","day"],sort=True).head(1)
    check(4<=len(cp)<=8 and set(cp.day)=={True,False},"Control strata")
    return picked, set(tuple(x) for x in cp[KEY].itertuples(index=False,name=None))
def make(g,r,hw,place):
    nodes=g["network_nodes"];nodes=nodes[nodes.case_id.eq(r.case_id)]
    edges=g["network_branches"];edges=edges[edges.case_id.eq(r.case_id)]
    t,_,_=b.make_territory(nodes,edges,float(r.route_factor),r.layout,float(r.transformer_kva))
    n,m=b.net_for(t,nodes,place)
    check(set(m["loads"])==set(hw.loc[r.run_id].members.split(";")),"Cohort mismatch")
    return n,m
def run(root,b1,out):
    check(not out.exists(),"Output exists")
    out.mkdir(parents=True)
    annual=STUDY/"outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip"
    check(sha(annual)==SHA_ANNUAL,"Annual archive identity")
    print("ARCHIVED_GATE annual source qualification",flush=True)
    qual_dir=out/"annual_source_qualification"
    qualify(root,annual,qual_dir)
    qual=json.loads((qual_dir/"manifest.json").read_text(encoding="utf-8"))
    check(qual["status"]=="QUALIFIED_B4_ANNUAL_INPUTS_NOT_AC_VALIDATED" and qual["archive_sha256"]==SHA_ANNUAL,"Annual source status/identity")
    check(sha(qual_dir/"qualified_annual_inputs.csv")==qual["output_sha256"],"Annual qualification table hash")
    check(qual["trajectories"]==18 and qual["hours"]==157680 and qual["sample_points"]==5432 and qual["new_AC_solves"]==0 and qual["new_LP_solves"]==0,"Annual source qualification")
    print("ARCHIVED_GATE annual manifest authenticated",flush=True)
    g,full,hw,profiles,clock,pvy,r4,r41=b.inputs(root,b1)
    rec=json.loads((STUDY/"B42_RUN_3129293138_RECEIPT.json").read_text(encoding="utf-8"))
    archive=STUDY/"outputs/b42_2026-11-29/B42_COMPACT.zip"
    check(sha(archive)==SHA42 and rec["archive"]["sha256"]==SHA42,"B42 archive identity")
    signed=load(archive,SHA42,rec["report"],exclude=("q_probes.csv",))
    plan=signed["plan.csv"]
    z=signed["control_points.csv"]
    check(len(plan)==171 and len(z)==2565 and not z.duplicated(KEY+["placement","policy","q_ratio"]).any(),"Signed coverage")
    source=z.set_index(KEY+["placement","policy","q_ratio"])
    selected,control_keys=pick(plan)
    selected.to_csv(out/"selected_signed_hours.csv",index=False)
    fixtures=[]
    original=b.measure
    for r in selected.itertuples():
        k=tuple(getattr(r,x) for x in KEY);i=int(r.hour_index)
        values=profiles.iloc[i];pf=float(r.pf);p=float(r.inverter_p_kw);s=float(r.inverter_kva);pv=float(r.pv_dc_available_kw)
        members=hw.loc[r.run_id].members.split(";")
        check(p>=0 and abs(values[members].sum()-r.gross_kw)<1e-8 and clock[i]==pd.Timestamp(r.timestamp),"Signed hour load/time or P")
        check(abs(pv-pvy[i]*float(hw.loc[r.run_id].panels)*.435)<1e-8,"Signed PV")
        for place in PLACEMENTS:
            n,m=make(g,r,hw,place);nn,mm=make(g,r,hw,place)
            for policy,ratio in (("Q0",0.),("LOCAL_VOLT_VAR",.25),("LOCAL_VOLT_VAR",.48),("COORDINATED_Q",.25),("COORDINATED_Q",.48)):
                row=source.loc[(*k,place,policy,ratio)]
                # Failed local controller with no measured Q has no physical point to replay.
                if pd.isna(row.q_kvar):
                    check(not bool(row.converged),"Missing signed Q");continue
                q=float(row.q_kvar)
                old=original(n,m,values,pf,p,q)
                new=candidate_measure(nn,mm,values,pf,p,q)
                compare(old,new);signed_point(new,row)
                STATS["fixed_pairs"]+=1;STATS["signed_fixed_comparisons"]+=1
                fixtures.append(dict(zip(KEY,k))|dict(placement=place,policy=policy,q_ratio=ratio,q_kvar=q,
                    converged=new["converged"],all_lv_pass=new["all_lv_pass"]))
            if k not in control_keys:continue
            for ratio in RATIOS:
                n,m=make(g,r,hw,place);nn,mm=make(g,r,hw,place)
                base=original(n,m,values,pf,p,0.)
                newbase=candidate_measure(nn,mm,values,pf,p,0.)
                compare(base,newbase)
                old,probes,cap=b.control(n,m,values,pf,p,s,pv,ratio,base)
                # Same original controller, with only its measurement callback replaced.
                with patch.object(b,"measure",candidate_measure):
                    new,newprobes,newcap=b.control(nn,mm,values,pf,p,s,pv,ratio,newbase)
                compare_value(cap,newcap,key="cap")
                check(len(old)==len(new)==2 and len(probes)==len(newprobes),"Controller coverage")
                for a,d in zip(probes,newprobes):
                    compare(a,d);STATS["fresh_probe_pairs"]+=1
                for a,d in zip(old,new):
                    check(a[0]==d[0],"Policy order");compare(a[1],d[1])
                    for j in range(2,7):compare_value(a[j],d[j],key="controller field "+str(j))
                    row=source.loc[(*k,place,d[0],ratio)]
                    signed_point(d[1],row)
                    for value,key in [(d[2],"controller_status"),(d[3],"local_iterations"),(d[4],"q_request_kvar"),
                                      (d[5],"unique_search_probes"),(d[6],"controller_complete"),(newcap,"q_capability_kvar")]:
                        compare_value(value,row[key],signed=True,key=key)
                    compare_value(bool(d[1]["all_lv_pass"] and (d[0]!="LOCAL_VOLT_VAR" or d[6])),row.policy_pass,signed=True,key="policy_pass")
                    STATS["controller_policy_pairs"]+=1;STATS["signed_control_comparisons"]+=1
                STATS["controller_calls"]+=1
        print("ARCHIVED_GATE_PROGRESS "+str(k)+" "+json.dumps(STATS,separators=(",",":")),flush=True)
    check(STATS["fixed_pairs"]>=len(selected)*3 and STATS["controller_calls"]==len(control_keys)*3*2
          and STATS["controller_policy_pairs"]==STATS["controller_calls"]*2,"Coverage")
    pd.DataFrame(fixtures).to_csv(out/"fixed_point_coverage.csv",index=False)
    report=dict(status="PASS",archive_sha256=SHA42,annual_sha256=SHA_ANNUAL,annual_trajectory_qualification=18,
       selected_hours=len(selected),control_hours=len(control_keys),day_night_counts={str(k):int(v) for k,v in selected.day.value_counts().items()},
       statistics=STATS,source_sha256={str(Path(x.__file__).relative_to(root)):sha(Path(x.__file__)) for x in (b,c)},
       outputs={f.name:sha(f) for f in out.glob("*.csv")},new_LP_solves=0,new_annual_AC_solves=0,
       limitations=["Only selected archived B42 points, not full archived matrix or Study A controller parity.",
                    "Fresh legacy-vs-candidate probes compared; original raw historical probes were not retained in compact ZIP.",
                    "Production files unchanged; candidate measurement substituted in memory only."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("AC_ARCHIVED_RECEIPT "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    x=a.parse_args();run(REPO,x.b1.resolve(),x.out.resolve())
