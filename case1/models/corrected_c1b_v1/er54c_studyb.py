"""ER5.4c Study B corrected load-only entry. Exact original B1 geometry replay;
frozen A0 per-house terminal hypotheses carried into proposed groups, not reassignment.
No DER equipment adoption, new service lengths, or actual field network assertions.
"""
import io,json,os,sys,subprocess
import networkx as nx
import pandas as pd
import numpy as np
from adapter import ROOT,blob,sha,load_sources,aac,CFG,table
from kernel import transformer
from qualify import compare
from er52_grid import spec
from case1.workflows import runner_signed_publication_v1 as pub
B='case1/studies/SEEDExchange_StudyB_Integration_v1/'
SOURCES={B+'B1_RUN_3124217129_RECEIPT.json':'c872edb9e661e6184cf736e32521a027f7dc5bac55f7933103919bfd224ccd12',B+'outputs/b48_preflight_2026-12-02/B48_PREFLIGHT_RECEIPT.json':'48387683587c6b93b7e74ea2a0d9e7a35ad4a972ef295a98d012d531f5d78295',B+'build_independent_b1.py':'c16679da708112d41f982c86073f273458d999f48b2b9a89b2379dbca18d16cb','case1/studies/geographic_pandapower_v1/topology.py':'855a8a4f8965cda93f5834431009af7d4053d344294aa886471637058e37115c'}
HYP=('ID_ALTERNATE','DISTANCE_ALTERNATE','DISTANCE_BLOCK')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    pipeline=pub.gate();raw={}
    for path,h in SOURCES.items():
        b=blob(path);require(sha(b)==h,'B source pin '+path);raw[path]=b
    profiles=load_sources()[-1];clock=profiles.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
    require(len(clock)==8760,'frozen chronology')
    old=json.loads(raw[B+'B1_RUN_3124217129_RECEIPT.json'])['report'];pre=json.loads(raw[B+'outputs/b48_preflight_2026-12-02/B48_PREFLIGHT_RECEIPT.json'])['receipt']
    sites={}
    for item in pre['plan']:
        if item['house_count'] in (12,14):sites[item['site_id']]=item['members'].split(';')
    require(set(sites)=={'B_G0329_S1','B_G0391_S1'},'selected historical groups')
    out=ROOT/'remote-research'/'er54c-studyb';out.mkdir(parents=True,exist_ok=False)
    rep=out/'b1_replay'
    subprocess.run([sys.executable,str(ROOT/(B+'build_independent_b1.py')),'--repo-root',str(ROOT),'--out',str(rep)],check=True)
    for name,h in old['output_hashes'].items():
        require(sha((rep/name).read_bytes())==h,'B1 exact original output '+name)
    require(len(old['output_hashes'])==7,'B1 exact table count')
    nodes=pd.read_csv(rep/'network_nodes.csv',keep_default_na=False);branches=pd.read_csv(rep/'network_branches.csv',keep_default_na=False);cases=pd.read_csv(rep/'network_cases.csv')
    terms={}
    for a in table('FA2_11_FIXED_TERMINALS.csv'):
        if a['assignment']=='A0':terms[(a['hypothesis'],a['house'])]=(int(a['profile_index']),0 if a['leg']=='L1' else 1)
    require(len(terms)==102,'fixed A0 labels')
    for s,hs in sites.items():require('H08' not in hs and len(hs)==len(set(hs)) and all((h0,h) in terms for h0 in HYP for h in hs),'membership')
    witnesses=[];geoms=[];new=0;bad=0;params=[]
    for beta in (.4,.8,1.2):
        z,ex,r=transformer(10,beta);params.append(dict(**r,P0_W=float(ex['P0_W']),Q0_var=float(ex['Q0_var']),Ihalf_A=float(ex['Ihalf_A'])))
    # Dedicated 10 kVA synthetic numerical witnesses on a short qualified triplex.
    ed=[('sec','fixture',(0,1,2),aac('1/0')*.04,75.)]
    for name,ls,spu,tap in [('NO_LOAD',[],1.,0),('BALANCED',[('fixture',0,2,3000+500j),('fixture',1,2,3000+500j)],1.,0),('UNEQUAL',[('fixture',0,2,4000+800j),('fixture',1,2,1000+200j)],.97,0),('LL_LOAD',[('fixture',0,1,6000+1000j)],1.03,0)]:
        o,e=compare(10,ed,ls,spu,tap);new+=1
        witnesses.append(dict(scope='COMPONENT',site='SYNTHETIC',topology='SHORT_LINE',hypothesis='NONE',label='FIXTURE',rating_kva=10,fixture=name,source_pu=spu,tap=tap,status='PASS',**e))
    for sid,hs in sorted(sites.items()):
        for typ in ('STAR','MST'):
            cid=sid+'_'+typ;n=nodes[nodes.case_id==cid];b=branches[branches.case_id==cid];c=cases[cases.case_id==cid]
            require(len(c)==1 and int(c.house_count.iloc[0])==len(hs) and set(n.house_id)-{''}==set(hs),'B1 case/roster identity')
            g=nx.Graph()
            for a in b.itertuples(index=False):g.add_edge(a.from_node,a.to_node,length_m=float(a.base_length_m))
            require(nx.is_tree(g) and set(g)==set(n.node_id) and 'SUPPLY' in g,'B1 radial geometry')
            total=sum(x['length_m'] for _,_,x in g.edges(data=True));np.testing.assert_allclose(total,float(c.total_base_m.iloc[0]),rtol=0,atol=1e-7)
            hnode={a.house_id:('sec' if a.node_id=='SUPPLY' else a.node_id) for a in n.itertuples(index=False) if a.house_id}
            for h0 in HYP:
                term={h:(hnode[h],terms[h0,h][1],terms[h0,h][0]) for h in hs}
                kw=profiles[[term[h][2] for h in hs]].to_numpy(float)
                np.testing.assert_allclose(kw.sum(axis=0),1898.,rtol=0,atol=1e-8)
                gross=kw.sum(axis=1);peak=int(gross.argmax());light=int(gross.argmin())
                for label,pf,route in [('PF98_L10',.98,1.),('PF95_L16',.95,1.6)]:
                    edges=[];audit=[]
                    for u,v in nx.bfs_edges(g,'SUPPLY'):
                        par='sec' if u=='SUPPLY' else u;length=g.edges[u,v]['length_m']*route
                        edges.append((par,v,(0,1,2),aac('1/0')*length/1000,75.));audit.append(dict(parent=par,child=v,length_m=length,conductors=[0,1,2],cap_a=75))
                    m=dict(edges=edges,terms=term,pf=pf,route=route);vp,ip=spec(m)
                    geoms.append(dict(site=sid,topology=typ,hypothesis=h0,label=label,members=hs,terminals=term,base_length_m=total,route_length_m=total*route,edges=audit))
                    for rating in (5,10):
                        for name,t,spu in [('PEAK_NOMINAL',peak,1.),('PEAK_LOW_SOURCE',peak,.97),('LIGHT_HIGH_SOURCE',light,1.03)]:
                            ls=[(term[h][0],term[h][1],2,complex(1000*float(x),1000*float(x)*np.tan(np.arccos(pf)))) for h,x in zip(hs,kw[t])]
                            row=dict(scope='B_NETWORK',site=sid,topology=typ,hypothesis=h0,label=label,rating_kva=rating,fixture=name,timestamp=clock[t],source_pu=spu,tap=0,gross_kw=float(gross[t]))
                            new+=1
                            try:o,e=compare(rating,edges,ls,spu,0)
                            except RuntimeError as err:
                                if str(err)!='NONCONVERGED':raise
                                bad+=1;row.update(status='NATIVE_NONCONVERGED',strict_adverse=True,reference_engineering_adverse=True,error=str(err));witnesses.append(row);continue
                            hv=np.array([abs(o['v'][v][leg]-o['v'][v][2])/120 for v,leg,_ in term.values()])
                            pu=np.array([abs(o['v'][v][a]-o['v'][v][b])/vbase for v,a,b,_,vbase in vp])
                            thermal=max(o['half_a'])>rating*1000/240+1e-8 or o['primary_a']>rating*1000/7621+1e-8 or any(abs(o['branch'][ch][j])>cap+1e-8 for ch,j,_,cap in ip)
                            row.update(status='PASS',strict_adverse=bool(thermal or pu.min()<.95 or pu.max()>1.05),reference_engineering_adverse=bool(thermal or hv.min()<.90 or hv.max()>1.10),min_house_pu=float(hv.min()),max_house_pu=float(hv.max()),min_all_lv_pu=float(pu.min()),max_all_lv_pu=float(pu.max()),max_half_a=float(max(o['half_a'])),primary_a=float(o['primary_a']),primary_kw=float(o['primary_va'].real/1000),loss_w=float(o['coil_w']+o['line_w']+o['excitation_w']),max_neutral_a=max(float(abs(x[2])) for x in o['branch'].values()),native_flags=json.dumps(o['violations']),**e)
                            witnesses.append(row);print('ER54C_WITNESS '+json.dumps(row,allow_nan=False),flush=True)
                    (out/'witnesses.csv').write_text(pd.DataFrame(witnesses).to_csv(index=False),encoding='utf-8')
    require(len(geoms)==24 and len(witnesses)==148 and new==148,'B witness scope')
    files={'witnesses.csv':pd.DataFrame(witnesses).to_csv(index=False,lineterminator='\n').encode(),'geometry.json':pub.canonical(geoms),'transformer_parameters.csv':pd.DataFrame(params).to_csv(index=False,lineterminator='\n').encode(),'b1_replay_hashes.json':pub.canonical(old['output_hashes'])}
    receipt=dict(stage='ER54C_STUDYB_LOAD_ONLY_WITNESSES',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),B1_tables=7,sites=2,geometries=24,rating_geometry_pairs=48,component_witnesses=4,network_witnesses=144,converged_witnesses=new-bad,native_nonconverged=bad,new_AC_attempts=new,new_AC=new,new_LP=0,annual_AC=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(receipt)
    for n,b in files.items():(out/n).write_bytes(b)
    mode='er54c-studyb';prefix=pub.destination(mode,pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,scientific_new_AC=new,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER54C_RECEIPT '+json.dumps(receipt),flush=True);pub.publish_exact(mode,prefix,result,pipeline)
if __name__=='__main__':main()
