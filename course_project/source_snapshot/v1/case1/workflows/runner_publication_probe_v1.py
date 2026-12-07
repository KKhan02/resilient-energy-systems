"""Guarded exact-byte research result publisher. Synthetic qualification mode only.

Uses the same-project ephemeral CI job token, never a stored credential.
Creates Git blobs and an alternate index without changing the working tree.
No force push, no branch creation, no writes to main or the execution branch.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "88036556"
RUNNER = "60033802"
EXECUTION = "execution/research-94022-stress-2026-11-26"
DESTINATION = "refs/heads/sync/seedexchange-local-2026-11-17"
URL = "https://gitlab.com/KKhan02/resilient-energy-systems.git"
PROBE = ROOT / "remote-research" / "publication-probe"
REGISTRY = {
    "reference": {"energy.csv": b"hour,energy_kwh\r\n0,1.25\r\n1,2.50\r\n",
                  "receipt.json": b'{"fixture":"reference","rows":2,"new_AC":0,"new_LP":0}\n'},
    "severe": {"ac.csv": b"hour,voltage_pu\n0,0.98\n1,1.01\n",
               "receipt.json": b'{"fixture":"severe","rows":2,"new_AC":0,"new_LP":0}\n'},
}
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_BATCH_BYTES = 64 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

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
    return pipeline

def produce(label):
    pipeline = gate()
    folder = PROBE / label
    folder.mkdir(parents=True, exist_ok=False)
    members = REGISTRY[label]
    for name, data in members.items():
        (folder / name).write_bytes(data)
    manifest = {"schema": "publication_probe_v1", "project_id": PROJECT,
                "pipeline_id": pipeline, "label": label,
                "source_commit": os.environ["CI_COMMIT_SHA"],
                "files": {name: {"bytes": len(data), "sha256": sha(data)}
                          for name, data in sorted(members.items())}}
    (folder / "manifest.json").write_bytes(canonical(manifest))
    print("PROBE_PRODUCER_PASS " + label + " " + json.dumps(manifest["files"], sort_keys=True), flush=True)

def read_probe(pipeline):
    require(set(p.name for p in PROBE.iterdir()) == set(REGISTRY), "Producer directory coverage")
    result = {}
    prefix = "case1/repository_audits/runner_publication_qualification/pipeline_" + pipeline + "/"
    for label, expected in REGISTRY.items():
        folder = PROBE / label
        require(folder.is_dir() and not folder.is_symlink(), "Invalid producer directory")
        require(set(p.name for p in folder.iterdir()) == set(expected) | {"manifest.json"}, "Unexpected producer members")
        manifest_path = folder / "manifest.json"
        require(not manifest_path.is_symlink() and manifest_path.is_file(), "Invalid manifest path")
        manifest_raw = manifest_path.read_bytes()
        manifest = json.loads(manifest_raw)
        require(manifest == {"schema": "publication_probe_v1", "project_id": PROJECT,
                            "pipeline_id": pipeline, "label": label,
                            "source_commit": os.environ["CI_COMMIT_SHA"],
                            "files": {name: {"bytes": len(data), "sha256": sha(data)}
                                      for name, data in sorted(expected.items())}}, "Producer manifest mismatch")
        for name, expected_bytes in expected.items():
            path = folder / name
            require(path.is_file() and not path.is_symlink(), "Invalid producer file")
            data = path.read_bytes()
            require(data == expected_bytes, "Fixture byte mismatch")
            result[prefix + label + "/" + name] = data
        result[prefix + label + "/manifest.json"] = manifest_raw
    result[prefix + "publication_manifest.json"] = canonical({
        "schema": "runner_publication_v1", "pipeline_id": pipeline,
        "execution_commit": os.environ["CI_COMMIT_SHA"], "destination": DESTINATION,
        "new_AC": 0, "new_LP": 0,
        "files": {name: {"bytes": len(data), "sha256": sha(data)}
                  for name, data in sorted(result.items())}})
    return prefix, result

def publish_exact(prefix, files, pipeline):
    require(prefix == "case1/repository_audits/runner_publication_qualification/pipeline_" + pipeline + "/", "Unapproved publication root")
    require(len(files) == 7, "Unexpected publication count")
    for name, data in files.items():
        require(name.startswith(prefix) and re.fullmatch(r"[A-Za-z0-9_./-]+", name) is not None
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
            git(["update-index", "--add", "--cacheinfo", "100644," + oid + "," + path], index=index)
            require(git(["show", ":" + path], index=index)[0] == data, "Staged byte mismatch")
        tree = git(["write-tree"], index=index)[0].decode().strip()
        commit = git(["commit-tree", tree, "-p", parent, "-m",
                      "[ci skip] Qualify exact runner publication pipeline " + pipeline])[0].decode().strip()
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

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["reference", "severe", "publish"])
    args = parser.parse_args()
    pipeline = gate()
    if args.mode == "publish":
        prefix, files = read_probe(pipeline)
        publish_exact(prefix, files, pipeline)
    else:
        produce(args.mode)

if __name__ == "__main__":
    main()
