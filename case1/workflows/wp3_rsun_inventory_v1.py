"""Read-only inspection of Shehan's original pinned QGIS ZIP, no execution of contents."""
import hashlib,io,json,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"remote-research/wp3-rsun-inventory"
REF="91765f5ce6952dde81c66017cdaccd511acac92d"
PATH="Research Data/Shehan/Reference_Release_v2/data/PV_siting_rsun_qgis/results.zip"
def main():
    if OUT.exists():raise ValueError("Fresh output only")
    OUT.mkdir(parents=True)
    # Fetch exact source object, without checking out or merging main.
    subprocess.run(["git","fetch","--depth=1","origin",REF],cwd=ROOT,check=True)
    blob=subprocess.check_output(["git","rev-parse",REF+":"+PATH],cwd=ROOT,text=True).strip()
    size=int(subprocess.check_output(["git","cat-file","-s",blob],cwd=ROOT,text=True))
    if size>100_000_000:raise ValueError("Source ZIP size cap")
    raw=subprocess.check_output(["git","cat-file","blob",blob],cwd=ROOT)
    if len(raw)!=size:raise ValueError("Git blob size")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>5000 or len({x.filename for x in infos})!=len(infos):raise ValueError("ZIP inventory limit/duplicates")
        total=sum(x.file_size for x in infos)
        if total>1_500_000_000:raise ValueError("Uncompressed size cap")
        if z.testzip() is not None:raise ValueError("Archive CRC")
        items=[dict(name=x.filename,bytes=x.file_size,compressed=x.compress_size,crc32=hex(x.CRC)) for x in infos]
        previews=[]
        for x in infos:
            if x.file_size<=200_000 and Path(x.filename).suffix.lower() in (".csv",".txt",".md",".json",".prj",".xml"):
                b=z.read(x);s=b.decode("utf-8-sig",errors="replace")
                previews.append(dict(name=x.filename,first_lines=s.splitlines()[:12],characters=len(s)))
                if len(previews)>=25:break
    result=dict(status="WP3_RSUN_ORIGINAL_ZIP_INVENTORY_PASS",source_ref=REF,source_path=PATH,git_blob=blob,sha256=hashlib.sha256(raw).hexdigest(),bytes=size,uncompressed_bytes=total,members=len(items),inventory=items,text_previews=previews,new_AC=0,new_LP=0,limitation="Inventory and CRC only; no raster validation, route approval or executable content run.")
    (OUT/"receipt.json").write_text(json.dumps(result,indent=2,ensure_ascii=True),encoding="utf-8")
    print("WP3_RSUN_RECEIPT "+json.dumps(result,ensure_ascii=True),flush=True)
if __name__=="__main__":main()
