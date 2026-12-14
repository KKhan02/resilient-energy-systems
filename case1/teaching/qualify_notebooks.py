"""Execute the corrected course teaching notebooks without writing to research sources.

Run from the repository root in the qualified research environment:
    python case1/teaching/qualify_notebooks.py --output /path/outside/repository

Each notebook uses a fresh Python process and its default cells. This checks
Python execution, not Jupyter front-end rendering or optional annual solves.
"""
from pathlib import Path
import argparse
import ast
import hashlib
import importlib.metadata
import json
import os
import subprocess
import sys
import time
import traceback

TEACHING = Path(__file__).resolve().parent
ROOT = TEACHING.parents[1]
NOTEBOOKS = sorted(TEACHING.glob("[01][0-9]_*.ipynb"))
EXPECTED_PREFIXES = [f"{i:02d}" for i in range(13)]
PACKAGES = ("numpy", "pandas", "matplotlib")
REFERENCE = {"numpy":"2.3.4", "pandas":"2.3.3"}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def notebook_cells(path):
    nb = json.loads(path.read_bytes())
    check(nb["nbformat"] == 4, "Unexpected notebook format")
    for number, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            source = "".join(cell["source"])
            check(cell["execution_count"] is None and not cell["outputs"],
                  "Committed notebook contains stale outputs")
            ast.parse(source, filename=f"{path.name}:cell{number}")
            yield number, source

def time_fixtures():
    import sys
    sys.path.insert(0,str(TEACHING))
    import corrected_evidence as e
    import pandas as pd
    results=[]
    for minutes in (60,15):
        idx=pd.date_range("2025-01-01",periods=24*60//minutes,freq=f"{minutes}min")
        dt=e.timebase(idx)
        check(dt==minutes/60 and abs(len(idx)*dt-24)<1e-12,"uniform clock")
        results.append({"minutes":minutes,"hours":len(idx)*dt,"status":"PASS"})
    idx=pd.date_range("2025-01-01",periods=5,freq="h")
    for name,x in {"irregular":idx.delete(2),"duplicate":idx.insert(2,idx[1]),"descending":idx[::-1],"singleton":idx[:1]}.items():
        try:e.timebase(x)
        except RuntimeError:results.append({"fixture":name,"status":"EXPECTED_REJECTION"})
        else:raise RuntimeError("Invalid clock accepted: "+name)
    return results

def run_one(path, folder):
    """Fresh process entry point. Record every default code cell and figure."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.chdir(ROOT)
    folder.mkdir(parents=True, exist_ok=False)
    scope = {"__name__":"__main__"}
    report = {"notebook":path.name,"source_sha256":sha(path),"cells":[],"status":"PASS"}
    current = -1
    figures = 0

    # Capture actual Matplotlib outputs in headless mode, without changing code.
    def save_show(*args, **kwargs):
        nonlocal figures
        for num in plt.get_fignums():
            fig=plt.figure(num)
            figures+=1
            fig.savefig(folder/f"cell_{current:02d}_figure_{figures:03d}.png",
                        dpi=140,bbox_inches="tight")
        plt.close("all")

    plt.show = save_show
    try:
        for current, source in notebook_cells(path):
            start=time.monotonic()
            try:
                exec(compile(source,f"{path.name}:cell{current}","exec"),scope)
                save_show()
                report["cells"].append({"cell":current,"status":"PASS",
                                        "seconds":round(time.monotonic()-start,3)})
            except Exception:
                report["cells"].append({"cell":current,"status":"FAIL",
                                        "seconds":round(time.monotonic()-start,3),
                                        "traceback":traceback.format_exc()})
                report["status"]="FAIL"
                traceback.print_exc()
                break
    finally:
        report["figure_count"]=figures
        report["optional_short_lp_enabled"]=bool(scope.get("RUN_SHORT_LP",False))
        report["optional_annual_correction_enabled"]=bool(scope.get("RUN_ANNUAL_CORRECTION",False))
        dump(folder/"receipt.json",report)
    return 0 if report["status"]=="PASS" else 1

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--one",type=Path)
    parser.add_argument("--static-only",action="store_true",
                        help="Parse cells and test timestep arithmetic, no notebook execution")
    args=parser.parse_args()
    output=args.output.resolve()
    check(ROOT.resolve() not in (output,*output.parents),
          "Choose an output directory outside the repository")
    if args.one:
        check(args.one.resolve() in NOTEBOOKS,"Unknown notebook")
        return run_one(args.one.resolve(),output)

    check([x.name[:2] for x in NOTEBOOKS]==EXPECTED_PREFIXES,"Exactly thirteen active lessons")
    check(not output.exists(),"Use a new output directory")
    output.mkdir(parents=True)
    counts={p.name:len(list(notebook_cells(p))) for p in NOTEBOOKS}
    check(sum(counts.values())==39,"Default code-cell scope")
    versions={}
    for name in (*PACKAGES, "IPython"):
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]=None
    report={"scope":"STATIC_AND_TIME_FIXTURES" if args.static_only else "DEFAULT_PYTHON_CELL_EXECUTION",
            "python":sys.version,"packages":versions,"reference_versions":REFERENCE,
            "notebooks":counts,"notebook_sha256":{p.name:sha(p) for p in NOTEBOOKS},
            "corrected_helper_sha256":sha(TEACHING/"corrected_evidence.py"),"runs":[]}
    try:
        report["time_fixtures"]=time_fixtures()
        if not args.static_only:
            missing=[name for name in PACKAGES if versions[name] is None]
            check(not missing,"Missing required packages: "+", ".join(missing))
            check(all(versions[k]==v for k,v in REFERENCE.items()),
                  "Use the qualified core package versions; no automatic installation")
            for path in NOTEBOOKS:
                sub=output/path.stem
                log=output/(path.stem+".log")
                with log.open("w",encoding="utf-8") as handle:
                    try:
                        result=subprocess.run([sys.executable,str(Path(__file__).resolve()),
                                               "--one",str(path),"--output",str(sub)],
                                              cwd=ROOT,stdout=handle,stderr=subprocess.STDOUT,
                                              timeout=600,check=False,
                                              env={**os.environ,"MPLBACKEND":"Agg","PYTHONDONTWRITEBYTECODE":"1"})
                        code=result.returncode
                    except subprocess.TimeoutExpired:
                        code=124
                receipt=sub/"receipt.json"
                detail=json.loads(receipt.read_bytes()) if receipt.is_file() else {}
                report["runs"].append({"notebook":path.name,"exit_code":code,"detail":detail})
                dump(output/"qualification.json",report)
            check(len(report["runs"])==13 and all(r["exit_code"]==0 and
                  r["detail"].get("status")=="PASS" and
                  not r["detail"].get("optional_annual_correction_enabled") and
                  not r["detail"].get("optional_short_lp_enabled") and
                  len(r["detail"].get("cells",[]))==counts[r["notebook"]]
                  for r in report["runs"]),"Default notebook execution failures")
        check(all(sha(p)==report["notebook_sha256"][p.name] for p in NOTEBOOKS),
              "Notebook source changed during validation")
        check(sha(TEACHING/"corrected_evidence.py")==report["corrected_helper_sha256"],"Corrected helper changed during validation")
        report["status"]="PASS_STATIC_ONLY" if args.static_only else "PASS_DEFAULT_CELLS"
    except Exception:
        report["status"]="FAIL"
        report["error"]=traceback.format_exc()
        traceback.print_exc()
    finally:
        dump(output/"qualification.json",report)
    print(report["status"],flush=True)
    return 0 if report["status"].startswith("PASS") else 1

if __name__=="__main__":
    raise SystemExit(main())
