"""Small invented teaching fixture, not a research scenario."""
from types import SimpleNamespace
import networkx as nx
import numpy as np
import pandas as pd
from case1.core.energy_interface import EnergyModel, authenticate, load_checked

def inputs(repo):
    energy=EnergyModel(repo)
    idx=pd.date_range("2025-01-01",periods=24,freq="h").as_unit("ns")
    demand=pd.Series(np.tile([.9,1.3,1.1,.8],6),index=idx)
    loads=pd.DataFrame({"H02":demand*.4,"H01":demand*.6})
    pv=pd.Series([0.]*6+[.2,.4,.6,.8,.9,.95,.9,.8,.6,.4,.2,.1]+[0.]*6,index=idx,name="pv_pu")
    hardware=energy.fixed_module.Hardware(12,2,2.,5.,5.,.9,.98,"zero",0.,0.)
    return energy,hardware,loads,pv

def network(energy,placement="head"):
    # Same builder as the archived studies, but invented two-house geometry.
    energy.a.repo_modules(energy.repo)
    builder=energy.repo/"case1/studies/epm_gis_pandapower_v1/run_epm_validation.py"
    authenticate(builder,"f7358f23de8d5c499e6c89efd40edccdff2ed2c64463273de8e522f29c66356e")
    m=load_checked("run_epm_validation",builder)
    g=nx.Graph()
    for name,x,y in [("SUPPLY",0.,0.),("HOUSE_H02",40.,10.),("HOUSE_H01",120.,0.)]:
        g.add_node(name,x=x,y=y)
    for i,(u,v,length) in enumerate([("SUPPLY","HOUSE_H02",45.),("HOUSE_H02","HOUSE_H01",85.)]):
        g.add_edge(u,v,length_m=length,kind="proposed_branch",source_fid=str(i),material="AAC",calibre="4")
    terr=SimpleNamespace(graph=g,root="SUPPLY",attachments=[{"house":"H02"},{"house":"H01"}],
                         trafo={"identifier":"TEACHING_FIXTURE","kva":5.})
    net,meta=m.build_net(terr,placement)
    return net,meta,terr
