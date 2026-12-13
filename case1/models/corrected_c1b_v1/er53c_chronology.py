"""ER5.3c conditional fixed-hardware causal chronology and sampled AC coupling.
Not field hardware adoption, annual AC feasibility, optimized sizing, or outage simulation.
"""
import json,sys,os,math
import numpy as np
import pandas as pd
from er52_grid import ROOT,LABELS,TRUNKS,HOUSES,HYPOTHESES,ident,spec,loads,load_matrix,load_sources,build,solve,compare
from er53b_source_tap import check_candidate,metrics,CAND,CAND_HASH
from er53a_screen import signed,readcsv,near
from case1.workflows import runner_signed_publication_v1 as pub
PARENT='case1/studies/architecture_comparison/outputs/er53b_source_tap/pipeline_3191861303/'
PARENT_SHA='92ebe93f5f90ea7a7bc069696bbe38ac05bfbd1f6f944cb6daf393cbb66cefa2'
DEV={'SUN-8K-SG05LP2-US-SM2':(8.,33.4,190.),'SUN-10K-SG02LP2-US-AM3':(10.,41.7,220.)}
ETA=.95; EB=math.sqrt(.95); CAP=25.6; RESERVES=(.2,.4,.6)
# Physical stored energy basis, historical full capacity, floor and efficiency.
# Historical charge/discharge upper bounds preserved as additional model constraints.
HIST_CH=8.610383666211986; HIST_DIS=HIST_CH*EB
def require(ok,msg):
    if not ok:raise ValueError(msg)
def archive(prefix,sha,count):
    mb=signed(prefix+'publication_manifest.json',sha);m=json.loads(mb)
    require(len(m['files'])==count,'member count')
    raw={}
    for path,r in m['files'].items():
        require(path.startswith(prefix) and '/' not in path[len(prefix):],'member path')
        b=signed(path,r['sha256']);require(len(b)==r['bytes'],'member size');raw[path[len(prefix):]]=b
    rec=json.loads(raw['receipt.json'])
    require(rec['output_sha256']=={n:pub.sha(b) for n,b in raw.items() if n!='receipt.json'},'receipt membership')
    return raw,rec
def parent_audit():
    raw,rec=archive(PARENT,PARENT_SHA,8)
    df=readcsv(raw['points.csv']);selected=readcsv(raw['selected_hours.csv']);common=readcsv(raw['common_fraction_screen.csv']);cs=readcsv(raw['source_tap_summary.csv'])
    key=['label','case','timestamp'];ck=['label','case','source_pu','tap']
    require(len(df)==8370 and len(selected)==len(common)==186 and len(cs)==108,'parent row counts')
    require(not df.duplicated(key+['source_pu','tap','injection_fraction']).any() and not selected.duplicated(key).any(),'parent unique keys')
    require((df.groupby(key).size()==45).all() and (df.status!='NONCONVERGED').all(),'parent coverage')
    near(df.injection_kw,df.gross_kw*df.injection_fraction)
    near(df.primary_kw,df.gross_kw-df.injection_kw+df.loss_w/1000)
    calc=(df.min_all_lv_pu>=.95)&(df.max_all_lv_pu<=1.05)&(df.max_half_a<=5000/240+1e-8)&(df.primary_a<=5000/7621+1e-8)&(df.conductor_overload==0)&(df.primary_kw>=-1e-8)
    np.testing.assert_array_equal(df.pass_screen,calc.astype(int))
    cm=df.groupby(key+['injection_fraction']).pass_screen.sum().groupby(key).max().rename('recomputed').reset_index()
    joined=common.merge(cm,on=key,validate='one_to_one')
    np.testing.assert_array_equal(joined.passing_corner_count_best,joined.recomputed)
    require((joined.recomputed<9).all() and rec['common_pass_case_hours']==0,'common pass')
    for s in cs.itertuples():
        g=df[(df.label==s.label)&(df.case==s.case)&(df.source_pu==s.source_pu)&(df.tap==s.tap)]
        a=g[g.injection_fraction==0];good=g[g.pass_screen==1]
        require(len(a)==s.sample_hours and a.pass_screen.sum()==s.grid_only_pass and good.timestamp.nunique()==s.any_tested_injection_pass_hours,'corner summary')
        require(len(set(good.timestamp)-set(a[a.pass_screen==1].timestamp))==s.rescued_grid_only_adverse_hours,'rescue')
    return selected,dict(files=9,points=len(df),selected_case_hours=len(selected),corner_summaries=len(cs),common_pass=0)
def caps(model):
    pac,i,ib=DEV[model]
    # conservative AC current cap at manufacturer lower stated voltage boundary (0.88*240)
    # applies only conditional operation inside stated voltage window; actual AC check separately
    p=min(pac,i*.88*240/1000)
    b=min(ib,5*50.)*44.8/1000
    return p,min(b,HIST_CH),min(b,HIST_DIS)
def step(soc,pv,demand,reserve,model):
    pmax,chmax,dismax=caps(model);floor=CAP*reserve
    require(0<=pv and 0<=demand and floor-1e-9<=soc<=CAP+1e-9,'step domain')
    target=min(demand,pmax);direct=min(pv,target/ETA)
    need=max(0.,target/ETA-direct)
    discharge=min(need,dismax,max(0.,soc-floor)*EB)
    charge=min(max(0.,pv-direct),chmax,max(0.,CAP-soc)/EB)
    end=soc+EB*charge-discharge/EB
    pac=ETA*(direct+discharge)
    return (end,pac,direct,charge,discharge,max(0.,pv-direct-charge),demand-pac)
def run_year(pv,demand,reserve,model,start,retain):
    soc=start;rows=[]
    for a,d in zip(pv,demand):
        before=soc;v=step(soc,float(a),float(d),reserve,model);soc=v[0]
        if retain:rows.append((before,*v))
    return soc,np.asarray(rows)
def qualify_step():
    count=0
    for model in DEV:
        for reserve in RESERVES:
            floor=CAP*reserve;pmax,cmax,dmax=caps(model)
            for s,p,d in [(floor,0.,4.),(CAP,20.,0.),(floor,20.,0.),(CAP,0.,20.),(CAP,20.,20.),(floor,1.,2.)]:
                e,ac,direct,ch,dis,curt,imp=step(s,p,d,reserve,model)
                require(floor-1e-9<=e<=CAP+1e-9 and 0<=ac<=min(d,pmax)+1e-9 and 0<=ch<=cmax and 0<=dis<=dmax and ch*dis==0,'fixture bounds')
                near(p,direct+ch+curt);near(ac,ETA*(direct+dis));near(e,s+ch*EB-dis/EB);near(d,ac+imp)
                if s==floor and p==0:near(ac,0.)
                if s==CAP and d==0:near(ch,0.)
                count+=1
    return count
def main():
    pipeline=pub.gate();selected,parent=parent_audit();candidate=check_candidate()
    raw,_=archive(CAND,CAND_HASH,4)
    pvrows=readcsv(raw['pv_candidate_hourly.csv']);source=load_sources()
    base=build(source,'PF98_L10','ID_ALTERNATE','1/0',True)
    kw,clock=load_matrix(source,base);demand=kw.sum(axis=1)
    fixture=qualify_step();trajectories=[];summary=[];by={}
    for model in DEV:
        h=pvrows[pvrows.model==model]
        np.testing.assert_array_equal(h.timestamp,clock)
        require(len(h)==8760 and (h.absolute_limit_flag==0).all(),'PV absolute flag')
        pv=h.post_loss_proxy_kw.to_numpy();require(np.isfinite(pv).all() and (pv>=0).all(),'PV bounds')
        for reserve in RESERVES:
            start=CAP*reserve
            for n in range(1,31):
                end,_=run_year(pv,demand,reserve,model,start,False)
                if abs(end-start)<=1e-9:break
                start=end
            else:raise ValueError('cyclic warm-up failed')
            end,a=run_year(pv,demand,reserve,model,start,True)
            require(abs(end-start)<=1e-9,'cyclic closure')
            b,e,pac,direct,ch,dis,curt,imp=a.T;pmax,cmax,dmax=caps(model)
            near(b[1:],e[:-1]);near(e,b+EB*ch-dis/EB);near(pv,direct+ch+curt);near(pac,ETA*(direct+dis));near(demand,pac+imp)
            require((e>=CAP*reserve-1e-8).all() and (e<=CAP+1e-8).all() and (pac<=np.minimum(demand,pmax)+1e-9).all() and (ch<=cmax+1e-9).all() and (dis<=dmax+1e-9).all() and (ch*dis==0).all() and (imp>=-1e-9).all(),'annual device invariants')
            key=(model,reserve);by[key]=pac
            trajectories.append(pd.DataFrame(dict(model=model,reserve=reserve,timestamp=clock,demand_kw=demand,pv_available_dc_kw=pv,soc_start_kwh=b,soc_end_kwh=e,inverter_p_kw=pac,pv_direct_dc_kw=direct,charge_dc_kw=ch,discharge_dc_kw=dis,curtail_dc_kw=curt,energy_import_kw=imp)))
            summary.append(dict(model=model,reserve=reserve,warmup_years=n,soc_start_kwh=start,soc_end_kwh=end,min_soc_kwh=float(e.min()),max_soc_kwh=float(e.max()),pv_available_kwh=float(pv.sum()),energy_import_kwh=float(imp.sum()),energy_self_sufficiency_pct=float(100*(1-imp.sum()/demand.sum())),curtail_dc_kwh=float(curt.sum()),battery_charge_dc_kwh=float(ch.sum()),battery_discharge_dc_kwh=float(dis.sum()),equivalent_full_cycles=float(dis.sum()/EB/(CAP*(1-.2))),max_charge_kw=float(ch.max()),max_discharge_kw=float(dis.max()),max_ac_kw=float(pac.max()),charge_limit_kw=cmax,discharge_limit_kw=dmax,ac_power_limit_kw=pmax))
    # Sample actual commands on all 12 geometries, same 186 previously selected hours;
    # nominal primary/tap only. Exact already solved diagnostic points reused by exact P identity.
    braw,_=archive(PARENT,PARENT_SHA,8)
    old=readcsv(braw['points.csv']);old=old[(old.source_pu==1)&(old.tap==0)]
    lookup={(r.label,r.case,r.timestamp,float(r.injection_kw)):r._asdict() for r in old.itertuples(index=False)}
    rows=[];fresh=0;reuse=0;local_reuse=0;dss=[]
    for label in LABELS:
        for hyp in HYPOTHESES:
            for trunk in TRUNKS:
                case=ident(hyp,trunk);m=build(source,label,hyp,trunk,True);vp,ip=spec(m)
                kw2,clock2=load_matrix(source,m);np.testing.assert_array_equal(kw2,kw);np.testing.assert_array_equal(clock2,clock)
                hi=[next(j for j,r in enumerate(vp) if r[:3]==(m['terms'][h][0],m['terms'][h][1],2)) for h in HOUSES]
                ui=next(j for j,r in enumerate(vp) if r[3]=='U1:L1L2');ni=[j for j,r in enumerate(ip) if r[1]==2]
                uii=[next(j for j,r in enumerate(ip) if r[0]=='U1' and r[1]==k) for k in range(3)]
                vb=np.array([v[4] for v in vp]);lim=np.array([v[3] for v in ip]);cache={}
                subset=selected[(selected.label==label)&(selected.case==case)]
                for s in subset.itertuples():
                    t=int(np.flatnonzero(clock==s.timestamp)[0])
                    near(s.gross_kw,demand[t])
                    for (model,reserve),pac in by.items():
                        power=float(pac[t]);key=(s.timestamp,power)
                        prior=lookup.get((label,case,*key))
                        if prior is not None:
                            r={k:v for k,v in prior.items() if k not in ('label','case','timestamp','source_pu','tap','injection_fraction','injection_kw','gross_kw','status')}
                            evidence='ER53B_EXACT';reuse+=1
                        elif key in cache:r=cache[key];evidence='SAME_COMMAND_REUSE';local_reuse+=1
                        else:
                            fresh+=1;ls=loads(m,kw[t])+[('U1',0,1,complex(-1000*power,0))]
                            try:o=solve(5,m['edges'],ls,1.,0)
                            except RuntimeError as err:
                                if str(err)!='NONCONVERGED':raise
                                r=dict(pass_screen=0,nonconverged=1);cache[key]=r
                            else:
                                v=np.array([abs(o['v'][n][a]-o['v'][n][b]) for n,a,b,_,_ in vp]);i=np.array([abs(o['branch'][n][j]) for n,j,_,_ in ip])
                                r=metrics(v,i,o['primary_va'].real/1000,o['primary_a'],o['half_a'],o['coil_w']+o['line_w']+o['excitation_w'],o['p_balance_w'],1.,hi,ui,vb,lim,ni,uii);cache[key]=r
                            evidence='NEW_NATIVE'
                        invalid=int(r.get('nonconverged',0))
                        if invalid:device_fail=1
                        else:
                            device_fail=int(r['u1_current_a']>DEV[model][1]+1e-8 or (power>1e-9 and not .88*240<r['u1_ll_v']<1.1*240))
                            near(r['primary_kw'],demand[t]-power+r['loss_w']/1000)
                            require(r['export']==0,'conservative no export')
                        rows.append(dict(label=label,case=case,timestamp=s.timestamp,model=model,reserve=reserve,injection_kw=power,evidence=evidence,device_fail=device_fail,coupled_pass=int(r['pass_screen'] and not device_fail),**r))
                # independent actual command witness at highest demand, R20 reference device
                t=int(demand.argmax());power=float(by[(next(iter(DEV)),.2)][t])
                o,e=compare(5,m['edges'],loads(m,kw[t])+[('U1',0,1,complex(-1000*power,0))],1.,0)
                dss.append(dict(label=label,case=case,timestamp=clock[t],injection_kw=power,**e))
    df=pd.DataFrame(rows);require(len(df)==1116==fresh+reuse+local_reuse and len(dss)==12,'coupling scope')
    require(not df.duplicated(['label','case','timestamp','model','reserve']).any(),'coupling uniqueness')
    nc=int(df.get('nonconverged',pd.Series(0,index=df.index)).fillna(0).sum())
    agg=df.groupby(['label','case','model','reserve'],sort=False).agg(sample_hours=('coupled_pass','size'),coupled_pass_hours=('coupled_pass','sum'),device_fail_hours=('device_fail','sum')).reset_index()
    tables={'energy_hourly.csv':pd.concat(trajectories,ignore_index=True),'energy_summary.csv':pd.DataFrame(summary),'coupled_samples.csv':df,'coupled_summary.csv':agg,'dss_witnesses.csv':pd.DataFrame(dss)}
    files={n:t.to_csv(index=False,lineterminator='\n').encode() for n,t in tables.items()}
    # independent serialized row readback, not native solve repetition
    r=readcsv(files['energy_hourly.csv']);require(len(r)==52560 and not r.duplicated(['model','reserve','timestamp']).any(),'serialized energy coverage')
    for (model,reserve),g in r.groupby(['model','reserve']):
        np.testing.assert_array_equal(g.timestamp,clock)
        near(g.soc_start_kwh.to_numpy(),np.roll(g.soc_end_kwh.to_numpy(),1))
        near(g.soc_end_kwh,g.soc_start_kwh+EB*g.charge_dc_kw-g.discharge_dc_kw/EB)
        near(g.pv_available_dc_kw,g.pv_direct_dc_kw+g.charge_dc_kw+g.curtail_dc_kw)
        near(g.inverter_p_kw,ETA*(g.pv_direct_dc_kw+g.discharge_dc_kw));near(g.demand_kw,g.inverter_p_kw+g.energy_import_kw)
    rec=dict(stage='ER53C_CONDITIONAL_CHRONOLOGY',pipeline=pipeline,source_commit=os.environ.get('ER53C_SOURCE_SHA'),parent_readback=parent,candidate_readback=candidate,synthetic_fixtures=fixture,energy_rows=len(r),sample_rows=len(df),new_AC=fresh,exact_parent_reuse=reuse,same_command_reuse=local_reuse,additional_native_witness_solves=len(dss),dss_witnesses=len(dss),nonconverged_sample_rows=nc,new_LP=0,adopted_hardware=False,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec)
    out=ROOT/'remote-research'/'er53c';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53c-chronology',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53c-chronology',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53C_RECEIPT '+json.dumps(rec,allow_nan=False),flush=True)
    pub.publish_exact('er53c-chronology',prefix,result,pipeline)
    require(nc==0,'retained nonconvergence')
if __name__=='__main__':main()
