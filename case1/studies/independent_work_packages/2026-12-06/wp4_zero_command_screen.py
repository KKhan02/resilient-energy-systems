"""Independent WP4.6b.4 nighttime zero-supervisory-command feasibility screen.
No AC/LP solves; event-specific parent start SOC, not a chronological fallback.
"""
import csv
import hashlib
import io
import json
import math
import subprocess
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BASE = "case1/studies/independent_work_packages/2026-12-06/"
POINTS = (
    ("9102b15d7badc33f95b9648e45d407764b866dad", "wp4_measured_night_controller/pipeline_3174055987/oracle.csv", 2223528, "9d44e41f51ba159c3d8df0f61b9be927d1f1572ce5954c093ec65e7c1b06be14"),
    ("59d7d2b074a3d34805234bf6a2f8fed053971f87", "wp4_margin_m2/pipeline_3177496835/new_points.csv", 136787, "acd32b0fc11f12af967b8ceec187ba010482f41af787eb1aa508e67f7ce38668"),
    ("a476522a90a7cb6ec493f9eb047fcc3b30b9fc2f", "wp4_guarded_margin_m2/pipeline_3177568996/new_points.csv", 96160, "18e9569638ab7e0b1a7a83668cbcc07eb8ec1ab22f495a7acd7d43107b0ced25"),
    ("82146fe7d7d2eb37574e5e2fabad9600c8848ad6", "wp4_bias_m2/pipeline_3178862857/new_points.csv", 275208, "3aa89561dabd0386be376a23a931d263ec9fc984ea8ed70c96d4f5c944acc0e6"),
    ("a38953fee70ebf6dc2f5e454c24b69d9f5330460", "wp4_actuation_delay_m2/pipeline_3179182573/new_points.csv", 353747, "ba42ea35f1abd13880b480b17ed56d5f83b378dbe0cb65f2396677aa330ae003"),
    ("3b3745adeefb76464027fe5924f5e415c6588f79", "wp4_observation_delay_m2/pipeline_3180142361/new_points.csv", 543118, "ad0770782675a68c0cc098c08d98e8d0bd18003c8a638fa14a59e8bb342e42cd"),
)
PARENTS = (
    ("a38953fee70ebf6dc2f5e454c24b69d9f5330460", "wp4_actuation_delay_m2/pipeline_3179182573/NOMINAL_DELAY_annual.csv", 3844633, "ff178b75d87e3c26e915e2c29bde7231cd9dd99ac2746f35146f8e68d7cba080"),
    ("a38953fee70ebf6dc2f5e454c24b69d9f5330460", "wp4_actuation_delay_m2/pipeline_3179182573/GUARDED_DELAY_annual.csv", 3835639, "6b421190f0d7c0f158723944047cbebf3e511bf8782af0efd1d6f63f17d19cb6"),
    ("3b3745adeefb76464027fe5924f5e415c6588f79", "wp4_observation_delay_m2/pipeline_3180142361/NOMINAL_STALE_annual.csv", 4747384, "e04646fb98e595bdf7f8df84be0f3ea94e70c010e9e01afe7dfa458f61885610"),
    ("3b3745adeefb76464027fe5924f5e415c6588f79", "wp4_observation_delay_m2/pipeline_3180142361/GUARDED_STALE_annual.csv", 4747472, "8db9c9efbb5c49aa6e7c5e8035bd6610f9c506e4c3a777c1fb572349478aa068"),
)
def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)

def load(pin):
    ref, path, size, digest = pin
    data = subprocess.check_output(["git", "show", ref + ":" + BASE + path], cwd=ROOT)
    require(len(data) == size and hashlib.sha256(data).hexdigest() == digest, "Signed byte mismatch: " + path)
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows), "CSV width")
    return rows

def f(row, key):
    return float(row[key])

def feasible(row):
    return (row["status"] == "CONVERGED" and row["ac_feasible"] == "True"
            and f(row, "min_v_pu") >= .95 and f(row, "max_v_pu") <= 1.05
            and f(row, "max_trafo_pct") <= 100 and f(row, "max_line_pct") <= 100)

def main():
    grouped = defaultdict(list)
    npoints = 0
    for pin in POINTS:
        for r in load(pin):
            if r["status"] != "CONVERGED" or not r.get("v_PCC") or f(r, "q_selected_kvar") != 0:
                continue
            require(all(math.isfinite(f(r, k)) for k in ("v_PCC", "v_H01", "v_H06", "request_p_kw", "min_v_pu", "max_v_pu", "max_trafo_pct", "max_line_pct")), "Nonfinite point")
            require(abs(f(r, "request_p_kw") - f(r, "inverter_ac_kw")) <= 1e-8, "P identity")
            grouped[r["timestamp_lst"]].append((r, pin[1]))
            npoints += 1
    require(npoints == 12263, "AC record coverage")
    clock = [(datetime(2025, 1, 1) + timedelta(hours=i)).strftime("%Y-%m-%d %H:%M:%S") for i in range(8760)]
    summaries, witnesses = [], []
    eta = .95 * math.sqrt(.95)
    expected_below = [22, 24, 29, 29]
    failure_times = None
    for ix, pin in enumerate(PARENTS):
        rows = load(pin)
        require([r["timestamp_lst"] for r in rows] == clock, "Annual chronology")
        label = Path(pin[1]).stem
        night = [r for r in rows if r["night"] == "True"]
        require(len(night) == 4353 and all(f(r, "pv_dc_available_kw") <= 1e-9 for r in night), "Night scope")
        s = dict(parent=label, annual=8760, night=4353, zero_failed=0, zero_uv=0, zero_thermal=0,
                 zero_below_target=0, sensor_missed_uv=0, feasible_witness=0, missing_witness=0,
                 energy_sum=0., below_reserve=0, max_required_kw=0., minimum_zero_voltage=1., maximum_zero_trafo=0.)
        failed = []
        for r in night:
            ts = r["timestamp_lst"]
            candidates = grouped[ts]
            zeros = [q for q, _ in candidates if abs(f(q, "request_p_kw")) <= 1e-10]
            require(bool(zeros), "Missing zero point " + ts)
            z = zeros[0]
            for other in zeros[1:]:
                require(feasible(z) == feasible(other) and all(abs(f(z, k)-f(other, k)) <= tol for k, tol in (("min_v_pu",1e-8),("max_v_pu",1e-8),("max_trafo_pct",1e-5),("max_line_pct",1e-5),("v_PCC",1e-8),("v_H01",1e-8),("v_H06",1e-8))), "Conflicting zero-state evidence " + ts)
            v = f(z, "min_v_pu")
            s["minimum_zero_voltage"] = min(s["minimum_zero_voltage"], v)
            s["maximum_zero_trafo"] = max(s["maximum_zero_trafo"], f(z, "max_trafo_pct"))
            s["zero_below_target"] += v < .951
            if feasible(z):
                continue
            failed.append(ts)
            s["zero_failed"] += 1
            s["zero_uv"] += v < .95
            s["zero_thermal"] += f(z, "max_trafo_pct") > 100 or f(z, "max_line_pct") > 100
            observed = min(f(z, k) for k in ("v_PCC", "v_H01", "v_H06"))
            s["sensor_missed_uv"] += v < .95 and observed >= .95
            soc = f(r, "start_physical_soc")
            upper = min(f(r, "demand_kw"), 8., eta * min(max(0., (soc-.2)*21.504), 8.610383666211986))
            possible = [(q, path) for q, path in candidates if feasible(q) and 0 <= f(q, "request_p_kw") <= upper+1e-8]
            if not possible:
                s["missing_witness"] += 1
                continue
            w, path = min(possible, key=lambda x:f(x[0], "request_p_kw"))
            pw = f(w, "request_p_kw")
            energy = pw / eta
            end = soc - energy / 21.504
            require(end >= .2-1e-8 and pw <= f(r, "demand_kw")+1e-8, "Physical limit")
            s["feasible_witness"] += 1
            s["energy_sum"] += energy
            s["below_reserve"] += end < .4-1e-10
            s["max_required_kw"] = max(s["max_required_kw"], pw)
            witnesses.append(dict(parent=label,timestamp_lst=ts,parent_start_soc=soc,zero_v_pu=v,
                                  zero_observed_v_pu=observed,zero_trafo_pct=f(z,"max_trafo_pct"),
                                  upper_ac_kw=upper,witness_ac_kw=pw,witness_v_pu=f(w,"min_v_pu"),
                                  witness_trafo_pct=f(w,"max_trafo_pct"),witness_line_pct=f(w,"max_line_pct"),
                                  witness_stored_kwh=energy,witness_end_soc=end,witness_source=path))
        s["days"] = len({t[:10] for t in failed})
        require(failure_times is None or failed == failure_times, "Zero-state time parity")
        failure_times = failed
        require((s["zero_failed"],s["zero_uv"],s["zero_thermal"],s["zero_below_target"],s["sensor_missed_uv"],s["feasible_witness"],s["missing_witness"],s["days"]) == (73,73,3,91,0,73,0,51), "Independent count parity")
        require(s["below_reserve"] == expected_below[ix] and abs(s["energy_sum"]-79.68547472924979)<1e-9 and abs(s["max_required_kw"]-4.064744764825782)<1e-10 and abs(s["minimum_zero_voltage"]-.9340343238380038)<1e-10 and abs(s["maximum_zero_trafo"]-102.74990888199478)<1e-8, "Independent numerical parity")
        summaries.append(s)
    require(len(witnesses) == 292, "Witness count")
    art = ROOT / "remote-research" / "wp4-zero-command-screen"
    art.mkdir(parents=True, exist_ok=False)
    for name, records in (("summary.csv", summaries), ("witnesses.csv", witnesses)):
        with (art/name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    receipt = dict(status="WP4_ZERO_COMMAND_SCREEN_PASS", source_files=10, archived_ac_records=npoints,
                   annual_parent_rows=35040, night_case_hours=17412, witness_count=292, new_AC=0,new_LP=0,
                   summaries=summaries, output_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(art.glob("*.csv"))})
    (art/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("WP4_ZERO_COMMAND_SCREEN_RECEIPT "+json.dumps(receipt,sort_keys=True),flush=True)

if __name__ == "__main__":
    main()
