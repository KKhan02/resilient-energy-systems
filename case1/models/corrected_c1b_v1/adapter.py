"""ER5.1 signed graph adapter. No legacy balanced solver calls."""
import io,hashlib,subprocess,sys,zipfile,importlib.util
import pandas as pd
import networkx as nx
from kernel import *
ROOT=HERE.parents[2]
PINS=json.loads((HERE/'source_pins.json').read_text())
BASE='case1/studies/architecture_comparison/'
PRE=BASE+'outputs/c1_head_preflight_2026-12-05/C1_HEAD_PREFLIGHT_ORIGINAL.zip'
GEOM=BASE+'c1b_geometry_cost_gate_2026-12-05/c1b_candidate_geometry.csv'
LEDGER=BASE+'c1b_geometry_cost_gate_2026-12-05/c1b2_edge_replacement_ledger.csv'
GIS='case1/studies/epm_gis_pandapower_v1/data/epm_network_relevant_sanitized.geojson'
PROFILE='case1/studies/SEEDExchange_StudyA_LocalPreflight_v4/outputs/run_02/'
V6='case1/studies/SEEDExchange_StudyA_v6_LocalRunner/seed_study_a_v6.py'
HOUSES=['H01','H02','H26','H27','H28','H29','H34','H35']
HYPOTHESES=('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK')
FID={'47053070':67.,'47053086':86.,'47053100':50.,'47053118':29.,'47053143':29.,'47053144':27.}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(path):return subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
def load_sources():
    raw={}
    for x in PINS['files']:
        b=blob(x['path']);require(sha(b)==x['sha256'],'source hash '+x['path']);raw[x['path']]=b
    for x in PINS['component_tables']:
        b=(HERE/'inputs'/x['name']).read_bytes()
        require(sha(b)==x['sha256'],'component bytes '+x['name'])
    spec=importlib.util.spec_from_file_location('er51_frozen_v6',ROOT/V6)
    v=importlib.util.module_from_spec(spec);sys.modules[spec.name]=v;spec.loader.exec_module(v)
    mapping=v.load_house_map(io.BytesIO(raw[PROFILE+'fixed_house_to_profile_map.csv']))
    profiles=v.load_profiles(io.BytesIO(raw[PROFILE+'household_profiles_2025_excel_35.csv']))
    np.testing.assert_allclose(profiles.sum(axis=0),1898.,rtol=0,atol=1e-8)
    require(abs(profiles[[mapping[h] for h in HOUSES]].to_numpy().sum()-15184)<1e-8,'C1b annual demand')
    geom=pd.read_csv(io.BytesIO(raw[GEOM]),keep_default_na=False)
    ledger=pd.read_csv(io.BytesIO(raw[LEDGER]),keep_default_na=False)
    require(len(geom)==7 and len(ledger)==9,'replacement ledger')
    props={str(f['properties']['G3E_FID']):f['properties'] for f in json.loads(raw[GIS])['features'] if f['properties'].get('layer')=='EPM LV'}
    terminals={(x['hypothesis'],x['house']):x for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A1' and x['territory']=='94022'}
    require(len(terminals)==24 and all(int(x['profile_index'])==mapping[x['house']] for x in terminals.values()),'fixed terminal binding')
    with zipfile.ZipFile(io.BytesIO(raw[PRE])) as z:
        require(z.testzip() is None,'graph archive CRC')
        graphs={label:json.loads(z.read('graph_'+label+'.json')) for label in ('PF98_L10','PF95_L16')}
    return graphs,geom,ledger,props,terminals,profiles

def build(source,label,hyp,trunk,with_spur):
    graphs,geom,ledger,props,terminals,profiles=source
    require(hyp in HYPOTHESES and trunk in ('2','1/0') and label in graphs,'scenario')
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    orig=graphs[label];require(orig['root']=='N90943730' and orig['factor']==route,'signed root/factor')
    g=nx.Graph()
    g.add_nodes_from(x['node'] for x in orig['nodes'])
    for x in orig['edges']:
        g.add_edge(x['u'],x['v'],kind=x['kind'],fid=x['fid'],material=x['material'],calibre=x['calibre'],length_m=x['length_m'])
    require(len(g)==23 and g.number_of_edges()==22 and nx.is_tree(g),'original topology')
    require({n[6:] for n in g if n.startswith('HOUSE_')}==set(HOUSES),'original membership')
    for row in ledger[ledger.action=='REMOVE_ASSUMED_SERVICE'].itertuples():
        x=g.edges[row.from_node,row.to_node]
        require(x['kind']=='assumed_service' and str(x['fid'])==str(row.source_fid) and str(x['calibre'])=='4','old service identity')
        require(abs(x['length_m']-float(row.reference_m if route==1 else row.severe_m))<1e-7,'old service length')
        g.remove_edge(row.from_node,row.to_node)
    require(g.number_of_edges()==20,'retained edges')
    retained={(tuple(sorted((u,v))),json.dumps(x,sort_keys=True)) for u,v,x in g.edges(data=True)}
    for row in geom.itertuples():
        if row.edge_id=='U1_SPUR' and not with_spur:continue
        u='N91732714' if row.from_candidate=='SOURCE_END_FID_47053143' else row.from_candidate
        v='HOUSE_'+row.to_candidate if row.to_candidate in ('H01','H02') else row.to_candidate
        length=float(row.tangent_chord_m)
        l=ledger[ledger.edge_id==row.edge_id].iloc[0]
        require(l.from_node==u and l.to_node==v and abs(float(l.reference_m)-length)<1e-8,'geometry/ledger join '+row.edge_id)
        require(not g.has_edge(u,v),'duplicate proposed edge')
        drop=row.edge_id.endswith('_DROP')
        g.add_edge(u,v,kind='proposed_drop' if drop else 'proposed_trunk',fid=row.edge_id,material='AAC',calibre='4' if drop else trunk,length_m=length if drop else length*route)
    require(retained.issubset({(tuple(sorted((u,v))),json.dumps(x,sort_keys=True)) for u,v,x in g.edges(data=True)}),'retained edges changed')
    require(nx.is_tree(g) and len(g)==(28 if with_spur else 27) and all(g.degree('HOUSE_'+h)==1 for h in HOUSES),'replaced topology')
    groups={}
    for u,v,x in g.edges(data=True):
        if x['kind']=='gis_lv':groups.setdefault(str(x['fid']),[]).append(x)
    require(set(groups)==set(FID),'GIS FID membership')
    for fid,parts in groups.items():
        total=float(props[fid]['LONGITUD_CONN']);require(abs(total-FID[fid])<1e-6,'GIS source length')
        old=sum(x['length_m'] for x in parts);require(abs(old-total)<.02 and old>0,'original GIS length')
        for x in parts:x['length_m']*=total/old
        require(abs(sum(x['length_m'] for x in parts)-total)<1e-6,'GIS length conservation')
    edges=[];audit=[];terms={}
    names={orig['root']:'sec'}
    for u,v in nx.bfs_edges(g,orig['root']):
        x=g.edges[u,v];parent=names[u];names[v]=v;length=float(x['length_m'])
        require(length>0,'zero branch')
        kind=x['kind']
        def add(a,b,ids,z,cap,l,role):
            edges.append((a,b,ids,z*l/1000,cap));audit.append(dict(parent=a,child=b,conductors=list(ids),length_m=l,role=role,fid=str(x['fid']),calibre=str(x['calibre']),cap_a=cap))
        if kind=='gis_lv':
            pr=props[str(x['fid'])];ga=str(pr['CALIBRE']);ne=str(pr['CALIBRE_NEUTRO'])
            require(str(pr['MATERIAL'])=='AAC' and str(x['calibre'])==ga and ne in {'4':{'48.69'},'2':{'77.4','77.47'},'1/0':{'123.3'}}[ga],'GIS conductor')
            add(parent,v,(0,1,2),aac(ga),75,length,'retained_GIS_triplex')
        elif kind=='proposed_trunk':
            add(parent,v,(0,1,2),aac(trunk),75,length,'conditional_proposed_triplex')
        elif kind in ('assumed_service','proposed_drop'):
            require(v.startswith('HOUSE_') and str(x['calibre'])=='4','service leaf')
            h=v[6:];term=terminals[hyp,h];leg={'L1':0,'L2':1}[term['leg']];ids=(leg,2)
            stub=min(length,CFG['service_stub_m']);ext=length-stub
            if ext>1e-12:
                mid='EXT_'+h;add(parent,mid,ids,aac('4')[np.ix_(ids,ids)],75,ext,'conditional_AAC4_duplex');parent=mid
            add(parent,v,ids,service(),40,stub,'conditional_Cu8_stub')
            require(abs(ext+stub-length)<1e-6,'service length')
            terms[h]=(v,leg,int(term['profile_index']))
        else:raise ValueError('unknown branch kind '+kind)
    require(set(terms)==set(HOUSES),'all household terminals')
    return dict(edges=edges,terms=terms,pf=pf,route=route,geometry_nodes=len(g),geometry_edges=g.number_of_edges(),edge_audit=audit)
