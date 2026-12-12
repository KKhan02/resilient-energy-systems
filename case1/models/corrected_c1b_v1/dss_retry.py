"""Independent DSS equivalent, explicit convergence diagnostics only."""
import json
from kernel import *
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
    attempts=[]
    # Fresh equivalent circuit, no change to physical inputs. Try Newton first;
    # if strict internal stopping criterion cannot be reached, record the retry.
    for alg,tolerance in [('Newton',1e-10),('Newton',1e-8),('Normal',1e-8)]:
        cmd(f'Set algorithm={alg} maxiterations=1000 tolerance={tolerance} controlmode=off')
        cmd('Solve')
        attempts.append(dict(algorithm=alg,internal_tolerance=tolerance,iterations=dss.Solution.Iterations(),converged=bool(dss.Solution.Converged())))
        if attempts[-1]['converged']:break
    print('ER51_DSS_ATTEMPTS_JSON '+json.dumps(attempts),flush=True)
    require(dss.Solution.Converged(),'DSS nonconvergence: '+str(attempts))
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
