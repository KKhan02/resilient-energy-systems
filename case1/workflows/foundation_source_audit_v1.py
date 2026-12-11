"""Read-only input source extraction. Never import or execute a scientific model."""
import ast,csv,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
from openpyxl import load_workbook
from case1.workflows.runner_signed_publication_v1 import gate,destination,publish_exact,canonical,sha,require
MODE="foundation-source-audit"
ROOT=Path.cwd()
OUT=ROOT/"remote-research/foundation-source-audit"
NAMES=("source_inventory.csv","workbook_cells.csv","parameter_candidates.csv","code_inventory.csv","pdf_extraction.json","receipt.json")
EPM=ROOT/"Energy Community - San Rafael"/"EPM Data"
BASIS=("Energy Community - San Rafael/EPM Data","Energy Community - San Rafael/SanRafael_Reproducible_Model_Package_v2/04_grid_data","case1/data","case1/studies/epm_gis_pandapower_v1/data")
PAT=re.compile(r"voltage|volt|v_kv|vn_kv|vk_percent|vkr|pfe|i0_percent|trafo|transformer|conductor|neutral|ampacity|r_ohm|x_ohm|c_nf|impedance|ground|earthing|phase|frequency|f_hz|route|length|power_factor|load_pf|(^|_)pf($|_)|soc|battery|bess|inverter|(^|_)pv($|_)|panel|efficien|(^|_)eta|tariff|price|cost|discount|lifetime|om_fraction|horizon|export|import_usd|reserve|retention|degrad|salvage|currency|tax|(^|_)fx($|_)|budget|capacity|rating|kva|kwp|module|current|loading|root_factor|marginal|annual_kwh|seed|demand|loss|reactive|q_ratio|voltage_limit",re.I)
def write(name,header,rows):
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(header);w.writerows(rows)
def rel(p):return p.relative_to(ROOT).as_posix()
def git_files():
    return [ROOT/Path(x) for x in subprocess.check_output(["git","-c","core.quotepath=false","ls-files","-z"],cwd=ROOT).decode("utf-8").split("\0") if x]
def stringify(v):
    if v is None:return ""
    return str(v)
def produce():
    pipe=gate();require(not OUT.exists(),"Fresh output only");OUT.mkdir(parents=True)
    require(EPM.is_dir(),"Original EPM sources present")
    tracked=git_files()
    sources=[p for p in tracked if any(rel(p).startswith(x+"/") for x in BASIS) and p.suffix.lower() in (".xlsx",".csv",".pdf",".json",".geojson",".xml",".md",".txt",".ipynb")]
    inv=[];cells=[];pdfs=[]
    pdftotext=shutil.which("pdftotext")
    for p in sorted(sources):
        path=rel(p);raw=p.read_bytes()
        status="HASHED_NOT_CONTENT_REVIEWED"
        if p.suffix.lower()==".xlsx" and path.startswith(("Energy Community - San Rafael/EPM Data/","Energy Community - San Rafael/SanRafael_Reproducible_Model_Package_v2/04_grid_data/")):
            wb=load_workbook(p,read_only=True,data_only=False)
            wc=load_workbook(p,read_only=True,data_only=True)
            count=0
            for ws in wb:
                cached=wc[ws.title]
                for row in ws.iter_rows():
                    for c in row:
                        if c.value is None:continue
                        value=stringify(c.value)
                        cache=stringify(cached[c.coordinate].value) if c.data_type=="f" else ""
                        cells.append((path,ws.title,c.coordinate,c.data_type,value,cache));count+=1
            wb.close();wc.close();status="WORKBOOK_NONEMPTY_CELLS_EXTRACTED:"+str(count)
        elif p.suffix.lower()==".pdf" and path.startswith("Energy Community - San Rafael/EPM Data/"):
            rec=dict(path=path,sha256=sha(raw),status="NO_PDF_TEXT_EXTRACTOR")
            if pdftotext:
                x=subprocess.run([pdftotext,"-layout",str(p),"-"],capture_output=True,timeout=60)
                rec.update(status="TEXT_EXTRACTED" if x.returncode==0 else "EXTRACTION_FAILED",text=x.stdout.decode("utf-8",errors="replace") if x.returncode==0 else "")
            pdfs.append(rec);status=rec["status"]
        inv.append((path,len(raw),sha(raw),status))
    write("source_inventory.csv",("path","bytes","sha256","extraction_status"),inv)
    write("workbook_cells.csv",("path","sheet","cell","type","value_or_formula","cached_formula_value"),cells)
    (OUT/"pdf_extraction.json").write_bytes(canonical(pdfs))
    code=[];params=[]
    for p in sorted(tracked):
        path=rel(p)
        if p.suffix.lower()!=".py" or not path.startswith(("case1/core/","case1/workflows/","case1/studies/")):continue
        if "/research_archive/" in path:continue
        raw=p.read_bytes();s=raw.decode("utf-8-sig",errors="replace")
        try:tree=ast.parse(s,filename=path)
        except SyntaxError as e:code.append((path,len(raw),sha(raw),"PARSE_ERROR",str(e)));continue
        n=0
        for a in ast.walk(tree):
            pairs=[]
            if isinstance(a,ast.Assign):pairs=[(ast.unparse(t),a.value) for t in a.targets]
            elif isinstance(a,ast.AnnAssign) and a.value is not None:pairs=[(ast.unparse(a.target),a.value)]
            elif isinstance(a,ast.keyword) and a.arg:pairs=[(a.arg,a.value)]
            elif isinstance(a,(ast.FunctionDef,ast.AsyncFunctionDef)):
                pairs=list(zip([x.arg for x in a.args.args[-len(a.args.defaults):]] if a.args.defaults else [],a.args.defaults))+[(k.arg,v) for k,v in zip(a.args.kwonlyargs,a.args.kw_defaults) if v is not None]
            for key,val in pairs:
                if not PAT.search(key):continue
                expr=ast.get_source_segment(s,val) or ast.unparse(val)
                expr=expr.strip()
                if len(expr)>600:expr=expr[:600]+" [TRUNCATED; READ SOURCE]"
                params.append((path,getattr(a,"lineno",0),type(a).__name__,key,expr));n+=1
        code.append((path,len(raw),sha(raw),"AST_PARSED",n))
    write("code_inventory.csv",("path","bytes","sha256","status","candidate_count_or_error"),code)
    write("parameter_candidates.csv",("path","line","node_kind","parameter_expression","value_expression"),params)
    r=dict(status="STATIC_SOURCE_EXTRACTION_COMPLETE_NOT_PARAMETER_APPROVAL",pipeline_id=pipe,source_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),source_files=len(inv),workbook_cells=len(cells),workbooks=sum("WORKBOOK_NONEMPTY" in x[3] for x in inv),pdfs=pdfs and [{"path":x["path"],"status":x["status"]} for x in pdfs],code_files=len(code),parse_errors=sum(x[3]=="PARSE_ERROR" for x in code),parameter_candidates=len(params),new_AC=0,new_LP=0,limitations="Candidate extraction is not exhaustive semantic verification. Nonmatching expressions, notebooks, JSON/configuration and historical paths need review. No source substitution or model execution.",output_sha256={n:sha((OUT/n).read_bytes()) for n in NAMES[:-1]})
    (OUT/"receipt.json").write_bytes(canonical(r));print("FOUNDATION_STATIC_AUDIT "+json.dumps(r,sort_keys=True),flush=True)
def publish():
    pipe=gate();prefix=destination(MODE,pipe)
    require(set(p.name for p in OUT.iterdir())==set(NAMES),"Exact output set")
    files={n:(OUT/n).read_bytes() for n in NAMES};r=json.loads(files["receipt.json"])
    require(r["pipeline_id"]==pipe and r["status"]=="STATIC_SOURCE_EXTRACTION_COMPLETE_NOT_PARAMETER_APPROVAL" and r["new_AC"]==r["new_LP"]==0,"Audit only")
    for n,d in r["output_sha256"].items():require(sha(files[n])==d,"Output hash")
    result={prefix+n:v for n,v in files.items()}
    result[prefix+"publication_manifest.json"]=canonical(dict(schema="registered_signed_publication_v1",mode=MODE,pipeline_id=pipe,execution_commit=os.environ["CI_COMMIT_SHA"],producer_AC_case_hours=0,producer_LP_attempts=0,files={n:dict(bytes=len(v),sha256=sha(v)) for n,v in sorted(result.items())}))
    publish_exact(MODE,prefix,result,pipe)
if __name__=="__main__":
    require(len(sys.argv)==2 and sys.argv[1] in ("produce","publish"),"Command")
    (produce if sys.argv[1]=="produce" else publish)()
