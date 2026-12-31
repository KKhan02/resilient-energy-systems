"""Guarded FA5.1 annual archive publication; no solver execution."""
from __future__ import annotations
import base64, hashlib, json, os, re, subprocess, tempfile, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
PROJECT = "88036556"
RUNNER = "60033802"
EXECUTION = "course/transformer-constrained-2026-12-07"
DESTINATION = "refs/heads/" + EXECUTION
URL = "https://gitlab.com/KKhan02/resilient-energy-systems.git"
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_BATCH_BYTES = 64 * 1024 * 1024

def require(condition, message):
    if not condition: raise RuntimeError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")

def gate():
    expected = {"CI_PROJECT_ID": PROJECT, "CI_RUNNER_ID": RUNNER,
                "CI_COMMIT_REF_PROTECTED": "true", "CI_PIPELINE_SOURCE": "api",
                "CI_COMMIT_BRANCH": EXECUTION}
    for key, value in expected.items():
        require(os.environ.get(key) == value, "Execution identity mismatch: " + key)
    pipeline = os.environ.get("CI_PIPELINE_ID", "")
    require(re.fullmatch(r"[1-9][0-9]*", pipeline) is not None, "Pipeline ID missing")
    require(subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT).decode().strip()
            == os.environ["CI_COMMIT_SHA"], "Execution checkout mismatch")
    return pipeline

def publish_exact(prefix,files,pipeline,stage='fa51'):
    require(stage in ("fa51","fa52a","fa52b1","fa53a","fa53b","fa54a","fa54b","fa54c","fa54d","fa55a","fa55b","fa56","fa56_recovery","fa56_overnight","fa57","islanding_economics","islanding_duration") and prefix=="course_project/results/"+stage+"_pipeline_"+pipeline+"/","destination root")
    require(files and all(re.fullmatch(r"[A-Za-z0-9_./-]+",name) and name.startswith(prefix) and all(part not in ("",".","..") for part in name.split("/")) and len(data)<=MAX_FILE_BYTES for name,data in files.items()),"publication paths or sizes")
    token = os.environ.get("CI_JOB_TOKEN", "")
    require(bool(token), "CI_JOB_TOKEN unavailable")
    auth = base64.b64encode(("gitlab-ci-token:" + token).encode()).decode("ascii")
    env = os.environ.copy()
    # Do not expose authentication on a command line, in a remote URL, or in a trace.
    for key in list(env):
        if key.startswith(("GIT_TRACE", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) or key in (
            "GIT_CURL_VERBOSE", "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS", "GIT_INDEX_FILE",
            "GIT_ASKPASS", "SSH_ASKPASS"):
            env.pop(key, None)
    env.update({"GIT_CONFIG_COUNT": "4",
                "GIT_CONFIG_KEY_0": "http.https://gitlab.com/.extraHeader",
                "GIT_CONFIG_VALUE_0": "Authorization: Basic " + auth,
                "GIT_CONFIG_KEY_1": "credential.helper", "GIT_CONFIG_VALUE_1": "",
                "GIT_CONFIG_KEY_2": "http.followRedirects", "GIT_CONFIG_VALUE_2": "false",
                "GIT_CONFIG_KEY_3": "core.longpaths", "GIT_CONFIG_VALUE_3": "true",
                "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never",
                "GIT_AUTHOR_NAME": "SEEDExchange Research Runner",
                "GIT_AUTHOR_EMAIL": "research-runner@users.noreply.gitlab.com",
                "GIT_COMMITTER_NAME": "SEEDExchange Research Runner",
                "GIT_COMMITTER_EMAIL": "research-runner@users.noreply.gitlab.com"})
    def git(args, data=None, index=None, acceptable=(0,)):
        current = env.copy()
        if index is not None:
            current["GIT_INDEX_FILE"] = str(index)
        p = subprocess.run(["git", *args], cwd=ROOT, env=current, input=data,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if p.returncode not in acceptable:
            # Do not print raw Git stderr; even exceptional credential messages stay private.
            print("GIT_OPERATION_FAILED " + args[0] + " exit=" + str(p.returncode), flush=True)
            raise RuntimeError("Git operation failed: " + args[0])
        return p.stdout, p.returncode

    git(["fetch", "--no-tags", "--depth=1", URL, DESTINATION])
    parent = git(["rev-parse", "FETCH_HEAD"])[0].decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40,64}", parent) is not None, "Invalid destination commit")
    require(parent == os.environ["CI_COMMIT_SHA"], "Course branch changed since pipeline start")
    # The target branch must already exist and must be unchanged at push time.
    require(git(["ls-remote", "--refs", URL, DESTINATION])[0].decode().strip().split("\t") == [parent, DESTINATION],
            "Destination changed during fetch")
    # Each commit stays below the existing 64 MiB batch limit; one final
    # non-force push publishes the complete chain, never a partial remote batch.
    original=parent
    groups=[];group=[];size=0
    for name in sorted(files):
        n=len(files[name])
        if size+n>MAX_BATCH_BYTES:
            groups.append(group);group=[];size=0
        group.append(name);size+=n
    if group:groups.append(group)
    with tempfile.TemporaryDirectory(prefix="seed-fa51-publish-") as td:
        index=Path(td)/"index"
        for j,group in enumerate(groups,1):
            require(sum(len(files[name]) for name in group)<=MAX_BATCH_BYTES,"batch cap")
            git(["read-tree",parent],index=index)
            for path in group:
                data=files[path]
                require(git(["ls-tree","-z",parent,"--",path])[0]==b"","destination exists")
                oid=git(["hash-object","-w","--stdin","--no-filters"],data=data)[0].decode().strip()
                require(re.fullmatch(r"[0-9a-f]{40,64}",oid) is not None,"blob ID")
                git(["update-index","--add","--cacheinfo","100644",oid,path],index=index)
                require(git(["show",":"+path],index=index)[0]==data,"staged bytes")
            tree=git(["write-tree"],index=index)[0].decode().strip()
            commit=git(["commit-tree",tree,"-p",parent,"-m",f"[ci skip] {stage.upper()} grid-only pipeline {pipeline} batch {j}/{len(groups)}"])[0].decode().strip()
            changed=git(["diff-tree","--no-commit-id","--name-only","-r","-z",parent,commit])[0]
            require(set(changed.decode().rstrip("\0").split("\0"))==set(group),"commit scope")
            parent=commit
        for path,data in files.items():require(git(["show",parent+":"+path])[0]==data,"final byte parity")
        require(git(["ls-remote","--refs",URL,DESTINATION])[0].decode().strip().split("\t")==[original,DESTINATION],"destination changed")
        git(["push",URL,parent+":"+DESTINATION])
        require(git(["ls-remote","--refs",URL,DESTINATION])[0].decode().strip().split("\t")==[parent,DESTINATION],"remote commit readback")
    print("FA51_PUBLICATION_PASS "+json.dumps(dict(pipeline_id=pipeline,parent=original,commit=parent,files=len(files),bytes=sum(map(len,files.values())),batches=len(groups),manifest_sha256=sha(files[prefix+"publication_manifest.json"])),sort_keys=True),flush=True)

def main():
    pipeline=gate()
    sys.path.insert(0,str(ROOT/"course_project/models/corrected_v1"))
    from grid_only import release_check,reference_networks
    from geometry import source_geometry
    from qualify_grid_io import readback
    import numpy as np
    import pandas as pd
    release=release_check()
    out=ROOT/"course_project/outputs/fa51_grid"
    manifest_bytes=(out/"manifest.json").read_bytes()
    m=json.loads(manifest_bytes)
    require(m["stage"]=="CORRECTED_GRID_ONLY_REFERENCE" and m["commit"]==os.environ["CI_COMMIT_SHA"] and m["release"]==release and m["plan_sha256"]==release["plan_sha256"],"annual manifest identity")
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    cases=m["cases"]
    require(len(cases)==10 and {s["case"] for s in cases}=={"|".join(k) for k in ref} and sum(s["hours"] for s in cases)==87600,"scope")
    require(m["source_hashes"]==report["source_hashes"]==41,"source count")
    require({x.name for x in out.iterdir()}=={"manifest.json"}|{s["archive"] for s in cases},"unexpected producer files")
    prefix="course_project/results/fa51_pipeline_"+pipeline+"/"
    files={prefix+"manifest.json":manifest_bytes};entries=[]
    expected=pd.date_range("2025-01-01",periods=8760,freq="h")
    for s in cases:
        key=tuple(s["case"].split("|"));n=ref[key]
        require(s["archive"]=="_".join(key)+".npz" and not s["fixture"] and s["hours"]==8760,"archive case")
        readback(s,out)
        with np.load(out/s["archive"],allow_pickle=False) as a:
            require(pd.DatetimeIndex(pd.to_datetime(a["timestamp"])).equals(expected),"annual chronology")
            houses=sorted(n["house_terminals"]);require(a["houses"].tolist()==houses,"house identity")
            ids=[n["house_terminals"][h][2] for h in houses]
            require(a["profile_index"].tolist()==ids and a["house_legs"].tolist()==[n["house_terminals"][h][1] for h in houses],"binding")
            np.testing.assert_array_equal(a["demand_kw"],profiles[ids].to_numpy())
            np.testing.assert_allclose(a["demand_kw"].sum(axis=0),1898.,rtol=0,atol=1e-8)
            require(s["complete"]==(s["unresolved"]==0),"completion")
            if s["unresolved"]:require(s["annual_import_kwh"] is None and s["annual_loss_kwh"] is None and not s["annual_feasible"],"unresolved not feasible")
        data=(out/s["archive"]).read_bytes()
        require(sha(data)==s["sha256"],"original NPZ hash")
        parts=[]
        for i in range(0,len(data),8*1024*1024):
            chunk=data[i:i+8*1024*1024]
            name=s["archive"]+f".part{i//(8*1024*1024):03d}"
            files[prefix+name]=chunk
            parts.append(dict(name=name,bytes=len(chunk),sha256=sha(chunk)))
        require(sha(b"".join(files[prefix+x["name"]] for x in parts))==s["sha256"],"chunk reassembly")
        entries.append(dict(archive=s["archive"],bytes=len(data),sha256=s["sha256"],parts=parts))
    receipt=dict(stage="FA5.1",pipeline_id=pipeline,source_commit=os.environ["CI_COMMIT_SHA"],new_AC=87600,new_LP=0,converged=sum(s["converged"] for s in cases),unresolved=sum(s["unresolved"] for s in cases),archives=entries,manifest_sha256=sha(manifest_bytes),source_hashes=41,readback="Exact original NPZ bytes and source demand identity; no additional AC solves.")
    files[prefix+"publication_manifest.json"]=canonical(receipt)
    publish_exact(prefix,files,pipeline)

if __name__=="__main__":main()
