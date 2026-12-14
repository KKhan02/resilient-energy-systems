"""FA5.4c corrected current-state night RELEASE for five frozen cohorts. Daylight HOLD remains identical. No future load or SOC information."""
import io,os,sys,json,math
from pathlib import Path
import numpy as np
from grid_only import release_check,reference_networks,dump,sha
from geometry import source_geometry
from geometry_severe import source_geometry as severe_geometry
from kernel import CFG,solve,dc_step
from controller import step
from qualify_network_retry import compare
from fa53a import select,store,POLICIES,N
from fa54a import BASES,load_manifest,archive
from audit_fa54c import audit,git_bytes,sha as digest
from fa54b_handoff import verify as verify_predecessor
import opendssdirect as dss
HERE=Path(__file__).resolve().parent
BATCHES=("reference_release","severe_release")
HOLD_BASE="course_project/results/fa54b_pipeline_3192981492/"
RESOURCE="course_project/results/fa53a_pipeline_3192101972/"
DYNAMIC=("voltage_complex_v","branch_current_complex_a","half_current_a","primary_complex_va","root_current_complex_a",
         "loss_w","balance_kw","house_ln_v","status","iterations","flags")

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def inputs(batch):
    check(batch in BATCHES,"predefined batch")
    verify_predecessor()
    gate=release_check();check(gate["technical_gates_required"] and "FA5.4 corrected PV+BESS and sizing" in gate["authorized_stages"],"release")
    r=json.loads((HERE/"FA5_3B_RECEIPT.json").read_text())
    check(r["pipeline_id"]==3192803067 and r["independent_complete_pass"]==30,"severe prior qualification")
    condition="REFERENCE" if batch.startswith("reference") else "SEVERE"
    report,networks,profiles=(source_geometry if condition=="REFERENCE" else severe_geometry)(include_networks=True)
    ref=reference_networks(networks);keys=sorted(ref)

    plan=json.loads((HERE.parents[1]/"config/CR08A_PLAN.json").read_text())
    frozen={(x["assignment"],x["territory"],x["geometry"],"ID_ALTERNATE"):x for x in plan["cases"]}
    check(set(frozen)==set(ref),"fixed hardware cohort")
    chosen=[k for k in keys if frozen[k]["selected_mode"]=="RELEASE"]
    check(len(chosen)==5 and all(frozen[k]["selected_controller"]=="CURRENT_STATE_NIGHT_SUPPORT" for k in chosen),"legacy RELEASE cohort")
    hold_inventory()
    for k in chosen:
        q=frozen[k];n=ref[k]
        check(q["modules"] in (1,2,3,4) and q["selected_reserve_pct"] in (20,40,60) and q["kva"]==n["kva"] and set(q["house_ids"])==set(n["house_terminals"]),"fixed design")
    return condition,report,{k:ref[k] for k in chosen},profiles,frozen

def hold_inventory():
    p=json.loads((HERE/"FA5_4B_RECEIPT.json").read_text())
    raw=git_bytes(HOLD_BASE+"publication_manifest.json")
    check(digest(raw)==p["publication_sha256"],"HOLD receipt hash")
    q=json.loads(raw)
    check(q["pipeline_id"]=="3192981492" and q["annual_states"]==350400 and q["independent_complete_pass"]==40,"HOLD predecessor")
    rows={}
    for x in q["batches"]:
        b=x["batch"];raw=git_bytes(HOLD_BASE+b+"/manifest.json")
        check(digest(raw)==x["sha256"],"HOLD manifest")
        m=json.loads(raw)
        for s in m["cases"]:
            r=next(r for r in q["archives"] if r["batch"]==b and r["archive"]==s["archive"])
            r=dict(r,parts=[dict(z,name=z["name"].removeprefix(b+"/")) for z in r["parts"]])
            rows[(s["condition"],s["case"])]=(b,s,r)
    check(len(rows)==40,"HOLD inventory")
    return rows

def resources():
    p=json.loads((HERE/"FA5_3A_RECEIPT.json").read_text());available={}
    for kva in (3,5):
        name=f"resource_{kva}.npz";raw=git_bytes(RESOURCE+name)
        check(digest(raw)==p["resources"][name],"resource hash")
        with np.load(io.BytesIO(raw),allow_pickle=False) as a:available[kva]=a["available_dc_kw"].copy()
    check(all(v.shape==(N,) and np.isfinite(v).all() and (v>=0).all() for v in available.values()),"resource vector")
    return available

def dispatch(kva,edges,loads,pv,soc,modules,reserve,base_pcc,trial,pv_levels):
    # Identical local-supply, charge, export order as qualified HOLD controller.
    cap=modules*CFG["module_kwh"];eta=CFG["eta_battery"];ei=CFG["eta_inverter"]
    port=min(modules*2.24,5.376,3 if kva==3 else float("inf"))
    avail_dis=min(port,max(0.,soc-cap*reserve)*eta)
    avail_charge=min(port,max(0.,cap-soc)/eta)
    hi,local=pv_levels
    if avail_dis>0 and trial(local)["primary_va"].real/1000>1e-8:
        hi,local=select(kva,edges,loads,pv+avail_dis,base_pcc,trial)
    direct=min(pv,local/ei);dis=max(0.,local/ei-direct)
    check(dis<=avail_dis+1e-9,"HOLD discharge")
    rem=max(0.,pv-direct)
    charge=min(rem,avail_charge) if trial(local)["primary_va"].real/1000<=1e-8 else 0.
    extra=min(max(0.,hi-local),ei*max(0.,rem-charge)) if dis<=1e-10 else 0.
    rows=[]
    for ac in (local+extra,local):
        spill=max(0.,pv+dis-charge-ac/ei)
        after=dc_step(kva,modules,soc,pv,charge,dis,ac,spill)
        if dis>1e-10:check(after>=cap*reserve-1e-8,"reserve crossing")
        rows.append((ac,spill,charge,dis,after))
    check(abs(rows[0][-1]-rows[1][-1])<=1e-12,"policy SOC parity")
    return rows

def safe(o,edges):
    if "safe" in o:return o["safe"]
    if o["violations"]:return False
    nodes={"sec":(0,1,2)}|{ch:ids for _,ch,ids,_,_ in edges}
    for node,ids in nodes.items():
        v=o["v"][node]
        if any(not 114<=abs(v[k]-v[2])<=126 for k in ids if k!=2):return False
        if len(ids)==3 and not 228<=abs(v[0]-v[1])<=252:return False
    return True

def choose(limit,query):
    if query(0.):return 0.,1
    if limit<=1e-10:return 0.,2
    if query(limit):lo=0.;hi=limit
    else:
        lo=0.;hi=None
        for frac in (.25,.5,.75):
            x=limit*frac
            if query(x):hi=x;break
            lo=x
        if hi is None:return 0.,3
    for _ in range(8):
        mid=(lo+hi)/2
        if query(mid):hi=mid
        else:lo=mid
    check(query(hi),"chosen support not feasible")
    return hi,4

def night(kva,edges,loads,pv,soc,modules,reserve,base_pcc,trial):
    cap=modules*5.12;eta=CFG["eta_battery"];ei=CFG["eta_inverter"]
    port=min(modules*2.24,5.376,3 if kva==3 else float("inf"))
    avail=min(port,max(0.,soc-cap*.2)*eta)
    if safe(trial(0.),edges):ac,reason=0.,1
    elif avail<=1e-10:ac,reason=0.,2
    else:
        _,limit=select(kva,edges,loads,avail,base_pcc,trial)
        ac,reason=choose(limit,lambda x:safe(trial(x),edges))
    dis=ac/ei;spill=pv
    after=dc_step(kva,modules,soc,pv,0.,dis,ac,spill)
    check(ac<=1e-10 or safe(trial(ac),edges),"night support feasibility")
    return [(ac,spill,0.,dis,after)]*2,reason

def selftest():
    check(choose(2.,lambda p:True)==(0.,1),"safe")
    check(choose(0.,lambda p:False)==(0.,2),"empty")
    check(choose(2.,lambda p:False)==(0.,3),"adverse")
    x,r=choose(2.,lambda p:p>=.5)
    check(.5<=x<.51 and r==4,"threshold")
    x,r=choose(2.,lambda p:.5<=p<=1.)
    check(.5<=x<.51 and r==4,"interior feasible")
    return 5

def fixtures(ref,frozen,pf):
    check(selftest()==5,"search fixtures")
    check(dss.__version__=="0.9.4","DSS version")
    rows=[]
    for key,n in sorted(ref.items()):
        kva=n["kva"];edges=n["edges"];modules=frozen[key]["modules"];reserve=frozen[key]["selected_reserve_pct"]/100
        cap=modules*5.12
        for w,pv,soc in ((150,3.,cap*.5),(450,0.,cap*.9),(350,.6,cap*reserve),(150,4.5,cap)):
            loads=[(node,leg,2,complex(w*(1+.1*(j%3)),w*(1+.1*(j%3))*math.tan(math.acos(pf))))
                   for j,(h,(node,leg,idx)) in enumerate(sorted(n["house_terminals"].items()))]
            cache={}
            def trial(ac):
                if ac not in cache:cache[ac]=solve(kva,edges,loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
                return cache[ac]
            base=trial(0.)["primary_va"].real/1000
            levels=select(kva,edges,loads,pv,base,trial)
            got,reason=night(kva,edges,loads,pv,soc,modules,reserve,base,trial) if pv<=1e-9 else (dispatch(kva,edges,loads,pv,soc,modules,reserve,base,trial,levels),0)
            for policy,r in zip(POLICIES,got):
                if reason==0:
                    x=step(kva,edges,loads,modules,soc,pv,reserve,policy)
                    expected=[x[k] for k in ("ac_kw","curtail_dc_kw","charge_dc_kw","discharge_dc_kw","soc_after_kwh")]
                    np.testing.assert_allclose(r,expected,rtol=0,atol=1e-8)
                else:
                    check(r[0]<=1e-10 or (not safe(trial(0.),edges) and safe(trial(r[0]),edges)),"night fixture logic")
                q=compare(kva,edges,loads,r[0],1.,0)
                rows.append(dict(case="|".join(key),policy=policy,load_w=w,pv_dc_kw=pv,soc_kwh=soc,decision=reason,status="PASS",**q))
    check(len(rows)==40,"batch fixtures")
    return rows

def run_case(condition,key,n,grid,e,z,hold,available,profiles,modules,reserve,out,pf):
    # Same input, SOC trajectory and local service for the paired export policies.
    for a in (grid,e,z,*hold):
        check(np.all(a["status"]=="CONVERGED"),"prior completeness")
        np.testing.assert_array_equal(a["demand_kw"],grid["demand_kw"])
        np.testing.assert_array_equal(a["timestamp"],grid["timestamp"])
        np.testing.assert_array_equal(a["house_legs"],grid["house_legs"])
    for a in (e,z,*hold):np.testing.assert_array_equal(a["pv_dc_kw"],available)
    states=[{k:v.copy() for k,v in a.items()} for a in (e,z)]
    for a in states:
        for field in ("soc_before_kwh","soc_after_kwh","charge_dc_kw","discharge_dc_kw"):a[field]=np.zeros(N)
        a["night_decision"]=np.zeros(N,dtype=np.int8);a["base_flags"]=grid["flags"].copy()
    previous=np.full(N,np.nan);start=modules*5.12*reserve;count=0;reuse=0;chronology_reuse=0
    for iteration in range(1,31):
        soc=start
        for j,pv in enumerate(available):
            if previous[j]==soc:
                soc=float(states[0]["soc_after_kwh"][j]);chronology_reuse+=1;continue
            previous[j]=soc
            loads=[(n["house_terminals"][h][0],n["house_terminals"][h][1],2,complex(w*1000,w*1000*math.tan(math.acos(pf))))
                   for h,w in zip(sorted(n["house_terminals"]),grid["demand_kw"][j])]
            known={0.:grid}
            for a in (e,z,*hold):known[float(a["ac_kw"][j])]=a
            cache={}
            def trial(ac):
                nonlocal count
                if ac in known:
                    a=known[ac]
                    return dict(primary_va=a["primary_complex_va"][j],v={"sec":a["voltage_complex_v"][j,0,:]},safe=not bool(a["flags"][j].any()))
                if ac not in cache:
                    count+=1;cache[ac]=solve(n["kva"],n["edges"],loads+[("sec",0,1,-complex(ac*1000,0))],1.,0)
                return cache[ac]
            try:
                if pv<=1e-9:
                    pair,reason=night(n["kva"],n["edges"],loads,float(pv),soc,modules,reserve,grid["primary_complex_va"][j].real/1000,trial)
                else:
                    pair=dispatch(n["kva"],n["edges"],loads,float(pv),soc,modules,reserve,
                        grid["primary_complex_va"][j].real/1000,trial,(float(e["ac_kw"][j]),float(z["ac_kw"][j])));reason=0
                for a,(ac,spill,c,d,after) in zip(states,pair):
                    if ac in known:
                        origin=known[ac]
                        for f in DYNAMIC:a[f][j]=origin[f][j]
                        a["ac_kw"][j]=ac;reuse+=1
                    else:store(a,j,trial(ac),ac,n)
                    a["curtail_dc_kw"][j]=spill;a["charge_dc_kw"][j]=c;a["discharge_dc_kw"][j]=d
                    a["soc_before_kwh"][j]=soc;a["soc_after_kwh"][j]=after;a["night_decision"][j]=reason
                    pc=a["primary_complex_va"][j].real/1000
                    check((c<=1e-10 or pc<=1e-8) and (d<=1e-10 or pc>=-1e-8),"PCC battery policy")
                soc=pair[0][-1]
            except Exception as exc:
                dump(out/"failure.json",dict(condition=condition,case="|".join(key),hour=str(grid["timestamp"][j]),iteration=iteration,error=str(exc)))
                raise
        if abs(soc-start)<=1e-8:break
        start=soc
    else:raise RuntimeError("annual cyclic RELEASE initialization did not converge")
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
        s.update(modules=modules,reserve=reserve,mode="RELEASE",condition=condition,cycle_iterations=iteration,
            annual_charge_dc_kwh=float(a["charge_dc_kw"].sum()),annual_discharge_dc_kwh=float(a["discharge_dc_kw"].sum()),
            soc_initial_kwh=float(a["soc_before_kwh"][0]),soc_final_kwh=float(a["soc_after_kwh"][-1]),
            night_support_hours=int((a["night_decision"]==4).sum()),below_reserve_support_hours=int(((a["night_decision"]==4)&(a["soc_after_kwh"]<modules*5.12*reserve-1e-8)).sum()),night_no_feasible_hours=int((a["night_decision"]==3).sum()))
        name="_".join(key+(policy,))+".npz";target=out/name
        check(not target.exists(),"no overwrite")
        np.savez_compressed(target,**a);s.update(archive=name,sha256=sha(target))
        q=audit(a,s,n,profiles,available,policy,modules,reserve,pf);q["status"]="PASS"
        summaries.append(s);audits.append(q)
        print("FA54C_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)

    return summaries,audits,count,reuse,chronology_reuse

def run(batch,out):
    condition,report,ref,profiles,frozen=inputs(batch);pf=.98 if condition=="REFERENCE" else .95
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    witnesses=fixtures(ref,frozen,pf);available=resources();inventory=hold_inventory()
    gb,pb=BASES[condition];gm,gr=load_manifest(gb);pm,pr=load_manifest(pb)
    gs={s["case"]:s for s in (gm["cases"] if condition=="REFERENCE" else gm["grid_cases"])}
    ps={s["case"]:s for s in pm["cases"]}
    rows=[];audits=[];calls=0;reused=0;cached=0
    for key,n in sorted(ref.items()):
        k="|".join(key);q=frozen[key]
        a=archive(gb,gs[k],gr);e=archive(pb,ps[k+"|SURPLUS_EXPORT"],pr);z=archive(pb,ps[k+"|MATCHED_ZERO_EXPORT"],pr)
        held=[]
        for policy in POLICIES:
            b,s,r=inventory[(condition,k+"|"+policy)]
            held.append(archive(HOLD_BASE+b+"/",s,{s["archive"]:r}))
        r,v,c,u,t=run_case(condition,key,n,a,e,z,held,available[n["kva"]],profiles,q["modules"],q["selected_reserve_pct"]/100,out,pf)
        rows+=r;audits+=v;calls+=c;reused+=u;cached+=t
    check(len(rows)==len(audits)==10 and sum(s["hours"] for s in rows)==87600,"batch membership")
    dump(out/"manifest.json",dict(stage="FA5.4c fixed RELEASE",batch=batch,condition=condition,commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],
        annual_states=87600,new_AC_calls=calls,reused_electrical_evaluations=reused,reused_chronology_steps=cached,new_LP=0,witnesses=witnesses,cases=rows,audits=audits))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
