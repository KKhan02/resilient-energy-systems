"""FA5.2a: only fixed whole-house terminal hypotheses, matched grid-only annual replay."""
import os,sys,json
from pathlib import Path
import numpy as np
from grid_only import release_check,simulate_case,dump,sha
from geometry import source_geometry
from audit_fa51 import audit
from qualify_grid_io import readback
HERE=Path(__file__).resolve().parent
def check(ok,msg):
    if not ok:raise AssertionError(msg)

def inputs():
    gate=release_check()
    check(gate["technical_gates_required"] and "FA5.2 approved sensitivities" in gate["authorized_stages"],"release")
    a=json.loads((HERE/"FA5_1_INDEPENDENT_RECEIPT.json").read_text())
    check(a["status"]=="PASS" and a["annual_states"]==87600 and a["archives"]==10 and a["new_AC"]==0 and a["violation_hours"]==11860,"baseline readback")
    report,networks,profiles=source_geometry(include_networks=True)
    ref={k:v for k,v in networks.items() if k[-1]=="ID_ALTERNATE"}
    alt={k:v for k,v in networks.items() if k[-1] in ("DISTANCE_ALTERNATE","DISTANCE_BLOCK")}
    check(len(ref)==10 and len(alt)==20,"scope")
    witnesses=json.loads((HERE/"FA4_4_QUALIFIED_WITNESSES.json").read_text())
    grid={w["key"] for w in witnesses if w["case"]=="GRID" and w["status"]=="PASS"}
    check(len(witnesses)==110 and all(w["status"]=="PASS" for w in witnesses) and all("|".join(k) in grid for k in alt),"witness coverage")
    for k,n in alt.items():
        b=ref[k[:3]+("ID_ALTERNATE",)]
        check(n["kva"]==b["kva"] and set(n["house_terminals"])==set(b["house_terminals"]),"matched capacity/cohort")
        check(all(n["house_terminals"][h][2]==b["house_terminals"][h][2] for h in n["house_terminals"]),"matched demand")
    return report,alt,profiles,a

def run(out):
    report,alt,profiles,a=inputs()
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    rows=[];audits=[]
    for k,n in sorted(alt.items()):
        h=sorted(n["house_terminals"])
        kw=profiles[[n["house_terminals"][x][2] for x in h]].to_numpy()
        s=simulate_case(k,n,profiles.index,kw,out)
        readback(s,out)
        if s["complete"]:
            with np.load(out/s["archive"],allow_pickle=False) as ar:
                q=audit(ar,s,n,profiles)
            q["status"]="PASS"
        else:
            q=dict(case=s["case"],status="INCOMPLETE_RETAINED",unresolved=s["unresolved"])
        audits.append(q);rows.append(s)
        print("FA52A_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)
        print("FA52A_AUDIT_JSON "+json.dumps(q,allow_nan=False),flush=True)
    check(sum(s["hours"] for s in rows)==175200,"annual scope")
    dump(out/"manifest.json",dict(stage="FA5.2a fixed terminal sensitivity",commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],baseline_audit_sha256=sha(HERE/"FA5_1_INDEPENDENT_RECEIPT.json"),new_AC=175200,new_LP=0,cases=rows,audits=audits))

if __name__=="__main__":run(sys.argv[1])
