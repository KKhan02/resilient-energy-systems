"""FA4.5: bounded synthetic grid-only execution I/O and release gate qualification."""
import tempfile,time,traceback
from grid_only import *

def readback(summary,root):
    path=root/summary['archive']
    require(sha(path)==summary['sha256'],'archive hash')
    with np.load(path,allow_pickle=False) as a:
        ok=a['status']=='CONVERGED';bad=~ok
        require(int(ok.sum())==summary['converged'],'status count')
        require(int(bad.sum())==summary['unresolved'],'unresolved count')
        require(len(a['timestamp'])==summary['hours'],'clock coverage')
        require(np.all(a['flags'][bad]==-1),'unknown flags retained')
        require(np.isnan(a['house_ln_v'][bad]).all() and np.isnan(a['primary_complex_va'][bad]).all(),'no imputed results')
        require(np.isfinite(a['house_ln_v'][ok]).all(),'solved house results')
        np.testing.assert_allclose(a['demand_kw'].sum(),summary['scheduled_demand_kwh'],rtol=0,atol=1e-8)
        np.testing.assert_allclose(a['demand_kw'][bad].sum(),summary['unresolved_demand_kwh'],rtol=0,atol=1e-8)
        np.testing.assert_allclose(a['primary_complex_va'][ok].real.sum()/1000,summary['known_import_kwh'],rtol=0,atol=1e-8)
        np.testing.assert_allclose(a['loss_w'][ok].sum()/1000,summary['known_loss_kwh'],rtol=0,atol=1e-8)
        require(np.all(abs(a['balance_kw'][ok])<=.002),'AC balance')
        v=a['voltage_complex_v'];i=a['branch_current_complex_a']
        require(np.isnan(v[:,~a['node_mask']]).all() and np.isnan(i[:,~a['branch_mask']]).all(),'absent conductor mask')
        for k,name in enumerate(a['flag_names']):
            require(int((a['flags'][ok,k]==1).sum())==summary['violation_hours'][str(name)],'flag parity')
        # reconstruct every household LN magnitude from stored complex conductor voltages.
        node_index={str(n):j for j,n in enumerate(a['nodes'])}
        for j,(n,leg) in enumerate(zip(a['house_nodes'],a['house_legs'])):
            ix=node_index[str(n)]
            np.testing.assert_allclose(abs(v[ok,ix,leg]-v[ok,ix,2]),a['house_ln_v'][ok,j],rtol=0,atol=1e-10)
    return True

def main():
    require(not CFG['approval']['annual_science_authorized'],'hold')
    witness=json.loads((HERE/'FA4_4_RECEIPT.json').read_text())
    require(witness['combined']['passed']==110 and witness['combined']['resource']['status']=='PASS','prior gate')
    report,networks,profiles=source_geometry(include_networks=True)
    ref=reference_networks(networks)
    clock=pd.date_range('2000-01-01',periods=6,freq='h')
    t=time.perf_counter();rows=[]
    with tempfile.TemporaryDirectory(prefix='FA45_fixture_') as tmp:
        root=Path(tmp)
        # Test guard before any annual run creates an output directory.
        try:annual(root/'forbidden_annual')
        except ValueError as e:require(str(e)=='ANNUAL SCIENCE HOLD','unexpected release error')
        else:raise AssertionError('annual guard failure')
        require(not (root/'forbidden_annual').exists(),'annual output created')
        for key,n in sorted(ref.items()):
            # These synthetic quantities are not read from original profile values.
            count=len(n['house_terminals'])
            kw=np.array([[p*(1+.1*(j%3)) for j in range(count)] for p in (0.,.05,.15,.25,.1,.2)])
            s=simulate_case(key,n,clock,kw,root,fixture=True)
            require(s['converged']==6 and s['fixture'],'fixture convergence')
            readback(s,root);rows.append(s)
        # Exercise retention of an unresolved state using an explicitly injected
        # solver exception. This is I/O fault injection, not physical nonconvergence.
        key,n=next(iter(sorted(ref.items())))
        calls=[0]
        def injected(kva,edges,loads,source,tap):
            calls[0]+=1
            if calls[0]==2:raise RuntimeError('NONCONVERGED')
            return solve(kva,edges,loads,source,tap)
        adverse=root/'fault';adverse.mkdir()
        s=simulate_case(key,n,clock[:3],np.full((3,len(n['house_terminals'])),.1),adverse,fixture=True,solver=injected)
        require(s['converged']==2 and s['unresolved']==1 and not s['complete'],'failure retention')
        readback(s,adverse)
        # Guard fixture length and fresh path/no overwrite.
        try:simulate_case(key,n,clock,np.full((6,len(n['house_terminals'])),.1),root,fixture=True)
        except ValueError as e:require(str(e)=='no overwrite','overwrite guard')
        else:raise AssertionError('overwrite guard failure')
    receipt=dict(stage='FA4.5_GRID_ONLY_IO_FIXTURE',status='PASS',commit=os.environ.get('CI_COMMIT_SHA','LOCAL'),annual_release=False,
        new_annual_ac=0,new_lp=0,new_annual_dispatch=0,fixture_cases=len(rows),fixture_states=sum(x['hours'] for x in rows),
        injected_failure_fixture_states=3,archive_readbacks=len(rows)+1,guard_checks=2,source_hashes=report['source_hashes'],
        plan_sha256=sha(PLAN),elapsed_fixture_s=time.perf_counter()-t,max_balance_kw=max(x['max_balance_kw'] for x in rows),rows=rows)
    print('FA45_RECEIPT_JSON '+json.dumps(receipt,allow_nan=False),flush=True)

if __name__=='__main__':main()
