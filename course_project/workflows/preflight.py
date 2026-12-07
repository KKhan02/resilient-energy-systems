"""CR00 source-only preflight. Never launches a solver or alters original paths."""
import argparse, csv, hashlib, json, subprocess, io, datetime, math, re, tempfile, runpy
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def historical_match(raw,expected,label):
    # Preserve Git blob bytes; historical Windows LF/CRLF fingerprints may differ.
    lf=raw.replace(b"\r\n",b"\n")
    for mode,candidate in (("EXACT",raw),("LF",lf),("CRLF",lf.replace(b"\n",b"\r\n"))):
        if sha(candidate)==expected: return {"mode":mode,"expected_sha256":expected,"git_sha256":sha(raw)}
    raise ValueError("Historical source hash mismatch: "+label)

def audit_inputs(blobs,manifest,cfg):
    import pandas as pd
    import numpy as np
    base="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/"
    inp="case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/"
    gis="case1/studies/epm_gis_pandapower_v1/data/"
    orig="Energy Community - San Rafael/pandapower_results_nasa/nasa_hourly_pv_and_load_inputs.csv"
    legacy=json.loads(blobs[base+"outputs/run_01/input_manifest_v6_2.json"])
    signed={
        inp+"fixed_house_to_profile_map.csv":legacy["mapping_sha256"],
        inp+"household_profiles_2025_excel_35.csv":legacy["profiles_sha256"],
        gis+"epm_network_relevant_sanitized.geojson":legacy["gis_geojson_sha256"],
        gis+"houses_candidate_associations.csv":legacy["gis_house_sha256"],
        base+"seed_study_a_v6.py":legacy["script_sha256"],
        **legacy["model_source_hashes"],
    }
    energy_path=manifest["regression_fixtures"][0]
    energy=json.loads(blobs[energy_path])
    signed[orig]=energy["original_pv_source_sha256"]
    signed[manifest["regression_fixtures"][1]]=energy["energy_csv_sha256"]
    # The archived gross AC summary may record its signed CSV hash.
    gross=json.loads(blobs[manifest["regression_fixtures"][2]])
    if gross.get("ac_hourly_sha256"):
        signed[manifest["regression_fixtures"][3]]=gross["ac_hourly_sha256"]
    identity={p:historical_match(blobs[p],digest,p) for p,digest in signed.items()}
    with tempfile.TemporaryDirectory(prefix="seed-cr00-") as tmp:
        tmp=Path(tmp)
        for key,name in ((base+"seed_study_a_v6.py","legacy.py"),(inp+"fixed_house_to_profile_map.csv","map.csv"),(inp+"household_profiles_2025_excel_35.csv","profiles.csv")):
            (tmp/name).write_bytes(blobs[key])
        module=runpy.run_path(str(tmp/"legacy.py"),run_name="cr00_legacy_read_only")
        mapping=module["load_house_map"](tmp/"map.csv")
        profiles=module["load_profiles"](tmp/"profiles.csv")
    if len(mapping)!=35 or mapping!=legacy["mapping"]:
        raise ValueError("Original mapping identity mismatch")
    population=[mapping[h] for h in sorted(mapping) if h!=cfg["excluded_support_house"]]
    demand=profiles[population].to_numpy().sum()
    if not math.isclose(float(demand),64532.,abs_tol=.1):raise ValueError("34-house demand mismatch")
    solar=pd.read_csv(io.BytesIO(blobs[orig]),parse_dates=["timestamp"]).set_index("timestamp")
    if not solar.index.equals(profiles.index): raise ValueError("Solar/demand clock mismatch")
    pu=solar["nasa_pv_dc_kw"].to_numpy(float)/5.22
    if not np.isfinite(pu).all() or (pu<0).any() or pu.max()>1.00001: raise ValueError("Solar availability invalid")
    return {"historical_identity":identity,"hours":len(profiles),"profile_count":len(mapping),"annual_main_demand_kwh":float(demand),"pv_pu_max":float(pu.max()),"pv_reference_dc_kwh":float(solar["nasa_pv_dc_kw"].sum()),"python":__import__("sys").version.split()[0],"packages":{k:__import__("importlib.metadata",fromlist=["version"]).version(k) for k in ("numpy","pandas","pypsa","pandapower","highspy")}}

def check(repo,out):
    course=repo/"course_project"
    manifest=json.loads((course/"SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    cfg=json.loads((course/"config/course.json").read_text(encoding="utf-8"))
    ref=manifest["source_commit"]
    if out.exists(): raise FileExistsError(out)
    if not out.resolve().is_relative_to((course/"results").resolve()):
        raise ValueError("Output must be a fresh course_project/results directory")
    if git(repo,"rev-parse",ref).decode().strip()!=ref: raise ValueError("Source commit mismatch")
    for e in manifest["committed_exact_copies"]:
        orig=git(repo,"show",ref+":"+e["source"])
        current=(repo/e["destination"]).read_bytes()
        if sha(orig)!=e["sha256"] or current!=orig or len(orig)!=e["bytes"]:
            raise ValueError("Committed source copy mismatch: "+e["source"])
    with (course/"data/paired_house_transformer_assignments.csv").open(newline="",encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    populations={}
    for s,src in (("A0","A0_original"),("A1","A1_nearest_point")):
        selected=[r for r in rows if r["scenario"]==src and r["house"]!=cfg["excluded_support_house"]]
        ids={r["house"] for r in selected}
        if len(selected)!=34 or len(ids)!=34: raise ValueError("Population count")
        for t in cfg["territories"]:
            if sum(r["transformer"]==t["id"] for r in selected)!=t[s]: raise ValueError("Cohort mismatch")
        populations[s]=ids
    if populations["A0"]!=populations["A1"]: raise ValueError("Population mismatch")
    if sum(t["panels"] for t in cfg["territories"])!=55 or sum(t["inverter_operating_kva"] for t in cfg["territories"])!=23: raise ValueError("Capacity mismatch")
    records=[]
    blobs={}
    if len(set(manifest["materialize_preserving_repo_relative_paths"]))!=len(manifest["materialize_preserving_repo_relative_paths"]): raise ValueError("Duplicate source path")
    for src in manifest["materialize_preserving_repo_relative_paths"]:
        b=git(repo,"show",ref+":"+src)
        blob=git(repo,"rev-parse",ref+":"+src).decode().strip()
        if len(b)>16*1024*1024: raise ValueError("Source exceeds qualified per-file limit: "+src)
        blobs[src]=b
        records.append({"source":src,"blob":blob,"sha256":sha(b),"bytes":len(b)})
    if sum(map(len,blobs.values()))>63*1024*1024: raise ValueError("Snapshot exceeds bounded publication size")
    inputs=audit_inputs(blobs,manifest,cfg)
    out.mkdir(parents=True)
    result={"input_audit":inputs,"snapshot_root":manifest["snapshot_root"],"status":"SOURCE_COPY_PASS_NOT_NUMERICAL_QUALIFICATION","source_commit":ref,"copies":records,"committed_copies":len(manifest["committed_exact_copies"]),"households":34,"pv_kwp":23.925,"new_lp":0,"new_ac":0}
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="copies"}))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo-root",type=Path,default=Path("."))
    p.add_argument("--outdir",type=Path,required=True)
    a=p.parse_args()
    check(a.repo_root.resolve(),a.outdir.resolve())
