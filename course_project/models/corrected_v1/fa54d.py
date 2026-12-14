"""FA5.4d bounded candidate sizing replay, same corrected RELEASE controller.
Only changed frozen module counts; preserve exact prior grid, PV, HOLD and RELEASE states.
"""
import json,os,sys,math
from pathlib import Path
import numpy as np
import opendssdirect as dss
from fa54c import inputs as release_inputs,resources,hold_inventory,HOLD_BASE,BASES,load_manifest,archive,run_case,check,night,dispatch,select,step,compare,solve,selftest,POLICIES,N
from fa54c import safe
from grid_only import dump
from audit_fa54c import git_bytes,sha
HERE=Path(__file__).resolve().parent
RELEASE_BASE="course_project/results/fa54c_pipeline_3194763244/"
BATCHES=("reference_size","severe_size")

def release_inventory():
    r=json.loads((HERE/"FA5_4C_RECEIPT.json").read_text())
    raw=git_bytes(RELEASE_BASE+"publication_manifest.json")
    check(sha(raw)==r["publication_sha256"],"RELEASE receipt")
    p=json.loads(raw)
    check(p["pipeline_id"]=="3194763244" and p["independent_complete_pass"]==20 and p["annual_states"]==175200,"RELEASE qualification")
    rows={}
    for x in p["batches"]:
        b=x["batch"];raw=git_bytes(RELEASE_BASE+b+"/manifest.json")
        check(sha(raw)==x["sha256"],"RELEASE manifest")
        m=json.loads(raw)
        for s in m["cases"]:
            rec=next(q for q in p["archives"] if q["batch"]==b and q["archive"]==s["archive"])
            rec=dict(rec,parts=[dict(z,name=z["name"].removeprefix(b+"/")) for z in rec["parts"]])
            rows[(s["condition"],s["case"])]=(b,s,rec)
    check(len(rows)==20,"RELEASE scope")
    return rows

def candidates():
    p=json.loads((HERE/"FA5_4D_CANDIDATES.json").read_text())
    r=json.loads((HERE/"FA5_4A_RECEIPT.json").read_text())
    raw=git_bytes("course_project/results/fa54a_pipeline_3192940671/energy_screen.json")
    check(sha(raw)==r["files"]["energy_screen.json"],"screen hash")
    rows=json.loads(raw)["rows"];check(len(rows)==400,"screen scope")
    selected={}
    for s in p["selected"]:
        gains=[]
        for cond in ("REFERENCE","SEVERE"):
            b=sorted([x for x in rows if x["case"]==s["case"] and x["condition"]==cond and x["reserve"]==s["reserve"] and x["policy"]=="MATCHED_ZERO_EXPORT"],key=lambda x:x["modules"])
            check([x["modules"] for x in b]==list(range(5)) and all(x["frozen_modules"]==s["frozen_modules"] and x["frozen_mode"]==s["mode"] for x in b),"screen identity")
            gains.append([b[0]["import_kwh"]-x["import_kwh"] for x in b])
        np.testing.assert_allclose(gains,s["gains"],rtol=0,atol=1e-8)
        n=next(n for n in range(5) if all(g[n]>=.95*g[4]-1e-8 for g in gains))
        check(n==s["candidate_modules"],"95% candidate rule")
        if n!=s["frozen_modules"]:selected[tuple(s["case"].split("|"))]=s
    check(len(p["selected"])==10 and len(selected)==p["changed_count"]==4,"candidate scope")
    return selected

def inputs(batch):
    check(batch in BATCHES,"predefined batch")
    condition,report,ref,profiles,frozen=release_inputs(batch.replace("_size","_release"))
    selected=candidates();check(set(selected)<=set(ref),"RELEASE candidates")
    design={}
    for k,s in selected.items():
        q=frozen[k]
        check(q["modules"]==s["frozen_modules"] and q["selected_mode"]==s["mode"]=="RELEASE" and q["selected_reserve_pct"]/100==s["reserve"]==.6,"frozen match")
        design[k]=dict(q,modules=s["candidate_modules"])
    release_inventory()
    return condition,report,{k:ref[k] for k in selected},profiles,design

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
    check(len(rows)==32,"batch fixtures")
    return rows


def run(batch,out):
    condition,report,ref,profiles,design=inputs(batch);pf=.98 if condition=="REFERENCE" else .95
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    witnesses=fixtures(ref,design,pf);available=resources();hi=hold_inventory();ri=release_inventory()
    gb,pb=BASES[condition];gm,gr=load_manifest(gb);pm,pr=load_manifest(pb)
    gs={s["case"]:s for s in (gm["cases"] if condition=="REFERENCE" else gm["grid_cases"])};ps={s["case"]:s for s in pm["cases"]}
    rows=[];audits=[];calls=0;reused=0;cached=0
    for key,n in sorted(ref.items()):
        k="|".join(key);q=design[key]
        a=archive(gb,gs[k],gr);e=archive(pb,ps[k+"|SURPLUS_EXPORT"],pr);z=archive(pb,ps[k+"|MATCHED_ZERO_EXPORT"],pr)
        held=[]
        for origin,inv in ((HOLD_BASE,hi),(RELEASE_BASE,ri)):
            for policy in POLICIES:
                b,s,r=inv[(condition,k+"|"+policy)]
                held.append(archive(origin+b+"/",s,{s["archive"]:r}))
        r,v,c,u,t=run_case(condition,key,n,a,e,z,held,available[n["kva"]],profiles,q["modules"],q["selected_reserve_pct"]/100,out,pf)
        rows+=r;audits+=v;calls+=c;reused+=u;cached+=t
    check(len(rows)==len(audits)==8 and sum(s["hours"] for s in rows)==70080,"batch scope")
    dump(out/"manifest.json",dict(stage="FA5.4d candidate RELEASE",batch=batch,condition=condition,commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],annual_states=70080,new_AC_calls=calls,reused_electrical_evaluations=reused,reused_chronology_steps=cached,new_LP=0,witnesses=witnesses,cases=rows,audits=audits))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
