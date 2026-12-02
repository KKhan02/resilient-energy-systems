"""B48 geometry and hardware preflight only. No optimization or AC solve."""
from pathlib import Path
import argparse,base64,hashlib,io,json,math,sys,zipfile
import numpy as np
import pandas as pd
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged
from run_b3_load_only_pilot import HERE,ENGINE,ROOT_FACTOR,BASE,verify,tables,build_net
from run_b31_transformer_conductor_sensitivity import make_territory,read_archive,LAYOUTS,CONDS
A=HERE.parent/"ac_aware_redispatch_v1"
sys.path.insert(0,str(A))
from fixed_hardware import Hardware,solve_fixed,physical_soc_floor_usable_kwh
from validate_annual_ac import validate_trajectory
CAT=A/"outputs/campaign_reuse_index_v18_01"
PV=HERE/"inputs/pv_availability_2025.csv"
GUARDS={
 CAT/"all_distinct_equipment_candidates.csv":"70c433cd1620368945f94f070a671b837acc330f8ffe0cba2b06122885e35205",
 CAT/"archived_task_registry.csv":"c59f628bb1feec5f4856c374b42306f15c1a48776da2bb7584d78b20ee636d47",
 A/"fixed_hardware.py":"126ecaf3127814abde12ec287f280af3e653c1f22bfd096b9c39c6d48afeebd4",
 A/"validate_annual_ac.py":"03909ae1b9357d1db192cf895a12d4cf8116c4e22437dafee150eb2ed377a7f4",
 HERE.parent/"pypsa_joint_optimization_v1/model.py":"4f04a7b6c94bdb3f40f2f09074b6896f13eb543598af18291ae9b10e31606eab",
 HERE.parent/"pypsa_joint_optimization_v1/outputs/full_study/complete_study_results.csv":"6df9b26188aad2189a942689a904cd418ff87046a9764e71d7de7743ffb651c9",
 PV:"9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741",
}
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def guard(path,expected):
    b=path.read_bytes();lf=b.replace(b"\r\n",b"\n")
    check(expected in {sha(b),sha(lf),sha(lf.replace(b"\n",b"\r\n"))},"source hash "+str(path))
    return sha(b)
def write_json(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def clean(x):
    return {k:(None if pd.isna(v) else v.item() if isinstance(v,np.generic) else v) for k,v in x.items()}
def preflight_inputs(root,b1):
    verify(root)
    hashes={str(p.relative_to(root)):guard(p,h) for p,h in GUARDS.items()}
    rec=json.loads((HERE/"B1_RUN_3124217129_RECEIPT.json").read_text(encoding="utf-8"))
    g=tables(b1,rec);r3,arch=read_archive()
    r31=json.loads((HERE/"B31_RUN_3127147250_RECEIPT.json").read_text(encoding="utf-8"))
    ap=HERE/"outputs/b31_2026-11-28/B31_NUMERICAL_TABLES.zip"
    check(sha(ap.read_bytes())==r31["archive"]["sha256"],"B31 archive")
    with zipfile.ZipFile(ap) as z:
        check(json.loads(z.read("manifest.json"))==r31["report"],"B31 receipt")
        name="site_summary.csv";b=z.read(name);check(sha(b)==r31["report"]["output_hashes"][name],"B31 site hash")
        ss=pd.read_csv(io.BytesIO(b))
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    idx=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
    x=pd.DataFrame({r.house:raw[r.profile_column].to_numpy(float) for r in m.itertuples()},index=idx)
    pv=pd.read_csv(PV);pvt=pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns")
    check(idx.equals(pd.date_range("2025-01-01",periods=8760,freq="h")) and idx.equals(pvt),"clock parity")
    y=pd.Series(pv.pv_dc_kw_per_kwp.to_numpy(float),index=idx)
    check(x.shape==(8760,35) and np.isfinite(x).all().all() and (x>=0).all().all() and np.allclose(x.sum(),1898,atol=1e-7,rtol=0),"demand")
    check(np.isfinite(y).all() and y.between(0,1).all() and abs(y.sum()-1214.311343047495)<1e-7,"PV")
    cat=pd.read_csv(CAT/"all_distinct_equipment_candidates.csv")
    reg=pd.read_csv(CAT/"archived_task_registry.csv",low_memory=False)
    check(len(cat)==6339 and cat.equipment_id.is_unique and len(reg)==6840 and reg.task_key.is_unique,"catalogue")
    check(len(cat[cat.assumed_transformer_kva.eq(5)])==1255 and len(cat[cat.assumed_transformer_kva.eq(10)])==1271,"rating counts")
    cat=cat.merge(reg[["task_key","equipment_id","status","export_policy","transformer_loading_screen_pu","kva","panels_equivalent","battery_modules_equivalent","battery_power_dc_kw","inverter_ac_kva_assumed_unity_pf"]],left_on=["representative_task_key","equipment_id"],right_on=["task_key","equipment_id"],validate="one_to_one",suffixes=("","_source"))
    check(len(cat)==6339,"registry identity")
    cat=cat[cat.assumed_transformer_kva.isin([5.,10.])&cat.manufacturer_current_proxy_pass&cat.status.eq("OPTIMAL_ENERGY_SCREEN_ONLY_NO_AC_FEEDER")&cat.export_policy.eq("zero")&cat.inverter_kva.gt(0)&cat.pv_panels.gt(0)&cat.battery_modules.gt(0)].copy()
    check(np.allclose(cat.pv_panels,cat.panels_equivalent,atol=1e-5,rtol=0) and np.allclose(cat.battery_modules,cat.battery_modules_equivalent,atol=1e-5,rtol=0) and np.allclose(cat.battery_power_dc_kw,cat.battery_power_dc_kw_source,atol=1e-5,rtol=0) and np.allclose(cat.inverter_kva,cat.inverter_ac_kva_assumed_unity_pf,atol=1e-5,rtol=0),"source hardware")
    from fixed_hardware import load_existing_pypsa_model
    model=load_existing_pypsa_model(root)
    cat=cat[cat.inverter_kva.isin(model.INVERTER_CHOICES_KVA)&(cat.battery_power_dc_kw<=cat.battery_modules*2.24+1e-6)&(cat.battery_power_dc_kw<=cat.inverter_kva.map(model.INVERTER_BATTERY_PORT_KW)+1e-6)&(cat.pv_panels*model.PANEL_KW<=1.5*cat.inverter_kva+1e-6)]
    check(not cat.empty,"empty eligible pool")
    sites=arch["b3/selected_sites.csv"];hours=arch["b3/matched_critical_hours.csv"]
    plan=[];geometry=[]
    for n in (6,7,8,9,11,12,13,14):
        selected=sites[(sites.house_count==n)&sites.reasons.str.contains("MEDIAN_CABLE_SAVING")].sort_values("site_id")
        check(len(selected)==1,"Median site "+str(n));site=selected.iloc[0]
        members=sorted(g["group_roster"].loc[g["group_roster"].group_id.eq(site.group_id),"house_id"])
        check(len(members)==n and len(set(members))==n and len(ss[ss.site_id.eq(site.site_id)])==32,"Matched site")
        check(abs(x[members].sum().sum()-1898*n)<1e-7,"Exact cohort demand")
        cases=g["network_cases"];cases=cases[cases.site_id.eq(site.site_id)]
        check(len(cases)==2 and set(cases.topology)=={"STAR","MST"},"Matched topologies")
        h=hours[hours.site_id.eq(site.site_id)]
        check(len(h)>0 and h.hour_index.is_unique and h.hour_index.between(0,8759).all(),"Signed critical hours")
        for c in cases.itertuples():
            no=g["network_nodes"];no=no[no.case_id.eq(c.case_id)]
            en=g["network_branches"];en=en[en.case_id.eq(c.case_id)]
            # B1 contracts a household coincident with the supply into one node.
            # Preserve the signed topology; do not insert an artificial zero-length line.
            site_rows=g["supply_sites"];site_rows=site_rows[site_rows.site_id.eq(site.site_id)]
            check(len(site_rows)==1,"Supply site identity "+str(site.site_id))
            coloc=site_rows.iloc[0].colocated_house
            coloc=None if pd.isna(coloc) or not str(coloc) else str(coloc)
            root_node=no[no.node_id.eq("SUPPLY")]
            check(len(root_node)==1 and root_node.iloc[0].node_type=="supply","Supply node identity "+str(c.case_id))
            root_house=root_node.iloc[0].house_id
            root_house=None if pd.isna(root_house) or not str(root_house) else str(root_house)
            check(root_house==coloc and (coloc is None or coloc in members),"Co-location identity "+str(c.case_id))
            contracted=int(coloc is not None)
            node_houses=[str(v) for v in no.house_id.dropna() if str(v)]
            check(len(no)==n+1-contracted and len(en)==n-contracted and len(node_houses)==n and set(node_houses)==set(members),"Contracted geometry counts "+str(c.case_id))
            check(no.node_id.is_unique and en.branch_id.is_unique and en.base_length_m.gt(0).all(),"Unique positive branches "+str(c.case_id))
            check(set(en.from_node)|set(en.to_node)==set(no.node_id),"Branch endpoints "+str(c.case_id))
            check(abs(float(en.base_length_m.sum())-float(c.total_base_m))<1e-6,"Signed route length "+str(c.case_id))
            terr,lengths,_=make_territory(no,en,1.,"UNIFORM_AAC10",5.)
            check({a["house"] for a in terr.attachments}==set(members),"Geometry mapping")
            geometry.append(dict(house_count=n,site_id=site.site_id,group_id=site.group_id,case_id=c.case_id,topology=c.topology,members=";".join(members),base_route_m=float(sum(lengths.values())),colocated_house=coloc or "",physical_nodes=len(no),physical_branches=len(en),signed_critical_hours=len(h),demand_kwh=float(x[members].sum().sum())))
        labels=["8_homes_H01","8_homes_H02"] if n==8 else [f"{n}_homes"]
        for label in labels:
            pool=cat[cat.case.eq(label)].copy()
            pool=pool.sort_values(["historical_min_annual_total_usd","equipment_id"]).drop_duplicates(["pv_panels","battery_modules","battery_power_dc_kw","inverter_kva"])
            check(len(pool)>0,"Empty eligible historical pool "+label)
            mc=pool.iloc[0]
            for rating in (5.,10.):
                plan.append(dict(run_id=f"{label}_MIN_HIST_COST_PVBESS_{int(rating)}kVA",historical_case=label,site_id=site.site_id,group_id=site.group_id,house_count=n,members=";".join(members),equipment_id=mc.equipment_id,task_key=mc.representative_task_key,source_rating_kva=float(mc.assumed_transformer_kva),transformer_kva=rating,panels=int(mc.pv_panels),battery_modules=int(mc.battery_modules),battery_power_dc_kw=float(mc.battery_power_dc_kw),inverter_kva=float(mc.inverter_kva),loading_pu=float(mc.transformer_loading_screen_pu),historical_cost_usd=float(mc.historical_min_annual_total_usd),historical_ss_pct=float(mc.historical_max_self_sufficiency_pct),equipment_annual_usd=float(mc.historical_equipment_annual_usd),eligible_unique_pool=len(pool)))
    plan=pd.DataFrame(plan);geometry=pd.DataFrame(geometry)
    check(len(plan)==18 and plan.run_id.is_unique and len(geometry)==16 and geometry.site_id.nunique()==8,"Preflight coverage")
    # Keep both N8 historical identities; flag identical physical schedules instead of repeating them.
    keys=["site_id","transformer_kva","panels","battery_modules","battery_power_dc_kw","inverter_kva","loading_pu"]
    plan["physical_dispatch_group"]=plan.groupby(keys,sort=True).ngroup()
    return hashes,plan,geometry

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--repo-root",type=Path,required=True);a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    z=a.parse_args();root=z.repo_root.resolve();out=z.out.resolve()
    check(out.is_relative_to(root/"remote-research") and not out.exists(),"Fresh output")
    hashes,plan,geometry=preflight_inputs(root,z.b1.resolve())
    out.mkdir(parents=True)
    plan.to_csv(out/"plan.csv",index=False);geometry.to_csv(out/"geometry.csv",index=False)
    report=dict(status="B48_GEOMETRY_HARDWARE_PREFLIGHT_ONLY",household_counts=sorted(int(i) for i in plan.house_count.unique()),sites=int(geometry.site_id.nunique()),geometry_pairs=len(geometry)//2,logical_dispatch_candidates=len(plan),distinct_physical_dispatch_groups=int(plan.physical_dispatch_group.nunique()),new_LP_solves=0,new_AC_solves=0,source_hashes=hashes,output_sha256={k:sha((out/k).read_bytes()) for k in ("plan.csv","geometry.csv")},plan=plan.to_dict("records"),geometry=geometry.to_dict("records"),interpretation="Historical candidates seed new exact cohorts, not optimized or physical field mappings. Both N8 historical identities preserved; identical physical dispatch groups may be reused after qualification.")
    write_json(out/"receipt.json",report)
    dest=out.parent/"B48_PREFLIGHT.zip"
    check(not dest.exists(),"Fresh archive")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as f:
        for name in ("plan.csv","geometry.csv","receipt.json"):f.write(out/name,name)
    with zipfile.ZipFile(dest) as f:check(f.testzip() is None,"CRC")
    raw=dest.read_bytes();s=base64.b64encode(raw).decode()
    print("B48_PREFLIGHT_RECEIPT "+json.dumps(report,allow_nan=False),flush=True)
    print("B48_PREFLIGHT_ARCHIVE "+sha(raw)+" "+str(len(raw)),flush=True)
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,c in enumerate(chunks):print(f"B48_PREFLIGHT_CHUNK {i+1}/{len(chunks)} {c}",flush=True)

if __name__=="__main__":main()
