"""Bounded consolidation fixtures; no scientific scenario or annual replay."""
import argparse, hashlib, json, math, sys, unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import networkx as nx
import pandas as pd
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged
import ac_point as c

REPO=Path(__file__).resolve().parents[4]
STUDIES=REPO/"case1/studies"
for d in ("SEEDExchange_StudyB_Integration_v1","epm_gis_pandapower_v1","SEEDExchange_StudyA_v6_LocalRunner"):
    sys.path.insert(0,str(STUDIES/d))
from run_epm_validation import build_net
import run_b3_load_only_pilot as b3
import run_b4_exact_cohort_pilot as b4
import run_b42_control as b42
import seed_study_a_v6 as a6

COUNT={"B3":0,"B4":0,"B42":0,"A_Q0":0}
DELTA={k:0. for k in COUNT}

def fixture(layout,placement):
    g=nx.Graph()
    for name,x,y in [("SUPPLY",0.,0.),("HOUSE_H02",40.,10.),("HOUSE_H01",120.,0.)]:
        g.add_node(name,x=x,y=y)
    edges=[("SUPPLY","HOUSE_H02",45.),("SUPPLY" if layout=="STAR" else "HOUSE_H02","HOUSE_H01",120. if layout=="STAR" else 85.)]
    for i,(u,v,length) in enumerate(edges):
        g.add_edge(u,v,length_m=length,kind="proposed_branch",source_fid=str(i),material="AAC",calibre="4")
    terr=SimpleNamespace(graph=g,root="SUPPLY",attachments=[{"house":"H02"},{"house":"H01"}],
                         trafo={"identifier":"CONSOLIDATION_FIXTURE","kva":5.})
    net,meta=build_net(terr,placement)
    return net,meta,terr

class Parity(unittest.TestCase):
    def assert_record(self,old,new,name):
        self.assertEqual(set(old),set(new))
        for k,v in old.items():
            w=new[k]
            if isinstance(v,bool) or isinstance(v,str) or v is None:
                self.assertEqual(v,w,k)
            else:
                d=abs(float(v)-float(w))
                self.assertLessEqual(d,1e-10,k)
                DELTA[name]=max(DELTA[name],d)
        COUNT[name]+=1

    def test_b42_fixed_pq(self):
        for layout in ("STAR","MST"):
            for place in ("head","middle","end"):
                for pf,p,q in [(.98,0.,0.),(.95,1.3,0.),(.98,1.3,.4),(1.,1.3,-.4),(.98,3.8,0.)]:
                    with self.subTest(layout=layout,place=place,pf=pf,p=p,q=q):
                        values={"H02":.8,"H01":1.1,"OUTSIDE":.7}
                        n,m,_=fixture(layout,place);old=b42.measure(n,m,values,pf,p,q)
                        n,m,_=fixture(layout,place);point=c.solve_point(n,m,values,pf,p,q,exact_cohort=False)
                        self.assert_record(old,c.legacy_b(point,c.B42,q),"B42")

    def test_b3_and_b4(self):
        for layout in ("STAR","MST"):
            for place in ("head","middle","end"):
                for pf in (.95,.98,1.):
                    values={"H02":.9,"H01":1.2}
                    n,m,_=fixture(layout,place);old=b3.solve(n,m,values,pf)
                    n,m,_=fixture(layout,place);point=c.solve_point(n,m,values,pf,0.,0.,sorted_house_order=True,require_der_off=True)
                    self.assert_record(old,c.legacy_b(point,c.B3),"B3")
                    for p in (1.3,3.8):
                        n,m,_=fixture(layout,place);old=b4.ac(n,m,values,pf,p)
                        n,m,_=fixture(layout,place);point=c.solve_point(n,m,values,pf,p,0.)
                        self.assert_record(old,c.legacy_b(point,c.B4),"B4")

    def test_a_v6_q_off_measurements(self):
        for layout in ("STAR","MST"):
            for place in ("head","middle","end"):
                for pf,p,solar,mode in [(.98,0.,0.,"gross"),(.95,1.3,0.,"optimized"),(1.,1.3,2.,"optimized")]:
                    values=pd.Series({"H02":.8,"H01":1.1})
                    n,m,t=fixture(layout,place)
                    old=a6.solve_ac_hour(n,m,t,"fixture",values,pf,p,5.,solar,0.,11,mode,pp)
                    self.assertEqual(old["status"],"CONVERGED")
                    n,m,t=fixture(layout,place)
                    point=c.solve_point(n,m,values,pf,p,0.,a_v6_arithmetic=True)
                    new=dict(min_v_pu=point.house_min,max_v_pu=point.house_max,max_trafo_pct=point.trafo_pct,
                             max_line_pct=point.line_pct,loss_kw=point.loss_kw,pcc_kva=point.pcc_kva,
                             ac_feasible=c.classify(point,c.A_V6),q_selected_kvar=0.)
                    self.assert_record({k:old[k] for k in new},new,"A_Q0")

    def test_policy_boundaries(self):
        v=c.Measurement(0.,0.,1.,.95-5e-7,1.,.94,1.,1.,100+5e-5,10.,1.,0.,0.,0.,"H01")
        self.assertTrue(c.classify(v,c.A_V6))
        self.assertFalse(c.classify(v,c.B3))
        v=replace(v,house_min=.96,trafo_pct=50.,pcc_p_kw=-.01)
        self.assertTrue(c.classify(v,c.B3))
        self.assertFalse(c.classify(v,c.B4))
        v=replace(v,pcc_p_kw=1.)
        self.assertTrue(c.classify(v,c.B42))
        self.assertFalse(c.classify(v,c.B42,all_lv=True))
        with self.assertRaises(ValueError):c.classify(replace(v,residual_kw=.002),c.B4)

    def test_bad_inputs_and_nonconvergence(self):
        n,m,_=fixture("STAR","head")
        for values,pf in [({"H01":1.},.98),({"H01":1.,"H02":1.,"X":1.},.98),
                          ({"H01":-1.,"H02":1.},.98),({"H01":1.,"H02":1.},0.)]:
            with self.assertRaises(ValueError):c.solve_point(n,m,values,pf,0.,0.)
        values={"H01":1.,"H02":1.}
        with patch.object(c.pp,"runpp",side_effect=LoadflowNotConverged("fixture")):
            self.assertIsNone(c.solve_point(n,m,values,.98,0.,0.))
        self.assertEqual(c.legacy_b(None,c.B42,.4),dict(converged=False,all_lv_pass=False,q_kvar=.4))
        self.assertEqual(c.legacy_b(None,c.B4),dict(converged=False,screen_pass=False,reason="NONCONVERGED"))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Parity)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():sys.exit(1)
    if COUNT!={"B3":18,"B4":36,"B42":30,"A_Q0":18}:raise ValueError("Coverage mismatch")
    sources=[Path(m.__file__) for m in (c,b3,b4,b42,a6)]
    report=dict(status="PASS",tests=result.testsRun,paired_operating_points=COUNT,max_absolute_deltas=DELTA,
                source_sha256={str(x.relative_to(REPO)):hashlib.sha256(x.read_bytes()).hexdigest() for x in sources},
                limitations=["Synthetic fixtures only, not archived-case qualification. A Q-control selection not migrated or tested. Input guards deliberately reject invalid rows; no production call sites changed.","Nonconvergence tested by injected exception, not physical nonconvergence."])
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("AC_CANDIDATE_RECEIPT "+json.dumps(report,separators=(",",":")))
