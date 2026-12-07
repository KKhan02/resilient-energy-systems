"""Authenticate original annual AC results, then probe only the failed nighttime points.
Existing legacy corridor sampling, not an annual feasibility proof.
"""
import io,json,hashlib,zipfile,sys,math
from pathlib import Path
import pandas as pd
import numpy as np
from course_dispatch import req
def sha(x):return hashlib.sha256(x).hexdigest()
def probe_prior(folder,out,snapshot,plan,eligible,groups,mapping,profiles,v,build_net,pp):
    receipt_raw=(folder/"receipt.json").read_bytes()
    req(sha(receipt_raw)==plan["source_receipts"]["cr04b1"],"B1 receipt")
    receipt=json.loads(receipt_raw)
    manifest_raw=(folder/"publication_manifest.json").read_bytes()
    req(sha(manifest_raw)=="0c1e28a3241dbd31dfc46beca05cdccaecb7269dcd82256e1e35ceb01aea77fc","B1 publication")
    manifest=json.loads(manifest_raw)
    for name,digest in receipt["output_sha256"].items():
        raw=(folder/name).read_bytes()
        req(sha(raw)==digest,"B1 archive hash "+name)
        req(manifest["files"]["course_project/results/cr04b1_pipeline_3165724022/"+name]=={"bytes":len(raw),"sha256":digest},"B1 publication membership")
    summary=pd.read_csv(folder/"annual_ac_summary.csv")
    req(len(summary)==10 and not summary.duplicated(["case","policy"]).any(),"B1 summary scope")
    sys.path.insert(0,str(snapshot/"case1/studies/ac_aware_redispatch_v1"))
    from corridors import grid_points,choose_corridor
    results=[];samples=[];audits=[]
    for case,ss in summary.groupby("case"):
        s=next(eligible[eligible.case.eq(case)].itertuples(index=False))
        a,territory=s.cohort.split("_");ids=groups[a][territory]
        trace=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
        terr=v.new_territory(snapshot,a,territory,ids,1.);net,meta=build_net(terr,"head")
        req(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==s.inverter_limit_kva,"B1 electrical identity")
        with zipfile.ZipFile(folder/(case+"_mapped.zip")) as z:
            req(z.testzip() is None and set(z.namelist())=={"ac_hourly.csv","case_manifest.json"},"B1 ZIP")
            cm=json.loads(z.read("case_manifest.json"));raw=z.read("ac_hourly.csv")
        req(cm["case"]==case and cm["geometry"]=="mapped" and cm["source_energy_sha256"]==s.hourly_sha256 and sha(raw)==cm["ac_hourly_sha256"],"B1 inner identity")
        ac=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
        req(len(ac)==17520 and not ac.duplicated(["timestamp_lst","policy"]).any(),"B1 hours")
        with zipfile.ZipFile(Path(s.archive_root)/(s.cohort+".zip")) as z:energy=z.read(s.hourly_member)
        req(sha(energy)==s.hourly_sha256,"B1 original energy hash")
        t=pd.read_csv(io.BytesIO(energy),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        req(t.index.equals(trace.index) and np.allclose(t.demand_kw,trace.sum(axis=1),rtol=0,atol=1e-6),"B1 demand")
        failures={}
        for policy in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
            f=ac[ac.policy.eq(policy)].set_index("timestamp_lst")
            sm=ss[ss.policy.eq(policy)].iloc[0]
            req(f.index.equals(trace.index) and f.status.eq("CONVERGED").all(),"B1 clock/convergence")
            req(np.allclose(f.gross_demand_kw,t.demand_kw,rtol=0,atol=1e-6) and np.allclose(f.battery_soc_usable_kwh,t.battery_soc_usable_kwh,rtol=0,atol=1e-6),"B1 energy parity")
            expected=t.inverter_ac_kw if policy=="SURPLUS_EXPORT" else t.inverter_ac_kw-t.grid_export_kw
            req(np.allclose(f.scheduled_inverter_kw,expected,rtol=0,atol=1e-6),"B1 schedule injection")
            req(np.allclose(f.pcc_signed_kw-f.gross_demand_kw+f.scheduled_inverter_kw-f.loss_kw,f.balance_residual_kw,rtol=0,atol=1e-6) and f.balance_residual_kw.abs().max()<.002,"B1 balance")
            ok=(f.min_v_pu>=.95-1e-6)&(f.max_v_pu<=1.05+1e-6)&(f.lv_min_pu>=.95-1e-6)&(f.lv_max_pu<=1.05+1e-6)&(f.max_trafo_pct<=100+1e-4)&(f.max_line_pct<=100+1e-4)
            req((ok==f.all_lv_feasible).all(),"B1 limit classification "+case)
            bad=f[~ok];req(len(bad)==sm.infeasible_hours and (bad.pv_dc_available_kw<=1e-9).all(),"B1 night failures")
            for x,y in [(f.min_v_pu.min(),sm.min_house_v),(f.max_trafo_pct.max(),sm.peak_trafo_pct),(f.loss_kw.sum(),sm.converged_loss_kwh),(f.ac_import_kw.sum(),sm.converged_ac_import_kwh),(f.ac_export_kw.sum(),sm.converged_ac_export_kwh)]:req(abs(x-y)<1e-5,"B1 summary closure "+case)
            failures[policy]=bad
            audits.append({"case":case,"policy":policy,"hours":8760,"failed_hours":len(bad),"ac_hourly_sha256":sha(raw),"status":"PASS"})
        bad=failures["SURPLUS_EXPORT"];other=failures["MATCHED_ZERO_EXPORT"]
        req(bad.index.equals(other.index) and np.allclose(bad.scheduled_inverter_kw,other.scheduled_inverter_kw,rtol=0,atol=1e-8),"B1 matched violation timestamps/injection")
        for ts,x in bad.iterrows():
            d=float(trace.loc[ts].sum());ref=float(x.scheduled_inverter_kw)
            upper=min(d,float(s.inverter_limit_kva),.95*math.sqrt(.95)*float(s.battery_port_bound_kw))
            req(upper>0 and ref<=upper+1e-6,"Night capability "+case)
            cache={}
            def measure(p):
                p=round(float(p),10)
                if p not in cache:
                    rr=v.solve_ac_hour(net,meta,terr,ts,trace.loc[ts],.98,p,float(s.inverter_limit_kva),0.,0.,9,"pvbess",pp)
                    ok=False
                    if rr["status"]=="CONVERGED":
                        lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
                        ok=bool(rr["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6)
                    cache[p]=ok
                    samples.append({"case":case,"timestamp_lst":str(ts),"p_kw":p,"feasible":ok,"status":rr["status"],"min_v_pu":rr["min_v_pu"],"max_trafo_pct":rr["max_trafo_pct"]})
                return cache[p]
            for p in grid_points(upper,min(ref,upper),9):measure(p)
            band=choose_corridor(cache.items(),ref)
            if band is not None:
                low=band.p_min_kw;high=band.p_max_kw
                below=[p for p,ok in cache.items() if p<low and not ok]
                if below:
                    lo=max(below);hi=low
                    for _ in range(8):
                        mid=round((lo+hi)/2,10)
                        if measure(mid):hi=mid
                        else:lo=mid
                    low=hi
                req(measure(low) and measure(high),"Band endpoints")
                status="SAMPLED_BAND_AVAILABLE"
            else:low=high=None;status="NO_FEASIBLE_SAMPLED_BAND"
            req(not measure(min(ref,upper)),"Original failed point must reproduce")
            soc_before=float(t.battery_soc_usable_kwh.iloc[(t.index.get_loc(ts)-1)%8760]);floor=.229*int(s.modules)
            results.append({"case":case,"timestamp_lst":str(ts),"status":status,"original_p_kw":ref,"night_power_cap_kw":upper,"candidate_min_p_kw":low,"candidate_max_p_kw":high,"soc_before_kwh":soc_before,"physical_floor_usable_kwh":floor,"required_store_withdrawal_kwh":low/(.95*math.sqrt(.95)) if low is not None else None,"original_soc_sufficient":bool(soc_before-floor+1e-6>=low/(.95*math.sqrt(.95))) if low is not None else None,"sample_count":len(cache)})
        print("CR04B2_CORRIDORS "+case+" "+str(len(bad)),flush=True)
    req(len(audits)==10 and len(results)==135,"Prior audit scope")
    pd.DataFrame(audits).to_csv(out/"prior_ac_audit.csv",index=False)
    pd.DataFrame(results).to_csv(out/"night_corridors.csv",index=False)
    pd.DataFrame(samples).to_csv(out/"corridor_samples.csv",index=False)
    return {"prior_ac_rows_audited":87600,"failed_night_points":135,"candidate_bands":sum(x["status"]=="SAMPLED_BAND_AVAILABLE" for x in results),"corridor_new_AC":len(samples),"original_soc_shortfall_points":sum(x["original_soc_sufficient"] is False for x in results)}
