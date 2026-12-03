"""ARCH01: N12 matched 40-panel placement diagnostic, one new annual LP.
No new full-year AC; fixed proportional split is NOT independent site dispatch.
"""
import argparse,base64,io,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged
from case1.workflows import b43_annual_q0_qualification_v1 as q
from case1.workflows import b43_corrective_diagnostics_v1 as d
from case1.workflows import b410_intermediate_annual_v1 as b
from case1.workflows import b48_independent_archive_audit_v1 as audit
from case1.core import ac_point as ac
from case1.core.energy_interface import EnergyModel
ROOT=q.ROOT; check=q.check; sha=q.sha
MEMBERS="H01;H02;H03;H04;H24;H25;H26;H27;H28;H29;H34;H35".split(";")
A="H02 H03 H04 H24 H25 H26".split()
B="H01 H27 H28 H29 H34 H35".split()
PLACEMENTS={"C":("SUPPLY",),"K":("H04","H28"),"HA":("SUPPLY","H04"),"HB":("SUPPLY","H28")}
PINS={
 "D5_T5_STAR_REFERENCE":"ab181334b988d1d8353a9e3f7030ff1db456ad2d39e709d839b4c32129e283e7",
 "D5_T5_STAR_SEVERE":"cf5ea761f4e74a45a738ebaebb9c485450b0254bb19349b993a8de6ca733e062",
 "D5_T5_MST_REFERENCE":"785c5b449413f75a199663591efe4c51d8d0ccbade6911ac82e70f075502ceb8",
 "D5_T5_MST_SEVERE":"b9c0cf0b8610754eb10098f0539b0dad99dc95d2349a37173382b1254efc6c97"}
def transport(out,names,kind):
    path=out/(kind+".zip")
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n in names:z.write(out/n,n)
    with zipfile.ZipFile(path) as z:check(z.testzip() is None,"Archive CRC")
    raw=path.read_bytes();s=base64.b64encode(raw).decode("ascii")
    print("ARCH01_ARCHIVE "+kind+" "+sha(raw)+" "+str(len(raw)),flush=True)
    check(len(s)<=2200000,"Transport cap; artifact retained")
    chunks=[s[i:i+4000] for i in range(0,len(s),4000)]
    for i,c in enumerate(chunks):print(f"ARCH01_CHUNK {kind} {i+1}/{len(chunks)} {c}",flush=True)
def source(b1):
    p=q.planner
    p.digest_file(ROOT,p.REG,"8e047bc63617f8c1a4939c98a5d6921b5885cc5a95177c767695fca6a84c8567")
    reg=p.verify_registry(ROOT)
    for path,h in p.PINNED.items():p.digest_file(ROOT,path,h)
    g=q.tables(b1,p.read_json(ROOT,p.B1,p.PINNED[p.B1]))
    qualified=p.read_json(ROOT,p.STUDY_B+"B48_INDEPENDENT_QUALIFICATION_2026-12-02.json","e8df31efd3a7018180bce6f22200395768a2bde722d18ebfec619323ec23742e")
    check(qualified["status"]=="B48_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS","B48 qualification")
    ex={x["run_id"]:x for x in qualified["cases"]}
    rec,old,points,archive=b.signed_parent(12,5,ex)
    c=rec["configuration"]
    check(c["members"].split(";")==MEMBERS and c["site_id"]=="B_G0329_S1" and c["equipment_id"]=="EC-84f6a468f79bf545e863","Exact cohort")
    check((c["panels"],c["battery_modules"],c["battery_power_dc_kw"],c["inverter_kva"])==(41,8,12,12),"Original hardware")
    q49=p.read_json(ROOT,p.STUDY_B+"B49_INDEPENDENT_QUALIFICATION_2026-12-02.json","bda4417f5eb5430bb533890b28e13088ce3f2f4645d6ce95df4cd7007d5af65e")
    check(q49["status"]=="B49_INDEPENDENT_STORED_EVIDENCE_AUDIT_PASS","B49 qualification")
    expected={x["option"]:x for x in q49["cases"]}
    annual={}
    for opt,h in PINS.items():
        raw=(q.STUDY/"outputs/b49_2026-12-02"/(opt+"_B49_ANNUAL.zip")).read_bytes()
        check(sha(raw)==h==expected[opt]["archive_sha256"],"B49 archive")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(z.testzip() is None,"B49 CRC")
            rr=json.loads(z.read("receipt.json"));cfg=json.loads(z.read("configuration.json"))
            for k,v in rr["output_sha256"].items():check(sha(z.read(k))==v,"B49 member")
            rows=pd.read_csv(io.BytesIO(z.read("annual_hourly.csv")))
        check(len(rows)==8760 and rows.hour_index.tolist()==list(range(8760)) and rows.converged.all(),"Original annual rows")
        check(cfg["site_id"]==c["site_id"] and cfg["members"]==c["members"] and cfg["trajectory_sha256"]==rec["summary"]["trajectory_sha256"],"B49 trajectory identity")
        annual[opt]=rows
    raw=pd.DataFrame(audit.text_source(audit.BASE/"household_profiles_2025_excel_35.csv","74a66b2795769e564a41e859fab665fc3db65ae81dfdfc53e1addf6aa459dd8c"))
    mapping=audit.text_source(audit.BASE/"fixed_house_to_profile_map.csv","81b736a29a1b2b3921663b58a267d8217d45e630881d215a182df7454e3471f9")
    pv=pd.DataFrame(audit.text_source(q.STUDY/"inputs/pv_availability_2025.csv","9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741"))
    clock=pd.date_range("2025-01-01",periods=8760,freq="h")
    check(pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).equals(clock) and pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).equals(clock) and pd.DatetimeIndex(pd.to_datetime(old.timestamp_lst)).equals(clock),"Clock")
    profiles=pd.DataFrame({r["house"]:raw[r["profile_column"]].astype(float).to_numpy() for r in mapping},index=clock)[MEMBERS]
    y=pd.Series(pv.pv_dc_kw_per_kwp.astype(float).to_numpy(),index=clock)
    check(set(A).isdisjoint(B) and sorted(A+B)==MEMBERS and np.allclose(profiles.sum(),1898,atol=1e-7,rtol=0),"Group identity")
    check(np.allclose(profiles.sum(axis=1),old.demand_kw,atol=1e-8,rtol=0) and np.allclose(y*41*.435,old.pv_dc_available_kw,atol=1e-8,rtol=0),"Original demand/PV")
    roster=g["group_roster"];check(sorted(roster[roster.group_id.eq("B_G0329")].house_id)==MEMBERS,"B1 roster")
    e=g["network_branches"];e=e[e.case_id.eq("B_G0329_S1_MST")]
    roots=e[e.from_node.eq("SUPPLY")]
    check(len(roots)==2 and {r.to_node:set(r.downstream_house_ids.split(";")) for r in roots.itertuples()}=={"H26":set(A),"H28":set(B)},"Signed MST root branches")
    return g,profiles,y,old,points,annual,archive,reg
def network(g,top,rf,placement):
    case="B_G0329_S1_"+top
    no=g["network_nodes"];no=no[no.case_id.eq(case)]
    en=g["network_branches"];en=en[en.case_id.eq(case)]
    terr,lengths,_=q.make_territory(no,en,rf,"UNIFORM_AAC10",5)
    net,meta=q.net_for(terr,no,"head")
    check(set(meta["loads"])==set(MEMBERS) and len(net.sgen)==1,"Exact baseline graph")
    root=meta["inv_bus"]; sites=[root if h=="SUPPLY" else meta["buses"]["HOUSE_"+h] for h in placement]
    net.sgen.at[meta["inv"],"bus"]=sites[0];meta["inv_bus"]=sites[0]
    second=None
    if len(sites)==2:second=pp.create_sgen(net,sites[1],p_mw=0.,q_mvar=0.,name="ARCH01_SECOND")
    return net,meta,second,sites,float(sum(lengths.values()))
def solve(net,meta,second,sites,values,pf,p):
    check(p>=0 and np.isfinite(p),"Aggregate P")
    # Keep historical balanced-equivalent scaling and Q0. No second PCC.
    first=p if second is None else p/2
    houses,gross=ac.inject(net,meta,values,pf,first,0.,exact_cohort=True)
    if second is not None:
        net.sgen.at[second,"p_mw"]=(p-first)*ac.ROOT_FACTOR/1000.
        net.sgen.at[second,"q_mvar"]=0.
    try:pp.runpp(net,**ac.SOLVER)
    except LoadflowNotConverged:return dict(converged=False,all_lv_pass=False,q_kvar=0.)
    check(bool(net.converged),"Convergence flag")
    m=ac.extract(net,meta,houses,gross,p,0.)
    x=ac.legacy_b(m,ac.B42,0.)
    x.update(site1_voltage_pu=float(net.res_bus.at[sites[0],"vm_pu"]),
             site2_voltage_pu=None if second is None else float(net.res_bus.at[sites[1],"vm_pu"]),
             feeder_loss_kw=float(net.res_line.pl_mw.sum())*1000./ac.ROOT_FACTOR,
             transformer_loss_kw=float(net.res_trafo.pl_mw.sum())*1000./ac.ROOT_FACTOR,
             min_voltage_house=m.min_house)
    check(abs(x["feeder_loss_kw"]+x["transformer_loss_kw"]-m.loss_kw)<1e-8,"Component loss balance")
    return x
def run(b1,out):
    out=d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    g,profiles,pv,old,points,annual,archive,reg=source(b1)
    energy=EnergyModel(ROOT);m=energy.model
    check((m.PANEL_KW,m.ETA_INV,m.ETA_BAT)==(.435,.95,np.sqrt(.95)),"Historical constants")
    check(6. in m.INVERTER_CHOICES_KVA and 12. in m.INVERTER_CHOICES_KVA and 20*m.PANEL_KW<=1.5*6 and 21*m.PANEL_KW>1.5*6,"Integer PV gate")
    check(6<=m.INVERTER_BATTERY_PORT_KW[6.] and 12<=m.INVERTER_BATTERY_PORT_KW[12.] and 6<=4*2.24,"Port and bank gate")
    conditions=[("REFERENCE",.98,1.),("SEVERE",.95,1.6)]
    regress=0;worst=0.;geom=[]
    for top in ("STAR","MST"):
        for cond,pf,rf in conditions:
            oldac=annual[f"D5_T5_{top}_{cond}"]
            sample=points[points.topology.eq(top)&points.condition.eq(cond)]
            check(len(sample)>0,"Signed samples")
            ids=sorted({int(sample.hour_index.min()),int(sample.hour_index.max()),int(oldac.min_lv_voltage_pu.idxmin()),int(oldac.trafo_loading_pct.idxmax())})
            one=network(g,top,rf,("SUPPLY",))
            two=network(g,top,rf,("SUPPLY","SUPPLY"))
            geom.append(dict(topology=top,condition=cond,route_m=one[-1],original_archive=PINS[f"D5_T5_{top}_{cond}"]))
            for i in ids:
                p=float(old.inverter_ac_kw.iloc[i]);p=max(0.,p)
                v=profiles.iloc[i]
                for net,meta,second,sites,_ in (one,two):
                    r=solve(net,meta,second,sites,v,pf,p);d.compare_baseline(r,oldac.iloc[i]);regress+=1
                    worst=max(worst,max(abs(r[k]-float(oldac.iloc[i][k])) for k in q.MET+["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]))
    # Gate complete before any new LP.
    pre=dict(status="ARCH01_SIGNED_MULTISITE_REGRESSION_PASS",regressions=regress,max_abs_metric_delta=worst,
             original_archive_sha256=archive,original_annual_sha256=PINS,geometry=geom,groups={"A":A,"B":B},core_sources=reg["core_sources"],new_LP=0)
    d.json_new(out/"preflight.json",pre);print("ARCH01_PREFLIGHT "+json.dumps(pre,allow_nan=False),flush=True)
    demand=profiles.sum(axis=1)
    hw=energy.fixed_module.Hardware(40,8,12.,12.,5.,.9,.98,"zero",0.,0.)
    cfg=dict(architecture=PLACEMENTS,panels=40,battery_modules=8,battery_power_dc_kw=12.,inverter_kva=12.,transformer_kva=5.,energy_pf=.98,loading_pu=.9,physical_soc_min=.20,
             allocation="Central aggregate optimized; split every DC, AC and SOC trajectory by exactly 0.5 for two identical banks. Shared AC pool, no separate PCC or independent optimizer.",
             geometry_basis="signed B1 same graph, UNIFORM_AAC10",original_reference_panels=41,original_trajectory_sha256=sha((audit.DATA/"12_homes_MIN_HIST_COST_PVBESS_5kVA.zip").read_bytes()),
             source_hashes=energy.source_hashes,workflow_sha256=sha(Path(__file__).read_bytes()))
    d.json_new(out/"configuration.json",cfg)
    try:t,s=energy.fixed(hw,demand,pv,None,.20)
    except RuntimeError as err:
        if "infeasible" not in str(err).lower():raise
        r=dict(status="ARCH01_CENTRAL_40P_LP_INFEASIBLE",reason=str(err),new_LP_attempts=1,new_AC_solves=regress)
        d.json_new(out/"receipt.json",r);print("ARCH01_RECEIPT "+json.dumps(r),flush=True);transport(out,["preflight.json","configuration.json","receipt.json"],"ARCH01_INFEASIBLE");return
    t.index.name="timestamp_lst"
    energy.validate_annual(t,demand,hw,.20,"ARCH01 central")
    def validate_split(x):
        dc=x.pv_dc_generated_kw+x.battery_discharge_dc_kw-x.battery_charge_dc_kw-x.inverter_ac_kw/m.ETA_INV
        soc=x.battery_soc_usable_kwh.to_numpy(float)
        bal=soc-np.roll(soc,1)-m.ETA_BAT*x.battery_charge_dc_kw.to_numpy(float)+x.battery_discharge_dc_kw.to_numpy(float)/m.ETA_BAT
        check(dc.abs().max()<1e-5 and np.abs(bal).max()<1e-5,"DC and cyclic SOC balance")
        check(x.battery_charge_dc_kw.max()<=6+1e-6 and (x.battery_discharge_dc_kw/m.ETA_BAT).max()<=6+1e-6 and x.inverter_ac_kw.max()<=6+1e-6,"Per-site port")
        check(soc.min()>=energy.fixed_module.physical_soc_floor_usable_kwh(4,.2)-1e-6 and soc.max()<=4*m.BATTERY_USABLE_KWH+1e-6,"Per-site SOC")
        check(np.allclose(x.pv_dc_available_kw,20*m.PANEL_KW*pv,atol=1e-8,rtol=0),"Per-site PV")
    split=t[["pv_dc_generated_kw","pv_dc_available_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","battery_soc_usable_kwh","curtailed_pv_dc_kw"]]/2
    validate_split(split)
    q.write_new(out/"energy_hourly.csv",t.to_csv(index=True,float_format="%.10f").encode())
    stored=pd.read_csv(out/"energy_hourly.csv");energy.validate_annual(stored,demand,hw,.20,"ARCH01 persisted")
    split.index.name="timestamp_lst";q.write_new(out/"per_site_proportional.csv",split.to_csv(index=True,float_format="%.10f").encode())
    # Annual proportional schedule is exactly known, not separately optimized.
    er=dict(status="ARCH01_CENTRAL_40P_LP_AND_SPLIT_VALIDATED",rows=8760,per_site_rows=8760,annual_demand_kwh=float(demand.sum()),annual_import_kwh=float(t.grid_import_kw.sum()),self_sufficiency_pct=float(100*(1-t.grid_import_kw.sum()/demand.sum())),
            curtailment_dc_kwh=float(t.curtailed_pv_dc_kw.sum()),physical_window_efc=float(t.battery_discharge_dc_kw.sum()/m.ETA_BAT/(8*4.096)),annual_equipment_usd=float(s["annual_equipment_usd"]),annual_energy_equipment_usd=float(s["annual_total_usd"]),
            original_41p_import_kwh=float(old.grid_import_kw.sum()),group_A_net_surplus_hours=int((split.inverter_ac_kw>profiles[A].sum(axis=1)+1e-7).sum()),group_B_net_surplus_hours=int((split.inverter_ac_kw>profiles[B].sum(axis=1)+1e-7).sum()),
            output_sha256={k:sha((out/k).read_bytes()) for k in ("energy_hourly.csv","per_site_proportional.csv","configuration.json","preflight.json")})
    d.json_new(out/"energy_receipt.json",er);print("ARCH01_ENERGY "+json.dumps(er,allow_nan=False),flush=True)
    transport(out,["energy_hourly.csv","per_site_proportional.csv","configuration.json","preflight.json","energy_receipt.json"],"ARCH01_ENERGY")
    # Shared sample set: all original signed sample hours, plus new extrema and original annual extrema.
    ids=set(int(v) for v in points.hour_index)
    for z in (demand,t.inverter_ac_kw,t.grid_import_kw,t.pcc_kva_proxy,t.pv_dc_available_kw,t.battery_soc_usable_kwh,t.curtailed_pv_dc_kw,profiles[A].sum(axis=1),profiles[B].sum(axis=1)):
        ids.update((int(np.argmax(z.to_numpy())),int(np.argmin(z.to_numpy()))))
    for f in annual.values():
        for k in ("min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct","line_loading_pct"):
            ids.update((int(f[k].idxmin()),int(f[k].idxmax())))
    ids=sorted(ids);check(len(ids)<=150,"Bounded sample set")
    rows=[];stats=[]
    for top in ("STAR","MST"):
        for cond,pf,rf in conditions:
            for label,place in PLACEMENTS.items():
                net,meta,second,sites,length=network(g,top,rf,place)
                rs=[]
                for i in ids:
                    p=max(0.,float(stored.inverter_ac_kw.iloc[i]))
                    check(p<=min(12.,float(demand.iloc[i]))+1e-6,"Gross bound")
                    z=solve(net,meta,second,sites,profiles.iloc[i],pf,p)
                    rs.append(dict(topology=top,condition=cond,architecture=label,hour_index=i,timestamp=str(t.index[i]),route_m=length,gross_kw=float(demand.iloc[i]),total_p_kw=p,site1_p_kw=p if second is None else p/2,site2_p_kw=0. if second is None else p/2,**z))
                rows.extend(rs);f=pd.DataFrame(rs);ok=f[f.converged]
                stats.append(dict(topology=top,condition=cond,architecture=label,points=len(f),converged=int(f.converged.sum()),passed=int(f.all_lv_pass.sum()),
                                  min_lv_voltage_pu=None if ok.empty else float(ok.min_lv_voltage_pu.min()),max_lv_voltage_pu=None if ok.empty else float(ok.max_lv_voltage_pu.max()),
                                  peak_trafo_pct=None if ok.empty else float(ok.trafo_loading_pct.max()),peak_line_pct=None if ok.empty else float(ok.line_loading_pct.max())))
                print(f"ARCH01_PROGRESS {top} {cond} {label}: {len(f)} points",flush=True)
    f=pd.DataFrame(rows)
    check(len(f)==16*len(ids) and not f.duplicated(["topology","condition","architecture","hour_index"]).any(),"Matched sample matrix")
    check(f.groupby(["topology","condition","hour_index"]).total_p_kw.nunique().eq(1).all(),"Matched P")
    q.write_new(out/"sampled_ac.csv",f.to_csv(index=False).encode())
    q.write_new(out/"sample_summary.csv",pd.DataFrame(stats).to_csv(index=False).encode())
    receipt=dict(status="ARCH01_MATCHED_PLACEMENT_SAMPLED_ONLY",new_LP_attempts=1,preflight_AC_solves=regress,new_sampled_AC_solves=len(f),annual_AC_solves=0,distinct_hours=len(ids),cases=stats,energy=er,
                 output_sha256={k:sha((out/k).read_bytes()) for k in ("configuration.json","preflight.json","energy_receipt.json","sampled_ac.csv","sample_summary.csv")},
                 limitation="Not independently qualified; proportional common-PCC placement, no separate site schedules or annual AC or verified islanding; energy model ignores AC loss feedback.")
    d.json_new(out/"receipt.json",receipt);print("ARCH01_RECEIPT "+json.dumps(receipt,allow_nan=False),flush=True)
    transport(out,["configuration.json","preflight.json","energy_receipt.json","sampled_ac.csv","sample_summary.csv","receipt.json"],"ARCH01_SAMPLED")
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--b1",type=Path,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.b1.resolve(),x.out.resolve())
