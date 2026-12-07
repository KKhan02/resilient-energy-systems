"""Independent archived CR03A numerical accounting; no solver calls."""
import hashlib,io,json,zipfile
import numpy as np
import pandas as pd
def sha(b):return hashlib.sha256(b).hexdigest()
def audit_prior(folder,groups,mapping,profiles,pv,territories,devices,pv_only,req):
    receipt_bytes=(folder/"receipt.json").read_bytes()
    req(sha(receipt_bytes)=="bc3910fbcdb68f826d4594df83488cd778bd49134c1c7716ee1ef619068de3c5","CR03A receipt")
    receipt=json.loads(receipt_bytes)
    manifest_bytes=(folder/"publication_manifest.json").read_bytes()
    req(sha(manifest_bytes)=="d7dfc2231a4a2f6c91f9581739edcda6a6c9b440809e670bd2dec10c2052f50b","CR03A manifest")
    manifest=json.loads(manifest_bytes)
    for name,expected in receipt["output_sha256"].items():
        raw=(folder/name).read_bytes()
        req(sha(raw)==expected,"CR03A file "+name)
        key="course_project/results/cr03a_pipeline_3165454978/"+name
        req(manifest["files"][key]=={"sha256":expected,"bytes":len(raw)},"Publication member "+name)
    summary=pd.read_csv(folder/"annual_summary.csv").set_index("case")
    req(len(summary)==36 and summary.index.is_unique,"Archived case coverage")
    audit=[]
    def close(a,b,label,tol=1e-5):
        req(np.allclose(a,b,rtol=0,atol=tol),label)
    for cohort in sorted(summary.cohort.unique()):
        a,territory=cohort.split("_");a0="A0" if a=="SHARED" else a
        ids=groups[a0][territory];d=profiles[[mapping[i] for i in ids]].sum(axis=1)
        cfg=territories[territory];kva=cfg["inverter_operating_kva"];panels=cfg["panels"];port=devices[kva]["battery_continuous_kw"]
        expected=summary[summary.cohort.eq(cohort)]
        with zipfile.ZipFile(folder/(cohort+".zip")) as z:
            req(z.testzip() is None,"Archive CRC "+cohort)
            cm=json.loads(z.read("case_manifest.json"))
            cases=cm["cases"];req(cm["cohort"]==cohort and {x["case"] for x in cases}==set(expected.index),"Archive case set "+cohort)
            good=[x for x in cases if x["status"]=="OPTIMAL_ENERGY_SCREEN_NOT_AC_VALIDATED"]
            names=["case_manifest.json"]+[x["hourly_member"] for x in good]
            req(sorted(z.namelist())==sorted(names),"Archive member set "+cohort)
            for x in cases:
                case=x["case"];s=summary.loc[case];b=int(x["modules"])
                req(x["status"]==s.status and x["house_ids"]==";".join(ids) and x["panels"]==panels and x["inverter_limit_kva"]==kva,"Case identity "+case)
                if x["status"]=="INFEASIBLE_ENERGY_SCREEN":
                    req(b==0,"Unexpected infeasible battery")
                    t,r=pv_only(d,pv,panels,kva)
                    req(t is None and r["status"]==x["status"],"Infeasible classification "+case)
                    for k in ("requested_import_kwh","requested_proxy_violation_hours","requested_peak_pcc_kva","requested_max_import_kw"):close(r[k],x[k],case+" "+k)
                    audit.append({"case":case,"status":x["status"],"verified_hours":8760,"hourly_member":False,"requested_violations":r["requested_proxy_violation_hours"]})
                    continue
                raw=z.read(x["hourly_member"])
                req(sha(raw)==x["hourly_sha256"]==s.hourly_sha256,"Hourly identity "+case)
                t=pd.read_csv(io.BytesIO(raw),parse_dates=["timestamp_lst"]).set_index("timestamp_lst")
                req(len(t)==8760 and t.index.equals(d.index) and np.isfinite(t.to_numpy(float)).all(),"Clock and finite "+case)
                close(t.demand_kw,d,case+" demand");close(t.pv_dc_available_kw,pv*panels*.435,case+" solar")
                columns=["pv_dc_generated_kw","battery_charge_dc_kw","battery_discharge_dc_kw","inverter_ac_kw","grid_import_kw","grid_export_kw","unserved_kw","curtailed_pv_dc_kw"]
                req(t[columns].min().min()>=-1e-7,"Nonnegative flows "+case)
                close(t.unserved_kw,0,case+" ENS")
                close(t.pv_dc_available_kw-t.pv_dc_generated_kw,t.curtailed_pv_dc_kw,case+" spill")
                close(t.inverter_ac_kw+t.grid_import_kw-t.grid_export_kw,t.demand_kw,case+" AC balance")
                close(t.pv_dc_generated_kw+t.battery_discharge_dc_kw-t.battery_charge_dc_kw,t.inverter_ac_kw/.95,case+" DC balance")
                close(t.pcc_q_kvar_proxy,d*np.sqrt(1/.98**2-1),case+" Q")
                close(t.pcc_p_kw,t.grid_import_kw-t.grid_export_kw,case+" PCC P")
                close(t.pcc_kva_proxy,np.hypot(t.pcc_p_kw,t.pcc_q_kvar_proxy),case+" PCC S")
                req(t.pcc_kva_proxy.max()<=kva+1e-5 and t.inverter_ac_kw.max()<=kva+1e-5,"Rating "+case)
                power=min(b*2.24,port)
                req(t.battery_charge_dc_kw.max()<=power+1e-5 and t.battery_discharge_dc_kw.max()<=power*np.sqrt(.95)+1e-5,"Battery port "+case)
                e=t.battery_soc_usable_kwh.to_numpy(float)
                req(e.min()>=b*.229-1e-5 and e.max()<=b*4.325+1e-5,"SOC "+case)
                close(e-np.roll(e,1),np.sqrt(.95)*t.battery_charge_dc_kw-t.battery_discharge_dc_kw/np.sqrt(.95),case+" SOC closure")
                direct=np.minimum(d.to_numpy(float),kva)/.95
                surplus=np.maximum(t.pv_dc_available_kw.to_numpy()-direct,0)
                deficit=np.maximum(direct-t.pv_dc_available_kw.to_numpy(),0)
                req((t.battery_charge_dc_kw.to_numpy()-surplus).max()<=1e-5 and (t.battery_discharge_dc_kw.to_numpy()-deficit).max()<=1e-5,"Surplus/deficit "+case)
                for c1,c2 in (("grid_import_kw","grid_export_kw"),("battery_charge_dc_kw","battery_discharge_dc_kw"),("battery_discharge_dc_kw","grid_export_kw")):close(t[c1]*t[c2],0,case+" "+c1+"/"+c2)
                values={"imports_kwh":t.grid_import_kw.sum(),"exports_kwh":t.grid_export_kw.sum(),"spill_dc_kwh":t.curtailed_pv_dc_kw.sum(),"pv_available_dc_kwh":t.pv_dc_available_kw.sum(),"demand_kwh":t.demand_kw.sum(),"battery_charge_kwh":t.battery_charge_dc_kw.sum(),"battery_discharge_kwh":t.battery_discharge_dc_kw.sum(),"max_pcc_kva":t.pcc_kva_proxy.max(),"self_sufficiency_pct":100*(1-t.grid_import_kw.sum()/t.demand_kw.sum())}
                for k,v in values.items():close(v,x[k],case+" manifest "+k);close(v,s[k],case+" summary "+k)
                close(t.curtailed_pv_dc_kw.sum()+t.grid_export_kw.sum()/.95,s.matched_zero_export_spill_dc_kwh,case+" matched zero export")
                audit.append({"case":case,"status":x["status"],"verified_hours":8760,"hourly_member":True,"hourly_sha256":sha(raw),"imports_kwh":values["imports_kwh"],"exports_kwh":values["exports_kwh"],"efc_physical_window":values["battery_discharge_kwh"]/(4.096*b) if b else 0.})
    req(len(audit)==36 and sum(x["hourly_member"] for x in audit)==33,"Audit coverage")
    return pd.DataFrame(audit),summary
