"""WP2 five severe no-witness hours: approved PF/route factorial, static P only."""
from __future__ import annotations
import csv, io, json, os, sys
import numpy as np
import pandas as pd
from wp2_retention_ac import ROOT,BASE,gate,require,sha,canonical,destination,publish_exact,reference
from wp2_retention_severe import setup,get_manifest,frame,GROUPS
from wp2_retention_severe_regions import nominal
from wp2_retention_p_region import refine,components,selftest,key,GRID,CAP
from wp2_retained_dispatch import load_existing_pypsa_model
REF="8251a77a11963c2dc1bdc5f2cc875c72b6e83ef2"
FOLDER=BASE+"retention_severe_regions/pipeline_3164582223/"
MAN_SHA="517ebd9138d7776e45d3ad67f422d4c419a958c1a9e182f8ad237dc1f3497a32"
SOURCES=(
    (REF,FOLDER,MAN_SHA,"3164582223",5,"SEVERE"),
    ("fae1c2a2d2b6ce8204ea95b4b5f84bfe92838f02",BASE+"retention_night_regions/pipeline_3163213001/","e8b482a523f6f03f89ead9d6d43777aef2c2bc29982d1ec9db6223fd8004f6e1","3163213001",4,"NIGHT"),
    ("247e01d19c55bede3557a644a5316b7c1a28b0b8",BASE+"retention_p_region/pipeline_3163034418/","03f0fa831d245d928e04c7b0b26d18aa51267d6581aac1cc45c2152181a4a92a","3163034418",4,"PILOT"),
    ("8d4f49fdef9aa55a3d7ab63932a7c11a6db849e2",BASE+"retention_residual/pipeline_3163813456/","4a72c66a3144337f5a078b5e9896c6c00d4738120e58fe5e528700415bf4104e","3163813456",10,"RESIDUAL"),
)
TIMES=("2025-09-24 19:00:00","2025-09-24 20:00:00","2025-09-29 20:00:00","2025-10-26 20:00:00","2025-10-26 21:00:00")
PFS=(.95,.98,1.)
LENGTHS=(1.,1.3,1.6)
MODE="wp2-retention-network-factors"
ART=ROOT/"remote-research"/MODE
NAMES=("probes.csv","regions.csv","factor_summary.csv","receipt.json")
def produce():
    pipeline=gate();selftest()
    v6,ids,trace,schedules,_,_,_,_=setup()
    model=load_existing_pypsa_model(ROOT)
    hws={g:reference(g)[1] for g in GROUPS};hw=hws["B5"]
    require(all(h.inverter_kva==hw.inverter_kva==8 and h.battery_power_dc_kw==hw.battery_power_dc_kw for h in hws.values()),"Shared hardware domain")
    from run_epm_validation import build_net
    import pandapower as pp
    archives={}
    for ref,folder,digest,pid,n,label in SOURCES:
        m=get_manifest(ref,folder,digest,pid,n)
        if label=="SEVERE":
            rr=frame(ref,folder,m,"regions.csv");bad=rr[rr.classification.eq("NO_NOMINAL_SAMPLED_WITNESS")]
            require(tuple(sorted(bad.timestamp_lst))==TIMES,"Source no-witness hours")
        a=frame(ref,folder,m,"probes.csv")
        if label=="RESIDUAL":a=a.assign(pf=.98,length_factor=1.)
        for (pf,length,ts),z in a[a.timestamp_lst.isin(TIMES)].groupby(["pf","length_factor","timestamp_lst"]):
            if (float(pf),float(length)) not in ((.98,1.),(.95,1.6)):continue
            k=(float(pf),float(length),ts)
            archives.setdefault(k,(label,ref,z))
    require(len(archives)==10,"Ten signed baseline cells")
    ART.mkdir(parents=True,exist_ok=False)
    probes=[];regions=[];new=0;reused=0;reg=0
    for pf in PFS:
        for length in LENGTHS:
            terr=v6.new_territory(ROOT,"A0","94022",ids,length);net,meta=build_net(terr,"head")
            require(float(terr.trafo["kva"])==5 and set(meta["loads"])==set(ids),"Signed network")
            for ts in TIMES:
                t=pd.Timestamp(ts);d=float(trace.loc[t].sum())
                require(all(abs(float(f.at[t,"demand_kw"])-d)<1e-6 and float(f.at[t,"pv_dc_available_kw"])<=1e-9 for f in schedules.values()),"Night inputs")
                ceiling=min(d,hw.inverter_kva,model.ETA_INV*hw.battery_power_dc_kw*model.ETA_BAT)
                require(abs(ceiling-d)<1e-8,"Full demand within fixed power domain")
                def solve(p):
                    return v6.solve_ac_hour(net,meta,terr,t,trace.loc[t],pf,float(p),hw.inverter_kva,0.,.25,9,"pvbess",pp)
                cache={};k=(pf,length,ts)
                if k in archives:
                    label,src,a=archives[k]
                    require(a.status.eq("CONVERGED").all() and a.night_reactive_disabled.all() and a.q_selected_kvar.abs().max()<1e-10,"Archived Q and convergence")
                    require(np.max(np.abs(a.search_ceiling_kw-ceiling))<1e-6 and np.max(np.abs(a.gross_demand_kw-d))<1e-6,"Archived inputs")
                    for z in a.to_dict("records"):
                        cache[key(z["inverter_ac_kw"])]=dict(z,region_origin="REUSED_"+label,source_commit=src)
                    require(len(cache)==len(a) and key(0.) in cache and key(ceiling) in cache,"Archive endpoints")
                    w=cache[key(ceiling)];r=solve(key(ceiling));reg+=1
                    require(r["status"]==w["status"]=="CONVERGED" and bool(r["ac_feasible"])==bool(w["ac_feasible"]),"Full-power regression class")
                    for n,tol in (("min_v_pu",1e-6),("max_v_pu",1e-6),("max_trafo_pct",1e-3),("max_line_pct",1e-3),("loss_kw",1e-5),("pcc_kva",1e-5),("q_selected_kvar",1e-5)):
                        require(abs(float(r[n])-float(w[n]))<=tol,"Regression "+n)
                    reused+=len(cache)
                    pts=sorted(cache)
                    unresolved=sum(b-a>.001 and bool(cache[a]["ac_feasible"])!=bool(cache[b]["ac_feasible"]) for a,b in zip(pts,pts[1:]))
                    origin="REUSED_"+label
                else:
                    origin="NEW_FACTOR_CELL"
                    def ev(p,kind):
                        nonlocal new
                        p=key(p)
                        require(-1e-8<=p<=ceiling+1e-6,"Probe bound")
                        if p in cache:return
                        require(len(cache)<CAP,"Probe cap")
                        r=solve(p);new+=1
                        require(abs(float(r["inverter_ac_kw"])-p)<1e-8,"Probe P")
                        if r["status"]=="CONVERGED":require(abs(float(r["q_selected_kvar"]))<1e-10,"Night Q")
                        cache[p]=dict(pf=pf,length_factor=length,probe_origin=kind,search_ceiling_kw=ceiling,region_origin=origin,source_commit="",**r)
                    for p in np.linspace(0,ceiling,GRID):ev(p,"GRID")
                    for p in sorted(set(float(f.at[t,"inverter_ac_kw"]) for f in schedules.values())):ev(max(0.,p),"SOURCE_P")
                    unresolved=refine(cache,ev)
                good=sorted(p for p,r in cache.items() if nominal(r))
                conv=[r for r in cache.values() if r["status"]=="CONVERGED"]
                zero=cache[key(0.)];full=cache[key(ceiling)]
                regions.append(dict(pf=pf,length_factor=length,timestamp_lst=ts,region_origin=origin,probe_count=len(cache),converged=len(conv),
                    nominal_witnesses=len(good),search_ceiling_kw=ceiling,zero_p_status=zero["status"],zero_p_min_v_pu=zero["min_v_pu"],
                    full_p_status=full["status"],full_p_min_v_pu=full["min_v_pu"],full_p_trafo_pct=full["max_trafo_pct"],full_p_nominal=nominal(full),
                    min_nominal_p_kw=min(good) if good else None,max_nominal_p_kw=max(good) if good else None,
                    best_sampled_min_v_pu=max(float(r["min_v_pu"]) for r in conv) if conv else None,
                    sampled_components=json.dumps(components(cache),separators=(",",":")),unresolved_transitions=unresolved,
                    classification="NOMINAL_WITNESS" if good else "NO_NOMINAL_SAMPLED_WITNESS"))
                probes.extend(cache[p] for p in sorted(cache))
            print("WP2_NETWORK_FACTOR_PROGRESS "+str((pf,length,len(regions),new,reused)),flush=True)
    require(len(regions)==45 and reg==10 and new<=35*CAP and len(probes)==new+reused,"Scope")
    severe=[r for r in regions if (r["pf"],r["length_factor"])==(.95,1.6)]
    reference_rows=[r for r in regions if (r["pf"],r["length_factor"])==(.98,1.)]
    require(all(r["classification"]=="NO_NOMINAL_SAMPLED_WITNESS" for r in severe) and all(r["classification"]=="NOMINAL_WITNESS" for r in reference_rows),"Archived classification")
    summary=[]
    for pf in PFS:
        for length in LENGTHS:
            z=[r for r in regions if (r["pf"],r["length_factor"])==(pf,length)]
            vv=[float(r["full_p_min_v_pu"]) for r in z if r["full_p_status"]=="CONVERGED"]
            summary.append(dict(pf=pf,length_factor=length,hours=len(z),with_nominal_witness=sum(r["classification"]=="NOMINAL_WITNESS" for r in z),
                no_nominal_witness=sum(r["classification"]!="NOMINAL_WITNESS" for r in z),full_p_nominal_hours=sum(r["full_p_nominal"] for r in z),
                full_p_converged=len(vv),worst_full_p_min_v_pu=min(vv) if vv else None))
    for n,z in (("probes.csv",probes),("regions.csv",regions),("factor_summary.csv",summary)):
        pd.DataFrame(z).to_csv(ART/n,index=False,lineterminator="\n")
    receipt=dict(status="WP2_RETENTION_NETWORK_FACTORS_COMPLETE",pipeline_id=pipeline,source_commit=REF,source_manifest_sha256=MAN_SHA,
        factor_cells=45,new_cells=35,reused_cells=10,hours=5,probe_rows=len(probes),new_probes=new,reused_probes=reused,regression_checks=reg,
        new_AC_case_hours=new+reg,new_LP=0,continuous_region_certified=False,annual_replay=False,
        output_sha256={n:sha((ART/n).read_bytes()) for n in NAMES if n!="receipt.json"})
    (ART/"receipt.json").write_bytes(canonical(receipt))
    print("WP2_NETWORK_FACTOR_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)
def publish():
    pipeline=gate();prefix=destination(MODE,pipeline)
    require(set(p.name for p in ART.iterdir())==set(NAMES),"Exact output set")
    files={n:(ART/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["status"]=="WP2_RETENTION_NETWORK_FACTORS_COMPLETE" and r["pipeline_id"]==pipeline and r["source_commit"]==REF and r["source_manifest_sha256"]==MAN_SHA,"Identity")
    require(r["factor_cells"]==45 and r["new_cells"]==35 and r["reused_cells"]==10 and r["hours"]==5 and r["regression_checks"]==10 and r["new_probes"]<=35*CAP and r["probe_rows"]==r["new_probes"]+r["reused_probes"] and r["new_AC_case_hours"]==r["new_probes"]+10 and r["new_LP"]==0 and not r["continuous_region_certified"] and not r["annual_replay"],"Scope")
    require(set(r["output_sha256"])==set(NAMES)-{"receipt.json"},"Coverage")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    for n,count in (("probes.csv",r["probe_rows"]),("regions.csv",45),("factor_summary.csv",9)):
        require(len(list(csv.DictReader(io.StringIO(files[n].decode()))))==count,"Rows "+n)
    result={prefix+n:b for n,b in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipeline,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=r["new_AC_case_hours"],producer_LP_attempts=0,files={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipeline)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    {"produce":produce,"publish":publish}[sys.argv[1]]()
