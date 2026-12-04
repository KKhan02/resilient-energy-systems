"""Authenticate original Study A archive supplied by the owner; optionally preserve exact bytes. No AC/LP."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "case1/studies/SEEDExchange_StudyA_Battery_Closure_2026-11-24/A1_HEAD_RESERVE_ANNUAL_JOB_18413077541_REPORT.json"
DEST = ROOT / "case1/studies/architecture_comparison/outputs/c1_reference_2026-12-04/ORIGINAL_JOB_18413077541_ARTIFACTS.zip"
ARCHIVE_SHA256 = "61d19e24c582cacceb0defe8fff31024811ce4733de6a16b311bbc015e26b7d8"
ARCHIVE_BYTES = 12979368
ORIGINAL_REPORT_SHA256 = "cb0237777c4179256f074e9dc75cf9aee8571bd6415a4b0693bfb9e580ee3a97"
JOB = "18413077541"
EXECUTION = "8114e85f161a0104de5f9f6f6ab51dcae67e4ff5"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def verify(path):
    require(path.is_file() and path.stat().st_size == ARCHIVE_BYTES, "Original archive size")
    raw = path.read_bytes()
    require(sha(raw) == ARCHIVE_SHA256, "Original archive SHA-256")
    report = json.loads(REPORT.read_bytes())
    pins = report["output_sha256"]
    require(str(report["job_id"]) == JOB and report["execution_commit"] == EXECUTION and len(pins) == 37, "Repository source report")
    clock = [(dt.datetime(2025, 1, 1) + dt.timedelta(hours=i)).isoformat(sep=" ") for i in range(8760)]
    annual = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and z.testzip() is None, "ZIP uniqueness/CRC")
        original = z.read("remote-research/A1_HEAD_RESERVE_ANNUAL_REPORT.json")
        require(sha(original) == ORIGINAL_REPORT_SHA256, "Original report bytes")
        original_report = json.loads(original)
        require(str(original_report["job_id"]) == JOB and original_report["execution_commit"] == EXECUTION, "Original report source identity")
        require(original_report["output_sha256"] == pins, "Exact signed output map")
        for name, digest in pins.items():
            member = z.read("remote-research/" + name)
            require(sha(member) == digest, "Member hash: " + name)
            if name.endswith(("_8760.csv", "_ANNUAL_AC.csv")):
                rows = csv.DictReader(io.StringIO(member.decode("utf-8-sig")))
                require([row["timestamp_lst"] for row in rows] == clock, "Annual chronology: " + name)
                annual += 1
        require(annual == 23, "Annual file coverage")
    return raw

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=DEST)
    parser.add_argument("--publish", action="store_true", help="Copy authenticated original ZIP to the repository; never overwrite")
    args = parser.parse_args()
    raw = verify(args.archive.resolve())
    if args.publish:
        DEST.parent.mkdir(parents=True, exist_ok=True)
        if DEST.exists():
            require(DEST.stat().st_size == ARCHIVE_BYTES and sha(DEST.read_bytes()) == ARCHIVE_SHA256, "Conflicting destination; do not overwrite")
        else:
            with DEST.open("xb") as f:
                f.write(raw)
        require(sha(DEST.read_bytes()) == ARCHIVE_SHA256, "Destination readback")
        print("EXACT ORIGINAL PRESERVED:", DEST.relative_to(ROOT))
    print("C1 ORIGINAL ARCHIVE PASS | 37/37 signed hashes | 23/23 annual files | 201480 hourly rows | 0 AC | 0 LP")

if __name__ == "__main__":
    main()
