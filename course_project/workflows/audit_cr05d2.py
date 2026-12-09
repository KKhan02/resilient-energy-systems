"""Read back CR05D2 published raw evidence before further AC evaluation."""
import io, json, zipfile
import numpy as np
import pandas as pd
from diagnose_cr05c2a import checked, req, close, CLOCK
from publish_cr05d1 import ROOT, sha
COURSE=ROOT/"course_project"
def audit_d2(out):
    folder=COURSE/"results/cr05d2_pipeline_3175442330"
    receipt=checked(folder,"c415b81cbbba75e246db38ce6bafcacbbc9933f5cfc8e42ada4e754e770fd3ec","3c3cb2f66bd0088b13c1ab375890f60bc3ea724bc9bd29ff11a7eb2007b9b9fb")
    req(receipt["annual_policy_rows"]==700800 and receipt["prior_pilot_readback_rows"]==175200 and receipt["new_AC"]==22414 and receipt["reused_AC"]==678386 and receipt["new_LP"]==0,"D2 receipt")
    prior=pd.read_csv(folder/"cr05d1_readback.csv")
    req(len(prior)==20 and prior.rows.sum()==175200 and prior.status.eq("PASS").all() and prior.stored_metric_unexplained_failures.eq(0).all(),"D1 readback")
    summary=pd.read_csv(folder/"summary.csv")
    keys=["cohort","condition","reserve_pct","mode","policy"]
    req(len(summary)==80 and not summary.duplicated(keys).any(),"D2 summary scope")
    extension=COURSE/"results/cr05c2c_pipeline_3174510140"
    pilot=COURSE/"results/cr05c2b_pipeline_3174322887"
    checked(extension,"06bcde9b1dd3a17769f66946222ac8dbd1db41c1cdf3aea103932f94fc42540c","0de9fc5437fed8163305897588cc86c917316b18b2312f4ee4de6a1be226fd04")
    checked(pilot,"ff58ea25f4df0605f722ecec48f7780beb40ece9f7a79b97637b8210b6d00cbe","be2e616ca00c59578039a310df85ad07f23eb41b9a08a2e6c329f3a90ca9cf4d")
    gate=COURSE/"results/cr06a_pipeline_3174773386"
    checked(gate,"a95af85e8b092784744584ca35664ee8afb6934cd77985ae7c131c3064795b79")
    pilot_keys={("A0_106039","REFERENCE"),("A1_94022","REFERENCE"),("A1_94022","SEVERE")}
    audit=[];total=0
    expected={(c,label) for c in ("A0_106039","A1_106039","A1_113699","A1_94022") for label in ("REFERENCE","SEVERE")}
    req(set(zip(summary.cohort,summary.condition))==expected,"D2 cases")
    for (cohort,condition),g in summary.groupby(["cohort","condition"]):
        use_pilot=(cohort,condition) in pilot_keys
        source=pilot if use_pilot else extension
        evidence=pd.read_csv(extension/"pilot_readback.csv" if use_pilot else gate/"extension_readback.csv")
        with zipfile.ZipFile(folder/(cohort+"_"+condition+".zip")) as z, zipfile.ZipFile(source/(cohort+"_"+condition+".zip")) as src:
            m=json.loads(z.read("case_manifest.json"));sm=json.loads(src.read("case_manifest.json"))
            names={f"R{x.reserve_pct}_{x.mode}_{x.policy}.csv" for x in g.itertuples(index=False)}
            req(len(names)==10 and set(m["member_sha256"])==names and set(z.namelist())==names|{"case_manifest.json"} and z.testzip() is None,"Pilot archive scope")
            req(m["cohort"]==cohort and m["condition"]==condition,"Pilot archive identity")
            for x in g.itertuples(index=False):
                tag=f"R{x.reserve_pct}_{x.mode}_{x.policy}";name=tag+".csv"
                b=z.read(name);sb=src.read(tag+"_annual.csv")
                import hashlib
                req(hashlib.sha256(b).hexdigest()==m["member_sha256"][name] and hashlib.sha256(sb).hexdigest()==sm["member_sha256"][tag+"_annual.csv"],"Inner digest")
                q=evidence[(evidence.cohort==cohort)&(evidence.condition==condition)&(evidence.reserve_pct==x.reserve_pct)&(evidence["mode"]==x.mode)&(evidence.policy==x.policy)]
                req(len(q)==1 and hashlib.sha256(sb).hexdigest()==q.iloc[0].member_sha256,"Qualified source")
                f=pd.read_csv(io.BytesIO(b),parse_dates=["timestamp_lst"]);e=pd.read_csv(io.BytesIO(sb),parse_dates=["timestamp_lst"])
                req(len(f)==len(e)==8760 and pd.DatetimeIndex(f.timestamp_lst).equals(CLOCK) and pd.DatetimeIndex(e.timestamp_lst).equals(CLOCK) and np.array_equal(f.hour_index,np.arange(8760)),"Clock")
                close(f.pv_dc_kw,e.pv_dc_available_kw,"PV");close(f.inverter_kw,e.inverter_ac_kw,"Inverter P")
                req(f.inverter_kw.between(0,(3 if cohort.endswith("113699") else 5)+1e-8).all() and f.status.eq("CONVERGED").all() and f.ok.isin([True,False]).all(),"AC rows")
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
    req(total==700800 and len(audit)==80 and sum(x["new_AC"] for x in audit)==22414 and sum(x["reuse"] for x in audit)==678386,"Pilot coverage")
    pd.DataFrame(audit).to_csv(out/"cr05d2_readback.csv",index=False)
    return total
