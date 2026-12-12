"""FA4.0 bounded static qualification. No annual AC/LP/dispatch.
Print compact JSON receipt to CI trace; preserve failures by gate.
"""
from kernel import *
import hashlib,traceback,os,sys
from geometry import source_geometry,SNAP,COURSE
import pandas as pd
def near(a,b,rtol=1e-8,atol=1e-10):np.testing.assert_allclose(a,b,rtol=rtol,atol=atol)
def rejected(fn):
    try:fn()
    except (ValueError,RuntimeError,KeyError):return
    raise AssertionError('expected fail-closed rejection')
def gate_a():
    s=source_geometry()
    weather=pd.read_csv(SNAP/'case1/data/NASA_POWER_SanRafael_hourly_2025.csv')
    require(pd.DatetimeIndex(pd.to_datetime(weather.timestamp_lst)).equals(pd.date_range('2025-01-01',periods=8760,freq='h')),'weather chronology')
    require(np.isfinite(weather.drop(columns='timestamp_lst').to_numpy()).all(),'weather finite')
    count=0
    for gauge in ('4','2','1/0'):
        for t in (20,75,90):
            for d in (1,1.25,1.5):aac(gauge,t,d);count+=1
    for n in ('ACSR2','AAC2'):
        for d in (.2,.3,.5):acsr(n,d);count+=1
    for kva,source in [(3,'CENS2015_secondary_proxy'),(3,'proportional_sensitivity'),(5,'GM02_reference')]:
        for b in (.4,.8,1.2):
            z,ex,r=transformer(kva,b,source)
            i=np.array([kva*1000/240,-kva*1000/240])
            near(np.vdot(i,z@i).real,float(r['balanced_copper_W']))
            j=np.array([i[0],0]);near(np.vdot(j,z@j).real,float(r['single_leg_copper_W']))
            near(math.hypot(float(ex['P0_W']),float(ex['Q0_var'])),kva*1000*.025)
            count+=1
    for spu in (.97,1,1.03):
        for tap in (-1,0,1):
            o=solve(5,[],[],spu,tap);near(abs(o['v']['sec'][0]),120*spu/(1+.025*tap));near(o['excitation_w'],30*spu**2);count+=1
    rejected(lambda:aac('999'))
    rejected(lambda:solve(5,[('sec','x',(0,1),np.eye(2),40)],[]))
    rejected(lambda:solve(5,[],[('sec',0,2,float('nan'))]))
    return dict(**s,algebra_cases=count,weather_hours=len(weather),fail_closed_checks=3)
def gate_b():
    # Separate numerical maximizer via dense feasible bracket + golden section
    # independently of the original fixture script's unconstrained-MPP clipping.
    def independent(n,g,t):
        if not n or not g:return 0.
        il,io,rs,rsh,a=CFG['pv_fit'];T=t+273.15;K0=8.617333262145e-5
        il=g/1000*(il+14.22*.0005*(T-298.15))
        io*= (T/298.15)**3*math.exp(1.121/(K0*298.15)-1.121*(1-.0002677*(T-298.15))/(K0*T))
        rsh*=1000/g;a*=T/298.15
        # Parameterize by current, solve terminal voltage directly.
        def v_at(i):
            def q(v):return il-i-io*np.expm1((v+i*rs)/a)-(v+i*rs)/rsh
            return brentq(q,-100,100)
        voc=v_at(0);isc=brentq(lambda i:v_at(i),0,il)
        require(n*voc<500 and isc<=22,'absolute PV bound')
        vlo=150/n;vhi=min(425/n,voc)
        if vhi<=vlo or n*voc<125:return 0.
        def i_at(v):return brentq(lambda i:v_at(i)-v,0,isc+1e-9) if v<voc else 0.
        lo=i_at(vhi);hi=min(13.,i_at(vlo))
        if hi<lo:return 0.
        ans=minimize_scalar(lambda i:-n*i*v_at(i)/1000,bounds=(lo,hi),method='bounded',options={'xatol':1e-12})
        return max(-ans.fun,n*lo*v_at(lo)/1000,n*hi*v_at(hi)/1000)
    rows=table('FA2_13_STATIC_IV_FIXTURES.csv');strings=[(6,6),(5,7),(4,8),(12,0),(7,0),(3,4),(1,6),(2,5)]
    names=['6plus6','5plus7','4plus8','12series','7series','3plus4','1plus6','2plus5']
    errors=[];ind_errors=[]
    for row in rows:
        g,t=float(row['irradiance_w_m2']),float(row['cell_temp_c'])
        for key,(a,b) in zip(names,strings):
            expected=float(row[key+'_dc_kw']);actual=tracker(a,g,t)+tracker(b,g,t)
            other=independent(a,g,t)+independent(b,g,t)
            errors.append(abs(actual-expected));ind_errors.append(abs(actual-other))
    require(len(errors)==40,'PV fixture count')
    require(max(errors)<=CFG['tolerances']['pv_fixture_kw'],'published fixture mismatch '+str(max(errors)))
    require(max(ind_errors)<=5e-7,'independent IV mismatch')
    v,i,vm,im,_=iv(800,45);power=vm*im
    p_err=100*(power/325-1);v_err=100*(vm/30.15-1)
    def pm(t):
        _,_,v,i,_=iv(1000,t);return v*i
    gamma=100*(pm(25.01)-pm(24.99))/(.02*pm(25))
    require(abs(p_err)<=3 and abs(v_err)<=4 and abs(gamma+.29)<=.05,'PV holdout')
    require(tracker(7,0,25)==0 and tracker(4,800,45)==0,'zero/no tracking')
    require(12*39.33*1.03*(1-.0023*(10-25))>500,'cold design witness')
    after=dc_step(5,2,5,3,1,0,1.9,0);near(after,5+math.sqrt(.95))
    after2=dc_step(5,2,after,0,0,1,.95,0);near(after2,after-1/math.sqrt(.95))
    rejected(lambda:dc_step(3,2,5,0,1,0,0,0))
    rejected(lambda:dc_step(5,1,1.024,0,0,1,.95,0))
    rejected(lambda:dc_step(3,2,5,4,3.1,0,.855,0))
    rejected(lambda:dc_step(5,1,3,2,1,1,1.9,0))
    return dict(fixtures=40,max_published_error_kw=max(errors),max_independent_error_kw=max(ind_errors),noct_power_w=power,noct_power_error_pct=p_err,noct_vmp_error_pct=v_err,gamma_pct_per_c=gamma,dc_fail_closed=4)
def dss_result(kva,edges,loads,spu,tap):
    import opendssdirect as dss
    dss.Basic.ClearAll()
    def cmd(s):dss.Text.Command(s)
    def mat(a):return '['+' | '.join(' '.join(format(float(x),'.16g') for x in a[i,:i+1]) for i in range(len(a)))+']'
    E=120*spu/(1+.025*tap)
    cmd(f'New Circuit.fixture phases=1 bus1=ideal.1 bus2=ideal.0 basekv={E/1000:.15g} pu=1 angle=0 frequency=60 r1=1e-9 x1=1e-9 r0=1e-9 x0=1e-9')
    cmd(f'New Vsource.second phases=1 bus1=ideal.2 bus2=ideal.0 basekv={E/1000:.15g} pu=1 angle=180 frequency=60 r1=1e-9 x1=1e-9 r0=1e-9 x0=1e-9')
    zt,_,_=transformer(kva)
    def line(name,b1,b2,z):
        n=len(z);cmd(f'New LineCode.{name} nphases={n} basefreq=60 units=km rmatrix={mat(z.real)} xmatrix={mat(z.imag)} cmatrix={mat(np.zeros((n,n)))}')
        cmd(f'New Line.{name} phases={n} bus1={b1} bus2={b2} linecode={name} length=1 units=km')
    line('coil','ideal.1.2','sec.1.2',zt)
    busmap={'sec':'sec'}
    def node(n,j):return 0 if n=='sec' and j==2 else j+1
    def bus(n,ids):return busmap[n]+''.join('.'+str(node(n,j)) for j in ids)
    lineinfo=[]
    for i,(par,ch,ids,z,cap) in enumerate(edges):
        busmap[ch]='b'+str(i)
        name='e'+str(i);line(name,bus(par,ids),bus(ch,ids),z);lineinfo.append((name,ch,ids))
    for k,(n,a,b,s) in enumerate(loads):
        if abs(s)<1e-14:continue
        kv=.24 if {a,b}=={0,1} else .12
        cmd(f'New Load.l{k} phases=1 bus1={bus(n,(a,b))} conn=wye model=1 kV={kv} kW={s.real/1000:.16g} kvar={s.imag/1000:.16g} vminpu=.01 vmaxpu=2')
    cmd('Set voltagebases=[0.24]')
    cmd('Set maxiterations=200 tolerance=1e-10 controlmode=off')
    cmd('Solve')
    require(dss.Solution.Converged(),'DSS nonconvergence')
    volts={}
    for n in busmap:
        dss.Circuit.SetActiveBus(busmap[n]);vv=np.asarray(dss.Bus.Voltages());vv=vv[::2]+1j*vv[1::2]
        nd=dict(zip(dss.Bus.Nodes(),vv));volts[n]=np.array([nd.get(node(n,j),0j) for j in range(3)])
    def line_read(name,n):
        dss.Circuit.SetActiveElement('Line.'+name)
        arr=np.asarray(dss.CktElement.Currents());arr=arr[::2]+1j*arr[1::2]
        return arr[:n],float(dss.CktElement.Losses()[0])
    rooti,copper=line_read('coil',2);branch={};loss=0
    for name,ch,ids in lineinfo:
        i,w=line_read(name,len(ids));branch[ch]=i;loss+=w
    return volts,rooti,branch,copper,loss
def gate_c():
    import opendssdirect as dss
    require(dss.__version__=='0.9.4','DSS version '+dss.__version__)
    trunk=[('sec','far',(0,1,2),aac('4')*.08,75)]
    full=trunk+[('far','house',(0,2),service()*.025,40)]
    cases=[
    ('no_load',5,[],[],1,0),
    ('balanced_rated',5,[],[('sec',0,2,2400+0j),('sec',1,2,2400+0j)],1,0),
    ('one_leg',3,trunk,[('far',0,2,900+180j)],1,0),
    ('unequal_legs',5,trunk,[('far',0,2,1200+200j),('far',1,2,500+80j)],1,0),
    ('reverse_LL',5,trunk,[('far',0,1,-2500+0j)],1,0),
    ('service_drop',5,full,[('house',0,2,600+120j),('far',1,2,700+100j)],1,0),
    ('tap_low',5,trunk,[('far',0,2,500+0j)],.97,1),
    ('tap_high',5,trunk,[('far',1,2,500+0j)],1.03,-1),
    ('winding_overload',3,[],[('sec',0,2,1800+0j),('sec',1,2,200+0j)],1,0),
    ('zero_export_witness',5,trunk,[('far',0,2,500+0j),('far',1,2,500+0j),('far',0,1,-900+0j)],1,0)]
    results=[]
    for name,kva,edges,loads,spu,tap in cases:
        o=solve(kva,edges,loads,spu,tap)
        v,ir,br,copper,line=dss_result(kva,edges,loads,spu,tap)
        vv=[];aa=[]
        nodes={'sec':(0,1,2)}|{ch:ids for _,ch,ids,_,_ in edges}
        for n,ids in nodes.items():
            for j in ids:
                if j==2:continue
                a=o['v'][n][j]-o['v'][n][2];b=v[n][j]-v[n][2]
                vv.append(abs(abs(a)-abs(b)));aa.append(abs(np.angle(a/b,deg=True)))
            if set(ids)=={0,1,2}:
                a=o['v'][n][0]-o['v'][n][1];b=v[n][0]-v[n][1]
                vv.append(abs(abs(a)-abs(b)));aa.append(abs(np.angle(a/b,deg=True)))
        currents=[(o['root_i'][:2],ir)]
        for _,ch,ids,_,_ in edges:currents.append((o['branch'][ch][list(ids)],br[ch]))
        ie=max(float(np.max(abs(a-b))) for a,b in currents)
        for a,b in currents:require(np.all(abs(a-b)<=np.maximum(.01,.001*abs(b))),'DSS current '+name)
        le=abs(o['coil_w']+o['line_w']-copper-line)
        require(max(vv)<=.12 and max(aa)<=.05 and le<=max(.5,.005*abs(copper+line)) and abs(o['p_balance_w'])<=2,'DSS voltage/loss/balance '+name)
        limit=kva*1000/240
        if abs(max(abs(ir))-limit)>.01:require(('HALF_WINDING' in o['violations'])==(max(abs(ir))>limit),'winding classification')
        if name=='winding_overload':require('HALF_WINDING' in o['violations'] and sum(s.real for _,_,_,s in loads)<kva*1000,'imbalance witness')
        results.append(dict(case=name,max_v_error_v=max(vv),max_angle_deg=max(aa),max_i_error_a=ie,loss_error_w=le,balance_w=o['p_balance_w'],violations=o['violations']))
    require(not inverter_limit(5,220,4800,0,True) and inverter_limit(5,240,4800,0,True),'voltage dependent cap')
    require(not inverter_limit(5,240,0,100,False),'night Q')
    return dict(dss_version=dss.__version__,equivalent='independent DSS linecode coil equivalent; primary excitation checked algebraically, not native transformer',cases=results)
def main():
    require(not CFG['approval']['annual_science_authorized'],'annual hold required')
    results={}
    for name,fn in [('A',gate_a),('B',gate_b),('C',gate_c)]:
        try:results[name]={'status':'PASS','result':fn()}
        except Exception as e:
            traceback.print_exc();results[name]={'status':'FAIL','error':str(e)}
    receipt=dict(stage='FA4.0_STATIC_FIXTURE_ONLY',commit=os.environ.get('CI_COMMIT_SHA','LOCAL'),new_annual_ac=0,new_lp=0,new_annual_dispatch=0,annual_release=False,gates=results)
    print('FA4_RECEIPT_JSON '+json.dumps(receipt,allow_nan=False),flush=True)
    return 0 if all(x['status']=='PASS' for x in results.values()) else 1
if __name__=='__main__':sys.exit(main())
