"""Reproduce the two San Rafael PV resource methods without running grid or dispatch models."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib


def resource(weather, midpoint, erbs):
    time = weather.index.tz_localize("Etc/GMT+5") + pd.Timedelta(minutes=midpoint)
    sun = pvlib.solarposition.get_solarposition(time, 6.2523, -75.0143, altitude=1291.33)
    ghi = weather.ALLSKY_SFC_SW_DWN.to_numpy()
    zenith = sun.zenith.to_numpy()
    cos_z = np.maximum(0, np.cos(np.deg2rad(zenith)))
    dni = weather.ALLSKY_SFC_SW_DNI.to_numpy()
    dhi = weather.ALLSKY_SFC_SW_DIFF.to_numpy()
    if erbs:
        components = pvlib.irradiance.erbs(ghi, zenith, time)
        dni = np.maximum(components.dni.to_numpy(), 0)
        dhi = np.maximum(components.dhi.to_numpy(), 0)
    closure = dni * cos_z + dhi
    mask = (ghi > 20) & (zenith < 87)
    poa = pvlib.irradiance.get_total_irradiance(
        5, 180, sun.apparent_zenith.to_numpy(), sun.azimuth.to_numpy(),
        dni, ghi, dhi, albedo=0.20, model="isotropic"
    )
    plane = np.maximum(0, poa["poa_global"])
    cell = weather.T2M.to_numpy() + 25 / 800 * plane
    dc = 5.22 * plane / 1000 * 0.8 * np.maximum(0, 1 - 0.003 * (cell - 25))
    ac_raw = dc * 0.95
    df = pd.DataFrame(dict(poa_global_wm2=plane, cell_temperature_c=cell,
                           nasa_pv_dc_kw=dc, nasa_pv_ac_kw_unclipped=ac_raw,
                           nasa_pv_ac_kw=np.minimum(5, ac_raw), inverter_clipped=ac_raw > 5),
                      index=weather.index)
    diagnostics = dict(closure=closure.sum()/ghi.sum(), poa_ghi=plane.sum()/ghi.sum(),
                       daylight_max_relative_error=max(abs(closure[mask]-ghi[mask])/ghi[mask]),
                       dc_kwh=dc.sum(), ac_kwh=df.nasa_pv_ac_kw.sum(), peak_dc_kw=dc.max(),
                       peak_ac_kw=df.nasa_pv_ac_kw.max(), clipped_hours=int((ac_raw > 5).sum()))
    return df, diagnostics


def load_table(path, clock_column):
    frame = pd.read_csv(path, parse_dates=[clock_column], float_precision="round_trip")
    frame = frame.set_index(clock_column)
    expected = pd.date_range("2025-01-01", periods=8760, freq="h")
    if not frame.index.equals(expected):
        raise ValueError(f"Unexpected chronology in {path}")
    return frame


def audit(weather_path, archive_path, output):
    if pvlib.__version__ != "0.15.0":
        raise ValueError("This reproduction uses pvlib 0.15.0")
    weather = load_table(weather_path, "timestamp_lst")
    frozen = load_table(archive_path, "timestamp")
    cols = list(weather.columns)
    if not np.isfinite(weather[cols]).all().all() or not np.array_equal(weather[cols], frozen[cols]):
        raise ValueError("Weather fields differ from archive or include missing values")
    legacy, old = resource(weather, 0, False)
    corrected, new = resource(weather, 30, True)
    _, raw_midpoint = resource(weather, 30, False)
    errors = (legacy.drop(columns="inverter_clipped") - frozen[legacy.columns[:-1]]).abs()
    np.testing.assert_allclose(errors.to_numpy(), 0, rtol=0, atol=1e-8)
    np.testing.assert_array_equal(legacy.inverter_clipped, frozen.inverter_clipped)
    np.testing.assert_allclose([new["dc_kwh"], new["ac_kwh"], new["peak_ac_kw"]],
                               [7054.003295, 6701.303130, 3.657578], rtol=0, atol=5.1e-7)
    if not (0.98 <= new["poa_ghi"] <= 1.05 and new["daylight_max_relative_error"] <= 0.02):
        raise ValueError("Corrected resource failed the notebook diagnostics")
    data = pd.DataFrame(index=weather.index)
    for label, frame in [("frozen", frozen), ("corrected", corrected)]:
        for column in ["poa_global_wm2", "nasa_pv_dc_kw", "nasa_pv_ac_kw"]:
            data[f"{label}_{column}"] = frame[column]
    delta = corrected.nasa_pv_ac_kw - frozen.nasa_pv_ac_kw
    data["delta_ac_kw"] = delta
    monthly = data.groupby(data.index.month)[["frozen_nasa_pv_ac_kw", "corrected_nasa_pv_ac_kw",
                                               "delta_ac_kw"]].sum()
    monthly.columns = ["frozen_ac_kwh", "corrected_ac_kwh", "delta_ac_kwh"]
    monthly.index.name = "month"
    result = dict(pvlib=pvlib.__version__, numpy=np.__version__, pandas=pd.__version__,
                  raw_weather_sha256=hashlib.sha256(weather_path.read_bytes()).hexdigest(),
                  frozen_csv_sha256=hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                  hours=len(data), frozen=old, corrected=new, raw_midpoint_closure=raw_midpoint["closure"],
                  archive_max_abs_error=errors.max().to_dict(), max_gain_kw=delta.max(),
                  max_loss_kw=delta.min(), max_gain_time=str(delta.idxmax()), max_loss_time=str(delta.idxmin()),
                  increased_hours=int((delta > 1e-8).sum()), decreased_hours=int((delta < -1e-8).sum()),
                  unchanged_hours=int((delta.abs() <= 1e-8).sum()))
    output.mkdir(exist_ok=False, parents=True)
    for name, table in [("hourly", data), ("monthly", monthly)]:
        dest = output / f"{name}.csv"
        table.to_csv(dest, float_format="%.12g", lineterminator="\n")
        result[name + "_sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
    (output / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("weather", "frozen", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    audit(args.weather, args.frozen, args.output)
