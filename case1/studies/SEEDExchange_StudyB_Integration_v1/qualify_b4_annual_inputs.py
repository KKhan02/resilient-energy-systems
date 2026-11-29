"""Qualify all 18 recovered original B4 schedules before annual AC.
Read-only evidence checks; no new AC, LP, or site/hardware selection.
"""
import argparse, io, json, math, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from run_b4_exact_cohort_pilot import HERE, BASE, PV, GUARDS, guard, verify, Hardware, validate_trajectory
from fixed_hardware import load_existing_pypsa_model
from qualify_and_plot_b4 import load, check, sha, parity

def maximum(a):
    return float(np.max(np.abs(np.asarray(a,float))))

def qualify(root, archive, out):
    verify(root)
    hashes={str(p.relative_to(root)):guard(p,h) for p,h in GUARDS.items()}
    receipt=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"))
    report=receipt["report"]
    compact=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",receipt["archive"]["sha256"],report)
    plan=compact["plan.csv"]
    parity(plan,pd.DataFrame(receipt["preflight"]["plan"]),["run_id"])
    check(len(plan)==18 and plan.run_id.is_unique,"signed plan")
    expected={k:v for k,v in report["output_hashes"].items() if k.endswith("_hourly.csv")}
    check(len(expected)==18 and set(expected)==set(plan.run_id+"_hourly.csv"),"trajectory set")
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    pv=pd.read_csv(PV)
    clock=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
    check(clock.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and clock.equals(pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns")),"clock")
    check(profiles.shape==(8760,35) and np.isfinite(profiles).all().all() and (profiles>=0).all().all() and np.allclose(profiles.sum(),1898,atol=1e-7,rtol=0),"frozen profiles")
    pvpu=pv.pv_dc_kw_per_kwp.to_numpy(float)
    check(np.isfinite(pvpu).all() and ((pvpu>=0)&(pvpu<=1)).all(),"PV")
    model=load_existing_pypsa_model(root)
    summaries={x["run_id"]:x for x in report["dispatch_summary"]}
    results=[]
    samples=compact["sampled_ac.csv"]
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        check(names.count("manifest.json")==1 and json.loads(z.read("manifest.json"))==report,"original manifest")
        for r in plan.itertuples():
            name=r.run_id+"_hourly.csv"
            check(names.count(name)==1,"missing/duplicate trajectory "+name)
            b=z.read(name)
            check(sha(b)==expected[name]==summaries[r.run_id]["trajectory_sha256"],"signed bytes "+name)
            t=pd.read_csv(io.BytesIO(b))
            members=r.members.split(";")
            check(len(set(members))==int(r.house_count) and set(members)<=set(profiles),"membership")
            d=profiles[members].sum(axis=1)
            h=Hardware(int(r.panels),int(r.battery_modules),float(r.battery_power_dc_kw),float(r.inverter_kva),float(r.transformer_kva),float(r.loading_pu),.98,"zero",float(r.equipment_annual_usd),float(r.historical_cost_usd))
            validate_trajectory(t,d,h,.20,name)
            fields=["demand_kw","pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","grid_import_kw","grid_export_kw","unserved_kw","curtailed_pv_dc_kw"]
            a=t[fields].to_numpy(float)
            check(np.isfinite(a).all() and a.min()>=-1e-6,"nonnegative/finite "+name)
            check(t.unserved_kw.abs().max()<=1e-6 and t.grid_export_kw.abs().max()<=1e-6,"ENS/export "+name)
            check(h.battery_power_dc_kw<=h.battery_modules*2.24+1e-6 and h.battery_power_dc_kw<=model.INVERTER_BATTERY_PORT_KW[h.inverter_kva]+1e-6 and h.panels*model.PANEL_KW<=1.5*h.inverter_kva+1e-6,"hardware proxy "+name)
            check(t.battery_charge_dc_kw.max()<=h.battery_power_dc_kw+1e-5 and (t.battery_discharge_dc_kw/model.ETA_BAT).max()<=h.battery_power_dc_kw+1e-5,"battery port "+name)
            pvdelta=maximum(t.pv_dc_available_kw-h.panels*model.PANEL_KW*pvpu)
            check(pvdelta<=1e-5,"PV availability "+name)
            check((t.pv_dc_generated_kw-t.pv_dc_available_kw).max()<=1e-5,"PV generation limit "+name)
            spill=maximum(t.curtailed_pv_dc_kw-(t.pv_dc_available_kw-t.pv_dc_generated_kw).clip(lower=0))
            check(spill<=1e-5,"curtailment "+name)
            dc=maximum(t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV)
            ac=maximum(t.inverter_ac_kw+t.grid_import_kw+t.unserved_kw-t.grid_export_kw-t.demand_kw)
            e=t.battery_soc_usable_kwh.to_numpy(float)
            soc=maximum(e-np.roll(e,1)-model.ETA_BAT*t.battery_charge_dc_kw+t.battery_discharge_dc_kw/model.ETA_BAT)
            check(dc<=1e-4 and ac<=5e-4 and soc<=1e-3,"energy balances "+name)
            q=t.demand_kw*math.tan(math.acos(h.load_pf))
            pcc=np.hypot(t.grid_import_kw-t.grid_export_kw,q)
            check(pcc.max()<=h.transformer_kva*h.loading_pu+1e-3,"original scalar transformer envelope "+name)
            check(maximum(t.pcc_kva_proxy-pcc)<=1e-5,"saved scalar kVA "+name)
            physical=(e+h.battery_modules*(5.12-4.325))/(h.battery_modules*5.12)
            check(physical.min()>=.20-1e-6 and physical.max()<=1.+1e-6,"physical SOC "+name)
            s=summaries[r.run_id]
            agg=dict(demand_kwh=float(t.demand_kw.sum()),imports_kwh=float(t.grid_import_kw.sum()),
                available_dc_kwh=float(t.pv_dc_available_kw.sum()),curtailed_dc_kwh=float(t.curtailed_pv_dc_kw.sum()),
                charge_dc_kwh=float(t.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(t.battery_discharge_dc_kw.sum()),
                self_sufficiency_pct=float(100*(t.demand_kw.sum()-t.grid_import_kw.sum())/t.demand_kw.sum()),
                physical_window_efc=float(t.battery_discharge_dc_kw.sum()/model.ETA_BAT/(4.096*h.battery_modules)))
            for k,v in agg.items():check(abs(v-float(s[k]))<=1e-5,"annual aggregate "+name+" "+k)
            check(abs(float(physical.min())-s["min_physical_soc"])<=1e-6 and abs(float(physical.max())-s["max_physical_soc"])<=1e-6,"SOC summary "+name)
            k=samples[samples.run_id.eq(r.run_id)]
            ix=k.hour_index.to_numpy(int)
            check(maximum(t.inverter_ac_kw.to_numpy()[ix]-k.inverter_p_kw)<=1e-8 and maximum(t.demand_kw.to_numpy()[ix]-k.gross_kw)<=1e-8,"sample parity "+name)
            results.append(dict(run_id=r.run_id,sha256=expected[name],hours=len(t),sample_points=len(k),min_physical_soc=float(physical.min()),max_physical_soc=float(physical.max()),max_dc_residual_kw=dc,max_ac_residual_kw=ac,max_soc_residual_kwh=soc,max_pv_delta_kw=pvdelta,max_pcc_proxy_kva=float(pcc.max()),**agg))
    check(sum(r["hours"] for r in results)==157680 and sum(r["sample_points"] for r in results)==5432,"coverage")
    out.mkdir(parents=True,exist_ok=False)
    df=pd.DataFrame(results)
    df.to_csv(out/"qualified_annual_inputs.csv",index=False)
    result=dict(status="QUALIFIED_B4_ANNUAL_INPUTS_NOT_AC_VALIDATED",archive_sha256=sha(archive.read_bytes()),source_compact_sha256=receipt["archive"]["sha256"],source_hashes=hashes,trajectories=len(df),hours=int(df.hours.sum()),sample_points=int(df.sample_points.sum()),new_AC_solves=0,new_LP_solves=0,output_sha256=sha((out/"qualified_annual_inputs.csv").read_bytes()),results=results)
    (out/"manifest.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B4_ANNUAL_INPUT_QUAL_JSON "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--repo-root",type=Path,default=Path("."))
    a.add_argument("--archive",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    x=a.parse_args()
    qualify(x.repo_root.resolve(),x.archive,x.out)
