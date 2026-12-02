"""Data and model access for the three energy-system lessons."""
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np
import pandas as pd
import networkx as nx
from case1.core.energy_interface import EnergyModel, authenticate, load_checked

HOUSES = ["H11","H13","H16","H17","H18"]
DATE = "2025-01-01"

def load_inputs(repo, date=DATE):
    repo=Path(repo)
    base=repo/"case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02"
    raw=pd.read_csv(base/"household_profiles_2025_excel_35.csv",parse_dates=["timestamp"]).set_index("timestamp")
    mapping=pd.read_csv(base/"fixed_house_to_profile_map.csv").set_index("house")
    pv=pd.read_csv(repo/"case1/studies/SEEDExchange_StudyB_Integration_v1/inputs/pv_availability_2025.csv",parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
    loads=raw[[mapping.at[h,"profile_column"] for h in HOUSES]].copy()
    loads.columns=HOUSES
    loads.index=loads.index.as_unit("ns")
    solar=pv.pv_dc_kw_per_kwp.copy()
    solar.index=solar.index.as_unit("ns")
    assert loads.index.equals(solar.index) and len(loads)==8760
    day=pd.date_range(date,periods=24,freq="h")
    return loads,solar,loads.loc[day],solar.loc[day]

def models(repo):
    energy=EnergyModel(repo)
    # Historical five-house equipment EC-04195b604ee7b7cda658.
    hw=energy.fixed_module.Hardware(17,3,5.386094,5.,5.,.9,.98,"zero",1413.2543550788755,1991.7829842742544)
    return energy,hw

def dispatch(energy,hw,loads,solar,corridors=None):
    return energy.fixed(hw,loads.sum(axis=1),solar,corridors=corridors,fixture=True)

def feeder(energy, routing="mst", route_factor=1., rating=5., placement="head"):
    # A proposed centroid supply with the actual project household coordinates.
    # This is not a reconstruction of B43_Q0_06's selected supply point.
    repo=energy.repo
    geo=pd.read_csv(repo/"case1/studies/community_georef/field_review_2026_10_27/houses_field_review.csv").set_index("house_id").loc[HOUSES]
    lat,lon=geo.latitude.mean(),geo.longitude.mean()
    root=dict(lat=lat,lon=lon,transformer_number="CENTROID",kva=rating)
    houses={h:dict(lat=float(geo.at[h,"latitude"]),lon=float(geo.at[h,"longitude"])) for h in HOUSES}
    topology=load_checked("topology",repo/"case1/studies/geographic_pandapower_v1/topology.py")
    t=topology.territory(root,houses,routing,route_factor)
    graph=nx.Graph()
    graph.add_node("SUPPLY",x=0.,y=0.)
    for h,v in houses.items():
        x,y=topology.enu_m(v["lat"],v["lon"],lat,lon)
        graph.add_node("HOUSE_"+h,x=x,y=y)
    for h,parent in t.parent.items():
        graph.add_edge("SUPPLY" if parent=="TRAFO" else "HOUSE_"+parent,"HOUSE_"+h,
                       length_m=t.lengths_m[h],kind="proposed_branch",source_fid=h,material="AAC",calibre="4")
    terr=SimpleNamespace(graph=graph,root="SUPPLY",attachments=[{"house":h} for h in HOUSES],trafo={"identifier":"CENTROID","kva":rating})
    energy.a.repo_modules(repo)
    builder=repo/"case1/studies/epm_gis_pandapower_v1/run_epm_validation.py"
    authenticate(builder,"f7358f23de8d5c499e6c89efd40edccdff2ed2c64463273de8e522f29c66356e")
    m=load_checked("run_epm_validation",builder)
    net,meta=m.build_net(terr,placement)
    return net,meta,terr

def physical_soc(hourly,modules):
    return (hourly.battery_soc_usable_kwh+modules*(5.12-4.325))/(modules*5.12)
