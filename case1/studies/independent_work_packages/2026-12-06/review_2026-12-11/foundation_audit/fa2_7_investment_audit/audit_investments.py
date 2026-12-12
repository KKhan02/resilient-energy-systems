"""Read the pinned historical investment files and test energy bounds without a solver."""
import argparse
import ast
import gzip
import hashlib
import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd


OPT = "OPTIMAL_ENERGY_SCREEN_ONLY_NO_AC_FEEDER"
INFEASIBLE = "INFEASIBLE_MODEL"
SOURCE = "b03e9274d40fcc486eddc54a2cada013c1493bd5562216f27e984f4d5d5d1e08"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_population(folder):
    table = pd.read_csv(folder / "complete_study_results.csv", float_precision="round_trip")
    records = [json.loads(line) for line in (folder / "checkpoint.jsonl").read_text().splitlines()]
    check = pd.DataFrame(records)
    check["profiles"] = check.profiles.map(str)
    pd.testing.assert_frame_equal(table, check[table.columns], check_dtype=False, check_exact=False,
                                  rtol=1e-13, atol=1e-12)
    plan = json.loads((folder / "run_plan.json").read_text())
    require(len(table) == table.task_key.nunique() == plan["total_distinct_solver_tasks"] == 6840,
            "Incomplete or repeated task keys")
    families = {f"{i}_homes": list(range(1, i + 1)) for i in range(5, 16) if i != 8}
    families.update({"8_homes_H01": list(range(1, 9)), "8_homes_H02": [1,2,3,4,5,6,7,9]})
    for case, ids in families.items():
        subset = table[table.case == case]
        require(len(subset) == 570 and set(subset.profiles) == {str(ids)}, case)
    expected = []
    for case, kva in product(families, plan["transformer_ratings"]):
        def add(kind, panels=None, target=None, budget=None, cap=82, modules=None):
            expected.append(json.dumps([case, float(kva), kind, panels, target, budget, cap, modules],
                                       separators=(",", ":")))
        for panels in range(83):
            add("fixed_PV_economic", panels=panels)
        for modules in range(17):
            add("fixed_BESS_economic", modules=modules, cap=73)
        for cap in [73, 82]:
            for target in [.70, .80, .90, .95]:
                add("epsilon_SS_min_cost", target=target, cap=cap)
            for budget in [12000., 20000., 30000.]:
                add("budget_max_SS", budget=budget, cap=cap)
    require(set(expected) == set(table.task_key), "Task grid mismatch")
    ok = table.status.eq(OPT)
    require(set(table.status) == {OPT, INFEASIBLE} and ok.sum() == 6820, "Status mismatch")
    require(table.loc[ok, "source_sha256"].eq(SOURCE).all() and
            table.loc[ok, "annual_hours"].eq(8760).all() and
            table.loc[~ok, "source_sha256"].isna().all(), "Source signature mismatch")
    classified = pd.concat([pd.read_csv(p) for p in sorted(folder.glob("*_fixedPV_classified.csv"))])
    fixed = table[table.task == "fixed_PV_economic"].set_index("task_key").sort_index()
    classified = classified.set_index("task_key").sort_index()
    require(len(fixed) == 4980 and classified.index.equals(fixed.index), "Classified task membership")
    for col in ["status", "source_sha256"]:
        pd.testing.assert_series_equal(classified[col], fixed[col])
    for col in ["annual_total_usd", "self_sufficiency_of_demand_pct"]:
        np.testing.assert_allclose(classified[col], fixed[col], rtol=1e-12, atol=1e-12, equal_nan=True)
    env = pd.read_csv(folder / "conditional_hosting_envelope.csv")
    require(len(env) == 25 and set(zip(env.kva, env.ss_threshold_pct)) ==
            set(product(plan["transformer_ratings"], [0,70,80,90,95])), "Envelope keys")
    for row in env.itertuples():
        sub = table[ok & table.kva.eq(row.kva) &
                    table.self_sufficiency_of_demand_pct.ge(row.ss_threshold_pct - 1e-6)]
        require(sub.houses.max() == row.max_conditional_house_count, "Envelope maximum")
    return table


def witness(row, frozen, resource):
    ids = ast.literal_eval(row.profiles)
    d = frozen[[f"house_{i}_kw" for i in ids]].sum(axis=1).to_numpy()
    q = d * np.sqrt(.98 ** -2 - 1)
    limit = .9 * row.kva
    require(max(q) < limit, "Reactive-only limit requires distinct proof")
    gap = np.maximum(0, d - np.sqrt(limit**2 - q**2))
    names = frozen.timestamp.to_numpy()
    if row.panels == 0:
        # Without PV, no DC charging source exists. Cyclic SOC precludes net battery supply.
        return ["zero PV, cyclic annual balance", names[0], names[-1], gap.sum(), 0.]
    module_ceiling = 16 if pd.isna(row.battery_modules) else int(row.battery_modules)
    capacity = module_ceiling * (17.3 / 4) * np.sqrt(.95) * .95
    if row.task == "fixed_BESS_economic":
        # Pick an interval with zero resource, regardless of the optimizer's PV capacity.
        off = resource == 0
        starts = np.flatnonzero(off & ~np.r_[False, off[:-1]])
        ends = np.flatnonzero(off & ~np.r_[off[1:], False])
        intervals = [(gap[a:b+1].sum(), a, b) for a, b in zip(starts, ends)]
        need, i, j = max(intervals)
        method = "PV-free interval, fixed battery"
    else:
        # All available PV is credited at inverter efficiency. Storage losses on new PV
        # and curtailment can only reduce delivery, so this is a generous upper bound.
        net = gap - resource * (row.panels * .435 / 5.22) * .95
        c = np.r_[0, np.cumsum(net)]
        stop = int(np.argmax(c - np.minimum.accumulate(c)))
        i = int(np.argmin(c[:stop+1]))
        j = stop - 1
        need = c[stop] - c[i]
        method = "interval net of all available PV, maximum battery"
    require(need > capacity + 1e-7, "No infeasibility witness for " + row.task_key)
    return [method, names[i], names[j], need, capacity]


def audit(folder, frozen_path, profile_path, out):
    table = verify_population(folder)
    frozen = pd.read_csv(frozen_path, float_precision="round_trip")
    profile = pd.read_csv(profile_path, float_precision="round_trip")
    expected = pd.date_range("2025-01-01", periods=8760, freq="h")
    require(pd.DatetimeIndex(pd.to_datetime(frozen.timestamp)).equals(expected)
            and profile.timestamp_lst.equals(frozen.timestamp), "PV chronology")
    raw = frozen_path.read_bytes()
    require(hashlib.sha256(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
            == SOURCE, "Frozen source mismatch")
    encoded = profile_path.read_bytes()
    if encoded.startswith(b"\x1f\x8b"):
        encoded = gzip.decompress(encoded)
    require(hashlib.sha256(encoded).hexdigest() ==
            "98410b8783484ca5ae45bfb1d1183a467654f4e29f030e3b85690f898ac7094a", "Comparison file mismatch")
    positive = table.status.eq(OPT) & ~table.panels.eq(0)
    require(table.loc[positive, "pv_kwp"].gt(0).all(), "Expected positive installed PV")
    bounds = []
    for row in table[table.status == INFEASIBLE].itertuples():
        for label in ["frozen", "corrected"]:
            values = witness(row, frozen, profile[label + "_nasa_pv_dc_kw"].to_numpy())
            require(values[-2] > values[-1] + 1e-7, "Nonpositive deficit")
            bounds.append([row.task_key, label, *values, values[-2] - values[-1]])
    ledger = table[["case", "kva", "task", "task_key", "status"]].copy()
    ledger["source_evidence"] = np.where(table.status == OPT, "row SHA-256", "shared loader; row omits hash")
    ledger["pv_disposition"] = np.select(
        [table.status == INFEASIBLE, table.panels == 0],
        ["infeasibility proved for both profiles under archived assumptions", "zero-PV control"],
        default="positive-PV optimum exposed; re-evaluate before reuse")
    out.mkdir(parents=True, exist_ok=False)
    ledger.to_csv(out / "tasks.csv", index=False, lineterminator="\n")
    pd.DataFrame(bounds, columns=["task_key","profile","test","start_inclusive","end_inclusive",
                                  "required_ac_kwh","opening_battery_ac_ceiling_kwh",
                                  "shortfall_kwh"]).to_csv(out / "infeasible_witnesses.csv", index=False,
                                                           float_format="%.12g", lineterminator="\n")
    ledger.groupby(["task","status","pv_disposition"]).size().rename("count").to_csv(out / "counts.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["full_study", "frozen_csv", "fa26_hourly_csv_or_gz", "output"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    audit(args.full_study, args.frozen_csv, args.fa26_hourly_csv_or_gz, args.output)
