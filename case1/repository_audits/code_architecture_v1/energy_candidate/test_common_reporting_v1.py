"""Qualification of normalized evidence transport; no scientific calculations."""
import argparse,base64,csv,hashlib,json,sys,zipfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.workflows.common_reporting_v1 import publish,require

def run(out):
    require(not out.exists(),"Output exists")
    r=publish(REPO,out)
    require(r["counts"]=={"annual_energy_evidence.csv":21,"annual_ac_evidence.csv":3,"sampled_control_evidence.csv":60},"Expected coverage")
    def rows(name):
        with (out/name).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
    e=rows("annual_energy_evidence.csv");a=rows("annual_ac_evidence.csv");b=rows("sampled_control_evidence.csv")
    require(sum(x["study"]=="A" for x in e)==3 and sum(x["study"]=="B" for x in e)==18,"Energy population")
    for x in e:
        require(x["scope"]=="ANNUAL_ENERGY_ONLY","Annual energy not AC")
        require(bool(x["battery_efc_dc_output_basis"])==(x["study"]=="A") and bool(x["battery_efc_internal_withdrawal_basis"])==(x["study"]=="B"),"Do not mix EFC definitions")
        if x["study"]=="B":require(x["grid_export_kwh"]==x["unmet_load_kwh"]=="","Unavailable not zero")
    require(all(x["study"]=="A" and x["hours"]=="8760" and x["scope"]=="ARCHIVED_ANNUAL_AC_REPLAY" for x in a),"A AC scope")
    require(all(x["study"]=="B" and x["scope"]=="SAMPLED_POLICY_ROWS_NOT_ANNUAL" for x in b) and sum(int(x["points"]) for x in b)==2565,"B denominator")
    for path in (out,REPO/"case1"/"forbidden_reporting_destination"):
        try:publish(REPO,path)
        except ValueError:pass
        else:raise AssertionError("Unsafe output accepted")
    require(not any(k in sys.modules for k in ("pypsa","pandapower","linopy")),"Model import")
    print("REPORTING_TEST_PASS 21 energy / 3 annual A AC / 60 sampled B groups / 2 rejected output paths",flush=True)
    zpath=out.parent/"COMMON_REPORTING_V1.zip"
    require(not zpath.exists(),"Archive exists")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.iterdir()):z.write(f,f.name)
    with zipfile.ZipFile(zpath) as z:require(z.testzip() is None,"Archive CRC")
    raw=zpath.read_bytes();encoded=base64.b64encode(raw).decode("ascii")
    require(len(encoded)<=200000,"Trace transport cap")
    print("REPORTING_ARCHIVE_SHA "+hashlib.sha256(raw).hexdigest()+" "+str(len(raw)),flush=True)
    chunks=[encoded[i:i+4000] for i in range(0,len(encoded),4000)]
    for i,c in enumerate(chunks):print(f"REPORTING_CHUNK {i+1}/{len(chunks)} {c}")
    print("REPORTING_COMPLETE",flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
