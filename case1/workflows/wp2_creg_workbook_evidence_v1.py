"""Read-only, source-pinned WP2 workbook evidence inventory. No formula execution."""
import argparse,io,json,posixpath,subprocess,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from case1.workflows import arch04a_conditional_adequacy_v1 as a
REF="91765f5ce6952dde81c66017cdaccd511acac92d"
FILE="Research Data/Francisco/CREG_101_072_2025_Summary.xlsx"
PIN="f7d62dbcde51a7894c02cb7401ed34fe934d64b8d3f4c28108f76eaccd09f9cb"
N={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main","r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
def resolve(base,target):
    return target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(base),target))
def relations(z,part):
    name=posixpath.join(posixpath.dirname(part),"_rels",posixpath.basename(part)+".rels")
    return {r.attrib["Id"]:r.attrib for r in ET.fromstring(z.read(name))} if name in z.namelist() else {}
def run(out):
    raw=subprocess.run(["git","show",REF+":"+FILE],cwd=a.ROOT,check=True,stdout=subprocess.PIPE).stdout
    a.check(len(raw)==20125 and a.sha(raw)==PIN,"workbook identity")
    sheets=[];inventory=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        a.check(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"ZIP CRC")
        shared=[]
        if "xl/sharedStrings.xml" in z.namelist():
            shared=["".join(t.text or "" for t in s.findall(".//s:t",N)) for s in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si",N)]
        workbook=ET.fromstring(z.read("xl/workbook.xml"));rel=relations(z,"xl/workbook.xml")
        for sheet in workbook.findall("s:sheets/s:sheet",N):
            part=resolve("xl/workbook.xml",rel[sheet.attrib["{"+N["r"]+"}id"]]["Target"]);root=ET.fromstring(z.read(part))
            sr=relations(z,part);cells=[];links=[]
            for cell in root.findall(".//s:sheetData/s:row/s:c",N):
                typ=cell.attrib.get("t","n");v=cell.find("s:v",N);f=cell.find("s:f",N);value=v.text if v is not None else None
                if typ=="s" and value is not None:value=shared[int(value)]
                if typ=="inlineStr":value="".join(t.text or "" for t in cell.findall(".//s:is//s:t",N))
                if value is not None or f is not None:cells.append(dict(cell=cell.attrib["r"],type=typ,value=value,formula=f.text if f is not None else None,formula_attributes=f.attrib if f is not None else None))
            for link in root.findall(".//s:hyperlinks/s:hyperlink",N):
                rid=link.attrib.get("{"+N["r"]+"}id");links.append(dict(attributes=link.attrib,relationship=sr.get(rid)))
            sheets.append(dict(name=sheet.attrib["name"],state=sheet.attrib.get("state","visible"),part=part,cells=cells,hyperlinks=links))
            inventory.append(dict(name=sheet.attrib["name"],cells=len(cells),formulas=sum(c["formula_attributes"] is not None for c in cells),hyperlinks=len(links)))
    a.check(len(sheets)>0,"sheet coverage")
    out=a.d.safe_output(out);out.mkdir(parents=True,exist_ok=False)
    a.d.json_new(out/"workbook_cells.json",dict(source_ref=REF,source_path=FILE,source_sha256=PIN,sheets=sheets))
    r=dict(status="WP2_WORKBOOK_READ_ONLY_EXTRACTION_PASS",source_ref=REF,source_path=FILE,source_sha256=PIN,source_bytes=len(raw),sheets=inventory,output_sha256={"workbook_cells.json":a.sha((out/"workbook_cells.json").read_bytes())},limitation="Exact serialized nonempty cells and cached values, no formula recalculation, no legal interpretation or official verification.")
    a.d.json_new(out/"receipt.json",r);print("WP2_WORKBOOK_RECEIPT "+json.dumps(r,allow_nan=False),flush=True)
    # Small exact text preview for substantive review, full extraction in archive.
    for s in sheets:
        print("WP2_SHEET_CONTENT "+json.dumps(s,ensure_ascii=True),flush=True)
    a.a.transport(out,["workbook_cells.json","receipt.json"],"WP2_WORKBOOK_EVIDENCE")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);args=p.parse_args();run(args.out.resolve())
