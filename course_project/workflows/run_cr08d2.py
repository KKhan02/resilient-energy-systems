"""CR08D2 site-specific protected reserve sizing, fresh annual AC and all-start energy."""
from pathlib import Path
import math,json,os,sys,subprocess,zipfile
import numpy as np
import pandas as pd
import publish_cr08d2 as pub
from run_cr08c2a import pin,metrics,METHODS,SOURCES
from run_cr06b import calculate
from outage_cr06 import outage,selftest as outage_fixture
from dataclasses import dataclass
import io
from causal_cr05 import Hardware,step,ETA_INV,ETA_BAT
from pilot_cr05c2b import night_choice,selftest
ROOT=pub.ROOT; COURSE=ROOT/"course_project"; SNAP=COURSE/"source_snapshot/v1"
PLAN_SHA="d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98"
CLOCK=pd.date_range("2025-01-01",periods=8760,freq="h")
ETA=ETA_INV*ETA_BAT
BATCH=pub.BATCH
CAP=300000
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def check(a,b,tol,msg):
    req(np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and np.max(np.abs(np.asarray(a)-np.asarray(b)))<=tol,msg)
@dataclass(frozen=True)
class ProtectedHardware:
    original: Hardware
    expanded: Hardware
    port_mode: str
    @property
    def modules(self):return self.expanded.modules
    @property
    def kva(self):return self.expanded.kva
    @property
    def panels(self):return self.expanded.panels
    @property
    def port(self):return self.original.port if self.port_mode=="FIXED_PORT" else self.expanded.port
    @property
    def floor(self):return self.expanded.floor
    @property
    def maximum(self):return self.expanded.maximum
    @property
    def protected(self):return self.original.reserve(.6)-self.original.floor
    @property
    def emergency_floor(self):return self.floor+self.protected
    def reserve(self,r):
        if r==.2:return self.floor  # Existing scalar outage helper requests the physical floor.
        req(r==.6,"Only frozen reserve rule")
        # Preserve original normal-to-release and release-to-emergency energy budgets.
        return self.emergency_floor+self.protected

class NightView:
    def __init__(self,hw):self.hw=hw
    def __getattr__(self,key):return getattr(self.hw,key)
    @property
    def floor(self):return self.hw.emergency_floor

def protected_fixture():
    h=ProtectedHardware(Hardware(1,3),Hardware(2,3),"FIXED_PORT")
    req(abs(h.protected-2.048)<1e-9 and abs(h.emergency_floor-2.506)<1e-9 and abs(h.reserve(.6)-4.554)<1e-9 and h.port==2.24,"Budget arithmetic")
    q=lambda p:dict(ok=p>=.5)
    x=night_choice(2.,h.emergency_floor,NightView(h),60,"RELEASE",q)
    req(x[0]==0.,"Emergency floor enforced")
    x=night_choice(2.,h.reserve(.6),NightView(h),60,"RELEASE",q)
    req(.5<=x[0]<.51 and h.reserve(.6)-x[0]/ETA>=h.emergency_floor,"Release above protected floor")
    x=step(2.,0.,h.floor,h,.6,grid=True,export=False)
    req(x["soc_end_kwh"]==h.floor and x["grid_import_kw"]==2.,"No invented recharge below reserve")
    x=step(0.,2.,h.floor,h,.6,grid=True,export=False)
    req(x["soc_end_kwh"]>h.floor and x["battery_charge_dc_kw"]==2.,"PV recovery")
    x=step(1.,0.,h.emergency_floor,h,.2,grid=False,export=False)
    req(x["unserved_kw"]<1e-8 and x["soc_end_kwh"]<h.emergency_floor,"Outage releases emergency reserve")
    return dict(status="PASS",checks=6,original_night_fixture=selftest(),outage_fixture=outage_fixture())

def main():
    pipeline=pub.gate();prefix="course_project/results/cr08d2_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr08d2_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    path=COURSE/"config/CR08A_PLAN.json";raw=subprocess.check_output(["git","show","HEAD:course_project/config/CR08A_PLAN.json"],cwd=ROOT)
    req(pub.sha(raw)==PLAN_SHA and path.read_bytes().replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n"),"Frozen plan identity")
    plan=json.loads(raw);req(len(plan["source_sha256"])==51,"Source count")
    for p,digest in plan["source_sha256"].items():
        raw=subprocess.check_output(["git","show","HEAD:"+p],cwd=ROOT);req(pub.sha(raw)==digest,"Git source "+p)
        local=(ROOT/p).read_bytes()
        req(local==raw or (p.startswith(("course_project/config/","course_project/workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Checkout source "+p)
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module identity")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=json.loads((vdir/"outputs/run_01/input_manifest_v6_2.json").read_bytes());req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"Input mapping/clock")
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22;req(pv.index.equals(CLOCK),"PV clock")
    read,_,_,Territory=v.repo_modules(SNAP);houses,trafos,_=read()
    from run_epm_validation import build_net
    import pandapower as pp
    from pandapower.auxiliary import LoadflowNotConverged
    req(BATCH["cohort"] in ("A1_106039","A1_94022","A0_106039","A0_94022"),"Allowed cohort")
    sel=next(x for x in plan["cases"] if x["cohort"]==BATCH["cohort"] and x["geometry"]=="mapped")
    c=sel["cohort"];assignment=sel["assignment"];tid=sel["territory"]
    ids=sel["house_ids"];req(ids==hist["groups"][assignment][tid] and len(ids)==sel["house_count"],"Membership")
    trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
    d=trace.sum(axis=1).to_numpy(float);req(abs(d.sum()-sel["annual_demand_kwh"])<.1,"Annual demand")
    hw0=Hardware(sel["modules"],sel["kva"]);av=(pv*hw0.panels*.435).to_numpy(float)
    req(hw0.kva==5 and hw0.modules in (1,2,3) and sel["selected_reserve_pct"]==60 and sel["selected_mode"]=="RELEASE" and sel["selected_controller"]=="CURRENT_STATE_NIGHT_SUPPORT","Pilot configuration")
    for p,digest in METHODS.items():pin("course_project/workflows/"+p,digest)
    pin("course_project/workflows/pilot_cr05c2b.py","b4c43e24b18d0dac2cc0d9efb74a8f77d12b89ae19e94d0603754a98e10b5dfa")
    fx=protected_fixture()
    folder=BATCH["baseline_folder"];req(folder in SOURCES,"Baseline source")
    baseline=COURSE/"results"/folder
    bm=json.loads(pin("course_project/results/"+folder+"/publication_manifest.json",SOURCES[folder]))
    for path,info in bm["files"].items():
        raw=(ROOT/path).read_bytes();req(len(raw)==info["bytes"] and pub.sha(raw)==info["sha256"],"Baseline member "+path)
    bs=pd.read_csv(baseline/"summary.csv")
    ep=COURSE/"results/cr08c2a_pipeline_3180845929"
    em=json.loads(pin("course_project/results/cr08c2a_pipeline_3180845929/publication_manifest.json","0dde0fd1bac13a7a3ebfcc3ba5bae8c5a0b0eeede8db57cfa992cacc6c1d236d"))
    espath="course_project/results/cr08c2a_pipeline_3180845929/summary.csv"
    es=pd.read_csv(io.BytesIO(pin(espath,em["files"][espath]["sha256"])))
    # Re-authenticate pilot publication before extending the method.
    pm=json.loads(pin("course_project/results/cr08d1_pipeline_3181146818/publication_manifest.json",BATCH["pilot_manifest_sha256"]))
    for path,info in pm["files"].items():
        raw=(ROOT/path).read_bytes();req(len(raw)==info["bytes"] and pub.sha(raw)==info["sha256"],"Pilot member "+path)
    pr=json.loads((COURSE/"results/cr08d1_pipeline_3181146818/receipt.json").read_bytes())
    req(pr["final_hourly_rows"]==70080 and pr["energy_events"]==69896,"Pilot scope")
    # Unique physical port modes only: if already device limited, do not duplicate identical cases.
    sizes=sorted({hw0.modules+1,hw0.modules+math.ceil(hw0.modules/2)})
    designs=[(m,mode) for m in sizes for mode in (("FIXED_PORT","EXPANDED_PORT") if Hardware(m,hw0.kva).port>hw0.port+1e-10 else ("FIXED_PORT",))]
    expected=4*len(designs);req(expected==BATCH["expected_trajectories"],"Batch coverage")
    summaries=[];fixtures=[];counts={"final":0,"dispatch":0,"fixture":0,"dispatch_cache_hits":0};names=["fixture.json","summary.csv"]
    for cond in plan["conditions"]:
        label=cond["name"];pf=float(cond["pf"]);length=float(cond["route_factor"])
        terr=v.new_territory(SNAP,assignment,tid,ids,length)
        net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==hw0.kva,"Network identity")
        lv_ids=list(meta["buses"].values());hh_ids=[meta["buses"]["HOUSE_"+i] for i in ids]
        all_ids=list(net.bus.index[net.bus.in_service.astype(bool)])
        req(set(lv_ids).issubset(all_ids) and len(all_ids)==len(lv_ids)+1,"Bus inventory")
        def solve(i,power,kind):
            req(kind in ("final","dispatch","fixture"),"Solve kind")
            req(sum(counts[k] for k in ("final","dispatch","fixture"))<CAP,"Direct AC budget")
            counts[kind]+=1
            req(math.isfinite(power) and -1e-8<=power<=hw0.kva+1e-8,"Inverter P bound")
            v.inject_individual_loads(net,meta,trace.iloc[i],pf,3.)
            net.sgen.at[meta["inv"],"p_mw"]=power*3/1000
            net.sgen.at[meta["inv"],"q_mvar"]=0.
            try:
                pp.runpp(net,algorithm="bfsw",init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8)
            except LoadflowNotConverged:
                return dict(status="AC_FAILURE",ok=False,all_bus_ok=False,thermal_ok=False,**{k:None for k in ("household_min_pu","household_max_pu","lv_min_pu","lv_max_pu","all_bus_min_pu","all_bus_max_pu","pcc_p_kw","pcc_q_kvar","pcc_import_kw","pcc_export_kw","loss_kw","q_loss_kvar","trafo_pct","line_pct","p_balance_residual_kw","q_balance_residual_kvar","inverter_q_kvar")})
            req(bool(net.converged),"Convergence flag")
            hv=net.res_bus.loc[hh_ids,"vm_pu"].to_numpy(float)
            lv=net.res_bus.loc[lv_ids,"vm_pu"].to_numpy(float)
            vv=net.res_bus.loc[all_ids,"vm_pu"].to_numpy(float)
            req(np.isfinite(vv).all(),"All energized voltages finite")
            P=float(net.res_ext_grid.p_mw.sum())*1000/3
            Q=float(net.res_ext_grid.q_mvar.sum())*1000/3
            pl=float(net.res_line.loc[meta["line_ids"],"pl_mw"].sum()+net.res_trafo.at[meta["trafo"],"pl_mw"])*1000/3
            ql=float(net.res_line.loc[meta["line_ids"],"ql_mvar"].sum()+net.res_trafo.at[meta["trafo"],"ql_mvar"])*1000/3
            tp=float(net.res_trafo.at[meta["trafo"],"loading_percent"])
            line=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max())
            pr=P-d[i]+power-pl;qr=Q-d[i]*math.tan(math.acos(pf))-ql
            req(all(map(math.isfinite,(P,Q,pl,ql,tp,line,pr,qr))) and pl>=-1e-8 and abs(pr)<.002 and abs(qr)<.002,"AC P/Q balance")
            voltage_ok=bool(vv.min()>=.95-1e-6 and vv.max()<=1.05+1e-6)
            thermal_ok=tp<=100+1e-4 and line<=100+1e-4
            # Same decision band as existing night controller (all LV; HV fixed 1 pu).
            ok=bool(lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6 and thermal_ok)
            return dict(status="CONVERGED",ok=ok,all_bus_ok=voltage_ok,thermal_ok=bool(thermal_ok),
                household_min_pu=float(hv.min()),household_max_pu=float(hv.max()),
                lv_min_pu=float(lv.min()),lv_max_pu=float(lv.max()),all_bus_min_pu=float(vv.min()),all_bus_max_pu=float(vv.max()),
                pcc_p_kw=P,pcc_q_kvar=Q,pcc_import_kw=max(P,0.),pcc_export_kw=max(-P,0.),
                loss_kw=pl,q_loss_kvar=ql,trafo_pct=tp,line_pct=line,p_balance_residual_kw=pr,q_balance_residual_kvar=qr,inverter_q_kvar=0.)
        # Independent direct solver compared to previously qualified implementation at new current-state points.
        for i in sorted(set([0,int(np.argmax(d)),int(np.argmax(av))])):
            power=min(float(hw0.kva),float(d[i]),float(av[i]*ETA_INV))
            old=v.solve_ac_hour(net,meta,terr,CLOCK[i],trace.iloc[i],pf,power,hw0.kva,av[i],0.,9,"pvbess",pp)
            req(old["status"]=="CONVERGED","Legacy fixture convergence")
            new=solve(i,power,"fixture");req(new["status"]=="CONVERGED","Direct fixture convergence")
            for a,b,tol in (("min_v_pu","household_min_pu",1e-8),("max_v_pu","household_max_pu",1e-8),("max_trafo_pct","trafo_pct",1e-5),("max_line_pct","line_pct",1e-5),("loss_kw","loss_kw",1e-6)):
                check([float(old[a])],[new[b]],tol,"Fixture parity "+a)
            fixtures.append(dict(condition=label,hour_index=i,p_kw=power,status="PASS"))
        cache={}
        def query(i,power):
            # Fresh-run cache used solely for warmup/controller queries; never final AC.
            power=float(power);entries=cache.setdefault(i,[])
            for q,w in entries:
                if abs(q-power)<=1e-10:
                    counts["dispatch_cache_hits"]+=1;return w
            w=solve(i,power,"dispatch");entries.append((power,w));return w
        members={}
        for m,port_mode in designs:
          for policy in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
            name="M"+str(m)+"_"+port_mode+"_"+policy;is_bess=True;is_grid=False
            hw=ProtectedHardware(hw0,Hardware(m,hw0.kva),port_mode)
            req(hw.reserve(.6)<=hw.maximum+1e-9,"Reserve capacity")
            gseries=av;export=policy=="SURPLUS_EXPORT";reserve=.6
            # Empty-start cyclic convergence is primary. A separate full-start run detects history dependence.
            def periodic_from(initial):
                for it in range(1,31):
                    s=initial;rows=[]
                    for i,(demand,g) in enumerate(zip(d,gseries)):
                        demand=float(demand);g=float(g)
                        if g<=1e-9:
                            power,w,reason=night_choice(demand,s,NightView(hw),60,"RELEASE",lambda p:query(i,p))
                            use=power/ETA
                            e=dict(demand_kw=demand,pv_dc_available_kw=g,soc_start_kwh=s,soc_end_kwh=max(hw.floor,s-use),direct_pv_ac_kw=0.,battery_charge_dc_kw=0.,battery_store_withdrawal_kw=use,battery_discharge_dc_kw=use*ETA_BAT,local_supply_kw=power,inverter_ac_kw=power,grid_import_kw=demand-power,grid_export_kw=0.,curtailed_pv_dc_kw=g,unserved_kw=0.)
                        else:
                            e=step(demand,g,s,hw,reserve,export=export,grid=True);reason="PV_FIRST"
                        e.update(hour_index=i,timestamp_lst=str(CLOCK[i]),decision=reason)
                        s=e["soc_end_kwh"];rows.append(e)
                    if abs(s-initial)<=1e-9:return pd.DataFrame(rows),it
                    initial=s
                raise RuntimeError("Cyclic SOC closure")
            f,it=periodic_from(hw.floor)
            upper,upper_it=periodic_from(hw.maximum)
            distinct=float(np.max(np.abs(f.soc_start_kwh-upper.soc_start_kwh)))
            check(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),1e-8,"SOC cyclic")
            check(f.soc_end_kwh-f.soc_start_kwh,f.battery_charge_dc_kw*ETA_BAT-f.battery_store_withdrawal_kw,1e-8,"SOC conservation")
            check(f.battery_discharge_dc_kw,f.battery_store_withdrawal_kw*ETA_BAT,1e-8,"Battery discharge")
            check(f.pv_dc_available_kw+f.battery_discharge_dc_kw-f.battery_charge_dc_kw-f.curtailed_pv_dc_kw,f.inverter_ac_kw/ETA_INV,1e-8,"DC balance")
            check(f.inverter_ac_kw+f.grid_import_kw-f.grid_export_kw,f.demand_kw,1e-8,"Local AC balance")
            req(f.soc_end_kwh.between(hw.floor-1e-8,hw.maximum+1e-8).all() and f.inverter_ac_kw.between(-1e-8,hw.kva+1e-8).all(),"Hardware limits")
            req(f.battery_charge_dc_kw.between(-1e-8,hw.port+1e-8).all() and f.battery_store_withdrawal_kw.between(-1e-8,hw.port+1e-8).all(),"Battery port")
            req(not ((f.battery_charge_dc_kw>1e-8)&(f.battery_store_withdrawal_kw>1e-8)).any() and not ((f.grid_export_kw>1e-8)&(f.battery_discharge_dc_kw>1e-8)).any(),"Exclusive flow")
            req(np.max(f.battery_charge_dc_kw-np.maximum(f.pv_dc_available_kw-f.direct_pv_ac_kw/ETA_INV,0))<=1e-8 and f.unserved_kw.max()==0,"No grid charging and no hidden ENS")
            if not export:req(f.grid_export_kw.max()<=1e-8,"Zero export proxy")
            req((f.soc_end_kwh>=np.minimum(f.soc_start_kwh,hw.emergency_floor)-1e-8).all(),"Protected floor: no withdrawal below target")
            f["physical_soc_pct"]=100*(f.soc_end_kwh+hw.modules*(5.12-4.325))/(hw.modules*5.12)
            f["protected_deficit_kwh"]=np.maximum(0,hw.emergency_floor-f.soc_start_kwh)
            f["protected_target_kwh"]=hw.protected
            f["protected_floor_store_kwh"]=hw.emergency_floor
            f["normal_floor_store_kwh"]=hw.reserve(.6)
            f["port_limit_kw"]=hw.port
            # All-start conditional energy replay, actual empty-start cyclic SOC, same port as connected case.
            e=calculate(d,av,f.soc_start_kwh.to_numpy(float),hw)
            req(len(e)==8737,"Event coverage")
            checks=0
            for k in sorted({0,1,8736,int(e.gfm_ens_kwh.idxmin()),int(e.gfm_ens_kwh.idxmax()),int(np.argmin(f.soc_start_kwh[:8737])),*range(0,8737,997)}):
                scalar=outage(CLOCK[k:k+24],d[k:k+24],av[k:k+24],float(f.soc_start_kwh.iloc[k]),hw,"GFM")
                lost=np.array([a["unserved_kw"] for a in scalar]);fail=np.flatnonzero(lost>1e-8)
                req(abs(lost.sum()-e.iloc[k].gfm_ens_kwh)<1e-7 and abs(scalar[-1]["soc_end_kwh"]-e.iloc[k].gfm_end_soc_store_kwh)<1e-7 and int(e.iloc[k].gfm_continuous_full_hours)==(int(fail[0]) if len(fail) else 24),"Scalar/vector parity")
                checks+=1
            e.insert(1,"start_timestamp_lst",CLOCK[:8737].astype(str))
            event_bytes=e.to_csv(index=False).encode()
            members[name+"_events.csv"]=event_bytes
            baseline_variant="BESS_EXPORT" if export else "BESS_ZERO"
            br=bs[(bs.cohort==c)&(bs.geometry=="mapped")&(bs.condition==label)&(bs.variant==baseline_variant)].iloc[0]
            er=es[(es.cohort==c)&(es.condition==label)&(es.variant==baseline_variant)].iloc[0]
            with zipfile.ZipFile(baseline/(c+"_mapped_"+label+".zip")) as zz:
                cm=json.loads(zz.read("case_manifest.json"));bb=zz.read(baseline_variant+".csv")
                req(pub.sha(bb)==cm["member_sha256"][baseline_variant+".csv"]==er.source_member_sha256,"Baseline annual identity")
                bf=pd.read_csv(io.BytesIO(bb))
            check(bf.demand_kw,d,1e-8,"Baseline demand");check(bf.pv_dc_available_kw,av,1e-8,"Baseline PV")
            # Every final clock receives a fresh solve; no cache or historical classification.
            ac=[]
            for i,power in enumerate(f.inverter_ac_kw.to_numpy(float)):
                ac.append(solve(i,float(power),"final"))
                if counts["final"]%5000==0:print("CR08D2_FRESH_FINAL_AC",counts["final"],flush=True)
            z=pd.concat([f,pd.DataFrame(ac)],axis=1);good=z.status.eq("CONVERGED")
            # Populate failure flags without silently treating unavailable metrics as zero.
            ok=good & z.ok.eq(True) & z.all_bus_ok.eq(True) & z.thermal_ok.eq(True)
            expfail=good & z.pcc_export_kw.gt(1e-6) if not export else pd.Series(False,index=z.index)
            ok=ok & ~expfail
            z["actual_export_violation"]=expfail;z["hard_feasible"]=ok
            req(len(z)==8760 and z.hour_index.is_unique and np.array_equal(z.hour_index,np.arange(8760)),"Final annual clock")
            sums={k:float(z.loc[good,k].sum()) if good.any() else None for k in ("pcc_import_kw","pcc_export_kw","loss_kw","q_loss_kvar")}
            row=dict(cohort=sel["cohort"],geometry=sel["geometry"],condition=label,variant=name,policy=policy,modules=hw.modules,kva=hw0.kva,panels=0 if is_grid else hw.panels,reserve_pct=sel["selected_reserve_pct"] if is_bess else 20,mode="PROTECTED_RELEASE",hours=8760,converged=int(good.sum()),failed=int((~ok).sum()),actual_export_violations=int(expfail.sum()),cyclic_iterations=it,demand_kwh=float(d.sum()),pv_dc_kwh=float(gseries.sum()),scalar_import_kwh=float(f.grid_import_kw.sum()),scalar_export_kwh=float(f.grid_export_kw.sum()),curtailed_pv_dc_kwh=float(f.curtailed_pv_dc_kw.sum()),battery_store_withdrawal_kwh=float(f.battery_store_withdrawal_kw.sum()),pcc_import_kwh=sums["pcc_import_kw"],pcc_export_kwh=sums["pcc_export_kw"],loss_kwh=sums["loss_kw"],q_loss_kvarh=sums["q_loss_kvar"],household_min_pu=float(z.loc[good,"household_min_pu"].min()) if good.any() else None,lv_min_pu=float(z.loc[good,"lv_min_pu"].min()) if good.any() else None,all_bus_min_pu=float(z.loc[good,"all_bus_min_pu"].min()) if good.any() else None,all_bus_max_pu=float(z.loc[good,"all_bus_max_pu"].max()) if good.any() else None,peak_trafo_pct=float(z.loc[good,"trafo_pct"].max()) if good.any() else None,peak_line_pct=float(z.loc[good,"line_pct"].max()) if good.any() else None,annual_feasible=bool(ok.all()),pcc_totals_complete=bool(good.all()))
            row.update(port_mode=port_mode,port_kw=hw.port,protected_energy_kwh=hw.protected,protected_floor_store_kwh=hw.emergency_floor,normal_floor_store_kwh=hw.reserve(.6),protected_deficit_hours=int((f.protected_deficit_kwh>1e-8).sum()),maximum_protected_deficit_kwh=float(f.protected_deficit_kwh.max()),protected_deficit_kwh_hours=float(f.protected_deficit_kwh.sum()),minimum_pre_hour_usable_energy_kwh=float(f.soc_start_kwh.min()-hw.floor),mean_pre_hour_usable_energy_kwh=float(f.soc_start_kwh.mean()-hw.floor),full_start_cyclic_iterations=upper_it,cyclic_initialization_max_soc_difference_kwh=distinct,nominal_discharge_cycles=float(f.battery_store_withdrawal_kw.sum()/(hw.modules*5.12)),baseline_member_sha256=er.source_member_sha256,baseline_failed_hours=int(br.failed),baseline_pcc_import_kwh=float(br.pcc_import_kwh),baseline_mean_ens_kwh=float(er.gfm_mean_ens_kwh),baseline_full_24h_events=int(er.gfm_full_24h_events),scalar_parity_checks=checks,event_member_sha256=pub.sha(event_bytes),**metrics(e))
            summaries.append(row);members[name+".csv"]=z.to_csv(index=False).encode()
            print("CR08D2_VARIANT "+json.dumps(row,allow_nan=False),flush=True)
        name=c+"_"+label+".zip";names.append(name)
        with zipfile.ZipFile(out/name,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
            for n,raw in members.items():zz.writestr(n,raw)
            zz.writestr("case_manifest.json",pub.canonical(dict(cohort=sel["cohort"],geometry=sel["geometry"],condition=label,plan_sha256=PLAN_SHA,member_sha256={n:pub.sha(raw) for n,raw in members.items()})))
    req(len(summaries)==expected and counts["final"]==8760*expected,"Batch coverage")
    pd.DataFrame(summaries).to_csv(out/"summary.csv",index=False)
    (out/"fixture.json").write_bytes(pub.canonical(dict(status="PASS",controller_fixture=fx,direct_legacy_parity=fixtures)))
    rec=dict(status="CR08D2_PILOT_COMPLETE_NOT_UNIVERSAL_FEASIBILITY",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],plan_sha256=PLAN_SHA,source_pins=51,cohort=c,designs=[list(x) for x in designs],final_annual_trajectories=expected,final_hourly_rows=8760*expected,energy_events=8737*expected,scalar_parity_checks=sum(x["scalar_parity_checks"] for x in summaries),new_AC=sum(counts[k] for k in ("final","dispatch","fixture")),legacy_fixture_wrapper_calls=len(fixtures),legacy_fixture_internal_solver_calls=2*len(fixtures),new_LP=0,historical_AC_reuse=0,historical_dispatch_reuse=0,direct_AC_counts=counts,output_sha256={n:pub.sha((out/n).read_bytes()) for n in names},limitation="Conditional balanced 5 kVA proxy; bounded expanded modules, unique fixed/increased port cases, protected absolute reserve; fresh annual AC and all-start energy only. Low-start cyclic primary, full-start sensitivity. No recovery, island AC or equipment qualification yet.")
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr08d2_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR08D2_PILOT_COMPLETE",json.dumps(rec),flush=True)
if __name__=="__main__":main()
