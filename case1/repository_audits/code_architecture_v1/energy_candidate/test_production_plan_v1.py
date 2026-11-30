"""Runner qualification for the isolated plan-only interface."""
import argparse,ast,copy,csv,json,sys,tempfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(REPO))
from case1.workflows.production_plan_v1 import plan,verify_registry,digest_file,PINNED,A_SUMMARY_HASHES
A=dict(schema_version=1,study="A",energy_mode="ARCHIVED_FIXED_HARDWARE",ac_policy="A_V6",
       scenario={"case_id":"A0_106039_min_cost_ref_mapped_optimized_pf098_length10_annual8760"},
       hour_indices=[0],output_directory="remote-research/production-plans/A0_106039_example")
B=dict(schema_version=1,study="B",energy_mode="ARCHIVED_FIXED_HARDWARE",ac_policy="B42_CONTROL",
       scenario={"run_id":"N10_BATTERY_ALTERNATIVE_10kVA","case_id":"B_G0268_S1_STAR","condition":"REFERENCE","layout":"UNIFORM_AAC10","transformer_kva":10.,"placement":"head"},
       hour_indices=[5916],output_directory="remote-research/production-plans/B10_reference_example")
def check(ok,msg):
    if not ok:raise ValueError(msg)
def run(out):
    check(not out.exists(),"Output exists")
    reg=verify_registry(REPO)
    for path,expected in PINNED.items():digest_file(REPO,path,expected)
    check(all(len(x)==64 for x in A_SUMMARY_HASHES.values()),"Summary pin length")
    for malformed in ("a"*63,"g"*64,"a"*65):
        try:digest_file(REPO,next(iter(PINNED)),malformed)
        except ValueError as exc:check("Malformed SHA-256 pin" in str(exc),"Malformed pin classification")
        else:raise AssertionError("Malformed pin accepted")
    a=plan(REPO,A);b=plan(REPO,B);q=plan(REPO,dict(B,ac_policy="B42_Q0"))
    for x,n in [(a,1),(b,5),(q,1)]:
        check(x["status"]=="PLAN_ONLY_FROZEN" and not x["execution_authorized"] and x["expected_policy_rows"]==n and x["new_LP_solves"]==x["new_AC_solves"]==0 and not x["annual_ac_qualified"],"Plan semantics")
        check(not (REPO/x["request"]["output_directory"]).exists(),"Scientific output was created")
    check(len(a["evidence"]["members"])==12 and len(b["evidence"]["members"])==10,"Cohort identity")
    bad=[dict(A,study="C"),dict(A,energy_mode="INVESTMENT"),dict(A,energy_mode="CAUSAL"),dict(A,ac_policy="B42_CONTROL"),
         dict(B,ac_policy="ANNUAL_AC"),dict(A,hour_indices=list(range(49))),dict(A,hour_indices=[0,0]),
         dict(A,hour_indices=[-1]),dict(A,hour_indices=[True]),dict(A,output_directory="../unsafe"),
         dict(A,output_directory="case1/studies/existing"),dict(A,scenario={"case_id":"invented"}),
         dict(B,scenario=dict(B["scenario"],transformer_kva=5.)),dict(B,hour_indices=[0]),dict(A,execute=True)]
    for x in bad:
        try:plan(REPO,x)
        except ValueError:pass
        else:raise AssertionError("Invalid request accepted "+repr(x))
    root=REPO/"remote-research/production-plans";root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="existing_",dir=root) as td:
        try:plan(REPO,dict(A,output_directory=Path(td).relative_to(REPO).as_posix()))
        except ValueError:pass
        else:raise AssertionError("Existing output accepted")
    # Broad static inventory only; unreviewed script != active production entry.
    paths={e["path"] for e in reg["entries"]};rows=[];errors=[]
    for p in sorted((REPO/"case1/studies").rglob("*.py")):
        rel=p.relative_to(REPO).as_posix()
        try:
            t=ast.parse(p.read_bytes())
        except (SyntaxError,UnicodeError) as e:
            errors.append(dict(path=rel,error=str(e)));continue
        main=any(isinstance(n,ast.If) and "__name__" in ast.unparse(n.test) and "__main__" in ast.unparse(n.test) for n in t.body)
        rows.append(dict(path=rel,main_guard=main,review_status="CURATED_REVIEW" if rel in paths else "HOLD_UNREVIEWED"))
    check(not errors and len(paths)==sum(r["review_status"]=="CURATED_REVIEW" for r in rows),"Static coverage")
    # No modelling dependency may have been imported by the planner.
    check(not any(k in sys.modules for k in ("pypsa","pandapower","linopy")),"Unexpected solver module")
    out.mkdir(parents=True)
    for name,value in [("plan_a.json",a),("plan_b_control.json",b),("plan_b_q0.json",q)]:
        (out/name).write_text(json.dumps(value,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    with (out/"study_entrypoints.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["path","main_guard","review_status"]);w.writeheader();w.writerows(rows)
    report=dict(status="PASS",curated_sources=9,core_sources=5,receipt_pins_verified=len(PINNED),malformed_pin_rejections=3,study_python_files=len(rows),main_guard_scripts=sum(r["main_guard"] for r in rows),
                unreviewed_sources=len(rows)-9,accepted_plans=3,rejected_requests=len(bad)+1,scientific_execution_authorized=False,
                new_LP_solves=0,new_AC_solves=0,limitations=["AST main guard is a candidate indicator, not an active-callsite proof.","Plan-only, no full production execution or migration."])
    (out/"receipt.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("PRODUCTION_PLAN_RECEIPT "+json.dumps(report,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
