"""CR00 publication qualification candidate, adapted from the qualified research
publisher at 70d2f4504249e525d9bb898a4c8872b806b82480. Only manifest-listed immutable source blobs and two receipt blobs may be published.
No stored credentials, research branch writes, force push or working tree changes.
"""
from __future__ import annotations
import base64, hashlib, json, os, re, subprocess, tempfile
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

def collect(pipeline):
    folder=ROOT/"course_project/results"/("cr00_job_"+pipeline)
    path=folder/"receipt.json"
    require(path.is_file() and not path.is_symlink() and not folder.is_symlink(), "Missing or unsafe receipt")
    raw=path.read_bytes()
    receipt=json.loads(raw)
    manifest=json.loads((ROOT/"course_project/SOURCE_MANIFEST.json").read_bytes())
    require(receipt["status"]=="SOURCE_COPY_PASS_NOT_NUMERICAL_QUALIFICATION" and receipt["source_commit"]==manifest["source_commit"], "Source identity")
    require(receipt["new_ac"]==receipt["new_lp"]==0 and receipt["households"]==34 and receipt["pv_kwp"]==23.925, "CR00 scope")
    require(receipt["committed_copies"]==len(manifest["committed_exact_copies"]), "Committed source count")
    records=receipt["copies"]
    require(len(records)==len(manifest["materialize_preserving_repo_relative_paths"]), "Materialization count")
    require({r["source"] for r in records}==set(manifest["materialize_preserving_repo_relative_paths"]), "Materialized paths")
    snapshot=manifest["snapshot_root"]+"/"
    require(snapshot=="course_project/source_snapshot/v1/", "Snapshot root")
    require(receipt["snapshot_root"]==manifest["snapshot_root"] and receipt["input_audit"]["hours"]==8760 and receipt["input_audit"]["profile_count"]==35, "Input audit scope")
    source_files={}
    for record in records:
        b=subprocess.check_output(["git","show",manifest["source_commit"]+":"+record["source"]],cwd=ROOT)
        oid=subprocess.check_output(["git","rev-parse",manifest["source_commit"]+":"+record["source"]],cwd=ROOT).decode().strip()
        require(sha(b)==record["sha256"] and len(b)==record["bytes"] and oid==record["blob"], "Source receipt readback")
        source_files[snapshot+record["source"]]=b
    prefix="course_project/results/cr00_pipeline_"+pipeline+"/"
    files={**source_files,prefix+"receipt.json":raw}
    files[prefix+"publication_manifest.json"]=canonical({"schema":"course_cr00_publication_v1","source_commit":receipt["source_commit"],"execution_commit":os.environ["CI_COMMIT_SHA"],"pipeline_id":pipeline,"destination":DESTINATION,"new_AC":0,"new_LP":0,"files":{k:{"bytes":len(v),"sha256":sha(v)} for k,v in files.items()}})
    return prefix,files

def publish_exact(prefix, files, pipeline):
    require(prefix == "course_project/results/cr00_pipeline_" + pipeline + "/", "Unapproved publication root")
    manifest=json.loads((ROOT/"course_project/SOURCE_MANIFEST.json").read_bytes())
    snapshot="course_project/source_snapshot/v1/"
    allowed={snapshot+p for p in manifest["materialize_preserving_repo_relative_paths"]} | {prefix+"receipt.json",prefix+"publication_manifest.json"}
    require(set(files)==allowed, "Unexpected publication members")
    for name, data in files.items():
        require(name in allowed and (name.startswith(prefix) or name.startswith(snapshot)) and re.fullmatch(r"[A-Za-z0-9_ ./-]+", name) is not None
                and all(part not in ("", ".", "..") for part in name.split("/")), "Unsafe path")
        require(len(data) <= MAX_FILE_BYTES, "File size limit")
    require(sum(map(len, files.values())) <= MAX_BATCH_BYTES, "Batch size limit")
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
    with tempfile.TemporaryDirectory(prefix="seed-publish-") as td:
        index = Path(td) / "index"
        git(["read-tree", parent], index=index)
        for path, data in sorted(files.items()):
            # Never overwrite previously published evidence, even if a rerun is attempted.
            require(git(["ls-tree", "-z", parent, "--", path])[0] == b"", "Destination already exists: " + path)
            oid = git(["hash-object", "-w", "--stdin", "--no-filters"], data=data)[0].decode().strip()
            require(re.fullmatch(r"[0-9a-f]{40,64}", oid) is not None, "Invalid blob ID")
            git(["update-index", "--add", "--cacheinfo", "100644", oid, path], index=index)
            require(git(["show", ":" + path], index=index)[0] == data, "Staged byte mismatch")
        tree = git(["write-tree"], index=index)[0].decode().strip()
        commit = git(["commit-tree", tree, "-p", parent, "-m",
                      "[ci skip] Course CR00 source receipt pipeline " + pipeline])[0].decode().strip()
        changed = git(["diff-tree", "--no-commit-id", "--name-only", "-r", "-z", parent, commit])[0]
        require(set(changed.decode().rstrip("\0").split("\0")) == set(files), "Commit path scope")
        for path, data in files.items():
            require(git(["show", commit + ":" + path])[0] == data, "Commit blob mismatch")
        git(["push", URL, commit + ":" + DESTINATION])
        actual = git(["ls-remote", "--refs", URL, DESTINATION])[0].decode().strip().split("\t")
        require(actual == [commit, DESTINATION], "Remote commit readback mismatch")
    print("PUBLICATION_PASS " + json.dumps({"pipeline_id": pipeline, "parent": parent,
          "commit": commit, "destination": DESTINATION, "files": len(files),
          "bytes": sum(map(len, files.values())), "manifest_sha256": sha(files[prefix + "publication_manifest.json"]),
          "new_AC": 0, "new_LP": 0}, sort_keys=True), flush=True)

if __name__=="__main__":
    pipeline=gate()
    prefix,files=collect(pipeline)
    publish_exact(prefix,files,pipeline)
