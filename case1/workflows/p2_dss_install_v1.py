"""Owner-approved additive installation in existing research env, no upgrade."""
import importlib.metadata as md
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
from case1.workflows.runner_signed_publication_v1 import gate,destination,publish_exact,canonical,sha,require
MODE="p2-dss-install"
OUT=Path("remote-research/p2-dss-install")
PIN="OpenDSSDirect.py==0.9.4"
TARGET="opendssdirect-py"
ALLOWED={TARGET,"dss-python","dss-python-backend","cffi","pycparser","typing-extensions"}
def norm(s):return re.sub(r"[-_.]+","-",s).lower()
def snapshot():
    a={}
    for d in md.distributions():
        k=norm(d.metadata["Name"]);v=d.version
        require(k not in a or a[k]==v,"Conflicting package metadata "+k)
        a[k]=v
    return dict(sorted(a.items()))
def pip(*args,check=True):
    r=subprocess.run([sys.executable,"-m","pip","--isolated","--disable-pip-version-check","--no-input",*args],capture_output=True,text=True)
    if check and r.returncode:raise RuntimeError("pip command failed: "+args[0]+" (exit "+str(r.returncode)+")")
    return r
def deps():
    r=pip("check",check=False)
    require(r.returncode in (0,1),"pip check execution")
    return sorted(r.stdout.splitlines())
def smoke():
    code="""import numpy as np,pandas as pd,pandapower as pp,pypsa,json
n=pp.create_empty_network()
a=pp.create_bus(n,vn_kv=.4);b=pp.create_bus(n,vn_kv=.4)
pp.create_ext_grid(n,a)
pp.create_line_from_parameters(n,a,b,length_km=.1,r_ohm_per_km=.5,x_ohm_per_km=.1,c_nf_per_km=0,max_i_ka=.1)
pp.create_load(n,b,p_mw=.001,q_mvar=.0002)
pp.runpp(n,algorithm='bfsw')
assert n.converged
print(json.dumps(dict(numpy=np.__version__,pandas=pd.__version__,pandapower=pp.__version__,pypsa=pypsa.__version__,voltage_pu=float(n.res_bus.at[b,'vm_pu']))))
"""
    return json.loads(subprocess.check_output([sys.executable,"-c",code],text=True).strip().splitlines()[-1])
def produce():
    pipe=gate();require(Path(sys.prefix).name.lower()=="research","Existing research env only")
    require(not OUT.exists(),"Fresh receipt directory");OUT.mkdir(parents=True)
    before=snapshot();pre=deps();original=smoke()
    rec=dict(pipeline_id=pipe,status="PREINSTALL",environment=Path(sys.prefix).name,requested=PIN,python=sys.version,before=before,pre_pip_check=pre,original_before=original)
    def save(): (OUT/"receipt.json").write_bytes(canonical(rec))
    save()
    try:
        if TARGET not in before:
            with tempfile.TemporaryDirectory(prefix="seedexchange_dss_") as tmp:
                t=Path(tmp);constraints=t/"constraints.txt";report=t/"plan.json";lock=t/"additions.txt"
                constraints.write_text("".join(k+"=="+v+"\n" for k,v in before.items()),encoding="utf-8")
                common=["--index-url","https://pypi.org/simple","--only-binary=:all:","--constraint",str(constraints)]
                pip("install","--dry-run","--report",str(report),*common,PIN)
                additions=[]
                for x in json.loads(report.read_text(encoding="utf-8"))["install"]:
                    k=norm(x["metadata"]["name"]);v=x["metadata"]["version"];d=x["download_info"]["archive_info"]["hashes"]["sha256"]
                    require(k not in before and k in ALLOWED and re.fullmatch(r"[0-9a-f]{64}",d),"Additive allowlisted wheel only: "+k)
                    additions.append(dict(name=k,version=v,sha256=d))
                require(any(x["name"]==TARGET and x["version"]=="0.9.4" and x["sha256"]=="532c80c7eca048ea1580bf204e351f1e9295bf7ed62789f96629e11323de9ae5" for x in additions),"Pinned target wheel")
                rec["plan"]=additions;rec["status"]="PLAN_ACCEPTED";save()
                lock.write_text("".join(x["name"]+"=="+x["version"]+" --hash=sha256:"+x["sha256"]+"\n" for x in additions),encoding="utf-8")
                pip("install","--no-deps","--require-hashes",*common,"-r",str(lock))
        else:
            rec["plan"]=[];rec["already_installed"]=before[TARGET];save()
        after=snapshot();rec["after"]=after
        rec["added"]={k:v for k,v in after.items() if k not in before}
        require(all(after.get(k)==v for k,v in before.items()),"Existing distribution version changed")
        require(rec["added"]=={x["name"]:x["version"] for x in rec["plan"]},"Exact additions")
        post=deps();rec["post_pip_check"]=post
        require(set(post)-{"No broken requirements found."}<=set(pre),"New dependency conflicts")
        import opendssdirect as dss
        dss.Basic.ClearAll()
        dss.Text.Command("New Circuit.install_smoke phases=1 bus1=source.1.0 basekv=0.12 pu=1")
        dss.Text.Command("New Load.smoke phases=1 bus1=source.1.0 conn=wye kv=0.12 kw=0.1 kvar=0")
        dss.Solution.Solve()
        require(bool(dss.Solution.Converged()),"DSS smoke convergence")
        rec["dss_version"]=dss.Basic.Version()
        rec["original_after"]=smoke()
        require(rec["original_after"]==original,"Existing simulation smoke changed")
        rec["status"]="DSS_ADDITIVE_INSTALL_PASS";save()
        print("DSS_INSTALL_PASS "+json.dumps(dict(added=rec["added"],dss_version=rec["dss_version"],original_smoke=original),sort_keys=True),flush=True)
    except Exception as e:
        rec["status"]="DSS_INSTALL_FAILED";rec["failure"]=str(e);rec["after_failure"]=snapshot();save();raise
def publish():
    pipe=gate();prefix=destination(MODE,pipe);b=(OUT/"receipt.json").read_bytes();r=json.loads(b)
    require(r["pipeline_id"]==pipe and r["status"]=="DSS_ADDITIVE_INSTALL_PASS","Successful exact receipt")
    files={prefix+"receipt.json":b}
    files[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipe,execution_commit=os.environ["CI_COMMIT_SHA"],files={prefix+"receipt.json":dict(bytes=len(b),sha256=sha(b))}))
    publish_exact(MODE,prefix,files,pipe)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"command")
    (produce if sys.argv[1]=="produce" else publish)()
