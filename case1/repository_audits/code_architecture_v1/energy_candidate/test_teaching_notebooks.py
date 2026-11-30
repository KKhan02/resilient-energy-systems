"""Execute the teaching notebooks' code cells on the authorized runner.
Separate namespace per notebook; verify Python code execution, not Jupyter UI.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
REPO=Path(__file__).resolve().parents[4]
def run(out):
    if out.exists():raise FileExistsError(out)
    reports=[]
    for name in ("01_PyPSA_Model.ipynb","02_Pandapower_Model.ipynb","03_Integrated_Model.ipynb"):
        p=REPO/"case1/teaching"/name
        d=json.loads(p.read_text(encoding="utf-8"))
        if d["nbformat"]!=4:raise ValueError("Notebook format")
        ns={"__name__":"__main__"};count=0
        for i,cell in enumerate(d["cells"]):
            if cell["cell_type"]=="code":
                src="".join(cell["source"])
                exec(compile(src,str(p)+":cell"+str(i),"exec"),ns)
                plt.close("all");count+=1
        reports.append(dict(file=name,code_cells=count,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    out.mkdir(parents=True)
    receipt=dict(status="PASS",notebooks=reports,execution="Code cells executed as Python in independent namespaces, noninteractive Agg; not a Jupyter rendering test",new_annual_LP_solves=0,new_annual_AC_solves=0)
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print("TEACHING_RECEIPT "+json.dumps(receipt,separators=(",",":")),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);run(a.parse_args().out.resolve())
