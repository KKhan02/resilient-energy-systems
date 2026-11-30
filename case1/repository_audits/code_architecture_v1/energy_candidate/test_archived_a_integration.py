"""Integrated archived Study A fixed-hardware replay gate. No new LP/annual AC."""
import argparse,hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import pandapower as pp

REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ac_candidate"))
from case1.core.energy_interface import EnergyModel
from case1.workflows.integrated_replay import replay
from verify_archived_a import (S,A,BASE,PV,legacy,portfolio,build_net,guard,digest,compare,capture,check)

# Only existing fixed-hardware LP schedules with explicit manufacturer SOC floor.
# The separate four-house investment MILP was already tested for AC adapter parity;
# do not claim its annual trajectory satisfies a fixed-hardware validator.
CASES=(
 "A0_106039_min_cost_ref_mapped_optimized_pf098_length10_annual8760",
 "A1_94022_ss90_ref_mapped_optimized_pf095_length16_annual8760",
 "A1_85398_ss90_ref_mapped_optimized_pf100_length13_annual8760",
)
def run(out):
    check(not out.exists(),"Output exists")
    out.mkdir(parents=True)
    energy=EnergyModel(REPO);energy.a.repo_modules(REPO)
    mp=BASE/"input_manifest_v6_2.json";manifest=json.loads(mp.read_text(encoding="utf-8"))
    src=S/"SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    hashes={}
    for path,expected in [(A/"seed_study_a_v6.py",manifest["script_sha256"]),
            (src/"fixed_house_to_profile_map.csv",manifest["mapping_sha256"]),
            (src/"household_profiles_2025_excel_35.csv",manifest["profiles_sha256"]),
            (S/"epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson",manifest["gis_geojson_sha256"]),
            (S/"epm_gis_pandapower_v1/data/houses_candidate_associations.csv",manifest["gis_house_sha256"])]+[(REPO/p,h) for p,h in manifest["model_source_hashes"].items()]:
        hashes[str(path.relative_to(REPO))]=guard(path,expected)
    _,_,mapping,profiles,groups,_=legacy.validated_sources(REPO,src)
    check(mapping==manifest["mapping"] and groups==manifest["groups"],"Cohorts")
    rows=[];max_pair=0.;max_signed=0.;max_final=0.;day_count=night_count=0;archive_hours=0
    for name in CASES:
        case=PV/"annual_ac_replays_v1"/name
        sm=json.loads((case/"ac_summary.json").read_text(encoding="utf-8"))
        ed=PV/("energy_"+name.split("_mapped_")[0]);em=ed/"energy_manifest.json"
        m=json.loads(em.read_text(encoding="utf-8"))
        check(m["status"]=="FULL_8760H_PYPSA_FIXED_HARDWARE_NOT_AC_VALIDATED" and m["assumptions"]["soc_min_physical"]==.20 and m["assumptions"]["export_policy"]=="zero","Fixed-hardware source scope")
        guard(mp,sm["input_manifest_sha256"]);guard(mp,m["input_manifest_sha256"]);guard(em,sm["energy_manifest_sha256"])
        ef=ed/"energy_hourly_2025.csv";af=case/"ac_hourly.csv"
        hashes[str(ef.relative_to(REPO))]=guard(ef,m["energy_csv_sha256"])
        hashes[str(af.relative_to(REPO))]=guard(af,sm["ac_hourly_sha256"])
        v,t=sm["scenario"],sm["transformer"]
        ids,trace=portfolio.source_trace(manifest,mapping,profiles,v,t)
        check(ids==sm["selected_house_ids"]==m["selected_house_ids"] and sm["dispatch"]=="optimized","Cohort/dispatch")
        pv,source=portfolio.solar_per_unit(REPO,trace.index)
        hashes[str(source.relative_to(REPO))]=guard(source,m["original_pv_source_sha256"])
        e=pd.read_csv(ef,parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        a=pd.read_csv(af,parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        check(len(a)==len(e)==8760 and a.index.equals(e.index) and a.index.equals(trace.index),"Clock")
        check(a.status.eq("CONVERGED").all(),"Archived convergence")
        check(np.max(np.abs(e.demand_kw-trace.sum(axis=1)))<=1e-5 and np.max(np.abs(a.inverter_ac_kw-e.inverter_ac_kw))<=1e-8,"Archived input identity")
        x=m["hardware"];s=m["source_model_summary"]
        h=energy.fixed_module.Hardware(int(x["pv_panels"]),int(x["battery_modules"]),float(x["battery_power_dc_kw"]),float(x["inverter_kva"]),float(x["transformer_kva_assumed_or_evidenced"]),float(s["transformer_loading_screen_pu"]),float(m["assumptions"]["PF_dispatch_screen"]),"zero",float(s["annual_equipment_usd"]),float(s["annual_total_usd"]))
        pf=float(sm["pf"]);factor=float(sm["length_factor"]);ratio=float(sm["q_ratio_daylight"])
        check(a.load_pf.eq(pf).all() and np.isfinite(e[["inverter_ac_kw","pv_dc_available_kw"]]).all().all(),"Inputs")
        terr=legacy.new_territory(REPO,v,t,ids,factor)
        day=e.pv_dc_available_kw.gt(1e-9);night=~day
        check(day.any() and night.any(),"Day/night coverage")
        chosen=sorted({a.min_v_pu.idxmin(),a.max_trafo_pct.idxmax(),e.inverter_ac_kw.idxmax(),
                a.loc[day,"q_selected_kvar"].abs().idxmax(),
                e.loc[night,"demand_kw"].idxmax(),a.index[0]})
        selected=[int(e.index.get_loc(ts)) for ts in chosen]
        net,meta=build_net(terr,"head")
        # Hard failure if the archived route attempts to invoke any optimization.
        with patch.object(energy,"fixed",side_effect=AssertionError("Archived path cannot optimize")):
            result=replay(energy,h,trace,pv,net,meta,selected,policy="A_V6",pf=pf,trajectory=e,territory=terr,q_ratio=ratio,q_grid=9)
        check(result.energy_origin=="CALLER_AUTHENTICATED_ANNUAL_INPUT" and not result.annual_ac_qualified and len(result.points)==len(selected),"Replay scope")
        archive_hours+=len(e)
        final_state=None
        for ts,row in zip(chosen,result.points.to_dict("records")):
            load=trace.loc[ts];p=float(e.loc[ts,"inverter_ac_kw"]);solar=float(e.loc[ts,"pv_dc_available_kw"])
            n,mn=build_net(terr,"head")
            old,_,state=capture(legacy.solve_ac_hour,n,mn,terr,ts,load,pf,p,h.inverter_kva,solar,ratio)
            final_state=state
            check(pd.Timestamp(row["timestamp"])==ts and int(row["hour_index"])==int(e.index.get_loc(ts)),"Handoff timestamp")
            check(abs(row["gross_kw"]-float(load.sum()))<=1e-10 and abs(row["inverter_p_kw"]-p)<=1e-10 and abs(row["pv_dc_available_kw"]-solar)<=1e-10,"Handoff inputs")
            d=compare(old,{k:row[k] for k in old},1e-10);max_pair=max(max_pair,d)
            signed=a.loc[ts].to_dict();signed["timestamp_lst"]=str(ts)
            if pd.isna(signed.get("error")):signed["error"]=""
            ds=compare(old,{k:signed[k] for k in old},1e-7);max_signed=max(max_signed,ds)
            if solar<=1e-9:night_count+=1;check(row["q_selected_kvar"]==0 and row["night_reactive_disabled"],"Night Q")
            else:day_count+=1
            rows.append(dict(case=name,**row))
        actual=dict(q=float(net.sgen.at[meta["inv"],"q_mvar"])*1000/3,
                    p=float(net.sgen.at[meta["inv"],"p_mw"])*1000/3,
                    **{"v_"+str(i):float(v) for i,v in net.res_bus.vm_pu.items()})
        max_final=max(max_final,compare(final_state,actual,1e-10))
        print("INTEGRATED_A_CASE "+name+" "+str(len(selected)),flush=True)
    check(9<=len(rows)<=18 and day_count>0 and night_count>0 and archive_hours==26280,"Coverage")
    f=out/"archived_integrated_a_points.csv";pd.DataFrame(rows).to_csv(f,index=False)
    report=dict(status="PASS",cases=len(CASES),annual_input_hours=archive_hours,paired_hours=len(rows),day=day_count,night=night_count,max_pair_delta=max_pair,max_signed_delta=max_signed,max_final_state_delta=max_final,
                source_sha256=hashes,table_sha256=digest(f),new_LP_solves=0,new_annual_AC_solves=0,
                limitations=["Three fixed-hardware mapped optimized cases; selected points only, not annual AC certification.",
                             "Four-house investment MILP and causal trajectories excluded from fixed-hardware annual input validation; prior A adapter parity retained.",
                             "No new production callsites, dispatch or physical assumptions."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("INTEGRATED_A_RECEIPT "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
