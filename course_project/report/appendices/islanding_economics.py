"""FA5 course economics R3: exact published evidence + conditional reliability bounds.
No new AC/LP or energy simulation. CI reads HEAD blobs, local readback may use
--input-root containing exact repository bytes. Output never overwrites an archive.
"""
import argparse, csv, hashlib, io, json, math, os, subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
A="course_project/results/fa55a_pipeline_3196497196/"
B="course_project/results/fa57_pipeline_3200642377/"
TEAM="course_project/results/course_team_review_2026-12-14/outage_portfolios.json"
HOURLY="course_project/results/course_synthesis_2026-12-11/hourly_mean_demand_resource.csv"
SNAP="course_project/source_snapshot/v1/"
P="case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/"
COPY="course_project/results/cr00_pipeline_3164664688/receipt.json"
RECEIPT="course_project/models/corrected_v1/FA5_7_RECEIPT.json"
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def close(a,b,msg,tol=1e-7): np.testing.assert_allclose(a,b,rtol=0,atol=tol,err_msg=msg)
def load_json(p): return json.loads(p.read_bytes())
def csv_rows(data): return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"),newline="")))
def write_json(path,d): path.write_text(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8",newline="\n")
def write_csv(path,rows):
    require(rows,"nonempty CSV")
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)

def run(out,input_root=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    config_path=HERE/"islanding_economics_inputs.json"; cfg=load_json(config_path); source=cfg["sources"]; hashes={}
    def read(path,expected=None):
        data=(Path(input_root)/path).read_bytes() if input_root else subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)
        h=sha(data);require(expected is None or h==expected,"input SHA mismatch: "+path);hashes[path]=h;return data
    def readj(path,expected=None): return json.loads(read(path,expected))
    prior=readj(RECEIPT)
    pa=readj(A+"publication_manifest.json",source["fa55a_publication_sha256"])
    require(prior["outage_sha256"]==source["fa55a_publication_sha256"] and str(pa["pipeline_id"])==str(source["fa55a_pipeline"]) and pa["stage"]=="FA5.5a","FA55A publication identity")
    require(pa["logical_battery_events"]==489272 and pa["independent_scalar_events"]==419376,"FA55A scope")
    sa=readj(A+"summary.json",pa["summary_sha256"])["rows"];require(len(sa)==56,"FA55A summary rows")
    batch={}
    for name in ("reference_fixed","reference_candidate"):
        rec=next(x for x in pa["batches"] if x["batch"]==name)
        m=readj(A+name+"/manifest.json",rec["sha256"])
        require(m["batch"]==name and m["condition"]=="REFERENCE" and m["duration_hours"]==24,"batch scope")
        require(all(r in sa for r in m["rows"]), "batch versus publication summary")
        batch[name]={r["case"].rsplit("|",1)[0]:r for r in m["rows"] if r["policy"]=="SURPLUS_EXPORT"}
        require(len(batch[name])==(10 if name.endswith("fixed") else 4),"batch membership")
    pb=readj(B+"publication_manifest.json",source["fa57_publication_sha256"])
    require(str(pb["pipeline_id"])==str(source["fa57_pipeline"]) and pb["stage"]=="FA5.7" and pb["matched_reserve_cases"]==20 and pb["hold_scalar_events"]+pb["hold_exact_reuse_events"]==174740,"FA57 publication scope")
    sb=readj(B+"summary.json",pb["summary_sha256"])
    require(len(sb["reserve"])==20 and len(sb["portfolio"])==768,"FA57 data scope")
    team=readj(TEAM,source["team_outage_sha256"]);require(str(team["pipeline_id"])==str(pa["pipeline_id"]) and team["summary_sha256"]==pa["summary_sha256"],"team summary provenance")
    results=[]; energies={}; reserve_deltas={}
    for a in ("A0","A1"):
        f=batch["reference_fixed"]; keys=sorted(k for k in f if k.startswith(a+"|") or k=="SHARED|92395|star|ID_ALTERNATE")
        require(len(keys)==5,"exact five territories")
        require(sum(f[k]["kva"] for k in keys)==23,"physical rating sum")
        require(all(f[k]["events"]==8737 for k in keys),"24 h start count")
        d=math.fsum(f[k]["mean_gfl_ens_kwh"] for k in keys)
        pv=math.fsum(f[k]["mean_gfm_pv_only_ens_kwh"] for k in keys)
        mixed=math.fsum(f[k]["mean_gfm_ens_kwh"] for k in keys)
        candidate=math.fsum(batch["reference_candidate"].get(k,f[k])["mean_gfm_ens_kwh"] for k in keys)
        delta=0.
        for k in keys:
            if f[k]["mode"]!="RELEASE":continue
            r=[r for r in sb["reserve"] if r["case"]==k and r["condition"]=="REFERENCE" and r["policy"]=="SURPLUS_EXPORT" and r["design"]=="fixed"]
            require(len(r)==1 and r[0]["release_sha256"]==f[k]["source_sha256"] and r[0]["starts"]==8737 and r[0]["modules"]==f[k]["modules"],"paired reserve source")
            r=r[0];close(r["release_mean_ens_kwh"],f[k]["mean_gfm_ens_kwh"],"paired RELEASE reproduction");close(r["mean_ens_change_kwh"],r["release_mean_ens_kwh"]-r["hold_mean_ens_kwh"],"delta");delta+=r["mean_ens_change_kwh"]
        tr=[r for r in team["rows"] if r["assignment"]==a and r["condition"]=="REFERENCE" and r["geometry"]=="star" and r["policy"]=="SURPLUS_EXPORT"]
        require(len(tr)==1,"team identity");t=tr[0]
        close([d,pv,mixed,candidate],[t["mean_demand_kwh"],t["pv_only_mean_ens_kwh"],t["fixed_mean_ens_kwh"],t["candidate_mean_ens_kwh"]],"team readback")
        ens={"GFL":d,"PV-only":pv,"Mixed RELEASE":mixed,"HOLD":mixed-delta,"Larger mixed":candidate}
        for mode,design in {"PV-only":"pv_only","Mixed RELEASE":"fixed","HOLD":"hold","Larger mixed":"candidate"}.items():
            m=[r for r in sb["portfolio"] if r["assignment"]==a and r["condition"]=="REFERENCE" and r["geometry"]=="star" and r["policy"]=="SURPLUS_EXPORT" and r["design"]==design]
            require(len(m)==12 and sum(q["starts"] for q in m)==8737,"monthly scope")
            close(math.fsum(q["demand_kwh"] for q in m)/8737,d,"monthly demand");close(math.fsum(q["ens_kwh"] for q in m)/8737,ens[mode],"monthly ENS reproduction")
        energies[a]={k:d-e for k,e in ens.items()};reserve_deltas[a]=delta
        require(all(0<=e<=d+1e-8 for e in energies[a].values()),"energy bounds")
        for mode,e in energies[a].items(): results.append(dict(assignment=a,configuration=mode,mean_demand_kWh=d,mean_ENS_kWh=ens[mode],mean_served_kWh_per_24h_start=e,served_pct=100*e/d,modules_fixed=sum(f[k]["modules"] for k in keys),conditional_ideal_source=True))
    write_csv(out/"outage_24h_readback.csv",results)
    # Exact matched profiles, not an average of different portfolios.
    receipt=readj(COPY); copies={r["source"]:r["sha256"] for r in receipt["copies"]}
    profpath=P+"household_profiles_2025_excel_35.csv"; map_path=P+"fixed_house_to_profile_map.csv"
    mapping=csv_rows(read(SNAP+map_path,copies[map_path]))
    require(len(mapping)==35 and len({r["house"] for r in mapping})==35 and len({r["profile_index"] for r in mapping})==35,"mapping scope")
    names=[r["profile_column"] for r in mapping if r["house"]!="H08"];require(len(names)==34,"34 distinct profiles")
    data=csv_rows(read(SNAP+profpath,copies[profpath]));require(len(data)==8760,"8760 observations")
    stamp=np.array([r["timestamp"] for r in data],dtype="datetime64[h]")
    require(np.array_equal(stamp,np.arange(np.datetime64("2025-01-01T00"),np.datetime64("2026-01-01T00"),np.timedelta64(1,"h"))),"hourly local-standard-time clock")
    house=np.array([[float(r[n]) for n in names] for r in data]);require(np.isfinite(house).all() and house.min()>=0,"demand")
    close(house.sum(0),1898,"annual per-house demand",1e-8)
    loads=house.sum(1); annual=float(loads.sum());close(annual,64532,"annual community energy",1e-6)
    mean=float(loads.mean()); hourly=loads.reshape(365,24).mean(0); peak=float(loads.max()); peak_hour=int(hourly.argmax())
    diurnal=float(hourly.max()); q=csv_rows(read(HOURLY,source["hourly_mean_sha256"]));require(len(q)==24,"diurnal rows")
    close(hourly,[float(r["mean_community_demand_kw"]) for r in q],"diurnal reproduction")
    saidi=cfg["reliability"]["saidi_hours_per_user"];saifi=cfg["reliability"]["saifi_interruptions_per_user"]
    crf=cfg["financial"]["real_discount"]/(1-(1+cfg["financial"]["real_discount"])**-cfg["financial"]["life_years"])
    v=cfg["valuation"]["values"];caps=cfg["financial"]["illustrative_capex_COP"]
    # Community-coincident exposure vs asynchronous user exposure.
    scenarios=[
      ("common_mean_load",mean,"Energy exposure in expectation for common outages independent of load; not a hard cap for arbitrary timing."),
      ("common_peak_hour_mean",diurnal,"Common interruptions entirely at the highest mean hour of day; stylized timing sensitivity, not hard upper bound."),
      ("common_annual_peak",peak,"Hard upper bound conditional on common outage total hours and modeled 2025 hourly demand."),
      ("equal_user_DIU_noncoincident",float(house.max(0).sum()),"Loose bound if each of 34 users has exactly benchmark DIU; outage times can differ."),
      ("mean_user_DIU_only",float(house.max())*34,"Very loose bound if local average DIU equals benchmark but durations may differ by user.")]
    bounds=[]; thresholds=[]; sensitivity=[]
    for label,p,meaning in scenarios:
        for tier,val in v.items():
            ens=p*saidi; benefit=ens*val
            for om in cfg["financial"]["om_sensitivity_fraction_of_capex_per_year"]:
                ceiling=benefit/(crf+om)
                bounds.append(dict(exposure=label,effective_load_kW=p,assumed_hours_per_user=saidi,interrupted_kWh_per_year=ens,valuation=tier,COP_per_kWh=val,perfect_service_annual_value_COP=benefit,annual_OM_fraction=om,maximum_CAPEX_COP=ceiling,interpretation=meaning))
                for cap in caps:
                    needed=cap*(crf+om)/(p*val)
                    thresholds.append(dict(exposure=label,valuation=tier,COP_per_kWh=val,annual_OM_fraction=om,incremental_CAPEX_COP=cap,annualized_cost_COP=cap*(crf+om),required_hours_per_user_per_year_at_perfect_service=needed,required_hours_over_epm_SAIDI=needed/saidi,ceiling_clears_cost=ceiling>=cap))
    for a,dd in energies.items():
        for m,e in dd.items():
            for tier,val in v.items():
                for n in (1,5,10):
                    sensitivity.append(dict(assignment=a,configuration=m,mean_served_kWh_per_24h_start=e,valuation=tier,valuation_COP_per_kWh=val,hypothetical_24h_events_per_year=n,annual_ceiling_COP=e*val*n,capital_ceiling_COP_8pct_15yr_no_OM=e*val*n/crf))
    write_csv(out/"reliability_bounds.csv",bounds);write_csv(out/"reliability_cost_thresholds.csv",thresholds);write_csv(out/"islanding_economic_sensitivity.csv",sensitivity)
    events=[]
    for a,dd in energies.items():
        for m,e in dd.items():
            if e<=0:continue
            for tier,val in v.items():
                for cap in caps:
                    n=cap*crf/(e*val);events.append(dict(assignment=a,configuration=m,valuation=tier,incremental_CAPEX_COP=cap,break_even_24h_events_per_year=n,break_even_outage_hours_per_year=24*n,ratio_to_epm_SAIDI=24*n/saidi))
    write_csv(out/"break_even_24h_events.csv",events)
    screen=cfg["short_outage_gate"]["screen_capex_COP"]
    cleared=[r["valuation"] for r in bounds if r["exposure"]=="common_mean_load" and r["annual_OM_fraction"]==0 and r["maximum_CAPEX_COP"]>=screen]
    gate=bool(cleared);require(gate and "ESTRATO4" not in cleared,"expected conditional economic screen")
    plt.rcParams.update({"font.size":17,"axes.labelsize":18,"xtick.labelsize":16,"ytick.labelsize":16,"legend.fontsize":14,"axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none","axes.labelcolor":"#17374b","text.color":"#17374b"})
    fig,ax=plt.subplots(figsize=(11,6.6),layout="constrained")
    x=np.linspace(0,max(v.values())*1.04,240)
    for (label,p,_),color,desc in zip(scenarios[:3],["#14728c","#b47a2c","#555f8b"],["Mean demand","Peak mean hour (19:00)","Annual hourly maximum"]):
        ax.plot(x,saidi*p*x/crf/1e6,lw=3,label=desc,color=color)
    for cap in caps:
        y=cap/1e6;ax.axhline(y,ls="--",lw=1.1,color="#8d9398");ax.text(700,y+.25,f"{int(y)} M COP",fontsize=13,color="#555")
    ax.axvline(v["ESTRATO4"],color="#333",ls=":",lw=1.6);ax.text(v["ESTRATO4"]+200,22.0,"Estrato 4",fontsize=13)
    ax.axvline(v["CR04"],color="#333",ls=":",lw=1.6);ax.text(v["CR04"]-200,22.0,"CR04",ha="right",fontsize=13)
    ax.set(title="Maximum islanding CAPEX at assumed EPM-average outage exposure",xlabel="Interruption valuation (COP/kWh)",ylabel="Perfect-service capital ceiling (M COP)",xlim=(0,max(x)),ylim=(0,23))
    ax.legend(loc="upper left",bbox_to_anchor=(0,0.89),frameon=True,facecolor="white");ax.grid(axis="y",alpha=.22)
    fig.savefig(out/"islanding_economic_sensitivity.svg",bbox_inches="tight",facecolor="white",metadata={"Date":None});fig.savefig(out/"islanding_economic_sensitivity.png",dpi=200,bbox_inches="tight",facecolor="white");plt.close(fig)
    # Separate 24h conditional result so it cannot be read as a local event frequency.
    fig,ax=plt.subplots(figsize=(10.5,6.4),layout="constrained")
    x=np.linspace(0,15,151)
    for mode,c in (("Mixed RELEASE","#14728c"),("HOLD","#b47a2c")):
        lo=min(energies[a][mode] for a in energies);hi=max(energies[a][mode] for a in energies)
        ax.fill_between(x,x*lo*v["ESTRATO4"]/1e6,x*hi*v["ESTRATO4"]/1e6,color=c,alpha=.16)
        ax.plot(x,x*(lo+hi)/2*v["ESTRATO4"]/1e6,color=c,lw=2.8,label=mode+" (A0–A1 range)")
    for cap in caps:
        y=cap*crf/1e6;ax.axhline(y,ls="--",lw=1.1,color="#8d9398");ax.text(.3,y+.025,f"{int(cap/1e6)} M COP CAPEX",fontsize=13,color="#555")
    ax.set(title="Conditional 24-hour outage economics",xlabel="Hypothetical 24-hour events per year",ylabel="Annual benefit / capital cost (M COP/year)",xlim=(0,15),ylim=(0,3.2))
    ax.legend(loc="upper left",frameon=False);ax.grid(axis="y",alpha=.22)
    fig.savefig(out/"islanding_24h_sensitivity.svg",bbox_inches="tight",facecolor="white",metadata={"Date":None});plt.close(fig)
    result=dict(status="PASS",stage="ISLANDING_ECONOMICS_R3",execution_mode="LOCAL_EXACT_READBACK" if input_root else "CI_GIT_BLOBS",pipeline_id=os.getenv("CI_PIPELINE_ID"),source_commit=os.getenv("CI_COMMIT_SHA"),
      script_sha256=sha(Path(__file__).read_bytes()),config_sha256=sha(config_path.read_bytes()),input_sha256=hashes,external_sources=cfg["valuation"],reliability_sources=cfg["reliability"],financial_assumptions=cfg["financial"],crf=crf,
      source_profiles=34,hours=8760,annual_community_kWh=annual,mean_kW=mean,peak_mean_hour_kW=diurnal,peak_mean_hour=peak_hour,annual_peak_kW=peak,annual_peak_timestamp=str(stamp[loads.argmax()]),sum_individual_peak_kW=float(house.max(0).sum()),max_individual_kW=float(house.max()),
      equivalent_mean_event_h=saidi/saifi,mean_24h_energies=energies,paired_release_delta_kWh=reserve_deltas,short_outage_gate={"run_conditional_energy_sensitivity":gate,"valuations_clearing_illustrative_cost":cleared,"screen_capex_COP":screen,"not_real_quote":True},new_AC=0,new_LP=0,new_energy_events=0,
      files={p.name:{"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(out.iterdir())})
    write_json(out/"receipt.json",result)
    print("ECONOMICS_RECEIPT "+json.dumps({k:v for k,v in result.items() if k not in ("input_sha256","external_sources","reliability_sources","files")},allow_nan=False),flush=True)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);p.add_argument("--input-root");a=p.parse_args();run(a.output,a.input_root)
