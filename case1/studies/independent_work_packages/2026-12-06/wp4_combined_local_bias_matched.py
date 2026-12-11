"""WP4.6b.7 matched physical uncertainty; qualified M2 fallback law, separate M1/M3 signed evidence and chronological SOC."""
from __future__ import annotations
import io, json, os, sys, math
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,raw,reference,prepare
from wp2_retained_dispatch import metrics,load_existing_pypsa_model,bounds,ENERGY,EXTRA,CLOCK,validate_models
from wp2_retention_cross_annual import strict,subset,CLOCK_STR
from wp2_retention_network_causal import decision,selftest,RESERVE
from wp4_measured_night_controller import view
from wp4_guarded_margin_m2 import guarded_decision, margin_decision, TARGET
from wp4_combined_local_bias_m2 import POLICIES, MANDATORY_REASONS, masked_view, biased_view, local_override, local_selftest, sensor_selftest, age_selftest, delay_selftest
import wp4_measured_day_night_matched as matched
from wp2_retention_network_causal import FACTORS
MODE=ART=FACTOR=None
CAP=30000
NAMES=tuple(k+"_annual.csv" for k in POLICIES)+("summary.csv","new_points.csv","receipt.json")
GREF="4eccdac2ce5e00ca01de9631fa197642beec06c5"
GUARD={"M1":(98258,"fb54137ee93c6c3817c2bfee057704180e33c8be08a9a7b0f1f6c5c6878f08a6",419,3040885,"d56f0cf4a7c40badd8c91338b503acd9cac7c4aa8357ea618c42508552e5cc58",32), "M3":(64970,"31bcfd20b2bdd6b46fcd7eb1cc4a8e14e97c15f0cd65475ba122725f78a37bfa",277,3038533,"1cd9acfef9c2828381231bcf8dd2c4906c735d9b2d44afb91778995cf87b45d7",24)}
ZERO={"M1":(72,5,.9349624944718478), "M3":(52,0,.9352496902487027)}
BASELINES={
 "M1":("1bafe69a6e499a01f4f21726d4d546df7d3e6665",2997061,"262a4fa96baffa710989334b0b1d859c5962c13177f454a1eaf3f64c8c53a299",78,10),
 "M3":("0404e8a50b67a978e5bb9e204ffaeee07c88c732",2994823,"0b67320ea053093409350d5cd0a50b465a4c07c6a77ed0286c070375a6c40303",55,4)}
def configure(factor):
    global GDIR,MODE,ART,FACTOR,BREF,BSIZE,BSHA,EXPOSED,BELOW,BDIR,NREF,DREF,QREF,NO,NN,ND,NQ,PINS,PF,LENGTH
    require(factor in BASELINES,"Matched factor")
    FACTOR=factor
    matched.configure(factor)
    NREF,DREF,QREF,NO,NN,ND,NQ,PINS=matched.NREF,matched.DREF,matched.QREF,matched.NO,matched.NN,matched.ND,matched.NQ,matched.PINS
    BREF,BSIZE,BSHA,EXPOSED,BELOW=BASELINES[factor]
    BDIR=BASE+"wp4_measured_day_night_"+factor.lower()+"/pipeline_3176002643/"
    PF,LENGTH,_=FACTORS[factor]
    MODE="wp4-combined-local-bias-"+factor.lower()
    ART=ROOT/"remote-research"/MODE
    GDIR=BASE+"wp4_guarded_margin_"+factor.lower()+"/pipeline_3178408823/"
FIELDS=("status","ac_feasible","min_v_pu","max_v_pu","max_trafo_pct","max_line_pct","loss_kw","q_selected_kvar")
SENSORS=("PCC","H01","H06")
def read(k):
    ref,path,digest,size=PINS[k]; b=raw(ref,path)
    require(len(b)==size and sha(b)==digest,"Signed source "+k)
    return pd.read_csv(io.BytesIO(b),float_precision="round_trip")
def grouped(tab,pkey):
    out={}
    require(not tab.duplicated(["timestamp_lst",pkey]).any(),"Unique source requests")
    for x in tab.to_dict("records"):
        out.setdefault(x["timestamp_lst"],[]).append((float(x[pkey]),x))
    return out
def lookup(m,ts,p):
    return next((w for q,w in m.get(ts,[]) if abs(q-p)<=1e-10),None)
def produce():
    pipeline=gate();selftest();age_selftest();delay_selftest();local_selftest();sensor_selftest();validate_models()
    def fixture(p):
        return dict(status="CONVERGED",ac_feasible=True,min_v_pu=.9505+.002*p,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    args=(3.,0.,1.,8.,10.,5.,8.,.95,.97,fixture)
    require(margin_decision(*args,.95)==decision(*args),"Nominal decision parity")
    require(margin_decision(*args,TARGET)[2]>0.,"Margin reserve release")
    require(margin_decision(3.,0.,0.,8.,10.,5.,8.,.95,.97,fixture,TARGET)[4]=="SUPPORT_UNAVAILABLE","Unavailable support preserved")
    # Synthetic guard checks: reserve protected even if stricter margin unmet.
    def guardfixture(p):
        return dict(status="CONVERGED",ac_feasible=True,min_v_pu=.949+.002*p,max_v_pu=1.,max_trafo_pct=80.,max_line_pct=10.)
    gargs=(3.,0.,2.,8.,10.,5.,8.,.95,.97,guardfixture)
    require(guarded_decision(*gargs)==decision(*gargs),"Nominal reserve priority")
    g=guarded_decision(3.,0.,5.,8.,10.,5.,8.,.95,.97,guardfixture)
    require(g[4]=="MARGIN_ABOVE_RESERVE" and 5.-g[2]>=2.-1e-10 and strict(g[3]) and g[3]["min_v_pu"]>=TARGET,"Above-reserve margin")
    a=read("annual");o=read("night");d=read("day");q=read("q0")
    b=raw(BREF,BDIR+"UNITY_annual.csv")
    require(len(b)==BSIZE and sha(b)==BSHA,"Signed baseline")
    baseline=pd.read_csv(io.BytesIO(b),float_precision="round_trip")
    require(baseline.timestamp_lst.tolist()==CLOCK_STR and baseline.strict_nominal.all() and baseline.q_selected_kvar.eq(0.).all(),"Baseline identity")
    ex=baseline.night&baseline.min_v_pu.lt(TARGET)
    require(int(ex.sum())==EXPOSED and int((ex&baseline.observed_min_v_pu.ge(TARGET)).sum())==0 and int((ex&baseline.start_physical_soc.lt(.4)).sum())==BELOW and int((~baseline.night&baseline.min_v_pu.lt(TARGET)).sum())==0,"Baseline margin classification")
    size,digest,count,asize,adigest,margin=GUARD[FACTOR]
    gb=raw(GREF,GDIR+"new_points.csv")
    require(len(gb)==size and sha(gb)==digest,"Signed factor-specific guarded points")
    gp=pd.read_csv(io.BytesIO(gb),float_precision="round_trip")
    require(len(gp)==count and int(gp.origin.eq("NEW_AC").sum())==count-2 and gp.status.eq("CONVERGED").all() and gp.q_selected_kvar.eq(0.).all(),"Guarded point scope")
    gt=grouped(gp[gp.origin.eq("NEW_AC")],"request_p_kw")
    gb=raw(GREF,GDIR+"GUARDED_annual.csv")
    require(len(gb)==asize and sha(gb)==adigest,"Signed guarded comparator")
    guarded=pd.read_csv(io.BytesIO(gb),float_precision="round_trip")
    require(guarded.timestamp_lst.tolist()==CLOCK_STR and guarded.strict_nominal.all() and guarded.q_selected_kvar.eq(0.).all() and int((guarded.night&guarded.min_v_pu.lt(TARGET)).sum())==margin,"Guarded comparator identity")
    expected_fail,expected_thermal,expected_min=ZERO[FACTOR]
    parity={}
    _,v6,ids,trace,_,_,_,_=prepare()
    import pandapower as pp
    from run_epm_validation import build_net
    terr=v6.new_territory(ROOT,"A0","94022",ids,LENGTH);net,meta=build_net(terr,"head")
    require(set(meta["loads"])==set(ids) and float(terr.trafo["kva"])==5.,"Network identity")
    require(np.max(np.abs(trace.sum(axis=1).to_numpy()-a.demand_kw.to_numpy()))<1e-6,"Matched load")
    require(a.timestamp_lst.tolist()==CLOCK_STR and len(a)==8760 and a.strict_nominal.all(),"Annual pair source")
    require(len(o)==NO and len(d)==ND and len(q)==909,"Signed table scope")
    night=o[o.v_PCC.notna()].copy();q=q[q.factor.eq(FACTOR)].copy()
    require(len(night)==NN and len(q)==NQ and d.is_final.sum()==4407 and d.factor.eq(FACTOR).all(),"Exact daylight/night scope")
    require(d.strict_local.all() and q.strict_q0.all(),"Daylight nominal")
    require(night.q_selected_kvar.eq(0.).all() and night.status.eq("CONVERGED").all(),"Night evidence")
    require(np.max(np.abs(d.local_q_selected_kvar-d.old_q_selected_kvar))<=1e-10,"Local Q parity")
    require(np.max(np.abs(d.local_target_residual_kvar))<=.003,"Local residual")
    nt=grouped(night,"request_p_kw");dt=grouped(d,"p_kw");qt=grouped(q,"p_kw")
    require(set(nt).isdisjoint(set(dt)) and set(nt)|set(dt)==set(CLOCK_STR),"Day/night clock")
    model=load_existing_pypsa_model(ROOT);hw=reference("B6")[1]
    eta=model.ETA_INV;eb=model.ETA_BAT;low,high,cap=bounds(hw,.7);window=high-low
    require(hw.battery_modules==6 and hw.inverter_kva==8 and abs(hw.battery_power_dc_kw-8.610383666211986)<1e-10,"Matched hardware")
    require(abs(eta-.95)<1e-12 and abs(eb-math.sqrt(.95))<1e-12 and abs(cap-21.504)<1e-10,"Matched efficiency/capacity")
    ART.mkdir(parents=True,exist_ok=False)
    summaries=[]; new_points=[]; fresh={}; new=0; reused=0
    def solve(ts,p,pv,origin):
        nonlocal new
        require(new<CAP,"New AC budget")
        new+=1;t=pd.Timestamp(ts)
        w=v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],PF,p,8.,pv,0.,9,"pvbess",pp)
        if w["status"]!="CONVERGED":
            (ART/"failed_point.json").write_bytes(canonical(dict(timestamp=ts,p_kw=p,pv_kw=pv,status=w["status"],error=str(w.get("error","")))))
            raise RuntimeError("New AC failure "+ts)
        z=subset(w)
        require(abs(float(z["inverter_ac_kw"])-p)<=1e-8 and float(z["q_selected_kvar"])==0.,"New AC P/Q identity")
        z.update(v_PCC=float(net.res_bus.at[meta["inv_bus"],"vm_pu"]),**{"v_"+h:float(net.res_bus.at[meta["buses"]["HOUSE_"+h],"vm_pu"]) for h in ("H01","H06")})
        require(all(math.isfinite(float(z[k])) for k in FIELDS[2:]+("v_PCC","v_H01","v_H06")),"Finite new state")
        new_points.append(dict(origin=origin,request_p_kw=p,**z))
        pd.DataFrame(new_points[-1:]).to_csv(ART/"new_points.csv",mode="a",header=new==1,index=False,lineterminator="\n")
        return z
    # Fresh native unity-Q checks against signed final night/day states, before dispatch.
    for n in (True,False):
        old=baseline[baseline.night.eq(n)].sort_values("min_v_pu",kind="stable").iloc[0]
        w=solve(old.timestamp_lst,float(old.inverter_ac_kw),float(old.pv_dc_available_kw),"REGRESSION")
        for k,tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("loss_kw",1e-7),("v_PCC",1e-8),("v_H01",1e-8),("v_H06",1e-8)):
            require(abs(float(w[k])-float(old[k]))<=tol,"Native regression "+k)
    lv=a.demand_kw.to_numpy(float);pvvec=a.pv_dc_available_kw.to_numpy(float);nightvec=pvvec<=1e-9
    for label,(available,bias) in POLICIES.items():
        enabled=True
        policy="q0"
        req=0;used=set();new_before=new;reuse_before=reused
        def query(ts,p,pv):
            nonlocal req,reused
            req+=1;p=float(p)
            require(0<=p<=8+1e-8,"P bounds")
            cached=lookup(fresh,ts,p)
            if cached is not None:return cached
            cached=lookup(gt,ts,p)
            if cached is not None:
                reused+=1
                used.add((ts,float(cached["request_p_kw"])))
                w=subset(cached);w.update({k:float(cached[k]) for k in ("v_PCC","v_H01","v_H06")})
                return w
            if pv<=1e-9:
                x=lookup(nt,ts,p)
                if x is None:
                    w=solve(ts,p,pv,"NEW_AC");fresh.setdefault(ts,[]).append((p,w));return w
                w=subset(x);w.update({k:float(x[k]) for k in ("v_PCC","v_H01","v_H06")})
                used.add((ts,float(x["request_p_kw"])))
            else:
                x=lookup(dt,ts,p)
                if x is None:
                    w=solve(ts,p,pv,"NEW_AC");fresh.setdefault(ts,[]).append((p,w));return w
                require(abs(float(x["pv_dc_available_kw"])-pv)<1e-10,"PV source parity")
                w=dict(timestamp_lst=ts,inverter_ac_kw=float(x["p_kw"]),**{k:x[policy+"_"+k] for k in FIELDS})
                if policy=="q0" and float(x["old_q_selected_kvar"])!=0.:
                    z=lookup(qt,ts,p);require(z is not None,"Missing Q0 nodal evidence")
                    require(all(abs(float(z["q0_"+k])-float(w[k]))<1e-12 for k in FIELDS[2:]),"Q0 scalar parity")
                    w.update({k:float(z[k]) for k in ("v_PCC","v_H01","v_H06")})
                else:
                    if policy=="q0":
                        require(float(x["local_q_selected_kvar"])==0. and all(abs(float(x["local_"+k])-float(w[k]))<1e-7 for k in FIELDS[2:]),"Zero Q nodal reuse parity")
                    w.update(v_PCC=float(x["local_v_pcc"]),v_H01=float(x["v_H01"]),v_H06=float(x["v_H06"]))
                used.add((ts,float(x["p_kw"])))
            require(abs(float(w["inverter_ac_kw"])-p)<=1e-8,"Signed P identity")
            require(all(math.isfinite(float(w[k])) for k in ("v_PCC","v_H01","v_H06")),"Finite measurements")
            reused+=1
            return w
        initial=0.
        for it in range(1,11):
            s=initial;rows=[];elect=[]
            for idx,(ts,l,pv) in enumerate(zip(a.timestamp_lst,lv,pvvec)):
                l=float(l);pv=float(pv);isnight=pv<=1e-9;prev=s
                def observe(p):
                    return masked_view(query(ts,p,pv),available if isnight else SENSORS,bias if isnight else 0.)
                if isnight:
                    # No supervisory request, no hold-last state, no night charging.
                    direct=ch=requested=0.;reason="SUPERVISORY_COMMAND_ABSENT"
                    basep=0.;pre=query(ts,basep,pv);preview=masked_view(pre,available,bias)
                    z=lookup(nt,ts,0.)
                    require(z is not None,"Signed zero-P witness missing")
                    for k,tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("loss_kw",1e-7),("v_PCC",1e-8),("v_H01",1e-8),("v_H06",1e-8)):
                        require(abs(float(pre[k])-float(z[k]))<=tol,"Zero-P state parity "+k)
                    require(strict(pre)==strict(z),"Zero-P classification parity")
                    use=0.;localreason="DISABLED";calls=0
                    if enabled:
                        use,_,localreason,calls=local_override(0.,l,s,cap,hw.battery_power_dc_kw,eta,eb,preview,observe)
                    appliedreason=localreason if use>1e-10 else reason
                    estimated=preview
                else:
                    # Same immediate unity-Q daytime controller as WP4.6b.3.
                    direct,ch,requested,estimated,reason=decision(l,pv,s,window,cap,hw.battery_power_dc_kw,8.,eta,eb,observe)
                    use=requested;basep=eta*(direct+eb*use)
                    pre=query(ts,basep,pv);preview=biased_view(pre,0.)
                    localreason="DAYTIME";calls=0;appliedreason=reason
                added=use-requested
                require(added>=-1e-10 and (added<=1e-10 or (enabled and isnight and preview["min_v_pu"]<.95 and appliedreason in ("LOCAL_MANDATORY_SUPPORT","LOCAL_PARTIAL_SUPPORT"))),"Local action scope")
                dis=use*eb;s+=eb*ch-use;p=eta*(direct+dis)
                require(-1e-8<=s<=window+1e-8 and p<=l+1e-8 and p<=8.+1e-8 and 0<=use<=hw.battery_power_dc_kw+1e-8,"Physical limits")
                require(appliedreason in MANDATORY_REASONS+("LOCAL_MANDATORY_SUPPORT","LOCAL_PARTIAL_SUPPORT") or use<=max(0.,prev-(RESERVE-.20)*cap)+1e-8,"Optional reserve")
                actual=query(ts,p,pv);post=masked_view(actual,available if isnight else SENSORS,bias if isnight else 0.)
                require(not isnight or (requested==0. and ch==0. and (enabled or p==0.)),"Absent command semantics")
                rows.append((low+s,direct+ch,ch,dis,p,max(0.,l-p),pv-direct-ch))
                elect.append(dict(decision=reason,start_physical_soc=(prev+.2*cap)/cap,night=isnight,supervisory_available=not isnight,
                    requested_use_kwh=requested,applied_use_kwh=use,applied_reason=appliedreason,
                    override_enabled=enabled,override_reason=localreason,override_added_use_kwh=added,
                    local_voltage_bias_pu=bias if isnight else 0.,available_voltage_sensors="+".join(available if isnight else SENSORS),voltage_measurement_available=bool(available if isnight else SENSORS),
                    local_query_count=calls,pre_local_ac_kw=basep,
                    pre_local_observed_min_v_pu=preview["min_v_pu"],pre_local_observed_pass=strict(preview),
                    pre_local_physical_min_v_pu=pre["min_v_pu"],pre_local_physical_pass=strict(pre),
                    pre_local_trafo_pct=pre["max_trafo_pct"],pre_local_line_pct=pre["max_line_pct"],
                    post_local_observed_min_v_pu=post["min_v_pu"],post_local_observed_pass=strict(post),
                    supervisory_predicted_min_v_pu=estimated["min_v_pu"] if not isnight else float("nan"),
                    strict_nominal=strict(actual),**{k:v for k,v in actual.items() if k not in ("timestamp_lst","inverter_ac_kw")}))
            if abs(s-initial)<=1e-7:break
            initial=s
        else:raise RuntimeError("Cyclic SOC closure")
        ar=np.asarray(rows,float);y=a.loc[:,list(ENERGY)].copy();y.index=CLOCK;y.index.name="timestamp_lst"
        for k,idx in (("battery_soc_usable_kwh",0),("pv_dc_generated_kw",1),("battery_charge_dc_kw",2),("battery_discharge_dc_kw",3),("inverter_ac_kw",4),("grid_import_kw",5),("curtailed_pv_dc_kw",6)):y[k]=ar[:,idx]
        y["grid_export_kw"]=0.;y["unserved_kw"]=0.;y["pcc_p_kw"]=y.grid_import_kw
        y["pcc_kva_proxy"]=np.hypot(y.pcc_p_kw,y.pcc_q_kvar_proxy)
        # Keep infeasible AC and proxy-loading outcomes, do not stop at negative scientific results.
        met,y=metrics(y,"B6",.7,hw,model,label,0,enforce_proxy=False)
        z=pd.DataFrame(elect,index=CLOCK);z.index.name="timestamp_lst"
        require(len(z)==8760 and z.status.eq("CONVERGED").all() and z.q_selected_kvar.eq(0.).all(),"Annual scope")
        require(z.night.sum()==4353 and z.supervisory_available.eq(~z.night).all(),"Night scope")
        require(not ((y.battery_charge_dc_kw>1e-8)&(y.battery_discharge_dc_kw>1e-8)).any(),"Simultaneous flow")
        require(z.loc[z.night,"requested_use_kwh"].eq(0.).all(),"No night supervisory request")
        zero_fail=z.night&~z.pre_local_physical_pass
        zero_uv=z.night&z.pre_local_physical_min_v_pu.lt(.95)
        zero_thermal=z.night&(z.pre_local_trafo_pct.gt(100.)|z.pre_local_line_pct.gt(100.))
        require(int(zero_fail.sum())==int(zero_uv.sum())==expected_fail and int(zero_thermal.sum())==expected_thermal and int((zero_thermal&~zero_uv).sum())==0,"Qualified zero-command witness parity")
        require(abs(float(z.loc[z.night,"pre_local_physical_min_v_pu"].min())-expected_min)<1e-8,"Zero-command minimum voltage parity")
        action=z.override_added_use_kwh.gt(1e-10);fail=~z.strict_nominal
        if label.endswith("_ZERO"):
            parity[label]=z.copy()
        old=parity["H01_LOST_ZERO" if "H01_LOST" in label else "FULL_ZERO"]
        oldfail=~old.strict_nominal.to_numpy(bool); nowfail=fail.to_numpy(bool)
        r=dict(policy=label,bias_pu=bias,annual_rows=len(z),night_rows=int(z.night.sum()),strict_fail=int(fail.sum()),
            rescued_vs_same_mask_zero_bias=int((oldfail&~nowfail).sum()),new_vs_same_mask_zero_bias=int((~oldfail&nowfail).sum()),common_vs_same_mask_zero_bias=int((oldfail&nowfail).sum()),
            false_alarm_zero_command=int((z.night&~zero_uv&z.pre_local_observed_min_v_pu.lt(.95)).sum()),
            night_fail=int((z.night&fail).sum()),day_fail=int((~z.night&fail).sum()),
            zero_night_fail=int(zero_fail.sum()),zero_night_uv=int(zero_uv.sum()),zero_night_thermal=int(zero_thermal.sum()),
            rescued_zero_night=int((zero_fail&~fail).sum()),new_night_fail=int((z.night&~zero_fail&fail).sum()),
            override_trigger_hours=int((z.night&z.pre_local_observed_min_v_pu.lt(.95)).sum()) if enabled else 0,
            override_action_hours=int(action.sum()),override_mandatory_hours=int(z.override_reason.eq("LOCAL_MANDATORY_SUPPORT").sum()),
            override_partial_hours=int(z.override_reason.eq("LOCAL_PARTIAL_SUPPORT").sum()),override_unavailable_hours=int(z.override_reason.eq("UNAVAILABLE").sum()),
            override_not_improved_hours=int(z.override_reason.eq("NOT_IMPROVED").sum()),override_added_stored_kwh=float(z.override_added_use_kwh.sum()),
            override_end_below_reserve_hours=int((action&pd.Series(ar[:,0]<low+(.4-.2)*cap-1e-10,index=CLOCK)).sum()),
            missing_voltage_hours=int((z.night&~z.voltage_measurement_available).sum()),
            zero_command_missed_uv=int((zero_uv&z.voltage_measurement_available&z.pre_local_observed_min_v_pu.ge(.95)).sum()),
            zero_command_unobservable_uv=int((zero_uv&~z.voltage_measurement_available).sum()),
            current_sensor_false_safe=int((z.night&z.min_v_pu.lt(.95)&z.post_local_observed_min_v_pu.ge(.95)).sum()),
            below_0951=int(z.min_v_pu.lt(.951).sum()),below_097=int(z.min_v_pu.lt(.97).sum()),night_below_0951=int((z.night&z.min_v_pu.lt(.951)).sum()),
            min_v_pu=float(z.min_v_pu.min()),max_v_pu=float(z.max_v_pu.max()),max_trafo_pct=float(z.max_trafo_pct.max()),max_line_pct=float(z.max_line_pct.max()),
            thermal_hours=int((z.max_trafo_pct.gt(100.)|z.max_line_pct.gt(100.)).sum()),cumulative_uv_deficit_pu_h=float(np.maximum(0.,.95-z.min_v_pu.to_numpy()).sum()),
            annual_loss_kwh=float(z.loss_kw.sum()),annual_abs_q_kvarh=float(z.q_selected_kvar.abs().sum()),
            cyclic_iterations=it,initial_above_floor_kwh=initial,final_above_floor_kwh=s,requests=req,fresh_AC_case_hours=new-new_before,
            **{k:met[k] for k in ("annual_import_kwh","self_sufficiency_pct","curtailment_kwh","store_throughput_kwh","annual_total_usd_historical","min_soc_fraction","max_soc_fraction","max_store_residual_kwh")})
        summaries.append(r)
        pd.concat([y.loc[:,list(ENERGY+EXTRA)],z],axis=1).to_csv(ART/(label+"_annual.csv"),index=True,date_format="%Y-%m-%d %H:%M:%S",float_format="%.12g",lineterminator="\n")
        print("WP4_COMBINED_LOCAL_BIAS "+json.dumps(r,sort_keys=True),flush=True)
    require(len(summaries)==6,"Matched scenario scope")
    pd.DataFrame(summaries).to_csv(ART/"summary.csv",index=False,lineterminator="\n")
    receipt=dict(status="WP4_COMBINED_LOCAL_BIAS_MATCHED_COMPLETE",pipeline_id=pipeline,
        source_refs=[NREF,DREF,QREF,BREF,GREF],
        factor=FACTOR,annual_rows=52560,new_AC_case_hours=new,new_LP=0,source_files_verified=7,regression_AC=2,night_target=TARGET,
        requests=sum(x["requests"] for x in summaries),output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES[:-1]})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP4_COMBINED_LOCAL_BIAS_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)

def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP4_COMBINED_LOCAL_BIAS_MATCHED_COMPLETE" and r["pipeline_id"]==pipeline and r["source_refs"]==[NREF,DREF,QREF,BREF,GREF] and r["factor"]==FACTOR and r["annual_rows"]==52560 and 2<=r["new_AC_case_hours"]<=CAP and r["new_LP"]==0 and r["source_files_verified"]==7 and r["regression_AC"]==2 and r["night_target"]==TARGET,"Receipt scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"Hash coverage")
    for n,h in r["output_sha256"].items():require(sha(files[n])==h,"Output hash")
    for label in POLICIES:require(pd.read_csv(io.BytesIO(files[label+"_annual.csv"])).timestamp_lst.tolist()==CLOCK_STR,"Annual clock")
    require(len(pd.read_csv(io.BytesIO(files["summary.csv"])))==6,"Summary scope")
    require(len(pd.read_csv(io.BytesIO(files["new_points.csv"])))==r["new_AC_case_hours"],"Fresh point count")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)

if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[1] in ("produce","publish","selftest"),"Command")
    configure(sys.argv[2])
    if sys.argv[1]=="selftest":age_selftest();delay_selftest();local_selftest();sensor_selftest();print("WP4_COMBINED_LOCAL_BIAS_FIXTURES PASS")
    elif sys.argv[1]=="produce":produce()
    else:publish()
