"""FA5.4a: archived voltage-drop decomposition and corrected bounded energy screen.
No new AC solves. Scalar sizing is a fixed-voltage opportunity estimate, not AC feasibility.
"""
import io,os,sys,json
from pathlib import Path
import numpy as np
from grid_only import release_check,reference_networks,dump
from geometry import source_geometry
from geometry_severe import source_geometry as severe_geometry
from audit_fa53 import git_bytes,sha,close,equal
from kernel import CFG,dc_step
HERE=Path(__file__).resolve().parent
BASES={"REFERENCE":("course_project/results/fa51_pipeline_3190604982/","course_project/results/fa53a_pipeline_3192101972/"),
       "SEVERE":("course_project/results/fa53b_pipeline_3192803067/","course_project/results/fa53b_pipeline_3192803067/")}
N=8760
def check(ok,msg):
    if not ok:raise AssertionError(msg)

def load_manifest(base):
    raw=git_bytes(base+"manifest.json")
    p=json.loads(git_bytes(base+"publication_manifest.json"));m=json.loads(raw)
    check(sha(raw)==p["manifest_sha256"],"manifest hash")
    return m,{r["archive"]:r for r in p["archives"]}

def archive(base,s,records):
    r=records[s["archive"]];b=bytearray()
    for j,x in enumerate(r["parts"]):
        check(x["name"]==s["archive"]+f".part{j:03d}","part order")
        z=git_bytes(base+x["name"])
        check(len(z)==x["bytes"] and sha(z)==x["sha256"],"part integrity");b.extend(z)
    check(len(b)==r["bytes"] and sha(b)==r["sha256"]==s["sha256"],"archive integrity")
    with np.load(io.BytesIO(b),allow_pickle=False) as a:return {k:a[k] for k in a.files}

def decompose(a,n):
    nodes={str(x):i for i,x in enumerate(a["nodes"])}
    terms=n["house_terminals"];houses=sorted(terms);v=a["voltage_complex_v"]
    parent={ch:p for p,ch,ids,z,cap in n["edges"]}
    # Exact telescoping magnitude changes, not phasor magnitudes added.
    # Service path starts at the upstream end of the individual house extension/stub.
    tx=[];feeder=[];service=[]
    for h in houses:
        node,leg,_=terms[h];up=parent[node]
        if up=="EXT_"+h:up=parent[up]
        def ln(x):return abs(v[:,nodes[x],leg]-v[:,nodes[x],2])
        tx.append(120.-ln("sec"));feeder.append(ln("sec")-ln(up));service.append(ln(up)-ln(node))
    tx=np.column_stack(tx);feeder=np.column_stack(feeder);service=np.column_stack(service)
    hv=a["house_ln_v"];err=close(tx+feeder+service,120.-hv,1e-10,"drop decomposition")
    low=hv<114.;hmin=np.unravel_index(hv.argmin(),hv.shape)
    f=a["flags"].astype(bool);check(np.all(a["status"]=="CONVERGED"),"archive convergence")
    worst=dict(house=houses[hmin[1]],timestamp=str(a["timestamp"][hmin[0]]),voltage_v=float(hv[hmin]),
               transformer_drop_v=float(tx[hmin]),feeder_drop_v=float(feeder[hmin]),service_drop_v=float(service[hmin]))
    avg=lambda x:float(x[low].mean()) if low.any() else None
    return dict(worst=worst,low_house_hours=int(low.sum()),low_territory_hours=int(low.any(1).sum()),
        avg_low_transformer_drop_v=avg(tx),avg_low_feeder_drop_v=avg(feeder),avg_low_service_drop_v=avg(service),
        downstream_drop_above_6v_hours=int(((feeder+service)>6).any(1).sum()),
        voltage_only_hours=int((f[:,:3].any(1)&~f[:,3:].any(1)).sum()),
        winding_only_hours=int((f[:,3]&~f[:,:3].any(1)&~f[:,4:].any(1)).sum()),
        voltage_and_winding_hours=int((f[:,:3].any(1)&f[:,3]).sum()),
        winding_while_primary_ok=int((f[:,3]&~f[:,4]).sum()),
        primary_hours=int(f[:,4].sum()),winding_hours=int(f[:,3].sum()),max_telescoping_error_v=err)

def screen(z,e,kva,modules,reserve):
    # Opportunity screen: same PV-only PCC deficit, DC spill, and archived VLL.
    # Battery injection headroom uses archived voltage; incremental AC loss/current
    # changes are deliberately omitted and must be tested in coupled replay.
    eta=CFG["eta_battery"];ei=CFG["eta_inverter"];cap=modules*CFG["module_kwh"]
    floor=cap*reserve;port=min(2.24*modules,5.376,3 if kva==3 else float("inf"))
    pv=z["pv_dc_kw"];local=z["ac_kw"];exp_ac=e["ac_kw"];imp=np.maximum(z["primary_complex_va"].real/1000,0.)
    exp=np.maximum(-e["primary_complex_va"].real/1000,0.)
    v=z["voltage_complex_v"];head=np.maximum(0,np.minimum(kva,20.8*abs(v[:,0,0]-v[:,0,1])/1000)-local)
    spill=z["curtail_dc_kw"];delta=np.maximum(0.,exp_ac-local)
    check(np.max(abs(pv-local/ei-spill))<1e-8,"PV DC")
    def year(start):
        soc=start;rows=[]
        for j in range(N):
            # As in qualified HOLD: no charging while importing, no battery export.
            c=min(port,max(0.,(cap-soc)/eta),float(spill[j])) if imp[j]<=1e-8 else 0.
            d=min(port,max(0.,(soc-floor)*eta),float(imp[j]/ei),float(head[j]/ei)) if c<=1e-12 else 0.
            after=soc+c*eta-d/eta
            rows.append((soc,after,c,d));soc=after
        return np.asarray(rows)
    start=floor
    for it in range(1,31):
        a=year(start)
        if abs(a[-1,1]-start)<=1e-8:break
        start=float(a[-1,1])
    else:raise RuntimeError("scalar cyclic SOC not converged")
    before,after,c,d=a.T
    check(np.min(before)>=floor-1e-8 and np.max(after)<=cap+1e-8 and np.min(after)>=floor-1e-8,"SOC")
    close(after,before+c*eta-d/eta,1e-8,"SOC balance");close(before[1:],after[:-1],1e-10,"chronology")
    check(np.max(np.minimum(c,d))<=1e-10 and np.max(c)<=port+1e-8 and np.max(d)<=port+1e-8,"port")
    # Keep actual PV-only export when modules=0; interpolate export with the
    # remaining allowable export AC as a scalar proxy. No independent AC claim.
    extra=np.minimum(delta,np.maximum(0.,spill-c)*ei)
    ratio=np.divide(extra,delta,out=np.zeros_like(extra),where=delta>1e-10)
    export=np.where(delta>1e-10,exp*ratio,0.)
    imports=np.maximum(0.,imp-d*ei)
    for policy in ("SURPLUS_EXPORT","MATCHED_ZERO_EXPORT"):
        extra_ac=extra if policy=="SURPLUS_EXPORT" else np.zeros(N)
        ac=local+d*ei+extra_ac
        curtail=np.maximum(0.,pv+d-c-ac/ei)
        close(pv+d-c-ac/ei-curtail,0.,1e-8,"scalar DC balance")
        check(np.max(ac)<=kva+1e-8,"scalar nameplate")
        if modules==0:
            ref=e if policy=="SURPLUS_EXPORT" else z
            close(ac,ref["ac_kw"],1e-8,"B0 AC parity")
            close(curtail,ref["curtail_dc_kw"],1e-8,"B0 spill parity")
            close(imports,np.maximum(ref["primary_complex_va"].real/1000,0.),1e-8,"B0 import parity")
            if policy=="SURPLUS_EXPORT":close(export,np.maximum(-ref["primary_complex_va"].real/1000,0.),1e-8,"B0 export parity")
        yield dict(modules=modules,reserve=reserve,mode="HOLD_SCALAR_OPPORTUNITY",policy=policy,cycle_iterations=it,
            soc_initial_kwh=float(before[0]),soc_final_kwh=float(after[-1]),import_kwh=float(imports.sum()),
            export_kwh=float(export.sum()) if policy=="SURPLUS_EXPORT" else 0.,curtail_dc_kwh=float(curtail.sum()),
            charge_dc_kwh=float(c.sum()),discharge_dc_kwh=float(d.sum()),equivalent_full_cycles=float((d/eta).sum()/cap) if cap else 0.)

def main(out):
    gate=release_check();check(gate["technical_gates_required"] and "FA5.4 corrected PV+BESS and sizing" in gate["authorized_stages"],"release")
    p=json.loads((HERE/"FA5_3B_RECEIPT.json").read_text())
    check(p["pipeline_id"]==3192803067 and p["independent_complete_pass"]==30,"severe qualification")
    plan=json.loads((HERE.parents[1]/"config/CR08A_PLAN.json").read_text())
    chosen={(x["assignment"],x["territory"],x["geometry"],"ID_ALTERNATE"):x for x in plan["cases"]}
    check(len(chosen)==10,"frozen hardware")
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    drops=[];screens=[];comparisons=[]
    for condition,(gb,pb) in BASES.items():
        geo=source_geometry if condition=="REFERENCE" else severe_geometry
        report,networks,profiles=geo(include_networks=True);ref=reference_networks(networks)
        gm,gr=load_manifest(gb);pm,pr=load_manifest(pb)
        gs=gm["grid_cases"] if condition=="SEVERE" else gm["cases"]
        cases={s["case"]:s for s in pm["cases"]}
        for s in gs:
            key=tuple(s["case"].split("|"));n=ref[key];q=chosen[key];a=archive(gb,s,gr)
            d=decompose(a,n);drops.append(dict(condition=condition,case=s["case"],**d))
            e=archive(pb,cases[s["case"]+"|SURPLUS_EXPORT"],pr);z=archive(pb,cases[s["case"]+"|MATCHED_ZERO_EXPORT"],pr)
            for x in (e,z):
                equal(x["demand_kw"],a["demand_kw"],"matched demand");equal(x["timestamp"],a["timestamp"],"matched clock")
                equal(x["house_legs"],a["house_legs"],"fixed terminals")
                equal(x["pv_dc_kw"],e["pv_dc_kw"],"matched resource")
            for policy,x in (("SURPLUS_EXPORT",e),("MATCHED_ZERO_EXPORT",z)):
                # Constant-power feeder currents are not mathematically invariant to DER.
                diff=x["branch_current_complex_a"]-a["branch_current_complex_a"]
                comparisons.append(dict(condition=condition,case=s["case"],policy=policy,
                    max_branch_current_change_a=float(np.nanmax(abs(diff))),
                    max_branch_neutral_current_change_a=float(np.nanmax(abs(diff[:,:,2]))),
                    max_root_neutral_current_change_a=float(abs(x["root_current_complex_a"][:,2]-a["root_current_complex_a"][:,2]).max()),
                    **decompose(x,n)))
            for modules in range(5):
                for reserve in (.2,.6):
                    for row in screen(z,e,n["kva"],modules,reserve):
                        screens.append(dict(condition=condition,case=s["case"],frozen_modules=q["modules"],frozen_mode=q["selected_mode"],frozen_reserve_pct=q["selected_reserve_pct"],**row))
            print("FA54A_CASE_JSON "+json.dumps(dict(condition=condition,case=s["case"],worst=d["worst"],screen_rows=20),allow_nan=False),flush=True)
    check(len(drops)==20 and len(comparisons)==40 and len(screens)==400,"fixed membership")
    dump(out/"voltage_decomposition.json",dict(grid=drops,pv=comparisons))
    dump(out/"energy_screen.json",dict(method="Archived PV-only PCC opportunity screen; fixed archived voltage and marginal loss proxy, no AC feasibility or RELEASE claim",rows=screens))
    dump(out/"manifest.json",dict(stage="FA5.4a archived decomposition and scalar battery screen",commit=os.environ["CI_COMMIT_SHA"],new_AC=0,new_LP=0,
        archives_read=60,archived_states=525600,grid_decompositions=20,pv_decompositions=40,screen_rows=400,
        scalar_case_hours=3504000,files={x:sha((out/x).read_bytes()) for x in ("voltage_decomposition.json","energy_screen.json")}))
if __name__=="__main__":main(sys.argv[1])
