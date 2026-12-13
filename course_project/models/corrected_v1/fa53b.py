"""FA5.3b: matched severe grid/PV-only, PF .95 and assumed route x1.6.
All original GIS segment lengths conserved; numerical Cu stub fixed at .25 m.
No reference reruns or new PV resource calculation. Exact prior device resource reused.
"""
import io,os,sys,json,math
from pathlib import Path
import numpy as np
from grid_only import release_check,reference_networks,simulate_case,dump,sha
from geometry_severe import source_geometry
from kernel import CFG,solve,pv_available
from controller import step
from qualify_network_retry import compare
from qualify_grid_io import readback
from audit_fa53b_grid import audit as audit_grid
from audit_fa53b_pv import audit,git_bytes,sha as digest
from fa53a import select,store,POLICIES,N
import opendssdirect as dss
HERE=Path(__file__).resolve().parent
BASE="course_project/results/fa53a_pipeline_3192101972/"

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def inputs():
    gate=release_check()
    check(gate["technical_gates_required"] and "FA5.3 corrected PV-only" in gate["authorized_stages"],"release")
    p=json.loads((HERE/"FA5_3A_RECEIPT.json").read_text())
    check(p["pipeline_id"]==3192101972 and p["independent_complete_pass"]==20 and p["annual_states"]==175200,"reference receipt")
    raw=git_bytes(BASE+"manifest.json");m=json.loads(raw);pub=json.loads(git_bytes(BASE+"publication_manifest.json"))
    check(digest(raw)==pub["manifest_sha256"] and pub["independent_complete_pass"]==20 and m["resources"]==p["resources"],"reference manifest")
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    return report,ref,profiles,p

def get_resources(p,out=None):
    avail={}
    for name,h in p["resources"].items():
        data=git_bytes(BASE+name)
        check(digest(data)==h,"resource bytes")
        if out is not None:(out/name).write_bytes(data)
    for kva in (3,5):
        data=git_bytes(BASE+f"resource_{kva}.npz")
        with np.load(io.BytesIO(data),allow_pickle=False) as a:
            avail[kva]=a["available_dc_kw"].copy()
    check(all(v.shape==(N,) and np.isfinite(v).all() and (v>=0).all() for v in avail.values()),"resource vector")
    return avail

def fixture_gate(ref):
    check(dss.__version__=="0.9.4","DSS version")
    rows=[]
    for key,n in sorted(ref.items()):
        for scale,g,t in ((150,800.,45.),(300,200.,35.)):
            kva=n["kva"];edges=n["edges"];loads=[(node,leg,2,complex(w,w*math.tan(math.acos(.95))))
                for i,(h,(node,leg,idx)) in enumerate(sorted(n["house_terminals"].items())) for w in [scale*(1+.1*(i%3))]]
            pv=pv_available(tuple(CFG["strings"][str(kva)]),g,t)
            cache={}
            def trial(ac):
                if ac not in cache:cache[ac]=solve(kva,edges,loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
                return cache[ac]
            levels=select(kva,edges,loads,pv,trial(0.)["primary_va"].real/1000,trial)
            for policy,ac in zip(POLICIES,levels):
                x=step(kva,edges,loads,0,0.,pv,.2,policy)
                check(abs(x["ac_kw"]-ac)<=1e-8,"qualified controller parity")
                q=compare(kva,edges,loads,ac,1.,0)
                rows.append(dict(case="|".join(key),policy=policy,scale=scale,status="PASS",ac_kw=ac,**q))
                print("FA53B_WITNESS_JSON "+json.dumps(rows[-1],allow_nan=False),flush=True)
    check(len(rows)==40,"fixture count")
    return rows


def case_pair(key,n,baseline,available,profiles,out):
    states=[{k:v.copy() for k,v in baseline.items()} for _ in POLICIES]
    for a in states:
        a["pv_dc_kw"]=available.copy();a["ac_kw"]=np.zeros(N);a["curtail_dc_kw"]=np.zeros(N)
    count=0;reuse=0;shared=0
    for j,pv in enumerate(available):
        if pv==0:reuse+=2;continue
        loads=[(n["house_terminals"][h][0],n["house_terminals"][h][1],2,complex(w*1000,w*1000*math.tan(math.acos(.95))))
            for h,w in zip(sorted(n["house_terminals"]),baseline["demand_kw"][j])]
        cache={}
        def trial(ac):
            nonlocal count
            if ac not in cache:
                count+=1
                cache[ac]=solve(n["kva"],n["edges"],loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
            return cache[ac]
        try:
            levels=select(n["kva"],n["edges"],loads,float(pv),baseline["primary_complex_va"][j].real/1000,trial)
            if levels[0]==levels[1]:shared+=1
            for a,ac in zip(states,levels):
                if ac>0:store(a,j,trial(ac),ac,n)
                else:reuse+=1
                a["curtail_dc_kw"][j]=max(0.,pv-ac/.95)
        except Exception as e:
            # Do not silently substitute the grid-only state for a failed DER state.
            dump(out/"der_failure.json",dict(case="|".join(key),hour=str(baseline["timestamp"][j]),error=str(e),new_AC_calls=count))
            raise
    summaries=[];audits=[]
    for policy,a in zip(POLICIES,states):
        primary=a["primary_complex_va"].real/1000
        flags=a["flags"]
        s=dict(case="|".join(key+(policy,)),fixture=False,hours=N,converged=N,unresolved=0,complete=True,annual_feasible=not bool(flags.any()),
            scheduled_demand_kwh=float(a["demand_kw"].sum()),converged_demand_kwh=float(a["demand_kw"].sum()),unresolved_demand_kwh=0.,
            known_net_grid_kwh=float(primary.sum()),annual_net_grid_kwh=float(primary.sum()),
            annual_import_kwh=float(np.maximum(primary,0).sum()),annual_export_kwh=float(np.maximum(-primary,0).sum()),
            known_loss_kwh=float(a["loss_w"].sum()/1000),annual_loss_kwh=float(a["loss_w"].sum()/1000),
            annual_pv_dc_kwh=float(available.sum()),annual_ac_kwh=float(a["ac_kw"].sum()),annual_curtail_dc_kwh=float(a["curtail_dc_kw"].sum()),
            violation_hours={str(f):int((flags[:,k]==1).sum()) for k,f in enumerate(a["flag_names"])},any_violation_hours=int(np.any(flags==1,axis=1).sum()),
            min_house_v=float(a["house_ln_v"].min()),max_house_v=float(a["house_ln_v"].max()),max_half_a=float(a["half_current_a"].max()),
            max_neutral_a=float(abs(a["branch_current_complex_a"][:,:,2]).max()),max_balance_kw=float(abs(a["balance_kw"]).max()))
        name="_".join(key+(policy,))+".npz";target=out/name
        check(not target.exists(),"no overwrite")
        np.savez_compressed(target,**a);s.update(archive=name,sha256=sha(target))
        q=audit(a,s,n,profiles,available,policy);q["status"]="PASS"
        summaries.append(s);audits.append(q)
        print("FA53B_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)
    return summaries,audits,count,reuse,shared


def severe_grid_solver(kva,edges,loads,spu,tap):
    check(spu==1. and tap==0,"source/tap reference")
    return solve(kva,edges,[(n,a,b,complex(s.real,s.real*math.tan(math.acos(.95)))) for n,a,b,s in loads],spu,tap)

def run(out):
    report,ref,profiles,p=inputs()
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    witnesses=fixture_gate(ref)
    available=get_resources(p,out)
    grids=[];grid_audits=[];rows=[];audits=[];calls=0;reuse=0;shared=0
    for key,n in sorted(ref.items()):
        h=sorted(n["house_terminals"]);kw=profiles[[n["house_terminals"][x][2] for x in h]].to_numpy()
        s=simulate_case(key,n,profiles.index,kw,out,solver=severe_grid_solver)
        readback(s,out)
        check(s["complete"],"incomplete severe baseline retained; no PV fallback")
        with np.load(out/s["archive"],allow_pickle=False) as ar:
            q=audit_grid(ar,s,n,profiles);a={k:ar[k] for k in ar.files}
        q["status"]="PASS";grids.append(s);grid_audits.append(q)
        print("FA53B_GRID_JSON "+json.dumps(s,allow_nan=False),flush=True)
        r,q,c,z,t=case_pair(key,n,a,available[n["kva"]],profiles,out)
        rows+=r;audits+=q;calls+=c;reuse+=z;shared+=t
    check(len(grids)==len(grid_audits)==10 and len(rows)==len(audits)==20,"scope")
    dump(out/"manifest.json",dict(stage="FA5.3b corrected severe grid/PV-only",commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],
        condition=dict(pf=.95,route_factor=1.6,source_pu=1.,tap=0),annual_states=262800,new_grid_AC=87600,new_PV_AC_calls=calls,new_LP=0,
        reused_zero_output_states=reuse,shared_policy_hours=shared,witnesses=witnesses,resources=p["resources"],grid_cases=grids,grid_audits=grid_audits,cases=rows,audits=audits))
if __name__=="__main__":run(sys.argv[1])
