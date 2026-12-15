"""Study B: selective radial STAR/MST reconnections, signed routes only.
Fixed 10kVA conditional rating, AAC1/0, same households/terminals. No new conductor or route assumptions.
"""
import argparse,io,json
import networkx as nx
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er54d_studyb_annual import BASE,HASH,SITES,HYP,KEYS,FLAGS,archive,near,readcsv,load_sources,aac,table,spec,solve,compare
from er54d_readback import PINS as BPINS
from wp1_overnight import npz
from er54k_pins import PARENT as PREVIOUS, BPINS as PREVIOUS_PINS
RATING=10
COUNTS=(5,7)
def make_geometry(mst,star):
    check(mst['members']==star['members'] and mst['terminals']==star['terminals'],'frozen roster/terminals')
    graph=nx.DiGraph()
    for e in mst['edges']:graph.add_edge(e['parent'],e['child'],**e)
    check(nx.is_arborescence(graph) and graph.in_degree('sec')==0,'original rooted tree')
    root={e['child']:e for e in star['edges']}
    check(set(root)==set(graph)-{'sec'} and all(e['parent']=='sec' for e in root.values()),'signed direct alternatives')
    ranking=[]
    for e in mst['edges']:
        ch=e['child']
        if e['parent']=='sec':continue
        ds=nx.descendants(graph,ch)|{ch};homes=[h for h,t in mst['terminals'].items() if t[0] in ds]
        ranking.append(dict(child=ch,old_parent=e['parent'],old_length_m=e['length_m'],direct_length_m=root[ch]['length_m'],downstream=len(homes),leg1=sum(mst['terminals'][h][1]==0 for h in homes),leg2=sum(mst['terminals'][h][1]==1 for h in homes),score=e['length_m']*len(homes)))
    ranking.sort(key=lambda x:(-x['score'],x['child']))
    check(len(ranking)>max(COUNTS),'partial alternatives not full STAR')
    variants={}
    for n in COUNTS:
        selected={x['child'] for x in ranking[:n]};g=nx.DiGraph()
        for e in mst['edges']:
            d=root[e['child']] if e['child'] in selected else e;g.add_edge(d['parent'],d['child'],**d)
        check(nx.is_arborescence(g) and set(g)==set(graph) and g.in_degree('sec')==0,'new radial topology')
        ed=[dict(g.edges[u,v]) for u,v in nx.bfs_edges(g,'sec')]
        check(len(ed)==len(mst['edges']) and all(a['conductors']==[0,1,2] and a['cap_a']==75 and a['length_m']>0 for a in ed),'component scope')
        route=sum(x['length_m'] for x in ed)
        variants[n]=dict(edges=ed,selected=sorted(selected),route_m=route)
    return ranking,variants
def run(site,label):
    mode='er54k-b-refine-'+site+'-'+label;out=Output(mode)
    raw,rec=archive(BASE,HASH,5);check(rec['converged_witnesses']==148,'geometry qualification')
    geom=json.loads(raw['geometry.json']);sid=SITES[site]
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    profiles=load_sources()[-1];clock=profiles.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
    expect={(x['hypothesis'],x['house']):(0 if x['leg']=='L1' else 1,int(x['profile_index'])) for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A0'}
    check(len(expect)==102,'terminal population')
    baselines={}
    # N12 severe baseline is trace-only. Never regenerate it or treat it as signed.
    for top in ('MST','STAR'):
        k=site+'-'+label+'-'+top
        if k not in BPINS:continue
        pre='case1/studies/architecture_comparison/outputs/er54d_studyb_annual/pipeline_3195104995/'+k+'/'
        a,rr=archive(pre,BPINS[k],9);check(rr['nonconverged']==0 and rr['retained_rows']==52560,'parent annual identity')
        baselines[top]=readcsv(a['summary.csv'])
    k=site+'-'+label
    prev,rr=archive(PREVIOUS+'overnight-b-'+k+'/',PREVIOUS_PINS[k],12)
    check(rr['annual_trajectories']==6 and rr['nonconverged']==0,'partial topology predecessor')
    q=readcsv(prev['summary.csv'])
    for n in (1,3):baselines['H'+str(n)]=q[q.reconnections==n].copy()
    rows=[];witness=[];geometries=[];ranks=[];new=0;bad=0;comparisons=[]
    z0=aac('1/0')
    for hyp in HYP:
        m,s=[next(g for g in geom if (g['site'],g['label'],g['topology'],g['hypothesis'])==(sid,label,top,hyp)) for top in ('MST','STAR')]
        hs=m['members'];terms=m['terminals']
        check(len(hs)==int(site[1:]) and set(hs)==set(terms) and 'H08' not in hs and all(tuple(terms[h][1:])==expect[hyp,h] for h in hs),'frozen population')
        ranking,variants=make_geometry(m,s);ranks += [dict(hypothesis=hyp,rank=j+1,**x) for j,x in enumerate(ranking)]
        kw=profiles[[terms[h][2] for h in hs]].to_numpy(float);near(kw.sum(axis=0),1898.)
        gross=kw.sum(axis=1);peak=int(gross.argmax());light=int(gross.argmin());qf=np.tan(np.arccos(pf))
        def loads(t):return [(terms[h][0],terms[h][1],2,complex(1000*float(x),1000*float(x)*qf)) for h,x in zip(hs,kw[t])]
        for n,g in variants.items():
            name=hyp+'_H'+str(n);edges=[(x['parent'],x['child'],tuple(x['conductors']),z0*x['length_m']/1000,float(x['cap_a'])) for x in g['edges']]
            vp,ip=spec(dict(edges=edges,terms=terms,pf=pf,route=route))
            vk=np.array([x[3] for x in vp]);vb=np.array([x[4] for x in vp]);ik=np.array([x[2] for x in ip]);lim=np.array([x[3] for x in ip])
            hi=[list(vk).index(terms[h][0]+':L'+str(terms[h][1]+1)+'N') for h in hs]
            def values(a):
                v=np.array([abs(a['v'][x][j]-a['v'][x][k]) for x,j,k,_,_ in vp]);i=np.array([abs(a['branch'][ch][j]) for ch,j,_,_ in ip])
                hh=v[hi]/120;allv=v/vb;loss=a['coil_w']+a['line_w']+a['excitation_w'];ce=float((i-lim).max())
                row=np.array([hh.min(),hh.max(),allv.min(),allv.max(),max(a['half_a']),a['primary_a'],a['primary_va'].real/1000,loss,max(abs(b[2]) for b in a['branch'].values()),ce,*a['half_a'],a['primary_va'].imag/1000,a['coil_w'],a['line_w'],a['excitation_w'],a['iterations']])
                hf=row[0]<.90 or row[1]>1.10;half=row[4]>RATING*1000/240+1e-8;pri=row[5]>RATING*1000/7621+1e-8;ex=row[6]<-1e-8;co=ce>1e-8
                eng=hf or half or pri or co or ex;strict=eng or row[2]<.95 or row[3]>1.05
                return row,v,i,np.array([strict,eng,hf,half,pri,co,ex,False],np.uint8)
            peak_native=None
            for fixture,t,spu in [('PEAK_NOMINAL',peak,1.),('PEAK_LOW_SOURCE',peak,.97),('LIGHT_HIGH_SOURCE',light,1.03)]:
                a,w=compare(RATING,edges,loads(t),spu,0);new+=1
                val,_,_,fl=values(a);check(abs((val[6]-gross[t])*1000-val[7])<=2.,'witness balance')
                witness.append(dict(hypothesis=hyp,reconnections=n,fixture=fixture,hour=t,source_pu=spu,tap=0,strict_fail=int(fl[0]),engineering_fail=int(fl[1]),**{k:float(v) for k,v in zip(KEYS,val)},**w))
                if fixture=='PEAK_NOMINAL':peak_native=a
            check(peak_native is not None,'independent witness gate')
            a=np.full((8760,len(KEYS)),np.nan);v=np.full((8760,len(vp)),np.nan);i=np.full((8760,len(ip)),np.nan);flags=np.zeros((8760,len(FLAGS)),np.uint8);ev=np.zeros(8760,np.uint8)
            for t in range(8760):
                try:
                    if t==peak:sol=peak_native;ev[t]=1
                    else:new+=1;sol=solve(RATING,edges,loads(t),1.,0);ev[t]=2
                except RuntimeError as err:
                    if str(err)!='NONCONVERGED':raise
                    ev[t]=3;flags[t,0:2]=1;flags[t,7]=1;bad+=1;continue
                a[t],v[t],i[t],flags[t]=values(sol)
                check(np.isfinite(a[t]).all() and abs((a[t,6]-gross[t])*1000-a[t,7])<=2.,'annual balance')
            ok=ev!=3;check((ev>0).all() and (ev==1).sum()==1 and np.isfinite(a[ok]).all() and np.isnan(a[~ok]).all(),'annual evidence')
            near(a[ok,0],(v[ok][:,hi]/120).min(axis=1));near(a[ok,2],(v[ok]/vb).min(axis=1));near(a[ok,9],(i[ok]-lim).max(axis=1))
            out.save(name+'.npz',npz(timestamp=clock,house_ids=np.array(hs),house_legs=np.array([terms[h][1] for h in hs]),house_demand_kw=kw,metrics=a,metric_keys=np.array(KEYS),flags=flags,flag_keys=np.array(FLAGS),evidence=ev,voltage_v=v,voltage_keys=vk,voltage_base=vb,current_a=i,current_keys=ik,current_limit=lim,house_voltage_indices=np.array(hi)))
            row=dict(site=site,label=label,hypothesis=hyp,reconnections=n,selected=';'.join(g['selected']),rating_kva=RATING,route_m=g['route_m'],rows=8760,converged=int(ok.sum()),nonconverged=int((~ok).sum()),annual_demand_kwh=float(gross.sum()),solved_import_kwh=float(a[ok,6].sum()),solved_loss_kwh=float(a[ok,7].sum()/1000),min_house_pu=float(a[ok,0].min()),max_house_pu=float(a[ok,1].max()),min_all_lv_pu=float(a[ok,2].min()),max_all_lv_pu=float(a[ok,3].max()),**{k+'_hours':int(flags[:,j].sum()) for j,k in enumerate(FLAGS)})
            rows.append(row);geometries.append(dict(site=site,label=label,hypothesis=hyp,reconnections=n,**g,terminals=terms))
            for top in ('MST','STAR','H1','H3'):
                if top not in baselines:
                    comparisons.append(dict(hypothesis=hyp,reconnections=n,baseline=top,status='TRACE_ONLY_BASELINE_NOT_USED'));continue
                prev=baselines[top];q=prev[(prev.hypothesis==hyp)&(prev.rating_kva==RATING)];check(len(q)==1,'matched baseline')
                q=q.iloc[0];delta=g['route_m']-q.route_m
                loss=float(q.solved_loss_kwh-row['solved_loss_kwh']) if ok.all() else np.nan
                value=.29*loss*(1-1.06**-25)/.06
                comparisons.append(dict(hypothesis=hyp,reconnections=n,baseline=top,status='SIGNED_BASELINE',route_delta_m=delta,strict_hours_avoided=int(q.strict_fail_hours-row['strict_fail_hours']),engineering_hours_avoided=int(q.reference_engineering_fail_hours-row['reference_engineering_fail_hours']),annual_loss_saved_kwh=loss,discounted_energy_only_headroom_usd=value,headroom_per_extra_m_usd=value/delta if delta>0 else np.nan))
            emit('OVERNIGHT_B_CASE',row)
    check(len(rows)==6 and len(witness)==18 and new==6*(8760+2),'job population')
    for name,obj in [('summary.csv',rows),('witnesses.csv',witness),('ranking.csv',ranks),('comparison.csv',comparisons)]:out.save(name,pd.DataFrame(obj).to_csv(index=False,lineterminator='\n').encode())
    out.save('geometry.json',pub.canonical(geometries))
    out.finish(dict(stage='STUDY_B_FIVE_SEVEN_RADIAL_RECONNECTION',site=site,label=label,annual_trajectories=6,retained_rows=52560,new_AC=new,dss_witnesses=18,nonconverged=bad,new_LP=0,baseline_signed=sorted(baselines),actual_route_or_equipment_claim=False))
    check(bad==0,'retained nonconvergence')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('site',choices=list(SITES));a.add_argument('label',choices=['PF98_L10','PF95_L16']);x=a.parse_args();run(x.site,x.label)
