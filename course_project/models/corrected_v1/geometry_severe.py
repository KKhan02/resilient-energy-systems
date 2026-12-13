"""Static course source/geometry adapter. No annual solver entry point."""
from kernel import *
import sys,hashlib
import pandas as pd
import networkx as nx
COURSE=HERE.parents[1]; SNAP=COURSE/'source_snapshot/v1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_json(p):return json.loads(p.read_bytes())
def source_geometry(include_networks=False):
    route_factor=1.6
    old=load_json(COURSE/'results/cr00_pipeline_3164664688/receipt.json')
    ext=load_json(COURSE/'data/SNAPSHOT_V1_ADDENDUM.json')
    records=old['copies']+ext['added_import_dependencies']
    require(len(records)==41,'source count')
    for x in records:require(sha(SNAP/x['source'])==x['sha256'],'source hash '+x['source'])
    require(sha(COURSE/'results/course_fa3_dependency_2026-12-12/IMPLEMENTATION_CONTRACT.md')==CFG['approval']['contract_sha256'],'approval contract hash')
    vdir=SNAP/'case1/studies/SEEDExchange_StudyA_v6_LocalRunner'
    sys.path.insert(0,str(vdir))
    import seed_study_a_v6 as v
    read,infer,build,Territory=v.repo_modules(SNAP)
    from epm_topology import TO_M
    inp=SNAP/'case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02'
    mapping=v.load_house_map(inp/'fixed_house_to_profile_map.csv')
    profiles=v.load_profiles(inp/'household_profiles_2025_excel_35.csv')
    np.testing.assert_allclose(profiles.sum(axis=0),1898,rtol=0,atol=1e-8)
    hist=load_json(vdir/'outputs/run_01/input_manifest_v6_2.json')
    require(mapping==hist['mapping'],'profile mapping')
    houses,trafos,lv=read()
    raw=load_json(SNAP/'case1/studies/epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson')
    props={str(f['properties']['G3E_FID']):f['properties'] for f in raw['features'] if f['properties'].get('layer')=='EPM LV'}
    term=table('FA2_11_FIXED_TERMINALS.csv')
    labels={(x['hypothesis'],x['assignment'],x['house']):x for x in term}
    require(len(labels)==204,'terminal count/uniqueness')
    for h in mapping:
        if h=='H08':continue
        for hypothesis in ('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK'):
            a,b=[labels[hypothesis,z,h] for z in ('A0','A1')]
            require(a['leg']==b['leg'] and int(a['profile_index'])==mapping[h] and int(b['profile_index'])==mapping[h],'fixed terminals')
    star_dir=SNAP/'case1/studies/SEEDExchange_StudyA_92395_STAR_MST_v1'
    sys.path.insert(0,str(star_dir))
    from run_92395_star_mst import make_territory
    output=[]; networks={}
    for assignment in ('A0','A1'):
        groups=hist['groups'][assignment]
        flat=[h for t in ('94022','106039','113699','85398','92395') for h in groups[t]]
        require(len(flat)==len(set(flat))==34 and 'H08' not in flat,'membership')
        require(abs(profiles[[mapping[h] for h in flat]].to_numpy().sum()-64532)<1e-8,'annual demand')
        allocations=v.resolve_v4_assignments(houses,trafos,lv,infer,assignment)
        for t in ('94022','106039','113699','85398','92395'):
            hh=set(groups[t])
            require({x['house'] for x in allocations if x['transformer']==t}==hh,'legacy group identity')
            for hyp in ('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK'):
                require(all(labels[hyp,assignment,h]['territory']==t for h in hh),'terminal territory')
            if t=='92395' and assignment=='A1':
                require(groups[t]==hist['groups']['A0'][t],'shared group')
                continue
            for geo in (('star','mst') if t=='92395' else ('mapped',)):
                terr=make_territory(houses,trafos,Territory,geo,route_factor) if t=='92395' else build(t,houses,trafos,lv,allocations,route_factor)
                g=terr.graph
                require(nx.is_tree(g),'radial graph')
                require({n[6:] for n in g if n.startswith('HOUSE_')}==hh,'house node mismatch')
                # The old builder floors short subdivisions at .001m. Renormalize
                # only their GIS-source groups to preserve original segment totals.
                lengths={}
                for u,w,d in g.edges(data=True):
                    if d['kind']=='gis_lv':lengths.setdefault(d['source_fid'],[]).append((u,w,d))
                for fid,parts in lengths.items():
                    target=float(props[fid]['LONGITUD_CONN'])
                    initial=sum(d['length_m'] for _,_,d in parts)
                    require(target>0 and initial>0,'GIS length')
                    for _,_,d in parts:d['length_m']*=target/initial
                    require(abs(sum(d['length_m'] for _,_,d in parts)-target)<1e-6,'segment length conservation')
                for hypothesis in ('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK'):
                    edges=[]; names={terr.root:'sec'}
                    for u,w in nx.bfs_edges(g,terr.root):
                        d=g[u][w]; parent=names[u]; child=w; names[w]=w
                        length=float(d['length_m']);require(length>0,'length')
                        if d['kind']=='gis_lv':
                            prop=props[d['source_fid']]
                            mat,ga,ne=str(prop['MATERIAL']),str(prop['CALIBRE']),str(prop['CALIBRE_NEUTRO'])
                            if mat=='AAC':
                                expected={'4':{'48.69'},'2':{'77.4','77.47'},'1/0':{'123.3'}}
                                require(ga in expected and ne in expected[ga],'unknown AAC neutral')
                                z=aac(ga);cap=75
                            elif mat=='ACSR':
                                require(t=='85398' and ga==ne=='2','unknown ACSR');z=acsr();cap=100
                            else:raise ValueError('unknown material '+mat)
                            edges.append((parent,child,(0,1,2),z*length/1000,cap))
                        elif d['kind']=='assumed_service':
                            if w.startswith('HOUSE_'):
                                h=w[6:];leg={'L1':0,'L2':1}[labels[hypothesis,assignment,h]['leg']];ids=(leg,2)
                                stub=min(length,CFG['service_stub_m']);extension=length-stub
                                if extension>1e-12:
                                    mid='EXT_'+h;z=aac('4')[np.ix_(ids,ids)]*extension/1000
                                    edges.append((parent,mid,ids,z,75));parent=mid
                                edges.append((parent,child,ids,service()*stub/1000,40))
                                require(abs(extension+stub-length)<1e-6,'gap split length')
                            elif geo=='mst':
                                edges.append((parent,child,(0,1,2),aac('4')*length/1000,75))
                            else:raise ValueError('unknown proposed branch')
                        else:raise ValueError('unknown edge kind')
                    # Validate graph conductor availability without power-flow execution.
                    nodes={'sec':{0,1,2}}
                    for parent,child,ids,z,cap in edges:
                        require(parent in nodes and child not in nodes and set(ids)<=nodes[parent] and 2 in ids,'conductor path');nodes[child]=set(ids)
                    for h in hh:
                        leg={'L1':0,'L2':1}[labels[hypothesis,assignment,h]['leg']]
                        require(nodes['HOUSE_'+h]=={leg,2},'house leg path')
                    if include_networks:
                        key=(assignment if t!='92395' else 'SHARED',t,geo,hypothesis)
                        networks[key]=dict(kva=3 if t=='113699' else 5,edges=edges,house_terminals={h:('HOUSE_'+h,{'L1':0,'L2':1}[labels[hypothesis,assignment,h]['leg']],mapping[h]) for h in sorted(hh)})
                    output.append(dict(assignment=assignment if t!='92395' else 'SHARED',territory=t,geometry=geo,hypothesis=hypothesis,houses=len(hh),edges=len(edges)))
    require(len(output)==30,'10 geometries times 3 terminal scenarios')
    report=dict(source_hashes=len(records),profiles=35,hours=8760,active_houses=34,geometry_cases=output)
    return (report,networks,profiles) if include_networks else report
