"""Independent stored annual archive audit: no new AC or dispatch generation."""
from pathlib import Path
import io,json,math,zipfile,hashlib
import numpy as np
import pandas as pd
from causal_cr05 import Hardware,ETA_INV,ETA_BAT
CLOCK=pd.date_range("2025-01-01",periods=8760,freq="h")
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def close(a,b,tol,msg):
    a=np.asarray(a,dtype=float);b=np.asarray(b,dtype=float)
    req(np.isfinite(a).all() and np.isfinite(b).all() and np.max(np.abs(a-b))<=tol,msg)
def audit(folder,summary,plan,hist,mapping,profiles,pv,archive_names):
    records=[]
    req(not summary.duplicated(["cohort","geometry","condition","variant"]).any(),"Duplicate summary")
    for archive in archive_names:
        with zipfile.ZipFile(folder/archive) as z:
            req(z.testzip() is None,"CRC "+archive)
            cm=json.loads(z.read("case_manifest.json"))
            req(cm["plan_sha256"]=="d63d476c37b2bebc0b88cb035f5dc4f56d1923ef7531228494a281fde0615a98","Plan hash")
            sel=next(x for x in plan["cases"] if (x["cohort"],x["geometry"])==(cm["cohort"],cm["geometry"]))
            cond=next(x for x in plan["conditions"] if x["name"]==cm["condition"])
            assign=sel["assignment"] if sel["assignment"]!="SHARED" else "A0"
            ids=sel["house_ids"];req(ids==hist["groups"][assign][sel["territory"]],"Source household membership")
            d=np.sum([profiles[mapping[i]].to_numpy(float) for i in ids],axis=0)
            av=pv.to_numpy(float)*sel["panels"]*.435
            expected={x["name"]+".csv" for x in plan["variants"]}
            req(set(cm["member_sha256"])==expected and set(z.namelist())==expected|{"case_manifest.json"} and len(z.namelist())==6,"Member set")
            for variant in plan["variants"]:
                name=variant["name"];member=name+".csv";raw=z.read(member)
                req(sha(raw)==cm["member_sha256"][member],"Member hash")
                f=pd.read_csv(io.BytesIO(raw))
                s=summary[(summary.cohort==cm["cohort"])&(summary.geometry==cm["geometry"])&(summary.condition==cm["condition"])&(summary.variant==name)]
                req(len(s)==1,"Summary identity");s=s.iloc[0]
                req(len(f)==8760 and np.array_equal(f.hour_index,np.arange(8760)) and pd.DatetimeIndex(pd.to_datetime(f.timestamp_lst)).equals(CLOCK),"Clock")
                bess=name.startswith("BESS");grid=name=="GRID_ONLY";hw=Hardware(sel["modules"] if bess else 0,sel["kva"])
                req(int(s.modules)==hw.modules and int(s.kva)==hw.kva and int(s.panels)==(0 if grid else hw.panels) and s.policy==variant["policy"],"Hardware/policy identity")
                def a(k):return f[k].to_numpy(float)
                start=a("soc_start_kwh");end=a("soc_end_kwh");ch=a("battery_charge_dc_kw");use=a("battery_store_withdrawal_kw");dis=a("battery_discharge_dc_kw");inv=a("inverter_ac_kw");g=a("pv_dc_available_kw");I=a("grid_import_kw");E=a("grid_export_kw");spill=a("curtailed_pv_dc_kw")
                close(a("demand_kw"),d,1e-8,"Frozen demand")
                close(g,np.zeros(8760) if grid else av,1e-8,"Frozen PV")
                close(start,np.roll(end,1),1e-8,"Cyclic SOC")
                close(end-start,ch*ETA_BAT-use,1e-8,"SOC accounting")
                close(dis,use*ETA_BAT,1e-8,"DC discharge")
                close(g+dis-ch-spill,inv/ETA_INV,1e-8,"DC balance")
                close(inv+I-E,d,1e-8,"AC proxy balance")
                close(a("unserved_kw"),np.zeros(8760),1e-8,"Grid ENS")
                req(np.min(start)>=hw.floor-1e-8 and np.max(start)<=hw.maximum+1e-8 and np.min(end)>=hw.floor-1e-8 and np.max(end)<=hw.maximum+1e-8,"SOC limits")
                if bess:
                    close(a("physical_soc_pct"),100*(end+hw.modules*(5.12-4.325))/(hw.modules*5.12),1e-8,"Physical SOC")
                    if sel["selected_mode"]=="HOLD":req(end.min()>=hw.reserve(sel["selected_reserve_pct"]/100)-1e-8,"Hold floor")
                else:req(f.physical_soc_pct.isna().all(),"No battery SOC")
                for arr in (ch,use,dis,inv,g,I,E,spill):req(np.isfinite(arr).all() and arr.min()>=-1e-8,"Nonnegative")
                req(max(ch.max(),use.max())<=hw.port+1e-8 and inv.max()<=hw.kva+1e-8,"Port and inverter")
                req(not ((ch>1e-8)&(use>1e-8)).any() and not ((E>1e-8)&(dis>1e-8)).any() and not ((I>1e-8)&(E>1e-8)).any(),"Exclusive flow")
                req(np.max(ch-np.maximum(g-a("direct_pv_ac_kw")/ETA_INV,0))<=1e-8,"No grid charge")
                good=f.status.eq("CONVERGED");req(f.status.isin(["CONVERGED","AC_FAILURE"]).all(),"Status")
                fields=("pcc_p_kw","pcc_q_kvar","pcc_import_kw","pcc_export_kw","loss_kw","q_loss_kvar","p_balance_residual_kw","q_balance_residual_kvar","household_min_pu","household_max_pu","lv_min_pu","lv_max_pu","all_bus_min_pu","all_bus_max_pu","trafo_pct","line_pct","inverter_q_kvar")
                req(f.loc[~good,list(fields)].isna().all().all(),"Missing failed metrics")
                q=f.loc[good]
                if len(q):
                    req(np.isfinite(q[list(fields)].to_numpy(float)).all(),"Finite AC")
                    P=q.pcc_p_kw.to_numpy(float);Q=q.pcc_q_kvar.to_numpy(float);load=q.demand_kw.to_numpy(float)
                    close(q.pcc_import_kw,np.maximum(P,0),1e-8,"PCC import")
                    close(q.pcc_export_kw,np.maximum(-P,0),1e-8,"PCC export")
                    pr=P-load+q.inverter_ac_kw.to_numpy(float)-q.loss_kw.to_numpy(float)
                    qr=Q-load*math.tan(math.acos(cond["pf"]))-q.q_loss_kvar.to_numpy(float)
                    close(pr,q.p_balance_residual_kw,1e-8,"P residual")
                    close(qr,q.q_balance_residual_kvar,1e-8,"Q residual")
                    req(np.max(np.abs(pr))<.002 and np.max(np.abs(qr))<.002 and q.loss_kw.min()>=-1e-8,"AC tolerance")
                    close(q.inverter_q_kvar,np.zeros(len(q)),1e-8,"Q off")
                    req((q.household_min_pu>=q.lv_min_pu-1e-10).all() and (q.lv_min_pu>=q.all_bus_min_pu-1e-10).all() and (q.household_max_pu<=q.lv_max_pu+1e-10).all() and (q.lv_max_pu<=q.all_bus_max_pu+1e-10).all(),"Voltage nesting")
                v=good & f.all_bus_min_pu.ge(.95-1e-6)&f.all_bus_max_pu.le(1.05+1e-6)
                th=good & f.trafo_pct.le(100+1e-4)&f.line_pct.le(100+1e-4)
                expfail=good & f.pcc_export_kw.gt(1e-6) if variant["policy"]!="SURPLUS_EXPORT" else pd.Series(False,index=f.index)
                ok=v&th&~expfail
                req(np.array_equal(ok,f.hard_feasible) and np.array_equal(expfail,f.actual_export_violation),"Hard flags")
                req(int(s.hours)==8760 and int(s.converged)==int(good.sum()) and int(s.failed)==int((~ok).sum()) and int(s.actual_export_violations)==int(expfail.sum()) and bool(s.annual_feasible)==bool(ok.all()) and bool(s.pcc_totals_complete)==bool(good.all()),"Summary status")
                for k,field in (("demand_kwh","demand_kw"),("pv_dc_kwh","pv_dc_available_kw"),("scalar_import_kwh","grid_import_kw"),("scalar_export_kwh","grid_export_kw"),("curtailed_pv_dc_kwh","curtailed_pv_dc_kw"),("battery_store_withdrawal_kwh","battery_store_withdrawal_kw")):close([s[k]],[f[field].sum()],1e-6,"Summary "+k)
                for k,field in (("pcc_import_kwh","pcc_import_kw"),("pcc_export_kwh","pcc_export_kw"),("loss_kwh","loss_kw"),("q_loss_kvarh","q_loss_kvar")):
                    if len(q):close([s[k]],[q[field].sum()],1e-6,"Summary "+k)
                    else:req(pd.isna(s[k]),"Unavailable summary")
                for k,field,func in (("household_min_pu","household_min_pu","min"),("lv_min_pu","lv_min_pu","min"),("all_bus_min_pu","all_bus_min_pu","min"),("all_bus_max_pu","all_bus_max_pu","max"),("peak_trafo_pct","trafo_pct","max"),("peak_line_pct","line_pct","max")):
                    if len(q):close([s[k]],[getattr(q[field],func)()],1e-8,"Summary "+k)
                    else:req(pd.isna(s[k]),"Unavailable summary")
                records.append(dict(cohort=cm["cohort"],geometry=cm["geometry"],condition=cm["condition"],variant=name,member_sha256=sha(raw),hours=8760,converged=int(good.sum()),failed=int((~ok).sum()),max_abs_p_residual_kw=float(q.p_balance_residual_kw.abs().max()) if len(q) else None,max_abs_q_residual_kvar=float(q.q_balance_residual_kvar.abs().max()) if len(q) else None,status="PASS_STORED_HOURLY_AUDIT"))
    req(len(records)==len(summary),"Archive/summary coverage")
    return pd.DataFrame(records)
