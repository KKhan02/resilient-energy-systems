"""Offline CR08B raw audit. No power-flow or dispatch generation. Python/pandas/numpy only."""
import argparse, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
EXPECTED = {
'A1_113699_REFERENCE.zip':'3a19aef5c50fd0fd1ba9d3aa7fccb14d1ad5920d5a8fbb6e63e46b7c91d1478d',
'A1_113699_SEVERE.zip':'169ff500b2b42f8163e98f63e79b1e4eb1d65d4c3c7faed6271e480239ce570b',
'A0_106039_mapped_REFERENCE.zip':'96213bf9f87f7b001181c234ab6a8fc84048dd66f8a1d6b92080b39dc9c11829',
'A0_106039_mapped_SEVERE.zip':'9fde4b748456a14f86d9256cc270ec2874adf6fbdadf720438458ce4397412a9',
'A1_106039_mapped_REFERENCE.zip':'72a843734d8073caf3da84bfc8842291ed892e76053c4c2c9e9a7b88caa90bac',
'A1_106039_mapped_SEVERE.zip':'b1f55ff52e57c72c7ae92ba9d184a28df36b866183bbaea51d6bb0645058c74a',
'A0_94022_mapped_REFERENCE.zip':'2081be7cf27558c0b939ef504e477702295a486d8bbaa9054b54c6f78661d36b',
'A0_94022_mapped_SEVERE.zip':'a09bc09f3252866d827483f1cdaa8f0101318a749a89c105f39f4c0b6bdf6097',
'A1_94022_mapped_REFERENCE.zip':'9fe701b8cdb33839e025c4f04d2670d16573c86b72a2a6f7bfa27d86a9c8f9b6',
'A1_94022_mapped_SEVERE.zip':'07cd67ea273dae9c7bc3ebaba3c3f1fc6bdc1b3c5b2c3fa9dce9947cad210973',
'A0_85398_mapped_REFERENCE.zip':'4fc9a791c4cf2a6b1288652e6facdebff16743b148dc95996a707aa14786f22b',
'A0_85398_mapped_SEVERE.zip':'de768634c9f026c667f8048073adccbdd3b55e8fae29bffb390801167b0811ad',
'A1_85398_mapped_REFERENCE.zip':'2147aa79f4e5409096b5b39a78197ba82a19d106eb33a8f1f39598f9e6af9281',
'A1_85398_mapped_SEVERE.zip':'b5b29e46ec31a0243619441fae8b8e6c4fa7d205b05a42a4035edd0681ee87f9',
'SHARED_92395_mst_REFERENCE.zip':'ce5a35e80fd16823ea0bb6bf97089dfa80c7a674bcfcd15d2f0a7fd10d85fd7d',
'SHARED_92395_mst_SEVERE.zip':'47bf3869debf13645eb60d91fc9c049964393c5f578ccbc80ae2d618d4450fae',
'SHARED_92395_star_REFERENCE.zip':'1cea6b40998657a054f1be8797a501e384e432a5ea4cdb318681978fc17c0978',
'SHARED_92395_star_SEVERE.zip':'4cc8236520ddb1dec48b95bcec84a349e6dfd10f8d39194798e21188a9f8a2c9',
'A0_113699_mapped_REFERENCE.zip':'73b5fab6b4b33f513eb4a70e7cf46d497116d32f73c992adb20f71ed74f34d40',
'A0_113699_mapped_SEVERE.zip':'f91e10d207efb0794539f8db571786c33c3a7274c79808327103cb349fd11ae0'}
VARIANTS={'GRID_ONLY','PV_ONLY_EXPORT','PV_ONLY_ZERO','BESS_EXPORT','BESS_ZERO'}
PLAN='d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98'
def require(test,msg):
    if not test: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def main(indir,outdir):
    outdir.mkdir(parents=True,exist_ok=True)
    rows=[]; clock=pd.date_range('2025-01-01',periods=8760,freq='h'); eta_b=np.sqrt(.95); eta_inv=.95
    for name,digest in sorted(EXPECTED.items()):
        data=(indir/name).read_bytes(); require(sha(data)==digest,name+' outer hash')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(z.testzip() is None,name+' CRC'); m=json.loads(z.read('case_manifest.json'))
            require(m['plan_sha256']==PLAN,name+' plan')
            require(set(z.namelist())=={v+'.csv' for v in VARIANTS}|{'case_manifest.json'} and len(z.namelist())==6,name+' members')
            for v in sorted(VARIANTS):
                b=z.read(v+'.csv'); require(sha(b)==m['member_sha256'][v+'.csv'],name+' inner hash')
                f=pd.read_csv(io.BytesIO(b)); key=(m['cohort'],m['geometry'],m['condition'],v)
                require(len(f)==8760 and np.array_equal(f.hour_index,np.arange(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp_lst)).equals(clock),str(key)+' clock')
                require(f.status.eq('CONVERGED').all(),str(key)+' convergence')
                def a(k):
                    x=f[k].to_numpy(float); require(np.isfinite(x).all(),str(key)+' nonfinite '+k);return x
                d=a('demand_kw'); g=a('pv_dc_available_kw'); s=a('soc_start_kwh'); e=a('soc_end_kwh'); ch=a('battery_charge_dc_kw'); w=a('battery_store_withdrawal_kw'); dis=a('battery_discharge_dc_kw'); inv=a('inverter_ac_kw'); spill=a('curtailed_pv_dc_kw'); I=a('grid_import_kw'); E=a('grid_export_kw'); p=a('pcc_p_kw'); q=a('pcc_q_kvar'); loss=a('loss_kw'); qloss=a('q_loss_kvar'); lo=a('all_bus_min_pu'); hi=a('all_bus_max_pu'); t=a('trafo_pct'); line=a('line_pct'); pf=.98 if key[2]=='REFERENCE' else .95
                residuals={'soc':e-s-ch*eta_b+w,'cyclic':s-np.roll(e,1),'discharge':dis-w*eta_b,'dc':g+dis-ch-spill-inv/eta_inv,'proxy':inv+I-E-d,'p':p-d+inv-loss,'q':q-d*np.tan(np.arccos(pf))-qloss,'pcc_imp':a('pcc_import_kw')-np.maximum(p,0),'pcc_exp':a('pcc_export_kw')-np.maximum(-p,0)}
                maxima={k:float(np.abs(x).max()) for k,x in residuals.items()}
                require(all(x<= (0.002 if k in ('p','q') else 1e-8) for k,x in maxima.items()),str(key)+' residual '+str(maxima))
                require(not np.any((ch>1e-8)&(w>1e-8)) and not np.any((E>1e-8)&(dis>1e-8)) and not np.any((I>1e-8)&(E>1e-8)),str(key)+' flow exclusivity')
                require(np.max(ch-np.maximum(g-a('direct_pv_ac_kw')/eta_inv,0))<=1e-8,str(key)+' grid charge')
                export=(p < -1e-6) if not v.endswith('_EXPORT') else np.zeros(len(f),bool)
                hard=(lo<.95-1e-6)|(hi>1.05+1e-6)|(t>100+1e-4)|(line>100+1e-4)|export
                require(np.array_equal(~hard,f.hard_feasible.to_numpy(bool)) and np.array_equal(export,f.actual_export_violation.to_numpy(bool)),str(key)+' hard flags')
                row=dict(zip(('cohort','geometry','condition','variant'),key));row.update(archive=name,member_sha256=sha(b),hours=len(f),converged=len(f),failed=int(hard.sum()),annual_feasible=not hard.any(),demand_kwh=d.sum(),pv_dc_kwh=g.sum(),pcc_import_kwh=np.maximum(p,0).sum(),pcc_export_kwh=np.maximum(-p,0).sum(),loss_kwh=loss.sum(),peak_trafo_pct=t.max(),all_bus_min_pu=lo.min(),all_bus_max_pu=hi.max(),peak_line_pct=line.max(),**{'max_'+k:val for k,val in maxima.items()})
                # Strict raw alternative thresholds (no tolerance). Original hard flag is separately reproduced.
                for x in (80,90,95,100,110): row['trafo_gt_'+str(x)]=int((t>x).sum())
                for x in (90,93,95,97): row['vmin_lt_'+str(x)]=int((lo<x/100).sum())
                for x in (103,105,110): row['vmax_gt_'+str(x)]=int((hi>x/100).sum())
                row['strict_original_union']=int(((lo<.95)|(hi>1.05)|(t>100)|(line>100)|export).sum())
                rows.append(row)
    df=pd.DataFrame(rows).sort_values(['cohort','geometry','condition','variant']);require(len(df)==100 and not df.duplicated(['cohort','geometry','condition','variant']).any(),'scope');require(df.hours.sum()==876000 and df.failed.sum()==3447 and df.annual_feasible.sum()==50,'published aggregate parity')
    df.to_csv(outdir/'independent_hourly_audit.csv',index=False)
    threshold=['cohort','geometry','condition','variant','failed','strict_original_union']+[c for c in df if c.startswith(('trafo_gt_','vmin_lt_','vmax_gt_'))]
    df[threshold].to_csv(outdir/'hourly_threshold_counts.csv',index=False)
    print(json.dumps({'archives':len(EXPECTED),'trajectories':len(df),'hours':int(df.hours.sum()),'failed':int(df.failed.sum()),'feasible':int(df.annual_feasible.sum()),'strict_original_union':int(df.strict_original_union.sum()),'max_residuals':{k:float(df[k].max()) for k in df if k.startswith('max_')},'threshold_sums':{k:int(df[k].sum()) for k in threshold[4:]}},indent=2))
    print(df.query("variant=='BESS_EXPORT'")[threshold].to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive_directory',type=Path);p.add_argument('output_directory',type=Path);args=p.parse_args();main(args.archive_directory,args.output_directory)
