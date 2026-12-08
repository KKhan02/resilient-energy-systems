"""Teaching access to the frozen Study A production implementation.
No CI publication, alternative optimizer, or mutation of research data.
"""
from pathlib import Path
import hashlib, json, sys, io, zipfile
import numpy as np
import pandas as pd
ROOT=next(x for x in (Path.cwd(),*Path.cwd().parents) if (x/"course_project/source_snapshot/v1").is_dir())
COURSE=ROOT/"course_project"; SNAP=COURSE/"source_snapshot/v1"
def sha(b):return hashlib.sha256(b).hexdigest()
def j(p):return json.loads(Path(p).read_bytes())
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def verify_snapshot():
    records=j(COURSE/"results/cr00_pipeline_3164664688/receipt.json")["copies"]+j(COURSE/"data/SNAPSHOT_V1_ADDENDUM.json")["added_import_dependencies"]
    require(len(records)==41,"Frozen source list")
    for x in records:require(sha((SNAP/x["source"]).read_bytes())==x["sha256"],x["source"])
    return len(records)
for path in (COURSE/"workflows", SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner",
             SNAP/"case1/studies/epm_gis_pandapower_v1", SNAP/"case1/studies/ac_aware_redispatch_v1",
             SNAP/"case1/studies/pypsa_joint_optimization_v1", SNAP/"case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1"):
    sys.path.insert(0,str(path))
import seed_study_a_v6 as study
import model
from course_dispatch import solve_course
from annual_cr03a import comparator
from run_epm_validation import build_net
from run_92395_star_mst import make_territory
require(Path(model.__file__).resolve()==(SNAP/"case1/studies/pypsa_joint_optimization_v1/model.py").resolve(),"Wrong model module")
require(Path(study.__file__).resolve()==(SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py").resolve(),"Wrong Study A module")
require(Path(sys.modules["course_dispatch"].__file__).resolve()==(COURSE/"workflows/course_dispatch.py").resolve(),"Wrong course adapter")
PLAN=j(COURSE/"config/CR04D_PLAN.json");CONFIG=j(COURSE/"config/course.json")
FOLDERS={s:COURSE/"results"/(s+"_pipeline_"+n) for s,n in (
("cr03a","3165454978"),("cr03b","3165663178"),("cr04b1","3165724022"),("cr04b2","3166358024"),
("cr04c1","3168097395"),("cr04c2","3168151795"),("cr04d","3168216553"),("cr04e1","3168376406"))}
RECEIPTS={**PLAN["source_receipts"],"cr04d":"c784a104bf14d42e3e04cacb2567e5e1e15cde42aff29d001e17ff7c6cdf622e","cr04e1":"375bed1dbe2a4017d75c12523819c8619056a97fcc12dcdcf3ac5a6b1da768d5"}
def archive_file(stage,name):
    folder=FOLDERS[stage];r=folder/"receipt.json"
    require(sha(r.read_bytes())==RECEIPTS[stage],"Receipt "+stage)
    path=folder/name
    require(sha(path.read_bytes())==j(r)["output_sha256"][name],"Member "+name)
    return path
def table(stage,name):return pd.read_csv(archive_file(stage,name))
def inputs(assignment="A0",territory="94022"):
    inp=SNAP/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    mapping=study.load_house_map(inp/"fixed_house_to_profile_map.csv")
    profiles=study.load_profiles(inp/"household_profiles_2025_excel_35.csv")
    hist=j(SNAP/"case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/input_manifest_v6_2.json")
    require(mapping==hist["mapping"],"House mapping")
    ids=hist["groups"][assignment][territory]
    loads=pd.DataFrame({i:profiles[mapping[i]].to_numpy(float) for i in ids},index=profiles.index)
    solar=pd.read_csv(SNAP/"Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv",parse_dates=["timestamp"]).set_index("timestamp")
    pv=solar.nasa_pv_dc_kw.astype(float)/5.22
    require(pv.index.equals(loads.index) and abs(float(solar.nasa_pv_dc_kw.sum())-6338.705210707929)<1e-6,"Solar clock")
    hw=next(x for x in CONFIG["territories"] if x["id"]==territory)
    require(len(ids)==hw[assignment],"Membership")
    return loads,pv,hw
def network(assignment="A0",territory="94022",geometry="mapped",factor=1.):
    loads,_,hw=inputs(assignment,territory)
    if territory=="92395":
        read,_,_,Territory=study.repo_modules(SNAP);houses,trafos,_=read()
        terr=make_territory(houses,trafos,Territory,geometry,factor)
    else:
        require(geometry=="mapped","Mapped territory")
        terr=study.new_territory(SNAP,assignment,territory,list(loads.columns),factor)
    net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(loads.columns) and float(terr.trafo["kva"])==hw["trafo_kva"],"Network identity")
    return net,meta,terr
def point(net,meta,terr,ts,load,p,pv_available,pf=.98):
    import pandapower as pp
    r=study.solve_ac_hour(net,meta,terr,ts,load,pf,float(p),float(terr.trafo["kva"]),float(pv_available),0.,9,"pvbess",pp)
    if r["status"]!="CONVERGED":return {**r,"all_lv_feasible":False}
    lv=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
    pcc=float(net.res_ext_grid.p_mw.sum())*1000/3
    qcc=float(net.res_ext_grid.q_mvar.sum())*1000/3
    residual=pcc-float(load.sum())+float(p)-float(r["loss_kw"])
    require(abs(residual)<.002,"AC balance")
    return {**r,"pcc_signed_kw":pcc,"pcc_q_kvar":qcc,"lv_min_pu":float(lv.min()),"lv_max_pu":float(lv.max()),"all_lv_feasible":bool(r["ac_feasible"] and lv.min()>=.95-1e-6 and lv.max()<=1.05+1e-6),"balance_residual_kw":residual}
def member(stage,archive,name,digest=None):
    with zipfile.ZipFile(archive_file(stage,archive)) as z:
        require(z.testzip() is None,"ZIP CRC")
        data=z.read(name)
    if digest is not None:require(sha(data)==digest,"Inner member hash")
    return data
def manifest(stage,archive):return json.loads(member(stage,archive,"case_manifest.json"))
def frame(raw,index=True):
    f=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"])
    return f.set_index("timestamp_lst") if index else f
def original_energy(case):
    for st in ("cr03a","cr03b"):
        t=table(st,"annual_summary.csv");hit=t[t.case.eq(case)]
        if len(hit):
            r=hit.iloc[0];require(r.status=="OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED","No feasible energy trajectory")
            return frame(member(st,r.cohort+".zip",r.hourly_member,r.hourly_sha256))
    raise KeyError(case)
def original_ac(case,geometry="mapped"):
    for st in ("cr04b1","cr04b2"):
        a=case+"_"+geometry+".zip"
        if a in j(FOLDERS[st]/"receipt.json")["output_sha256"]:
            m=manifest(st,a)
            return frame(member(st,a,"ac_hourly.csv",m["ac_hourly_sha256"]),False)
    raise KeyError(case)
def selected(assignment="A0",territory="94022",geometry="mapped"):
    cohort="SHARED_92395" if territory=="92395" else assignment+"_"+territory
    item=next(x for x in PLAN["cases"] if x["cohort"]==cohort and x["geometry"]==geometry)
    st=item["stage"];a=item["archive"];m=manifest(st,a)
    if st in ("cr04c1","cr04c2"):
        t=frame(member(st,a,"corrected_energy.csv",m["member_sha256"]["corrected_energy.csv"]))
        ac=frame(member(st,a,"corrected_ac.csv",m["member_sha256"]["corrected_ac.csv"]),False)
    else:
        t=original_energy(item["source_case"])
        ac=frame(member(st,a,"ac_hourly.csv",m["ac_hourly_sha256"]),False)
    require(len(t)==8760 and len(ac)==17520,"Selected annual scope")
    return item,t,ac
def physical_soc(t,modules):
    require(modules>0,"SOC undefined with no battery")
    return (t.battery_soc_usable_kwh+.795*modules)/(5.12*modules)
def solve(loads,pv,hw,modules,export=True,night_bounds=None):
    kva=float(hw["inverter_operating_kva"])
    dev=next(x for x in j(COURSE/"data/CR01B_HARDWARE_CANDIDATES.json")["candidates"] if x["operating_kva"]==kva)
    return solve_course(SNAP,loads.sum(axis=1),pv,int(hw["panels"]),int(modules),kva,float(dev["battery_continuous_kw"]),export,night_bounds=night_bounds)
def replay(loads,t,assignment="A0",territory="94022",geometry="mapped",factor=1.,pf=.98):
    net,meta,terr=network(assignment,territory,geometry,factor)
    require(loads.index.equals(t.index),"Replay clock")
    return pd.DataFrame([point(net,meta,terr,ts,loads.loc[ts],row.inverter_ac_kw,row.pv_dc_available_kw,pf) for ts,row in t.iterrows()]).set_index("timestamp_lst")
