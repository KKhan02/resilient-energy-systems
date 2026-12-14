"""Final bounded course DER source-voltage sensitivity. Reference geometry/PF only."""
import os,sys,json,math,time
from pathlib import Path
import numpy as np
from grid_only import dump,sha,release_check,reference_networks
from geometry import source_geometry
from kernel import solve
from fa53a import select,store
from fa54a import load_manifest,archive
from fa54c import dispatch,night,safe,resources,DYNAMIC,selftest
from controller import step
from qualify_network_retry import compare
from audit_fa56_pv import audit as audit_pv
from audit_fa56_hold import audit as audit_hold
from audit_fa56_release import audit as audit_release
from audit_fa54c import git_bytes,sha as digest
HERE=Path(__file__).resolve().parent
BASE="course_project/results/fa52b1_pipeline_3191950763/"
BATCHES=("SOURCE_LOW","SOURCE_HIGH")
SOURCES=dict(SOURCE_LOW=.97,SOURCE_HIGH=1.03)
POLICY="SURPLUS_EXPORT";N=8760;PF=.98
KEYS=[("A0","106039","mapped","ID_ALTERNATE"),("A1","113699","mapped","ID_ALTERNATE"),("A1","94022","mapped","ID_ALTERNATE"),("SHARED","92395","mst","ID_ALTERNATE"),("SHARED","92395","star","ID_ALTERNATE")]
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def inputs(batch):
    check(batch in BATCHES,"batch")
    gate=release_check();check(gate["technical_gates_required"] and "FA5.2 approved sensitivities" in gate["authorized_stages"],"release")
    p=json.loads((HERE/"FA5_2B1_RECEIPT.json").read_text())
    check(p["pipeline_id"]==3191950763 and p["independent_complete_pass"]==20,"source baseline receipt")
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    plan=json.loads((HERE.parents[1]/"config/CR08A_PLAN.json").read_text())
    frozen={(q["assignment"],q["territory"],q["geometry"],"ID_ALTERNATE"):q for q in plan["cases"]}
    check(set(frozen)==set(ref),"design inventory")
    for k in KEYS:check(frozen[k]["kva"]==ref[k]["kva"] and set(frozen[k]["house_ids"])==set(ref[k]["house_terminals"]),"design identity")
    return SOURCES[batch],report,{k:ref[k] for k in KEYS},profiles,frozen
def load_at(n,kw):
    return [(n["house_terminals"][h][0],n["house_terminals"][h][1],2,complex(w*1000,w*1000*math.tan(math.acos(PF)))) for h,w in zip(sorted(n["house_terminals"]),kw)]
def fixtures(ref,frozen,spu):
    check(selftest()==5,"search fixtures")
    rows=[]
    for key,n in ref.items():
        q=frozen[key];kva=n["kva"];mods=q["modules"];reserve=q["selected_reserve_pct"]/100;mode=q["selected_mode"]
        for w,pv,frac in ((.15,3.,.5),(.45,0.,.9),(.35,.6,reserve),(.15,4.5,1.)):
            loads=load_at(n,[w*(1+.1*(i%3)) for i in range(len(n["house_terminals"]))])
            cache={}
            def trial(ac):
                if ac not in cache:cache[ac]=solve(kva,n["edges"],loads+[("sec",0,1,-complex(ac*1000,0))],spu,0)
                return cache[ac]
            base=trial(0.)["primary_va"].real/1000;levels=select(kva,n["edges"],loads,pv,base,trial);soc=mods*5.12*frac
            if mode=="RELEASE" and pv<=1e-9:
                pair,reason=night(kva,n["edges"],loads,pv,soc,mods,reserve,base,trial)
                check(pair[0][0]<=1e-10 or (not safe(trial(0.),n["edges"]) and safe(trial(pair[0][0]),n["edges"])),"night fixture")
            else:
                pair=dispatch(kva,n["edges"],loads,pv,soc,mods,reserve,base,trial,levels);reason=0
                x=step(kva,n["edges"],loads,mods,soc,pv,reserve,POLICY,source_pu=spu,tap=0)
                np.testing.assert_allclose(pair[0],[x[k] for k in ("ac_kw","curtail_dc_kw","charge_dc_kw","discharge_dc_kw","soc_after_kwh")],rtol=0,atol=1e-8)
            x=step(kva,n["edges"],loads,0,0.,pv,.2,POLICY,source_pu=spu,tap=0);check(abs(x["ac_kw"]-levels[0])<1e-8,"PV fixture")
            for kind,ac in (("PV",levels[0]),("BESS",pair[0][0])):
                rows.append(dict(case="|".join(key),kind=kind,source_pu=spu,load_kw=w,pv_dc_kw=pv,status="PASS",**compare(kva,n["edges"],loads,ac,spu,0)))
    check(len(rows)==8*len(ref),"witness scope")
    return rows
def summarize(a,key,batch,kind,mods,reserve,mode,it):
    p=a["primary_complex_va"].real/1000;f=a["flags"]
    s=dict(case="|".join(key+(batch,kind,POLICY)),geometry_case="|".join(key),kind=kind,source_pu=SOURCES[batch],tap=0,fixture=False,hours=N,converged=N,unresolved=0,complete=True,annual_feasible=not bool(f.any()),
        scheduled_demand_kwh=float(a["demand_kw"].sum()),converged_demand_kwh=float(a["demand_kw"].sum()),unresolved_demand_kwh=0.,
        known_net_grid_kwh=float(p.sum()),annual_net_grid_kwh=float(p.sum()),annual_import_kwh=float(np.maximum(p,0).sum()),annual_export_kwh=float(np.maximum(-p,0).sum()),
        known_loss_kwh=float(a["loss_w"].sum()/1000),annual_loss_kwh=float(a["loss_w"].sum()/1000),annual_pv_dc_kwh=float(a["pv_dc_kw"].sum()),annual_ac_kwh=float(a["ac_kw"].sum()),annual_curtail_dc_kwh=float(a["curtail_dc_kw"].sum()),
        violation_hours={str(x):int((f[:,j]==1).sum()) for j,x in enumerate(a["flag_names"])},any_violation_hours=int(f.any(1).sum()),
        min_house_v=float(a["house_ln_v"].min()),max_house_v=float(a["house_ln_v"].max()),max_half_a=float(a["half_current_a"].max()),max_neutral_a=float(abs(a["branch_current_complex_a"][:,:,2]).max()),max_balance_kw=float(abs(a["balance_kw"]).max()))
    if kind=="BESS":
        s.update(modules=mods,reserve=reserve,mode=mode,cycle_iterations=it,annual_charge_dc_kwh=float(a["charge_dc_kw"].sum()),annual_discharge_dc_kwh=float(a["discharge_dc_kw"].sum()),soc_initial_kwh=float(a["soc_before_kwh"][0]),soc_final_kwh=float(a["soc_after_kwh"][-1]))
        if mode=="RELEASE":s.update(night_support_hours=int((a["night_decision"]==4).sum()),below_reserve_support_hours=int(((a["night_decision"]==4)&(a["soc_after_kwh"]<mods*5.12*reserve-1e-8)).sum()),night_no_feasible_hours=int((a["night_decision"]==3).sum()))
    return s
def audit(a,s,n,profiles,available):
    spu=s["source_pu"]
    if s["kind"]=="PV":return audit_pv(a,s,n,profiles,available,POLICY,spu)
    fn=audit_release if s["mode"]=="RELEASE" else audit_hold
    return fn(a,s,n,profiles,available,POLICY,s["modules"],s["reserve"],PF,spu)
def simulate(batch,key,n,q,grid,available,profiles,out,deadline):
    spu=SOURCES[batch];kva=n["kva"];edges=n["edges"];mods=q["modules"];reserve=q["selected_reserve_pct"]/100;mode=q["selected_mode"]
    check(np.all(grid["status"]=="CONVERGED"),"source grid complete")
    pv={k:v.copy() for k,v in grid.items()};pv.update(pv_dc_kw=available.copy(),ac_kw=np.zeros(N),curtail_dc_kw=np.zeros(N))
    levels=np.zeros((N,2));calls=0;reuse=0;chronology=0
    rows=[];audits=[]
    def budget(phase,j):
        if time.monotonic()>=deadline:
            dump(out/"budget_stop.json",dict(case="|".join(key),batch=batch,phase=phase,hour=int(j),new_AC_calls=calls))
            raise TimeoutError("Cooperative scientific time budget reached; preserve qualified archives")
    def progress(phase,j,cycle=0):
        budget(phase,j)
        if j%168==0:
            print("FA56_PROGRESS_JSON "+json.dumps(dict(batch=batch,case="|".join(key),phase=phase,hour=j,cycle=cycle,new_AC_calls=calls,reused_electrical_evaluations=reuse,reused_chronology_steps=chronology)),flush=True)
    def preserve(kind,ar,it):
        s=summarize(ar,key,batch,kind,mods,reserve,mode,it)
        name=s["case"].replace("|","_")+".npz";target=out/name;check(not target.exists(),"no overwrite")
        temp=out/(name+".tmp")
        with temp.open("xb") as f:np.savez_compressed(f,**ar)
        temp.replace(target);s.update(archive=name,sha256=sha(target))
        v=audit(ar,s,n,profiles,available);v["status"]="PASS"
        rows.append(s);audits.append(v)
        dump(out/(kind+"_qualified.json"),dict(case=s,audit=v,source_commit=os.environ["CI_COMMIT_SHA"],batch=batch,geometry_case="|".join(key)))
        print("FA56_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)
    def trial_for(j,known):
        loads=load_at(n,grid["demand_kw"][j]);cache={}
        def trial(ac):
            nonlocal calls
            budget('AC trial',j)
            if ac in known:
                a=known[ac];return dict(primary_va=a["primary_complex_va"][j],v={"sec":a["voltage_complex_v"][j,0,:]},safe=not bool(a["flags"][j].any()))
            if ac not in cache:
                calls+=1;cache[ac]=solve(kva,edges,loads+[("sec",0,1,-complex(ac*1000,0))],spu,0)
            return cache[ac]
        return loads,trial
    for j,g in enumerate(available):
        progress('PV',j)
        if g==0:reuse+=1;continue
        loads,trial=trial_for(j,{0.:grid});h,l=select(kva,edges,loads,float(g),grid["primary_complex_va"][j].real/1000,trial)
        levels[j]=h,l
        if h>0:store(pv,j,trial(h),h,n)
        else:reuse+=1
        pv["curtail_dc_kw"][j]=max(0.,g-h/.95)
    preserve('PV',pv,0)
    a={k:v.copy() for k,v in pv.items()}
    for f in ("soc_before_kwh","soc_after_kwh","charge_dc_kw","discharge_dc_kw"):a[f]=np.zeros(N)
    if mode=="RELEASE":a["night_decision"]=np.zeros(N,dtype=np.int8);a["base_flags"]=grid["flags"].copy()
    previous=np.full(N,np.nan);start=mods*5.12*reserve
    for it in range(1,31):
        soc=start
        for j,g in enumerate(available):
            progress('BESS',j,it)
            if previous[j]==soc:soc=float(a["soc_after_kwh"][j]);chronology+=1;continue
            previous[j]=soc;known={0.:grid,float(pv["ac_kw"][j]):pv};loads,trial=trial_for(j,known)
            base=grid["primary_complex_va"][j].real/1000
            try:
                if mode=="RELEASE" and g<=1e-9:pair,reason=night(kva,edges,loads,float(g),soc,mods,reserve,base,trial)
                else:pair=dispatch(kva,edges,loads,float(g),soc,mods,reserve,base,trial,levels[j]);reason=0
                ac,spill,c,d,after=pair[0]
                if ac in known:
                    for f in DYNAMIC:a[f][j]=known[ac][f][j]
                    a["ac_kw"][j]=ac;reuse+=1
                else:store(a,j,trial(ac),ac,n)
                a["soc_before_kwh"][j]=soc;a["soc_after_kwh"][j]=after;a["charge_dc_kw"][j]=c;a["discharge_dc_kw"][j]=d;a["curtail_dc_kw"][j]=spill
                if mode=="RELEASE":a["night_decision"][j]=reason
                soc=after
            except Exception as exc:
                dump(out/"failure.json",dict(case="|".join(key),batch=batch,hour=str(grid["timestamp"][j]),error=str(exc)));raise
        if abs(soc-start)<=1e-8:break
        start=soc
    else:raise RuntimeError("cyclic SOC")
    preserve('BESS',a,it)
    return rows,audits,calls,reuse,chronology

PAIRS={"source_low_3":["SOURCE_LOW",["A1","94022","mapped","ID_ALTERNATE"]],"source_low_4":["SOURCE_LOW",["SHARED","92395","mst","ID_ALTERNATE"]],"source_low_5":["SOURCE_LOW",["SHARED","92395","star","ID_ALTERNATE"]],"source_high_1":["SOURCE_HIGH",["A0","106039","mapped","ID_ALTERNATE"]],"source_high_2":["SOURCE_HIGH",["A1","113699","mapped","ID_ALTERNATE"]],"source_high_3":["SOURCE_HIGH",["A1","94022","mapped","ID_ALTERNATE"]],"source_high_4":["SOURCE_HIGH",["SHARED","92395","mst","ID_ALTERNATE"]],"source_high_5":["SOURCE_HIGH",["SHARED","92395","star","ID_ALTERNATE"]]}
RECOVERED="course_project/results/fa56_recovery_pipeline_3198348104/"
def recovered_receipt():
    r=json.loads((HERE/"FA56_RECOVERY_RECEIPT.json").read_text())
    raw=git_bytes(RECOVERED+"publication_manifest.json");check(digest(raw)==r["publication_sha256"],"recovered publication hash")
    p=json.loads(raw);m,records=load_manifest(RECOVERED)
    check(p["pipeline_id"]=="3198348104" and p["independent_complete_pass"]==4 and p["annual_states"]==35040 and p["new_AC"]==0 and len(m["cases"])==4 and all(x["status"]=="PASS" for x in m["audits"]),"recovered qualification")
    check(set(x["case"] for x in m["cases"])=={"|".join(k+("SOURCE_LOW",kind,POLICY)) for k in KEYS[:2] for kind in ("PV","BESS")},"recovered scope")
    return p,m,records
def pair_inputs(pair):
    check(pair in PAIRS,"pair identity")
    batch,k=PAIRS[pair];key=tuple(k);spu,report,ref,profiles,frozen=inputs(batch)
    recovered_receipt()
    return batch,key,spu,report,ref[key],profiles,frozen[key]
def run(pair,out):
    deadline=time.monotonic()+40*60
    batch,key,spu,report,n,profiles,q=pair_inputs(pair);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    witnesses=fixtures({key:n},{key:q},spu)
    dump(out/"witnesses.json",dict(pair=pair,batch=batch,source_commit=os.environ["CI_COMMIT_SHA"],witnesses=witnesses))
    available=resources();m,r=load_manifest(BASE);gs={s["case"]:s for s in m["cases"]}
    s=gs["|".join(key+(batch,))];check(s["source_pu"]==spu,"source identity");grid=archive(BASE,s,r)
    rows,audits,calls,reuse,chron=simulate(batch,key,n,q,grid,available[n["kva"]],profiles,out,deadline)
    check(len(rows)==len(audits)==2,"pair scope")
    dump(out/"manifest.json",dict(stage="FA5.6 overnight pair",pair=pair,batch=batch,source_pu=spu,commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],annual_states=17520,new_AC_calls=calls,reused_electrical_evaluations=reuse,reused_chronology_steps=chron,new_LP=0,witnesses=witnesses,cases=rows,audits=audits))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
