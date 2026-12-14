"""Conditional nine-year continuous SOC and all-start outage adequacy; no AC or LP."""
import argparse,io,json,os,sys
from pathlib import Path
# Direct script entry must expose the repository namespace before importing readback.
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import numpy as np
import pandas as pd
from er54d_readback import signed,audit_weather
from wp1_overnight import inputs,step,fixtures,npz,stat,CONT_KEYS,near,FLOOR,CAP,ETA,EB,P_MAX,CH_MAX,DIS_MAX
from er53c_chronology import run_year,qualify_step
from case1.workflows import runner_signed_publication_v1 as pub
MODEL='SUN-8K-SG05LP2-US-SM2'
DURATIONS=(24,72,168,336)
def require(ok,msg):
    if not ok: raise ValueError(msg)
def emit(tag,x):
    print(tag+' '+json.dumps(x,allow_nan=False),flush=True)
def demand_map(clock,dm,target):
    c=pd.DatetimeIndex(pd.to_datetime(clock))
    require(len(c)==8760 and c.is_unique and np.isfinite(dm).all() and (dm>=0).all(),'baseline demand')
    lookup={(t.month,t.day,t.hour):float(v) for t,v in zip(c,dm)}
    require(len(lookup)==8760,'calendar template')
    result=np.array([.5*(lookup[2,28,t.hour]+lookup[3,1,t.hour]) if (t.month,t.day)==(2,29) else lookup[t.month,t.day,t.hour] for t in target])
    for y in sorted(set(target.year)):
        take=target.year==y
        expected=dm.sum()+sum(.5*(lookup[2,28,h]+lookup[3,1,h]) for h in range(24)) if pd.Timestamp(y,12,31).is_leap_year else dm.sum()
        near(result[take].sum(),expected)
    return result
def main(source,reserve_int):
    pipeline=pub.gate();reserve=reserve_int/100
    fix=fixtures()+qualify_step()
    clock,pv25,dm25,starts,old=inputs(False)
    key='NOMINAL_R'+str(reserve_int)
    # Exact model and chronology parity with the signed 2025 baseline, not a new science case.
    _,reg=run_year(pv25,dm25,reserve,MODEL,float(starts[key][0]),True)
    near(reg[:,0],starts[key]);near(reg[-1,1],reg[0,0])
    idx=pd.DatetimeIndex(pd.to_datetime(clock))
    near(demand_map(clock,dm25,idx),dm25)
    ss=[]
    for y in (2014,2017,2020):
        files,rec=signed(source+'-'+str(y),True);ss.extend(audit_weather(files,rec))
    resource=pd.concat(ss).sort_index();t=resource.index
    np.testing.assert_array_equal(t.to_numpy(),pd.date_range('2014-01-01','2023-01-01',freq='h',inclusive='left').to_numpy())
    pv=resource.to_numpy();require(len(pv)==78888 and np.isfinite(pv).all() and (pv>=0).all(),'weather population')
    dm=demand_map(clock,dm25,t)
    # Initialize by causal cycling of first available year only; carry SOC across all later years.
    first=t.year==2014;s=CAP*reserve
    for warm in range(1,31):
        end,_=run_year(pv[first],dm[first],reserve,MODEL,s,False)
        if abs(end-s)<=1e-9:break
        s=end
    else: raise ValueError('initial year closure')
    end,a=run_year(pv,dm,reserve,MODEL,s,True)
    before,after,serve,direct,ch,dis,curt,imp=a.T
    near(before[1:],after[:-1]);near(after,before+EB*ch-dis/EB);near(pv,direct+ch+curt);near(serve,ETA*(direct+dis));near(dm,serve+imp)
    require((after>=CAP*reserve-1e-8).all() and (after<=CAP+1e-8).all() and (serve<=P_MAX+1e-8).all() and (ch<=CH_MAX+1e-8).all() and (dis<=DIS_MAX+1e-8).all() and (ch*dis==0).all() and (imp>=-1e-8).all(),'normal bounds')
    timestamp=t.strftime('%Y-%m-%d %H:%M:%S').to_numpy(dtype='U19')
    mode='wp1-history-'+source+'-R'+str(reserve_int)
    out=pub.ROOT/'remote-research'/mode;out.mkdir(parents=True,exist_ok=False)
    files={}
    def save(name,b):files[name]=b;(out/name).write_bytes(b)
    save('chronology.npz',npz(timestamp=timestamp,demand_kw=dm,pv_kw=pv,rows=a,columns=np.array(['soc_start','soc_end','served_ac','direct_dc','charge_dc','discharge_dc','curtail_dc','grid_import'])))
    annual=[]
    for year in range(2014,2023):
        q=t.year==year;x=np.flatnonzero(q);row=dict(source=source,reserve=reserve,year=year,hours=int(q.sum()),demand_kwh=float(dm[q].sum()),pv_dc_kwh=float(pv[q].sum()),grid_import_kwh=float(imp[q].sum()),curtail_dc_kwh=float(curt[q].sum()),self_sufficiency_pct=float(100*serve[q].sum()/dm[q].sum()),soc_start=float(before[x[0]]),soc_end=float(after[x[-1]]),min_soc=float(after[q].min()),battery_discharge_dc_kwh=float(dis[q].sum()),battery_charge_dc_kwh=float(ch[q].sum()))
        annual.append(row);emit('WP1_HISTORY_YEAR',row)
    save('annual.csv',pd.DataFrame(annual).to_csv(index=False,lineterminator='\n').encode())
    # Prefix reuse: every valid start including year boundaries, no end wrapping.
    # Normal SOC uses the uninterrupted chronology; each outage is a counterfactual, independent event.
    n=len(t);ix=np.arange(n);soc=before.copy();ens=np.zeros(n);od=np.zeros(n);un=np.zeros(n);firstbad=np.full(n,-1.);run=np.zeros(n);long=np.zeros(n);summ=[];events=0
    for k in range(1,337):
        n=len(t)+1-k;ix=ix[:n];soc=soc[:n];ens=ens[:n];od=od[:n];un=un[:n];firstbad=firstbad[:n];run=run[:n];long=long[:n]
        d=dm[ix+k-1];sol=pv[ix+k-1]
        soc,service,c,dch,cu=step(soc,sol,d,FLOOR)
        short=np.maximum(0,d-service);bad=short>1e-8
        ens+=short;od+=d;un+=bad;firstbad=np.where((firstbad<0)&bad,k-1,firstbad);run=np.where(bad,run+1,0);long=np.maximum(long,run)
        if k not in DURATIONS:continue
        x=np.column_stack([od,ens,un,firstbad,long,soc]);require(np.isfinite(x).all() and (ens<=od+1e-8).all(),'event bounds')
        save('events_'+str(k)+'.npz',npz(timestamp=timestamp[:n],initial_soc=before[:n],data=x,columns=np.array(CONT_KEYS)))
        events+=n
        for year in ('ALL',*range(2014,2023)):
            q=np.ones(n,bool) if year=='ALL' else t[:n].year==year
            row=dict(source=source,reserve=reserve,duration_h=k,start_year=year,**stat(x[q],CONT_KEYS))
            # CSV retains unavailable conditional first-failure median as blank.
            summ.append(row)
            if year=='ALL':emit('WP1_HISTORY_OUTAGE',{k:(None if isinstance(v,float) and not np.isfinite(v) else v) for k,v in row.items()})
    require(events==314956 and len(annual)==9 and len(summ)==40,'coverage')
    save('outage_summary.csv',pd.DataFrame(summ).to_csv(index=False,lineterminator='\n').encode())
    receipt=dict(stage='WP1_HISTORICAL_CAUSAL_OUTAGE',pipeline=pipeline,source_commit=os.environ['ER_NEXT_SOURCE_SHA'],weather_source=source,reserve=reserve,model=MODEL,normal_hours=len(t),outage_events=events,initial_warmup_years=warm,first_year_closure=True,whole_period_cyclic=False,demand_mapping='2025 month-day-hour; Feb29 average adjacent same hour; added day retained',new_AC=0,new_LP=0,fixture_count=fix,baseline_regression_hours=8760,conditional_ideal_pool=True,output_sha256={k:pub.sha(v) for k,v in files.items()})
    save('receipt.json',pub.canonical(receipt))
    prefix=pub.destination(mode,pipeline);data={prefix+n:b for n,b in files.items()}
    data[prefix+'publication_manifest.json']=pub.canonical(dict(schema='registered_signed_publication_v1',mode=mode,pipeline_id=pipeline,execution_commit=os.environ['CI_COMMIT_SHA'],destination=pub.DESTINATION,new_AC=0,new_LP=0,files={n:dict(bytes=len(b),sha256=pub.sha(b)) for n,b in data.items()}))
    emit('WP1_HISTORY_RECEIPT',receipt);pub.publish_exact(mode,prefix,data,pipeline)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('source',choices=['NASA','NSRDB']);a.add_argument('reserve',type=int,choices=[20,40,60]);x=a.parse_args();main(x.source,x.reserve)
