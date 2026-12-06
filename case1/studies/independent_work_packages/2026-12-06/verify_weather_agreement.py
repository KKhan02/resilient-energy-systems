"""Reproduce the cross-source historical weather screen from a pinned CSV."""
import argparse
import csv
import hashlib
import math
from datetime import datetime, timedelta
from pathlib import Path

SHA = "254d5b925e1b58823d363fa921ef484ea071fe599aaa7ca8869ec4f18f2387a8"
COLS = ("PVGIS_U1_PV_kW/kWp", "NASA_PV_calc_kW/kWp", "NSRDB_PV_calc_kW/kWp")
DATE_COL = "time_local_start (UTC-5)"

def run(source, expected):
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SHA, "source SHA mismatch"
    days = {}
    with source.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            t = datetime.fromisoformat(row[DATE_COL])
            if not 2014 <= t.year <= 2022:
                continue
            assert t.minute == 0 and t.second == 0
            d = days.setdefault(t.date(), {})
            assert t.hour not in d, "duplicate hour"
            vals = tuple(float(row[k]) for k in COLS)
            assert all(math.isfinite(x) and x >= 0 for x in vals)
            d[t.hour] = vals
    dates = sorted(days)
    assert len(dates) == 3287
    assert all(set(days[d]) == set(range(24)) for d in dates)
    assert all(b-a == timedelta(days=1) for a,b in zip(dates, dates[1:]))
    daily = [tuple(sum(days[d][h][k] for h in range(24)) for k in range(3)) for d in dates]
    with expected.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [int(r["window_days"]) for r in rows] == [1,3,7,14]
    for r in rows:
        n = int(r["window_days"])
        w = [tuple(sum(daily[j][k]/n for j in range(i,i+n)) for k in range(3)) for i in range(len(daily)-n+1)]
        assert len(w) == int(r["windows"])
        orders = [sorted(v[k] for v in w) for k in range(3)]
        p = [a[math.floor(.05*(len(a)-1))] for a in orders]
        m = [a[math.floor(.5*(len(a)-1))] for a in orders]
        counts = [0]*4
        for v in w:
            counts[sum(x <= y+1e-10 for x,y in zip(v,p))] += 1
        assert counts == [int(r[k]) for k in ("none_low","one_low","two_low","three_low")]
        scores = [max(x/y for x,y in zip(v,m)) for v in w]
        i = min(range(len(w)),key=scores.__getitem__)
        assert dates[i].isoformat() == r["common_start"]
        assert dates[i+n-1].isoformat() == r["common_end"]
        for k, label in enumerate(("pvgis","nasa","nsrdb")):
            for field,value in (("p05",p[k]),("median",m[k]),("common",w[i][k])):
                assert math.isclose(value,float(r[label+"_"+field]),rel_tol=0,abs_tol=1e-10)
        assert math.isclose(scores[i],float(r["max_median_normalized"]),rel_tol=0,abs_tol=1e-10)
    print("WEATHER_AGREEMENT_PASS 4 durations, 78888 hours, zero AC/LP")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("--expected",type=Path,default=Path(__file__).with_name("weather_agreement.csv"))
    args=parser.parse_args()
    run(args.source,args.expected)
