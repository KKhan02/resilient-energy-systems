"""Synthetic tests for B4.2 canonical input parity, no AC calculations."""
import unittest
import pandas as pd
from run_b42_control import canonicalize_inputs
class InputParityTests(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame(dict(hour_index=[0,0,0,1,1,1],placement=["head","middle","end"]*2,
            inverter_p_kw=[1.,1.+1e-12,1.-1e-12,2.,2.,2.],gross_kw=[3.]*6,pf=[.98]*6,
            route_factor=[1.]*6,timestamp=["2025-01-01 00:00:00"]*3+["2025-01-01 01:00:00"]*3,
            topology=["STAR"]*6,site_id=["B_TEST"]*6))
    def test_roundoff_uses_signed_head(self):
        d,delta=canonicalize_inputs(self.fixture())
        self.assertEqual(d.inverter_p_kw.tolist(),[1.,1.,1.,2.,2.,2.])
        self.assertGreater(delta["inverter_p_kw"],0)
        self.assertLessEqual(delta["inverter_p_kw"],1e-10)
    def test_material_difference_rejected(self):
        t=self.fixture();t.loc[1,"inverter_p_kw"]+=.001
        with self.assertRaisesRegex(ValueError,"source parity inverter_p_kw"):
            canonicalize_inputs(t)
    def test_identity_change_rejected(self):
        t=self.fixture();t.loc[1,"site_id"]="WRONG"
        with self.assertRaisesRegex(ValueError,"source parity site_id"):
            canonicalize_inputs(t)
if __name__=="__main__":unittest.main()
