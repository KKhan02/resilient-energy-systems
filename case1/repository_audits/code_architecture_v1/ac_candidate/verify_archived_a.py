"""Study A bounded archived equivalence. No new LP or annual AC."""
import argparse, hashlib, json, math, sys
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import pandapower as pp

REPO=Path(__file__).resolve().parents[4]
S=REPO/"case1/studies"
A=S/"SEEDExchange_StudyA_v6_LocalRunner"
BASE=A/"outputs/run_01"
PV=BASE/"pvbess_phase_01"
for d in (A,S/"epm_gis_pandapower_v1",S/"SEEDExchange_StudyA_PVBESS_v1"):
    sys.path.insert(0,str(d))
import seed_study_a_v6 as legacy
import study_a_pvbess as portfolio
import coordinated_q_control as coord
import ac_point as common
import a_adapter
from run_epm_validation import build_net
CASES=(
 "A0_106039_min_cost_ref_mapped_optimized_pf098_length10_annual8760",
 "A1_94022_ss90_ref_mapped_optimized_pf095_length16_annual8760",
 "A0_113699_min_cost_four_mapped_optimized_pf095_length16_annual8760",
 "A1_85398_ss90_ref_mapped_optimized_pf100_length13_annual8760",
)
def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def guard(p,expected):
    b=p.read_bytes();lf=b.replace(b"\r\n",b"\n")
    check(expected in {sha(b),sha(lf),sha(lf.replace(b"\n",b"\r\n"))},"Signed source mismatch "+str(p))
    return sha(b)
def compare(a,b,tol):
    check(set(a)==set(b),"Output schema")
    delta=0.
    for k,x in a.items():
        y=b[k]
        if x is None or pd.isna(x):
            check(y is None or pd.isna(y),"Missing mismatch "+k)
        elif isinstance(x,(str,bool,np.bool_)):
            check(x==y,"Status mismatch "+k)
        else:
            check(y is not None and not pd.isna(y),"Missing "+k)
            d=abs(float(x)-float(y))
            check(math.isfinite(d) and d<=tol,"Numeric mismatch "+k+" "+str(d))
            delta=max(delta,d)
    return delta
def capture(fn,n,m,terr,ts,loads,pf,p,kva,pv,ratio):
    probes=[]
    original=coord.choose_q
    def wrapped(evaluate,*args,**kwargs):
        def measured(q):
            a=evaluate(q);probes.append(vars(a).copy());return a
        return original(measured,*args,**kwargs)
    with patch.object(coord,"choose_q",wrapped):
        r=fn(n,m,terr,ts,loads,pf,p,kva,pv,ratio,9,"pvbess",pp)
    check(r["status"]=="CONVERGED","Unexpected AC failure "+str(r))
    state=dict(q=float(n.sgen.at[m["inv"],"q_mvar"])*1000/3,
               p=float(n.sgen.at[m["inv"],"p_mw"])*1000/3,
               **{"v_"+str(i):float(v) for i,v in n.res_bus.vm_pu.items()})
    return r,probes,state
def run(out):
    check(not out.exists(),"Output exists");out.mkdir(parents=True)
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
    print("A_GATE_SOURCE_AUTHENTICATED",flush=True)
    rows=[];probe_count=0;max_pair=0.;max_signed=0.;max_state=0.;day_count=0;night_count=0
    for name in CASES:
        case=PV/"annual_ac_replays_v1"/name
        sm=json.loads((case/"ac_summary.json").read_text(encoding="utf-8"))
        ed=PV/("energy_"+name.split("_mapped_")[0]);em=ed/"energy_manifest.json"
        energy_meta=json.loads(em.read_text(encoding="utf-8"))
        guard(mp,sm["input_manifest_sha256"]);guard(mp,energy_meta["input_manifest_sha256"])
        guard(em,sm["energy_manifest_sha256"])
        ef=ed/"energy_hourly_2025.csv";af=case/"ac_hourly.csv"
        hashes[str(ef.relative_to(REPO))]=guard(ef,energy_meta["energy_csv_sha256"])
        hashes[str(af.relative_to(REPO))]=guard(af,sm["ac_hourly_sha256"])
        v,t=sm["scenario"],sm["transformer"]
        ids,trace=portfolio.source_trace(manifest,mapping,profiles,v,t)
        check(ids==sm["selected_house_ids"]==energy_meta["selected_house_ids"] and sm["dispatch"]=="optimized","Cohort/dispatch")
        e=pd.read_csv(ef,parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        a=pd.read_csv(af,parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
        check(len(a)==len(e)==8760 and a.index.equals(e.index) and a.index.equals(trace.index),"Clock")
        check(a.status.eq("CONVERGED").all(),"Archived convergence")
        check(np.max(np.abs(e.demand_kw-trace.sum(axis=1)))<=1e-5 and np.max(np.abs(a.inverter_ac_kw-e.inverter_ac_kw))<=1e-8,"Archived input identity")
        pf=float(sm["pf"]);factor=float(sm["length_factor"]);ratio=float(sm["q_ratio_daylight"]);kva=float(energy_meta["hardware"]["inverter_kva"])
        check(a.load_pf.eq(pf).all() and np.isfinite(e[["inverter_ac_kw","pv_dc_available_kw"]]).all().all(),"Inputs")
        terr=legacy.new_territory(REPO,v,t,ids,factor)
        day=e.pv_dc_available_kw.gt(1e-9);night=~day
        check(day.any() and night.any(),"Day/night coverage")
        chosen={a.min_v_pu.idxmin(),a.max_trafo_pct.idxmax(),e.inverter_ac_kw.idxmax(),
                a.loc[day,"q_selected_kvar"].abs().idxmax(),
                e.loc[night,"demand_kw"].idxmax(),a.index[0]}
        for ts in sorted(chosen):
            load=trace.loc[ts];p=float(e.loc[ts,"inverter_ac_kw"]);solar=float(e.loc[ts,"pv_dc_available_kw"])
            n,m=build_net(terr,"head");nn,mm=build_net(terr,"head")
            old,pr,state=capture(legacy.solve_ac_hour,n,m,terr,ts,load,pf,p,kva,solar,ratio)
            new,pn,st=capture(a_adapter.solve_a_hour,nn,mm,terr,ts,load,pf,p,kva,solar,ratio)
            d=compare(old,new,1e-10);max_pair=max(max_pair,d)
            check(len(pr)==len(pn),"Probe count")
            for x,y in zip(pr,pn):max_pair=max(max_pair,compare(x,y,1e-10))
            probe_count+=len(pr);max_state=max(max_state,compare(state,st,1e-10))
            check(abs(st["q"]-new["q_selected_kvar"])<=1e-10,"Final Q restoration")
            signed=a.loc[ts].to_dict()
            signed["timestamp_lst"]=str(ts)
            # CSV's empty error field is NaN, original successful result uses ''.
            if pd.isna(signed.get("error")):signed["error"]=""
            check(set(old)<=set(signed),"Archived schema")
            ds=compare(old,{k:signed[k] for k in old},1e-7)
            max_signed=max(max_signed,ds)
            if solar<=1e-9:night_count+=1;check(new["q_selected_kvar"]==0 and new["night_reactive_disabled"],"Night Q")
            else:day_count+=1
            rows.append(dict(case=name,timestamp=str(ts),probes=len(pr),max_pair_delta=d,max_signed_delta=ds,**new))
        print("A_GATE_CASE "+name+" "+str(len(chosen)),flush=True)
    check(12<=len(rows)<=24 and probe_count>0 and day_count>0 and night_count>0,"Coverage")
    f=out/"selected_hour_comparisons.csv";pd.DataFrame(rows).to_csv(f,index=False)
    report=dict(status="PASS",cases=len(CASES),paired_hours=len(rows),day=day_count,night=night_count,
                fresh_probe_pairs=probe_count,max_pair_delta=max_pair,max_signed_delta=max_signed,max_final_state_delta=max_state,
                source_sha256=hashes|{str(Path(m.__file__).relative_to(REPO)):digest(Path(m.__file__)) for m in (common,a_adapter,legacy)},
                table_sha256=digest(f),new_LP_solves=0,new_annual_AC_solves=0,
                limitations=["Four mapped archived optimized cases only, not full annual or causal replay.",
                    "Legacy injection, Q(U), choose_q, error schema and final-state solve retained; candidate delegates only measured operating point.",
                    "Original raw probe history not stored; fresh paired probes compared. CRLF/LF normalization accepted only for signed text."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("A_ARCHIVED_RECEIPT "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
