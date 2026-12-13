"""FA5.2b1: source-only one-factor annual sensitivity plus read-only margin synthesis.
Tap sensitivities are separate. No DER, no changes to fixed terminal hypotheses.
"""
import io,os,sys,json,math
from pathlib import Path
import numpy as np
from grid_only import release_check,simulate_case,dump,sha
from geometry import source_geometry
from kernel import solve
from audit_fa52b import audit,git_bytes,sha as digest
from qualify_grid_io import readback
from qualify_network_retry import compare
import opendssdirect as dss
HERE=Path(__file__).resolve().parent
SOURCES={"SOURCE_LOW":.97,"SOURCE_HIGH":1.03}
BASES=("course_project/results/fa51_pipeline_3190604982/","course_project/results/fa52a_pipeline_3191858674/")

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def inputs():
    gate=release_check()
    check(gate["technical_gates_required"] and "FA5.2 approved sensitivities" in gate["authorized_stages"],"release")
    prior=json.loads((HERE/"FA5_2A_RECEIPT.json").read_text())
    check(prior["pipeline_id"]==3191858674 and prior["converged"]==175200 and prior["independent_complete_pass"]==20,"terminal stage receipt")
    report,networks,profiles=source_geometry(include_networks=True)
    ref={k:v for k,v in networks.items() if k[-1]=="ID_ALTERNATE"}
    check(len(ref)==10 and len(networks)==30,"scope")
    return report,networks,ref,profiles

def baseline_margins(networks,profiles):
    rows=[]
    for base in BASES:
        raw=git_bytes(base+"manifest.json");m=json.loads(raw)
        pub=json.loads(git_bytes(base+"publication_manifest.json"))
        check(digest(raw)==pub["manifest_sha256"],"prior manifest hash")
        records={r["archive"]:r for r in pub["archives"]}
        for s in m["cases"]:
            rec=records[s["archive"]];buf=bytearray()
            for j,part in enumerate(rec["parts"]):
                check(part["name"]==s["archive"]+".part"+str(j).zfill(3),"part order")
                data=git_bytes(base+part["name"])
                check(len(data)==part["bytes"] and digest(data)==part["sha256"],"prior part hash")
                buf.extend(data)
            check(len(buf)==rec["bytes"] and digest(buf)==rec["sha256"]==s["sha256"],"prior archive hash")
            with np.load(io.BytesIO(buf),allow_pickle=False) as ar:
                q=audit(ar,s,networks[tuple(s["case"].split("|"))],profiles)
            rows.append(q)
    check(len(rows)==30 and len({r["case"] for r in rows})==30,"prior margin membership")
    return rows

def witnesses(ref):
    check(dss.__version__=="0.9.4","DSS version")
    rows=[]
    for key,n in sorted(ref.items()):
        for label,spu in SOURCES.items():
            loads=[(node,leg,2,complex(w,w*math.tan(math.acos(.98))))
                for i,(h,(node,leg,profile)) in enumerate(sorted(n["house_terminals"].items()))
                for w in [150*(1+.1*(i%3))]]
            q=compare(n["kva"],n["edges"],loads,0.,spu,0)
            rows.append(dict(case="|".join(key),source=label,source_pu=spu,tap=0,status="PASS",**q))
            print("FA52B1_WITNESS_JSON "+json.dumps(rows[-1],allow_nan=False),flush=True)
    check(len(rows)==20,"witness scope")
    return rows

def run(out):
    report,networks,ref,profiles=inputs()
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    w=witnesses(ref)
    margins=baseline_margins(networks,profiles)
    dump(out/"baseline_margins.json",dict(stage="FA5.1/FA5.2a threshold postprocessing",new_AC=0,rows=margins))
    rows=[];audits=[]
    for k,n in sorted(ref.items()):
        h=sorted(n["house_terminals"])
        kw=profiles[[n["house_terminals"][x][2] for x in h]].to_numpy()
        for label,spu in SOURCES.items():
            def at_source(kva,edges,loads,_spu,_tap):
                check(_spu==1. and _tap==0,"reference runner interface")
                return solve(kva,edges,loads,spu,0)
            s=simulate_case(k+(label,),n,profiles.index,kw,out,solver=at_source)
            s.update(source_pu=spu,tap=0)
            readback(s,out)
            if s["complete"]:
                with np.load(out/s["archive"],allow_pickle=False) as ar:
                    q=audit(ar,s,n,profiles,source_pu=spu,tap=0)
                q["status"]="PASS"
            else:
                q=dict(case=s["case"],status="INCOMPLETE_RETAINED",unresolved=s["unresolved"])
            audits.append(q);rows.append(s)
            print("FA52B1_CASE_JSON "+json.dumps(s,allow_nan=False),flush=True)
    check(sum(s["hours"] for s in rows)==175200,"annual scope")
    dump(out/"manifest.json",dict(stage="FA5.2b1 source voltage sensitivity",commit=os.environ["CI_COMMIT_SHA"],source_hashes=report["source_hashes"],new_AC=175200,new_LP=0,witnesses=w,baseline_margins_sha256=sha(out/"baseline_margins.json"),cases=rows,audits=audits))

if __name__=="__main__":run(sys.argv[1])
