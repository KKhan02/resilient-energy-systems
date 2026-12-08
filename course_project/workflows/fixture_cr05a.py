"""Deterministic CR05A qualification. No production annual LP/AC or outage campaign."""
import csv, hashlib, json, math, os, subprocess
from datetime import datetime,timedelta
from pathlib import Path
from causal_cr05 import Hardware,step,trajectory,periodic
import publish_cr05a as pub
ROOT=Path(__file__).resolve().parents[2]; COURSE=ROOT/"course_project"
PIN={
"config/course.json":"61fa5f9de16e99318faf9cfe92d7192d13e115c5891c780036fca2496d7b8005",
"data/CR01B_HARDWARE_CANDIDATES.json":"9ef0dbd8240447532b2473ad76b305d4dc2d384ebccca6f5c95d9ee58efa4930",
"workflows/course_dispatch.py":"c90352e9cc3f199cd7716ae19a0068da7db8916f87c937454da23c34dab89907",
"source_snapshot/v1/case1/studies/pypsa_joint_optimization_v1/model.py":"4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab",
"source_snapshot/v1/case1/studies/architecture_comparison/ARCH04B_CAUSAL_RESERVE_METHOD_2026-12-04.md":"0c280226cf42b2cec9d5e74e4cc9fc9952edccbff1b00b187a8f0b51dc432845",
"source_snapshot/v1/case1/studies/architecture_comparison/ARCH04A_CONDITIONAL_ADEQUACY_METHOD_2026-12-04.md":"846c018d2cbd881c61500663efb66124341be1ac9a48e78192f7d7154e3506d8",
"results/cr04e3c_pipeline_3169935208/receipt.json":"adc3753ef4f3b8489a7fa08193e928e2a27b5a7aa93027256f63d2698438fe55"}
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def near(x,y):
    return abs(x-y)<=1e-8
def main():
    pipeline=pub.gate()
    prefix="course_project/results/cr05a_pipeline_"+pipeline+"/"
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    out=COURSE/"results"/("cr05a_job_"+pipeline)
    out.mkdir(parents=True,exist_ok=False)
    raw={}
    for path,expected in PIN.items():
        b=subprocess.check_output(["git","show","HEAD:course_project/"+path],cwd=ROOT)
        req(pub.sha(b)==expected,"Git source identity "+path)
        if path.startswith(("data/","source_snapshot/","results/")):
            req((COURSE/path).read_bytes()==b,"Checkout source identity "+path)
        raw[path]=b
    cfg=json.loads(raw["config/course.json"]);hw0=json.loads(raw["data/CR01B_HARDWARE_CANDIDATES.json"])
    req(cfg["battery"]["reserve_levels"]==[.2,.4,.6] and cfg["battery"]["module_nominal_kwh"]==5.12,"Reserve provenance")
    req(cfg["battery"]["physical_min_soc"]==.2 and cfg["export"]["grid_charging"] is False,"Policy provenance")
    req(cfg["households"]==34 and sum(x["panels"] for x in cfg["territories"])==55,"Course scope")
    req({x["operating_kva"]:x["battery_continuous_kw"] for x in hw0["candidates"]}=={3:3.,5:5.376},"Port provenance")
    req(hw0["battery_reference"]["module_screen_kw"]==2.24 and hw0["battery_reference"]["legacy_store_kwh"]==4.325,"Store provenance")
    rows=[];checks=[];max_res=0.
    def check(name,condition):
        req(bool(condition),name);checks.append({"test":name,"status":"PASS"})
    def audit(row,h,r):
        nonlocal max_res
        x=row; s=x["soc_start_kwh"];e=x["soc_end_kwh"];c=x["battery_charge_dc_kw"];w=x["battery_store_withdrawal_kw"]
        b=x["battery_discharge_dc_kw"];inv=x["inverter_ac_kw"];imp=x["grid_import_kw"];exp=x["grid_export_kw"];ens=x["unserved_kw"]
        # independent balance equations, expressed using Store-side energy and source efficiencies
        residuals=[e-s-math.sqrt(.95)*c+w,b-math.sqrt(.95)*w,
          x["pv_dc_available_kw"]+b-c-x["curtailed_pv_dc_kw"]-inv/.95,
          inv+imp-exp+ens-x["demand_kw"]]
        max_res=max(max_res,*map(abs,residuals))
        req(max(map(abs,residuals))<=1e-8,"Independent balance")
        req(all(math.isfinite(v) and v>=-1e-8 for k,v in x.items() if isinstance(v,(int,float))),"Finite nonnegative")
        req(c<=h.port+1e-8 and w<=h.port+1e-8 and inv<=h.kva+1e-8,"Power limits")
        req(h.floor-1e-8<=e<=h.maximum+1e-8,"Physical SOC")
        req(w<=max(0.,s-x["active_floor_kwh"])+1e-8,"Reserve")
        req(c*w<=1e-8 and imp*exp<=1e-8 and w*exp<=1e-8,"Exclusive flows")
        req(c<=max(0.,x["pv_dc_available_kw"]-x["direct_pv_ac_kw"]/.95)+1e-8,"PV-only charge")
        req(near(x["direct_pv_ac_kw"],min(x["pv_dc_available_kw"]*.95,x["demand_kw"],h.kva)),"PV first")
        req(near(x["active_floor_kwh"],h.reserve(r) if x["grid_available"] else h.floor),"Active floor identity")
        req((ens==0 if x["grid_available"] else imp==0 and exp==0),"Mode accounting")
        req(x["export_enabled"] or exp==0,"Zero export")
    def one(name,h,r,d,g,s,export=True,grid=True):
        x=step(d,g,s,h,r,export=export,grid=grid);audit(x,h,r)
        rows.append(dict(case=name,modules=h.modules,kva=h.kva,reserve=r,**x))
        return x
    for kva in (3,5):
        h=Hardware(3,kva); cap=h.panels*.435
        for r in (.2,.4,.6):
            tag=f"{kva}kVA_R{int(r*100)}"
            check(tag+"_reserve",near(h.reserve(r),3*(.229+(r-.2)*5.12)))
            x=one(tag+"_floor",h,r,2.,0.,h.reserve(r))
            check(tag+"_floor_no_discharge",near(x["grid_import_kw"],2.) and x["battery_store_withdrawal_kw"]==0)
            x=one(tag+"_below_reserve",h,r,2.,0.,h.floor)
            check(tag+"_below_no_invented_energy",near(x["soc_end_kwh"],h.floor) and near(x["grid_import_kw"],2.))
            x=one(tag+"_charge_port",h,r,0.,cap,h.floor)
            check(tag+"_charge_port_value",near(x["battery_charge_dc_kw"],min(cap,h.port,(h.maximum-h.floor)/math.sqrt(.95))))
            x=one(tag+"_discharge_port",h,r,10.,0.,h.maximum)
            expected=min(h.port,h.maximum-h.reserve(r),kva/(.95*math.sqrt(.95)))
            check(tag+"_discharge_port_value",near(x["battery_store_withdrawal_kw"],expected) and x["grid_import_kw"]>0)
            x=one(tag+"_full_export",h,r,0.,cap,h.maximum)
            z=one(tag+"_full_zero",h,r,0.,cap,h.maximum,False)
            check(tag+"_export_match",near(x["soc_end_kwh"],z["soc_end_kwh"]) and near(x["grid_import_kw"],z["grid_import_kw"]) and near(x["grid_export_kw"],min(.95*cap,kva)) and near(z["curtailed_pv_dc_kw"],cap))
            x=one(tag+"_outage",h,r,10.,0.,h.reserve(r),grid=False)
            check(tag+"_outage_release",near(x["battery_store_withdrawal_kw"],min(h.port,h.reserve(r)-h.floor,kva/(.95*math.sqrt(.95)))) and x["unserved_kw"]>0)
            x=one(tag+"_mixed",h,r,1.,min(cap,.8),h.maximum)
            check(tag+"_mixed_local",near(x["local_supply_kw"],1.) and near(x["grid_import_kw"],0.))
            x=one(tag+"_inverter_cap",h,r,10.,cap,h.maximum)
            check(tag+"_cap_no_clipped_demand",near(x["inverter_ac_kw"],min(kva,cap*.95+min(h.port,h.maximum-h.reserve(r))*.95*math.sqrt(.95))) and near(x["grid_import_kw"],10.-x["inverter_ac_kw"]))
            clock=[datetime(2025,1,1)+timedelta(hours=i) for i in range(48)]
            d=[1.6 if t.hour<7 or t.hour>=18 else .8 for t in clock]
            g=[cap*.8 if 9<=t.hour<16 else 0. for t in clock]
            a,it=periodic(clock,d,g,h,r);z,iz=periodic(clock,d,g,h,r,export=False)
            check(tag+"_cyclic",near(a[0]["soc_start_kwh"],a[-1]["soc_end_kwh"]) and 1<=it<=30 and 1<=iz<=30)
            check(tag+"_matched_48h",all(near(u["soc_end_kwh"],v["soc_end_kwh"]) and near(u["grid_import_kw"],v["grid_import_kw"]) and v["grid_export_kw"]==0 for u,v in zip(a,z)))
            # Same initial SOC, identical prefix, changed future. Periodic initialization is not used for this test.
            first=trajectory(clock,d,g,h.maximum,h,r)
            second=trajectory(clock,d[:24]+[2.]*24,g[:24]+[0.]*24,h.maximum,h,r)
            check(tag+"_causal_prefix",first[:24]==second[:24])
            for label,seq in (("periodic_export",a),("periodic_zero",z)):
                for x in seq:
                    audit(x,h,r)
                    rows.append(dict(case=tag+"_"+label,modules=h.modules,kva=h.kva,reserve=r,**x))
        h0=Hardware(0,kva)
        x=one(f"{kva}kVA_B0",h0,.2,1.,cap,0.)
        check(f"{kva}kVA_B0_no_storage",x["soc_end_kwh"]==0 and x["battery_charge_dc_kw"]==0 and x["battery_store_withdrawal_kw"]==0)
    h=Hardware(1,3)
    bad=[("negative_demand",lambda:step(-1,0,h.floor,h)),("negative_pv",lambda:step(1,-1,h.floor,h)),
         ("excess_pv",lambda:step(1,4,h.floor,h)),("nan",lambda:step(math.nan,0,h.floor,h)),
         ("soc_below",lambda:step(1,0,0,h)),("soc_above",lambda:step(1,0,9,h)),
         ("reserve",lambda:step(1,0,h.floor,h,.3)),("modules",lambda:Hardware(-1,3)),
         ("device",lambda:Hardware(1,4)),("irregular_clock",lambda:trajectory([datetime(2025,1,1),datetime(2025,1,1,2)],[1,1],[0,0],h.floor,h)),
         ("duplicate_clock",lambda:trajectory([datetime(2025,1,1)]*2,[1,1],[0,0],h.floor,h)),
         ("length",lambda:trajectory([datetime(2025,1,1)],[1,1],[0],h.floor,h))]
    for name,fn in bad:
        rejected=False
        try:fn()
        except ValueError:rejected=True
        check("reject_"+name,rejected)
    def write_csv(name,data):
        fields=list(dict.fromkeys(k for row in data for k in row))
        with (out/name).open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader();writer.writerows(data)
    write_csv("fixture_checks.csv",checks);write_csv("fixture_hourly.csv",rows)
    names=("fixture_checks.csv","fixture_hourly.csv")
    rec=dict(status="CR05A_CAUSAL_FIXTURE_PASS",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],
        source_pins=PIN,checks=len(checks),hourly_records=len(rows),max_balance_residual=max_res,new_AC=0,new_LP=0,
        production_annual_runs=0,production_outage_runs=0,output_sha256={n:pub.sha((out/n).read_bytes()) for n in names},
        limitation="Synthetic hourly energy/controller fixtures only. No causal annual performance, AC, field hardware or dynamic GFM claim.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr05a_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"])
    pub.publish_exact(prefix,files,pipeline)
    print("CR05A_PASS "+json.dumps(rec),flush=True)
if __name__=="__main__":main()
