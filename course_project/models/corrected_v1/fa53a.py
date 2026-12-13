"""FA5.3a reference PV-only annual comparison, using the qualified LL injection.
Reuse exact grid-only states at zero available DC. No battery, optimization, or
voltage-targeted curtailment. Retain physical screen exceedances.
"""
import io,os,sys,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from grid_only import release_check,reference_networks,dump,sha
from geometry import source_geometry
from kernel import CFG,solve,tracker,pv_available
from controller import step
from resource_consumer import load_resource
from qualify_network_retry import compare
from audit_fa53 import audit,git_bytes,sha as digest
import opendssdirect as dss
HERE=Path(__file__).resolve().parent
BASE="course_project/results/fa51_pipeline_3190604982/"
POLICIES=("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT")
N=8760
def check(ok,msg):
    if not ok:raise AssertionError(msg)

def inputs():
    g=release_check()
    check(g["technical_gates_required"] and "FA5.3 corrected PV-only" in g["authorized_stages"],"release")
    p=json.loads((HERE/"FA5_2B1_RECEIPT.json").read_text())
    check(p["pipeline_id"]==3191950763 and p["converged"]==175200 and p["independent_complete_pass"]==20,"source sensitivity receipt")
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    w=json.loads((HERE/"FA4_4_QUALIFIED_WITNESSES.json").read_text())
    passed={(r["key"],r["case"]) for r in w if r["status"]=="PASS"}
    check(len(w)==110 and all(("|".join(k),c) in passed for k in ref for c in ("GRID","PV_EXPORT","PV_ZERO")),"witness scope")
    return report,ref,profiles

def device_resource(out):
    weather,r=load_resource()
    rows={}
    for kva in (3,5):
        strings=CFG["strings"][str(kva)]
        dc=np.empty(N);tracker_dc=np.empty(N)
        for j,(g,t) in enumerate(weather.to_numpy()):
            try:
                tracker_dc[j]=sum(tracker(int(n),float(g),float(t)) for n in strings)
                dc[j]=min(CFG["pv_port_kw"],tracker_dc[j])*CFG["pv_loss_factor"]
            except Exception as e:
                dump(out/"resource_failure.json",dict(kva=kva,hour=str(weather.index[j]),poa=float(g),cell_c=float(t),error=str(e)))
                raise
        check(np.isfinite(dc).all() and (dc>=0).all() and (dc<=6.5*.8+1e-9).all(),"device DC range")
        check(np.all(dc[weather.poa_w_m2.to_numpy()==0]==0),"zero irradiance")
        rows[kva]=dc
        dump(out/("resource_"+str(kva)+".json"),dict(kva=kva,strings=strings,resource=r,tracker_dc_kwh=float(tracker_dc.sum()),
            available_dc_kwh=float(dc.sum()),max_dc_kw=float(dc.max()),zero_dc_hours=int((dc==0).sum())))
        np.savez_compressed(out/("resource_"+str(kva)+".npz"),timestamp=weather.index.astype(str).to_numpy(dtype="U19"),
            poa=weather.poa_w_m2.to_numpy(),cell_c=weather.cell_c.to_numpy(),tracker_dc_kw=tracker_dc,available_dc_kw=dc)
    return rows

def select(kva,edges,loads,pv,base_pcc,trial):
    # Reuse the archived zero-injection PCC as the left bracket.
    # Return maximal device-admissible PV output and the matched zero-export output.
    hi=min(float(kva),5.,CFG["eta_inverter"]*pv)
    check(base_pcc>=-1e-8,"grid-only PCC")
    if hi==0:return 0.,0.
    def pcc(ac):return base_pcc if ac==0 else trial(ac)["primary_va"].real/1000
    def margin(ac):
        if ac==0:return -1.
        v=trial(ac)["v"]["sec"]
        return ac-CFG["inverter_current_a"]*abs(v[0]-v[1])/1000
    if margin(hi)>0:hi=brentq(margin,0,hi,xtol=1e-12)
    if pcc(hi)>=0:return hi,hi
    probes=[float(x) for x in np.linspace(0,hi,5)]
    pc=[pcc(x) for x in probes]
    check(all(b<=a+1e-9 for a,b in zip(pc,pc[1:])),"nonmonotone export bracket")
    zero=brentq(pcc,0,hi,xtol=1e-12)
    check(pcc(zero)>=-1e-8,"zero export boundary")
    return hi,zero

def fixture_gate(ref):
    check(dss.__version__=="0.9.4","DSS version")
    rows=[]
    for key,n in sorted(ref.items()):
        for scale,g,t in ((150,800.,45.),(300,200.,35.)):
            kva=n["kva"];edges=n["edges"];loads=[(node,leg,2,complex(w,w*math.tan(math.acos(.98))))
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
                print("FA53A_WITNESS_JSON "+json.dumps(rows[-1],allow_nan=False),flush=True)
    check(len(rows)==40,"fixture count")
    return rows

def load_baseline(s,rec):
    buf=bytearray()
    for j,part in enumerate(rec["parts"]):
        check(part["name"]==s["archive"]+".part"+str(j).zfill(3),"ordered baseline part")
        data=git_bytes(BASE+part["name"])
        check(len(data)==part["bytes"] and digest(data)==part["sha256"],"baseline part")
        buf.extend(data)
    check(len(buf)==rec["bytes"] and digest(buf)==rec["sha256"]==s["sha256"],"baseline archive")
    with np.load(io.BytesIO(buf),allow_pickle=False) as a:return {k:a[k] for k in a.files}

def store(a,j,o,ac,n):
    nodes=a["nodes"];ni={str(node):i for i,node in enumerate(nodes)};edges=n["edges"];terms=n["house_terminals"]
    for k,node in enumerate(nodes):
        mask=a["node_mask"][k];a["voltage_complex_v"][j,k,mask]=o["v"][str(node)][mask]
    for k,e in enumerate(edges):
        mask=a["branch_mask"][k];a["branch_current_complex_a"][j,k,mask]=o["branch"][e[1]][mask]
    a["half_current_a"][j]=o["half_a"];a["primary_complex_va"][j]=o["primary_va"];a["root_current_complex_a"][j]=o["root_i"]
    a["loss_w"][j]=[o["line_w"],o["coil_w"],o["excitation_w"]]
    a["balance_kw"][j]=o["primary_va"].real/1000+ac-a["demand_kw"][j].sum()-a["loss_w"][j].sum()/1000
    check(abs(a["balance_kw"][j])<=.002,"AC balance")
    hv=[abs(o["v"][terms[h][0]][terms[h][1]]-o["v"][terms[h][0]][2]) for h in sorted(terms)]
    a["house_ln_v"][j]=hv
    ln=[abs(o["v"][str(node)][k]-o["v"][str(node)][2]) for node in nodes for k in (0,1) if a["node_mask"][ni[str(node)],k]]
    ll=[abs(o["v"][str(node)][0]-o["v"][str(node)][1]) for node in nodes if a["node_mask"][ni[str(node)]].all()]
    outside=lambda x,lo,hi:any(v<lo or v>hi for v in x)
    a["flags"][j]=[outside(hv,114,126),outside(ln,114,126),outside(ll,228,252),
        "HALF_WINDING" in o["violations"],"PRIMARY_CURRENT" in o["violations"],any(x.startswith("CONDUCTOR:") for x in o["violations"])]
    a["iterations"][j]=o["iterations"];a["ac_kw"][j]=ac

def case_pair(key,n,baseline,available,profiles,out):
    states=[{k:v.copy() for k,v in baseline.items()} for _ in POLICIES]
    for a in states:
        a["pv_dc_kw"]=available.copy();a["ac_kw"]=np.zeros(N);a["curtail_dc_kw"]=np.zeros(N)
    count=0;reuse=0;shared=0
    for j,pv in enumerate(available):
        if pv==0:reuse+=2;continue
        loads=[(n["house_terminals"][h][0],n["house_terminals"][h][1],2,complex(w*1000,w*1000*math.tan(math.acos(.98))))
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
        print("FA53A_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)
    return summaries,audits,count,reuse,shared

def run(out):
    report,ref,profiles=inputs()
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    witnesses=fixture_gate(ref)
    available=device_resource(out)
    raw=git_bytes(BASE+"manifest.json");m=json.loads(raw);pub=json.loads(git_bytes(BASE+"publication_manifest.json"))
    check(digest(raw)==pub["manifest_sha256"],"baseline manifest")
    records={x["archive"]:x for x in pub["archives"]}
    rows=[];audits=[];calls=0;reuse=0;shared=0
    for s in m["cases"]:
        key=tuple(s["case"].split("|"));n=ref[key];a=load_baseline(s,records[s["archive"]])
        r,q,c,z,t=case_pair(key,n,a,available[n["kva"]],profiles,out)
        rows+=r;audits+=q;calls+=c;reuse+=z;shared+=t
    check(len(rows)==len(audits)==20 and sum(s["hours"] for s in rows)==175200,"annual scope")
    resources={f"resource_{k}.{ext}":sha(out/f"resource_{k}.{ext}") for k in (3,5) for ext in ("json","npz")}
    dump(out/"manifest.json",dict(stage="FA5.3a corrected PV-only reference",commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],
        annual_states=175200,new_AC_calls=calls,new_LP=0,reused_zero_output_states=reuse,shared_policy_hours=shared,witnesses=witnesses,resources=resources,cases=rows,audits=audits))
if __name__=="__main__":run(sys.argv[1])
