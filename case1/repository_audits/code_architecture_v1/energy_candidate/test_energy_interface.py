"""Small deterministic software regression only. Never run annual optimization."""
import argparse,hashlib,io,json,sys,unittest,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from energy_interface import EnergyModel,authenticate

REPO=Path(__file__).resolve().parents[4]
E=None
DELTAS={}
ARCHIVE={}
def check(ok,message):
    if not ok:raise ValueError(message)
def fixture():
    # 24 synthetic hours; force nanosecond index for original make_network.
    idx=pd.date_range("2025-01-01",periods=24,freq="h").as_unit("ns")
    d=pd.Series(np.tile([.9,1.3,1.1,.8],6),index=idx)
    pv=pd.Series([0.]*6+[.2,.4,.6,.8,.9,.95,.9,.8,.6,.4,.2,.1]+[0.]*6,index=idx)
    return d,pv
def hardware():
    return E.fixed_module.Hardware(12,2,2.,5.,5.,.9,.98,"zero",0.,0.)
def compare(a,b,name,tol=1e-8):
    pd.testing.assert_frame_equal(a,b,check_exact=False,atol=tol,rtol=0)
    DELTAS[name]=float(np.max(np.abs(a.to_numpy(float)-b.to_numpy(float))))
def compare_summary(a,b):
    check(set(a)==set(b),"Summary schema")
    for k in a:
        if isinstance(a[k],str):check(a[k]==b[k],"Summary status "+k)
        else:check(abs(float(a[k])-float(b[k]))<=1e-8,"Summary "+k)

class Gate(unittest.TestCase):
    def test_fixed(self):
        d,p=fixture();h=hardware()
        corridors={d.index[12]:(.4,1.0)}
        a,sm=E.fixed_module.solve_fixed(REPO,h,d,p,corridors,.20)
        b,sn=E.fixed(h,d,p,corridors,.20,fixture=True)
        compare(a,b,"fixed");compare_summary(sm,sn)
        self.assertTrue(.4-1e-8<=b.loc[d.index[12],"inverter_ac_kw"]<=1.+1e-8)
        self.assertLessEqual(b.grid_export_kw.abs().max(),1e-6)
        self.assertLessEqual(b.unserved_kw.abs().max(),1e-6)
        self.assertGreaterEqual(b.battery_soc_usable_kwh.min(),E.fixed_module.physical_soc_floor_usable_kwh(2,.2)-1e-5)
    def test_investment(self):
        d,p=fixture()
        s=E.model.Settings(max_panels=12,fixed_panels=12,max_battery_modules=2,fixed_battery_modules=2,
                           max_battery_power_kw=2.,max_inverter_kva=5.,discrete=True)
        n=E.model.solve(d,p,s)
        a=E.model.extract(n,s,d);sm=E.model.summarize(n,a,s,"COMMON_INVESTMENT")
        b,sn=E.investment(s,d,p,fixture=True)
        compare(a,b,"investment");compare_summary(sm,sn)
        self.assertAlmostEqual(sn["panels_equivalent"],12.)
        self.assertAlmostEqual(sn["battery_modules_equivalent"],2.)
    def test_causal(self):
        d,p=fixture();h=hardware()
        a=E.a.causal_pv_first_dispatch(d.to_numpy(float),p.to_numpy(float)*h.panels*E.model.PANEL_KW,3.,h.panels,h.battery_modules,h.inverter_kva,h.battery_power_dc_kw)
        a.index=d.index;a.index.name="timestamp_lst"
        b=E.causal(h,d,p,3.,fixture=True)
        compare(a,b,"causal",1e-10)
    def test_input_guards(self):
        d,p=fixture();h=hardware()
        with self.assertRaises(ValueError):E.fixed(h,d,p)
        with self.assertRaises(ValueError):E.fixed(h,d,p.shift(1),fixture=True)
        with self.assertRaises(ValueError):E.causal(h,d.iloc[:-1],p,3.,fixture=True)
        with self.assertRaises(ValueError):E.causal(h,d,p*2,3.,fixture=True)
    def test_archived_readonly(self):
        S=REPO/"case1/studies";B=S/"SEEDExchange_StudyB_Integration_v1"
        path=B/"outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip"
        digest=authenticate(path,"2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef")
        rec=json.loads((B/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"))
        source=S/"SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
        raw=pd.read_csv(source/"household_profiles_2025_excel_35.csv")
        m=pd.read_csv(source/"fixed_house_to_profile_map.csv")
        clock=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
        profiles=pd.DataFrame({r.house:raw[r.profile_column].to_numpy(float) for r in m.itertuples()},index=clock)
        self.assertEqual(profiles.shape,(8760,35))
        plan=pd.DataFrame(rec["preflight"]["plan"])
        self.assertEqual(len(plan),18)
        count=0;max_metric_delta=0.
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(z.read("manifest.json")),rec["report"])
            for r in plan.itertuples():
                name=r.run_id+"_hourly.csv";b=z.read(name)
                self.assertEqual(hashlib.sha256(b).hexdigest(),rec["report"]["output_hashes"][name])
                t=pd.read_csv(io.BytesIO(b))
                d=profiles[r.members.split(";")].sum(axis=1)
                h=E.fixed_module.Hardware(int(r.panels),int(r.battery_modules),float(r.battery_power_dc_kw),float(r.inverter_kva),float(r.transformer_kva),float(r.loading_pu),.98,"zero",float(r.equipment_annual_usd),float(r.historical_cost_usd))
                E.validate_annual(t,d,h,.20,name)
                old=E.a.metrics_for_dispatch(t,h.battery_modules);new=E.metrics(t,h.battery_modules)
                self.assertEqual(old,new)
                saved=next(x for x in rec["report"]["dispatch_summary"] if x["run_id"]==r.run_id)
                for k,v in [("demand_kwh","demand_kwh"),("grid_import_kwh","imports_kwh"),("available_pv_dc_kwh","available_dc_kwh"),("curtailed_pv_dc_kwh","curtailed_dc_kwh"),("battery_charge_dc_kwh","charge_dc_kwh"),("battery_discharge_dc_kwh","discharge_dc_kwh"),("self_sufficiency_pct","self_sufficiency_pct")]:
                    diff=abs(new[k]-saved[v]);self.assertLessEqual(diff,1e-5);max_metric_delta=max(max_metric_delta,diff)
                count+=len(t)
        self.assertEqual(count,157680)
        ARCHIVE.update(trajectories=18,hours=count,archive_sha256=digest,max_saved_metric_delta=max_metric_delta)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);x=a.parse_args()
    if x.out.exists():raise FileExistsError(x.out)
    E=EnergyModel(REPO)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Gate))
    if not result.wasSuccessful():sys.exit(1)
    report=dict(status="PASS",tests=result.testsRun,synthetic_lp_solves=2,synthetic_milp_solves=2,
                max_numeric_deltas=DELTAS,archived_readonly=ARCHIVE,source_sha256=E.source_hashes,
                new_annual_LP_solves=0,new_annual_AC_solves=0,
                limitations=["Delegation equivalence, not independent PyPSA equation verification.",
                             "24-hour artificial fixtures have no annual economic interpretation.",
                             "No new production callsites; no Study C or full chronological optimization rerun."])
    x.out.mkdir(parents=True)
    (x.out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("ENERGY_INTERFACE_RECEIPT "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
