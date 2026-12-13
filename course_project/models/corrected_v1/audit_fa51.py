"""FA5.1 independent archive-equation readback, not a power-flow rerun.
Shares the approved source geometry and parameters, not the solver or publisher readback.
"""
import hashlib,io,json,os,subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from geometry import source_geometry
from kernel import transformer

ROOT=Path(__file__).resolve().parents[3]
BASE="course_project/results/fa51_pipeline_3190604982/"
N=8760
FLAGS=["household_ln","all_node_ln","all_node_ll","half_winding","primary_current","conductor_current"]

def check(ok,msg):
    if not ok: raise AssertionError(msg)

def git_bytes(path):
    return subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT)

def sha(b):return hashlib.sha256(b).hexdigest()

def close(a,b,tol,msg):
    x=np.asarray(a); y=np.asarray(b)
    check(x.shape==y.shape or y.ndim==0,msg+" shape")
    d=float(np.max(np.abs(x-y))) if x.size else 0.
    check(np.isfinite(d) and d<=tol,msg+" residual "+str(d))
    return d

def equal(a,b,msg):
    check(np.array_equal(a,b),msg)

def audit(a,s,n,profiles):
    edges=n["edges"];terms=n["house_terminals"];kva=n["kva"]
    houses=sorted(terms);nodes=["sec"]+[e[1] for e in edges]
    ix={v:j for j,v in enumerate(nodes)}
    mask=np.zeros((len(nodes),3),bool);mask[0]=True
    bm=np.zeros((len(edges),3),bool)
    for j,(p,c,ids,z,cap) in enumerate(edges):
        mask[ix[c],list(ids)]=True;bm[j,list(ids)]=True
    equal(a["nodes"],nodes,"nodes");equal(a["houses"],houses,"houses")
    equal(a["node_mask"],mask,"node mask");equal(a["branch_mask"],bm,"branch mask")
    equal(a["branch_parent"],[e[0] for e in edges],"parents")
    equal(a["branch_child"],[e[1] for e in edges],"children")
    equal(a["branch_cap_a"],[e[4] for e in edges],"branch caps")
    equal(a["house_nodes"],[terms[h][0] for h in houses],"house nodes")
    equal(a["house_legs"],[terms[h][1] for h in houses],"legs")
    ids=[terms[h][2] for h in houses]
    equal(a["profile_index"],ids,"profiles")
    ts=pd.date_range("2025-01-01",periods=N,freq="h")
    check(pd.DatetimeIndex(pd.to_datetime(a["timestamp"])).equals(ts),"clock")
    kw=a["demand_kw"];equal(kw,profiles[ids].to_numpy(),"source demand")
    close(kw.sum(0),1898.,1e-8,"profile energy")
    check(kw.shape==(N,len(houses)) and np.isfinite(kw).all() and (kw>=0).all(),"demand")
    check(a["status"].shape==(N,) and np.all(a["status"]=="CONVERGED"),"unexpected unresolved state")
    check(np.all((a["iterations"]>=1)&(a["iterations"]<=500)),"iterations")
    v=a["voltage_complex_v"];i=a["branch_current_complex_a"]
    check(v.shape==(N,len(nodes),3) and i.shape==(N,len(edges),3),"state shape")
    check(np.isfinite(v[:,mask]).all() and np.isfinite(i[:,bm]).all(),"finite state")
    check(np.isnan(v[:,~mask]).all() and np.isnan(i[:,~bm]).all(),"absent conductor")
    # Rebuild complex household terminal currents directly from archived voltages and demand.
    load=np.zeros_like(v)
    hv=np.empty((N,len(houses)))
    q=kw*np.tan(np.arccos(.98))
    for j,h in enumerate(houses):
        node,leg,_=terms[h];k=ix[node];dv=v[:,k,leg]-v[:,k,2]
        hv[:,j]=abs(dv)
        check(np.all(abs(dv)>1e-6),"zero terminal")
        il=np.conj(1000*(kw[:,j]+1j*q[:,j])/dv)
        load[:,k,leg]+=il;load[:,k,2]-=il
    residual=load.copy()
    lva=np.zeros(N,complex);kvl=0.;metal=0.
    capflags=np.zeros(N,bool);neutral=np.zeros(N)
    for j,(p,c,ids,z,cap) in enumerate(edges):
        k=ix[c];u=ix[p];d=list(ids);ij=i[:,j,d]
        residual[:,k,d]-=ij;residual[:,u,d]+=ij
        dv=v[:,u,d]-v[:,k,d]
        kvl=max(kvl,close(dv,ij@z.T,1e-6,"branch KVL"))
        metal=max(metal,close(ij.sum(1),0.,1e-6,"branch metallic KCL"))
        lva+=np.sum(dv*np.conj(ij),axis=1)
        capflags|=np.any(abs(ij)>cap+1e-8,axis=1)
        neutral=np.maximum(neutral,abs(i[:,j,2]))
    ir=a["root_current_complex_a"]
    kcl=max(close(residual[:,1:,:],0.,1e-6,"node KCL"),
            close(residual[:,0,:],ir,1e-6,"root KCL"),
            close(ir.sum(1),0.,1e-6,"root metallic KCL"))
    zt,ex,_=transformer(kva)
    ideal=np.array([120.,-120.,0.])
    dv=ideal[:2]-v[:,0,:2]
    kvl=max(kvl,close(dv,ir[:,:2]@zt.T,1e-6,"winding KVL"))
    close(v[:,0,2],0.,1e-9,"source neutral")
    coil=np.sum(dv*np.conj(ir[:,:2]),axis=1)
    exc=complex(float(ex["P0_W"]),float(ex["Q0_var"]))
    primary=np.sum(ideal*np.conj(ir),axis=1)+exc
    loss=np.column_stack([lva.real,coil.real,np.full(N,exc.real)])
    check(np.min(loss)>=-1e-7,"negative active loss")
    balance=primary/1000-(kw+1j*q).sum(1)-(lva+coil+exc)/1000
    berr=close(balance,0.,1e-6,"complex system balance kVA")
    close(primary,a["primary_complex_va"],1e-5,"primary VA")
    close(loss,a["loss_w"],1e-5,"loss W")
    close(balance.real,a["balance_kw"],1e-8,"stored balance")
    close(hv,a["house_ln_v"],1e-10,"house voltage")
    half=abs(ir[:,:2]);close(half,a["half_current_a"],1e-10,"winding A")
    ln=np.column_stack([abs(v[:,j,k]-v[:,j,2]) for j in range(len(nodes)) for k in (0,1) if mask[j,k]])
    ll=np.column_stack([abs(v[:,j,0]-v[:,j,1]) for j in range(len(nodes)) if mask[j].all()])
    outside=lambda x,lo,hi:np.any((x<lo)|(x>hi),axis=1)
    flags=np.column_stack([outside(hv,114,126),outside(ln,114,126),outside(ll,228,252),
        np.any(half>kva*1000/240+1e-8,axis=1),abs(primary)/7621>kva*1000/7621+1e-8,capflags])
    equal(a["flag_names"],FLAGS,"flag names");equal(a["flags"],flags.astype(np.int8),"flags")
    anybad=flags.any(1)
    counts={f:int(flags[:,j].sum()) for j,f in enumerate(FLAGS)}
    check(s["violation_hours"]==counts and s["any_violation_hours"]==int(anybad.sum()),"summary flags")
    check(s["hours"]==s["converged"]==N and s["unresolved"]==0 and s["complete"] is True and not s["fixture"],"manifest status")
    check(s["annual_feasible"]==bool(not anybad.any()),"annual classification")
    for name,value in dict(scheduled_demand_kwh=kw.sum(),converged_demand_kwh=kw.sum(),unresolved_demand_kwh=0.,
        known_import_kwh=primary.real.sum()/1000,annual_import_kwh=primary.real.sum()/1000,
        known_loss_kwh=loss.sum()/1000,annual_loss_kwh=loss.sum()/1000,min_house_v=hv.min(),
        max_house_v=hv.max(),max_half_a=half.max(),max_neutral_a=neutral.max()).items():
        close(value,s[name],1e-7,name)
    close(abs(balance.real).max(),s["max_balance_kw"],1e-8,"summary balance")
    hmin=np.unravel_index(hv.argmin(),hv.shape)
    low=(hv<114);high=(hv>126)
    return dict(case=s["case"],hours=N,converged=N,any_violation_hours=int(anybad.sum()),flags=counts,
        voltage_low_hours=int(low.any(1).sum()),voltage_high_hours=int(high.any(1).sum()),
        winding_only_hours=int((flags[:,3]&~flags[:,:3].any(1)).sum()),
        winding_while_primary_ok=int((flags[:,3]&~flags[:,4]).sum()),
        both_windings_over_hours=int((half>kva*1000/240+1e-8).all(1).sum()),
        winding_over_hours_by_leg=(half>kva*1000/240+1e-8).sum(0).tolist(),
        loss_components_kwh=(loss.sum(0)/1000).tolist(),worst_house=houses[hmin[1]],worst_timestamp=str(ts[hmin[0]]),
        minimum_house_v=float(hv.min()),monthly_violation_hours=[int(anybad[ts.month==m].sum()) for m in range(1,13)],
        monthly_voltage_low_hours=[int(low[ts.month==m].any(1).sum()) for m in range(1,13)],
        max_kcl_a=kcl,max_kvl_v=kvl,max_metallic_a=metal,max_complex_balance_kva=berr)

def main():
    mbytes=git_bytes(BASE+"manifest.json");pbytes=git_bytes(BASE+"publication_manifest.json")
    m=json.loads(mbytes);pub=json.loads(pbytes)
    check(m["commit"]=="5a38b6e165370527ce2948013937561aea90b2b6" and str(pub["pipeline_id"])=="3190604982","original identity")
    check(pub["manifest_sha256"]==sha(mbytes),"manifest hash")
    check(pub["source_commit"]==m["commit"],"source commit")
    check(m["source_hashes"]==pub["source_hashes"]==41,"source count")
    report,networks,profiles=source_geometry(include_networks=True)
    ref={k:v for k,v in networks.items() if k[-1]=="ID_ALTERNATE"}
    check(len(ref)==len(m["cases"])==len(pub["archives"])==10,"case count")
    check(set(ref)=={tuple(s["case"].split("|")) for s in m["cases"]},"case identity")
    records={x["archive"]:x for x in pub["archives"]}
    check(len(records)==10,"archive duplicates")
    rows=[];parts=0;total_bytes=0
    for s in m["cases"]:
        key=tuple(s["case"].split("|"));name="_".join(key)+".npz"
        check(name==s["archive"],"archive name");rec=records[name]
        buf=bytearray()
        for j,part in enumerate(rec["parts"]):
            check(part["name"]==name+".part"+str(j).zfill(3),"ordered part")
            data=git_bytes(BASE+part["name"])
            check(len(data)==part["bytes"] and sha(data)==part["sha256"],"part bytes/hash")
            buf.extend(data);parts+=1
        check(len(buf)==rec["bytes"] and sha(buf)==rec["sha256"]==s["sha256"],"original NPZ bytes/hash")
        total_bytes+=len(buf)
        with np.load(io.BytesIO(buf),allow_pickle=False) as a:
            row=audit(a,s,ref[key],profiles)
        rows.append(row);print("FA51_AUDIT_CASE_JSON "+json.dumps(row,allow_nan=False),flush=True)
    check(parts==19 and total_bytes==123307365,"archive inventory")
    receipt=dict(stage="FA5.1 independent annual readback",status="PASS",original_pipeline=3190604982,
        audit_commit=os.environ.get("CI_COMMIT_SHA","LOCAL"),source_manifest_sha256=sha(mbytes),
        publication_manifest_sha256=sha(pbytes),source_hashes=report["source_hashes"],archives=len(rows),parts=parts,bytes=total_bytes,
        annual_states=sum(x["hours"] for x in rows),converged=sum(x["converged"] for x in rows),
        violation_hours=sum(x["any_violation_hours"] for x in rows),new_AC=0,new_LP=0,
        max_kcl_a=max(x["max_kcl_a"] for x in rows),max_kvl_v=max(x["max_kvl_v"] for x in rows),
        max_complex_balance_kva=max(x["max_complex_balance_kva"] for x in rows),rows=rows)
    out=ROOT/"course_project/outputs/fa51_independent_audit";out.mkdir(parents=True,exist_ok=False)
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("FA51_AUDIT_RECEIPT_JSON "+json.dumps(receipt,allow_nan=False),flush=True)

if __name__=="__main__":main()
