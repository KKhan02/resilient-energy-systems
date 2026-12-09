"""Readback of CR05C2C immutable extension archives. No AC/LP calculations."""
import io,zipfile,json
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,ETA_INV,ETA_BAT
from diagnose_cr05c2a import checked,req,close,CLOCK,POLICIES
from publish_cr06a import sha,ROOT
COURSE=ROOT/"course_project"
CASES=(("A1_106039","REFERENCE"),("A1_113699","REFERENCE"),("A0_94022","REFERENCE"),("A0_106039","SEVERE"),("A1_106039","SEVERE"),("A1_113699","SEVERE"),("A0_94022","SEVERE"))
MODES=((20,"HOLD"),(40,"HOLD"),(40,"RELEASE"),(60,"HOLD"),(60,"RELEASE"))
def audit_extension(out,profiles,mapping,groups,pv,plan,territories,screen):
    folder=COURSE/"results/cr05c2c_pipeline_3174510140"
    rec=checked(folder,"06bcde9b1dd3a17769f66946222ac8dbd1db41c1cdf3aea103932f94fc42540c","0de9fc5437fed8163305897588cc86c917316b18b2312f4ee4de6a1be226fd04")
    req(rec["annual_policy_rows"]==613200 and rec["independent_annual_trajectories"]==35 and rec["baseline_night_rows"]==91413,"Extension receipt")
    sums=pd.read_csv(folder/"summary.csv");req(len(sums)==70 and not sums.duplicated(["cohort","condition","reserve_pct","mode","policy"]).any(),"Extension summary")
    rows=[];queries=physical=prior=baseline_rows=0
    base=COURSE/"results/cr05b_pipeline_3171775693"
    checked(base,"2820952061d6cbb11d136619ac363b69a596f74b55e7726aa4c06af8609cfc0e","7ace39e656ce4a87dde7e9d414c78508b95612dec196ee0bbe6f7c74eae309a6")
    audit=pd.read_csv(screen/"causal_audit.csv")
    for c,label in CASES:
        a,t=c.split("_");ids=groups[a][t];item=next(x for x in plan["cases"] if x["cohort"]==c and x["geometry"]=="mapped")
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=CLOCK)
        demand=trace.sum(axis=1).to_numpy(float);hw=Hardware(int(item["modules"]),int(territories[t]["inverter_operating_kva"]))
        av=(pv*hw.panels*.435).to_numpy(float);night=av<=1e-9;req(int(night.sum())==4353,"Night clock")
        states=[(tuple(row),float(g)) for row,g in zip(trace.to_numpy(float),av)]
        with zipfile.ZipFile(folder/(c+"_"+label+".zip")) as z:
            cm=json.loads(z.read("case_manifest.json"))
            expected={"oracle.csv"}|{f"R{r}_baseline_night.csv" for r in (20,40,60)}|{f"R{r}_{mode}_{pol}_{suffix}.csv" for r,mode in MODES for pol in POLICIES for suffix in ("annual","day_sample")}
            req(z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and cm["cohort"]==c and cm["condition"]==label and set(cm["member_sha256"])==expected and set(z.namelist())==expected|{"case_manifest.json"},"Extension archive scope")
            raw={n:z.read(n) for n in expected}
            for n,b in raw.items():req(sha(b)==cm["member_sha256"][n],"Extension inner SHA "+n)
        o=pd.read_csv(io.BytesIO(raw["oracle.csv"]),parse_dates=["timestamp_lst"])
        req(o.hour_index.between(0,8759).all() and np.array_equal(CLOCK[o.hour_index.to_numpy()].to_numpy(),o.timestamp_lst.to_numpy()),"Oracle clock")
        req(o.ok.dtype==bool and o.origin.isin(["NEW_AC","SIGNED_EXACT_STATE"]).all(),"Oracle classification fields")
        ok=o.status.eq("CONVERGED")&(o.lv_min_pu>=.95-1e-6)&(o.lv_max_pu<=1.05+1e-6)&(o.max_trafo_pct<=100+1e-4)&(o.max_line_pct<=100+1e-4)
        req((ok==o.ok).all(),"Oracle LV/thermal classification")
        lookup={}
        for w in o.itertuples(index=False):
            req(0<=w.p_kw<=hw.kva+1e-8,"Oracle P")
            lookup.setdefault(states[w.hour_index],[]).append(w)
        def get(i,p):
            found=[w for w in lookup.get(states[int(i)],[]) if abs(w.p_kw-p)<=1e-10]
            req(len(found)>0,"Oracle point missing")
            req(all(w.ok==found[0].ok and w.status==found[0].status for w in found),"Oracle parity")
            return found[0]
        queries+=len(o);physical+=int(o.origin.eq("NEW_AC").sum());prior+=int(o.origin.eq("SIGNED_EXACT_STATE").sum())
        with zipfile.ZipFile(screen/(c+"_mapped.zip")) as z:
            cm0=json.loads(z.read("case_manifest.json"));b=z.read("sample_points.csv");req(sha(b)==cm0["sample_sha256"],"Historical sample hash")
        sample=pd.read_csv(io.BytesIO(b));sample=sample[sample.condition.eq(label)]
        originals={};baseline={}
        with zipfile.ZipFile(base/(c+".zip")) as z:
            cm0=json.loads(z.read("case_manifest.json"))
            for r in (20,40,60):
                for pol in POLICIES:
                    n=f"R{r}_{pol}.csv";b=z.read(n)
                    au=audit[(audit.cohort==c)&(audit.reserve_pct==r)&(audit.policy==pol)]
                    req(len(au)==1 and sha(b)==cm0["member_sha256"][n]==au.iloc[0].member_sha256,"Original causal hash")
                    e=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"])
                    req(pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK),"Original clock")
                    close(e.demand_kw,demand,"Original demand");close(e.pv_dc_available_kw,av,"Original PV")
                    originals[r,pol]=e
                f=pd.read_csv(io.BytesIO(raw[f"R{r}_baseline_night.csv"]),parse_dates=["timestamp_lst"])
                idx=np.flatnonzero(night);req(np.array_equal(f.hour_index.to_numpy(),idx),"Baseline night clock")
                req(np.array_equal(f.timestamp_lst.to_numpy(),CLOCK[idx].to_numpy()),"Baseline timestamps")
                for pol in POLICIES:close(f.p_kw,originals[r,pol].inverter_ac_kw.to_numpy()[idx],"Baseline P")
                for w in f.itertuples(index=False):
                    q=get(w.hour_index,w.p_kw);req(w.ok==q.ok and w.status==q.status,"Baseline oracle")
                baseline[r]=set(f.loc[~f.ok,"hour_index"].astype(int));baseline_rows+=len(f)
        for r,mode in MODES:
            previous=None
            for pol in POLICIES:
                tag=f"R{r}_{mode}_{pol}";f=pd.read_csv(io.BytesIO(raw[tag+"_annual.csv"]),parse_dates=["timestamp_lst"])
                ds=pd.read_csv(io.BytesIO(raw[tag+"_day_sample.csv"]),parse_dates=["timestamp_lst"])
                s=sums[(sums.cohort==c)&(sums.condition==label)&(sums.reserve_pct==r)&(sums["mode"]==mode)&(sums.policy==pol)]
                req(len(s)==1 and len(f)==8760 and pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK),"Extension clock")
                s=s.iloc[0];req(np.array_equal(f.night.to_numpy(),night),"Extension night identity")
                close(f.demand_kw,demand,"Demand");close(f.pv_dc_available_kw,av,"PV")
                close(f.soc_start_kwh,np.roll(f.soc_end_kwh.to_numpy(),1),"Cyclic continuity")
                close(f.soc_end_kwh-f.soc_start_kwh,f.battery_charge_dc_kw*ETA_BAT-f.battery_store_withdrawal_kw,"SOC conservation")
                close(f.battery_discharge_dc_kw,f.battery_store_withdrawal_kw*ETA_BAT,"Discharge efficiency")
                close(f.local_supply_kw,f.direct_pv_ac_kw+f.battery_discharge_dc_kw*ETA_INV,"Local supply")
                close(f.grid_import_kw+f.local_supply_kw,f.demand_kw,"Load")
                close(f.inverter_ac_kw,f.local_supply_kw+f.grid_export_kw,"Inverter")
                close(f.pv_dc_available_kw,f.direct_pv_ac_kw/ETA_INV+f.battery_charge_dc_kw+f.grid_export_kw/ETA_INV+f.curtailed_pv_dc_kw,"PV conservation")
                for col in ("direct_pv_ac_kw","battery_charge_dc_kw","battery_store_withdrawal_kw","battery_discharge_dc_kw","local_supply_kw","grid_import_kw","grid_export_kw","curtailed_pv_dc_kw","unserved_kw"):
                    req(np.isfinite(f[col]).all() and (f[col]>=-1e-8).all(),"Nonnegative finite "+col)
                floor=hw.reserve(r/100) if mode=="HOLD" else hw.floor
                req(f.soc_end_kwh.between(floor-1e-8,hw.maximum+1e-8).all() and f.inverter_ac_kw.between(-1e-8,hw.kva+1e-8).all(),"SOC/P limits")
                req(f.battery_charge_dc_kw.between(-1e-8,hw.port+1e-8).all() and f.battery_store_withdrawal_kw.between(-1e-8,hw.port+1e-8).all(),"Port")
                req(not ((f.battery_charge_dc_kw>1e-8)&(f.battery_store_withdrawal_kw>1e-8)).any() and not ((f.grid_import_kw>1e-8)&(f.grid_export_kw>1e-8)).any(),"Flow exclusivity")
                close(f.unserved_kw,np.zeros(8760),"No ENS in grid mode")
                fails=set()
                for i in np.flatnonzero(night):
                    w=get(i,float(f.inverter_ac_kw.iloc[i]));p=f.night_ac_pass.iloc[i]
                    req(str(p) in ("True","False") and (str(p)=="True")==bool(w.ok) and f.night_ac_status.iloc[i]==w.status,"Night evidence")
                    if not w.ok:fails.add(int(i))
                req(not ds.hour_index.duplicated().any() and ds.hour_index.between(0,8759).all() and not night[ds.hour_index.to_numpy()].any(),"Day sample clock")
                req(np.array_equal(CLOCK[ds.hour_index.to_numpy()].to_numpy(),ds.timestamp_lst.to_numpy()),"Day sample timestamps")
                for w in ds.itertuples(index=False):
                    q=get(w.hour_index,float(f.inverter_ac_kw.iloc[w.hour_index]));req(w.ok==q.ok and w.status==q.status,"Day evidence")
                old=set(sample.loc[(sample.reserve_pct==r)&(sample.policy==pol)&(~sample.all_lv_feasible),"hour_index"].astype(int))
                counts={"baseline_night_failed":len(baseline[r]),"baseline_night_resolved":len(baseline[r]-fails),"new_vs_baseline_night_failed":len(fails-baseline[r]),"hours":len(f),"night_hours":int(night.sum()),"night_failed":len(fails),"historical_sample_failed":len(old),"historical_sample_remaining":len(old&fails),"historical_sample_resolved":len(old-fails),"night_fail_outside_historical_failed_sample":len(fails-old),"day_sample_hours":len(ds),"day_sample_failed":int((~ds.ok).sum()),"below_normal_reserve_hours":int((f.soc_end_kwh<hw.reserve(r/100)-1e-8).sum()),"support_hours":int(f.decision.str.startswith("SUPPORT_").sum()),"support_below_reserve_hours":int(f.decision.eq("SUPPORT_BELOW_RESERVE").sum())}
                for k,v in counts.items():req(int(s[k])==v,"Extension summary "+k)
                values={"original_import_kwh":originals[r,pol].grid_import_kw.sum(),"annual_import_kwh":f.grid_import_kw.sum(),"annual_export_kwh":f.grid_export_kw.sum(),"annual_curtailment_kwh":f.curtailed_pv_dc_kw.sum(),"store_withdrawal_kwh":f.battery_store_withdrawal_kw.sum(),"self_sufficiency_pct":100*(1-f.grid_import_kw.sum()/f.demand_kw.sum()),"min_store_kwh":f.soc_end_kwh.min()}
                for k,v in values.items():req(abs(float(s[k])-float(v))<1e-6,"Extension summary "+k)
                if previous is not None:
                    for col in ("soc_start_kwh","soc_end_kwh","grid_import_kw","battery_store_withdrawal_kw","local_supply_kw"):close(f[col],previous[col],"Matched "+col)
                    close(f.grid_export_kw,np.zeros(8760),"Matched zero export")
                else:previous=f
                rows.append(dict(cohort=c,condition=label,reserve_pct=r,mode=mode,policy=pol,annual_rows=8760,night_rows=int(night.sum()),day_sample_rows=len(ds),night_failed=len(fails),member_sha256=sha(raw[tag+"_annual.csv"]),status="PASS"))
    req(len(rows)==70 and baseline_rows==91413 and queries==rec["new_AC"]+rec["prior_AC_reuse"] and physical==rec["new_AC"] and prior==rec["prior_AC_reuse"],"Extension total scope")
    pd.DataFrame(rows).to_csv(out/"extension_readback.csv",index=False)
    print("CR05C2C_INNER_READBACK_PASS 613200 rows; "+str(queries)+" oracle records",flush=True)

    return dict(annual_rows=70*8760,baseline_night_rows=baseline_rows,oracle_rows=queries,new_AC=0,new_LP=0)
