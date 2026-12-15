"""ER55b/c shared immutable inputs and electrical states."""
import io,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from overnight_common import Output,check,emit,pub
from er55a_placement import (verify_fixture,ENERGY,F_SHA,S_SHA,PV,PV_SHA,GROUPS,PLACES,
    P_MAX,BASE,HASH,HYP,KEYS,archive,near,readcsv,load_sources,aac,table,spec,solve,compare,
    BPINS,HPINS,PREVIOUS,HIST_CH,HIST_DIS,ETA,EB,signed,npz,classify)
PILOT='case1/studies/architecture_comparison/outputs/er55a_matched_placement/pipeline_3201092656/'
PINS={'PF98_L10':'50b19d785dfadd48146dfebb9522f6389ca8a96c30819c38409580adf3e75894',
      'PF95_L16':'a3bb66a71de2f724c769752127ce7327fe000f349adf21484175b4ad5d8c00f1'}
CLOCK=pd.date_range('2025-01-01',periods=8760,freq='h').strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
def savecsv(out,name,rows):
    out.save(name,pd.DataFrame(rows).to_csv(index=False,lineterminator='\n').encode())
def pilot(label):
    raw,r=archive(PILOT+label+'/',PINS[label],13)
    check(r['pipeline']=='3201092656' and r['source_commit']=='2474ba895e48f22aaad9119821d5ecb065af5a21' and r['nonconverged']==0,'pilot pin')
    return raw,r,readcsv(raw['points.csv'])
def asdata(b):
    with np.load(io.BytesIO(b),allow_pickle=False) as z:return {k:z[k] for k in z.files}
def geometry(label,top,hyp):
    raw,rec=archive(BASE,HASH,5);check(rec['converged_witnesses']==148,'geometry gate')
    base=next(g for g in json.loads(raw['geometry.json']) if (g['site'],g['label'],g['hypothesis'],g['topology'])==('B_G0329_S1',label,hyp,top if top!='H3' else 'STAR'))
    if top=='H3':
        hraw,hrec=archive(PREVIOUS+'overnight-b-N12-'+label+'/',HPINS['N12-'+label],12)
        h=next(g for g in json.loads(hraw['geometry.json']) if g['hypothesis']==hyp and g['reconnections']==3)
        check(h['terminals']==base['terminals'] and hrec['nonconverged']==0,'H3 parent')
        g=dict(h,members=base['members'],route_length_m=h['route_m']);parent=asdata(hraw[hyp+'_H3.npz'])
    else:
        g=base;parent=None;k='N12-'+label+'-'+top
        if k in BPINS:
            rr,rc=archive('case1/studies/architecture_comparison/outputs/er54d_studyb_annual/pipeline_3195104995/'+k+'/',BPINS[k],9)
            check(rc['nonconverged']==0,'grid parent');parent=asdata(rr[hyp+'_T10.npz'])
    hs=g['members'];terms=g['terminals'];profiles=load_sources()[-1]
    check(set(hs)==set(GROUPS[0]+GROUPS[1]),'roster')
    expect={(x['hypothesis'],x['house']):(0 if x['leg']=='L1' else 1,int(x['profile_index'])) for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A0'}
    check(all(tuple(terms[h][1:])==expect[hyp,h] for h in hs),'terminal contract')
    kw=profiles[[terms[h][2] for h in hs]].to_numpy(float)
    near(kw.sum(axis=0),1898.);np.testing.assert_array_equal(profiles.index.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19'),CLOCK)
    pf,route=(.98,1.) if label=='PF98_L10' else (.95,1.6)
    z=aac('1/0');edges=[(e['parent'],e['child'],tuple(e['conductors']),z*e['length_m']/1000,float(e['cap_a'])) for e in g['edges']]
    check(all(e['conductors']==[0,1,2] and e['cap_a']==75 for e in g['edges']),'edge scope')
    near(sum(e['length_m'] for e in g['edges']),g['route_length_m'])
    vp,ip=spec(dict(edges=edges,terms=terms,pf=pf,route=route))
    vk=np.array([x[3] for x in vp]);vb=np.array([x[4] for x in vp]);ik=np.array([x[2] for x in ip]);lim=np.array([x[3] for x in ip])
    hi=np.array([list(vk).index(terms[h][0]+':L'+str(terms[h][1]+1)+'N') for h in hs]);vi={v:list(vk).index(v+':L1L2') for v in ('sec','H04','H28')}
    if parent is not None:
        for k,v in [('timestamp',CLOCK),('house_ids',hs),('metric_keys',KEYS),('voltage_keys',vk),('current_keys',ik)]:np.testing.assert_array_equal(parent[k],v)
        near(parent['house_demand_kw'],kw);check((parent['evidence']!=3).all(),'parent convergence')
    return dict(g=g,hs=hs,terms=terms,kw=kw,dm=kw.sum(axis=1),edges=edges,pf=pf,vp=vp,ip=ip,vk=vk,vb=vb,ik=ik,lim=lim,hi=hi,vi=vi,parent=parent,raw=raw)
def state(m,t,pa,pb,na,nb,witness=False):
    qf=np.tan(np.arccos(m['pf']))
    ls=[(m['terms'][h][0],m['terms'][h][1],2,complex(1000*float(y),1000*float(y)*qf)) for h,y in zip(m['hs'],m['kw'][t])]
    inj={}
    for n,p in ((na,pa),(nb,pb)):
        if p>0:inj[n]=inj.get(n,0.)+p
    ls += [(n,0,1,complex(-1000*p,0)) for n,p in sorted(inj.items())]
    if witness:sol,w=compare(10,m['edges'],ls,1.,0)
    else:sol=solve(10,m['edges'],ls,1.,0);w=None
    v=np.array([abs(sol['v'][n][j]-sol['v'][n][k]) for n,j,k,_,_ in m['vp']]);i=np.array([abs(sol['branch'][ch][j]) for ch,j,_,_ in m['ip']])
    hv=v[m['hi']]/120;allv=v/m['vb'];loss=sol['coil_w']+sol['line_w']+sol['excitation_w']
    a=np.array([hv.min(),hv.max(),allv.min(),allv.max(),max(sol['half_a']),sol['primary_a'],sol['primary_va'].real/1000,loss,max(abs(b[2]) for b in sol['branch'].values()),float((i-m['lim']).max()),*sol['half_a'],sol['primary_va'].imag/1000,sol['coil_w'],sol['line_w'],sol['excitation_w'],sol['iterations']])
    check(np.isfinite(a).all() and abs((a[6]-m['dm'][t]+pa+pb)*1000-loss)<=2,'power balance')
    return a,v,i,w
def flags(a,v,pa,pb,na,nb,vi):
    s,e=classify(a,a[9]>1e-8);va,vb=float(v[vi[na]]),float(v[vi[nb]])
    ia=1000*pa/va;ib=1000*pb/vb
    d=(pa>1e-9 and not 211.2<va<264) or (pb>1e-9 and not 211.2<vb<264) or ia>33.4+1e-8 or ib>33.4+1e-8
    return np.array([s or d,e or d,d],np.uint8)
def injkey(t,pa,pb,na,nb):
    d=dict.fromkeys(('sec','H04','H28'),0.);d[na]+=pa;d[nb]+=pb
    return (int(t),*d.values())
def energy_input():
    raw,_=archive(PV,PV_SHA,4);q=readcsv(raw['pv_candidate_hourly.csv']);q=q[q.model=='SUN-8K-SG05LP2-US-SM2'].reset_index(drop=True)
    np.testing.assert_array_equal(q.timestamp.to_numpy(),CLOCK);check((q[['absolute_limit_flag','no_tracking_window','operating_limited','dc_power_limited','nameplate_exceeds_published_input']]==0).all().all(),'PV envelope')
    near(q.unconstrained_mpp_kw,q.tracker_upper_dc_kw);near(q.post_loss_proxy_kw,.8*q.tracker_upper_dc_kw)
    profiles=load_sources()[-1]
    expect={x['house']:int(x['profile_index']) for x in table('FA2_11_FIXED_TERMINALS.csv') if x['assignment']=='A0' and x['hypothesis']=='ID_ALTERNATE'}
    ga,gb=[profiles[[expect[h] for h in g]].to_numpy(float).sum(axis=1) for g in GROUPS]
    near([ga.sum(),gb.sum()],[11388.,11388.]);return ga,gb,q.post_loss_proxy_kw.to_numpy(float)
def step(s,pv,d,cap,reserve,chmax,dismax):
    target=np.minimum(d,P_MAX);direct=np.minimum(pv,target/ETA)
    dis=np.minimum(np.minimum(np.maximum(0,target/ETA-direct),dismax),np.maximum(0,s-cap*reserve)*EB)
    ch=np.minimum(np.minimum(np.maximum(0,pv-direct),chmax),np.maximum(0,cap-s)/EB)
    end=s+EB*ch-dis/EB;p=ETA*(direct+dis);cu=np.maximum(0,pv-direct-ch)
    return end,p,direct,ch,dis,cu,d-p
def bank(d,pv,cap,reserve,chmax,dismax):
    start=cap*reserve
    for warm in range(1,31):
        s=start;a=np.empty((8760,8))
        for t in range(8760):
            x=step(s,pv[t],d[t],cap,reserve,chmax,dismax);a[t]=[s,*x];s=x[0]
        if abs(s-start)<=1e-9:break
        start=s
    else:raise ValueError('cyclic SOC')
    near(a[1:,0],a[:-1,1]);near(a[:,1],a[:,0]+EB*a[:,4]-a[:,5]/EB);near(pv,a[:,3]+a[:,4]+a[:,6]);near(d,a[:,2]+a[:,7])
    check((a[:,1]>=cap*reserve-1e-8).all() and (a[:,1]<=cap+1e-8).all(),'SOC bounds')
    return a
def trajectory(hw,reserve,policy):
    ga,gb,solar=energy_input();panels,modules=(18,4) if hw=='P18_B4' else (27,5)
    cap=5.12*modules;b=min(190,50*modules)*44.8/1000;chmax=min(b,HIST_CH);dismax=min(b,HIST_DIS);pv=solar*panels/27
    d=(ga+gb)/2 if policy=='EQUAL_SHARED' else ga;e=d if policy=='EQUAL_SHARED' else gb
    A=bank(d,pv,cap,reserve,chmax,dismax);B=bank(e,pv,cap,reserve,chmax,dismax)
    fs=readcsv(signed(ENERGY+'fixtures.csv',F_SHA));f=fs[(fs.hardware==hw)&(fs.reserve==reserve)&(fs.policy==policy)];t=f.hour.to_numpy(int)
    check(len(f)==59,'energy fixture coverage')
    near(A[t][:,[0,1,2]],f[['soc_a_start','soc_a_end','p_a_kw']].to_numpy(),2e-7);near(B[t][:,[0,1,2]],f[['soc_b_start','soc_b_end','p_b_kw']].to_numpy(),2e-7)
    near(ga[t],f.group_a_kw);near(gb[t],f.group_b_kw);near(pv[t],f.per_bank_pv_dc_kw)
    s=readcsv(signed(ENERGY+'summary.csv',S_SHA));s=s[(s.hardware==hw)&(s.reserve==reserve)&(s.policy==policy)].iloc[0]
    near((A[:,7]+B[:,7]).sum(),s.import_proxy_kwh,2e-6);near((A[:,6]+B[:,6]).sum(),s.curtail_dc_kwh,2e-6)
    return A,B,d,e,pv,cap,chmax,dismax
