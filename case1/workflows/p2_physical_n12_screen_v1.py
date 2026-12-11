"""P2.1 N12 physical uncertainty screen: signed ARCH03f, deterministic corners.
No chronological redispatch, no new LP, no statistical or compliance claim."""
import itertools, json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pandapower as pp
from case1.workflows import arch03f_independent_audit_and_figures_v1 as h
from case1.workflows.runner_signed_publication_v1 import gate,destination,publish_exact,canonical,sha,require

ROOT=h.ROOT
MODE="p2-physical-n12-screen"
OUT=ROOT/"remote-research/p2-physical-n12"
NAMES=("points.csv","summary.csv","selected_hours.csv","receipt.json")
BASE=(1.,0,1.,1.)
LEVELS=((.97,1.03),(-1,1),(.7,1.3),(.85,1.15))
KEYS=("mv_pu","tap_pos_hv","impedance_factor","r_factor")
MET=("min_lv_voltage_pu","max_lv_voltage_pu","min_voltage_pu","max_voltage_pu","trafo_loading_pct","line_loading_pct","pcc_p_kw","pcc_q_kvar","loss_kw")
def scenarios():
    result=[("BASE",BASE)]
    for i,lev in enumerate(LEVELS):
        for j,v in enumerate(lev):
            x=list(BASE);x[i]=v;result.append(("OAT_"+KEYS[i]+("_LOW" if j==0 else "_HIGH"),tuple(x)))
    result += [("CORNER_"+str(i+1).zfill(2),x) for i,x in enumerate(itertools.product(*LEVELS))]
    require(len(result)==25 and len({x for _,x in result})==25,"scenario uniqueness")
    return result
def apply(net,meta,f):
    mv,tap,z,r=f
    tr=meta["trafo"]
    require(len(net.ext_grid)==len(net.trafo)==1,"one supply and transformer")
    require(abs(float(net.trafo.at[tr,"vk_percent"])-3.)<1e-10 and abs(float(net.trafo.at[tr,"vkr_percent"])-1.8)<1e-10,"original transformer")
    net.ext_grid.loc[:,"vm_pu"]=mv
    net.trafo.at[tr,"vk_percent"]=3.*z
    net.trafo.at[tr,"vkr_percent"]=1.8*z
    net.line.loc[:,"r_ohm_per_km"]=net.line.r_ohm_per_km*r
    if tap:
        for k,v in dict(tap_side="hv",tap_neutral=0,tap_min=-1,tap_max=1,tap_pos=tap,tap_step_percent=2.5,tap_step_degree=0.).items():
            net.trafo.at[tr,k]=v
        if "tap_changer_type" in net.trafo.columns:net.trafo.at[tr,"tap_changer_type"]="Ratio"
        elif "tap_phase_shifter" in net.trafo.columns:net.trafo.at[tr,"tap_phase_shifter"]=False
        else:raise ValueError("Unrecognized transformer tap API")
    require(float(net.trafo.at[tr,"vk_percent"])>float(net.trafo.at[tr,"vkr_percent"])>0,"physical impedance")
def network(g,f):
    net,meta,second,sites,length=h.a.network(g,"MST",1.6,h.a.PLACEMENTS["K"])
    apply(net,meta,f)
    return net,meta,second,sites,length
def solve(args,values,p):
    net,meta,second,sites,_=args
    return h.a.solve(net,meta,second,sites,values,.95,p)
def produce():
    pipe=gate();require(not OUT.exists(),"fresh output");OUT.mkdir(parents=True)
    b1=ROOT/"remote-research/integration-b1"
    z,rec=h.source(h.DIR,"ARCH03F_ANNUAL_AC",h.PIN)
    f=h.b.table(z,"annual_hourly.csv")
    cfg=json.loads(z["configuration.json"])
    require(cfg["members"]==h.a.MEMBERS and cfg["placement"]==list(h.a.PLACEMENTS["K"]) and (cfg["pf"],cfg["route_factor"],cfg["transformer_kva"],cfg["panels"],cfg["battery_modules"],cfg["inverter_kva"],cfg["q_kvar"])==(.95,1.6,5,40,8,12,0),"reference identity")
    g,profiles,pv,old,points,annual,archive,reg=h.a.source(b1)
    require(reg["core_sources"]==cfg["source_core"],"core parity")
    require(len(f)==len(profiles)==8760 and f.hour_index.tolist()==list(range(8760)) and f.converged.all(),"parent coverage")
    require(pd.DatetimeIndex(pd.to_datetime(f.timestamp)).equals(profiles.index),"clock")
    require(np.allclose(f.gross_kw,profiles.sum(axis=1),rtol=0,atol=1e-7),"hourly demand")
    require(np.allclose(f.site1_p_kw,f.total_p_kw/2,rtol=0,atol=1e-7) and np.allclose(f.site2_p_kw,f.total_p_kw/2,rtol=0,atol=1e-7),"fixed split")
    # Selected solely on signed original operating points; 10 lowest/highest/extreme
    # per metric plus both original screen failures and first hour of each month.
    ids=set(np.flatnonzero(~f.all_lv_pass).tolist())
    for k,ascending in (("min_lv_voltage_pu",True),("max_lv_voltage_pu",False),("trafo_loading_pct",False),("gross_kw",False),("total_p_kw",False),("pcc_p_kw",True)):
        ids.update(f.sort_values([k,"hour_index"],ascending=[ascending,True],kind="stable").head(10).hour_index.tolist())
    ids.update(np.flatnonzero((profiles.index.day==1)&(profiles.index.hour==0)).tolist())
    ids=sorted(ids);require(1<=len(ids)<=74,"bounded sample")
    f.loc[ids,["hour_index","timestamp","gross_kw","total_p_kw","min_lv_voltage_pu","max_lv_voltage_pu","trafo_loading_pct"]].to_csv(OUT/"selected_hours.csv",index=False,lineterminator="\n")
    # Verify tap direction at zero injection/load. The iron-loss branch remains.
    zero=profiles.iloc[0]*0
    tapcheck={}
    for pos in (-1,0,1):
        a=network(g,(1.,pos,1.,1.));r=solve(a,zero,0.)
        require(r["converged"],"tap fixture converged")
        tapcheck[str(pos)]=float(a[0].res_bus.at[int(a[0].trafo.iloc[0].lv_bus),"vm_pu"])
    require(tapcheck["-1"]>tapcheck["0"]>tapcheck["1"],"HV tap direction")
    require(abs(tapcheck["-1"]/tapcheck["0"]-1/.975)<.003 and abs(tapcheck["1"]/tapcheck["0"]-1/1.025)<.003,"tap ratio fixture")
    rows=[];regmax=0.
    for name,factors in scenarios():
        args=network(g,factors)
        require(abs(args[-1]-cfg["route_m"])<1e-7,"route identity")
        for i in ids:
            for dispatch in ("SIGNED","DER_OFF"):
                p=float(f.at[i,"total_p_kw"]) if dispatch=="SIGNED" else 0.
                r=solve(args,profiles.iloc[i],p)
                if name=="BASE" and dispatch=="SIGNED":
                    require(r["converged"],"baseline regression")
                    delta=max(abs(float(r[k])-float(f.at[i,k])) for k in MET)
                    require(delta<1e-7,"signed baseline mismatch")
                    regmax=max(regmax,delta)
                row=dict(scenario=name,**dict(zip(KEYS,factors)),dispatch=dispatch,hour_index=i,timestamp=str(f.at[i,"timestamp"]),gross_kw=float(f.at[i,"gross_kw"]),p_kw=p,**r)
                rows.append(row)
        print("P2_N12_PROGRESS",name,len(rows),flush=True)
    df=pd.DataFrame(rows);require(len(df)==50*len(ids),"coverage")
    df.to_csv(OUT/"points.csv",index=False,lineterminator="\n")
    summaries=[]
    for (name,dispatch),v in df.groupby(["scenario","dispatch"],sort=False):
        a=v[v.converged]
        require(len(v)==len(ids),"sample size")
        def ext(k,method):return float(getattr(a[k],method)()) if len(a) else None
        summaries.append(dict(scenario=name,dispatch=dispatch,**{k:v[k].iloc[0] for k in KEYS},sample_hours=len(v),nonconverged=len(v)-len(a),
             min_house_v=ext("min_voltage_pu","min"),max_house_v=ext("max_voltage_pu","max"),min_lv_v=ext("min_lv_voltage_pu","min"),max_lv_v=ext("max_lv_voltage_pu","max"),
             below_095=int((a.min_voltage_pu<.95).sum()),above_105=int((a.max_voltage_pu>1.05).sum()),below_090=int((a.min_voltage_pu<.9).sum()),above_110=int((a.max_voltage_pu>1.1).sum()),
             peak_trafo_pct=ext("trafo_loading_pct","max"),peak_line_pct=ext("line_loading_pct","max"),trafo_exceed=int((a.trafo_loading_pct>100).sum()),line_exceed=int((a.line_loading_pct>100).sum()),
             reverse_export=int((a.pcc_p_kw< -1e-6).sum()),max_abs_balance_kw=ext("balance_residual_kw","max") if len(a)==0 else float(a.balance_residual_kw.abs().max())))
    pd.DataFrame(summaries).to_csv(OUT/"summary.csv",index=False,lineterminator="\n")
    result=dict(status="P2_N12_SCREEN_COMPLETE",pipeline_id=pipe,parent_sha=h.PIN,sample_hours=len(ids),scenarios=25,dispatch_modes=2,points=len(df),new_AC=len(df)+3,new_LP=0,baseline_regression_max=regmax,tap_fixture_secondary_pu=tapcheck,nonconverged=int((~df.converged).sum()),output_sha256={n:sha((OUT/n).read_bytes()) for n in NAMES[:-1]})
    (OUT/"receipt.json").write_bytes(canonical(result))
    print("P2_N12_RECEIPT "+json.dumps(result,sort_keys=True),flush=True)
def publish():
    pipe=gate();prefix=destination(MODE,pipe)
    require(set(p.name for p in OUT.iterdir())==set(NAMES),"exact output set")
    files={n:(OUT/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="P2_N12_SCREEN_COMPLETE" and r["pipeline_id"]==pipe and r["parent_sha"]==h.PIN and r["new_LP"]==0 and r["points"]==50*r["sample_hours"] and r["new_AC"]==r["points"]+3 and 1<=r["sample_hours"]<=74,"scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"hash coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipe,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipe)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"command")
    (produce if sys.argv[1]=="produce" else publish)()
