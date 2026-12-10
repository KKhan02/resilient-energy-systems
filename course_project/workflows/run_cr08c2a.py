"""Final CR08B actual-SOC outage energy replay; no new AC/LP."""
import io,json,os,sys,subprocess,zipfile
import numpy as np
import pandas as pd
import publish_cr08c2a as pub
from audit_cr08b_hourly import audit,close,req,CLOCK
from run_cr06b import calculate
from outage_cr06 import outage,selftest
from causal_cr05 import Hardware,ETA_BAT,ETA_INV
ROOT=pub.ROOT
COURSE=ROOT/"course_project"
SNAP=COURSE/"source_snapshot/v1"
N=8737
TOL=1e-8
PLAN_SHA="d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98"
SOURCES={
"cr08b_pilot_pipeline_3178424297":"d3b2e641788a40dd5843f9d78fb57b9a964f858459b91798a952c3833716ce10",
"cr08b_batch_pipeline_3178855713":"6b896fc41c8af86d135483ec34c8fc2f1b6ef8fcdf8ad02144bd2e3eb8288d05",
"cr08b_batch_pipeline_3179124619":"b739bbc2ea3fef5afdb0c841b1b414762391c44d75846770d796219231b2dc68",
"cr08b_batch_pipeline_3179628121":"c2cb1d139242824dd82fcb81ba6e58cc5bc2dcfc07bbd6ffa0b987d0541ef081",
"cr08b_batch_pipeline_3180160288":"a2cdaf1f4068f9f0f89763036dd0b550e111293e4315aa7761a66519a0c4cdbf",
"cr08b_batch_pipeline_3180542882":"bba5927e3a66d36aa6561bda026a87eb0b608e5c0562590b908ee815067428d3"}
METHODS={
"run_cr06b.py":"92230e127ac2f74d091bd0d193720d2ead3bd595f8d2eb761edb9d11c4c540bd",
"outage_cr06.py":"8ea7d5ee48bef95fadb7eb4e7ed81051988284cbd98f20b49fcb721eaec00bb1",
"causal_cr05.py":"55ef9405b8d738e906e92f518ac9cf1c2df38ab737e04a218a86da2301fe5506",
"audit_cr08b_hourly.py":"87af29ceee40b8010f8ec8d1c51bf34f018e6c6e2aeb3fde47d9bbb69d9860f5",
"diagnose_cr05c2a.py":"0703982b9e1edf09a06eb0a8308692a01563a9b105c9eb9df7d90549db4ff018",
"publish_cr06b.py":"f5e55b2200e4f98494cbf4981fa388c7ee00aad82711255ac4e9bc166edcfd4e"}
def pin(path,digest):
    raw=subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)
    req(pub.sha(raw)==digest,"Git pin "+path)
    local=(ROOT/path).read_bytes()
    req(local==raw or (path.startswith(("course_project/config/","course_project/workflows/")) and local.replace(b"\r\n",b"\n")==raw.replace(b"\r\n",b"\n")),"Local pin "+path)
    return raw
def metrics(e):
    return dict(events=len(e),gfl_mean_ens_kwh=float(e.gfl_ens_kwh.mean()),
        gfl_full_24h_events=int((e.gfl_ens_kwh<=TOL).sum()),
        gfm_mean_ens_kwh=float(e.gfm_ens_kwh.mean()),
        gfm_p95_ens_kwh=float(e.gfm_ens_kwh.quantile(.95)),
        gfm_max_ens_kwh=float(e.gfm_ens_kwh.max()),
        gfm_energy_served_pct=float(100*e.gfm_served_kwh.sum()/e.demand_kwh.sum()),
        gfm_full_24h_events=int((e.gfm_full_service_hours==24).sum()),
        gfm_full_24h_start_coverage_pct=float(100*(e.gfm_full_service_hours==24).mean()),
        gfm_mean_continuous_full_hours=float(e.gfm_continuous_full_hours.mean()),
        gfm_worst_continuous_full_hours=int(e.gfm_continuous_full_hours.min()))
def main():
    pipeline=pub.gate();prefix="course_project/results/cr08c2a_pipeline_"+pipeline+"/"
    out=COURSE/"results"/("cr08c2a_job_"+pipeline);out.mkdir(parents=True,exist_ok=False)
    pub.validate_members(prefix,{n:b"" for n in pub.NAMES},pipeline,relative=True)
    plan=json.loads(pin("course_project/config/CR08A_PLAN.json",PLAN_SHA))
    req(len(plan["source_sha256"])==51,"Source count")
    for p,d in plan["source_sha256"].items():pin(p,d)
    for p,d in METHODS.items():pin("course_project/workflows/"+p,d)
    fx=selftest();req(fx["checks"]==1018,"Qualified outage fixture")
    vdir=SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner";sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    req(v.__file__ is not None and __import__("pathlib").Path(v.__file__).resolve()==(vdir/"seed_study_a_v6.py").resolve(),"Input module")
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=v.load_house_map(inp/"fixed_house_to_profile_map.csv");profiles=v.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=json.loads((vdir/"outputs/run_01/input_manifest_v6_2.json").read_bytes())
    req(mapping==hist["mapping"] and profiles.index.equals(CLOCK),"House mapping and clock")
    pv=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp").nasa_pv_dc_kw.astype(float)/5.22
    req(pv.index.equals(CLOCK),"PV clock")
    sums=[];months=[];util=[];audits=[];scalar_checks=0;seen=set();archives=set()
    for folder,digest in SOURCES.items():
        src=COURSE/"results"/folder;root=src.relative_to(ROOT).as_posix()+"/"
        manifest=json.loads(pin(root+"publication_manifest.json",digest))
        names=[]
        for path,info in manifest["files"].items():
            req(path.startswith(root) and "/" not in path[len(root):],"Source path")
            b=(ROOT/path).read_bytes()
            req(len(b)==info["bytes"] and pub.sha(b)==info["sha256"],"Source publication "+path)
            if path.endswith(".zip"):names.append(path[len(root):])
        summary=pd.read_csv(src/"summary.csv")
        au=audit(src,summary,plan,hist,mapping,profiles,pv,names)
        req(len(au)==len(summary) and au.status.eq("PASS_STORED_HOURLY_AUDIT").all(),"Independent annual audit")
        au["source_folder"]=folder;audits.append(au)
        for name in sorted(names):
            with zipfile.ZipFile(src/name) as z:
                cm=json.loads(z.read("case_manifest.json"))
                c,g,cond=cm["cohort"],cm["geometry"],cm["condition"]
                dst=c+"_"+g+"_"+cond+".zip"
                req(dst not in archives,"Duplicate archive");archives.add(dst)
                members={}
                for variant in plan["variants"]:
                    vn=variant["name"];key=(c,g,cond,vn);req(key not in seen,"Duplicate trajectory");seen.add(key)
                    member=vn+".csv";raw=z.read(member);md=pub.sha(raw)
                    req(md==cm["member_sha256"][member],"Inner hash")
                    row=summary[(summary.cohort==c)&(summary.geometry==g)&(summary.condition==cond)&(summary.variant==vn)].iloc[0]
                    f=pd.read_csv(io.BytesIO(raw))
                    h=Hardware(int(row.modules),int(row.kva))
                    d=f.demand_kw.to_numpy(float);pv0=f.pv_dc_available_kw.to_numpy(float);soc=f.soc_start_kwh.to_numpy(float)
                    req(len(d)==8760 and np.isfinite(d).all() and np.isfinite(pv0).all() and np.isfinite(soc).all(),"Input scope")
                    e=calculate(d,pv0,soc,h)
                    req(len(e)==N and np.array_equal(e.start_hour,np.arange(N)) and np.isfinite(e.to_numpy(float)).all(),"Event coverage")
                    close(e.start_soc_store_kwh,soc[:N],TOL,"Actual start SOC")
                    close(e.gfm_served_kwh+e.gfm_ens_kwh,e.demand_kwh,TOL,"Event energy balance")
                    req((e.gfm_continuous_full_hours<=e.gfm_full_service_hours).all(),"Prefix bounds")
                    for k in sorted({0,1,N-1,int(np.argmin(soc[:N])),int(np.argmax(soc[:N])),int(e.gfm_ens_kwh.idxmax()),int(e.gfm_ens_kwh.idxmin()),*range(0,N,997)}):
                        scalar=outage(CLOCK[k:k+24],d[k:k+24],pv0[k:k+24],float(soc[k]),h,"GFM")
                        lost=np.array([a["unserved_kw"] for a in scalar]);fail=np.flatnonzero(lost>TOL);x=e.iloc[k]
                        req(abs(lost.sum()-x.gfm_ens_kwh)<1e-7 and abs(scalar[-1]["soc_end_kwh"]-x.gfm_end_soc_store_kwh)<1e-7 and int(x.gfm_continuous_full_hours)==(int(fail[0]) if len(fail) else 24) and int(x.gfm_full_service_hours)==int((lost<=TOL).sum()),"Scalar/vector parity")
                        scalar_checks+=1
                    e.insert(1,"start_timestamp_lst",CLOCK[:N].astype(str))
                    ev=e.to_csv(index=False,float_format="%.12g").encode();members[member]=ev
                    ident=dict(cohort=c,geometry=g,condition=cond,variant=vn,policy=row.policy,modules=h.modules,kva=h.kva,reserve_pct=int(row.reserve_pct),mode=row["mode"],source_folder=folder,source_archive=name,source_member_sha256=md,source_annual_feasible=bool(row.annual_feasible))
                    sums.append(dict(**ident,event_archive=dst,event_member=member,event_member_sha256=pub.sha(ev),**metrics(e)))
                    for month in range(1,13):
                        em=e[CLOCK[:N].month==month]
                        months.append(dict(**ident,start_month=month,**metrics(em)))
                    charge=f.battery_charge_dc_kw.to_numpy(float);withdraw=f.battery_store_withdrawal_kw.to_numpy(float)
                    u=dict(**ident,nominal_capacity_kwh=h.modules*5.12,charge_dc_kwh=float(charge.sum()),store_withdrawal_kwh=float(withdraw.sum()),discharge_ac_kwh=float(withdraw.sum()*ETA_BAT*ETA_INV),charge_hours=int((charge>TOL).sum()),discharge_hours=int((withdraw>TOL).sum()),curtailed_pv_dc_kwh=float(f.curtailed_pv_dc_kw.sum()),pcc_import_kwh=float(row.pcc_import_kwh),pcc_export_kwh=float(row.pcc_export_kwh),equivalent_nominal_discharge_cycles=None,mean_pre_hour_physical_soc_pct=None,min_pre_hour_physical_soc_pct=None,max_pre_hour_physical_soc_pct=None,hours_below_normal_reserve=None,hours_at_physical_floor=None,hours_at_store_max=None)
                    if h.modules:
                        pct=100*(soc+h.modules*(5.12-4.325))/(h.modules*5.12)
                        u.update(equivalent_nominal_discharge_cycles=float(withdraw.sum()/(h.modules*5.12)),mean_pre_hour_physical_soc_pct=float(pct.mean()),min_pre_hour_physical_soc_pct=float(pct.min()),max_pre_hour_physical_soc_pct=float(pct.max()),hours_below_normal_reserve=int((soc<h.reserve(int(row.reserve_pct)/100)-TOL).sum()),hours_at_physical_floor=int((soc<=h.floor+TOL).sum()),hours_at_store_max=int((soc>=h.maximum-TOL).sum()))
                    util.append(u)
                with zipfile.ZipFile(out/dst,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
                    for m,b in members.items():zz.writestr(m,b)
                    zz.writestr("case_manifest.json",pub.canonical(dict(cohort=c,geometry=g,condition=cond,source_folder=folder,source_archive=name,member_sha256={m:pub.sha(b) for m,b in members.items()})))
            print("CR08C2A_ARCHIVE",dst,"events",5*N,flush=True)
    expected={(x["cohort"],x["geometry"],c["name"],w["name"]) for x in plan["cases"] for c in plan["conditions"] for w in plan["variants"]}
    req(seen==expected and len(seen)==100 and len(archives)==20 and len(months)==1200 and len(util)==100,"Final scope")
    au=pd.concat(audits,ignore_index=True);req(len(au)==100 and int(au.hours.sum())==876000 and int(au.converged.sum())==876000 and int(au.failed.sum())==3447,"Final annual audit totals")
    pd.DataFrame(sums).to_csv(out/"summary.csv",index=False);pd.DataFrame(months).to_csv(out/"monthly.csv",index=False);pd.DataFrame(util).to_csv(out/"utilization.csv",index=False);au.to_csv(out/"source_audit.csv",index=False)
    (out/"fixture.json").write_bytes(pub.canonical(fx))
    names=sorted(archives)+["summary.csv","monthly.csv","utilization.csv","source_audit.csv","fixture.json"]
    rec=dict(status="CR08C2A_CONDITIONAL_ENERGY_ADEQUACY_COMPLETE",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],plan_sha256=PLAN_SHA,source_manifests=SOURCES,method_pins=METHODS,annual_rows_audited=876000,trajectories=100,events=100*N,event_hours=100*N*24,scalar_parity_checks=scalar_checks,monthly_rows=1200,new_AC=0,new_LP=0,limitation="Equal-clock conditional energy-only coverage, not outage probability. GFM ideal energized reference assumption; no AC, hardware, transfer or protection qualification. Grid-only has zero local generation. PV-only GFM is hypothetical; no battery-less startup claim.",output_sha256={n:pub.sha((out/n).read_bytes()) for n in names})
    (out/"receipt.json").write_bytes(pub.canonical(rec))
    files={prefix+n:(out/n).read_bytes() for n in (*names,"receipt.json")}
    files[prefix+"publication_manifest.json"]=pub.canonical(dict(schema="cr08c2a_publication_v1",pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],files={k:dict(bytes=len(v),sha256=pub.sha(v)) for k,v in files.items()}))
    (out/"publication_manifest.json").write_bytes(files[prefix+"publication_manifest.json"]);pub.publish_exact(prefix,files,pipeline)
    print("CR08C2A_COMPLETE",json.dumps(rec),flush=True)
if __name__=="__main__":main()
