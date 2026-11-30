"""Bounded integration fixture; uses original source modules and canonical core."""
import argparse,hashlib,json,sys
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
import networkx as nx
from types import SimpleNamespace
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.core.energy_interface import EnergyModel
from case1.core import ac_point as ac
from case1.workflows.integrated_replay import replay
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compare(a,b):
    check(set(a)==set(b),"Schema")
    d=0.
    for k,x in a.items():
        y=b[k]
        if x is None or pd.isna(x):check(y is None or pd.isna(y),"Missing "+k)
        elif isinstance(x,(str,bool,np.bool_)):check(x==y,"Status "+k)
        else:
            delta=abs(float(x)-float(y))
            check(delta<=1e-10,"Difference "+k+" "+str(delta));d=max(d,delta)
    return d
def run(out):
    check(not out.exists(),"Output exists")
    audit=REPO/"case1/repository_audits/code_architecture_v1"
    core=REPO/"case1/core"
    for src,dst in [("ac_candidate/ac_point.py","ac_point.py"),("energy_candidate/energy_interface.py","energy_interface.py")]:
        check((audit/src).read_bytes()==(core/dst).read_bytes(),"Canonical copy identity "+dst)
    check((audit/"ac_candidate/a_adapter.py").read_text(encoding="utf-8").replace("import ac_point as common","from . import ac_point as common")== (core/"a_adapter.py").read_text(encoding="utf-8"),"Adapter import-only change")
    e=EnergyModel(REPO);e.a.repo_modules(REPO)
    from run_epm_validation import build_net
    sys.path.insert(0,str(REPO/"case1/studies/SEEDExchange_StudyB_Integration_v1"))
    import run_b42_control as b
    g=nx.Graph()
    for name,x,y in [("SUPPLY",0.,0.),("HOUSE_H02",40.,10.),("HOUSE_H01",120.,0.)]:
        g.add_node(name,x=x,y=y)
    for i,(u,v,length) in enumerate([("SUPPLY","HOUSE_H02",45.),("HOUSE_H02","HOUSE_H01",85.)]):
        g.add_edge(u,v,length_m=length,kind="proposed_branch",source_fid=str(i),material="AAC",calibre="4")
    terr=SimpleNamespace(graph=g,root="SUPPLY",attachments=[{"house":"H02"},{"house":"H01"}],
                         trafo={"identifier":"CONSOLIDATION_FIXTURE","kva":5.})
    idx=pd.date_range("2025-01-01",periods=24,freq="h").as_unit("ns")
    demand=pd.Series(np.tile([.9,1.3,1.1,.8],6),index=idx)
    loads=pd.DataFrame({"H02":demand*.4,"H01":demand*.6})
    pv=pd.Series([0.]*6+[.2,.4,.6,.8,.9,.95,.9,.8,.6,.4,.2,.1]+[0.]*6,index=idx)
    h=e.fixed_module.Hardware(12,2,2.,5.,5.,.9,.98,"zero",0.,0.)
    # One legacy LP plus one interface LP per policy. No annual optimization.
    original,_=e.fixed_module.solve_fixed(REPO,h,loads.sum(axis=1),pv,None,.20)
    n,m=build_net(terr,"head")
    a=replay(e,h,loads,pv,n,m,range(24),policy="A_V6",pf=.98,territory=terr,fixture=True)
    n,m=build_net(terr,"head")
    bb=replay(e,h,loads,pv,n,m,range(24),policy="B42_Q0",pf=.98,fixture=True)
    delta={"A_V6":0.,"B42_Q0":0.}
    for policy,result in [("A_V6",a),("B42_Q0",bb)]:
        check(result.energy_origin=="SYNTHETIC_FIXED_LP" and not result.annual_ac_qualified,"Result scope")
        n,m=build_net(terr,"head")
        for i,row in result.points.iterrows():
            p=float(original.inverter_ac_kw.iloc[i]);solar=float(original.pv_dc_available_kw.iloc[i])
            check(abs(row.inverter_p_kw-p)<=1e-10 and abs(row.pv_dc_available_kw-solar)<=1e-10,"Energy-to-AC handoff")
            if policy=="A_V6":
                old=e.a.solve_ac_hour(n,m,terr,idx[i],loads.iloc[i],.98,p,h.inverter_kva,solar,.25,9,"pvbess",pp)
                check(old["status"]=="CONVERGED","Legacy A failure")
                if solar<=1e-9:check(row.q_selected_kvar==0.,"Night Q")
            else:
                old=b.measure(n,m,loads.iloc[i],.98,p,0.)
                check(old["converged"],"Legacy B failure")
            delta[policy]=max(delta[policy],compare(old,{k:row[k] for k in old}))
    # Guard against accidentally turning the consolidation path into annual runs.
    n,m=build_net(terr,"head")
    for args in [dict(indices=[0],fixture=False),dict(indices=[0,0],fixture=True)]:
        try:replay(e,h,loads,pv,n,m,policy="B42_Q0",pf=.98,**args)
        except ValueError:pass
        else:raise AssertionError("Replay guard failed")
    out.mkdir(parents=True)
    a.points.to_csv(out/"study_a_fixture.csv",index=False);bb.points.to_csv(out/"study_b_fixture.csv",index=False)
    report=dict(status="PASS",canonical_identity_checks=3,paired_hours={"A_V6":24,"B42_Q0":24},
                max_numeric_deltas=delta,synthetic_lp_solves=3,new_annual_LP_solves=0,new_annual_AC_solves=0,
                files={f.name:sha(f) for f in out.glob("*.csv")},
                limitations=["Synthetic integration only. Archived A and B measurement/control parity previously qualified on bounded subsets.",
                             "B workflow Q0 only. B42 controller remains legacy. No production callsite modifications."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("INTEGRATION_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
