"""ER5.4a: corrected C1a and matched existing A1 94022 head witness qualification.
Use signed original graph, full-household terminals, conditional explicit-neutral components.
No annual replay, new phase assignment, field route, or actual conductor selection.
"""
import json,os,traceback
import numpy as np
import pandas as pd
from adapter import *
from er52_grid import LABELS,spec,loads,load_matrix
from er53e_tap_mitigation import annual_energy
from er53b_source_tap import metrics
from er53d_annual import indices
from qualify import compare
from case1.workflows import runner_signed_publication_v1 as pub
GEO_PATH='case1/studies/architecture_comparison/C1_SITE_A_CONNECTION_GEOMETRY_READBACK_2026-12-03.md'
GEO_HASH='08ec9fff458abacf6fe17c15fa0d8156d6343ea87560f0fb0e5e50d9c633a449'
SPUR_M=191.851312
ENDPOINT='N91732752'
TRUNKS=('4','2','1/0')
def build_a(source,label,hyp,trunk=None):
    graphs,geom,ledger,props,terminals,profiles=source
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    orig=graphs[label];require(orig['root']=='N90943730' and orig['factor']==route,'signed root/factor')
    g=nx.Graph();g.add_nodes_from(x['node'] for x in orig['nodes'])
    for x in orig['edges']:g.add_edge(x['u'],x['v'],kind=x['kind'],fid=x['fid'],material=x['material'],calibre=x['calibre'],length_m=x['length_m'])
    require(len(g)==23 and g.number_of_edges()==22 and nx.is_tree(g),'original topology')
    require({n[6:] for n in g if n.startswith('HOUSE_')}==set(HOUSES),'original membership')
    require(ENDPOINT in g and any(str(x['fid'])=='47053144' for _,_,x in g.edges(ENDPOINT,data=True)),'signed Site A endpoint')
    if trunk is not None:g.add_edge(ENDPOINT,'U1',kind='site_spur',fid='C1A_SITE_SPUR',material='AAC',calibre=trunk,length_m=SPUR_M*route)
    require(nx.is_tree(g) and len(g)==(24 if trunk else 23) and all(g.degree('HOUSE_'+h)==1 for h in HOUSES),'site topology')
    groups={}
    for u,v,x in g.edges(data=True):
        if x['kind']=='gis_lv':groups.setdefault(str(x['fid']),[]).append(x)
    require(set(groups)==set(FID),'GIS FID membership')
    for fid,parts in groups.items():
        total=float(props[fid]['LONGITUD_CONN']);require(abs(total-FID[fid])<1e-6,'GIS source length')
        old=sum(x['length_m'] for x in parts);require(abs(old-total)<.02 and old>0,'original GIS length')
        for x in parts:x['length_m']*=total/old
        require(abs(sum(x['length_m'] for x in parts)-total)<1e-6,'GIS length conservation')
    edges=[];audit=[];terms={};names={orig['root']:'sec'}
    for u,v in nx.bfs_edges(g,orig['root']):
        x=g.edges[u,v];parent=names[u];names[v]=v;length=float(x['length_m']);require(length>0,'zero branch')
        def add(a,b,ids,z,cap,l,role):
            edges.append((a,b,ids,z*l/1000,cap));audit.append(dict(parent=a,child=b,conductors=list(ids),length_m=l,role=role,fid=str(x['fid']),calibre=str(x['calibre']),cap_a=cap))
        if x['kind']=='gis_lv':
            pr=props[str(x['fid'])];ga=str(pr['CALIBRE']);ne=str(pr['CALIBRE_NEUTRO'])
            require(str(pr['MATERIAL'])=='AAC' and str(x['calibre'])==ga and ne in {'4':{'48.69'},'2':{'77.4','77.47'},'1/0':{'123.3'}}[ga],'GIS conductor')
            add(parent,v,(0,1,2),aac(ga),75,length,'retained_GIS_triplex')
        elif x['kind']=='site_spur':
            require(v=='U1' and parent==ENDPOINT,'site attachment')
            add(parent,v,(0,1,2),aac(trunk),75,length,'conditional_C1A_triplex')
        elif x['kind']=='assumed_service':
            require(v.startswith('HOUSE_') and str(x['calibre'])=='4','service leaf')
            h=v[6:];term=terminals[hyp,h];leg={'L1':0,'L2':1}[term['leg']];ids=(leg,2)
            stub=min(length,CFG['service_stub_m']);ext=length-stub
            if ext>1e-12:
                mid='EXT_'+h;add(parent,mid,ids,aac('4')[np.ix_(ids,ids)],75,ext,'conditional_AAC4_duplex');parent=mid
            add(parent,v,ids,service(),40,stub,'conditional_Cu8_stub')
            require(abs(ext+stub-length)<1e-6,'service length');terms[h]=(v,leg,int(term['profile_index']))
        else:raise ValueError('unknown branch kind '+x['kind'])
    require(set(terms)==set(HOUSES),'all household terminals')
    return dict(edges=edges,terms=terms,pf=pf,route=route,geometry_nodes=len(g),geometry_edges=g.number_of_edges(),edge_audit=audit)
def main():
    pipeline=pub.gate();require(sha(blob(GEO_PATH))==GEO_HASH,'geometry source pin')
    source=load_sources();energy=annual_energy();e=energy[energy.reserve==.2];rows=[];geoms=[]
    def record(label,hyp,trunk,kind,m,t,spu,tap,p,o,err,clock):
        vp,ip=spec(m);pu=np.array([abs(o['v'][n][a]-o['v'][n][b])/vbase for n,a,b,_,vbase in vp])
        hv=[abs(o['v'][v][leg]-o['v'][v][2])/120 for v,leg,_ in m['terms'].values()]
        ul=float(abs(o['v']['U1'][0]-o['v']['U1'][1])) if trunk else None
        row=dict(label=label,hypothesis=hyp,trunk=trunk or 'NONE',fixture=kind,timestamp=clock[t],source_pu=spu,tap=tap,injection_kw=p,min_house_pu=min(hv),max_house_pu=max(hv),min_all_lv_pu=float(pu.min()),max_all_lv_pu=float(pu.max()),u1_ll_v=ul,primary_kw=float(o['primary_va'].real/1000),max_half_a=float(max(o['half_a'])),loss_w=float(o['coil_w']+o['line_w']+o['excitation_w']),native_flags=json.dumps(o['violations']),**err)
        rows.append(row);print('ER54A_WITNESS '+json.dumps(row,allow_nan=False),flush=True)
    for label in LABELS:
        for hyp in HYPOTHESES:
            base=build_a(source,label,hyp);kw,clock=load_matrix(source,base);gross=kw.sum(axis=1)
            np.testing.assert_array_equal(e.timestamp,clock);np.testing.assert_allclose(e.demand_kw,gross,rtol=0,atol=1e-8)
            peak=int(gross.argmax());pv=e.pv_available_dc_kw.to_numpy();cmd=e.inverter_p_kw.to_numpy();light=int(np.argmax(pv/np.maximum(gross,1e-9)))
            require(cmd[peak]>=0 and cmd[light]>0,'actual signed commands')
            old,err=compare(5,base['edges'],loads(base,kw[peak]),1.,0)
            record(label,hyp,None,'A1_EXISTING_PEAK',base,peak,1.,0,0.,old,err,clock)
            geoms.append(dict(label=label,hypothesis=hyp,trunk='NONE',geometry_nodes=base['geometry_nodes'],geometry_edges=base['geometry_edges'],edge_audit=base['edge_audit']))
            for trunk in TRUNKS:
                m=build_a(source,label,hyp,trunk);require(m['terms']==base['terms'],'same household binding')
                require(m['edge_audit'][:-1]==base['edge_audit'] or {x['child']:x for x in m['edge_audit'] if x['child']!='U1'}=={x['child']:x for x in base['edge_audit']},'retained branch identity')
                geoms.append(dict(label=label,hypothesis=hyp,trunk=trunk,geometry_nodes=m['geometry_nodes'],geometry_edges=m['geometry_edges'],edge_audit=m['edge_audit']))
                idle,err=compare(5,m['edges'],loads(m,kw[peak]),1.,0)
                for n,v in old['v'].items():np.testing.assert_allclose(idle['v'][n],v,rtol=0,atol=1e-8)
                require(abs(idle['primary_va']-old['primary_va'])<1e-8 and abs(idle['branch']['U1']).max()<1e-8,'idle spur equivalence')
                record(label,hyp,trunk,'C1A_IDLE_PEAK',m,peak,1.,0,0.,idle,err,clock)
                for kind,t,spu,tap in [('C1A_LOW_SOURCE_PEAK',peak,.97,-1),('C1A_HIGH_SOURCE_PV_RATIO',light,1.03,0)]:
                    p=float(cmd[t]);ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*p,0))]
                    o,err=compare(5,m['edges'],ls,spu,tap);require(abs(o['branch']['U1'][2])<1e-8,'direct neutral current')
                    record(label,hyp,trunk,kind,m,t,spu,tap,p,o,err,clock)
    require(len(rows)==60 and len(geoms)==24,'witness/geometry coverage')
    files={'witnesses.csv':pd.DataFrame(rows).to_csv(index=False,lineterminator='\n').encode(),'geometry.json':pub.canonical(geoms)}
    rec=dict(stage='ER54A_C1A_A1_WITNESSES',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),geometry_source_sha256=GEO_HASH,base_geometries=6,site_geometries=18,witnesses=len(rows),new_AC=len(rows),new_LP=0,new_annual_AC=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec);out=ROOT/'remote-research'/'er54a';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er54a-c1a-witness',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er54a-c1a-witness',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=len(rows),files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER54A_RECEIPT '+json.dumps(rec),flush=True);pub.publish_exact('er54a-c1a-witness',prefix,result,pipeline)
if __name__=='__main__':main()
