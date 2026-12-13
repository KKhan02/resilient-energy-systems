"""ER5.3k: signed annual readback, conditional energy-only outage and cost headroom.
No electrical solve, actual island capability, probability, VoLL, tariff or installed cost.
"""
import io,json,os,gzip
import numpy as np
import pandas as pd
from er53j_annual_inhibit import ROOT,archive,near,readcsv,decision,energy_step,DT,STEPS,FLOOR,PN,P_MAX,CH_MAX,DIS_MAX,CAP,ETA,EB,flags,annual_energy
from er53f_combined import D,DH
from case1.workflows import runner_signed_publication_v1 as pub
J='case1/studies/architecture_comparison/outputs/er53j_annual_inhibit/pipeline_3192865018/'
JH={'2':'81b14ed4da165f9d357e4f0fdbeddaa851ce92401dda5822bbd56302f6d0b8fd','1_0':'107e13bec0ae6ea6cb6b45664499e7c1f5f7c95d71195c4ef821862c9a6c4d59'}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def audit_j():
    starts={};rows=[];daily=[]
    e=annual_energy();base=e[e.reserve==.2];clock=base.timestamp.to_numpy();pv=base.pv_available_dc_kw.to_numpy();demand=base.demand_kw.to_numpy()
    require(len(clock)==8760,'signed clock')
    for trunk,h in JH.items():
        raw,rec=archive(J+trunk+'/',h,8);s=readcsv(raw['summary.csv']);w=readcsv(raw['warmup.csv'])
        require(rec['retained_intervals']==210240 and rec['cyclic_trajectories']==4 and rec['nonconverged']==0 and len(s)==4 and len(w)==8,'J receipt')
        for r in s.itertuples(index=False):
            name='sp'+str(round(r.source_pu*100))+'_tap'+str(r.tap).replace('-','m')+'_'+r.policy+'.npz'
            with np.load(io.BytesIO(raw[name]),allow_pickle=False) as z:
                np.testing.assert_array_equal(z['timestamp'],clock);near(z['pv_dc_kw'],pv);near(z['gross_kw'],demand);require(bool(z['closed']),'cyclic')
                q=pd.DataFrame(z['rows'],columns=z['columns'])
            require(len(q)==52560,'year coverage')
            np.testing.assert_array_equal(q.hour,np.repeat(np.arange(8760),6));np.testing.assert_array_equal(q.tick,np.tile(np.arange(6),8760))
            dm=np.repeat(demand,6);sol=np.repeat(pv,6)
            near(q.soc_start.iloc[1:],q.soc_end.iloc[:-1]);near(q.observed_u1_v.iloc[1:],q.u1_ll_v.iloc[:-1])
            for a,b in [('lock_start','lock_end'),('dwell_start','dwell_end')]:np.testing.assert_array_equal(q[a].iloc[1:],q[b].iloc[:-1]);require(q[a].iloc[0]==q[b].iloc[-1],'discrete cyclic')
            near(q.soc_start.iloc[0],q.soc_end.iloc[-1]);near(q.observed_u1_v.iloc[0],q.u1_ll_v.iloc[-1])
            near(q.soc_end,q.soc_start+DT*(EB*q.charge_dc_kw-q.discharge_dc_kw/EB));near(sol,q.pv_direct_dc_kw+q.charge_dc_kw+q.curtail_dc_kw);near(q.p_kw,ETA*(q.pv_direct_dc_kw+q.discharge_dc_kw));near(q.primary_kw,dm-q.p_kw+q.loss_w/1000)
            require((q.soc_end>=FLOOR-1e-8).all() and (q.soc_end<=CAP+1e-8).all() and (q.p_kw<=np.minimum(dm,np.minimum(P_MAX,q.cap_kw))+1e-8).all(),'SOC and power')
            f=flags(q.min_house_pu,q.max_house_pu,q.min_all_lv_pu,q.max_all_lv_pu,q.u1_ll_v,q.p_kw,q.u1_current_a,q.max_half_a,q.primary_a,q.conductor_overload,q.primary_kw<-1e-8)
            for n,k in [('strict_pass','strict_fail'),('reference_engineering_pass','reference_engineering_fail'),('house_reference_pass','house_reference_fail')]:np.testing.assert_array_equal(q[n],1-f[k].astype(int))
            # Independently replay every control decision and battery update from recorded observations.
            for x in q.itertuples(index=False):
                l,d,c=decision(r.policy,x.observed_u1_v,bool(x.lock_start),int(x.dwell_start));near(c,x.cap_kw)
                ee=energy_step(x.soc_start,float(pv[int(x.hour)]),float(demand[int(x.hour)]),c,l);near(ee['p'],x.trial_p_kw)
                trip=r.policy=='WINDOW_ONLY' and ee['p']>1e-9 and bool(x.trial_device_fail)
                require(trip==bool(x.ideal_trip),'trip identity')
                if trip:l=True;d=0;ee=energy_step(x.soc_start,float(pv[int(x.hour)]),float(demand[int(x.hour)]),0.,True)
                require(int(l)==x.lock_end and d==x.dwell_end,'lock identity')
                near([ee['end'],ee['p'],ee['direct'],ee['charge'],ee['discharge'],ee['curtail']],[x.soc_end,x.p_kw,x.pv_direct_dc_kw,x.charge_dc_kw,x.discharge_dc_kw,x.curtail_dc_kw])
            for n,k,scale in [('grid_import_kwh','primary_kw',DT),('inverter_kwh','p_kw',DT),('network_loss_kwh','loss_w',DT/1000),('pv_curtail_kwh','curtail_dc_kw',DT),('battery_charge_kwh','charge_dc_kw',DT),('battery_discharge_kwh','discharge_dc_kw',DT),('ideal_trips','ideal_trip',1),('locked_intervals','lock_end',1),('trial_device_fail','trial_device_fail',1),('delivered_device_fail','device_fail',1)]:near(getattr(r,n),q[k].sum()*scale)
            for k,n in [('strict_pass','strict'),('reference_engineering_pass','engineering'),('house_reference_pass','house')]:
                near(getattr(r,n+'_adverse_intervals'),(q[k]==0).sum());near(getattr(r,n+'_adverse_hours'),(q[k]==0).groupby(q.hour).any().sum())
            row=r._asdict();row['trunk']=trunk;rows.append(row)
            if r.policy=='WINDOW_ONLY':
                key='J_'+trunk+'_S'+str(round(100*r.source_pu))+'_T'+str(r.tap);starts[key]=q.loc[q.tick==0,'soc_start'].to_numpy()
                for day in range(365):
                    b=q.iloc[day*144:(day+1)*144]
                    daily.append(dict(case=key,day=day+1,grid_import_kwh=b.primary_kw.sum()*DT,ideal_trips=int(b.ideal_trip.sum()),min_soc=float(b.soc_end.min()),end_soc=float(b.soc_end.iloc[-1])))
    require(len(rows)==8 and len(starts)==4,'annual audit scope')
    for reserve in (.2,.4,.6):
        a=e[e.reserve==reserve];np.testing.assert_array_equal(a.timestamp,clock);near(a.pv_available_dc_kw,pv);near(a.demand_kw,demand)
        starts['NOMINAL_R'+str(round(reserve*100))]=a.soc_start_kwh.to_numpy()
    return pd.DataFrame(rows),pd.DataFrame(daily),starts,clock,pv,demand
def event_pool(s0,pv,demand,mode):
    n=len(demand)-23;idx=np.arange(n);s=s0[:n].copy();ens=np.zeros(n);unserved=np.zeros(n,dtype=int);served_total=np.zeros(n);demand_total=np.zeros(n)
    for k in range(24):
        d=demand[idx+k];a=pv[idx+k] if mode=='IDEAL_POOL_PV' else np.zeros(n)
        if mode=='NO_ISLAND':serve=np.zeros(n)
        else:
            target=np.minimum(d,P_MAX);direct=np.minimum(a,target/ETA)
            dis=np.minimum(np.minimum(np.maximum(0,target/ETA-direct),DIS_MAX),np.maximum(0,s-FLOOR)*EB)
            ch=np.minimum(np.minimum(np.maximum(0,a-direct),CH_MAX),np.maximum(0,CAP-s)/EB)
            serve=ETA*(direct+dis);end=s+EB*ch-dis/EB
            near(a,direct+ch+np.maximum(0,a-direct-ch));near(end,s+EB*ch-dis/EB)
            require((end>=FLOOR-1e-8).all() and (end<=CAP+1e-8).all() and (ch*dis==0).all() and (serve<=d+1e-8).all(),'event bounds')
            s=end
        short=np.maximum(0,d-serve);ens+=short;unserved+=(short>1e-8);served_total+=serve;demand_total+=d
    near(ens+served_total,demand_total);return ens,unserved,served_total,demand_total,s
def main():
    pipeline=pub.gate();a,day,starts,clock,pv,dm=audit_j();events=[];summ=[]
    for name,s in starts.items():
        for mode in ('NO_ISLAND','IDEAL_POOL_NO_PV','IDEAL_POOL_PV'):
            ens,un,served,demand,end=event_pool(s,pv,dm,mode)
            events.append(pd.DataFrame(dict(soc_source=name,outage_hypothesis=mode,start_timestamp=clock[:len(ens)],initial_soc_kwh=s[:len(ens)],demand_kwh=demand,served_kwh=served,ens_kwh=ens,unserved_hours=un,end_soc_kwh=end if mode!='NO_ISLAND' else np.nan)))
            summ.append(dict(soc_source=name,outage_hypothesis=mode,events=len(ens),mean_ens_kwh=float(ens.mean()),median_ens_kwh=float(np.median(ens)),p95_ens_kwh=float(np.quantile(ens,.95)),max_ens_kwh=float(ens.max()),fully_served_events=int((ens<=1e-8).sum()),mean_unserved_hours=float(un.mean())))
    ev=pd.concat(events,ignore_index=True);ss=pd.DataFrame(summ);require(len(ev)==7*3*8737 and len(ss)==21,'event coverage')
    # Reuse signed nominal AC and energy results for matched reserve cost; no cost or tariff adoption.
    raw,dr=archive(D+'PF95_L16/',DH['PF95_L16'],12);d=readcsv(raw['summary.csv']);d=d[d.case=='DISTANCE_ALTERNATE_AAC1_0'].sort_values('reserve')
    require(len(d)==3 and (d.converged==8760).all(),'reserve AC identity')
    f=(1-1.06**-25)/.06;cost=[]
    for spu,tap in ((.97,-1),(1.03,0)):
        b=a[(a.source_pu==spu)&(a.tap==tap)&(a.policy=='WINDOW_ONLY')].set_index('trunk')
        saved=b.loc['2','grid_import_kwh']-b.loc['1_0','grid_import_kwh'];near(saved,b.loc['2','network_loss_kwh']-b.loc['1_0','network_loss_kwh'])
        for rate in (.29,):
            cost.append(dict(source_pu=spu,tap=tap,annual_kwh_saved=saved,historical_usd_per_kwh=rate,annual_usd_saved=saved*rate,discounted_energy_only_headroom_usd=saved*rate*f,years=25,discount_rate=.06,capex_adopted=False,installed_cost_known=False))
    rc=[];rr=ss[ss.outage_hypothesis=='IDEAL_POOL_PV'].set_index('soc_source')
    for r in d.itertuples(index=False):
        name='NOMINAL_R'+str(round(r.reserve*100));rc.append(dict(reserve=r.reserve,ac_import_kwh=r.ac_import_solved_kwh,energy_import_kwh=r.energy_import_kwh,strict_adverse_hours=r.adverse_hours,mean_conditional_ens_kwh=rr.loc[name,'mean_ens_kwh'],full_events=rr.loc[name,'fully_served_events'],annual_import_cost_usd_historical=.29*r.ac_import_solved_kwh))
    rc=pd.DataFrame(rc);rb=[]
    for i,j in [(0,1),(0,2),(1,2)]:
        cost_delta=rc.annual_import_cost_usd_historical.iloc[j]-rc.annual_import_cost_usd_historical.iloc[i];benefit=rc.mean_conditional_ens_kwh.iloc[i]-rc.mean_conditional_ens_kwh.iloc[j]
        rb.append(dict(reserve_from=rc.reserve.iloc[i],reserve_to=rc.reserve.iloc[j],annual_energy_cost_increment_usd=cost_delta,mean_conditional_ens_avoided_kwh=benefit,break_even_event_rate_times_voll=cost_delta/benefit if benefit>0 else np.nan))
    files={n:t.to_csv(index=False,lineterminator='\n').encode() for n,t in [('annual_readback.csv',a),('daily_protected.csv',day),('outage_summary.csv',ss),('conductor_cost_headroom.csv',pd.DataFrame(cost)),('reserve_cost_comparison.csv',rc),('reserve_break_even.csv',pd.DataFrame(rb))]}
    files['outage_events.csv.gz']=gzip.compress(ev.to_csv(index=False,lineterminator='\n').encode(),mtime=0)
    require(len(readcsv(gzip.decompress(files['outage_events.csv.gz'])))==len(ev),'event serialized coverage')
    rec=dict(stage='ER53K_CONDITIONAL_RESILIENCE_COST',pipeline=pipeline,source_commit=os.environ.get('ER_NEXT_SOURCE_SHA'),J_signed_files=18,energy_signed_files=7,nominal_D_signed_files=13,annual_intervals=420480,events=len(ev),event_starts=8737,soc_sources=7,annual_trajectories=8,new_AC=0,new_LP=0,output_sha256={k:pub.sha(v) for k,v in files.items()})
    files['receipt.json']=pub.canonical(rec);out=ROOT/'remote-research'/'er53k';out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():(out/n).write_bytes(b)
    prefix=pub.destination('er53k-resilience-cost',pipeline);result={prefix+n:b for n,b in files.items()}
    result[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode='er53k-resilience-cost',pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in result.items()}))
    print('ER53K_RECEIPT '+json.dumps(rec),flush=True);pub.publish_exact('er53k-resilience-cost',prefix,result,pipeline)
if __name__=='__main__':main()
