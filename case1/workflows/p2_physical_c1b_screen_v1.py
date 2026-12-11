"""P2.2 C1b fixed geometry/dispatch physical parameter screening. No LP."""
import itertools,io,json,os,sys,zipfile
import numpy as np
import pandas as pd
import networkx as nx
import pandapower as pp
from case1.workflows.c1b_annual_selected_v1 import c,ROOT,blob,METRICS,PINS
from case1.workflows.c1b_chronology_v1 import signed,frame,closure
from case1.workflows.runner_signed_publication_v1 import gate,destination,publish_exact,canonical,sha,require
MODE="p2-physical-c1b-screen"
OUT=ROOT/"remote-research/p2-physical-c1b"
NAMES=("points.csv","summary.csv","selected_hours.csv","receipt.json")
PARENT="case1/studies/architecture_comparison/outputs/c1b_chronology_2026-12-06/pipeline_3160554848/"
PIN="7f274a43154c5be99908f6efede433039b4eb61a44af68573307f794a51efbba"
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

def produce():
    pipe=gate();require(not OUT.exists(),"fresh output");OUT.mkdir(parents=True)
    data=signed(PARENT,PIN,"c1b-chronology",5)
    e=frame(data["energy_8760.csv"],"timestamp_lst");f=frame(data["ac_8760.csv"])
    closure(e)
    require(f.index.equals(e.index) and len(f)==8760 and f.status.eq("CONVERGED").all() and f.full_lv_feasible.all(),"signed corrected parent")
    require(np.allclose(f.scheduled_p_kw,e.inverter_ac_kw,atol=1e-9,rtol=0),"P parity")
    c.verify(c.DEST)
    for rel,expected in c.PINS.items():
        path=ROOT/rel
        c.normalized(blob(rel),expected)
        before=path.read_bytes();exact,_=c.normalized(before,expected)
        if before!=exact:path.write_bytes(exact)
        require(c.sha(path.read_bytes())==expected,"source pin")
    for rel,d in PINS.items():require(c.sha(blob(rel))==d,"workflow pin")
    pre=c.PRE.read_bytes();require(c.sha(pre)==c.PRE_SHA,"graph archive")
    sys.path.insert(0,str(ROOT/"case1/studies/SEEDExchange_StudyA_PVBESS_v1"))
    import study_a_pvbess as st
    m,v6,mapping,profiles=st.secure_context(ROOT,ROOT/st.MANIFEST_REL)
    from run_epm_validation import build_net
    from epm_topology import TO_M
    ids,trace=st.source_trace(m,mapping,profiles,"A1","94022")
    require(ids==c.HOUSES and trace.index.equals(f.index) and np.allclose(trace.sum(axis=1),e.demand_kw,atol=1e-7,rtol=0),"cohort/clock/load")
    terr=v6.new_territory(ROOT,"A1","94022",ids,1.)
    gp=c.graph_payload(terr);gp["factor"]=1.
    with zipfile.ZipFile(io.BytesIO(pre)) as z:
        require(z.testzip() is None and json.dumps(gp,sort_keys=True,allow_nan=False).encode()==z.read("graph_PF98_L10.json"),"original graph")
    geo=pd.read_csv(io.BytesIO(c.signed_blob(c.GEOM)))
    geo.loc[~geo.edge_id.str.endswith("_DROP"),"tangent_chord_m"]*=1.6
    ledger=pd.read_csv(io.BytesIO(c.signed_blob(c.LEDGER)))
    t0=c.candidate(terr,geo,ledger,"1/0","1/0",nx,TO_M,1.)
    def network(factors):
        net,meta=build_net(t0,"head")
        require(not meta["fallback_conductors"] and len(net.line)==27 and set(meta["loads"])==set(ids),"network identity")
        site=meta["buses"]["U1"]
        net.sgen.at[meta["inv"],"bus"]=site;meta["inv_bus"]=site;meta["node"]="U1"
        sp=[i for i in meta["line_ids"] if net.line.at[i,"name"]=="proposed_c1b_U1_SPUR"]
        require(len(sp)==1,"spur")
        apply(net,meta,factors)
        return net,meta,site,sp[0]
    def solve(args,t,p,q,zero=False):
        net,meta,site,line=args
        return c.fixed(net,meta,v6,trace.loc[t]* (0 if zero else 1),.98,p,q,pp,site,line)
    v=f.reset_index();v["hour_index"]=np.arange(8760)
    ix=set(v.loc[v.evidence_kind.eq("SIGNED_C1B7_WITNESS"),"hour_index"].tolist())
    for k,asc in (("all_lv_min_pu",True),("all_lv_max_pu",False),("max_trafo_pct",False),("demand_kw",False),("scheduled_p_kw",False),("pcc_p_kw",True)):
        ix.update(v.sort_values([k,"hour_index"],ascending=[asc,True]).head(10).hour_index.tolist())
    ix.update(np.flatnonzero((f.index.day==1)&(f.index.hour==0)).tolist())
    ix=sorted(ix);require(1<=len(ix)<=74,"bounded sample")
    v.loc[ix,["hour_index","timestamp","demand_kw","scheduled_p_kw","archived_q_kvar","all_lv_min_pu","all_lv_max_pu","max_trafo_pct"]].to_csv(OUT/"selected_hours.csv",index=False,lineterminator="\n")
    tapcheck={}
    for pos in (-1,0,1):
        a=network((1.,pos,1.,1.));r=solve(a,f.index[0],0.,0.,True)
        tapcheck[str(pos)]=float(a[0].res_bus.at[int(a[0].trafo.iloc[0].lv_bus),"vm_pu"])
    require(tapcheck["-1"]>tapcheck["0"]>tapcheck["1"] and abs(tapcheck["-1"]/tapcheck["0"]-1/.975)<.003 and abs(tapcheck["1"]/tapcheck["0"]-1/1.025)<.003,"tap fixture")
    rows=[];regmax=0.
    for name,factors in scenarios():
        args=network(factors)
        for i in ix:
            t=f.index[i];old=f.iloc[i]
            for dispatch in ("SIGNED","DER_OFF"):
                p=float(old.scheduled_p_kw) if dispatch=="SIGNED" else 0.
                q=float(old.archived_q_kvar) if dispatch=="SIGNED" else 0.
                c.checks(p,q,float(old.pv_available_kw))
                row=dict(scenario=name,**dict(zip(KEYS,factors)),dispatch=dispatch,hour_index=i,timestamp=str(t),gross_kw=float(old.demand_kw),p_kw=p,q_kvar=q)
                try:r=solve(args,t,p,q)
                except pp.LoadflowNotConverged:
                    require(not (name=="BASE" and dispatch=="SIGNED"),"baseline convergence")
                    rows.append(dict(**row,converged=False));continue
                if name=="BASE" and dispatch=="SIGNED":
                    delta=max(abs(float(r[k])-float(old[k])) for k in METRICS)
                    require(delta<1e-7,"baseline regression")
                    regmax=max(regmax,delta)
                require(abs(r["actual_p_kw"]-p)<1e-7 and abs(r["q_selected_kvar"]-q)<1e-7,"P/Q parity")
                require(abs(r["pcc_p_kw"]-(float(old.demand_kw)-p+r["loss_kw"]))<1e-4,"balance")
                rows.append(dict(**row,converged=True,**r))
        print("P2_C1B_PROGRESS",name,len(rows),flush=True)
    df=pd.DataFrame(rows);require(len(df)==50*len(ix),"coverage")
    df.to_csv(OUT/"points.csv",index=False,lineterminator="\n")
    sums=[]
    for (name,dispatch),v in df.groupby(["scenario","dispatch"],sort=False):
        a=v[v.converged];require(len(v)==len(ix),"sample coverage")
        def ext(k,method):return float(getattr(a[k],method)()) if len(a) else None
        sums.append(dict(scenario=name,dispatch=dispatch,**{k:v[k].iloc[0] for k in KEYS},sample_hours=len(v),nonconverged=len(v)-len(a),
          min_house_v=ext("min_v_pu","min"),max_house_v=ext("max_v_pu","max"),min_lv_v=ext("all_lv_min_pu","min"),max_lv_v=ext("all_lv_max_pu","max"),
          below_095=int((a.min_v_pu<.95).sum()),above_105=int((a.max_v_pu>1.05).sum()),below_090=int((a.min_v_pu<.9).sum()),above_110=int((a.max_v_pu>1.1).sum()),
          peak_trafo_pct=ext("max_trafo_pct","max"),peak_line_pct=ext("max_line_pct","max"),trafo_exceed=int((a.max_trafo_pct>100).sum()),line_exceed=int((a.max_line_pct>100).sum()),reverse_export=int((a.pcc_p_kw< -1e-6).sum())))
    pd.DataFrame(sums).to_csv(OUT/"summary.csv",index=False,lineterminator="\n")
    result=dict(status="P2_C1B_SCREEN_COMPLETE",pipeline_id=pipe,parent_manifest_sha256=PIN,sample_hours=len(ix),scenarios=25,dispatch_modes=2,points=len(df),new_AC=len(df)+3,new_LP=0,baseline_regression_max=regmax,tap_fixture_secondary_pu=tapcheck,nonconverged=int((~df.converged).sum()),output_sha256={n:sha((OUT/n).read_bytes()) for n in NAMES[:-1]})
    (OUT/"receipt.json").write_bytes(canonical(result))
    print("P2_C1B_RECEIPT "+json.dumps(result,sort_keys=True),flush=True)
def publish():
    pipe=gate();prefix=destination(MODE,pipe)
    require(set(p.name for p in OUT.iterdir())==set(NAMES),"exact output set")
    files={n:(OUT/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="P2_C1B_SCREEN_COMPLETE" and r["pipeline_id"]==pipe and r["parent_manifest_sha256"]==PIN and r["new_LP"]==0 and r["points"]==50*r["sample_hours"] and r["new_AC"]==r["points"]+3 and 1<=r["sample_hours"]<=74,"scope")
    require(set(r["output_sha256"])==set(NAMES[:-1]),"hash coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipe,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC"],producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipe)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"command")
    (produce if sys.argv[1]=="produce" else publish)()
