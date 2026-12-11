"""Read-only source-to-model hardware proxy screen. No dispatch, AC or LP execution."""
from pathlib import Path
import hashlib,zipfile,io,json,sys,base64,csv
import pandas as pd,numpy as np
B=Path(sys.argv[1]);O=B/'protected_reserve_audit';P=O/'inputs'
old=json.loads(base64.b64decode(next(r['base64'] for r in csv.DictReader(open(B/'course_extended_outages/source_transfer.csv')) if r['name']=='receipt.json')))
new=json.loads((O/'receipt.json').read_text())
orig={'A0_106039':3,'A1_106039':1,'A0_94022':2,'A1_94022':3,'A0_113699':2,'A1_113699':1,'A0_85398':3,'A1_85398':3,'SHARED_92395':3}
rows=[]
for tier,root,archives in [('CR08B',B,old['source_archive_sha256']),('CR08D',P,{k+'.zip':v for k,v in new['archives'].items()})]:
 for name,digest in archives.items():
  raw=(root/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==digest
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   m=json.loads(z.read('case_manifest.json'));co=m['cohort'];cond=m['condition'];geo=m['geometry'];kva=3 if '113699' in co else 5
   for member,h in m['member_sha256'].items():
    if not member.endswith('.csv') or member.endswith('_events.csv'):continue
    raw=z.read(member);assert hashlib.sha256(raw).hexdigest()==h;f=pd.read_csv(io.BytesIO(raw));v=member[:-4];assert len(f)==8760
    mod=orig[co] if tier=='CR08B' and v.startswith('BESS') else (0 if tier=='CR08B' else (2 if co=='A1_113699' else int(v.split('_')[0][1:])))
    panels=0 if v=='GRID_ONLY' else (7 if kva==3 else 12);wp=panels*.435;pvlimit=6.6 if kva==3 else 6.5;port_a=75 if kva==3 else 120;device_kw=3 if kva==3 else 5.376
    # Grid-only has no installed inverter. PV-only GFL quote is distinct; do not infer hybrid compatibility.
    if mod:
     pmodel=min(2.24*(orig[co] if tier=='CR08D' and 'FIXED_PORT' in v else mod),device_kw)
     dc=np.maximum(f.battery_charge_dc_kw.to_numpy(),f.battery_discharge_dc_kw.to_numpy());current=dc/44.8*1000
     charge=f.battery_charge_dc_kw.to_numpy();withdraw=f.battery_store_withdrawal_kw.to_numpy();port_count=int(((charge>pmodel+1e-8)|(withdraw>pmodel+1e-8)).sum());bank_count=int((current>50*mod+1e-6).sum());device_count=int((current>port_a+1e-6).sum());max_current=float(current.max());max_module=float(current.max()/mod)
    else:
     pmodel=0;port_count=int(((f.battery_charge_dc_kw>1e-8)|(f.battery_store_withdrawal_kw>1e-8)).sum());bank_count=device_count=0;max_current=max_module=0
    inverter=np.sqrt(f.inverter_ac_kw.to_numpy()**2+f.inverter_q_kvar.to_numpy()**2);pv=f.pv_dc_available_kw.to_numpy();rows.append(dict(tier=tier,cohort=co,geometry=geo,condition=cond,variant=v,modules=mod,panels=panels,pv_kwp=wp,kva_proxy=kva,member_sha256=h,model_port_kw=pmodel,max_pv_available_kw=pv.max(),pv_nameplate_above_hybrid_candidate_limit=int(wp>pvlimit+1e-8) if mod else '',pv_available_above_model_nameplate_hours=int((pv>wp+1e-8).sum()),max_inverter_apparent_kva=inverter.max(),aggregate_inverter_cap_exceedance_hours=int((inverter>kva+1e-8).sum()),max_battery_dc_current_proxy_A=max_current,max_equal_share_module_current_proxy_A=max_module,bank_50A_per_module_exceedance_hours=bank_count,device_current_proxy_exceedance_hours=device_count,model_port_exceedance_hours=port_count,ac_leg_and_neutral_status='UNRESOLVED',hardware_approval='UNRESOLVED'))
r=pd.DataFrame(rows);assert len(r)==140 and r.tier.value_counts().to_dict()=={'CR08B':100,'CR08D':40};r.to_csv(O/'foundation_hardware_screen.csv',index=False,float_format='%.12g');print(r.groupby(['tier','kva_proxy']).agg(rows=('variant','size'),peak_batt_A=('max_battery_dc_current_proxy_A','max'),peak_module_A=('max_equal_share_module_current_proxy_A','max'),pv_nameplate=('pv_kwp','max'),inverter_peak=('max_inverter_apparent_kva','max'),bank_fails=('bank_50A_per_module_exceedance_hours','sum'),device_fails=('device_current_proxy_exceedance_hours','sum'),port_fails=('model_port_exceedance_hours','sum'),inv_fails=('aggregate_inverter_cap_exceedance_hours','sum'),pv_fails=('pv_available_above_model_nameplate_hours','sum')).to_string());print('sha',hashlib.sha256((O/'foundation_hardware_screen.csv').read_bytes()).hexdigest())
