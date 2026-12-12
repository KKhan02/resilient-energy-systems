"""Source-qualified resource V2 consumer. Readback only, no annual device or grid run."""
import gzip,hashlib,io
import pandas as pd
import numpy as np
from kernel import HERE,require
from geometry import SNAP
PIN='665ae994d631fd10a02332bfced20f79b588b36b6717c3911dd8a82285d31550'
SUMMARY='67fdbcd09b3ccae2252bac2bd6a66c103f043e4abaf5284aa1f81fecdf34f941'
def sha(b):return hashlib.sha256(b).hexdigest()
def load_resource():
    import json
    base=HERE/'resource_v2'
    z=(base/'hourly.csv.gz').read_bytes();s=(base/'summary.json').read_bytes()
    require(sha(z)==PIN,'compressed resource hash '+sha(z))
    require(sha(s)==SUMMARY,'summary resource hash '+sha(s))
    meta=json.loads(s);raw=gzip.decompress(z)
    require(sha(raw)==meta['hourly_sha256'],'resource csv hash')
    weather=(SNAP/'case1/data/NASA_POWER_SanRafael_hourly_2025.csv').read_bytes()
    require(sha(weather)==meta['raw_weather_sha256'],'weather hash')
    w=pd.read_csv(io.BytesIO(weather),parse_dates=['timestamp_lst']).set_index('timestamp_lst')
    header=pd.read_csv(io.BytesIO(raw),nrows=0).columns.tolist()
    require(header[0]=='timestamp_lst','unexpected FA2.6 header '+str(header))
    a=pd.read_csv(io.BytesIO(raw),parse_dates=['timestamp_lst']).set_index('timestamp_lst')
    expected=pd.date_range('2025-01-01',periods=8760,freq='h')
    require(a.index.equals(expected) and w.index.equals(expected),'resource clocks')
    poa=a.corrected_poa_global_wm2.to_numpy();ghi=w.ALLSKY_SFC_SW_DWN.to_numpy();t=w.T2M.to_numpy()+25/800*poa
    require(np.isfinite(poa).all() and np.isfinite(t).all() and np.isfinite(ghi).all() and min(poa)>=0 and min(ghi)>=0,'resource finite/nonnegative')
    ratio=poa.sum()/ghi.sum()
    require(.98<=ratio<=1.05,'consumer POA/GHI invariant')
    require(abs(meta['corrected']['closure']-1)<=.02 and meta['corrected']['daylight_max_relative_error']<=.02,'source closure receipt')
    # Reconstruct the historical scalar comparator, not device availability.
    dc=5.22*poa/1000*.8*np.maximum(0,1-.003*(t-25));ac=np.minimum(5,.95*dc)
    np.testing.assert_allclose(dc,a.corrected_nasa_pv_dc_kw,rtol=0,atol=1e-8)
    np.testing.assert_allclose(ac,a.corrected_nasa_pv_ac_kw,rtol=0,atol=1e-8)
    require(abs(ac.sum()-meta['corrected']['ac_kwh'])<1e-6,'resource annual yield')
    return pd.DataFrame({'poa_w_m2':poa,'cell_c':t},index=expected),dict(hours=len(a),poa_ghi=float(ratio),scalar_comparator_ac_kwh=float(ac.sum()),source_closure=meta['corrected']['closure'],closure_evidence='FA2.6 source reproduction receipt; not recomputed from DNI/DHI here',min_air_c=float(w.T2M.min()),sha256=PIN)
