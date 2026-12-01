"""B46 combined fixed reinforcement and chronological two-hour reserve correction."""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.core import ac_point as ac
from case1.workflows import b45_annual_impedance_v1 as b45
from case1.core.energy_interface import EnergyModel
from run_b4_exact_cohort_pilot import GUARDS,guard,PV

ROOT=d.ROOT
q=d.q
check=d.check
sha=d.sha
TARGETS={"22_ALL3":"d4a659b3fa467736d2a2c25508d82699ec1d0fbb2dd31bc0b8456b17fd94972b",
         "22_SHARED4":"f52412565d429d0ba9ff6d2538f0f15a01c0f4d6fdec440ee53b5fc40ede19aa"}
HOURS=(7939,7940)

def reinforced_source(option):
    path=ROOT/d.DIR/"outputs/b45_annual_2026-12-01"/(option+"_B45_ANNUAL.zip")
    check(sha(path.read_bytes())==TARGETS[option],"Reinforced annual archive")
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None,"CRC")
        rec=json.loads(z.read("receipt.json"))
        for n,h in rec["output_sha256"].items():check(sha(z.read(n))==h,"Member "+n)
        cfg=json.loads(z.read("configuration.json"))
        f=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
        inv=pd.read_csv(io.BytesIO(z.read("branch_inventory.csv")))
    check(rec["option"]==option and cfg["option"]==option and len(f)==8760 and f.converged.all(),"Identity")
    check(f.hour_index.tolist()==list(range(8760)) and f.loc[~f.all_lv_pass,"hour_index"].tolist()==list(HOURS),"Failure set")
    check(rec["summary"]["under_voltage_hours"]==0 and rec["summary"]["trafo_overload_hours"]==2,"Thermal only")
    return cfg,f,inv,rec

def transport(out,names,kind,case):
    path=out.parent/(case+"_"+kind+".zip")
    check(not path.exists(),"Fresh archive")
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in names:z.write(out/name,name)
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"Archive CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode("ascii")
    print("B46_RESERVE_ARCHIVE "+kind+" "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Trace transport cap; artifact retained")
    chunks=[s[j:j+4000] for j in range(0,len(s),4000)]
    for j,c in enumerate(chunks):print(f"B46_RESERVE_CHUNK {kind} {j+1}/{len(chunks)} {c}",flush=True)

def run(b1,archive,out,case):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    check(case in TARGETS,"Two severe reinforcement alternatives only")
    for path,h in GUARDS.items():guard(path,h)
    option=case;cid="B43_Q0_22"
    rcfg,oldac,inv,reinforced=reinforced_source(option)
    _,scope,mult=b45.PLAN[option]
    r,old,profiles,net,meta,signed,original,config,equip,tariff=d.prepare(b1,archive,out,cid)
    table=pd.read_csv(ROOT/d.DIR/"B43_COMPLETE_ANNUAL_SUMMARY.csv").set_index("case_year_id")
    oldconfig,originalac=d.annual(cid,table)
    for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
        check(oldconfig[k]==config[k],"Original identity "+k)
    for k in ("case_year_id","run_id","case_id","site_id","condition","topology","layout","transformer_kva","pf","route_factor","members","equipment_id","inverter_kva","policy","placement","trajectory_sha256","source_archive_sha256","qualification_sha256","geometry_receipt_sha256","core_sha256"):
        check(rcfg[k]==config[k],"Reinforced identity "+k)
    for k,c in (("gross_kw","demand_kw"),("inverter_p_kw","inverter_ac_kw"),("battery_soc_usable_kwh","battery_soc_usable_kwh"),("pv_dc_available_kw","pv_dc_available_kw")):
        check(np.allclose(oldac[k],old[c],atol=1e-10,rtol=0),"Original annual source "+k)
    check(pd.to_datetime(oldac.timestamp).tolist()==pd.to_datetime(old.timestamp_lst).tolist(),"Clock")
    r1=q.planner.read_json(ROOT,q.planner.B1,q.planner.PINNED[q.planner.B1])
    g=q.tables(b1,r1)
    no=g["network_nodes"];no=no[no.case_id.eq(r.case_id)]
    en=g["network_branches"];en=en[en.case_id.eq(r.case_id)]
    branches=[]
    terr,lengths,shared=q.make_territory(no,en,r.route_factor,r.layout,r.transformer_kva)
    net,meta=q.net_for(terr,no,"head")
    check(set(meta["loads"])==set(r.members.split(";")),"Cohort")
    ids=meta["line_ids"]
    expected={"proposed_branch_"+str(x.branch_id):float(x.base_length_m)*r.route_factor/1000 for x in en.itertuples()}
    check(len(ids)==len(expected) and set(net.line.loc[ids,"name"])==set(expected),"Branch identity")
    check(net.line.loc[ids,"name"].is_unique and net.line.loc[ids,"parallel"].eq(1).all(),"Original circuits")
    check(np.allclose(net.line.loc[ids,"r_ohm_per_km"],1.312,atol=1e-12,rtol=0) and np.allclose(net.line.loc[ids,"x_ohm_per_km"],.16,atol=1e-12,rtol=0) and np.allclose(net.line.loc[ids,"max_i_ka"],.18,atol=1e-12,rtol=0),"Original line parameters")
    selected=[j for j in ids if scope=="ALL" or scope=="SHARED" and net.line.at[j,"name"].removeprefix("proposed_branch_") in shared]
    check(scope=="BASE" and not selected or scope=="ALL" and len(selected)==len(ids) or scope=="SHARED" and 0<len(selected)<len(ids),"Branch scope")
    # pandapower's parallel parameter applies equal uncoupled circuits:
    # series impedance / n; aggregate ampacity * n. No mutual coupling model.
    net.line.loc[selected,"parallel"]=mult
    check(net.line.loc[ids,"parallel"].isin([1,mult]).all(),"Parallel assignment")
    length_extra=0.
    for j in ids:
        name=str(net.line.at[j,"name"]);length=float(net.line.at[j,"length_km"])
        check(abs(length-expected[name])<1e-9,"Length unchanged")
        n=int(net.line.at[j,"parallel"]);length_extra+=(n-1)*length*1000
        branches.append(dict(case_year_id=cid,scope=scope,multiplier=mult,branch_id=name.removeprefix("proposed_branch_"),length_m=length*1000,circuits=n,equivalent_r_ohm_per_km=1.312/n,equivalent_x_ohm_per_km=.16/n,aggregate_ampacity_a=180*n,extra_circuit_m=(n-1)*length*1000))

    inventory=pd.DataFrame(branches).sort_values("branch_id").reset_index(drop=True)
    refinv=inv[inv.case_year_id.eq(cid)&inv.scope.eq(scope)&inv.multiplier.eq(mult)].sort_values("branch_id").reset_index(drop=True)
    check(len(inventory)==len(refinv)==15 and inventory.branch_id.equals(refinv.branch_id),"Inventory identity")
    for c in ("length_m","circuits","equivalent_r_ohm_per_km","equivalent_x_ohm_per_km","aggregate_ampacity_a","extra_circuit_m"):
        check(np.allclose(inventory[c],refinv[c],atol=1e-9,rtol=0),"B45 inventory "+c)

    probes=[];corridors={};probe_count=0
    for i in HOURS:
        p0=float(old.inverter_ac_kw.iloc[i]);cap=min(float(r.inverter_kva),float(old.demand_kw.iloc[i]))
        a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],r.pf,p0,0.,exact_cohort=True),ac.B42,0.)
        d.compare_baseline(a,oldac.iloc[i])
        grid=sorted(set([p0,cap]+[float(v) for v in np.linspace(p0,cap,101)]))
        good=[]
        for p in grid:
            a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[i],r.pf,p,0.,exact_cohort=True),ac.B42,0.);probe_count+=1
            probes.append(dict(hour_index=i,test_p_kw=p,**a))
            if a["all_lv_pass"]:good.append(p)
        check(good and all(x in good for x in grid[grid.index(good[0]):]),"Contiguous passing sampled tail required")
        corridors[i]=(min(good),max(good))
    q.write_new(out/"p_probes.csv",pd.DataFrame(probes).to_csv(index=False).encode())
    q.write_new(out/"branch_inventory.csv",inventory.to_csv(index=False).encode())

    idx=pd.DatetimeIndex(pd.to_datetime(old.timestamp_lst)).as_unit("ns")
    demand=pd.Series(profiles.sum(axis=1).to_numpy(float),index=idx)
    pv=pd.read_csv(PV)
    check(pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns").equals(idx),"PV clock")
    pv=pd.Series(pv.pv_dc_kw_per_kwp.to_numpy(float),index=idx)
    rec,_=q.sources()
    row=next(x for x in rec["preflight"]["plan"] if x["run_id"]==r.run_id)
    check(row["equipment_id"]==r.equipment_id and row["members"]==r.members,"Hardware/cohort")
    energy=EnergyModel(ROOT);model=energy.model
    hw=energy.fixed_module.Hardware(int(row["panels"]),int(row["battery_modules"]),float(row["battery_power_dc_kw"]),float(row["inverter_kva"]),float(row["transformer_kva"]),float(row["loading_pu"]),.98,"zero",float(row["equipment_annual_usd"]),float(row["historical_cost_usd"]))
    check(np.allclose(old.pv_dc_available_kw,hw.panels*model.PANEL_KW*pv,atol=1e-5,rtol=0),"PV source parity")
    check(np.allclose(old.demand_kw,demand,atol=1e-8,rtol=0),"Demand source parity")
    for i,(lo,hi) in corridors.items():check(0<=lo<=hi<=min(hw.inverter_kva,float(demand.iloc[i]))+1e-8,"Target P bound")
    config.update(option=option,reinforcement_scope=scope,parallel_multiplier=mult,reinforced_annual_sha256=TARGETS[option],target_corridors={str(i):list(v) for i,v in corridors.items()},energy_planning_pf=.98,energy_source_hashes=energy.source_hashes,workflow_sha256=sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),min_physical_soc=.20)
    d.json_new(out/"configuration.json",config)
    try:
        t,s=energy.fixed(hw,demand,pv,{idx[i]:v for i,v in corridors.items()},.20)
    except RuntimeError as e:
        if "Fixed hardware P corridor solve:" not in str(e) or "infeasible" not in str(e).lower():raise
        report=dict(status="FIXED_HARDWARE_LP_INFEASIBLE",case_year_id=case,reason=str(e),new_LP_attempts=1,new_AC_solves=0)
        d.json_new(out/"receipt.json",report)
        print("B46_RESERVE_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
        transport(out,["configuration.json","receipt.json"],"ENERGY",case)
        return
    t.index.name="timestamp_lst"
    energy.validate_annual(t,demand,hw,.20,case)
    check(abs(float(s["annual_equipment_usd"])-equip)<1e-5,"Equipment cost parity")
    dc=t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw-t.inverter_ac_kw/model.ETA_INV
    check(dc.abs().max()<1e-4 and t.battery_charge_dc_kw.max()<=hw.battery_power_dc_kw+1e-5 and (t.battery_discharge_dc_kw/model.ETA_BAT).max()<=hw.battery_power_dc_kw+1e-5,"DC/port limits")
    check(np.allclose(t.pv_dc_available_kw,old.pv_dc_available_kw,atol=1e-5,rtol=0),"New PV parity")
    for i,(lo,hi) in corridors.items():check(lo-1e-6<=float(t.inverter_ac_kw.iloc[i])<=hi+1e-6,"Target delivered")
    path=out/"redispatched_hourly.csv"
    q.write_new(path,t.to_csv(index=True,float_format="%.10f").encode())
    stored=pd.read_csv(path);energy.validate_annual(stored,demand,hw,.20,case+" persisted")
    floor=energy.fixed_module.physical_soc_floor_usable_kwh(hw.battery_modules,.20)
    def energy_metrics(x):
        return dict(import_kwh=float(x.grid_import_kw.sum()),curtailed_dc_kwh=float(x.curtailed_pv_dc_kw.sum()),charge_dc_kwh=float(x.battery_charge_dc_kw.sum()),discharge_dc_kwh=float(x.battery_discharge_dc_kw.sum()),min_soc_usable_kwh=float(x.battery_soc_usable_kwh.min()),max_soc_usable_kwh=float(x.battery_soc_usable_kwh.max()),target_p_kw=[float(x.inverter_ac_kw.iloc[i]) for i in HOURS],target_soc_before_kwh=[float(x.battery_soc_usable_kwh.iloc[i-1]) for i in HOURS],target_soc_after_kwh=[float(x.battery_soc_usable_kwh.iloc[i]) for i in HOURS],equivalent_full_cycles=float(x.battery_discharge_dc_kw.sum()/model.ETA_BAT/(4.096*hw.battery_modules)))
    er=dict(status="FIXED_HARDWARE_LP_OPTIMAL",case_year_id=case,new_LP_attempts=1,original=energy_metrics(old),redispatched=energy_metrics(stored),changed_p_hours=int((np.abs(stored.inverter_ac_kw-old.inverter_ac_kw)>1e-8).sum()),soc_floor_usable_kwh=floor,physical_soc_min=float((stored.battery_soc_usable_kwh.min()+hw.battery_modules*(5.12-4.325))/(hw.battery_modules*5.12)),trajectory_sha256=sha(path.read_bytes()),config_sha256=q.identity(config),target_corridors=config["target_corridors"],probe_count=probe_count)
    d.json_new(out/"energy_receipt.json",er)
    print("B46_RESERVE_ENERGY "+json.dumps(er,allow_nan=False),flush=True)
    transport(out,["configuration.json","redispatched_hourly.csv","energy_receipt.json","p_probes.csv","branch_inventory.csv"],"ENERGY",case)
    # Regress original P at all signed sampled hours plus original failure; flat-start core.
    parity_count=0
    for j in sorted(set(signed.index)|set(HOURS)):
        a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[j],r.pf,float(old.inverter_ac_kw.iloc[j]),0.,exact_cohort=True),ac.B42,0.)
        d.compare_baseline(a,oldac.iloc[j]);parity_count+=1
    cp=out/"checkpoints";cp.mkdir();frames=[];solves=0
    for start in range(0,8760,168):
        ids=list(range(start,min(start+168,8760)))
        def produce():
            nonlocal solves
            ans=[]
            for j in ids:
                v=stored.iloc[j];p=float(v.inverter_ac_kw)
                check(p>=-1e-8 and p<=min(float(r.inverter_kva),float(v.demand_kw))+1e-6,"Annual P bounds")
                # Tiny signed numerical negatives are outside the physical AC input domain.
                p=max(0.,p)
                a=ac.legacy_b(ac.solve_point(net,meta,profiles.iloc[j],r.pf,p,0.,exact_cohort=True),ac.B42,0.)
                solves+=1
                ans.append(dict(hour_index=j,timestamp=v.timestamp_lst,gross_kw=float(v.demand_kw),inverter_p_kw=p,pv_dc_available_kw=float(v.pv_dc_available_kw),battery_soc_usable_kwh=float(v.battery_soc_usable_kwh),**a))
            return ans
        frame,reused=q.checkpoint(cp/f"block_{start:05d}.csv",ids,config,produce)
        check(not reused,"Fresh annual validation")
        frames.append(frame)
        print(f"B46_RESERVE_PROGRESS {case} {ids[-1]+1}/8760",flush=True)
    frame=pd.concat(frames,ignore_index=True);check(solves==8760 and frame.hour_index.tolist()==list(range(8760)),"Full year AC")
    q.write_new(out/"annual_hourly.csv",frame.to_csv(index=False).encode())
    summary=q.summary(frame,stored,equip,tariff)
    original_summary=pd.Series(reinforced["summary"])
    report=dict(status="B46_REDISPATCH_ANNUAL_COMPLETE",case_year_id=cid,option=option,probe_AC_solves=probe_count+2,new_LP_attempts=1,new_AC_solves=solves,original_parity_AC_solves=parity_count,target_hour_pass=[bool(frame.iloc[i].all_lv_pass) for i in HOURS],original_failed_hours=int(original_summary.failed_hours),original_ac_import_kwh=float(original_summary.ac_import_kwh),original_ac_loss_kwh=float(original_summary.ac_loss_kwh),original_cost_proxy_usd=float(original_summary.ac_import_plus_der_equipment_usd),energy=er,summary=summary,output_sha256={n:sha((out/n).read_bytes()) for n in ("configuration.json","annual_hourly.csv","energy_receipt.json","redispatched_hourly.csv","p_probes.csv","branch_inventory.csv")},interpretation="Fixed original hardware, offline perfect-foresight chronological PyPSA, independent full-year Q0 AC; not loss-integrated dispatch, field approval or causal controller.")
    d.json_new(out/"receipt.json",report)
    print("B46_RESERVE_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    transport(out,["configuration.json","annual_hourly.csv","receipt.json"],"AC",case)

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--archive",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--case",choices=sorted(TARGETS),required=True);x=a.parse_args();run(x.b1.resolve(),x.archive.resolve(),x.out.resolve(),x.case)
