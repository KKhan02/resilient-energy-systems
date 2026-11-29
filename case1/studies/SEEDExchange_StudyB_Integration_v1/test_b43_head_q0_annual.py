"""Read-only signed plan checks and synthetic annual accounting guards."""
import unittest
import pandas as pd
import numpy as np
from run_b43_head_q0_annual import sources,plan_cases,summary
class Tests(unittest.TestCase):
    def test_signed_matrix(self):
        _,d=sources()
        p=plan_cases(d["plan.csv"],d["sampled_ac.csv"])
        self.assertEqual(len(p),24)
        self.assertEqual(int(p.hours.sum()),210240)
        self.assertEqual(p.groupby("house_count").size().to_dict(),{5:8,10:8,15:8})
    def test_reject_incomplete_matrix(self):
        _,d=sources()
        s=d["sampled_ac.csv"];s=s[~(s.run_id.eq("N5_MIN_HIST_COST_PVBESS_5kVA")&s.topology.eq("STAR")&s.condition.eq("REFERENCE"))]
        with self.assertRaises(ValueError):plan_cases(d["plan.csv"],s)
    def test_accounting_reject_partial_year(self):
        t=pd.DataFrame(dict(grid_import_kw=[1.],curtailed_pv_dc_kw=[0.],battery_discharge_dc_kw=[0.]))
        f=pd.DataFrame(dict(converged=[True],all_lv_pass=[True],min_lv_voltage_pu=[.99],max_lv_voltage_pu=[1.],trafo_loading_pct=[30.],line_loading_pct=[20.],pcc_p_kw=[1.1],loss_kw=[.1],balance_residual_kw=[0.]))
        s=summary(f,t,100.,.29)
        self.assertIsNone(s["ac_import_kwh"])
        self.assertFalse(s["full_year_pass"])
    def test_full_year_accounting(self):
        n=8760
        t=pd.DataFrame(dict(grid_import_kw=np.ones(n),curtailed_pv_dc_kw=np.zeros(n),battery_discharge_dc_kw=np.zeros(n)))
        f=pd.DataFrame(dict(converged=np.ones(n,dtype=bool),all_lv_pass=np.ones(n,dtype=bool),min_lv_voltage_pu=np.full(n,.99),max_lv_voltage_pu=np.ones(n),trafo_loading_pct=np.full(n,30.),line_loading_pct=np.full(n,20.),pcc_p_kw=np.full(n,1.1),loss_kw=np.full(n,.1),balance_residual_kw=np.zeros(n)))
        s=summary(f,t,100.,.29)
        self.assertAlmostEqual(s["ac_import_kwh"],9636.)
        self.assertTrue(s["full_year_pass"])
        self.assertFalse(s["economically_feasible_design_claim"])
        f.loc[0,"converged"]=False
        s=summary(f,t,100.,.29)
        self.assertIsNone(s["ac_import_kwh"])
        self.assertEqual(s["failed_hours"],1)
if __name__=="__main__":unittest.main()
