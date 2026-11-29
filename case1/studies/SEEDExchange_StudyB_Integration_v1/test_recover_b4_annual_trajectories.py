"""Synthetic archive tests only; no claim of original artifact recovery."""
import csv, io, json, tempfile, unittest
from datetime import datetime,timedelta
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from recover_b4_annual_trajectories import PREFIX, recover, sha

def csv_bytes(fields, rows):
    s=io.StringIO(newline="")
    w=csv.writer(s);w.writerow(fields);w.writerows(rows)
    return s.getvalue().encode()

class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base=Path(cls.tmp.name)
        clock=[str(datetime(2025,1,1)+timedelta(hours=i)) for i in range(8760)]
        columns=["timestamp_lst","demand_kw","grid_import_kw","pv_dc_available_kw","curtailed_pv_dc_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh"]
        hourly=csv_bytes(columns,((t,1,0.5,0.5,0,0,0,0.5,0.2) for t in clock))
        runs=[f"fixture_{i}" for i in range(18)]
        data={r+"_hourly.csv":hourly for r in runs}
        data["plan.csv"]=csv_bytes(["run_id"],((r,) for r in runs))
        data["dispatch_summary.csv"]=b"placeholder\n"
        data["sampled_hours.csv"]=b"placeholder\n"
        data["sampled_ac.csv"]=csv_bytes(["run_id","hour_index","timestamp","inverter_p_kw","gross_kw"],((runs[i%18],i,clock[i],0.5,1) for i in range(5432)))
        summ=[dict(run_id=r,trajectory_sha256=sha(hourly),demand_kwh=8760,imports_kwh=4380,available_dc_kwh=4380,curtailed_dc_kwh=0,charge_dc_kwh=0,discharge_dc_kwh=0) for r in runs]
        report=dict(LP_optimal=18,LP_attempts=18,dispatch_summary=summ,output_hashes={n:sha(b) for n,b in data.items()})
        cls.receipt=cls.base/"receipt.json"
        cls.receipt.write_text(json.dumps(dict(pipeline=3127281806,job=18455507142,report=report)),encoding="utf-8")
        cls.artifact=cls.base/"artifact.zip"
        cls.bad=cls.base/"bad.zip"
        for path,corrupt in [(cls.artifact,False),(cls.bad,True)]:
            with ZipFile(path,"w",compression=ZIP_DEFLATED) as z:
                for n,b in data.items():z.writestr(PREFIX+n,b+(b"x" if corrupt and n=="plan.csv" else b""))
                z.writestr(PREFIX+"manifest.json",json.dumps(report))
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def test_exact_recovery(self):
        r=recover(self.artifact,self.base/"out",self.receipt)
        self.assertEqual(r["rows"],157680)
        self.assertEqual(r["sample_parity_points"],5432)
        self.assertEqual(r["all_signed_csv_hashes_passed"],22)
    def test_hash_rejection_no_output(self):
        out=self.base/"bad_out"
        with self.assertRaisesRegex(ValueError,"byte hash mismatch"):
            recover(self.bad,out,self.receipt)
        self.assertFalse(out.exists())

if __name__=="__main__":unittest.main()
