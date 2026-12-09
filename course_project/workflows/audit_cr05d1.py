"""Read back CR05D1 published raw evidence before further AC evaluation."""
import io, json, zipfile
import numpy as np
import pandas as pd
from diagnose_cr05c2a import checked, req, close, CLOCK
from publish_cr05d1 import ROOT, sha
COURSE=ROOT/"course_project"
def audit_pilot(out):
    folder=COURSE/"results/cr05d1_pipeline_3174910743"
    receipt=checked(folder,"0a05675016fd85a86b6754a51598d1845d96035a60c63bbcf3a00c02f16e8be0","a7003e1f5bbd2844da299040b2a5ce262a024b8bf2c48d91f220df1fb4fd213a")
    req(receipt["annual_policy_rows"]==175200 and receipt["outage_readback_rows"]==698960 and receipt["new_AC"]==5761 and receipt["new_LP"]==0,"Pilot receipt")
    ev=pd.read_csv(folder/"outage_readback.csv")
    orig=pd.read_csv(COURSE/"results/cr06b_pipeline_3174857931/summary.csv")
    keys=["cohort","geometry","condition","reserve_pct","mode","policy"]
    a=ev.merge(orig,on=keys,validate="one_to_one")
    req(len(a)==160 and len(ev)==len(orig)==160 and a.status.eq("PASS").all() and a.rows.eq(8737).all() and a.member_sha256.eq(a.event_member_sha256).all(),"Outage audit linkage")
    summary=pd.read_csv(folder/"summary.csv")
    req(len(summary)==20 and not summary.duplicated(["cohort","condition","reserve_pct","mode","policy"]).any(),"Pilot summary scope")
    source=COURSE/"results/cr05c2c_pipeline_3174510140"
    audit=[];total=0
    for condition,g in summary.groupby("condition"):
        with zipfile.ZipFile(folder/("A0_94022_"+condition+".zip")) as z, zipfile.ZipFile(source/("A0_94022_"+condition+".zip")) as src:
            m=json.loads(z.read("case_manifest.json"));sm=json.loads(src.read("case_manifest.json"))
            names={f"R{x.reserve_pct}_{x.mode}_{x.policy}.csv" for x in g.itertuples(index=False)}
            req(len(names)==10 and set(m["member_sha256"])==names and set(z.namelist())==names|{"case_manifest.json"} and z.testzip() is None,"Pilot archive scope")
            req(m["cohort"]=="A0_94022" and m["condition"]==condition,"Pilot archive identity")
            for x in g.itertuples(index=False):
                tag=f"R{x.reserve_pct}_{x.mode}_{x.policy}";name=tag+".csv"
                b=z.read(name);sb=src.read(tag+"_annual.csv")
                import hashlib
                req(hashlib.sha256(b).hexdigest()==m["member_sha256"][name] and hashlib.sha256(sb).hexdigest()==sm["member_sha256"][tag+"_annual.csv"],"Inner digest")
                f=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]);e=pd.read_csv(io.BytesIO(sb),parse_dates=["timestamp_lst"])
                req(len(f)==len(e)==8760 and pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK) and pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK) and np.array_equal(f.hour_index,np.arange(8760)),"Clock")
                close(f.pv_dc_kw,e.pv_dc_available_kw,"PV");close(f.inverter_kw,e.inverter_ac_kw,"Inverter P")
                req(f.inverter_kw.between(0,5+1e-8).all() and f.status.eq("CONVERGED").all() and f.ok.isin([True,False]).all(),"AC rows")
                metrics=["lv_min_pu","lv_max_pu","max_trafo_pct","max_line_pct","loss_kw"]
                req(np.isfinite(f[metrics].to_numpy(float)).all() and (f.lv_min_pu<=f.lv_max_pu).all(),"Finite metrics")
                hard=(f.lv_min_pu>=.95-1e-6)&(f.lv_max_pu<=1.05+1e-6)&(f.max_trafo_pct<=100+1e-4)&(f.max_line_pct<=100+1e-4)
                req((~f.ok|hard).all(),"Published pass contradicts stored hard metrics")
                night=e.pv_dc_available_kw<=1e-9;bad=~f.ok.astype(bool)
                req(np.array_equal(f.ok[night].astype(str).to_numpy(),e.night_ac_pass[night].astype(str).to_numpy()),"Night parity")
                req(f.origin.isin(["NEW_AC","SIGNED_OR_MATCHED_REUSE"]).all(),"Origin scope")
                vals=dict(hours=len(f),converged=int(f.status.eq("CONVERGED").sum()),failed=int(bad.sum()),day_failed=int((bad&~night).sum()),night_failed=int((bad&night).sum()),min_lv_v=f.lv_min_pu.min(),max_trafo_pct=f.max_trafo_pct.max(),max_line_pct=f.max_line_pct.max(),loss_kwh=f.loss_kw.sum(),new_AC=int(f.origin.eq("NEW_AC").sum()),reuse=int(f.origin.ne("NEW_AC").sum()))
                for k,v in vals.items():req(abs(float(getattr(x,k))-float(v))<1e-7,"Pilot summary "+k)
                audit.append(dict(cohort=x.cohort,condition=condition,reserve_pct=x.reserve_pct,mode=x.mode,policy=x.policy,rows=len(f),member_sha256=m["member_sha256"][name],failed=vals["failed"],new_AC=vals["new_AC"],reuse=vals["reuse"],stored_metric_unexplained_failures=int((bad&hard).sum()),status="PASS"))
                total+=len(f)
    req(total==175200 and len(audit)==20 and sum(x["new_AC"] for x in audit)==5761 and sum(x["reuse"] for x in audit)==169439,"Pilot coverage")
    pd.DataFrame(audit).to_csv(out/"cr05d1_readback.csv",index=False)
    return total
