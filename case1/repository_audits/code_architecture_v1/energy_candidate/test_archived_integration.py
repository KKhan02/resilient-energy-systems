"""Archived end-to-end integration gate; no optimizer or annual AC."""
import argparse,hashlib,io,json,sys,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.core.energy_interface import EnergyModel
from case1.workflows.integrated_replay import replay
E=EnergyModel(REPO);E.a.repo_modules(REPO)
S=REPO/"case1/studies";B=S/"SEEDExchange_StudyB_Integration_v1"
sys.path.insert(0,str(B))
import run_b42_control as b
from qualify_b4_annual_inputs import qualify
from qualify_and_plot_b4 import load
from run_epm_validation import build_net
KEY=list(b.KEY)
SHA42="de756a943b9371c12c77edb2468a52c8b1be75dfa7fc955cf4c61e163b074973"
SHA_ANNUAL="2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef"
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def compare(x,y,key):
    if pd.isna(x) or pd.isna(y):
        check(pd.isna(x) and pd.isna(y),"Missing mismatch "+key)
        return 0.
    if isinstance(x,(str,bool,np.bool_)):
        check(x==y,"Status mismatch "+key)
        return 0.
    d=abs(float(x)-float(y))
    check(np.isfinite(d) and d<=1e-7,"Archived mismatch "+key+" "+str(d))
    return d
def run(b1,out):
    check(not out.exists(),"Output exists");out.mkdir(parents=True)
    annual=B/"outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip"
    check(sha(annual.read_bytes())==SHA_ANNUAL,"Annual archive hash")
    qdir=out/"annual_source_qualification";qualify(REPO,annual,qdir)
    q=json.loads((qdir/"manifest.json").read_text(encoding="utf-8"))
    check(q["trajectories"]==18 and q["hours"]==157680 and q["archive_sha256"]==SHA_ANNUAL and sha((qdir/"qualified_annual_inputs.csv").read_bytes())==q["output_sha256"],"Source qualification")
    g,_,hw,profiles,clock,pvy,r4,_=b.inputs(REPO,b1)
    profiles.index=clock;pv=pd.Series(pvy,index=clock)
    rec=json.loads((B/"B42_RUN_3129293138_RECEIPT.json").read_text(encoding="utf-8"))
    d=load(B/"outputs/b42_2026-11-29/B42_COMPACT.zip",SHA42,rec["report"],exclude=("q_probes.csv",))
    plan=d["plan.csv"].copy();plan["day"]=plan.pv_dc_available_kw.gt(1e-6)
    picked=plan.sort_values(KEY).groupby(["house_count","topology","condition","day"],sort=True).head(1)
    check(len(picked)==24,"Archived selection coverage")
    source=d["control_points.csv"].set_index(KEY+["placement","policy","q_ratio"])
    rows=[];delta=0.;count=0
    with zipfile.ZipFile(annual) as z:
        for r in picked.itertuples():
            key=tuple(getattr(r,x) for x in KEY);pr=hw.loc[r.run_id]
            name=r.run_id+"_hourly.csv";raw=z.read(name)
            check(sha(raw)==r4["report"]["output_hashes"][name],"Trajectory bytes")
            traj=pd.read_csv(io.BytesIO(raw))
            h=E.fixed_module.Hardware(int(pr.panels),int(pr.battery_modules),float(pr.battery_power_dc_kw),float(pr.inverter_kva),float(pr.transformer_kva),float(pr.loading_pu),.98,"zero",float(pr.equipment_annual_usd),float(pr.historical_cost_usd))
            loads=profiles[pr.members.split(";")]
            nodes=g["network_nodes"];nodes=nodes[nodes.case_id.eq(r.case_id)]
            edges=g["network_branches"];edges=edges[edges.case_id.eq(r.case_id)]
            terr,_,_=b.make_territory(nodes,edges,float(r.route_factor),r.layout,float(r.transformer_kva))
            for place in ("head","middle","end"):
                net,meta=b.net_for(terr,nodes,place)
                result=replay(E,h,loads,pv,net,meta,[int(r.hour_index)],policy="B42_CONTROL",pf=float(r.pf),trajectory=traj)
                check(result.energy_origin=="CALLER_AUTHENTICATED_ANNUAL_INPUT" and not result.annual_ac_qualified and len(result.points)==5,"Integrated result")
                for row in result.points.to_dict("records"):
                    old=source.loc[(*key,place,row["policy"],row["q_ratio"])]
                    # The historic failed local point has no measurement fields.
                    for k,v in row.items():
                        if k in old.index and k not in ("hour_index","timestamp","policy","q_ratio"):
                            delta=max(delta,compare(v,old[k],k))
                    check(pd.Timestamp(row["timestamp"])==pd.Timestamp(old.timestamp),"Signed clock")
                    rows.append(dict(zip(KEY,key))|dict(placement=place,**row))
                    count+=1
                print("INTEGRATED_B_CASE "+str(key)+" "+place,flush=True)
    check(count==360,"Integrated policy coverage")
    f=out/"archived_integrated_points.csv";pd.DataFrame(rows).to_csv(f,index=False)
    report=dict(status="PASS",archived_config_hours=24,network_placement_hours=72,policy_points=count,max_signed_delta=delta,
                annual_input_trajectories=18,annual_input_hours=157680,table_sha256=sha(f.read_bytes()),
                new_LP_solves=0,new_annual_AC_solves=0,
                limitations=["Selected Study B archived subset only; complete B42 matrix not replayed.",
                             "B42 original scoring and controller reused through explicit common measurement adapter; no new policy.",
                             "No annual AC, optimization, or production workflow changes."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("INTEGRATED_ARCHIVED_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    x=a.parse_args();run(x.b1.resolve(),x.out.resolve())
