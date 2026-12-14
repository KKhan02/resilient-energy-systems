"""FA5.5a: conditional 24-hour outage energy adequacy from exact corrected SOC.
No island power flow, dynamics, protection, actual outage probabilities or LP.
"""
import json,sys,os
from pathlib import Path
import numpy as np
from grid_only import release_check,dump
from kernel import CFG
from fa54a import archive
from fa54c import hold_inventory,HOLD_BASE,resources,POLICIES
from fa54d import release_inventory,RELEASE_BASE,candidates
from audit_fa54c import sha,git_bytes
HERE=Path(__file__).resolve().parent
BATCHES=("reference_fixed","severe_fixed","reference_candidate","severe_candidate")
N=8760;D=24;K=N-D+1
ETA=CFG["eta_battery"];EI=CFG["eta_inverter"]
def check(ok,msg):
    if not ok:raise AssertionError(msg)

def candidate_inventory():
    r=json.loads((HERE/"FA5_4D_RECEIPT.json").read_text())
    root="course_project/results/fa54d_pipeline_"+str(r["pipeline_id"])+"/"
    raw=git_bytes(root+"publication_manifest.json")
    check(sha(raw)==r["publication_sha256"],"candidate publication hash")
    p=json.loads(raw)
    check(str(p["pipeline_id"])==str(r["pipeline_id"]) and p["stage"]=="FA5.4d" and p["annual_states"]==140160 and p["independent_complete_pass"]==16,"candidate scope")
    rows={}
    for x in p["batches"]:
        b=x["batch"];raw=git_bytes(root+b+"/manifest.json")
        check(sha(raw)==x["sha256"],"candidate manifest hash")
        m=json.loads(raw)
        for s in m["cases"]:
            rec=next(q for q in p["archives"] if q["batch"]==b and q["archive"]==s["archive"])
            rec=dict(rec,parts=[dict(z,name=z["name"].removeprefix(b+"/")) for z in rec["parts"]])
            rows[(s["condition"],s["case"])]=(root+b+"/",s,rec)
    check(len(rows)==16,"candidate inventory")
    return rows

def inventory(batch):
    check(batch in BATCHES,"batch")
    gate=release_check();check(gate["technical_gates_required"] and "FA5.5 conditional resilience" in gate["authorized_stages"],"release")
    cond="REFERENCE" if batch.startswith("reference") else "SEVERE"
    hold={(c,k):(HOLD_BASE+b+"/",s,r) for (c,k),(b,s,r) in hold_inventory().items()}
    rel={(c,k):(RELEASE_BASE+b+"/",s,r) for (c,k),(b,s,r) in release_inventory().items()}
    fixed=dict(hold);fixed.update(rel)
    plan=json.loads((HERE.parents[1]/"config/CR08A_PLAN.json").read_text())
    design={"|".join((x["assignment"],x["territory"],x["geometry"],"ID_ALTERNATE")):x for x in plan["cases"]}
    changed={"|".join(k):v for k,v in candidates().items()}
    if batch.endswith("fixed"):
        records=fixed;names=set(design)
    else:
        records=candidate_inventory();names=set(changed)
    check(len(names)==(10 if batch.endswith("fixed") else 4),"design membership")
    out={}
    for key in sorted(names):
        x=design[key];mods=x["modules"] if batch.endswith("fixed") else changed[key]["candidate_modules"]
        pair=[]
        for pol in POLICIES:
            path,s,r=records[(cond,key+"|"+pol)]
            check(s["case"]==key+"|"+pol and s["condition"]==cond and s["mode"]==x["selected_mode"] and s["modules"]==mods and s["reserve"]==x["selected_reserve_pct"]/100 and s["complete"] and s["converged"]==N,"annual source identity")
            pair.append((path,s,r))
        out[key]=(x["kva"],mods,pair)
    return cond,out

def load_inputs(entry,kva,mods,available):
    path,s,r=entry;a=archive(path,s,{s["archive"]:r})
    d=a["demand_kw"].sum(1);g=a["pv_dc_kw"];start=a["soc_before_kwh"];end=a["soc_after_kwh"];clock=a["timestamp"]
    check(all(x.shape==(N,) and np.isfinite(x).all() for x in (d,g,start,end)),"input shape")
    check(np.array_equal(g,available[kva]) and d.min()>=0 and g.min()>=0,"exact resource")
    check(np.array_equal(clock,np.arange(np.datetime64("2025-01-01T00"),np.datetime64("2026-01-01T00"),np.timedelta64(1,"h")).astype("datetime64[s]").astype(str).astype("U19")) or np.array_equal(clock.astype("datetime64[s]"),np.arange(np.datetime64("2025-01-01T00"),np.datetime64("2026-01-01T00"),np.timedelta64(1,"h")).astype("datetime64[s]")),"annual clock")
    np.testing.assert_allclose(start,np.roll(end,1),rtol=0,atol=1e-8)
    check(start.min()>=.2*5.12*mods-1e-8 and start.max()<=5.12*mods+1e-8,"actual physical SOC")
    return d,g,start,end,clock

FIELDS=("ens_kwh","end_soc_kwh","min_soc_kwh","first_unserved_hour","full_service_hours","charge_dc_kwh","discharge_dc_kwh","spill_dc_kwh","demand_kwh","pv_dc_kwh")
def vector(d,g,start,kva,mods):
    cap=mods*CFG["module_kwh"];floor=cap*CFG["soc_floor"]
    port=min(mods*2.24,5.376,3 if kva==3 else float("inf"))
    # Ideal nominal 240 V, unity-PF inverter energy envelope; not an actual GFM SKU.
    ac_cap=min(float(kva),CFG["inverter_current_a"]*240/1000)
    s=start[:K].copy();minimum=s.copy();z=np.zeros(K);ens=z.copy();tot=z.copy();pv_tot=z.copy();ch=z.copy();dis=z.copy();spill=z.copy()
    first=np.full(K,D,int);full=np.zeros(K,int)
    for h in range(D):
        load=d[h:h+K];pv=g[h:h+K]
        target=np.minimum(load,ac_cap);direct=np.minimum(pv,target/EI)
        discharge=np.minimum(np.minimum(port,np.maximum(0,(s-floor)*ETA)),np.maximum(0,target/EI-direct))
        charge=np.minimum(np.minimum(port,np.maximum(0,(cap-s)/ETA)),np.maximum(0,pv-direct))
        ac=(direct+discharge)*EI;curtail=np.maximum(0,pv-direct-charge)
        lost=np.maximum(0,load-ac);after=s+charge*ETA-discharge/ETA
        check(np.max(np.abs(pv+discharge-charge-ac/EI-curtail))<=1e-8,"DC balance")
        check(np.max(np.minimum(charge,discharge))<=1e-10 and after.min()>=floor-1e-8 and after.max()<=cap+1e-8,"SOC/port")
        first[(first==D)&(lost>1e-8)]=h;full+=lost<=1e-8
        minimum=np.minimum(minimum,after);s=after;ens+=lost;tot+=load;pv_tot+=pv;ch+=charge;dis+=discharge;spill+=curtail
    check(np.max(np.abs(s-start[:K]-ch*ETA+dis/ETA))<=1e-8,"event SOC")
    check(np.max(np.abs(pv_tot+dis-ch-(tot-ens)/EI-spill))<=1e-8,"event DC")
    return dict(zip(FIELDS,(ens,s,minimum,first,full,ch,dis,spill,tot,pv_tot)))

def scalar(d,g,start,kva,mods):
    # Independent chronological calculation in native Python, different algebraic order.
    cap=mods*5.12;floor=.2*cap;port=min(mods*50*44.8/1000,120*44.8/1000,3 if kva==3 else float("inf"))
    limit=min(float(kva),20.8*.240);s=float(start);low=s
    ens=charge=discharge=spill=total=solar=0.;first=24;full=0
    for hour,(demand,pv) in enumerate(zip(d,g)):
        direct_ac=min(float(demand),limit,.95*float(pv))
        surplus=max(0.,float(pv)-direct_ac/.95)
        c=min(surplus,port,max(0.,cap-s)/ETA)
        b=min(port,max(0.,s-floor)*ETA,max(0.,min(float(demand),limit)-direct_ac)/.95)
        lost=max(0.,float(demand)-direct_ac-.95*b)
        s+=c*ETA-b/ETA;low=min(low,s)
        ens+=lost;charge+=c;discharge+=b;spill+=surplus-c;total+=float(demand);solar+=float(pv)
        if lost>1e-8:first=min(first,hour)
        else:full+=1
    return (ens,s,low,first,full,charge,discharge,spill,total,solar)

def independent(d,g,start,kva,mods,values):
    check(set(values)==set(FIELDS),"event fields")
    check(all(np.asarray(values[f]).shape==(K,) for f in FIELDS),"event shape")
    want=np.column_stack([values[f] for f in FIELDS])
    # Full scalar replay of every stored event, not only a selected sample.
    x=np.asarray([scalar(d[j:j+D],g[j:j+D],start[j],kva,mods) for j in range(K)])
    np.testing.assert_allclose(x,want,rtol=0,atol=1e-7)
    return float(np.max(np.abs(x-want)))

def summary(s,kva,mods,v,normal,start,policy,member,source_hash,b0=None):
    e=v["ens_kwh"];tot=v["demand_kwh"]
    r=dict(case=s["case"],condition=s["condition"],policy=policy,modules=mods,kva=kva,reserve=s["reserve"],mode=s["mode"],source_sha256=source_hash,member=member,events=K,
        mean_gfl_ens_kwh=float(tot.mean()),mean_gfm_ens_kwh=float(e.mean()),p95_gfm_ens_kwh=float(np.quantile(e,.95)),worst_gfm_ens_kwh=float(e.max()),
        full_24h_events=int((v["full_service_hours"]==24).sum()),mean_continuous_full_hours=float(v["first_unserved_hour"].mean()),
        energy_served_pct=float(100*(tot.sum()-e.sum())/tot.sum()),mean_start_soc_kwh=float(start[:K].mean()),
        below_reserve_starts=int((start[:K]<mods*5.12*s["reserve"]-1e-8).sum()),
        mean_end_soc_deficit_vs_normal_kwh=float(np.maximum(0,normal[D-1:]-v["end_soc_kwh"]).mean()),
        normal_import_kwh=s["annual_import_kwh"],normal_export_kwh=s["annual_export_kwh"])
    if b0 is not None:r.update(mean_gfm_pv_only_ens_kwh=float(b0["ens_kwh"].mean()),pv_only_full_24h_events=int((b0["full_service_hours"]==24).sum()))
    return r

def case_arrays(pair,kva,mods,available,include_b0):
    inputs=[load_inputs(e,kva,mods,available) for e in pair]
    a,b=inputs;identical=all(np.array_equal(x,y) for x,y in zip(a,b))
    # No assumption of export-policy SOC parity. Keep both when different.
    values={};rows=[];audits=0;worst=0.
    if include_b0:
        zero=np.zeros(N);b0=vector(a[0],a[1],zero,kva,0)
        worst=max(worst,independent(a[0],a[1],zero,kva,0,b0));audits+=K
        values.update({"pvonly_"+k:v for k,v in b0.items()})
    else:b0=None
    for j,(pol,x,entry) in enumerate(zip(POLICIES,inputs,pair)):
        d,g,start,end,clock=x
        check(np.array_equal(d,a[0]) and np.array_equal(g,a[1]) and np.array_equal(clock,a[4]),"paired resource/clock")
        if j==0 or not identical:
            v=vector(d,g,start,kva,mods);worst=max(worst,independent(d,g,start,kva,mods,v));audits+=K
            member="p"+str(j);values.update({member+"_"+k:y for k,y in v.items()})
        s=entry[1]
        rows.append(summary(s,kva,mods,v,end,start,pol,member,s["sha256"],b0))
    values["start_timestamp"]=a[4][:K];values["start_hour"]=np.arange(K)
    return values,rows,audits,worst,identical

def run(batch,out):
    cond,entries=inventory(batch);available=resources();out=Path(out);out.mkdir(parents=True,exist_ok=False)
    rows=[];archives=[];audits=0;worst=0.
    for key,(kva,mods,pair) in entries.items():
        v,s,a,w,identical=case_arrays(pair,kva,mods,available,batch.endswith("fixed"))
        name="_".join(key.split("|"))+".npz";target=out/name;np.savez_compressed(target,**v)
        archives.append(dict(case=key,archive=name,sha256=sha(target.read_bytes()),exact_policy_reuse=identical,independent_scalar_events=a,max_error=w))
        rows+=s;audits+=a;worst=max(worst,w)
        print("FA55A_CASE_JSON "+json.dumps(dict(case=key,condition=cond,rows=s,scalar_events=a),allow_nan=False),flush=True)
    check(len(rows)==2*len(entries),"logical scope")
    dump(out/"manifest.json",dict(stage="FA5.5a conditional outage energy",batch=batch,condition=cond,commit=os.environ["CI_COMMIT_SHA"],new_AC=0,new_LP=0,
        duration_hours=D,logical_battery_events=len(rows)*K,scalar_event_audits=audits,max_scalar_error=worst,rows=rows,archives=archives))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
