"""Recover original audit table bytes by exact SHA parity; no AC or LP."""
import argparse, base64, json, zipfile
from pathlib import Path
from case1.workflows import b49_independent_annual_audit_v1 as a49
from case1.workflows import b410_independent_annual_audit_v1 as a410

def run(out):
    a49.check(not out.exists() and out.is_relative_to(a49.ROOT/"remote-research"),"Fresh output")
    out.mkdir(parents=True)
    files=[]
    for label,mod,ref in (("B49",a49,"2026-12-02"),("B410",a410,"2026-12-03")):
        signed=json.loads((mod.a.STUDY/f"{label}_INDEPENDENT_QUALIFICATION_{ref}.json").read_text(encoding="utf-8"))
        sub=out/label
        mod.run(mod.DATA/"ORIGINAL_TRACE_ARCHIVE_INVENTORY.json",sub)
        for k,h in signed["output_sha256"].items():
            f=sub/k
            a49.check(a49.sha(f.read_bytes())==h,label+" exact original audit table "+k)
            files.append((f,label+"/"+k))
    archive=out/"B49_B410_ORIGINAL_HASH_MATCHED_AUDIT_TABLES.zip"
    with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f,name in files:z.write(f,name)
    with zipfile.ZipFile(archive) as z:a49.check(z.testzip() is None and len(z.namelist())==6,"Publication CRC")
    raw=archive.read_bytes()
    receipt=dict(status="B49_B410_AUDIT_TABLE_RECOVERY_PASS",files={name:a49.sha(f.read_bytes()) for f,name in files},archive_sha256=a49.sha(raw),archive_bytes=len(raw),new_AC=0,new_LP=0)
    print("B411_TABLES_RECEIPT "+json.dumps(receipt),flush=True)
    b=base64.b64encode(raw).decode("ascii");chunks=[b[i:i+4000] for i in range(0,len(b),4000)]
    for i,c in enumerate(chunks):print(f"B411_TABLES_CHUNK {i+1}/{len(chunks)} {c}",flush=True)
    (out/"publication_receipt.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True);run(p.parse_args().out.resolve())
