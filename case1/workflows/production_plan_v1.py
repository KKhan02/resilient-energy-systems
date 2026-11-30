"""Version 1 plan-only production interface. Standard library only.

This module deliberately has no execute function, solver import, subprocess,
or write to the requested scientific output location. It authenticates
existing evidence and prepares a blocked future execution plan.
"""
import argparse,ast,csv,hashlib,io,json,re,zipfile
from pathlib import Path,PurePosixPath
from datetime import datetime

AUDIT="case1/repository_audits/consolidation_2026-11-29/"
STUDY_B="case1/studies/SEEDExchange_StudyB_Integration_v1/"
STUDY_A="case1/studies/SEEDExchange_StudyA_v6_LocalRunner/outputs/run_01/"
PV_A=STUDY_A+"pvbess_phase_01/"
REG="case1/workflows/production_entrypoints_v1.json"
A_RECEIPT=AUDIT+"INTEGRATED_A_RECEIPT.json"
B_RECEIPT=AUDIT+"INTEGRATED_ARCHIVED_RECEIPT.json"
B4=STUDY_B+"B4_RUN_3127281806_RECEIPT.json"
B42=STUDY_B+"B42_RUN_3129293138_RECEIPT.json"
B1=STUDY_B+"B1_RUN_3124217129_RECEIPT.json"
PINNED={
 A_RECEIPT:"6b6811d126f3cd6df0c0676d762510f57679a609f23a6d0e3978fde5956b1e96",
 B_RECEIPT:"aa4114c6087b146978d6de0e9648d5fdab1de52a562e6f4a87e738d7b9a363db",
 B4:"28a61925f925c4504964d241f599c58c8e18137f8becccd392a6fbf4674a01ce",
 B42:"b4c477a290f7f2f6149783f4ace644bed4a06d4e549d374e95bd209a02516384",
 B1:"c872edb9e661e6184cf736e32521a027f7dc5bac55f7933103919bfd224ccd12",
}
A_CASES={
 "A0_106039_min_cost_ref_mapped_optimized_pf098_length10_annual8760",
 "A1_94022_ss90_ref_mapped_optimized_pf095_length16_annual8760",
 "A1_85398_ss90_ref_mapped_optimized_pf100_length13_annual8760",
}
A_SUMMARY_HASHES={
  "A0_106039_min_cost_ref_mapped_optimized_pf098_length10_annual8760": "ae55518100e5e4b3f0a811c138b11be722fbdc1f0ea173c805968db1a177a674",
  "A1_94022_ss90_ref_mapped_optimized_pf095_length16_annual8760": "61bc2f581d54d7a59365bd7cfafb9c5347857eb4b1be5c5ba0e5ebdab9e89dcb",
  "A1_85398_ss90_ref_mapped_optimized_pf100_length13_annual8760": "f51d99273023a41bda975fc3f07beb1829d62ad129c03baa01180f59a25e19ad"
}
ANNUAL_B=STUDY_B+"outputs/b4_2026-11-28/B4_VERIFIED_ANNUAL_TRAJECTORIES.zip"
CONTROL_B=STUDY_B+"outputs/b42_2026-11-29/B42_COMPACT.zip"
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def safe_path(root,rel):
    require(isinstance(rel,str) and rel and "\\" not in rel and ":" not in rel,"Use relative POSIX paths")
    q=PurePosixPath(rel)
    require(not q.is_absolute() and ".." not in q.parts and q.as_posix()==rel,"Unsafe path "+rel)
    p=root.joinpath(*q.parts).resolve()
    require(p.is_relative_to(root),"Path escapes checkout")
    return p
def digest_file(root,path,expected=None):
    raw=safe_path(root,path).read_bytes()
    if expected is not None:
        require(isinstance(expected,str) and re.fullmatch(r"[0-9a-f]{64}",expected) is not None,"Malformed SHA-256 pin "+path)
        # Windows checkout can normalize text; never normalize ZIP bytes.
        variants={sha(raw)}
        if not path.endswith(".zip"):
            lf=raw.replace(b"\r\n",b"\n");variants|={sha(lf),sha(lf.replace(b"\n",b"\r\n"))}
        require(expected in variants,"Source hash mismatch "+path)
    return raw
def read_json(root,path,expected=None):
    return json.loads(digest_file(root,path,expected))
def verify_registry(root):
    r=read_json(root,REG)
    require(r["schema_version"]==1 and len(r["entries"])==9 and len(r["core_sources"])==5,"Registry schema")
    require(len({x["path"] for x in r["entries"]})==9,"Registry duplicate")
    for e in r["entries"]:
        tree=ast.parse(digest_file(root,e["path"],e["sha256"]))
        names={n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        require(set(e["functions"])<=names,"Entrypoint identity "+e["path"])
    for p,h in r["core_sources"].items():digest_file(root,p,h)
    return r
def read_zip(raw):
    z=zipfile.ZipFile(io.BytesIO(raw))
    require(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"ZIP integrity")
    return z
def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
def read_a(root,scenario,hours):
    require(set(scenario)=={"case_id"} and scenario["case_id"] in A_CASES,"Unsupported A source case")
    case=scenario["case_id"];receipt=read_json(root,A_RECEIPT,PINNED[A_RECEIPT])["report"]
    require(receipt["status"]=="PASS" and receipt["cases"]==3,"A qualification")
    hashes={p.replace("\\","/"):h for p,h in receipt["source_sha256"].items()}
    for p,h in hashes.items():digest_file(root,p,h)
    ep=PV_A+"energy_"+case.split("_mapped_")[0]+"/"
    ap=PV_A+"annual_ac_replays_v1/"+case+"/"
    # Summaries are also pinned by the original integration source commit.
    sm=read_json(root,ap+"ac_summary.json",A_SUMMARY_HASHES[case])
    em=read_json(root,ep+"energy_manifest.json",sm["energy_manifest_sha256"])
    require(sm["hours"]==8760 and sm["dispatch"]=="optimized" and sm["topology"]=="mapped","A scope")
    require(em["status"]=="FULL_8760H_PYPSA_FIXED_HARDWARE_NOT_AC_VALIDATED" and em["assumptions"]["soc_min_physical"]==.20 and em["assumptions"]["export_policy"]=="zero","A energy scope")
    require(sm["selected_house_ids"]==em["selected_house_ids"] and sm["input_manifest_sha256"]==em["input_manifest_sha256"],"A cohort/manifest")
    digest_file(root,STUDY_A+"input_manifest_v6_2.json",sm["input_manifest_sha256"])
    ef=ep+"energy_hourly_2025.csv";af=ap+"ac_hourly.csv"
    a=records(digest_file(root,af,sm["ac_hourly_sha256"]))
    e=records(digest_file(root,ef,em["energy_csv_sha256"]))
    require(len(a)==len(e)==8760,"A rows")
    require(all(a[i]["timestamp_lst"]==e[i]["timestamp_lst"] for i in hours),"A selected chronology")
    return dict(case_id=case,assignment=sm["scenario"],transformer=sm["transformer"],members=em["selected_house_ids"],hardware=em["hardware"],
        network=dict(topology=sm["topology"],placement="head",pf=sm["pf"],length_factor=sm["length_factor"],q_ratio=sm["q_ratio_daylight"]),
        source=dict(qualification_receipt=A_RECEIPT,energy_manifest=ep+"energy_manifest.json",energy_csv=ef,energy_sha256=em["energy_csv_sha256"],
                    ac_summary=ap+"ac_summary.json",ac_csv=af,ac_sha256=sm["ac_hourly_sha256"]),
        timestamps=[e[i]["timestamp_lst"] for i in hours])
def read_b(root,scenario,hours,policy):
    required={"run_id","case_id","condition","layout","transformer_kva","placement"}
    require(set(scenario)==required and scenario["placement"] in ("head","middle","end"),"B scenario fields")
    rec=read_json(root,B_RECEIPT,PINNED[B_RECEIPT])["report"]
    require(rec["status"]=="PASS" and rec["policy_points"]==360,"B qualification")
    b4=read_json(root,B4,PINNED[B4]);b42=read_json(root,B42,PINNED[B42]);read_json(root,B1,PINNED[B1])
    plan=[x for x in b4["preflight"]["plan"] if x["run_id"]==scenario["run_id"]]
    require(len(plan)==1,"B run identity");h=plan[0]
    require(float(h["transformer_kva"])==float(scenario["transformer_kva"]),"B transformer identity")
    with read_zip(digest_file(root,CONTROL_B,b42["archive"]["sha256"])) as z:
        raw=z.read("plan.csv")
        require(sha(raw)==b42["report"]["output_hashes"]["plan.csv"],"B signed selection hash")
        rows=[x for x in records(raw) if all(x[k]==scenario[k] for k in ("run_id","case_id","condition","layout")) and float(x["transformer_kva"])==float(scenario["transformer_kva"])]
        selected={int(x["hour_index"]):x for x in rows}
        require(len(selected)==len(rows) and all(i in selected for i in hours),"B hours not in signed B42 selection")
    require(all(selected[i]["pf"]==selected[hours[0]]["pf"] and selected[i]["route_factor"]==selected[hours[0]]["route_factor"] for i in hours),"B configuration parity")
    with read_zip(digest_file(root,ANNUAL_B,"2459b870835694ced0b0cb504cb2542a4e8e0c0195b26525975ea83d50af6fef")) as z:
        name=h["run_id"]+"_hourly.csv";raw=z.read(name)
        require(sha(raw)==b4["report"]["output_hashes"][name],"B annual member")
        e=records(raw);require(len(e)==8760,"B trajectory size")
    # Match the saved active power and clock. No solve or AC validation here.
    for i in hours:
        r=selected[i]
        require(abs(float(e[i]["inverter_ac_kw"])-float(r["inverter_p_kw"]))<=1e-8,"B dispatch linkage")
        require(datetime.fromisoformat(e[i]["timestamp_lst"])==datetime.fromisoformat(r["timestamp"]),"B timestamp linkage")
    first=selected[hours[0]]
    return dict(case_id=scenario["case_id"],run_id=h["run_id"],members=h["members"].split(";"),
        hardware={k:h[k] for k in ("panels","battery_modules","battery_power_dc_kw","inverter_kva","transformer_kva","loading_pu")},
        network=dict(topology=first["topology"],placement=scenario["placement"],condition=scenario["condition"],layout=scenario["layout"],pf=float(first["pf"]),length_factor=float(first["route_factor"])),
        source=dict(qualification_receipt=B_RECEIPT,geometry_receipt=B1,annual_archive=ANNUAL_B,annual_member=name,annual_member_sha256=b4["report"]["output_hashes"][name],control_archive=CONTROL_B,control_archive_sha256=b42["archive"]["sha256"]),
        timestamps=[e[i]["timestamp_lst"] for i in hours])
def plan(root,request):
    root=root.resolve();reg=verify_registry(root)
    require(set(request)=={"schema_version","study","energy_mode","ac_policy","scenario","hour_indices","output_directory"} and request["schema_version"]==1,"Request schema")
    study=request["study"];policy=request["ac_policy"]
    require(study in ("A","B") and request["energy_mode"]=="ARCHIVED_FIXED_HARDWARE","Study/energy route not qualified")
    require(policy in (("A_V6",) if study=="A" else ("B42_Q0","B42_CONTROL")),"Policy mismatch")
    hours=request["hour_indices"]
    require(isinstance(hours,list) and 1<=len(hours)<=48 and all(type(i) is int and 0<=i<8760 for i in hours) and hours==sorted(set(hours)),"Use 1–48 distinct ordered indices")
    out=request["output_directory"]
    require(isinstance(out,str) and re.fullmatch(r"remote-research/production-plans/[A-Za-z0-9][A-Za-z0-9_-]{0,80}",out),"Output namespace")
    target=safe_path(root,out);require(not target.exists(),"Refuse existing science output")
    require(isinstance(request["scenario"],dict),"Scenario object required")
    evidence=read_a(root,request["scenario"],hours) if study=="A" else read_b(root,request["scenario"],hours,policy)
    return dict(status="PLAN_ONLY_FROZEN",schema_version=1,execution_authorized=False,request=request,evidence=evidence,
                expected_policy_rows=len(hours)*(5 if policy=="B42_CONTROL" else 1),new_LP_solves=0,new_AC_solves=0,
                annual_ac_qualified=False,registry_source=reg["source_commit"],
                limitations=["Source linkage and output plan only, no electrical results.",
                             "Selected hours may be signed source points outside the prior regression subset.",
                             "Network reconstruction and numerical validation occur in a later execution gate.",
                             "No annual AC, causal, investment, feedback, or Study C execution route."])
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--repo-root",type=Path,default=Path("."));a.add_argument("--request",type=Path,required=True)
    x=a.parse_args();print(json.dumps(plan(x.repo_root,json.loads(x.request.read_text(encoding="utf-8"))),indent=2,allow_nan=False))
if __name__=="__main__":main()
