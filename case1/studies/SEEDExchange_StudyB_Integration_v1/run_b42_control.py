"""B4.2 bounded matched fixed-P control pilot; no LP or annual AC.
Original Q(U) and coordinated Q search are reused; strict all-LV and PCC
conditions are checked from actual converged AC points, not controller score.
"""
import argparse, base64, json, math, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
from pandapower.auxiliary import LoadflowNotConverged
from run_b41_placement import HERE, BASE, KEY, DIMS, net_for, evaluate, verify, tables, read_archive, make_territory, check, sha
from run_b4_exact_cohort_pilot import ROOT_FACTOR, ENGINE, PV, guard
from qualify_and_plot_b4 import load
from hil_voltvar import HILParams, capability_kvar, q_command, solve_q
from coordinated_q_control import ACLimits, ACPoint, choose_q, score
from corridors import q_ratio_at_hour

PLACES=("head","middle","end")
RATIOS=(.25,.48)
LIMIT=ACLimits(.95,1.05,100.,100.)
LAYOUT="UNIFORM_AAC10"
METRICS=("min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw","balance_residual_kw")
def inputs(root,b1):
    verify(root);read_archive()
    guard(ENGINE/"hil_voltvar.py","9a63bd182b7c1ac29e15afdfbe7fe6f67d5402a9ad655b6dcd8a4bddefe70b5c")
    guard(ENGINE/"coordinated_q_control.py","10560af0fedfa9a92f72621ac775273be59eca0493fdf2eed4b4ec8d26504325")
    guard(PV,"9e6d552c56cdefcc35c0f158558e1c93b09115ec3098d6d488408bcb89bff741")
    r1=json.loads((HERE/"B1_RUN_3124217129_RECEIPT.json").read_text(encoding="utf-8"))
    g=tables(b1,r1)
    r4=json.loads((HERE/"B4_RUN_3127281806_RECEIPT.json").read_text(encoding="utf-8"))
    r41=json.loads((HERE/"B41_RUN_3129092070_RECEIPT.json").read_text(encoding="utf-8"))
    check(r41["report"]["source_sha256"]==r4["archive"]["sha256"],"archive linkage")
    z=load(HERE/"outputs/b4_2026-11-28/B4_COMPACT.zip",r4["archive"]["sha256"],r4["report"])
    t=load(HERE/"outputs/b41_2026-11-29/B41_COMPACT.zip",r41["archive"]["sha256"],r41["report"])["placement_points.csv"]
    h=z["sampled_ac.csv"]
    check(len(h)==5432 and len(t)==10864 and h.converged.all() and t.converged.all(),"baseline coverage")
    check(not h.duplicated(KEY).any() and not t.duplicated(KEY+["placement"]).any(),"unique baseline keys")
    h=h.copy();h["placement"]="head"
    # The archived head only has household extrema; fresh Q0 replay adds all-LV extrema.
    h["min_lv_voltage_pu"]=h.min_voltage_pu;h["max_lv_voltage_pu"]=h.max_voltage_pu
    h["all_lv_pass"]=h.screen_pass
    full=pd.concat([h,t],ignore_index=True)
    check(full.groupby(KEY).placement.nunique().eq(3).all(),"placement parity")
    raw=pd.read_csv(root/(BASE+"household_profiles_2025_excel_35.csv"))
    m=pd.read_csv(root/(BASE+"fixed_house_to_profile_map.csv"))
    profiles=pd.DataFrame({r.house:raw[r.profile_column] for r in m.itertuples()})
    pv=pd.read_csv(PV)
    clock=pd.DatetimeIndex(pd.to_datetime(raw.timestamp)).as_unit("ns")
    pvclock=pd.DatetimeIndex(pd.to_datetime(pv.timestamp_lst)).as_unit("ns")
    check(clock.equals(pvclock) and clock.equals(pd.date_range("2025-01-01",periods=8760,freq="h")),"clock")
    check(profiles.shape==(8760,35) and np.allclose(profiles.sum(),1898,atol=1e-7,rtol=0),"profiles")
    pvy=pv.pv_dc_kw_per_kwp.to_numpy(float)
    check(np.isfinite(pvy).all() and (pvy>=0).all(),"PV availability")
    plan=z["plan.csv"].set_index("run_id")
    return g,full,plan,profiles,clock,pvy,r4,r41

def canonicalize_inputs(t):
    numeric=["inverter_p_kw","gross_kw","pf","route_factor"]
    labels=["timestamp","topology","site_id"]
    head=t[t.placement.eq("head")].set_index("hour_index")
    check(head.index.is_unique and len(head)*3==len(t),"canonical head coverage")
    check(set(t.hour_index)==set(head.index),"canonical hour coverage")
    check(not t.duplicated(["hour_index","placement"]).any(),"canonical placement keys")
    t=t.copy()
    delta={}
    for c in numeric:
        ref=t.hour_index.map(head[c]).to_numpy(float)
        val=t[c].to_numpy(float)
        check(np.isfinite(ref).all() and np.isfinite(val).all(),"source finite "+c)
        d=float(np.max(np.abs(val-ref)))
        check(d<=1e-10,"source parity "+c+" max delta "+str(d))
        delta[c]=d
        t[c]=ref
    for c in labels:
        ref=t.hour_index.map(head[c])
        check(t[c].equals(ref),"source parity "+c)
    return t,delta

def select(full,plan,pvy):
    records=[];max_delta={}
    group=full[full.layout.eq(LAYOUT)].groupby(DIMS,sort=True)
    check(len(group)==72,"72 matched configurations")
    for k,t in group:
        pr=plan.loc[k[0]]
        check(t.groupby("hour_index").placement.nunique().eq(3).all(),"paired source hours")
        # Match against the signed B4 HEAD row, retaining the already-qualified
        # B4.1 absolute floating-point parity tolerance (no relative tolerance).
        t,delta=canonicalize_inputs(t)
        for c,d in delta.items():max_delta[c]=max(max_delta.get(c,0.),d)
        u=t.groupby("hour_index").agg(p=("inverter_p_kw","first"),gross=("gross_kw","first"),
               low=("min_lv_voltage_pu","min"),high=("max_lv_voltage_pu","max"),all_pass=("all_lv_pass","all")).reset_index()
        u["pv_avail"]=pvy[u.hour_index.to_numpy(int)]*float(pr.panels)*.435
        day=u[u.pv_avail.gt(1e-6)]
        night=u[u.pv_avail.le(1e-6)]
        chosen={}
        def pick(frame,col,ascending,label):
            if not frame.empty:
                i=int(frame.sort_values([col,"hour_index"],ascending=[ascending,True]).iloc[0].hour_index)
                chosen.setdefault(i,set()).add(label)
        pick(day,"high",False,"DAY_MAX_V")
        pick(day,"low",True,"DAY_MIN_V")
        pick(day[day.all_pass],"p",False,"DAY_ALL_PASS_MAX_P")
        pick(night,"gross",False,"ZERO_SOLAR_MAX_GROSS")
        # A configuration without any all-pass day is retained, not substituted with a fake pass.
        check(chosen,"empty control selection")
        for i,rs in sorted(chosen.items()):
            v=t[t.hour_index.eq(i)].iloc[0]
            records.append(dict(zip(DIMS,k))|dict(hour_index=i,topology=v.topology,site_id=v.site_id,
                  house_count=int(pr.house_count),timestamp=v.timestamp,pf=float(v.pf),route_factor=float(v.route_factor),
                  gross_kw=float(v.gross_kw),inverter_p_kw=float(v.inverter_p_kw),inverter_kva=float(pr.inverter_kva),
                  pv_dc_available_kw=float(pvy[i]*float(pr.panels)*.435),reasons=";".join(sorted(rs))))
    q=pd.DataFrame(records)
    check(not q.duplicated(KEY).any() and len(q)<=288,"bounded plan")
    print("B42_INPUT_PARITY_JSON "+json.dumps(max_delta,sort_keys=True),flush=True)
    return q

def strict(vlo,vhi,tr,li,pcc):
    return bool(vlo>=.95-1e-8 and vhi<=1.05+1e-8 and tr<=100+1e-6 and li<=100+1e-6 and pcc>=-1e-6)

def measure(net,meta,values,pf,p,q):
    for h,i in meta["loads"].items():
        v=float(values[h])*ROOT_FACTOR/1000
        net.load.at[i,"p_mw"]=v
        net.load.at[i,"q_mvar"]=v*math.tan(math.acos(pf))
    net.sgen.at[meta["inv"],"p_mw"]=p*ROOT_FACTOR/1000
    net.sgen.at[meta["inv"],"q_mvar"]=q*ROOT_FACTOR/1000
    try:
        pp.runpp(net,algorithm="bfsw",init="flat",calculate_voltage_angles=False,max_iteration=75,tolerance_mva=1e-8)
    except LoadflowNotConverged:
        return dict(converged=False,all_lv_pass=False,q_kvar=float(q))
    vs=net.res_bus.loc[list(meta["buses"].values()),"vm_pu"].astype(float)
    hvs=net.res_bus.loc[[meta["buses"]["HOUSE_"+h] for h in meta["loads"]],"vm_pu"].astype(float)
    tr=float(net.res_trafo.at[meta["trafo"],"loading_percent"])
    li=float(net.res_line.loc[meta["line_ids"],"loading_percent"].max())
    pcc=float(net.res_ext_grid.p_mw.sum())*1000/ROOT_FACTOR
    qcc=float(net.res_ext_grid.q_mvar.sum())*1000/ROOT_FACTOR
    loss=float(net.res_line.pl_mw.sum()+net.res_trafo.pl_mw.sum())*1000/ROOT_FACTOR
    res=pcc-float(sum(values[h] for h in meta["loads"]))+p-loss
    invv=float(net.res_bus.at[meta["inv_bus"],"vm_pu"])
    check(np.isfinite([*vs,*hvs,tr,li,pcc,qcc,loss,res,invv]).all() and abs(res)<.002,"AC balance/finite")
    low,high=float(vs.min()),float(vs.max())
    return dict(converged=True,q_kvar=float(q),all_lv_pass=strict(low,high,tr,li,pcc),
      screen_pass=strict(float(hvs.min()),float(hvs.max()),tr,li,pcc),min_voltage_pu=float(hvs.min()),max_voltage_pu=float(hvs.max()),
      min_lv_voltage_pu=low,max_lv_voltage_pu=high,inverter_voltage_pu=invv,trafo_loading_pct=tr,line_loading_pct=li,
      pcc_p_kw=pcc,pcc_q_kvar=qcc,loss_kw=loss,balance_residual_kw=res)

def point(a):
    return ACPoint(a["q_kvar"],a["min_lv_voltage_pu"],a["max_lv_voltage_pu"],a["trafo_loading_pct"],a["line_loading_pct"],a["loss_kw"],math.hypot(a["pcc_p_kw"],a["pcc_q_kvar"]))

class ProbeNonconverged(Exception):
    pass

def control(net,meta,values,pf,p,s,pv,ratio,baseline):
    # Existing run_coordinated_q default: installed AC active rating = S_kVA
    # only as an explicit historical unity-PF rating proxy, not PV DC kWp/vendor rating.
    active_rating=s
    eff=q_ratio_at_hour(pv,ratio,False)
    hp=HILParams(q_ratio=eff)
    cap=capability_kvar(p,s,active_rating,hp)
    if cap<1e-9:
        status="ZERO_SOLAR_Q_OFF" if eff==0 else "ZERO_CAPABILITY"
        return [(policy,baseline.copy(),status,0,0.,0.,True) for policy in ("LOCAL_VOLT_VAR","COORDINATED_Q")],[],cap
    cache={0.:baseline.copy()}; attempts=[]
    def get(q):
        q=float(q);k=round(q,11)
        check(abs(q)<=cap+1e-7 and p*p+q*q<=s*s+1e-6,"Q capability")
        if k not in cache:
            cache[k]=measure(net,meta,values,pf,p,q);attempts.append(cache[k])
        return cache[k]
    # Reset exact fixed load and inverter P/Q before original local controller.
    get(0.)
    # The prior baseline call set P/load; measure can have been used by previous ratio.
    # solve_q itself resets Q and leaves P/load unchanged.
    iters=0;req=0.;local_status="LOCAL_SETTLED";local=None
    try:
        req,_,iters=solve_q(net,meta["inv"],meta["inv_bus"],p,s,active_rating,"volt_var",hp,ROOT_FACTOR,tolerance_kvar=.001)
        local=get(req)
        if not local["converged"]:
            local_status="LOCAL_AC_NONCONVERGED"
        elif abs(q_command(local["inverter_voltage_pu"],p,s,active_rating,params=hp)-req)>.003+1e-8:
            local_status="LOCAL_RESIDUAL_NOT_SETTLED"
    except LoadflowNotConverged:
        local_status="LOCAL_AC_NONCONVERGED"
    except RuntimeError as e:
        if "Volt-Var solver failed to settle" not in str(e):
            raise
        local_status="LOCAL_NOT_SETTLED"
    if local is None:local=dict(converged=False,all_lv_pass=False,q_kvar=None)
    local_ok=local_status=="LOCAL_SETTLED"
    if not local_ok:
        # Preserve physical classification separately from controller settlement.
        req=0.
    req=float(req)
    def adapter(q):
        a=get(q)
        if not a["converged"]:raise ProbeNonconverged()
        return point(a)
    search_complete=True
    try:
        choose_q(adapter,cap,req,LIMIT,grid_points=11,refine=1)
    except ProbeNonconverged:
        search_complete=False
        # The original search stops on a nonconvergent probe. Continue remaining
        # initial grid points explicitly, retaining actual converged/nonconverged outcomes.
        for q in np.linspace(-cap,cap,11):get(float(q))
    valid=[a for a in cache.values() if a["converged"]]
    check(valid,"baseline convergence")
    # Original score only ranks the actual points; strict all-LV + zero export
    # overrides its looser feasibility tolerance and missing reverse-export test.
    win=min(valid,key=lambda a:(not a["all_lv_pass"],score(point(a),LIMIT,req,cap),abs(a["q_kvar"])))
    status=("SAMPLED_Q_FEASIBLE" if win["all_lv_pass"] else "NO_SAMPLED_Q_FEASIBLE")
    if not search_complete:status+="_GRID_FALLBACK"
    check(not baseline["all_lv_pass"] or win["all_lv_pass"],"coordinated search must retain Q0 pass")
    return [("LOCAL_VOLT_VAR",local,local_status,iters,req,float(len(attempts)),local_ok),
            ("COORDINATED_Q",win,status,0,req,float(len(attempts)),search_complete)],attempts,cap

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--repo-root",type=Path,default=Path("."))
    a.add_argument("--b1",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    a.add_argument("--preflight-only",action="store_true")
    a.add_argument("--plan",type=Path)
    x=a.parse_args()
    g,full,hw,profiles,clock,pvy,r4,r41=inputs(x.repo_root.resolve(),x.b1)
    pl=select(full,hw,pvy)
    if x.plan:check(pl.to_csv(index=False).replace("\r\n","\n")==x.plan.read_text(encoding="utf-8"),"preflight plan drift")
    x.out.mkdir(parents=True,exist_ok=False)
    pl.to_csv(x.out/"plan.csv",index=False)
    rows=[];probes=[];seen=set();baseline_count=0
    source=full.set_index(KEY+["placement"])
    for k,t in pl.groupby(DIMS,sort=True):
        run,cid,cond,layout,kva=k;pr=hw.loc[run];members=pr.members.split(";")
        stratum=(str(t.topology.iloc[0]),cond)
        if x.preflight_only and stratum in seen:continue
        seen.add(stratum)
        if x.preflight_only:
            t=t.sort_values(["pv_dc_available_kw","inverter_p_kw","hour_index"],ascending=[False,False,True]).iloc[:1]
        no=g["network_nodes"];no=no[no.case_id.eq(cid)]
        en=g["network_branches"];en=en[en.case_id.eq(cid)]
        terr,_,_=make_territory(no,en,float(t.route_factor.iloc[0]),layout,float(kva))
        for place in PLACES:
            net,meta=net_for(terr,no,place);check(set(meta["loads"])==set(members),"members")
            for r in t.itertuples():
                i=int(r.hour_index);p=float(r.inverter_p_kw);s=float(r.inverter_kva);vals=profiles.iloc[i]
                check(abs(float(vals[members].sum())-r.gross_kw)<1e-8 and clock[i]==pd.Timestamp(r.timestamp),"exact load/time")
                base=measure(net,meta,vals,float(r.pf),p,0.)
                check(base["converged"],"Q0 regression convergence")
                orig=source.loc[(*k,i,place)]
                for col in METRICS:check(abs(base[col]-float(orig[col]))<1e-7,"Q0 regression "+col)
                check(base["screen_pass"]==bool(orig.screen_pass),"Q0 classification")
                if place!="head":
                    for c in ["min_lv_voltage_pu","max_lv_voltage_pu","inverter_voltage_pu"]:
                        check(abs(base[c]-float(orig[c]))<1e-7,"remote regression "+c)
                    check(base["all_lv_pass"]==bool(orig.all_lv_pass),"remote all-LV parity")
                baseline_count+=1
                info={c:getattr(r,c) for c in pl.columns}|dict(placement=place)
                rows.append(info|dict(policy="Q0",q_ratio=0.,q_capability_kvar=0.,controller_status="Q0_REPLAY",local_iterations=0,q_request_kvar=0.,unique_search_probes=0,controller_complete=True,baseline_all_lv_pass=base["all_lv_pass"],policy_pass=base["all_lv_pass"],**base))
                for ratio in RATIOS:
                    rr,ppoints,cap=control(net,meta,vals,float(r.pf),p,s,float(r.pv_dc_available_kw),ratio,base)
                    for pol,v,status,iters,req,n,complete in rr:
                        rows.append(info|dict(policy=pol,q_ratio=ratio,q_capability_kvar=cap,controller_status=status,local_iterations=iters,q_request_kvar=req,unique_search_probes=int(n),controller_complete=complete,baseline_all_lv_pass=base["all_lv_pass"],policy_pass=bool(v["all_lv_pass"] and (pol!="LOCAL_VOLT_VAR" or complete)),**v))
                    for v in ppoints:probes.append(info|dict(q_ratio=ratio,**v))
        if x.preflight_only and len(seen)==4:break
        print("B42_CONFIG_PROGRESS "+json.dumps(dict(run=run,case=cid,condition=cond,baseline_count=baseline_count)),flush=True)
    df=pd.DataFrame(rows);probe=pd.DataFrame(probes)
    expected=12 if x.preflight_only else len(pl)*3
    check(baseline_count==expected and len(df)==expected*5,"result coverage")
    check(not df.duplicated(KEY+["placement","policy","q_ratio"]).any(),"logical keys")
    check(df.loc[df.pv_dc_available_kw.le(1e-6),"q_kvar"].abs().le(1e-9).all(),"night Q off")
    measured=df[df.q_kvar.notna()]
    check(((measured.inverter_p_kw**2+measured.q_kvar**2)<=measured.inverter_kva**2+1e-6).all(),"S circle")
    check((measured.q_kvar.abs()<=measured.q_capability_kvar+1e-7).all(),"ratio cap")
    check((~df.policy_pass|df.all_lv_pass).all(),"policy physical feasibility")
    df["outcome"]=np.select([df.baseline_all_lv_pass&df.policy_pass,~df.baseline_all_lv_pass&df.policy_pass,df.baseline_all_lv_pass&~df.policy_pass],["BOTH_PASS","RESCUED","LOST"],default="NEITHER")
    summary=df.groupby(["topology","condition","placement","policy","q_ratio"]).agg(points=("all_lv_pass","size"),passes=("policy_pass","sum"),electrical_passes=("all_lv_pass","sum"),converged=("converged","sum"),controller_complete=("controller_complete","sum")).reset_index()
    outcomes=df.groupby(["topology","condition","placement","policy","q_ratio","outcome"]).size().rename("points").reset_index()
    for name,obj in [("control_points",df),("control_summary",summary),("paired_outcomes",outcomes),("q_probes",probe)]:
        obj.to_csv(x.out/(name+".csv"),index=False)
    report=dict(status="B42_PREFLIGHT_PASS" if x.preflight_only else "COMPLETE_B42_SAMPLED_CONTROL",
        source_b4=r4["archive"]["sha256"],source_b41=r41["archive"]["sha256"],planned_matched_hours=len(pl),
        baseline_replays=baseline_count,logical_policy_points=len(df),recorded_nonzero_probe_attempts=len(probe),
        new_LP_solves=0,new_annual_AC_solves=0,ratios=list(RATIOS),grid_points=11,refine=1,
        summary=summary.to_dict("records"),outcomes=outcomes.to_dict("records"),
        output_hashes={f.name:sha(f.read_bytes()) for f in x.out.glob("*.csv")})
    (x.out/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("B42_REPORT_JSON "+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    if not x.preflight_only:
        archive=x.out/"B42_COMPACT.zip"
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for n in ["plan.csv","control_points.csv","control_summary.csv","paired_outcomes.csv","manifest.json"]:z.write(x.out/n,n)
        b=archive.read_bytes();print("B42_ARCHIVE_JSON "+json.dumps(dict(size=len(b),sha256=sha(b))),flush=True)
        if len(b)<=2200000:
            s=base64.b64encode(b).decode();n=(len(s)+3999)//4000
            for i in range(n):print(f"B42_SOURCE_BYTES|{i}|{n}|"+s[i*4000:(i+1)*4000],flush=True)

if __name__=="__main__":main()
